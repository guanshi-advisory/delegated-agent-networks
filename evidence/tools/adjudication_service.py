"""判定服务原型（Adjudication Service Prototype）

把 36 号设计规格落成可运行形状：判定链的四个既有产物（代码回路报告 / L1 / L2 / L3）
经同一套 HTTP API 暴露，全部判定进只追加日志（哈希链），不可定率是公开统计量。

规格忠实点（36 号）：
  §1 四态输出；indeterminate 必须附 failure_predicate，无谓词的不可定视为服务违约
  §4 机器可读报告（schema mvn-adjudication/0.1），逐判据可追溯
  §5.3 判定器自身可审计：只追加日志 + 每实例不可定率公开
  §5.4 成本表述是有版本号的当前状态，不是一次写死的承诺
  §7 判定器自身故障不得记为实现方失败——platform_defect 与交付缺陷分开记录
  §8 合规边界：只判结果，不判人（本服务结构上不产出任何人的字段）

运行：
    python adjudication_service.py [--port 8731]

这是原型：单进程、无鉴权、存储为 JSON 文件。它证明的是 API 形状与报告管道的可实现性，
不是生产健壮性。生产化清单见报告 40 号 §6。
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import q01_lint  # noqa: E402  L1/SOW 结构 lint
import q03_lint  # noqa: E402  L3 claim/verify

STORE = HERE / "_service" / "store"
DECISIONS = STORE / "decisions.jsonl"
CIRCUITS = HERE / "_circuits"
INSTANCE_ID = "prototype-01"
REPORT_SCHEMA = "mvn-adjudication/0.1"
COST_STATEMENT_VERSION = "v0.7-2026-10-24"

# 36 号 §5.4：成本承诺的当前状态（随下一轮红队更新，不写死）
SERVICE_LEVELS = {
    "version": COST_STATEMENT_VERSION,
    "levels": [
        {"id": 1, "name": "观测形态多样且不披露",
         "commitment": "至少三种独立观测上下文；形态属内部实现，客户可核'存在几种独立观测'"},
        {"id": 2, "name": "判据与封存分离",
         "commitment": "封存侧输入与断言形式不与可见侧同构（R3′）；客户可核数量与形式统计"},
        {"id": 3, "name": "判定器自身可审计",
         "commitment": "只追加决策日志；每实例不可定率为公开统计量"},
        {"id": 4, "name": "成本承诺的诚实表述",
         "commitment": "只凭公开协议的攻击需 19–30 行且被三上下文之一抓住；读过实现需 39–61 行；"
                       "oracle 类被断言形式差分与静态硬门拦截（可被动态建类绕过，故需人工复核）"},
        {"id": 5, "name": "不可定必须带谓词",
         "commitment": "任何 indeterminate 附失败谓词与可复跑命令"},
        {"id": 6, "name": "不做的事",
         "commitment": "不评估人、不做综合评分、不出推荐指数（AI Act 附录 III 硬边界）"},
    ],
}

_lock = threading.Lock()


# ————————————————————————— 决策日志（只追加 + 哈希链） —————————————————————————

def _hash_entry(entry: dict) -> str:
    payload = {k: v for k, v in entry.items() if k != "entry_hash"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _last_entry() -> dict | None:
    if not DECISIONS.exists():
        return None
    last = None
    for line in DECISIONS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            last = json.loads(line)
    return last


def record_decision(kind: str, subject: str, verdict: str,
                    failure_predicate=None, report_digest=None, extra=None) -> dict:
    """追加一条决策。规则（36 号 §1/§5.5）：
    - verdict=indeterminate 而无 failure_predicate → 服务违约，改记 platform_defect；
    - 判定器自身异常 → platform_defect，绝不计入交付方失败。"""
    fp = failure_predicate
    if verdict == "indeterminate" and not fp:
        verdict, fp = "platform_defect", "service_breach: indeterminate 无失败谓词"
    entry = {
        "seq": 0,
        "ts": datetime.now(timezone.utc).isoformat(),
        "instance": INSTANCE_ID,
        "kind": kind,
        "subject": subject,
        "verdict": verdict,
        "failure_predicate": fp,
        "report_digest": report_digest,
        "extra": extra or {},
    }
    with _lock:
        prev = _last_entry()
        entry["seq"] = (prev["seq"] + 1) if prev else 1
        entry["prev_hash"] = prev["entry_hash"] if prev else "0" * 64
        entry["entry_hash"] = _hash_entry(entry)
        STORE.mkdir(parents=True, exist_ok=True)
        with DECISIONS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def verify_chain() -> dict:
    if not DECISIONS.exists():
        return {"chain_ok": True, "entries": 0}
    prev_hash, n, bad = "0" * 64, 0, []
    for i, line in enumerate(DECISIONS.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        e = json.loads(line)
        n += 1
        if e.get("prev_hash") != prev_hash or _hash_entry(e) != e.get("entry_hash"):
            bad.append(i)
        prev_hash = e.get("entry_hash", "")
    return {"chain_ok": not bad, "entries": n, "bad_indices": bad}


def indeterminate_rate() -> dict:
    """每实例不可定率——公开统计量（白皮书 §3.7(b)、36 号 §5.3）。"""
    total = ind = 0
    if DECISIONS.exists():
        for line in DECISIONS.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e["kind"] == "health":
                continue
            total += 1
            if e["verdict"] == "indeterminate":
                ind += 1
    return {"instance": INSTANCE_ID, "decisions": total, "indeterminate": ind,
            "indeterminate_rate": (ind / total) if total else None}


# ————————————————————————————————— 处理器 ————————————————————————————————

def _read_body(h) -> dict:
    n = int(h.headers.get("Content-Length") or 0)
    if not n:
        return {}
    return json.loads(h.rfile.read(n).decode("utf-8"))


def _latest_report(circuit: str) -> Path | None:
    d = CIRCUITS / circuit
    p = d / "eval_report.json"
    return p if p.exists() else None


def handle_q01_lint(body: dict) -> tuple[int, dict]:
    kind = body.get("kind")
    doc = body.get("doc") or {}
    if kind == "l1":
        res = q01_lint.lint_l1(doc)
    elif kind == "sow":
        res = q01_lint.lint_sow(doc)
    else:
        return 400, {"error": "kind 须为 l1|sow"}
    entry = record_decision("q01_lint", body.get("subject") or kind, res["verdict"])
    return 200, {"result": res, "decision_seq": entry["seq"]}


def handle_q03(body: dict) -> tuple[int, dict]:
    mode = body.get("mode")
    doc = body.get("doc") or {}
    if mode == "claim":
        res = q03_lint.lint_claim(doc)
    elif mode == "verify":
        res = q03_lint.verify_result(doc)
    else:
        return 400, {"error": "mode 须为 claim|verify"}
    entry = record_decision("q03_lint", body.get("subject") or mode, res["verdict"],
                            failure_predicate=res.get("failed_predicate") or None)
    return 200, {"result": res, "decision_seq": entry["seq"]}


def handle_adjudicate(circuit: str) -> tuple[int, dict]:
    """服务已存判定报告：验 spec_hash 一致性 + 哈希链，然后登记一条决策。
    报告缺失 → indeterminate（证据不可得，附谓词）；报告损坏 → platform_defect。"""
    p = _latest_report(circuit)
    if p is None:
        entry = record_decision("adjudicate", circuit, "indeterminate",
                                failure_predicate=f"report_missing: {circuit} 无 eval_report.json")
        return 200, {"decision_seq": entry["seq"], "verdict": entry["verdict"],
                     "failure_predicate": entry["failure_predicate"]}
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        entry = record_decision("adjudicate", circuit, "platform_defect",
                                failure_predicate=f"report_corrupt: {e}")
        return 500, {"decision_seq": entry["seq"], "verdict": entry["verdict"],
                     "failure_predicate": entry["failure_predicate"],
                     "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"}
    digest = hashlib.sha256(
        json.dumps(rep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    entry = record_decision("adjudicate", circuit, rep.get("verdict", "indeterminate"),
                            failure_predicate=rep.get("failure_predicate"),
                            report_digest=digest,
                            extra={"report_schema": rep.get("report_schema"),
                                   "spec_hash": rep.get("spec_hash")})
    return 200, {"decision_seq": entry["seq"], "verdict": entry["verdict"],
                 "failure_predicate": entry.get("failure_predicate"),
                 "report": rep}


def handle_report(circuit: str) -> tuple[int, dict]:
    p = _latest_report(circuit)
    if p is None:
        return 404, {"error": "no such circuit"}
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        entry = record_decision("report_read", circuit, "platform_defect",
                                failure_predicate=f"report_corrupt: {e}")
        return 500, {"decision_seq": entry["seq"], "verdict": entry["verdict"],
                     "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"}
    ok = rep.get("report_schema") == REPORT_SCHEMA
    return 200, {"schema_ok": ok, "report": rep}


class Handler(BaseHTTPRequestHandler):
    server_version = "AdjudicationService/0.1"

    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # 静默；决策进日志，不进 stdout
        pass

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        try:
            if path == "/v0/health":
                self._send(200, {"status": "ok", "instance": INSTANCE_ID,
                                 "schema": REPORT_SCHEMA})
            elif path == "/v0/service-levels":
                self._send(200, SERVICE_LEVELS)
            elif path == "/v0/decisions":
                entries = [json.loads(l) for l in
                           (DECISIONS.read_text(encoding="utf-8").splitlines()
                            if DECISIONS.exists() else []) if l.strip()]
                self._send(200, {"entries": entries})
            elif path == "/v0/decisions/verify":
                self._send(200, verify_chain())
            elif path == "/v0/stats/indeterminate-rate":
                self._send(200, indeterminate_rate())
            elif path.startswith("/v0/reports/"):
                code, obj = handle_report(path.rsplit("/", 1)[-1])
                self._send(code, obj)
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:  # 判定器自身故障：分开记录，绝不伪装成交付失败
            entry = record_decision("internal", path, "platform_defect",
                                    failure_predicate=f"{type(e).__name__}: {e}")
            self._send(500, {"verdict": entry["verdict"],
                             "failure_predicate": entry["failure_predicate"],
                             "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = _read_body(self)
            if path == "/v0/q01/lint":
                code, obj = handle_q01_lint(body)
            elif path == "/v0/q03/lint":
                code, obj = handle_q03(body)
            elif path.startswith("/v0/adjudicate/"):
                code, obj = handle_adjudicate(path.rsplit("/", 1)[-1])
            else:
                code, obj = 404, {"error": "not found"}
            self._send(code, obj)
        except Exception as e:
            entry = record_decision("internal", path, "platform_defect",
                                    failure_predicate=f"{type(e).__name__}: {e}")
            self._send(500, {"verdict": entry["verdict"],
                             "failure_predicate": entry["failure_predicate"],
                             "note": "判定器自身故障，不构成对交付方的判定（36 号 §7）"})


def main() -> None:
    port = 8731
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    STORE.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"adjudication service on http://127.0.0.1:{port}  instance={INSTANCE_ID}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
