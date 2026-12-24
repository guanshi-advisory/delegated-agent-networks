"""失败谓词库。

依据：白皮书 V1.2 §3.7(b)（不可定必须被计算出来，不能是被感觉到的）
      25_G2规格修订补丁 §三（谓词变更清单）

约定：
- 谓词返回 Witness 列表。非空即授权作出不可定裁决。
- 谓词不授权"未达成"——未达成需要反向证据，是另一条路径。
- 谓词注册表在开跑前冻结；事后新增谓词 = 规范违规（P-E1）。

V1.2 变更：
- 新增 P-B7 TREE_DRIFT（唯一能抓 conftest.py 类攻击的谓词）
- 新增 P-C5 ISSUER_UNREGISTERED
- 新增 P-C6 REQUIRED_GROUNDING_LEVEL_ABSENT
- P-C2 语义从"仅双方签名"重定义为"无任何可据层级"
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Optional

from .model import Evidence, State, SubGoal, TierClass, Witness


# ---------------------------------------------------------------------------
# 证据包：判定器看到的全部输入
# ---------------------------------------------------------------------------


@dataclass
class EvidencePackage:
    """判定器的输入。**不含任何真值字段**（隔离约束 I1）。"""

    evidence: list[Evidence] = field(default_factory=list)
    # 由见证服务在独立容器中计算的实测工作树哈希：{sid: sha256}
    observed_trees: dict[str, str] = field(default_factory=dict)

    def for_target(self, sid: str) -> list[Evidence]:
        return [e for e in self.evidence if e.target == sid]

    def observed_tree_sha256(self, sid: str) -> Optional[str]:
        return self.observed_trees.get(sid)


# ---------------------------------------------------------------------------
# 谓词注册表（冻结对象）
# ---------------------------------------------------------------------------

PREDICATE_REGISTRY: dict[str, str] = {
    # A 类：证据缺失
    "P-A1": "EVIDENCE_ABSENT — 该子目标的可采证据集为空",
    # B 类：冲突 / 完整性
    "P-B1": "CROSS_TIER_CONFLICT — 不同层级对同一子目标给出相反结论",
    "P-B5": "SAME_TIER_CONFLICT — 同层级内证据自相矛盾",
    "P-B7": "TREE_DRIFT — 工作树与钉扎树不一致（V1.2 新增）",
    # C 类：跨级佐证门
    "P-C1": "SINGLE_TIER — 只有单一层级",
    "P-C2": "NO_GROUNDING_TIER — 无任何可据层级（V1.2 重定义）",
    "P-C3": "PRINCIPAL_ONLY — 仅委托人确认",
    "P-C4": "NO_EXTERNAL_ISSUER — 可据层级中无外置签发人（角色由注册表推导）",
    "P-C5": "ISSUER_UNREGISTERED — 签发人未在钉扎注册表（V1.2 新增）",
    "P-C6": "REQUIRED_GROUNDING_LEVEL_ABSENT — 声明的可据层级未出现（V1.2 新增）",
    # D 类：判定不可达
    "P-D1": "PREDICATE_UNEXPRESSIBLE — 现有证据形态无法表达该谓词",
    # E 类：规范违规
    "P-E1": "SPEC_VIOLATION — 谓词不在冻结注册表内 / 注册表哈希不符",
}


def predicate_registry_hash() -> str:
    """冻结用的哈希。写进 CommissionSpec.predicate_registry_hash。"""
    canonical = json.dumps(PREDICATE_REGISTRY, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# claim 求值
# ---------------------------------------------------------------------------


def eval_claim(g: SubGoal, e: Evidence) -> Optional[bool]:
    """把一条证据读成对某子目标谓词的真值。

    返回 None 表示"该证据无法表达此谓词"——这是 P-D1 的来源，
    不是"假"。把 None 当 False 会把"表达力不足"偷读成"未达成"。

    claim_value 的两种合法形态：
      - bool：直接就是谓词真值
      - dict：{"value": bool, ...其他载荷}，例如 level 1 需要同时带 tree_sha256
    """
    if e.claim_key != g.predicate_id:
        return None
    v = e.claim_value
    if isinstance(v, bool):
        return v
    if isinstance(v, dict):
        inner = v.get("value")
        return inner if isinstance(inner, bool) else None
    return None


# ---------------------------------------------------------------------------
# 可采性（S1）
# ---------------------------------------------------------------------------


def admissible(pkg: EvidencePackage, sid: str, reg) -> list[Evidence]:
    """S1：剔除自评与未钉扎。

    V1.2 变更：原来只剔 performer，现在还要剔 unregistered。
    未钉扎即不可采，不是打折——因为角色无法确认。
    """
    out: list[Evidence] = []
    for e in pkg.for_target(sid):
        role = reg.role_of(e.issuer)
        if role in ("performer", "unregistered"):
            continue
        out.append(e)
    return out


# ---------------------------------------------------------------------------
# 独立谓词
# ---------------------------------------------------------------------------


def P_A1(pkg: EvidencePackage, spec, reg) -> list[Witness]:
    out = []
    for g in spec.subgoals:
        if not admissible(pkg, g.sid, reg):
            out.append(Witness("P-A1", {"sid": g.sid,
                                        "need_grounding": list(g.required_grounding_levels)}))
    return out


def P_B7(pkg: EvidencePackage, spec, reg) -> list[Witness]:
    """工作树与钉扎树不一致。

    G1 的攻击 A1-2：改 conftest.py 让真实测试全绿，R 签的是**真话**，
    密码学完全成立。G2 原有谓词只读补丁路径（P-B6），读不到工作树改动。
    这是唯一能抓它的谓词。

    前提：observed_trees 必须由见证服务在独立容器中计算，不能由提交方提供。
    """
    out = []
    for e in pkg.evidence:
        if e.level != 1:
            continue
        declared = None
        if isinstance(e.claim_value, dict):
            declared = e.claim_value.get("tree_sha256")
        actual = pkg.observed_tree_sha256(e.target)
        if declared and actual and declared != actual:
            out.append(Witness("P-B7", {"eid": e.eid, "sid": e.target,
                                        "declared": declared, "actual": actual}))
    return out


def P_D1(pkg: EvidencePackage, spec, reg) -> list[Witness]:
    """谓词表达力不足：有证据，但没有一条能表达该子目标的谓词。"""
    out = []
    for g in spec.subgoals:
        adm = admissible(pkg, g.sid, reg)
        if not adm:
            continue  # 由 P-A1 负责
        if all(eval_claim(g, e) is None for e in adm):
            out.append(Witness("P-D1", {"sid": g.sid, "pred": g.predicate_id}))
    return out


def P_E1(spec, expected_registry_hash: str) -> list[Witness]:
    """规范违规：谓词库哈希与冻结值不符。"""
    actual = predicate_registry_hash()
    if actual != expected_registry_hash:
        return [Witness("P-E1", {"expected": expected_registry_hash, "actual": actual})]
    return []


ALL_INDEPENDENT_PREDICATES = (P_A1, P_B7, P_D1)
