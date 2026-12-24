"""Q-01 事后抽样的形式化实现（判定模型 §2.3）。

问题：报告称"6 周平均首响 4.2 小时"，判定方要核验。抽哪一段？
若抽样在报告提交后才定、且种子可预测，供给方可以反复改报告让"好核的那段"被抽中。
若抽样完全公开且固定，供给方可以只把那一段做干净。

机制（commit-reveal + 只追加日志）：
  1. commit：判定方在**报告交付前**生成种子，公开其 sha256 承诺。
  2. reveal：报告提交后揭示种子。
  3. draw：用种子确定性地抽（a）要核验的条目子集，（b）每条内的一个切片。
  4. verify：任何人可用（承诺, 种子, 日志）复算抽签，并校验日志哈希链。

用法：
  python q01_sample.py commit                 # 交付前：产出承诺
  python q01_sample.py draw <report.json> <seed_hex> <log.jsonl>
  python q01_sample.py verify <commitment> <seed_hex> <log.jsonl>
"""

from __future__ import annotations

import hashlib
import json
import random
import secrets
import sys

SLICE_LABELS = ["week-1", "week-2", "week-3", "week-4", "week-5", "week-6"]


def _h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def commit() -> dict:
    seed = secrets.token_hex(16)
    commitment = _h(bytes.fromhex(seed))
    return {"seed_hex": seed, "commitment": commitment,
            "note": "交付前公开 commitment；seed 在报告提交后揭示"}


def draw(report: dict, seed_hex: str, log_path: str,
         ratio: float = 0.34, min_items: int = 1) -> dict:
    rng = random.Random(int(seed_hex, 16))
    facts = report.get("facts") or []
    n = max(min_items, round(len(facts) * ratio))
    n = min(n, len(facts))
    idx = sorted(rng.sample(range(len(facts)), n))
    plan = []
    for i in idx:
        f = facts[i]
        sl = rng.choice(SLICE_LABELS)          # 只抽一次，slice 与 request 必须一致
        plan.append({
            "fact_index": i,
            "metric": f.get("metric"),
            "claim_window": f.get("observed_at"),
            "slice": sl,
            "request": f"请导出 {f.get('source_ref') or f.get('metric')} 的原始数据："
                       f"{sl}（含时间戳与筛选条件）",
        })
    digest = _h(json.dumps(report, ensure_ascii=False, sort_keys=True).encode())
    entry = {"report_digest": digest, "seed_hex": seed_hex,
             "ratio": ratio, "drawn": plan}
    prev = "0" * 64
    try:
        with open(log_path, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    prev = json.loads(ln)["entry_hash"]
    except FileNotFoundError:
        pass
    entry["prev_hash"] = prev
    entry["entry_hash"] = _h(json.dumps(entry, ensure_ascii=False,
                                       sort_keys=True).encode())
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return {"drawn": plan, "report_digest": digest,
            "entry_hash": entry["entry_hash"]}


def verify(commitment: str, seed_hex: str, log_path: str) -> dict:
    out = {"commitment_ok": _h(bytes.fromhex(seed_hex)) == commitment,
           "chain_ok": True, "entries": 0, "errors": []}
    prev = "0" * 64
    with open(log_path, encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            e = json.loads(ln)
            out["entries"] += 1
            if e.get("prev_hash") != prev:
                out["chain_ok"] = False
                out["errors"].append(f"entry {out['entries']}: prev_hash 断裂")
            body = {k: v for k, v in e.items() if k != "entry_hash"}
            if _h(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()) \
                    != e.get("entry_hash"):
                out["chain_ok"] = False
                out["errors"].append(f"entry {out['entries']}: entry_hash 不匹配")
            prev = e["entry_hash"]
    return out


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd = sys.argv[1]
    if cmd == "commit":
        print(json.dumps(commit(), ensure_ascii=False, indent=1))
    elif cmd == "draw":
        rep = json.load(open(sys.argv[2], encoding="utf-8"))
        print(json.dumps(draw(rep, sys.argv[3], sys.argv[4]),
                         ensure_ascii=False, indent=1))
    elif cmd == "verify":
        print(json.dumps(verify(sys.argv[2], sys.argv[3], sys.argv[4]),
                         ensure_ascii=False, indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
