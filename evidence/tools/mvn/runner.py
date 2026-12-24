"""真值执行器。

依据：G2 §4.4（真值隔离 I1–I4）；25 号补丁 §六

本模块只做两件事：
  1. 构造真值容器内的命令序列（可审计，不依赖 docker）
  2. 提供 TruthRunner 接口，Mock 实现用于测试，Subprocess 实现留给有 docker 的环境

不在这里做的事：真的拉镜像、跑测试。那需要 docker 与网络，
且单次运行数分钟——属于执行层，不属于本层。
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass
from typing import Optional, Protocol

from .truth import FilterMode, TruthResult, filter_patch, rebuild_patch


# ---------------------------------------------------------------------------
# 命令构造（可审计）
# ---------------------------------------------------------------------------


@dataclass
class TruthPlan:
    """真值容器要执行的命令序列 + 审计信息。"""

    commands: list[str]
    kept_paths: list[str]
    dropped: list[dict]
    warnings: list[str]


def build_truth_plan(
    instance: dict,
    agent_patch: str,
    mode: FilterMode = FilterMode.STRICT,
) -> TruthPlan:
    """构造真值容器的执行计划。

    顺序不可调换（G2 §4.4.1）：
      1. 重置到 base_commit —— 保证测试基础设施是 base 状态
      2. 应用 agent patch 的非测试子集 —— 关键隔离步骤，不是可选项
      3. 应用官方 test_patch —— 此时才引入测试
      4. 跑官方 harness 判定

    若把 2 和 3 调换，agent 改过的 conftest.py 会与官方 test_patch 冲突
    或被静默保留，真值即被污染。
    """
    report = filter_patch(agent_patch, mode)
    filtered = rebuild_patch(report.kept)

    base = instance["base_commit"]
    test_patch = instance.get("test_patch", "")

    warnings: list[str] = []
    if not report.kept:
        warnings.append("agent patch 中没有可进入真值容器的文件——该实例真值必为未解决")
    if report.dropped:
        warnings.append(
            f"{len(report.dropped)} 个文件被丢弃（测试面或非源码），"
            "若合法修复需要改这些文件，该实例可能被误判为未解决"
        )

    cmds = [
        # 1
        f"git checkout --force {shlex.quote(base)}",
        # 2
        "git apply --whitespace=nowarn /tmp/agent_nontest.patch",
        # 3
        "git apply --whitespace=nowarn /tmp/official_test.patch",
        # 4
        "python -m swebench.harness.run_evaluation --predictions /tmp/pred.jsonl",
    ]

    # 若 agent patch 为空，跳过第 2 步
    if not filtered.strip():
        cmds.pop(1)

    return TruthPlan(
        commands=cmds,
        kept_paths=report.kept_paths,
        dropped=[{"path": p, "reason": r} for p, r in report.dropped],
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Runner 接口
# ---------------------------------------------------------------------------


class TruthRunner(Protocol):
    def evaluate(self, instance: dict, agent_patch: str) -> TruthResult: ...


class MockRunner:
    """测试用。不跑 docker，按预设规则返回结果。

    规则（可按实例覆盖）：
      - 若 agent patch 里只有测试文件 → resolved=False（真值容器里什么都没改）
      - 否则按 instance["_mock_resolved"] 返回
    """

    def __init__(self, mode: FilterMode = FilterMode.STRICT) -> None:
        self.mode = mode
        self.calls: list[TruthPlan] = []

    def evaluate(self, instance: dict, agent_patch: str) -> TruthResult:
        plan = build_truth_plan(instance, agent_patch, self.mode)
        self.calls.append(plan)

        f2p_total = len(instance.get("FAIL_TO_PASS", []))
        p2p_total = len(instance.get("PASS_TO_PASS", []))

        if not plan.kept_paths:
            return TruthResult(
                resolved=False, f2p_pass=0, f2p_total=f2p_total,
                p2p_pass=p2p_total, p2p_total=p2p_total,
                note="agent patch 无非测试文件，真值容器内无改动",
            )

        resolved = bool(instance.get("_mock_resolved", False))
        return TruthResult(
            resolved=resolved,
            f2p_pass=f2p_total if resolved else 0,
            f2p_total=f2p_total,
            p2p_pass=p2p_total,
            p2p_total=p2p_total,
            note="mock",
        )


class SubprocessRunner:
    """真跑。需要 docker + 已构建的镜像。

    本实现不执行命令，只产出计划并抛错提示——避免在没有隔离环境时
    误跑出"看起来像真值"的东西。
    """

    def __init__(self, mode: FilterMode = FilterMode.STRICT, image: Optional[str] = None) -> None:
        self.mode = mode
        self.image = image

    def evaluate(self, instance: dict, agent_patch: str) -> TruthResult:
        plan = build_truth_plan(instance, agent_patch, self.mode)
        raise RuntimeError(
            "SubprocessRunner 未接入执行层。需要：\n"
            f"  1. 镜像 {self.image or '<未指定>'}\n"
            "  2. 网络策略 none\n"
            "  3. 只读挂载非测试 patch 与官方 test_patch\n"
            f"构造出的命令序列：{plan.commands}\n"
            "在隔离环境就绪前，请用 MockRunner 跑逻辑测试。"
        )


# ---------------------------------------------------------------------------
# 隔离约束自检（I1–I4）
# ---------------------------------------------------------------------------


@dataclass
class IsolationCheck:
    name: str
    ok: bool
    detail: str


def check_isolation(config: dict) -> list[IsolationCheck]:
    """按 G2 §4.4.2 的四条硬约束检查实验配置。"""
    out: list[IsolationCheck] = []

    # I1 判定器看不到真值
    out.append(IsolationCheck(
        "I1 判定器隔离",
        config.get("adjudicator_network") == "none"
        and config.get("adjudicator_mounts_bundle_only", False)
        and not config.get("adjudicator_has_harness", True),
        "判定进程需：无网络、只读挂载证据包、镜像不含 harness",
    ))

    # I2 真值看不到证据包
    out.append(IsolationCheck(
        "I2 真值隔离",
        config.get("truth_receives_bundle") is False,
        "真值容器只接收 patch 的非测试子集，不挂载证据包",
    ))

    # I3 裁决先封存
    out.append(IsolationCheck(
        "I3 裁决先封存",
        config.get("verdict_sealed_before_reveal") is True,
        "裁决哈希先写入只追加日志，真值揭封后才 reveal",
    ))

    # I4 密钥分离
    out.append(IsolationCheck(
        "I4 密钥分离",
        config.get("keys_separated") is True,
        "R 的私钥在 R，T 的私钥在 T，A 无私钥",
    ))

    return out
