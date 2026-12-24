"""MVN 最小可验证网络 · 判定器实现

对应文档：
  白皮书_ZH_委托式智能体网络_2026-10-18.md  V1.2  §3.2 / §3.3 / §3.4 / §3.7
  25_G2规格修订补丁_2026-10-20.md

快速开始：
    from mvn import adjudicate, Evidence, EvidencePackage, IssuerRegistry, SubGoal, CommissionSpec

验收（补丁 §七 的五步）：
    python -m pytest tests/ -v
"""

from .adjudicator import adjudicate, aggregate, cross_level_gate, eval_subgoal, force_binary
from .model import (
    Adjudication,
    CommissionSpec,
    Evidence,
    State,
    SubGoal,
    TierClass,
    Verdict,
    Witness,
    tier_class,
)
from .predicates import (
    PREDICATE_REGISTRY,
    EvidencePackage,
    admissible,
    predicate_registry_hash,
)
from .registry import IssuerRegistry
from .runner import (
    IsolationCheck,
    MockRunner,
    SubprocessRunner,
    TruthPlan,
    build_truth_plan,
    check_isolation,
)
from .truth import (
    FilterMode,
    FilterReport,
    PatchFile,
    TruthResult,
    classify_path,
    filter_patch,
    is_test_path,
    keep_in_truth,
    leak_check,
    rebuild_patch,
    split_patch,
)

__all__ = [
    "adjudicate",
    "aggregate",
    "cross_level_gate",
    "eval_subgoal",
    "force_binary",
    "Adjudication",
    "CommissionSpec",
    "Evidence",
    "State",
    "SubGoal",
    "TierClass",
    "Verdict",
    "Witness",
    "tier_class",
    "PREDICATE_REGISTRY",
    "EvidencePackage",
    "admissible",
    "predicate_registry_hash",
    "IssuerRegistry",
    # 真值通道
    "FilterMode",
    "FilterReport",
    "PatchFile",
    "TruthResult",
    "classify_path",
    "filter_patch",
    "is_test_path",
    "keep_in_truth",
    "leak_check",
    "rebuild_patch",
    "split_patch",
    "IsolationCheck",
    "MockRunner",
    "SubprocessRunner",
    "TruthPlan",
    "build_truth_plan",
    "check_isolation",
]
