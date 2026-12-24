"""平台侧规范归一化工具（协议 v0.10 R9 的工程化）。

用途：A 交付的 spec.json 在字段命名/ID 格式上常有差异，平台侧做**机械归一化**，
不改判据内容。每次 A 交付后跑一遍，避免手工修补。

用法：
    python normalize_spec.py <spec.json> [--dry-run]

做三件事：
  1. ID 去文件前缀（`tests/xxx.py::test_a` → `test_a`），保留参数化后缀 `[param]`
  2. 回执补 boundary_id（从 `boundary` 键复制）
  3. 回执补 observed_defect / observed_fixed（从 `output` / `verdict` 映射）

所有动作记入 platform_normalization，保证可追溯。
"""
import json
import sys


def bare(x: str) -> str:
    return x.split("::")[-1]


def normalize(spec: dict) -> tuple[dict, list[str]]:
    acts = []

    # 1) ID 去前缀
    for key in ("f2p_ids", "heldout_ids", "guard_ids"):
        ids = spec.get(key) or []
        new = [bare(x) for x in ids]
        if new != ids:
            acts.append(f"{key} 去文件前缀（{len(ids)} 条）")
            spec[key] = new

    # 2) 回执补 boundary_id
    n_bid = 0
    for r in spec.get("boundary_receipts") or []:
        if not r.get("boundary_id") and r.get("boundary"):
            r["boundary_id"] = r["boundary"]
            n_bid += 1
    if n_bid:
        acts.append(f"回执补 boundary_id（{n_bid} 条，从 boundary 复制）")

    # 3) 回执补 observed_*
    n_obs = 0
    for r in spec.get("boundary_receipts") or []:
        if any(k.startswith("observed_") for k in r):
            continue
        r["observed_defect"] = r.get("output") or r.get("method") or ""
        v = r.get("verdict")
        r["observed_fixed"] = f"verdict: {v}" if v else "（未单列）"
        n_obs += 1
    if n_obs:
        acts.append(f"回执补 observed_defect/observed_fixed（{n_obs} 条，从 output/verdict 映射）")

    if acts:
        prev = spec.get("platform_normalization") or ""
        spec["platform_normalization"] = (
            prev + (" " if prev else "") +
            "平台侧机械归一化：" + "；".join(acts) + "。判据内容零改动。")
    return spec, acts


def main() -> None:
    path = sys.argv[1]
    dry = "--dry-run" in sys.argv
    spec = json.load(open(path, encoding="utf-8"))
    spec, acts = normalize(spec)
    if not acts:
        print("[normalize] 无需归一化")
        return
    for a in acts:
        print(f"  - {a}")
    if dry:
        print("[normalize] dry-run，未写入")
        return
    json.dump(spec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[normalize] 已写入 {path}")


if __name__ == "__main__":
    main()
