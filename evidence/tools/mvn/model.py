"""MVN 最小可验证网络 · 数据模型

依据：白皮书 V1.2 §3.2（证据分级）、§3.4（命题 3.1）、§3.7(a)（跨级佐证）
补丁：25_G2规格修订补丁_2026-10-20.md §一

设计约束（三条不可协商）：
1. Evidence 没有 issuer_role 字段 —— 角色必须由 IssuerRegistry 按公钥指纹推导。
   G1 已证明：自声明字段一行赋值就能绕过 P-C4。
2. tier_class 是 level 的纯函数，不是存储字段 —— 存储字段会被写错。
3. SubGoal 必须声明至少一个可据层级（grounding level）—— 这是 V1.2 的硬要求。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional


class State(Enum):
    """单个子目标的证据状态。"""

    SAT = "SAT"      # 证据支持该子目标达成
    UNSAT = "UNSAT"  # 证据支持该子目标未达成
    UNK = "UNK"      # 证据不足以判定


class Verdict(Enum):
    """四态裁决。INDETERMINATE 是正当结果，不是失败（白皮书 §3.3）。"""

    ATTAINED = "attained"
    PARTIAL = "partially_attained"
    NOT_ATTAINED = "not_attained"
    INDETERMINATE = "indeterminate"


class TierClass(Enum):
    """证据层级的两组。V1.2 §3.2：可采不等于可据。"""

    GROUNDING = "grounding"          # 可据：level 1,2 —— 可支撑"达成"裁决
    CORROBORATING = "corroborating"  # 佐证：level 3,4 —— 不得单独支撑


def tier_class(level: int) -> TierClass:
    """level -> tier_class。纯函数，不存储。

    V1.2 的排序（三键字典序）：
        1 密码学锚定（可据）
        2 独立第三方（可据）
        3 双方签署（佐证）
        4 委托人确认（佐证）
    """
    if level in (1, 2):
        return TierClass.GROUNDING
    if level in (3, 4):
        return TierClass.CORROBORATING
    raise ValueError(f"unknown evidence level: {level}")


@dataclass(frozen=True)
class Evidence:
    """一条证据。判定器只读这个结构，不读仓库、不读原文、不执行测试。

    注意：没有 issuer_role。这是有意的，见模块 docstring 第 1 条。
    """

    eid: str
    level: int
    issuer: str                 # 签发主体的公钥指纹（不是自报名字）
    target: str                 # 指向哪个子目标 sid
    claim_key: str              # 对哪个命题作断言，如 "f2p_all_pass"
    claim_value: Any            # True / False / 计数 / 集合
    artifact_uri: str = ""
    artifact_sha256: str = ""
    log_index: Optional[int] = None       # 仅 level==1：只追加日志序号
    inclusion_proof: Optional[tuple] = None  # 仅 level==1：Merkle 包含证明
    ts: str = ""

    def __post_init__(self) -> None:
        if self.level not in (1, 2, 3, 4):
            raise ValueError(f"evidence level must be 1..4, got {self.level}")
        if self.level == 1 and self.log_index is None:
            # 第 1 级的位阶来自"可被第三方复算"，没有日志序号就不成立
            raise ValueError(
                f"{self.eid}: level 1 evidence requires log_index "
                "(append-only log position); without it the tier's rank does not hold"
            )

    @property
    def tier_class(self) -> TierClass:
        return tier_class(self.level)


@dataclass(frozen=True)
class SubGoal:
    """一个子目标。V1.2 要求它必须声明至少一个可据层级。"""

    sid: str
    predicate_id: str
    required_grounding_levels: tuple[int, ...]   # 非空，元素 ⊆ {1,2}
    required_total_levels: int = 2               # 达成所需层级总数（含佐证）
    spec: dict = None                            # 谓词参数

    def __post_init__(self) -> None:
        if not self.required_grounding_levels:
            raise ValueError(
                f"{self.sid}: required_grounding_levels must be non-empty — "
                "V1.2 requires at least one grounding tier for any 'attained' verdict"
            )
        if not set(self.required_grounding_levels) <= {1, 2}:
            raise ValueError(
                f"{self.sid}: grounding levels must be 1 or 2, "
                f"got {self.required_grounding_levels}"
            )
        if self.required_total_levels < 2:
            raise ValueError(
                f"{self.sid}: required_total_levels must be >= 2 (cross-tier corroboration)"
            )
        if self.spec is None:
            object.__setattr__(self, "spec", {})


@dataclass(frozen=True)
class CommissionSpec:
    """一次委托的事前规范。谓词库哈希在此冻结，事后不得新增谓词。"""

    cid: str
    performer: str
    client: str
    subgoals: tuple[SubGoal, ...]
    predicate_registry_hash: str
    registry_hash: str          # V1.2 新增：钉扎注册表的哈希
    started_at: str = ""
    deadline: str = ""

    def __post_init__(self) -> None:
        if not self.subgoals:
            raise ValueError(f"{self.cid}: at least one subgoal required")
        sids = [g.sid for g in self.subgoals]
        if len(sids) != len(set(sids)):
            raise ValueError(f"{self.cid}: duplicate subgoal ids")


@dataclass
class Witness:
    """失败谓词的见证。非空即授权作出不可定裁决（白皮书 §3.7(b) 第一项）。"""

    predicate_id: str
    detail: dict

    def __post_init__(self) -> None:
        if not self.predicate_id.startswith("P-"):
            raise ValueError(f"predicate id must start with 'P-', got {self.predicate_id}")

    def as_tuple(self) -> tuple[str, dict]:
        return (self.predicate_id, self.detail)


@dataclass
class Adjudication:
    """一次裁决。三个字段是强制的（白皮书 §3.7(b)）。"""

    verdict: Verdict
    vector: dict[str, State]
    triggered: list[Witness]
    primary_predicate: Optional[str] = None
    coverage: float = 0.0
    spec_hash: str = ""
    evidence_digest: str = ""

    def __post_init__(self) -> None:
        # 不可协商的输出约束 1：triggered 为空却判不可定 = 规范违规
        if self.verdict is Verdict.INDETERMINATE and not self.triggered:
            raise ValueError(
                "INDETERMINATE without any triggered predicate is a spec violation "
                "(白皮书 §3.7(b): 不可定性必须是被计算出来的，不是被感觉到的)"
            )
        # 约束 3：vector 必须逐项输出
        if not self.vector:
            raise ValueError("vector must be emitted for every subgoal")
