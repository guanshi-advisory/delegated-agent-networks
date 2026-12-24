"""判定流水线：S0–S7。

依据：白皮书 V1.2 §3.2 / §3.3 / §3.4 / §3.7；25 号补丁 §二

流水线顺序固定，换一个实现者必须得到同一个裁决。
"""

from __future__ import annotations

import hashlib
import json
from typing import Optional

from .model import (
    Adjudication,
    CommissionSpec,
    Evidence,
    State,
    SubGoal,
    TierClass,
    Verdict,
    Witness,
)
from .predicates import (
    EvidencePackage,
    P_A1,
    P_B7,
    P_D1,
    P_E1,
    admissible,
    eval_claim,
    predicate_registry_hash,
)


# ---------------------------------------------------------------------------
# S4：跨级佐证门（V1.2 五条）
# ---------------------------------------------------------------------------


def cross_level_gate(
    adm: list[Evidence], g: SubGoal, reg
) -> tuple[bool, str]:
    """V1.2 §3.2 + §3.7(a)：达成须满足五条，缺一即 UNK。

    顺序有意：先判"有没有可据层级"（最致命），再判跨级，再判身份，最后判外置性。
    若反过来，"无可据层级"会被 P-C1 先吃掉，triggered 里记录的就不是真实原因。
    """

    # (1) 必须至少有一个可据层级 —— V1.2 新增，最重要
    grounding = [e for e in adm if e.tier_class is TierClass.GROUNDING]
    if not grounding:
        return False, "P-C2"          # NO_GROUNDING_TIER

    # (2) 必须跨级：至少两个不同 level
    if len({e.level for e in adm}) < 2:
        return False, "P-C1"          # SINGLE_TIER

    # (3) 所有签发人必须已钉扎（S1 已过滤，二重保险）
    if any(not reg.is_pinned(e.issuer) for e in adm):
        return False, "P-C5"          # ISSUER_UNREGISTERED

    # (4) 可据层级中至少一个签发人外置于结果
    if not any(reg.role_of(e.issuer) == "third_party" for e in grounding):
        return False, "P-C4"          # NO_EXTERNAL_ISSUER

    # (5) 子目标声明的可据层级必须真实出现
    present = {e.level for e in adm}
    for lv in g.required_grounding_levels:
        if lv not in present:
            return False, "P-C6"      # REQUIRED_GROUNDING_LEVEL_ABSENT

    return True, ""


# ---------------------------------------------------------------------------
# S2–S5：单个子目标
# ---------------------------------------------------------------------------


def eval_subgoal(
    g: SubGoal, pkg: EvidencePackage, reg, drifted_sids: set[str]
) -> tuple[State, list[Witness]]:
    """逐项谓词求值 + 冲突检测 + 跨级门。"""

    adm = admissible(pkg, g.sid, reg)
    if not adm:
        return State.UNK, [Witness("P-A1", {"sid": g.sid,
                                            "need_grounding": list(g.required_grounding_levels)})]

    # 完整性：工作树漂移优先于一切内容判断
    if g.sid in drifted_sids:
        return State.UNK, [Witness("P-B7", {"sid": g.sid})]

    vals: dict[str, bool] = {}
    for e in adm:
        v = eval_claim(g, e)
        if v is not None:
            vals[e.eid] = v

    if not vals:
        return State.UNK, [Witness("P-D1", {"sid": g.sid, "pred": g.predicate_id})]

    # S3 冲突：跨级相反 → 记录本身不清楚，不做多数投票，不做"高级别压制低级别"
    by_eid = {e.eid: e for e in adm if e.eid in vals}
    for e1 in by_eid.values():
        for e2 in by_eid.values():
            if e1.level != e2.level and vals[e1.eid] != vals[e2.eid]:
                return State.UNK, [Witness("P-B1", {"sid": g.sid,
                                                    "a": e1.eid, "b": e2.eid})]

    # S4 跨级门
    if all(vals.values()):
        ok, pid = cross_level_gate(adm, g, reg)
        if not ok:
            return State.UNK, [Witness(pid, {"sid": g.sid,
                                             "levels": sorted({e.level for e in adm}),
                                             "grounding": sorted({e.level for e in adm
                                                                  if e.tier_class is TierClass.GROUNDING})})]
        return State.SAT, []

    if not any(vals.values()):
        return State.UNSAT, []

    # 同级内 T/F 混合
    return State.UNK, [Witness("P-B5", {"sid": g.sid, "vals": vals})]


# ---------------------------------------------------------------------------
# S6：聚合
# ---------------------------------------------------------------------------


def aggregate(vector: dict[str, State]) -> Verdict:
    """由逐项状态聚合为四态。

    与 G2 §1.1.3 修正版有一处**有意偏离**：
        G2 的修正把 (SAT, UNK) 判为 PARTIAL；
        本实现判为 INDETERMINATE。

    理由：PARTIAL 的语义是"部分达成"，它需要知道哪部分未达成。
        UNK 恰恰是"不知道"，不是"未达成"。把 (SAT, UNK) 判成 PARTIAL
        等于把"判不了"静默地读成"部分没做成"——这会让不可定率系统性偏低，
        而不可定率是本次实验的核心指标之一（白皮书 §3.7(b) 第二项）。

        白皮书 §3.3 的立场是"证明的失败不等于证伪"。本实现据此选择：
        只要存在 UNK 且没有任何一项被判定为未达成，整体即不可定。
    """
    states = list(vector.values())
    if not states:
        return Verdict.INDETERMINATE

    if all(s is State.SAT for s in states):
        return Verdict.ATTAINED
    if all(s is State.UNSAT for s in states):
        return Verdict.NOT_ATTAINED

    has_unk = any(s is State.UNK for s in states)
    has_unsat = any(s is State.UNSAT for s in states)
    has_sat = any(s is State.SAT for s in states)

    if has_unk and not has_unsat:
        # 只有 SAT 与 UNK：无法判定整体是否达成
        return Verdict.INDETERMINATE
    if has_sat and has_unsat:
        # 已确定有达成、也确定有未达成 —— 这才是"部分达成"
        return Verdict.PARTIAL
    # 只剩 UNK 与 UNSAT
    return Verdict.PARTIAL if has_unk else Verdict.NOT_ATTAINED


# ---------------------------------------------------------------------------
# 强制二值（F1 臂）
# ---------------------------------------------------------------------------


def force_binary(vector: dict[str, State], rule: str) -> Verdict:
    """F1=B 臂：把四态强制压成二值。

    rule="burden_of_proof"：证据不足 → 未达成（举证责任在受托人）
    rule="charitable"      ：证据不足 → 达成（从宽解释）

    注意（G2 §4.2.2 的结构性发现）：
        burden_of_proof 对"达成集合"没有一阶影响——UNK 从不参与"达成"，
        所以 A 臂与 B1 臂的达成集合完全相同。
        真正检验命题 3.1 的是 charitable 臂（B2）。
    """
    if rule == "burden_of_proof":
        v2 = {k: (State.UNSAT if s is State.UNK else s) for k, s in vector.items()}
    elif rule == "charitable":
        v2 = {k: (State.SAT if s is State.UNK else s) for k, s in vector.items()}
    else:
        raise ValueError(f"unknown binary rule: {rule!r}")

    out = aggregate(v2)
    if out is Verdict.INDETERMINATE:
        raise AssertionError("forced-binary verdict must not be indeterminate")
    return out


# ---------------------------------------------------------------------------
# 主流水线
# ---------------------------------------------------------------------------


def adjudicate(
    pkg: EvidencePackage,
    spec: CommissionSpec,
    reg,
    expected_registry_hash: Optional[str] = None,
) -> Adjudication:
    """S0–S7 全流程。"""

    # S0 规范完整性
    if expected_registry_hash is not None:
        w = P_E1(spec, expected_registry_hash)
        if w:
            return Adjudication(
                verdict=Verdict.INDETERMINATE,
                vector={g.sid: State.UNK for g in spec.subgoals},
                triggered=w,
                primary_predicate="P-E1",
                coverage=0.0,
                spec_hash=_spec_hash(spec),
            )

    # S0.5 完整性：工作树漂移（影响面按 sid 计算）
    drift_witnesses = P_B7(pkg, spec, reg)
    drifted_sids = {w.detail["sid"] for w in drift_witnesses}

    # S1–S5 逐项
    vector: dict[str, State] = {}
    triggered: list[Witness] = list(drift_witnesses)
    for g in spec.subgoals:
        state, ws = eval_subgoal(g, pkg, reg, drifted_sids)
        vector[g.sid] = state
        # P-B7 已在上面记过，避免重复
        triggered.extend(w for w in ws if w.predicate_id != "P-B7")

    # S6 聚合
    verdict = aggregate(vector)

    # S7 输出
    decided = sum(1 for s in vector.values() if s is not State.UNK)
    primary = triggered[0].predicate_id if triggered else None

    return Adjudication(
        verdict=verdict,
        vector=vector,
        triggered=triggered,
        primary_predicate=primary,
        coverage=decided / len(vector) if vector else 0.0,
        spec_hash=_spec_hash(spec),
        evidence_digest=_evidence_digest(pkg),
    )


def _spec_hash(spec: CommissionSpec) -> str:
    payload = {
        "cid": spec.cid,
        "performer": spec.performer,
        "client": spec.client,
        "subgoals": [
            {"sid": g.sid, "pred": g.predicate_id,
             "grounding": list(g.required_grounding_levels),
             "total": g.required_total_levels}
            for g in spec.subgoals
        ],
        "pred_registry": spec.predicate_registry_hash,
        "registry": spec.registry_hash,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def _evidence_digest(pkg: EvidencePackage) -> str:
    items = sorted(
        (e.eid, e.level, e.issuer, e.target, e.claim_key, repr(e.claim_value),
         e.artifact_sha256)
        for e in pkg.evidence
    )
    return hashlib.sha256(repr(items).encode()).hexdigest()
