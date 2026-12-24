"""Q-01 的 L1/L2 判定 lint（判定模型 §2.2 / §3.2 的实现）。

用法：
    python q01_lint.py l1  <report.json>
    python q01_lint.py sow <sow.json>

输出：逐条 PASS/FAIL + 四态结论（attained / partially_attained / not_attained）。
不判"判断对不对"，只判"结构是否可核"——这是判定模型 §5 的分工边界。
"""

from __future__ import annotations

import json
import re
import sys

SOURCE_TYPES = {"系统导出", "截图", "访谈记录", "第三方报告"}
DIRECTIONS = {"up", "down", "not_down"}
VAGUE = ["视情况", "结合实际", "因人而异", "具体情况具体分析", "看情况"]
NON_PERSON = ["团队", "平台", "我们", "公司", "项目组", "TBD", ""]


def _s(v) -> str:
    return v.strip() if isinstance(v, str) else ("" if v is None else str(v))


def lint_l1(rep: dict) -> dict:
    checks = []

    def add(ok, item, why=""):
        checks.append({"item": item, "ok": bool(ok), "why": why})

    scope = rep.get("scope") or {}
    add(isinstance(scope.get("examined"), list) and scope["examined"],
        "scope.examined", "须列出实际检查的环节")
    add(isinstance(scope.get("not_examined"), list),
        "scope.not_examined", "须显式声明未检查的环节（可为空列表，但字段必须在）")

    facts = rep.get("facts") or []
    add(bool(facts), "facts", "至少一条事实主张")
    for i, f in enumerate(facts):
        miss = [k for k in ("metric", "value", "unit", "source_type",
                            "source_ref", "observed_at") if not _s(f.get(k))]
        add(not miss, f"facts[{i}]", f"缺字段 {miss}" if miss else "")
        add(f.get("source_type") in SOURCE_TYPES, f"facts[{i}].source_type",
            f"须属 {sorted(SOURCE_TYPES)}")

    judgments = rep.get("judgments") or []
    add(bool(judgments), "judgments", "至少一条判断（该不该做）")
    hard_fail = False
    for i, j in enumerate(judgments):
        claim, fals, owner = _s(j.get("claim")), _s(j.get("falsifier")), _s(j.get("owner"))
        add(bool(claim), f"judgments[{i}].claim", "断言不可为空")
        vague = any(v in fals for v in VAGUE) or len(fals) < 8
        add(bool(fals) and not vague, f"judgments[{i}].falsifier",
            "须写明确切的可观测证伪条件（禁止'视情况'类表述）" if vague else
            ("缺证伪条件" if not fals else ""))
        if vague or not fals:
            hard_fail = True
        add(owner not in NON_PERSON, f"judgments[{i}].owner",
            "须挂具名判断力供给方（不得为团队/平台）")
        if owner in NON_PERSON:
            hard_fail = True
        ev = j.get("evidence") or []
        add(bool(ev), f"judgments[{i}].evidence", "至少一条证据")
        for k, e in enumerate(ev):
            miss = [x for x in ("type", "source", "timestamp") if not _s(e.get(x))]
            add(not miss, f"judgments[{i}].evidence[{k}]",
                f"缺字段 {miss}" if miss else "")

    failed = [c for c in checks if not c["ok"]]
    if not judgments or hard_fail:
        verdict = "not_attained"
    elif failed:
        verdict = "partially_attained"
    else:
        verdict = "attained"
    return {"kind": "L1", "verdict": verdict, "checks": checks,
            "failed": len(failed), "total": len(checks)}


def lint_sow(sow: dict) -> dict:
    checks = []

    def add(ok, item, why=""):
        checks.append({"item": item, "ok": bool(ok), "why": why})

    v = sow.get("vendor") or {}
    for k in ("legal_name", "contact"):
        add(bool(_s(v.get(k))), f"vendor.{k}", "实施方须有法人主体与对接人")

    crit = sow.get("criteria") or []
    add(bool(crit), "criteria", "至少一条验收标准")
    for i, c in enumerate(crit):
        miss = [k for k in ("metric", "source", "direction", "threshold", "window")
                if c.get(k) in (None, "", [])]
        add(not miss, f"criteria[{i}]", f"缺要素 {miss}" if miss else "")
        add(c.get("direction") in DIRECTIONS, f"criteria[{i}].direction",
            f"须属 {sorted(DIRECTIONS)}")
        thr = c.get("threshold")
        add(isinstance(thr, (int, float)) or (isinstance(thr, str) and re.search(r"\d", thr)),
            f"criteria[{i}].threshold", "阈值须可数值化")

    sig = sow.get("signatures") or {}
    add(bool(_s(sig.get("principal"))), "signatures.principal", "委托人未签")
    add(bool(_s(sig.get("vendor"))), "signatures.vendor", "实施方未签")

    disc = sow.get("disclosures") or {}
    add(isinstance(disc.get("commission"), bool), "disclosures.commission",
        "须明确是否从实施方获得佣金（布尔值）")
    if disc.get("commission") is True:
        add(bool(_s(disc.get("details"))), "disclosures.details", "有佣金须写明细")

    failed = [c for c in checks if not c["ok"]]
    hard = (not crit) or (not _s(sig.get("principal"))) or (not _s(sig.get("vendor"))) \
        or (disc.get("commission") is True and not _s(disc.get("details")))
    if hard:
        verdict = "not_attained"
    elif failed:
        verdict = "partially_attained"
    else:
        verdict = "attained"
    return {"kind": "L2", "verdict": verdict, "checks": checks,
            "failed": len(failed), "total": len(checks)}


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    kind, path = sys.argv[1], sys.argv[2]
    data = json.load(open(path, encoding="utf-8"))
    res = lint_l1(data) if kind == "l1" else lint_sow(data)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"\n[{res['kind']}] {res['verdict']}（{res['total'] - res['failed']}/"
          f"{res['total']} 通过）", file=sys.stderr)


if __name__ == "__main__":
    main()
