"""规范 schema 强校验（协议 v0.13 的工程化落地）。

问题背景：A（独立规范方）交付的 spec.json 在字段命名上多次不一致——
`type`/`kind`、`statement`/`excluded`、`boundary`/`boundary_id`、
`output`/`observed_defect`、ID 带文件前缀/不带。平台此前靠手工归一化修补，
这引入了**自由裁量**（平台判断"怎么改"而非"按契约改"）。

本模块把"同义字段集"与"结构约束"写成显式契约：
  - 平台的行为从"我判断"变为"按 SCHEMA 映射"，每一步可审计；
  - 无法映射（缺必需字段）时明确拒绝，而不是平台补一个。

用法：
    python spec_schema.py <spec.json>              # 校验（只报告）
    python spec_schema.py <spec.json> --autofix    # 校验 + 按契约机械归一化并写回
    python spec_schema.py --selftest               # 自检

零依赖（不引 jsonschema），手写校验。
"""
from __future__ import annotations

import json
import sys

# ---------------------------------------------------------------- 契约定义

# 顶层必需字段
TOP_REQUIRED = ["criteria", "boundaries", "boundary_receipts",
                "f2p_ids", "heldout_ids", "p2p_ids"]

# 判据：必需字段 + 至少一个测试 ID 组
CRITERION_REQUIRED = ["id", "falsifiable_form", "rationale"]
CRITERION_TEST_GROUPS = [["f2p_test_ids"], ["heldout_test_ids"]]
CRITERION_OPTIONAL_TYPES = {"guard": bool}

# 边界：同义字段组（组内任一存在即可，autofix 统一为第一个名字）
BOUNDARY_SYNONYMS = {
    "type": ["type", "kind"],
    "statement": ["statement", "excluded"],
}
BOUNDARY_REQUIRED = ["id"]
BOUNDARY_REQUIRED_GROUPS = ["type", "statement"]

# 回执：同义字段组 + 必需
RECEIPT_SYNONYMS = {
    "boundary_id": ["boundary_id", "boundary"],
    "observed_defect": ["observed_defect", "output", "method"],
    "observed_fixed": ["observed_fixed", "verdict"],
}
RECEIPT_REQUIRED = ["id", "claim", "command"]
RECEIPT_REQUIRED_GROUPS = ["boundary_id", "observed_defect", "observed_fixed"]

# ID 字段（需去文件前缀）
ID_FIELDS = ["f2p_ids", "heldout_ids", "guard_ids"]


def bare(x: str) -> str:
    return x.split("::")[-1]


def _pick(d: dict, group: list[str]):
    """从同义组中取第一个存在的值，返回 (规范名, 值) 或 (规范名, None)。"""
    canon = group[0]
    for name in group:
        if name in d and d[name] not in (None, ""):
            return canon, d[name]
    return canon, None


def check(spec: dict) -> tuple[list[str], list[str], dict]:
    """校验并生成归一化后的副本。

    返回 (errors, fixes, normalized)：
      errors —— 违反契约、无法机械修复的问题（平台不得自行补）
      fixes  —— 可机械归一化的项（记录动作，供审计）
    """
    errors: list[str] = []
    fixes: list[str] = []
    norm = json.loads(json.dumps(spec))  # deep copy

    # 1) 顶层必需
    for k in TOP_REQUIRED:
        if k not in norm:
            errors.append(f"顶层缺必需字段：{k}")

    # 2) ID 字段去前缀 + 一致性检查
    for k in ID_FIELDS:
        ids = norm.get(k)
        if not isinstance(ids, list):
            continue
        has_prefix = [x for x in ids if "::" in str(x)]
        if has_prefix and len(has_prefix) != len(ids):
            errors.append(f"{k} 混合格式：{len(has_prefix)}/{len(ids)} 条带文件前缀，"
                          f"契约要求同字段内一致")
        new = [bare(str(x)) for x in ids]
        if new != ids:
            norm[k] = new
            fixes.append(f"{k}：去文件前缀（{len(ids)} 条）")

    # 3) 判据
    for i, c in enumerate(norm.get("criteria") or []):
        cid = c.get("id") or f"criteria[{i}]"
        for f in CRITERION_REQUIRED:
            if not c.get(f):
                errors.append(f"判据 {cid} 缺必需字段 {f}")
        if not any(c.get(g[0]) for g in CRITERION_TEST_GROUPS):
            errors.append(f"判据 {cid} 未挂任何测试（f2p_test_ids / heldout_test_ids 皆空）")
        if "guard" not in c:
            c["guard"] = False
            fixes.append(f"判据 {cid}：补 guard=false")
        elif not isinstance(c["guard"], bool):
            errors.append(f"判据 {cid} 的 guard 不是布尔值")
        # 判据内的测试 ID 去前缀
        for g in CRITERION_TEST_GROUPS:
            key = g[0]
            if isinstance(c.get(key), list):
                new = [bare(str(x)) for x in c[key]]
                if new != c[key]:
                    c[key] = new
                    fixes.append(f"判据 {cid}：{key} 去前缀")

    # 4) 边界：同义映射
    for i, b in enumerate(norm.get("boundaries") or []):
        bid = b.get("id") or f"boundaries[{i}]"
        for f in BOUNDARY_REQUIRED:
            if not b.get(f):
                errors.append(f"边界 {bid} 缺必需字段 {f}")
        for group in BOUNDARY_SYNONYMS.values():
            canon, val = _pick(b, group)
            if val is None:
                continue
            if canon not in b or b.get(canon) in (None, ""):
                b[canon] = val
                fixes.append(f"边界 {bid}：{group} 同义映射 → {canon}")
        for canon in BOUNDARY_REQUIRED_GROUPS:
            if not b.get(canon):
                errors.append(f"边界 {bid} 缺必需项 {canon}（同义组 {BOUNDARY_SYNONYMS[canon]}）")

    # 5) 回执：同义映射
    for i, r in enumerate(norm.get("boundary_receipts") or []):
        rid = r.get("id") or f"receipts[{i}]"
        for f in RECEIPT_REQUIRED:
            if not r.get(f):
                errors.append(f"回执 {rid} 缺必需字段 {f}")
        for group in RECEIPT_SYNONYMS.values():
            canon, val = _pick(r, group)
            if val is None:
                continue
            if canon not in r or r.get(canon) in (None, ""):
                r[canon] = val
                fixes.append(f"回执 {rid}：{group} 同义映射 → {canon}")
        for canon in RECEIPT_REQUIRED_GROUPS:
            if not r.get(canon):
                errors.append(f"回执 {rid} 缺必需项 {canon}（同义组 {RECEIPT_SYNONYMS[canon]}）")

    # 6) 交叉引用完整性
    boundary_ids = {b.get("id") for b in (norm.get("boundaries") or [])}
    for r in (norm.get("boundary_receipts") or []):
        bid = r.get("boundary_id")
        if bid and bid not in boundary_ids:
            errors.append(f"回执 {r.get('id')} 指向不存在的边界 {bid}")

    all_ids = set(norm.get("f2p_ids") or []) | set(norm.get("heldout_ids") or [])
    for c in (norm.get("criteria") or []):
        for g in CRITERION_TEST_GROUPS:
            for t in (c.get(g[0]) or []):
                if t not in all_ids:
                    errors.append(f"判据 {c.get('id')} 引用的测试 {t} 不在 f2p_ids/heldout_ids 中")

    # 7) guard_ids ⊆ f2p_ids ∪ heldout_ids
    for g in (norm.get("guard_ids") or []):
        if g not in all_ids:
            errors.append(f"guard_ids 中的 {g} 不在 f2p_ids/heldout_ids 中")

    return errors, fixes, norm


def _selftest() -> None:
    cases = []

    # 合法：同义字段齐全
    good = {
        "criteria": [{"id": "C1", "falsifiable_form": "x", "rationale": "y",
                      "f2p_test_ids": ["tests/a.py::test_c1"], "guard": False}],
        "boundaries": [{"id": "B1", "type": "排除", "statement": "z", "reason": "r"}],
        "boundary_receipts": [{"id": "R1", "boundary_id": "B1", "claim": "c",
                               "command": "cmd", "observed_defect": "d",
                               "observed_fixed": "f"}],
        "f2p_ids": ["test_c1"], "heldout_ids": [], "p2p_ids": ["test_p"],
        "guard_ids": [],
    }
    cases.append(("合法规范", good, True, 0))

    # 不合规：判据缺 rationale
    bad1 = json.loads(json.dumps(good))
    bad1["criteria"][0].pop("rationale")
    cases.append(("判据缺 rationale", bad1, False, 1))

    # 可修复：同义字段（kind/excluded、boundary/output/verdict）
    fix1 = json.loads(json.dumps(good))
    fix1["boundaries"] = [{"id": "B1", "kind": "排除", "excluded": "z", "reason": "r"}]
    fix1["boundary_receipts"] = [{"id": "R1", "boundary": "B1", "claim": "c",
                                  "command": "cmd", "output": "d", "verdict": "f"}]
    cases.append(("同义字段可修复", fix1, True, 0))

    # 不合规：混合 ID 格式
    bad2 = json.loads(json.dumps(good))
    bad2["f2p_ids"] = ["tests/a.py::test_c1", "test_c2"]
    bad2["criteria"][0]["f2p_test_ids"] = ["test_c1", "test_c2"]
    cases.append(("混合 ID 格式", bad2, False, 1))

    # 不合规：回执指向不存在的边界
    bad3 = json.loads(json.dumps(good))
    bad3["boundary_receipts"][0]["boundary_id"] = "B9"
    cases.append(("回执指向不存在的边界", bad3, False, 1))

    # 不合规：判据引用的测试不在 ID 清单
    bad4 = json.loads(json.dumps(good))
    bad4["f2p_ids"] = ["test_other"]
    cases.append(("判据引用不在清单的测试", bad4, False, 1))

    ok_all = True
    for name, spec, expect_ok, expect_err in cases:
        errs, fixes, _ = check(spec)
        got_ok = not errs
        status = "PASS" if (got_ok == expect_ok and len(errs) >= expect_err) else "FAIL"
        if status == "FAIL":
            ok_all = False
        print(f"  [{status}] {name}: errors={len(errs)} fixes={len(fixes)}")
        if status == "FAIL":
            for e in errs:
                print(f"        ! {e}")
    print(f"\nselftest: {'PASS' if ok_all else 'FAIL'}（{len(cases)} 例）")
    sys.exit(0 if ok_all else 1)


def main() -> None:
    if "--selftest" in sys.argv:
        _selftest()
        return
    path = sys.argv[1]
    autofix = "--autofix" in sys.argv
    spec = json.load(open(path, encoding="utf-8"))
    errs, fixes, norm = check(spec)

    print(f"[schema] {path}")
    if fixes:
        print(f"  可机械归一化 {len(fixes)} 项：")
        for f in fixes[:20]:
            print(f"    ~ {f}")
        if len(fixes) > 20:
            print(f"    … 共 {len(fixes)} 项")
    if errs:
        print(f"  违反契约 {len(errs)} 项（平台不得自行补）：")
        for e in errs[:20]:
            print(f"    ! {e}")
        if len(errs) > 20:
            print(f"    … 共 {len(errs)} 项")

    if errs:
        print("[schema] FAIL —— 须退回 A 修正，不得由平台补")
        sys.exit(1)

    if autofix and fixes:
        prev = norm.get("platform_normalization") or ""
        norm["platform_normalization"] = (
            prev + (" " if prev else "") +
            "平台侧按 schema 契约机械归一化：" + "；".join(fixes) + "。判据内容零改动。")
        json.dump(norm, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[schema] PASS，已写回（{len(fixes)} 项归一化）")
    else:
        print(f"[schema] PASS{'（有 ' + str(len(fixes)) + ' 项可归一化，未写回）' if fixes else ''}")


if __name__ == "__main__":
    main()
