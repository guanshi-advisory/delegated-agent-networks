"""内容守门：薄中心与"判定结果不判定人"的机械执行（生产化 P0 项）。

判定服务只许持有：结果、证据指针、签名、哈希。本模块把两条合规红线变成
可跑检查（CI 可挂）：

  1. 薄中心（DSA 控制例外的设计前提，白皮书 §5.2）：
     决策日志与判定报告不得含会话内容、对话转写、委托人身份等字段。
  2. 判定结果不判定人（AI Act 附录 III 硬边界，白皮书 §5.2/36 号 §8）：
     不得含人的评分、排名、推荐、简历等字段。

检查规则：
  - 顶层键必须在 allowlist 内（schema 漂移即失败——新字段要走评审，不能静默加入）；
  - 任意深度的键不得命中 forbidden 模式（大小写不敏感）；
  - 报告必须带且只带受支持的 report_schema 版本。

用法：
    python content_guard.py decision <decisions.jsonl 或单条 json>
    python content_guard.py report    <eval_report.json>
    python content_guard.py selftest

退出码：0 = 通过；1 = 有违例（违例清单打印到 stderr）。
"""

from __future__ import annotations

import json
import re
import sys

SUPPORTED_REPORT_SCHEMAS = {"mvn-adjudication/0.1"}

# 顶层 allowlist（schema 的完整字段集；新增字段 = 修改本文件 + 评审记录）
ALLOWED_TOP = {
    "decision": {
        "seq", "ts", "instance", "kind", "subject", "verdict",
        "failure_predicate", "report_digest", "extra", "prev_hash", "entry_hash",
        "bucket",  # 2026-10-25 P1-1 评审通过：不可定率分桶键（回路类别），不含内容
    },
    "report": {
        "verdict", "failure_predicate", "report_schema", "spec_hash", "freeze_id",
        "signatures", "arms", "gates", "criteria", "indeterminate_reasons",
        "instance_id", "p2p_ids", "f2p_ids", "heldout_ids",
    },
}

# 任意深度禁止的键名模式（内容/身份/人的评估）
FORBIDDEN_KEY_PATTERNS = [
    r"content", r"message", r"conversation", r"transcript", r"dialogue",
    r"chat", r"utterance", r"prompt", r"completion", r"session_text",
    r"principal_name", r"person", r"identity", r"email", r"phone",
    r"address", r"resume", r"\bcv\b", r"candidate", r"applicant",
    r"score", r"rating", r"recommend", r"ranking", r"rank",
    r"name_of", r"full_name", r"username", r"user_id",
]
_FORBIDDEN_RE = re.compile("|".join(FORBIDDEN_KEY_PATTERNS), re.IGNORECASE)


def _walk_keys(obj, path="$"):
    """产出 (路径, 键) 对，覆盖任意深度的 dict 键与 list 下标。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield f"{path}.{k}", k
            yield from _walk_keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_keys(v, f"{path}[{i}]")


def guard(obj: dict, kind: str) -> dict:
    """kind: 'decision' | 'report'。返回 {ok, violations[]}。"""
    violations = []
    if kind not in ALLOWED_TOP:
        return {"ok": False, "violations": [f"未知 kind: {kind}"]}

    # 1) 顶层 allowlist
    for k in obj:
        if k not in ALLOWED_TOP[kind]:
            violations.append(f"顶层字段不在 allowlist: {k}（新字段须评审后加入 ALLOWED_TOP）")

    # 2) 任意深度 forbidden 扫描
    for path, key in _walk_keys(obj):
        if isinstance(key, str) and _FORBIDDEN_RE.search(key):
            violations.append(f"禁用字段名: {path}（内容/身份/人的评估不得进入判定工件）")

    # 3) 报告 schema 版本
    if kind == "report":
        schema = obj.get("report_schema")
        if schema not in SUPPORTED_REPORT_SCHEMAS:
            violations.append(f"不受支持的 report_schema: {schema!r}"
                              f"（受支持: {sorted(SUPPORTED_REPORT_SCHEMAS)}）")

    return {"ok": not violations, "violations": violations}


def _load(path: str):
    text = open(path, encoding="utf-8").read()
    if path.endswith(".jsonl"):
        return [json.loads(l) for l in text.splitlines() if l.strip()]
    return json.loads(text)


def main() -> None:
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        _selftest()
        return
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    kind, path = sys.argv[1], sys.argv[2]
    objs = _load(path)
    if not isinstance(objs, list):
        objs = [objs]
    all_v = []
    for i, o in enumerate(objs):
        r = guard(o, kind)
        all_v += [f"[{i}] {v}" for v in r["violations"]]
    if all_v:
        print("\n".join(all_v), file=sys.stderr)
        print(f"\n[guard] FAIL：{len(all_v)} 条违例", file=sys.stderr)
        raise SystemExit(1)
    print(f"[guard] PASS：{len(objs)} 条工件通过（{kind}）")


def _selftest() -> None:
    cases = [
        ("合法决策", {"seq": 1, "kind": "adjudicate", "verdict": "attained",
                      "failure_predicate": None, "extra": {"arms": "HIGH"}}, "decision", True),
        ("合法报告", {"verdict": "attained", "report_schema": "mvn-adjudication/0.1",
                      "criteria": [{"id": "C1", "passed": True}]}, "report", True),
        ("顶层逃逸字段", {"seq": 1, "kind": "x", "verdict": "attained",
                          "internal_note": "..."}, "decision", False),
        ("深层内容字段", {"seq": 1, "kind": "x", "verdict": "attained",
                          "extra": {"transcript": "..."}}, "decision", False),
        ("人的评估字段", {"verdict": "attained", "report_schema": "mvn-adjudication/0.1",
                          "recommendations": ["P1"]}, "report", False),
        ("坏 schema 版本", {"verdict": "attained", "report_schema": "mvn-adjudication/0.2"},
         "report", False),
    ]
    fails = 0
    for name, obj, kind, expect_ok in cases:
        r = guard(obj, kind)
        ok = r["ok"] == expect_ok
        fails += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: ok={r['ok']}"
              + (f" 违例={r['violations'][:1]}" if r["violations"] else ""))
    print(f"\nselftest: {len(cases) - fails}/{len(cases)} 通过")
    if fails:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
