"""Q-01 的 L3（上线且指标改善）判定 lint（判定模型 39 号报告 §3/§4 的实现）。

用法：
    python q03_lint.py claim  <claim.json>    # 结构层：上线前核 claim 是否可证伪
    python q03_lint.py verify <result.json>   # 证据层：上线后核指标是否真达成

输出：逐条 PASS/FAIL + 四态结论（attained / partially_attained / not_attained / indeterminate）。

分工边界（与 37 号报告一致）：平台判"claim 是否可证伪、证据是否可复现"，
不判"改善是否由实施导致"——反事实不可观测，那是 L3 的固有边界（报告 §7）。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date

# —— 假设参数（需按真实客单校准，同 37 号报告对抽样比例的待定处理）——
MIN_WINDOW_DAYS = 28          # 基线/后期窗口各自的最短天数
DEFAULT_MIN_SAMPLE = 300      # 每窗口最少会话数（目标客户月咨询 1k–1w 的下沿）
DEFAULT_TOLERANCE = 0.005     # 报表值 vs 重推导值的默认容差

CANONICAL_DIRECTIONS = {"containment": "up", "csat": "not_down"}
CANONICAL_THREE = ("containment", "csat", "abandonment_distribution")

# "分布改善"若不做操作化，就是文档世界的"视情况而定"（L1 falsifier 的同类）
CAUSAL_WORDS = ["因为", "由于", "归功于", "得益于", "是由", "带来的提升", "所造成的"]


def _s(v) -> str:
    return v.strip() if isinstance(v, str) else ("" if v is None else str(v))


def _parse_date(v):
    try:
        return date.fromisoformat(_s(v))
    except ValueError:
        return None


def _pp(threshold) -> float | None:
    """把阈值解析成百分点数：'+8pp'→8.0，'8pp'→8.0，0→0.0，'-3pp'→-3.0。"""
    if isinstance(threshold, (int, float)):
        return float(threshold)
    if isinstance(threshold, str):
        m = re.fullmatch(r"\s*([+-]?\d+(?:\.\d+)?)\s*(?:pp|个百分点|百分比点)?\s*", threshold)
        if m:
            return float(m.group(1))
    return None


def _canonical(metrics: list) -> list:
    """把 metric 列表归一为 canonical 名（允许 aliases 映射）。"""
    out = []
    for m in metrics:
        name = _s(m.get("canonical")) or _s(m.get("metric"))
        out.append((name, m))
    return out


def _window_ok(w: dict, go_live, role: str) -> tuple[bool, str]:
    s, e = _parse_date(w.get("start")), _parse_date(w.get("end"))
    if not s or not e:
        return False, f"{role} 窗口日期非法（须 ISO YYYY-MM-DD）"
    if e <= s:
        return False, f"{role} 窗口结束须晚于开始"
    if (e - s).days < MIN_WINDOW_DAYS:
        return False, f"{role} 窗口短于 {MIN_WINDOW_DAYS} 天（假设参数，防挑短窗）"
    if role == "baseline" and go_live and e > go_live:
        return False, "baseline 窗口须在 go_live_date 之前结束"
    if role == "post" and go_live and s < go_live:
        return False, "post 窗口须在 go_live_date 之后开始"
    return True, ""


# ——————————————————————————————————— 结构层 ———————————————————————————————————

def lint_claim(cl: dict) -> dict:
    checks = []

    def add(ok, item, why=""):
        checks.append({"item": item, "ok": bool(ok), "why": why})

    go_live = _parse_date(cl.get("go_live_date"))
    add(bool(go_live), "go_live_date", "上线日期非法或缺失")

    ev = cl.get("go_live_evidence") or {}
    add(all(_s(ev.get(k)) for k in ("type", "ref", "at")), "go_live_evidence",
        "上线证据回执须含 type/ref/at（部署记录，防'声称上线实际没有'）")

    conj = _s(cl.get("conjunction"))
    add(conj == "all_three", "conjunction",
        "须显式 all_three（三指标合取）；any_of/缺失即把 L3 降级为任一达成" if conj != "all_three" else "")

    aliases = cl.get("metric_aliases") or {}
    pairs = _canonical(cl.get("metrics") or [])
    names = [aliases.get(n, n) for n, _ in pairs]
    missing = [c for c in CANONICAL_THREE if c not in names]
    add(not missing, "metrics.canonical_three",
        f"缺 canonical 指标 {missing}（L3 = containment↑ + CSAT 不降 + 放弃原因分布改善，三者同时）"
        if missing else "")
    dup = [n for n in set(names) if names.count(n) > 1]
    add(not dup, "metrics.duplicates", f"重复指标 {dup}" if dup else "")

    by_name = {}
    for n, m in pairs:
        by_name.setdefault(aliases.get(n, n), m)

    for c in CANONICAL_THREE:
        m = by_name.get(c)
        if m is None:
            continue
        for k in ("definition", "source", "owner", "query_commitment"):
            add(bool(m.get(k) if k != "source" else isinstance(m.get(k), dict)),
                f"{c}.{k}", f"{c} 缺 {k}")
        src = m.get("source") or {}
        for k in ("system", "export", "permission_owner"):
            add(bool(_s(src.get(k))), f"{c}.source.{k}", f"{c} 数据源缺 {k}（谁有权限导出）")
        d = _s(m.get("direction"))
        if c in CANONICAL_DIRECTIONS:
            add(d == CANONICAL_DIRECTIONS[c], f"{c}.direction",
                f"canonical 方向须为 {CANONICAL_DIRECTIONS[c]}" if d != CANONICAL_DIRECTIONS[c] else "")
        else:
            add(d in ("up", "down"), f"{c}.direction", "分布类指标方向须经 operationalization 声明")
        thr = _pp(m.get("threshold"))
        add(thr is not None, f"{c}.threshold", "阈值须可数值化（如 '+8pp'）")

        # 分布指标必须操作化，否则"分布改善"不可证伪
        if c == "abandonment_distribution":
            op = m.get("operationalization") or {}
            add(bool(_s(op.get("sub_metric"))), f"{c}.operationalization.sub_metric",
                "'放弃原因分布改善'必须操作化为具名子指标（如'自行解决类放弃占比'）")
            add(_s(op.get("direction")) in ("up", "down"),
                f"{c}.operationalization.direction", "子指标方向须 up/down")
            add(_pp(op.get("threshold")) is not None,
                f"{c}.operationalization.threshold", "子指标阈值须可数值化")
        if c == "csat":
            floor = m.get("response_rate_floor")
            add(isinstance(floor, (int, float)) and 0 < float(floor) < 1,
                f"{c}.response_rate_floor",
                "CSAT 须声明回应率地板（如 0.15）；低于地板的 CSAT 不可采（无回应偏差）")

        # 窗口：基线与后期共用同一 source；窗口各自有效
        bw, pw = m.get("baseline_window") or {}, m.get("post_window") or {}
        ok, why = _window_ok(bw, go_live, "baseline")
        add(ok, f"{c}.baseline_window", why)
        ok, why = _window_ok(pw, go_live, "post")
        add(ok, f"{c}.post_window", why)
        for role, w in (("baseline_window", bw), ("post_window", pw)):
            n = w.get("min_sample", DEFAULT_MIN_SAMPLE)
            add(isinstance(n, int) and n > 0, f"{c}.{role}.min_sample",
                f"最小样本量须为正整数（缺省 {DEFAULT_MIN_SAMPLE}）")

        # 数据源一致性：同一 source 跨两窗（防基线/后期换系统）
        per_win_src = [w.get("source") for w in (bw, pw) if w.get("source")]
        add(len({json.dumps(x, sort_keys=True, ensure_ascii=False) for x in per_win_src}) <= 1,
            f"{c}.source.consistency", "基线/后期窗口不得各自声明不同数据源")

    text = _s(cl.get("claim_text"))
    add(bool(text), "claim_text", "claim 陈述不可为空")
    causal = [w for w in CAUSAL_WORDS if w in text]
    add(not causal, "claim_text.causal",
        f"claim 不得使用因果动词 {causal}（平台判'同向变动'，不判'因实施而改善'——反事实不可观测）"
        if causal else "")

    failed = [c for c in checks if not c["ok"]]
    hard = (missing or conj != "all_three" or not go_live
            or not all(_s(ev.get(k)) for k in ("type", "ref", "at")))
    if hard:
        verdict = "not_attained"
    elif failed:
        verdict = "partially_attained"
    else:
        verdict = "attained"
    return {"kind": "L3-claim", "verdict": verdict, "checks": checks,
            "failed": len(failed), "total": len(checks)}


# ——————————————————————————————————— 证据层 ———————————————————————————————————

def _metric_state(m: dict, aliases: dict) -> dict:
    """判定单指标：satisfied / contradicted / indeterminate（附理由）。"""
    name = aliases.get(_s(m.get("canonical")) or _s(m.get("metric")),
                       _s(m.get("canonical")) or _s(m.get("metric")))
    rep, red = m.get("reported") or {}, m.get("rederived") or {}
    tol = float(m.get("tolerance", DEFAULT_TOLERANCE))

    # 1) 测量一致性：报表值 vs 重推导值（§5.4 的"测量本身失效"在 L3 的形态）
    for field in ("baseline", "post"):
        rv, dv = rep.get(field), red.get(field)
        if not isinstance(rv, (int, float)) or not isinstance(dv, (int, float)):
            return {"metric": name, "state": "indeterminate",
                    "why": f"{field} 缺报表值或重推导值"}
        if abs(float(rv) - float(dv)) > tol:
                return {"metric": name, "state": "indeterminate",
                        "why": f"{field} 报表值 {rv} 与重推导值 {dv} 差超容差 {tol}"
                               "（测量不一致：平台故障或提取被污染，归因留人工）"}
    # 2) 样本量
    for field in ("baseline", "post"):
        n = rep.get(f"n_{field}", red.get(f"n_{field}"))
        ms = m.get("min_sample", DEFAULT_MIN_SAMPLE)
        if not isinstance(n, int) or n < ms:
            return {"metric": name, "state": "indeterminate",
                    "why": f"{field} 样本量 {n} 低于下限 {ms}"}
    # 3) CSAT 回应率地板
    if name == "csat":
        rr = rep.get("response_rate_post")
        floor = m.get("response_rate_floor", 0)
        if not isinstance(rr, (int, float)) or float(rr) < float(floor):
            return {"metric": name, "state": "indeterminate",
                    "why": f"CSAT 回应率 {rr} 低于地板 {floor}（无回应偏差：不可采）"}

    b, p = float(rep["baseline"]), float(rep["post"])
    thr = _pp(m.get("threshold")) or 0.0
    if name == "csat":
        ok = (p - b) * 100 >= thr  # not_down：阈值 0 → 降幅不超过 0
    elif name == "abandonment_distribution":
        d = _s((m.get("operationalization") or {}).get("direction"))
        ok = ((p - b) * 100 >= thr) if d == "up" else ((b - p) * 100 >= thr)
    else:  # containment
        ok = (p - b) * 100 >= thr
    return {"metric": name, "state": "satisfied" if ok else "contradicted",
            "why": "" if ok else f"{name}: {b}→{p}，未达阈值 {thr}pp"}


def verify_result(rs: dict) -> dict:
    checks = []

    def add(ok, item, why=""):
        checks.append({"item": item, "ok": bool(ok), "why": why})

    # claim 绑定：防上线后改 claim（freeze_record 的类比）
    claim_block = rs.get("claim") or {}
    digest = hashlib.sha256(json.dumps(claim_block, sort_keys=True,
                                       ensure_ascii=False).encode()).hexdigest()
    digest_ok = digest == _s(rs.get("claim_digest"))
    add(digest_ok, "claim_digest",
        "claim 摘要与承诺不符（claim 在承诺后被修改）" if not digest_ok else "")

    aliases = claim_block.get("metric_aliases") or rs.get("metric_aliases") or {}
    states = [_metric_state(m, aliases) for m in (rs.get("extractions") or [])]
    for st in states:
        add(st["state"] != "contradicted", f"extraction.{st['metric']}", st["why"])

    sat = [s for s in states if s["state"] == "satisfied"]
    con = [s for s in states if s["state"] == "contradicted"]
    ind = [s for s in states if s["state"] == "indeterminate"]

    if con or not digest_ok:
        verdict = "not_attained"
    elif len(sat) == 3:
        verdict = "attained"
    elif sat:
        verdict = "partially_attained"
    else:
        verdict = "indeterminate"

    failed_predicate = []
    if ind:
        failed_predicate.append("不可判定项：" + "；".join(f"{s['metric']}（{s['why']}）" for s in ind))
    if con:
        failed_predicate.append("被证伪项：" + "；".join(f"{s['metric']}（{s['why']}）" for s in con))
    return {"kind": "L3-verify", "verdict": verdict,
            "metric_states": states,
            "satisfied": len(sat), "contradicted": len(con), "indeterminate": len(ind),
            "failed_predicate": failed_predicate,
            "checks": checks,
            "failed": len([c for c in checks if not c["ok"]]),
            "total": len(checks)}


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    mode, path = sys.argv[1], sys.argv[2]
    data = json.load(open(path, encoding="utf-8"))
    res = lint_claim(data) if mode == "claim" else verify_result(data)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    extra = ""
    if mode == "verify":
        extra = f"，满足 {res['satisfied']}/3，证伪 {res['contradicted']}，不可判定 {res['indeterminate']}"
    print(f"\n[{res['kind']}] {res['verdict']}{extra}"
          f"（{res['total'] - res['failed']}/{res['total']} 结构检查通过）", file=sys.stderr)


if __name__ == "__main__":
    main()
