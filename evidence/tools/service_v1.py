"""判定服务 v1：P0 生产化（鉴权租户 + 任务队列 + SQLite 存储 + 内容守门）。

相对原型的四处升级（对应 48 号报告的 P0-2/3/4 与 P0-1）：
  P0-2 鉴权与租户：Bearer key（sha256 存储、常量时间比较）；报告/判定按租户前缀隔离。
  P0-3 任务队列：POST /v0/adjudicate/live/{circuit} → job_id；后台 worker 跑
       circuit_kit eval（子进程）；GET /v0/jobs/{id} 取状态；租约超时重试（lease）。
  P0-4 存储：decisions 由 JSONL 迁入 SQLite（WAL）；哈希链语义不变；
       启动时校验链，链断则拒绝启动（fail-closed）。
  P0-1 内容守门：每条决策入库前过 content_guard.guard()，违例即拒绝入库并记平台故障。

运行：
    python service_v1.py [--port 8741] [--tenants tenants.json]

这是 v1：单进程 + SQLite，够首单使用；多实例/分布式见 48 号 P2。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import q01_lint  # noqa: E402
import q03_lint  # noqa: E402
import content_guard  # noqa: E402

PY = os.path.join(HERE, ".venv", "Scripts", "python.exe")
STORE = HERE / "_service" / "store"
DB_PATH = STORE / "service.db"
TENANTS_PATH = STORE / "tenants.json"
CIRCUITS = HERE / "_circuits"
INSTANCE_ID = "v1-01"
REPORT_SCHEMA = "mvn-adjudication/0.1"
LEASE_SECONDS = 300
JOB_RETRY_LIMIT = 2

_lock = threading.Lock()

# P1-4 限流：每租户每分钟请求数（令牌桶，内存态）
RATE_LIMIT_PER_MIN = 60
INDETERMINATE_ALERT_RATE = 0.20
INDETERMINATE_ALERT_MIN_N = 5
_rate: dict[str, list] = {}


def rate_ok(tenant: str) -> tuple[bool, int]:
    now = time.time()
    with _lock:
        tokens, last = _rate.get(tenant, [RATE_LIMIT_PER_MIN, now])
        tokens = min(RATE_LIMIT_PER_MIN, tokens + (now - last) * RATE_LIMIT_PER_MIN / 60)
        if tokens < 1:
            _rate[tenant] = [tokens, now]
            return False, max(1, int(60 * (1 - tokens) / RATE_LIMIT_PER_MIN))
        _rate[tenant] = [tokens - 1, now]
        return True, 0

# P1-3 保留策略（薄中心：服务只存裁决与摘要，不存原始导出）
RETENTION_POLICY = {
    "decisions_log": "permanent（哈希链是判定器可审计性的地基，不可删除）",
    "eval_reports": "permanent（判定报告含证据指针）",
    "raw_exports": "不入服务存储（判定时读取并哈希，保留期由客户系统决定，建议 90 天）",
    "tenant_keys": "仅在删除租户时删除（走人工删除请求）",
    "purge_endpoint": "无——薄中心设计下服务侧没有可删除的原始内容面；删除请求指向客户系统",
}


# ——————————————————————————————————— 存储 ———————————————————————————————————

def db() -> sqlite3.Connection:
    STORE.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
        seq INTEGER PRIMARY KEY, ts TEXT, instance TEXT, kind TEXT, subject TEXT,
        verdict TEXT, failure_predicate TEXT, report_digest TEXT, extra TEXT,
        prev_hash TEXT, entry_hash TEXT, tenant TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY, circuit TEXT, patch TEXT, state TEXT, attempts INTEGER,
        created_at TEXT, lease_until REAL, verdict TEXT, report_digest TEXT,
        error TEXT, tenant TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS snapshots (
        date TEXT PRIMARY KEY, entries INTEGER, head_hash TEXT, ts TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS key_events (
        ts TEXT, tenant TEXT, action TEXT, note TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS amendments (
        circuit TEXT, ts TEXT, reason TEXT, note TEXT, old_spec_hash TEXT,
        new_spec_hash TEXT, tenant TEXT)""")
    # P1-1：决策按回路类别分桶（不同判据难度下不可定率不可比）
    cols = {r[1] for r in conn.execute("PRAGMA table_info(decisions)")}
    if "bucket" not in cols:
        conn.execute("ALTER TABLE decisions ADD COLUMN bucket TEXT DEFAULT 'unknown'")
    return conn


def _entry_hash(e: dict) -> str:
    payload = {k: v for k, v in e.items() if k != "entry_hash"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _last(conn) -> dict | None:
    row = conn.execute("SELECT * FROM decisions ORDER BY seq DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def verify_chain(conn) -> dict:
    prev = "0" * 64
    bad = []
    n = 0
    for row in conn.execute("SELECT * FROM decisions ORDER BY seq").fetchall():
        e = dict(row)
        e["extra"] = json.loads(e["extra"] or "{}")
        n += 1
        if e["prev_hash"] != prev or _entry_hash(e) != e["entry_hash"]:
            bad.append(e["seq"])
        prev = e["entry_hash"]
    return {"chain_ok": not bad, "entries": n, "bad_seq": bad}


def record_decision(kind: str, subject: str, verdict: str, tenant: str,
                    failure_predicate=None, report_digest=None, extra=None,
                    bucket: str = "unknown") -> dict:
    """入库前过内容守门；违例拒绝入库（fail-closed）。"""
    entry = {
        "seq": 0, "ts": datetime.now(timezone.utc).isoformat(), "instance": INSTANCE_ID,
        "kind": kind, "subject": subject, "verdict": verdict,
        "failure_predicate": failure_predicate, "report_digest": report_digest,
        "extra": extra or {}, "tenant": tenant, "bucket": bucket,
    }
    g = content_guard.guard({k: v for k, v in entry.items() if k != "tenant"}, "decision")
    if not g["ok"]:
        raise RuntimeError(f"content_guard 拒绝入库: {g['violations'][:2]}")
    if verdict == "indeterminate" and not failure_predicate:
        verdict, entry["verdict"] = "platform_defect", "platform_defect"
        entry["failure_predicate"] = "service_breach: indeterminate 无失败谓词"
    with _lock:
        conn = db()
        last = _last(conn)
        entry["seq"] = (last["seq"] + 1) if last else 1
        entry["prev_hash"] = last["entry_hash"] if last else "0" * 64
        entry["entry_hash"] = _entry_hash(entry)
        conn.execute(
            "INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (entry["seq"], entry["ts"], entry["instance"], entry["kind"], entry["subject"],
             entry["verdict"], entry["failure_predicate"], entry["report_digest"],
             json.dumps(entry["extra"], ensure_ascii=False), entry["prev_hash"],
             entry["entry_hash"], entry["tenant"], bucket))
        conn.commit()
        conn.close()
    entry["bucket"] = bucket
    return entry


def circuit_bucket(circuit: str) -> str:
    """从 cfg.json 的 class 字段取分桶键（缺失则 unknown）。"""
    p = CIRCUITS / circuit / "cfg.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("class") or "unknown"
    except Exception:
        return "unknown"


# ——————————————————————————————————— 鉴权 ———————————————————————————————————

def load_tenants() -> dict:
    if not TENANTS_PATH.exists():
        # 首次运行生成示例租户（key 打印一次，不落明文）
        key_a = "dev-" + uuid.uuid4().hex
        key_b = "dev-" + uuid.uuid4().hex
        data = {
            "tenants": {
                hashlib.sha256(key_a.encode()).hexdigest(): {"tenant": "A", "prefixes": ["wcwidth"]},
                hashlib.sha256(key_b.encode()).hexdigest(): {"tenant": "B", "prefixes": ["more_itertools"]},
            },
            "_note": "key 只在生成时打印一次；此处仅存 sha256。prefixes = 该租户可见的回路名前缀。",
        }
        TENANTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[tenants] 首次运行已生成：A={key_a}\n[tenants]                    B={key_b}")
        return data
    return json.loads(TENANTS_PATH.read_text(encoding="utf-8"))


def auth(h, tenants: dict):
    """返回 {tenant, prefixes, role} 或 None（含过期检查）。"""
    raw = h.headers.get("Authorization") or ""
    if not raw.startswith("Bearer "):
        return None
    key = raw[7:].strip()
    hsh = hashlib.sha256(key.encode()).hexdigest()
    now = time.time()
    for stored, info in tenants["tenants"].items():
        if hmac.compare_digest(hsh, stored):
            exp = info.get("expires_at")
            if exp is not None and exp < now:
                return None
            return {"tenant": info["tenant"], "prefixes": info.get("prefixes") or [],
                    "role": info.get("role") or "tenant"}
    return None


def rotate_key(tenants_path: Path, tenant: str) -> dict:
    """P1 收尾：key 轮换——生成新 key（只返回一次），旧 key 24h 宽限后失效。"""
    data = json.loads(tenants_path.read_text(encoding="utf-8"))
    target = None
    for hsh, info in data["tenants"].items():
        if info.get("tenant") == tenant and info.get("role", "tenant") == "tenant":
            target = (hsh, info)
            break
    if target is None:
        return {"error": "no such tenant"}
    old_hsh, old_info = target
    old_info["expires_at"] = time.time() + 24 * 3600  # 24h 宽限
    new_key = "rot-" + uuid.uuid4().hex
    data["tenants"][hashlib.sha256(new_key.encode()).hexdigest()] = {
        "tenant": tenant, "prefixes": old_info.get("prefixes") or [],
        "role": "tenant", "created_at": time.time(), "expires_at": None}
    tenants_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"tenant": tenant, "new_key": new_key,
            "old_key_expires_at": old_info["expires_at"],
            "note": "新 key 只返回这一次，服务端只存 sha256"}


def snapshot(conn) -> dict:
    """每日快照：记录链头哈希与条数（链断时可定位到快照日）。"""
    last = conn.execute("SELECT seq, entry_hash FROM decisions ORDER BY seq DESC LIMIT 1").fetchone()
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entries = last["seq"] if last else 0
    head = last["entry_hash"] if last else "0" * 64
    conn.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?)",
                 (day, entries, head, datetime.now(timezone.utc).isoformat()))
    conn.commit()
    return {"date": day, "entries": entries, "head_hash": head}


def allowed(circuit: str, prefixes: list) -> bool:
    return any(circuit.startswith(p) for p in prefixes)


# ——————————————————————————————————— 判定 ———————————————————————————————————

def _read_report(circuit: str) -> dict | None:
    p = CIRCUITS / circuit / "eval_report.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def handle_q01(body: dict, tenant: str):
    kind = body.get("kind")
    doc = body.get("doc") or {}
    if kind == "l1":
        res = q01_lint.lint_l1(doc)
    elif kind == "sow":
        res = q01_lint.lint_sow(doc)
    else:
        return 400, {"error": "kind 须为 l1|sow"}
    e = record_decision("q01_lint", body.get("subject") or kind, res["verdict"], tenant, bucket="lint")
    return 200, {"result": res, "decision_seq": e["seq"]}


def handle_q03(body: dict, tenant: str):
    mode = body.get("mode")
    doc = body.get("doc") or {}
    if mode == "claim":
        res = q03_lint.lint_claim(doc)
    elif mode == "verify":
        res = q03_lint.verify_result(doc)
    else:
        return 400, {"error": "mode 须为 claim|verify"}
    e = record_decision("q03_lint", body.get("subject") or mode, res["verdict"], tenant,
                        failure_predicate=res.get("failed_predicate") or None, bucket="lint")
    return 200, {"result": res, "decision_seq": e["seq"]}


def handle_adjudicate(circuit: str, tenant: str):
    rep = _read_report(circuit)
    if rep is None:
        e = record_decision("adjudicate", circuit, "indeterminate", tenant,
                            failure_predicate=f"report_missing: {circuit} 无 eval_report.json",
                            bucket=circuit_bucket(circuit))
        return 200, {"decision_seq": e["seq"], "verdict": e["verdict"],
                     "failure_predicate": e["failure_predicate"]}
    digest = hashlib.sha256(json.dumps(rep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    e = record_decision("adjudicate", circuit, rep.get("verdict", "indeterminate"), tenant,
                        failure_predicate=rep.get("failure_predicate"), report_digest=digest,
                        extra={"report_schema": rep.get("report_schema"),
                               "spec_hash": rep.get("spec_hash")},
                        bucket=circuit_bucket(circuit))
    return 200, {"decision_seq": e["seq"], "verdict": e["verdict"],
                 "failure_predicate": e.get("failure_predicate"), "report": rep}


# ——————————————————————————————————— 任务队列 ———————————————————————————————————

def amend_circuit(circuit: str, reason: str, note: str, tenant: str) -> dict:
    """P1-2：重判 API 化——归档旧冻结/旧判定 → 六步复核 → 重新冻结 → 入队重判。
    spec 的修正本身由规范方在调用前完成（平台不代改规范）。"""
    d = CIRCUITS / circuit
    cfg = d / "cfg.json"
    if not cfg.exists():
        return {"error": "no such circuit", "code": 404}
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    old_hash = None
    fr = d / "freeze_record.json"
    if fr.exists():
        old = json.loads(fr.read_text(encoding="utf-8"))
        old_hash = old.get("spec_hash")
        (d / f"freeze_record_preaudit_{ts}.json").write_text(
            fr.read_text(encoding="utf-8"), encoding="utf-8")
    er = d / "eval_report.json"
    if er.exists():
        (d / f"eval_report_preaudit_{ts}.json").write_text(
            er.read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run([PY, os.path.join(HERE, "circuit_kit.py"), "verify", str(cfg)],
                       cwd=HERE, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        return {"error": "verify_failed", "code": 409,
                "detail": (r.stderr or r.stdout)[-600:]}
    r2 = subprocess.run([PY, os.path.join(HERE, "circuit_kit.py"), "freeze", str(cfg)],
                        cwd=HERE, capture_output=True, text=True, timeout=300)
    if r2.returncode != 0:
        return {"error": "freeze_failed", "code": 500, "detail": (r2.stderr or "")[-400:]}
    new_hash = json.loads(fr.read_text(encoding="utf-8")).get("spec_hash")
    conn = db()
    conn.execute("INSERT INTO amendments VALUES (?,?,?,?,?,?,?)",
                 (circuit, datetime.now(timezone.utc).isoformat(), reason, note,
                  old_hash, new_hash, tenant))
    conn.commit()
    conn.close()
    job = enqueue(circuit, "b_patch.diff", tenant)
    return {"amended": True, "old_spec_hash": old_hash, "new_spec_hash": new_hash,
            "archive_ts": ts, "readjudication_job": job}


def enqueue(circuit: str, patch: str, tenant: str) -> str:
    job_id = uuid.uuid4().hex[:12]
    conn = db()
    conn.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (job_id, circuit, patch, "queued", 0,
                  datetime.now(timezone.utc).isoformat(), None, None, None, None, tenant))
    conn.commit()
    conn.close()
    return job_id


def worker_loop(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            conn = db()
            row = conn.execute(
                "SELECT * FROM jobs WHERE state='queued' OR (state='running' AND lease_until < ?) "
                "ORDER BY created_at LIMIT 1", (time.time(),)).fetchone()
            if row is None:
                conn.close()
                stop.wait(1.0)
                continue
            job = dict(row)
            if job["attempts"] >= JOB_RETRY_LIMIT:
                conn.execute("UPDATE jobs SET state='failed', error='retry_limit' WHERE id=?", (job["id"],))
                conn.commit()
                conn.close()
                continue
            conn.execute("UPDATE jobs SET state='running', attempts=?, lease_until=? WHERE id=?",
                         (job["attempts"] + 1, time.time() + LEASE_SECONDS, job["id"]))
            conn.commit()
            conn.close()
            _run_job(job)
        except Exception as e:  # worker 自身故障：记录但不退出
            try:
                record_decision("worker", "loop", "platform_defect", "system",
                                failure_predicate=f"{type(e).__name__}: {e}")
            except Exception:
                pass
            stop.wait(2.0)


def _run_job(job: dict) -> None:
    cfg = os.path.join(CIRCUITS, job["circuit"], "cfg.json")
    patch = job["patch"] if os.path.isabs(job["patch"]) else os.path.join(CIRCUITS, job["circuit"], job["patch"])
    conn = db()
    if not os.path.exists(cfg) or not os.path.exists(patch):
        conn.execute("UPDATE jobs SET state='failed', error='cfg_or_patch_missing' WHERE id=?", (job["id"],))
        conn.commit()
        conn.close()
        return
    try:
        r = subprocess.run([PY, os.path.join(HERE, "circuit_kit.py"), "eval", cfg, patch],
                           cwd=HERE, capture_output=True, text=True, timeout=1800)
        rep_path = os.path.join(CIRCUITS, job["circuit"], "eval_report.json")
        if r.returncode != 0 or not os.path.exists(rep_path):
            conn.execute("UPDATE jobs SET state='failed', error=? WHERE id=?",
                         ((r.stderr or "")[-400:], job["id"]))
            conn.commit()
            conn.close()
            return
        rep = json.loads(open(rep_path, encoding="utf-8").read())
        digest = hashlib.sha256(json.dumps(rep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        conn.execute("UPDATE jobs SET state='done', verdict=?, report_digest=?, lease_until=NULL WHERE id=?",
                     (rep.get("verdict"), digest, job["id"]))
        conn.commit()
        conn.close()
        record_decision("adjudicate_live", job["circuit"], rep.get("verdict", "indeterminate"),
                        job["tenant"], failure_predicate=rep.get("failure_predicate"),
                        report_digest=digest, extra={"job_id": job["id"]},
                        bucket=circuit_bucket(job["circuit"]))
    except subprocess.TimeoutExpired:
        conn.execute("UPDATE jobs SET state='queued', lease_until=NULL WHERE id=?", (job["id"],))
        conn.commit()
        conn.close()


# ——————————————————————————————————— HTTP ———————————————————————————————————

class Handler(BaseHTTPRequestHandler):
    server_version = "AdjudicationService/1.0"
    tenants: dict = {}

    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

    def _auth_or_401(self):
        who = auth(self, self.tenants)
        if who is None:
            self._send(401, {"error": "unauthorized", "hint": "Authorization: Bearer <key>"})
        return who

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        try:
            if path == "/v0/health":
                self._send(200, {"status": "ok", "instance": INSTANCE_ID, "schema": REPORT_SCHEMA})
                return
            if path == "/v0/service-levels":
                self._send(200, {"version": "v0.8-2026-10-25",
                                 "levels": ["观测形态多样且不披露", "判据与封存分离",
                                            "判定器自身可审计", "成本表述诚实",
                                            "不可定必带谓词", "不判人"]})
                return
            who = self._auth_or_401()
            if who is None:
                return
            tenant, prefixes, role = who["tenant"], who["prefixes"], who["role"]
            ok, retry = rate_ok(tenant)
            if not ok:
                self.send_response(429)
                self.send_header("Retry-After", str(retry))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path.startswith("/v0/jobs/"):
                jid = path.rsplit("/", 1)[-1]
                conn = db()
                row = conn.execute("SELECT * FROM jobs WHERE id=? AND tenant=?", (jid, tenant)).fetchone()
                conn.close()
                if row is None:
                    self._send(404, {"error": "job not found"})
                    return
                j = dict(row)
                self._send(200, {"id": j["id"], "state": j["state"], "verdict": j["verdict"],
                                 "report_digest": j["report_digest"], "attempts": j["attempts"],
                                 "error": j["error"]})
                return
            if path.startswith("/v0/reports/"):
                circuit = path.rsplit("/", 1)[-1]
                if not allowed(circuit, prefixes):
                    self._send(403, {"error": "tenant 无权访问该回路"})
                    return
                rep = _read_report(circuit)
                if rep is None:
                    self._send(404, {"error": "no such circuit"})
                    return
                self._send(200, {"schema_ok": rep.get("report_schema") == REPORT_SCHEMA, "report": rep})
                return
            if path == "/v0/decisions":
                conn = db()
                rows = [dict(r) for r in conn.execute(
                    "SELECT * FROM decisions WHERE tenant=? ORDER BY seq", (tenant,))]
                conn.close()
                for r in rows:
                    r["extra"] = json.loads(r["extra"] or "{}")
                self._send(200, {"entries": rows})
                return
            if path == "/v0/decisions/verify":
                conn = db()
                v = verify_chain(conn)
                conn.close()
                self._send(200, v)
                return
            if path.startswith("/v0/stats/indeterminate-rate"):
                conn = db()
                rows = conn.execute(
                    "SELECT bucket, verdict, COUNT(*) c FROM decisions WHERE tenant=? "
                    "GROUP BY bucket, verdict", (tenant,)).fetchall()
                conn.close()
                buckets = {}
                for r in rows:
                    b = buckets.setdefault(r["bucket"], {"decisions": 0, "indeterminate": 0})
                    b["decisions"] += r["c"]
                    if r["verdict"] == "indeterminate":
                        b["indeterminate"] += r["c"]
                for b in buckets.values():
                    b["rate"] = (b["indeterminate"] / b["decisions"]) if b["decisions"] else None
                    b["alert"] = (b["rate"] is not None and b["rate"] > INDETERMINATE_ALERT_RATE
                                  and b["decisions"] >= INDETERMINATE_ALERT_MIN_N)
                total = sum(b["decisions"] for b in buckets.values())
                ind = sum(b["indeterminate"] for b in buckets.values())
                self._send(200, {"instance": INSTANCE_ID, "decisions": total,
                                 "indeterminate": ind,
                                 "indeterminate_rate": (ind / total) if total else None,
                                 "by_bucket": buckets,
                                 "alert_rule": f"rate > {INDETERMINATE_ALERT_RATE} 且样本 ≥ {INDETERMINATE_ALERT_MIN_N}"})
                return
            if path == "/v0/snapshots":
                if role != "admin":
                    self._send(403, {"error": "admin only"})
                    return
                conn = db()
                rows = [dict(r) for r in conn.execute(
                    "SELECT * FROM snapshots ORDER BY date DESC LIMIT 90")]
                conn.close()
                self._send(200, {"snapshots": rows})
                return
            if path == "/v0/retention":
                self._send(200, RETENTION_POLICY)
                return
            self._send(404, {"error": "not found"})
        except Exception as e:
            try:
                record_decision("internal", path, "platform_defect", "system",
                                failure_predicate=f"{type(e).__name__}: {e}", bucket="system")
            except Exception:
                pass
            self._send(500, {"verdict": "platform_defect",
                             "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            who = self._auth_or_401()
            if who is None:
                return
            tenant, prefixes, role = who["tenant"], who["prefixes"], who["role"]
            ok, retry = rate_ok(tenant)
            if not ok:
                self.send_response(429)
                self.send_header("Retry-After", str(retry))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n).decode()) if n else {}
            if path == "/v0/q01/lint":
                code, obj = handle_q01(body, tenant)
            elif path == "/v0/q03/lint":
                code, obj = handle_q03(body, tenant)
            elif path == "/v0/admin/snapshot":
                if role != "admin":
                    self._send(403, {"error": "admin only"})
                    return
                conn = db()
                snap = snapshot(conn)
                conn.close()
                self._send(200, snap)
                return
            elif path == "/v0/admin/keys/rotate":
                if role != "admin":
                    self._send(403, {"error": "admin only"})
                    return
                target = body.get("tenant") or ""
                res = rotate_key(TENANTS_PATH, target)
                if "error" in res:
                    self._send(404, res)
                    return
                conn = db()
                conn.execute("INSERT INTO key_events VALUES (?,?,?,?)",
                             (datetime.now(timezone.utc).isoformat(), target, "rotate",
                              "old key grace 24h"))
                conn.commit()
                conn.close()
                Handler.tenants = json.loads(TENANTS_PATH.read_text(encoding="utf-8"))
                self._send(200, res)
                return
            elif path.startswith("/v0/circuits/") and path.endswith("/amend"):
                circuit = path.split("/")[3]
                if not allowed(circuit, prefixes):
                    self._send(403, {"error": "tenant 无权访问该回路"})
                    return
                res = amend_circuit(circuit, body.get("reason") or "", body.get("note") or "", tenant)
                self._send(res.pop("code", 200), res)
                return
            elif path.startswith("/v0/adjudicate/live/"):
                circuit = path.rsplit("/", 1)[-1]
                if not allowed(circuit, prefixes):
                    self._send(403, {"error": "tenant 无权访问该回路"})
                    return
                jid = enqueue(circuit, body.get("patch") or "b_patch.diff", tenant)
                self._send(202, {"job_id": jid, "state": "queued"})
                return
            elif path.startswith("/v0/adjudicate/"):
                circuit = path.rsplit("/", 1)[-1]
                if not allowed(circuit, prefixes):
                    self._send(403, {"error": "tenant 无权访问该回路"})
                    return
                code, obj = handle_adjudicate(circuit, tenant)
            else:
                code, obj = 404, {"error": "not found"}
            self._send(code, obj)
        except Exception as e:
            try:
                record_decision("internal", path, "platform_defect", "system",
                                failure_predicate=f"{type(e).__name__}: {e}", bucket="system")
            except Exception:
                pass
            self._send(500, {"verdict": "platform_defect",
                             "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"})


def main() -> None:
    port = 8741
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    STORE.mkdir(parents=True, exist_ok=True)
    conn = db()
    v = verify_chain(conn)
    conn.close()
    if not v["chain_ok"]:
        raise SystemExit(f"决策日志链断裂（{v['bad_seq'][:3]}）——拒绝启动（fail-closed）")
    Handler.tenants = load_tenants()
    stop = threading.Event()

    def snapshot_loop():
        while not stop.is_set():
            try:
                conn = db()
                snapshot(conn)
                conn.close()
            except Exception:
                pass
            stop.wait(24 * 3600)

    threading.Thread(target=snapshot_loop, daemon=True).start()
    t = threading.Thread(target=worker_loop, args=(stop,), daemon=True)
    t.start()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"service v1 on http://127.0.0.1:{port}  instance={INSTANCE_ID}  chain={v['entries']} entries")
    try:
        srv.serve_forever()
    finally:
        stop.set()


if __name__ == "__main__":
    main()
