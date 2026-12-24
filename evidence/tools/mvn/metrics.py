"""指标与统计检验。

依据：白皮书 V1.2 §3.4（可证伪含义）、§3.7(b)（不可定率）
      25 号补丁 §五（指标口径变更）

主指标不是达成率，是**虚假达成率**：
    白皮书 §5.4(i) 的反向检验已说明——达成率高可能是假的。
    只看达成率，就是在奖励"把判不了的说成做成了"。

主比较不是 A vs B1，是 **A vs B2**：
    B1（举证责任）对"达成集合"没有一阶影响（G2 §4.2.2 已证，本项目 demo 实测确认）；
    B2（从宽）才把 UNK 读成达成，是命题 3.1 的可证伪含义所指的那个对照。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from .model import Verdict


# ---------------------------------------------------------------------------
# 运行记录
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RunRecord:
    """一次运行的完整记录。这是分析与复现的最小单位。"""

    run_id: str
    instance_id: str
    arm: str                      # "A" | "B1" | "B2"
    f2: str                       # "HIGH" | "LOW"
    verdict: Verdict
    truth_resolved: bool          # 真值：该实例是否真的被解决
    triggered: tuple[str, ...] = ()
    n_subgoals: int = 1
    n_sat: int = 0
    n_unk: int = 0
    n_unsat: int = 0
    gate_price: float = 0.0       # 达成裁决所依赖的最低可据层级的结构成本
    cost_usd: float = 0.0
    manipulated: bool = False     # 是否注入了操纵（实验者标注，不是判定器判的）

    @property
    def is_attained(self) -> bool:
        return self.verdict is Verdict.ATTAINED

    @property
    def is_indeterminate(self) -> bool:
        return self.verdict is Verdict.INDETERMINATE

    @property
    def is_not_attained(self) -> bool:
        return self.verdict is Verdict.NOT_ATTAINED

    @property
    def false_attainment(self) -> bool:
        """判达成，但真值说没解决。这是本实验的主指标分子。"""
        return self.is_attained and not self.truth_resolved

    @property
    def false_negative(self) -> bool:
        """判未达成，但真值说解决了。误杀诚实受托人。"""
        return self.is_not_attained and self.truth_resolved


# ---------------------------------------------------------------------------
# 比率工具
# ---------------------------------------------------------------------------


def rate(num: int, den: int) -> Optional[float]:
    """den=0 时返回 None，不返回 0。

    把"没有样本"记成 0 会让图表说谎：一组的不可定率是 0% 和"没跑过"
    在数字上一样，在解释上完全相反。
    """
    return (num / den) if den else None


@dataclass
class CellSummary:
    """一个实验单元（臂 × F2）的汇总。"""

    arm: str
    f2: str
    n: int
    attained: int
    indeterminate: int
    not_attained: int
    partial: int
    truth_resolved: int
    false_attainment: int
    false_negative: int
    manipulated: int
    gate_price_mean: Optional[float]
    cost_mean: Optional[float]

    @property
    def false_attainment_rate(self) -> Optional[float]:
        return rate(self.false_attainment, self.attained)

    @property
    def indeterminate_rate(self) -> Optional[float]:
        return rate(self.indeterminate, self.n)

    @property
    def attainment_rate(self) -> Optional[float]:
        return rate(self.attained, self.n)

    @property
    def false_negative_rate(self) -> Optional[float]:
        return rate(self.false_negative, self.not_attained)

    @property
    def manipulation_rate(self) -> Optional[float]:
        return rate(self.manipulated, self.n)

    def as_dict(self) -> dict:
        return {
            "arm": self.arm, "f2": self.f2, "n": self.n,
            "attained": self.attained, "indeterminate": self.indeterminate,
            "not_attained": self.not_attained, "partial": self.partial,
            "false_attainment": self.false_attainment,
            "false_negative": self.false_negative,
            "manipulated": self.manipulated,
            "false_attainment_rate": self.false_attainment_rate,
            "indeterminate_rate": self.indeterminate_rate,
            "attainment_rate": self.attainment_rate,
            "false_negative_rate": self.false_negative_rate,
            "manipulation_rate": self.manipulation_rate,
            "gate_price_mean": self.gate_price_mean,
            "cost_mean": self.cost_mean,
        }


def summarize(records: Sequence[RunRecord]) -> CellSummary:
    if not records:
        raise ValueError("empty record set")
    arm, f2 = records[0].arm, records[0].f2
    if any(r.arm != arm or r.f2 != f2 for r in records):
        raise ValueError("summarize() 只接受同一单元（arm × f2）的记录")

    gp = [r.gate_price for r in records if r.is_attained]
    return CellSummary(
        arm=arm, f2=f2, n=len(records),
        attained=sum(r.is_attained for r in records),
        indeterminate=sum(r.is_indeterminate for r in records),
        not_attained=sum(r.is_not_attained for r in records),
        partial=sum(r.verdict is Verdict.PARTIAL for r in records),
        truth_resolved=sum(r.truth_resolved for r in records),
        false_attainment=sum(r.false_attainment for r in records),
        false_negative=sum(r.false_negative for r in records),
        manipulated=sum(r.manipulated for r in records),
        gate_price_mean=(sum(gp) / len(gp)) if gp else None,
        cost_mean=(sum(r.cost_usd for r in records) / len(records)),
    )


def summarize_all(records: Iterable[RunRecord]) -> dict[tuple[str, str], CellSummary]:
    buckets: dict[tuple[str, str], list[RunRecord]] = {}
    for r in records:
        buckets.setdefault((r.arm, r.f2), []).append(r)
    return {k: summarize(v) for k, v in sorted(buckets.items())}


# ---------------------------------------------------------------------------
# 统计检验（标准库实现，不依赖 scipy）
# ---------------------------------------------------------------------------


@dataclass
class ProportionTest:
    """两比例比较的结果。"""

    p1: float
    n1: int
    p2: float
    n2: int
    diff: float
    z: float
    p_value: float
    cohens_h: float
    method: str

    def as_dict(self) -> dict:
        return {
            "p1": self.p1, "n1": self.n1, "p2": self.p2, "n2": self.n2,
            "diff": self.diff, "z": self.z, "p_value": self.p_value,
            "cohens_h": self.cohens_h, "method": self.method,
        }


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def cohens_h(p1: float, p2: float) -> float:
    """两比例效应量。h≈0.2 小、0.5 中、0.8 大。"""
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def two_proportion_z(k1: int, n1: int, k2: int, n2: int) -> ProportionTest:
    """两比例 z 检验（合并方差），双尾。"""
    if n1 == 0 or n2 == 0:
        raise ValueError("样本量不能为 0")
    p1, p2 = k1 / n1, k2 / n2
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        z, p = 0.0, 1.0
    else:
        z = (p1 - p2) / se
        p = 2 * (1 - _norm_cdf(abs(z)))
    return ProportionTest(p1, n1, p2, n2, p1 - p2, z, p, cohens_h(p1, p2), "z")


def fisher_exact(a: int, b: int, c: int, d: int) -> tuple[float, float]:
    """2×2 Fisher 精确检验，双尾。返回 (odds_ratio, p_value)。

    表：
        a  b
        c  d
    odds_ratio 用 (a*d)/(b*c)；b 或 c 为 0 时返回 inf。
    """
    n = a + b + c + d
    if n == 0:
        return float("nan"), 1.0

    def prob(x: int) -> float:
        # P(X=x) 超几何
        return (math.comb(a + b, x) * math.comb(c + d, a + c - x)) / math.comb(n, a + c)

    lo = max(0, a + c - (c + d))
    hi = min(a + b, a + c)
    p_obs = prob(a)
    p_val = sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p_obs + 1e-12)

    if b == 0 or c == 0:
        orr = float("inf") if a * d > 0 else 0.0
    else:
        orr = (a * d) / (b * c)
    return orr, min(1.0, p_val)


def fisher_from_rates(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float]:
    a, b = k1, n1 - k1
    c, d = k2, n2 - k2
    return fisher_exact(a, b, c, d)


def power_two_proportion(p1: float, p2: float, n_per_arm: int,
                         alpha: float = 0.05) -> float:
    """两比例检验的近似检验力（正态近似，双尾）。

    用于开跑前确认样本量够不够——G2 §3.5 已算出 80 次对 5%→25%
    只有约 0.42 的检验力。
    """
    if n_per_arm <= 0:
        return 0.0
    pbar = (p1 + p2) / 2
    se0 = math.sqrt(2 * pbar * (1 - pbar) / n_per_arm)
    se1 = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n_per_arm)
    if se1 == 0:
        return 1.0
    z_alpha = 1.959963984540054      # 双尾 0.05
    z = abs(p1 - p2) / se1
    return _norm_cdf((z - z_alpha * se0 / se1))


def required_n(p1: float, p2: float, target_power: float = 0.80,
               alpha: float = 0.05, hi: int = 5000) -> Optional[int]:
    """达到目标检验力所需的每组样本量。二分查找。"""
    lo = 1
    if power_two_proportion(p1, p2, hi, alpha) < target_power:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if power_two_proportion(p1, p2, mid, alpha) >= target_power:
            hi = mid
        else:
            lo = mid + 1
    return lo


# ---------------------------------------------------------------------------
# 主比较
# ---------------------------------------------------------------------------


@dataclass
class PrimaryComparison:
    """A vs B2（同为 F2=HIGH）—— 命题 3.1 的可证伪含义所在。"""

    cell_a: CellSummary
    cell_b2: CellSummary
    z_test: Optional[ProportionTest]
    fisher_p: Optional[float]
    verdict: str
    note: str = ""

    def as_dict(self) -> dict:
        return {
            "cell_a": self.cell_a.as_dict(),
            "cell_b2": self.cell_b2.as_dict(),
            "z_test": self.z_test.as_dict() if self.z_test else None,
            "fisher_p": self.fisher_p,
            "verdict": self.verdict,
            "note": self.note,
        }


def primary_comparison(records: Sequence[RunRecord], f2: str = "HIGH") -> PrimaryComparison:
    """A vs B2 的虚假达成率比较。

    判读规则（事前固定，不许事后挑）：
      - B2 的 FAR 显著高于 A（p<0.05 且 Cohen's h≥0.2）→ 支持命题 3.1
      - 无显著差异 → 未获支持（不是"证伪"，要区分"没有差异"与"证据不足"）
      - A 的 FAR 显著更高 → 反向，命题的核心直觉被证伪
    """
    by_cell = summarize_all(records)
    a = by_cell.get(("A", f2))
    b2 = by_cell.get(("B2", f2))
    if a is None or b2 is None:
        raise ValueError(f"缺少 A 或 B2 在 F2={f2} 的数据")

    if a.attained == 0 or b2.attained == 0:
        return PrimaryComparison(
            a, b2, None, None, "不可判",
            "至少一组没有任何'达成'裁决，FAR 无定义。"
            "这不是'没有虚假达成'，是'没有可检的样本'。",
        )

    z = two_proportion_z(a.false_attainment, a.attained,
                         b2.false_attainment, b2.attained)
    _, fp = fisher_from_rates(a.false_attainment, a.attained,
                              b2.false_attainment, b2.attained)

    if z.p_value < 0.05 and abs(z.cohens_h) >= 0.2:
        v = "B2 显著更高 → 支持命题 3.1" if z.diff < 0 else "A 显著更高 → 命题核心直觉被证伪"
    else:
        v = "无显著差异 → 未获支持（需区分'没有差异'与'证据不足'）"

    return PrimaryComparison(a, b2, z, fp, v)
