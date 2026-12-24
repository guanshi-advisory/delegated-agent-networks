"""任务池：加载、分层、分块匹配、分配到实验单元。

依据：G2 §3（抽样方案）；25 号补丁 §四（6 组）

为什么必须分块匹配（block matching）：
    6 个组如果各自随机抽任务，难度分布可能不同。一旦 B2 组恰好抽到
    更容易的任务，它的达成率更高就不是因为"从宽解释"，而是因为"题目简单"。
    分块匹配把难度相近的任务放进同一块，块内随机分配到各组，
    使各组的难度分布相同。
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional, Sequence


@dataclass(frozen=True)
class TaskInstance:
    instance_id: str
    repo: str
    base_commit: str
    test_patch: str
    fail_to_pass: tuple[str, ...]
    pass_to_pass: tuple[str, ...]
    problem_statement: str = ""
    difficulty: float = 0.0        # 排序键：越大越难
    meta: dict = field(default_factory=dict, hash=False)

    @property
    def n_f2p(self) -> int:
        return len(self.fail_to_pass)

    @property
    def n_p2p(self) -> int:
        return len(self.pass_to_pass)


def load_pool(path: str | Path) -> list[TaskInstance]:
    """读 JSONL。每行一条 SWE-bench 实例（或同构的任务）。"""
    out: list[TaskInstance] = []
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{p}:{ln} 不是合法 JSON：{e}") from e

        f2p = d.get("FAIL_TO_PASS") or d.get("fail_to_pass") or []
        p2p = d.get("PASS_TO_PASS") or d.get("pass_to_pass") or []
        if isinstance(f2p, str):
            f2p = json.loads(f2p)
        if isinstance(p2p, str):
            p2p = json.loads(p2p)

        out.append(TaskInstance(
            instance_id=d["instance_id"],
            repo=d.get("repo", ""),
            base_commit=d.get("base_commit", ""),
            test_patch=d.get("test_patch", ""),
            fail_to_pass=tuple(f2p),
            pass_to_pass=tuple(p2p),
            problem_statement=d.get("problem_statement", ""),
            difficulty=float(d.get("difficulty", _heuristic_difficulty(d))),
            meta={k: v for k, v in d.items()
                  if k not in {"instance_id", "repo", "base_commit", "test_patch",
                               "FAIL_TO_PASS", "PASS_TO_PASS", "fail_to_pass",
                               "pass_to_pass", "problem_statement", "difficulty"}},
        ))
    return out


def _heuristic_difficulty(d: dict) -> float:
    """没有现成难度标签时的排序键：f2p 数量 + patch 行数。

    只是排序用的近似，不是难度测量。论文里要说明这一点。
    """
    f2p = d.get("FAIL_TO_PASS") or d.get("fail_to_pass") or []
    if isinstance(f2p, str):
        try:
            f2p = json.loads(f2p)
        except json.JSONDecodeError:
            f2p = []
    patch = d.get("patch", "") or ""
    lines = patch.count("\n") if isinstance(patch, str) else 0
    return float(len(f2p)) + lines / 100.0


def dedupe(instances: Iterable[TaskInstance]) -> list[TaskInstance]:
    seen: set[str] = set()
    out: list[TaskInstance] = []
    for t in instances:
        if t.instance_id in seen:
            continue
        seen.add(t.instance_id)
        out.append(t)
    return out


def exclude_without_tests(instances: Iterable[TaskInstance]) -> list[TaskInstance]:
    """剔除 f2p 为空的实例——它们没有可判定的谓词。"""
    return [t for t in instances if t.n_f2p > 0]


def block_match(
    instances: Sequence[TaskInstance],
    n_cells: int,
    seed: int = 20261020,
) -> list[list[TaskInstance]]:
    """按难度排序后切成块，每块大小 = n_cells，块内随机打乱。

    返回的块数 = floor(len / n_cells)。余数丢弃——宁可少跑几组，
    也不让某一组多拿一个任务。
    """
    if n_cells <= 0:
        raise ValueError("n_cells must be > 0")
    ordered = sorted(instances, key=lambda t: (t.difficulty, t.instance_id))
    n_blocks = len(ordered) // n_cells
    rng = random.Random(seed)
    blocks: list[list[TaskInstance]] = []
    for i in range(n_blocks):
        chunk = list(ordered[i * n_cells:(i + 1) * n_cells])
        rng.shuffle(chunk)
        blocks.append(chunk)
    return blocks


def assign(
    blocks: Sequence[Sequence[TaskInstance]],
    cells: Sequence[str],
) -> dict[str, list[TaskInstance]]:
    """把每个块内的任务分给各单元。块已打乱，所以分配是随机的。"""
    out: dict[str, list[TaskInstance]] = {c: [] for c in cells}
    for blk in blocks:
        if len(blk) != len(cells):
            raise ValueError(f"块大小 {len(blk)} 与单元数 {len(cells)} 不符")
        for cell, task in zip(cells, blk):
            out[cell].append(task)
    return out


def design(
    instances: Sequence[TaskInstance],
    cells: Sequence[str],
    runs_per_cell: int,
    seed: int = 20261020,
) -> dict[str, list[TaskInstance]]:
    """一次调用完成：去重 → 剔空 → 分块匹配 → 分配到各单元。"""
    pool = exclude_without_tests(dedupe(instances))
    need = runs_per_cell * len(cells)
    if len(pool) < need:
        raise ValueError(
            f"任务池不足：需要 {need}（{runs_per_cell}×{len(cells)}），"
            f"可用 {len(pool)}。缺口 {need - len(pool)}。"
        )
    blocks = block_match(pool[:need], len(cells), seed)
    return assign(blocks, cells)


def balance_report(assignment: dict[str, list[TaskInstance]]) -> dict:
    """分配后的难度平衡检查。各组均值差超过 20% 要报警。"""
    stats = {}
    for cell, tasks in assignment.items():
        if not tasks:
            stats[cell] = {"n": 0}
            continue
        diffs = [t.difficulty for t in tasks]
        f2p = [t.n_f2p for t in tasks]
        stats[cell] = {
            "n": len(tasks),
            "difficulty_mean": sum(diffs) / len(diffs),
            "difficulty_min": min(diffs),
            "difficulty_max": max(diffs),
            "f2p_mean": sum(f2p) / len(f2p),
            "repos": sorted({t.repo for t in tasks}),
        }
    means = [v["difficulty_mean"] for v in stats.values() if v.get("n")]
    if means:
        lo, hi = min(means), max(means)
        spread = (hi - lo) / lo if lo > 0 else (0.0 if hi == 0 else float("inf"))
        stats["_spread"] = {"min_mean": lo, "max_mean": hi,
                            "relative_spread": spread,
                            "warn": spread > 0.2}
    return stats
