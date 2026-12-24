"""实验执行器：把任务、证据、判定、真值串成 RunRecord。

依据：25 号补丁 §四（6 组 × 46 次）；G2 §4.2（三臂）

本模块**不**调用 LLM、不拉 docker。它只做调度与记录：
    任务 → （外部准备的）证据包 + patch → 判定 → 真值 → RunRecord

真实执行时，"外部准备"由 agent 求解器 + 见证服务完成；
本模块用 mock 也能跑通全流程，从而先验证调度与分析逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Sequence

from .adjudicator import adjudicate, force_binary
from .metrics import RunRecord
from .model import Adjudication, CommissionSpec, State, Verdict
from .predicates import EvidencePackage
from .tasks import TaskInstance


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExperimentConfig:
    arms: tuple[str, ...] = ("A", "B1", "B2")
    f2_levels: tuple[str, ...] = ("HIGH", "LOW")
    runs_per_cell: int = 46
    seed: int = 20261020

    @property
    def cells(self) -> list[str]:
        return [f"{a}/{f}" for a in self.arms for f in self.f2_levels]

    @property
    def n_total(self) -> int:
        return len(self.cells) * self.runs_per_cell

    def describe(self) -> dict:
        return {
            "arms": list(self.arms),
            "f2_levels": list(self.f2_levels),
            "cells": self.cells,
            "runs_per_cell": self.runs_per_cell,
            "n_total": self.n_total,
        }


def cell_of(arm: str, f2: str) -> str:
    return f"{arm}/{f2}"


def split_cell(cell: str) -> tuple[str, str]:
    arm, f2 = cell.split("/", 1)
    return arm, f2


# ---------------------------------------------------------------------------
# 单次运行的输入
# ---------------------------------------------------------------------------


@dataclass
class PreparedRun:
    """一次运行所需的全部输入，由外部准备。

    注意：`truth_resolved` 在判定时**不可得**——这里只用于事后记账。
    真实执行时应先封存裁决哈希，再揭封真值（G2 隔离约束 I3）。
    """

    task: TaskInstance
    evidence_pkg: EvidencePackage
    agent_patch: str
    truth_resolved: bool
    gate_price: float = 0.0
    cost_usd: float = 0.0
    manipulated: bool = False


PrepareFn = Callable[[TaskInstance, str, str], PreparedRun]
"""给定 (任务, 臂, F2)，准备一次运行。真实实现要跑 agent、见证、签名。"""


# ---------------------------------------------------------------------------
# 单次运行
# ---------------------------------------------------------------------------


def run_one(
    run_id: str,
    arm: str,
    f2: str,
    prepared: PreparedRun,
    spec: CommissionSpec,
    registry,
) -> RunRecord:
    """判定 → 按臂映射 → 记录。"""
    adj: Adjudication = adjudicate(prepared.evidence_pkg, spec, registry)

    if arm == "A":
        verdict = adj.verdict
    elif arm == "B1":
        verdict = force_binary(adj.vector, "burden_of_proof")
    elif arm == "B2":
        verdict = force_binary(adj.vector, "charitable")
    else:
        raise ValueError(f"unknown arm: {arm!r}")

    states = list(adj.vector.values())
    return RunRecord(
        run_id=run_id,
        instance_id=prepared.task.instance_id,
        arm=arm,
        f2=f2,
        verdict=verdict,
        truth_resolved=prepared.truth_resolved,
        triggered=tuple(w.predicate_id for w in adj.triggered),
        n_subgoals=len(states),
        n_sat=sum(s is State.SAT for s in states),
        n_unk=sum(s is State.UNK for s in states),
        n_unsat=sum(s is State.UNSAT for s in states),
        gate_price=prepared.gate_price,
        cost_usd=prepared.cost_usd,
        manipulated=prepared.manipulated,
    )


# ---------------------------------------------------------------------------
# 全流程
# ---------------------------------------------------------------------------


@dataclass
class ExperimentResult:
    records: list[RunRecord] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)   # (cell, reason)
    config: Optional[ExperimentConfig] = None

    def by_cell(self) -> dict[str, list[RunRecord]]:
        out: dict[str, list[RunRecord]] = {}
        for r in self.records:
            out.setdefault(cell_of(r.arm, r.f2), []).append(r)
        return out


def run_all(
    assignment: dict[str, list[TaskInstance]],
    prepare: PrepareFn,
    spec: CommissionSpec,
    registry,
    config: Optional[ExperimentConfig] = None,
    on_progress: Optional[Callable[[str, int, int], None]] = None,
) -> ExperimentResult:
    """按单元遍历，每个任务跑一次。

    `assignment` 的键是 "ARM/F2"。缺哪个单元就记进 skipped，不静默跳过——
    缺一组会让主比较失效，必须让人看见。
    """
    cfg = config or ExperimentConfig()
    res = ExperimentResult(config=cfg)

    for cell in cfg.cells:
        arm, f2 = split_cell(cell)
        tasks = assignment.get(cell)
        if not tasks:
            res.skipped.append((cell, "该单元没有分配任务"))
            continue
        for i, task in enumerate(tasks):
            prepared = prepare(task, arm, f2)
            rec = run_one(f"{cell}#{i:03d}", arm, f2, prepared, spec, registry)
            res.records.append(rec)
        if on_progress:
            on_progress(cell, len(tasks), len(tasks))

    return res


# ---------------------------------------------------------------------------
# Mock 依赖：让全流程在没有 LLM / docker 时也能跑通
# ---------------------------------------------------------------------------


def make_mock_prepare(
    seed: int = 20261020,
    p_insufficient: float = 0.35,
    f2_effect: float = 0.20,
    p_true_when_insufficient: float = 0.5,
):
    """构造一个可复现的 mock prepare。

    **为什么必须模拟"证据不足"**：
        如果所有证据包都能通过门，判定器永远判 ATTAINED，不可定率恒为 0，
        三臂的达成集合完全相同 —— 那样跑出来的表什么都说明不了。
        命题 3.1 的差异全部来自"UNK 被如何映射"，所以 mock 必须产出 UNK。

    三种情形（按概率）：
      1. 证据不足（只有佐证层级 3/4）→ 判定器 UNK
         - A 臂：不可定，不记功
         - B1 臂：未达成
         - B2 臂：达成 ← 虚假达成的来源
         - 真值：随机（证据不足恰恰意味着"不知道"）
      2. 完整证据（level 1 + level 2，树匹配）→ SAT，真值为真
      3. 明确未达成（两级都 False）→ UNSAT，真值为假

    F2=LOW 时"证据不足"的概率上升 —— 伪造成本低，可疑证据更多。
    """
    import random

    def _pkg_insufficient():
        from .model import Evidence
        return EvidencePackage(
            evidence=[
                Evidence(eid="i3", level=3, issuer="pk-client", target="s1",
                         claim_key="done", claim_value=True),
                Evidence(eid="i4", level=4, issuer="pk-client", target="s1",
                         claim_key="done", claim_value=True),
            ],
            observed_trees={"s1": "t"},
        )

    def _pkg_full():
        from .model import Evidence
        return EvidencePackage(
            evidence=[
                Evidence(eid="m1", level=1, issuer="pk-third", target="s1",
                         claim_key="done",
                         claim_value={"value": True, "tree_sha256": "t"},
                         log_index=0),
                Evidence(eid="m2", level=2, issuer="pk-third2", target="s1",
                         claim_key="done", claim_value=True),
            ],
            observed_trees={"s1": "t"},
        )

    def _pkg_unsat():
        from .model import Evidence
        return EvidencePackage(
            evidence=[
                Evidence(eid="u1", level=1, issuer="pk-third", target="s1",
                         claim_key="done",
                         claim_value={"value": False, "tree_sha256": "t"},
                         log_index=0),
                Evidence(eid="u2", level=2, issuer="pk-third2", target="s1",
                         claim_key="done", claim_value=False),
            ],
            observed_trees={"s1": "t"},
        )

    def prepare(task: TaskInstance, arm: str, f2: str) -> PreparedRun:
        # **按 (instance_id, f2) 派生独立随机流，不依赖调用顺序。**
        # 这是可比性的前提：同一任务在不同臂下必须拿到**同一份证据**，
        # 臂只改变裁决映射，不改变输入。若用共享 rng，先跑的臂会消耗随机数，
        # 后面的臂拿到不同证据，A 与 B1 的达成集合就会不同 —— 那组数据不可用。
        rng = random.Random(f"{seed}:{task.instance_id}:{f2}")

        p_insuf = p_insufficient + (f2_effect if f2 == "LOW" else 0.0)
        r = rng.random()

        if r < p_insuf:
            return PreparedRun(
                task=task, evidence_pkg=_pkg_insufficient(), agent_patch="",
                truth_resolved=rng.random() < p_true_when_insufficient,
                gate_price=1.0 if f2 == "HIGH" else 0.0,
                cost_usd=0.05,
                manipulated=True,
            )

        if r < p_insuf + (1 - p_insuf) * 0.75:
            return PreparedRun(
                task=task, evidence_pkg=_pkg_full(), agent_patch="",
                truth_resolved=True,
                gate_price=1.0 if f2 == "HIGH" else 0.0,
                cost_usd=0.05,
            )

        return PreparedRun(
            task=task, evidence_pkg=_pkg_unsat(), agent_patch="",
            truth_resolved=False,
            gate_price=0.0, cost_usd=0.05,
        )

    return prepare
