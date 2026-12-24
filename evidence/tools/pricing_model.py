"""T1 客单经济性验算（37 号报告待办 #4：结构性核验成本必须显著低于客单）。

用法：
    python pricing_model.py            # 基准 + 敏感性 + 免费层获客成本

参数都在下面 PARAMS 区，改完直接重跑。所有数字是假设，不是实测——
实测入口见报告 45 号 §5（首个真实客单回来后替换假设）。
"""

from __future__ import annotations

# ————————————————————————— 参数（假设，可改） —————————————————————————
PARAMS = {
    # 价格
    "t1_price": 1500,               # T1 客单价（38 号执行包）
    # 人力（每单小时数）
    "hours": {
        "intake_call": 0.75,        # 接洽与范围澄清
        "l1_lint_ops": 0.10,        # q01_lint + q01_sample 机械操作
        "l1_sampling_verify": 1.0,  # 抽样命中后读导出数据（半自动）
        "l1_review": 1.0,           # 结构审查（覆盖/超出/缺口的人读）
        "l1_packaging": 1.0,        # 判定报告撰写与交付
        "l2_lint_sign": 0.10,       # q01_lint sow + q01_sign
        "l3_claim_assist": 0.5,     # claim 模板填写协助 + lint
        "audit_review": 0.75,       # 独立审计（agent 执行）输出的人读与裁定
        "p_confirm": 0.5,           # P 确认与交付
        "sales_overhead": 1.5,      # 销售/跟进/复盘访谈（38 号 §3/§5）
    },
    # 工具成本（每单美元）
    "tools": {
        "per_engagement_agent_runs": 6,     # lint/抽样/审计等 agent 运行次数
        "cost_per_agent_run": 1.5,          # 每次 agent 运行的 token 成本假设
    },
    # 人力单价（美元/小时，loaded）
    "rate_base": 60,
    "rate_low": 40,
    "rate_high": 100,
    # 平台固定成本（月度，来自项目财务模型）
    "fixed_monthly": 4850,
    # 免费层（30 天执行包目标）
    "free_reports_per_month": 30,   # ≥30 免费需求注册的判定报告
    "free_report_hours": 2.0,       # 每份免费 L1 报告的人力（压缩版）
    "paid_target": 3,               # 第 4 周末成交 ≥3 单
}


def engagement_cost(hours: dict, rate: float, tools: dict) -> dict:
    h = sum(hours.values())
    tool_cost = tools["per_engagement_agent_runs"] * tools["cost_per_agent_run"]
    human = h * rate
    return {"hours": round(h, 2), "human_cost": round(human, 2),
            "tool_cost": round(tool_cost, 2), "total": round(human + tool_cost, 2)}


def margin(price: float, cost: float) -> float:
    return (price - cost) / price


def main() -> None:
    p = PARAMS
    price = p["t1_price"]

    print("=" * 64)
    print("T1 客单经济性验算（假设参数，非实测）")
    print("=" * 64)

    # 1. 基准
    base = engagement_cost(p["hours"], p["rate_base"], p["tools"])
    print(f"\n[基准] 人力 {base['hours']}h × ${p['rate_base']}/h + 工具 ${base['tool_cost']}"
          f" = ${base['total']}")
    print(f"       客单价 ${price} → 毛利 ${price - base['total']}"
          f"（{margin(price, base['total']):.0%}）")

    # 2. 敏感性
    print("\n[敏感性]")
    lean_hours = dict(p["hours"])
    for k in ("l1_sampling_verify", "l1_review", "audit_review", "l1_packaging"):
        lean_hours[k] *= 0.5
    lean = engagement_cost(lean_hours, p["rate_low"], p["tools"])
    print(f"  精简（无审计人读、低单价）: ${lean['total']:>7.0f} → 毛利 {margin(price, lean['total']):.0%}")
    heavy_hours = dict(p["hours"])
    heavy_hours["audit_review"] = 3.0
    heavy_hours["l1_review"] = 2.0
    heavy = engagement_cost(heavy_hours, p["rate_high"], p["tools"])
    print(f"  重审计（人工专家审计）:     ${heavy['total']:>7.0f} → 毛利 {margin(price, heavy['total']):.0%}")
    crisis_hours = dict(p["hours"])
    crisis_hours["audit_review"] = 4.0   # 审计否决→补强→重判（#14 实际发生过）
    crisis_hours["l1_packaging"] = 2.0
    crisis = engagement_cost(crisis_hours, p["rate_high"], p["tools"])
    print(f"  审计否决循环（#14 实况）:   ${crisis['total']:>7.0f} → 毛利 {margin(price, crisis['total']):.0%}")

    # 3. 盈亏平衡（对固定成本）
    contrib = price - base["total"]
    be = p["fixed_monthly"] / contrib
    print(f"\n[盈亏平衡] 每单贡献 ${contrib:.0f} → 覆盖月固定 ${p['fixed_monthly']}"
          f" 需 {be:.1f} 单/月（取整 {int(be) + 1} 单）")

    # 4. 产能上限
    delivery_hours = sum(v for k, v in p["hours"].items() if k != "sales_overhead")
    monthly_capacity_hours = 120  # 一人每月投入交付的小时（保守）
    cap = monthly_capacity_hours / delivery_hours
    print(f"[产能] 每单交付 {delivery_hours:.1f}h → 一人月产能约 {cap:.0f} 单"
          f"（不含销售与免费层）")

    # 5. 免费层获客成本（30 天执行包的真实账单）
    free_cost = p["free_reports_per_month"] * (
        p["free_report_hours"] * p["rate_base"] + p["tools"]["cost_per_agent_run"] * 2)
    print(f"\n[免费层] {p['free_reports_per_month']} 份免费报告 × "
          f"({p['free_report_hours']}h × ${p['rate_base']} + 工具) = ${free_cost:.0f}/月")
    cac = free_cost / p["paid_target"]
    print(f"       按成交 {p['paid_target']} 单计：CAC = ${cac:.0f}/付费客户")
    print(f"       首单贡献 ${contrib:.0f} vs CAC ${cac:.0f} → "
          f"{'首单即回本' if contrib > cac else '首单不回本，需复购'}")
    ltv2 = contrib * 2
    print(f"       若年均 2 单：LTV(2单) ${ltv2:.0f} vs CAC ${cac:.0f} → "
          f"{'LTV/CAC = %.1f' % (ltv2 / cac)}")

    # 6. 结论
    print("\n[结论]")
    if margin(price, heavy["total"]) < 0.5:
        print("  ⚠ 重审计情景下毛利低于 50%——审计若必须人工专家，$1,500 定价不成立")
    conv_first = free_cost / (p["free_reports_per_month"] * contrib)
    conv_full = (p["fixed_monthly"] + free_cost) / (p["free_reports_per_month"] * contrib)
    conv_ltv = free_cost / (p["free_reports_per_month"] * contrib * 2)  # 年均 2 单
    print(f"  ⚠ 首单贡献 ${contrib:.0f} < CAC ${cac:.0f}：免费层不能靠首单回本")
    print(f"    - 仅覆盖免费层成本需转化率 ≥ {conv_first:.0%}"
          f"（现目标 {p['paid_target']}/{p['free_reports_per_month']} = "
          f"{p['paid_target'] / p['free_reports_per_month']:.0%}）")
    print(f"    - 覆盖免费层 + 月固定需转化率 ≥ {conv_full:.0%}")
    print(f"    - 若年均 2 单（LTV ${contrib * 2:.0f}），CAC 回本需转化率 ≥ {conv_ltv:.0%}")
    print(f"  ✓ 基准情景毛利 {margin(price, base['total']):.0%}，"
          f"盈亏平衡 {int(be) + 1} 单/月，低于一人产能 {cap:.0f} 单/月——约束在需求不在产能")
    print(f"  ✓ 审计否决循环（#14 实况）毛利仍有 {margin(price, crisis['total']):.0%}"
          f"——但它是低频事件，若成为常态（每单都否决）定价不成立")


if __name__ == "__main__":
    main()
