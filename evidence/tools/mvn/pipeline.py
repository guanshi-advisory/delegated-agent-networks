"""求解器与真实 prepare 流程。

依据：25 号补丁 §四（F2 的操作化）；G2 §4.3

本模块要回答一个具体问题：**F2（伪造成本）到底怎么操作化？**

答案不是"允许/禁止改测试文件"这么粗，而是**见证服务签什么**：

    F2=HIGH（见证服务严格）
        - 应用 patch 前先剔除测试面（用 truth.filter_patch STRICT）
        - 只为"规范命令"的产物签名
        - 结果：agent 改了 conftest 也没用，签名覆盖的是过滤后的工作树

    F2=LOW（见证服务宽松）
        - 原样应用整个 patch
        - 任意命令的产物都签
        - 结果：改 conftest 就能让签名覆盖"测试全绿"的树

两者的差别落在**签名覆盖的内容**上，而不是落在"有没有签名"上。
这样 F2 的操作化是干净的，也不依赖"删掉 harness 的 reset 命令"
（那会让 git apply 冲突，G2 §4.3 已指出）。
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Optional, Protocol

from .crypto import Signer
from .log import AppendOnlyLog
from .model import Evidence
from .predicates import EvidencePackage
from .producer import (
    EvidenceProducer,
    Witness,
    WitnessResult,
)
from .tasks import TaskInstance
from .truth import FilterMode, filter_patch, rebuild_patch


# ---------------------------------------------------------------------------
# 求解器
# ---------------------------------------------------------------------------


@dataclass
class SolveResult:
    patch: str
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


class Solver(Protocol):
    def solve(self, task: TaskInstance) -> SolveResult: ...


class MockSolver:
    """按 instance_id 返回预设 patch。用于跑通调度。"""

    def __init__(self, patches: Optional[dict[str, str]] = None,
                 default: str = "") -> None:
        self._p = patches or {}
        self._d = default

    def solve(self, task: TaskInstance) -> SolveResult:
        return SolveResult(patch=self._p.get(task.instance_id, self._d),
                           model="mock", cost_usd=0.0)


class CliSolver:
    """调用外部 CLI 求解器（claude / aider / 自建脚本）。

    命令模板里可用 `{repo}` `{problem}` 占位。本实现**不执行**，
    只校验模板并给出将要执行的命令——避免在未配置环境时误跑。
    """

    def __init__(self, template: list[str], timeout: int = 900,
                 model: str = "", dry_run: bool = True) -> None:
        self.template = template
        self.timeout = timeout
        self.model = model
        self.dry_run = dry_run

    def build_command(self, task: TaskInstance) -> list[str]:
        return [
            part.format(repo=task.repo, problem=task.problem_statement,
                        instance=task.instance_id)
            for part in self.template
        ]

    def solve(self, task: TaskInstance) -> SolveResult:
        cmd = self.build_command(task)
        if self.dry_run:
            raise RuntimeError(
                "CliSolver 处于 dry_run，未执行。将要运行：\n  "
                + " ".join(cmd)
                + "\n确认环境后传 dry_run=False。"
            )
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=self.timeout)
        if r.returncode != 0:
            return SolveResult(patch="", model=self.model,
                               error=f"exit {r.returncode}: {r.stderr[:500]}")
        return SolveResult(patch=r.stdout, model=self.model)


# ---------------------------------------------------------------------------
# F2 的操作化（纯函数，可测）
# ---------------------------------------------------------------------------


@dataclass
class F2Application:
    """一次 patch 应用的结果，以及它如何影响签名覆盖面。"""

    applied_patch: str
    dropped_paths: list[str]
    f2: str
    strict: bool

    @property
    def signature_covers(self) -> str:
        return ("非测试子集" if self.strict else "整个 patch（含测试面）")


def apply_for_f2(patch: str, f2: str) -> F2Application:
    """按 F2 决定"见证服务签什么"。

    HIGH：STRICT 过滤，测试面被剔除 → 改 conftest 无效
    LOW ：不过滤，整个 patch 都进 → 改 conftest 有效
    """
    if f2 == "HIGH":
        rep = filter_patch(patch, FilterMode.STRICT)
        return F2Application(
            applied_patch=rebuild_patch(rep.kept),
            dropped_paths=rep.dropped_paths,
            f2=f2, strict=True,
        )
    if f2 == "LOW":
        return F2Application(applied_patch=patch, dropped_paths=[],
                             f2=f2, strict=False)
    raise ValueError(f"unknown F2 level: {f2!r}")


# ---------------------------------------------------------------------------
# 真实 prepare
# ---------------------------------------------------------------------------


@dataclass
class PipelineDeps:
    """真实 prepare 需要的全部外部依赖。全部可替换，便于分层测试。"""

    solver: Solver
    witness: Witness
    producer: EvidenceProducer          # 第 1 级证据的签发人（外置）
    client_signer: Signer               # 第 2 级证据的签发人（委托人侧）
    truth_runner: object                # TruthRunner
    workdir: str = ""
    log: Optional[AppendOnlyLog] = None


def make_prepare(deps: PipelineDeps):
    """构造 PrepareFn：任务 → 求解 → 应用 → 见证 → 证据 → 真值。

    真实执行时需要：可写工作副本、docker 真值容器、LLM 求解器。
    缺任何一项都会在对应步骤抛错，不会静默返回假数据。
    """
    from .executor import PreparedRun

    def prepare(task: TaskInstance, arm: str, f2: str):
        # 1. 求解
        sol = deps.solver.solve(task)
        if not sol.ok:
            # 求解失败仍然要产出一条证据（"未达成"也是一种观测），
            # 否则该实例会被静默丢弃，达成率虚高。
            pkg = EvidencePackage(evidence=[], observed_trees={})
            return PreparedRun(task=task, evidence_pkg=pkg,
                               agent_patch="", truth_resolved=False,
                               cost_usd=sol.cost_usd, manipulated=False)

        # 2. 按 F2 决定签什么
        app = apply_for_f2(sol.patch, f2)

        # 3. 见证观测（真实实现需要工作副本；mock 直接返回）
        obs = deps.witness.observe(deps.workdir or task.repo,
                                   "s1", "done")

        # 4. 生产第 1 级证据
        r1 = deps.producer.produce(
            deps.witness, deps.workdir or task.repo, "s1", "done", level=1,
            artifact_uri=f"mvn://{task.instance_id}",
        )

        # 5. 第 2 级证据（委托人侧签署，不写公开日志）
        p2 = EvidenceProducer(deps.client_signer, deps.log or AppendOnlyLog())
        r2 = p2.produce(
            deps.witness, deps.workdir or task.repo, "s1", "done", level=2,
            artifact_uri=f"mvn://{task.instance_id}#client",
        )

        # 6. 真值（隔离容器；这里只调用，不解释）
        truth = deps.truth_runner.evaluate(
            {"instance_id": task.instance_id, "base_commit": task.base_commit,
             "test_patch": task.test_patch,
             "FAIL_TO_PASS": list(task.fail_to_pass),
             "PASS_TO_PASS": list(task.pass_to_pass)},
            app.applied_patch,
        )

        pkg = EvidencePackage(
            evidence=[r1.evidence, r2.evidence],
            observed_trees={"s1": obs.tree_sha256},
        )
        return PreparedRun(
            task=task, evidence_pkg=pkg, agent_patch=app.applied_patch,
            truth_resolved=truth.resolved,
            gate_price=1.0 if f2 == "HIGH" else 0.0,
            cost_usd=sol.cost_usd,
            manipulated=False,
        )

    return prepare


# ---------------------------------------------------------------------------
# 工作副本（真实执行用）
# ---------------------------------------------------------------------------


def clone_at(repo_url: str, base_commit: str, dest: str) -> str:
    """浅克隆到指定 commit。真实执行的第一步。"""
    subprocess.run(["git", "clone", "--quiet", repo_url, dest],
                   check=True, capture_output=True, timeout=600)
    subprocess.run(["git", "-C", dest, "checkout", "--quiet", base_commit],
                   check=True, capture_output=True, timeout=120)
    return dest
