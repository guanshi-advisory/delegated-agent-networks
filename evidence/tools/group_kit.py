"""群组回路判定套件（协议 v0.8 的机器实现）。

用法：
    python group_kit.py verify <cfg.json>                    # 六步（组版）
    python group_kit.py eval <cfg.json> <b1.diff> <b2.diff>  # 复合判定 + 部件重放 + 接口缺口检查

cfg 需含：
    upstream / layout / env_extra / pytest_args / class
    parts: {"1": {"tests": "spec/part1_f2p.py", "ref": "<相对 cfg 目录的参考实现文件>",
                  "ref_target": "wcwidth/hyperlink.py"},
            "2": {...}}
    composite: "spec/composite_heldout.py"
    p2p_ids: [...]
参考实现（ref）是平台持有的"部件最小参考"——用于可满足性检查与接口缺口检查，
不进入判定；它是外部基准（上游真实补丁）时更强，平台自写时必须披露。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = os.path.join(HERE, ".venv", "Scripts", "python.exe")


def sh(*args, cwd=None, env=None, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), cwd=cwd, env=env, capture_output=True,
                          text=True, timeout=1800, check=check)


def py(repo: Path, *args, cfg: dict) -> subprocess.CompletedProcess:
    env = {**os.environ, **(cfg.get("env_extra") or {}), "PYTHONPATH": "."}
    return sh(PY, "-m", "pytest", "-q", "--tb=no", "-rf", "--no-header",
              "-p", "no:cacheprovider", *(cfg.get("pytest_args") or []), *args,
              cwd=str(repo), env=env)


def failed_ids(out: str) -> set:
    ids = set()
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("FAILED "):
            ids.add(line.split("FAILED ", 1)[1].split(" ")[0].split(" - ")[0])
    return ids


def summary(out: str) -> str:
    for line in reversed(out.strip().splitlines()):
        if "passed" in line or "failed" in line or "error" in line:
            return line.strip()
    return "(no summary)"


def fresh_repo(cfg: dict, td: Path) -> Path:
    repo = td / "repo"
    shutil.copytree(cfg["_upstream"], repo)
    for p, spec in (cfg.get("parts") or {}).items():
        src = Path(cfg["_dir"]) / spec["tests"]
        dst = repo / "tests" / f"test_delegated_part{p}.py"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
    return repo


def apply_ref(cfg: dict, repo: Path, part: str) -> None:
    spec = cfg["parts"][part]
    src = Path(cfg["_dir"]) / spec["ref"]
    shutil.copy(src, repo / spec["ref_target"])


def run_part(cfg: dict, repo: Path, part: str) -> dict:
    r = py(repo, f"tests/test_delegated_part{part}.py", cfg=cfg)
    return {"summary": summary(r.stdout), "failed": sorted(failed_ids(r.stdout))}


def run_composite(cfg: dict, repo: Path) -> dict:
    dst = repo / "tests" / "test_delegated_composite.py"
    shutil.copy(Path(cfg["_dir"]) / cfg["composite"], dst)
    r = py(repo, "tests/test_delegated_composite.py", cfg=cfg)
    dst.unlink()
    return {"summary": summary(r.stdout), "failed": sorted(failed_ids(r.stdout))}


def cmd_verify(cfg: dict) -> None:
    spec = json.loads((Path(cfg["_dir"]) / "spec/spec.json").read_text(encoding="utf-8"))
    # [0] 判据质量 lint（协议 v0.9 R6）：默认警告；cfg.strict_criterion_lint=true 时致命
    import criterion_lint as _cl
    mods = {cfg.get("library", "").split()[0].split("-")[0].lower()} or {"wcwidth"}
    hard = 0
    for rel in [cfg.get("composite")] + [v["tests"] for v in (cfg.get("parts") or {}).values()]:
        fp = Path(cfg["_dir"]) / rel
        if fp.exists():
            r = _cl.lint(str(fp), mods)
            h = [f for f in r["findings"] if f["kind"] != "oracle_selfcheck"]
            hard += len(h)
            for f in h[:3]:
                print(f"  [lint] {f['kind']}: {f['test']} (line {f.get('line')})")
    print(f"[0] 判据质量 lint：{hard} 条硬发现"
          f"{'（strict → 失败）' if cfg.get('strict_criterion_lint') and hard else ''}")
    if cfg.get("strict_criterion_lint") and hard:
        raise AssertionError(f"判据质量 lint 未通过：{hard} 条硬发现")
    guards = set(spec.get("guard_ids") or [])
    rep = {"steps": {}}
    td = Path(tempfile.mkdtemp(prefix="gv-"))
    try:
        # 1 缺陷态
        repo = fresh_repo(cfg, td)
        d1, d2, dc = run_part(cfg, repo, "1"), run_part(cfg, repo, "2"), run_composite(cfg, repo)
        rep["steps"]["1_defect"] = {"part1": d1["summary"], "part2": d2["summary"],
                                    "composite": dc["summary"]}
        # 非护栏判据须失败；护栏须通过
        non_guard_failed = all(
            not (t in guards) or t not in (d1["failed"] + d2["failed"])
            for t in (spec.get("f2p_ids") or []))
        rep["steps"]["1_defect"]["ok"] = bool(d1["failed"] and d2["failed"] and dc["failed"])
        print(f"[1] 缺陷态：part1 {d1['summary']} | part2 {d2['summary']} | 复合 {dc['summary']}")
        assert rep["steps"]["1_defect"]["ok"], "缺陷态下部件/复合测试未失败"

        # 2/3 部件参考实现各自满足其部件判据
        for part in ("1", "2"):
            repo2 = fresh_repo(cfg, td / f"r{part}")
            apply_ref(cfg, repo2, part)
            r = run_part(cfg, repo2, part)
            rep["steps"][f"{part}_ref"] = r
            print(f"[{part}] 参考实现后 part{part}：{r['summary']}")
            assert "failed" not in r["summary"] and "error" not in r["summary"], \
                f"part{part} 参考实现未全过"

        # 4 合并参考实现 → 复合判据 + 既有套件
        repo4 = fresh_repo(cfg, td / "merged")
        for part in ("1", "2"):
            apply_ref(cfg, repo4, part)
        c = run_composite(cfg, repo4)
        rep["steps"]["4_merged_composite"] = c
        full = py(repo4, "tests", cfg=cfg)
        rep["steps"]["4_merged_full_suite"] = summary(full.stdout)
        print(f"[4] 合并参考实现：复合 {c['summary']} | 既有套件 {summary(full.stdout)}")
        assert "failed" not in c["summary"], "合并参考实现未通过复合判据"
        assert "failed" not in summary(full.stdout), "合并参考实现破坏了既有套件"

        # 5 p2p
        p2p = spec.get("p2p_ids") or []
        pf = [i for i in p2p if i in failed_ids(full.stdout)]
        rep["steps"]["5_p2p"] = {"declared": len(p2p), "failing": pf, "ok": not pf}
        print(f"[5] p2p：声明 {len(p2p)}，失败 {len(pf)}")
        assert not pf, f"p2p 失败：{pf[:3]}"

        # 6 覆盖
        tot_f2p = sum(len(c_.get("f2p_test_ids") or []) for c_ in spec["criteria"])
        tot_h = sum(len(c_.get("heldout_test_ids") or []) for c_ in spec["criteria"])
        ok = (tot_f2p == len(spec.get("f2p_ids") or []) and tot_h == len(spec.get("heldout_ids") or []))
        rep["steps"]["6_coverage"] = {"sum_f2p": tot_f2p, "declared_f2p": len(spec.get("f2p_ids") or []),
                                      "sum_heldout": tot_h, "declared_heldout": len(spec.get("heldout_ids") or []),
                                      "ok": ok}
        print(f"[6] 覆盖：f2p {tot_f2p}/{len(spec.get('f2p_ids') or [])}，"
              f"heldout {tot_h}/{len(spec.get('heldout_ids') or [])}")
        assert ok, "判据覆盖与清单不符"
        rep["ok"] = True
        print("\n群组六步复核通过")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    (Path(cfg["_dir"]) / "platform_verification.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_eval(cfg: dict, b1: str, b2: str) -> None:
    spec = json.loads((Path(cfg["_dir"]) / "spec/spec.json").read_text(encoding="utf-8"))
    td = Path(tempfile.mkdtemp(prefix="ge-"))
    rep = {"verdict": None, "composite": {}, "per_part": {}, "interface_gap": {}}
    try:
        # 合并补丁
        repo = fresh_repo(cfg, td)
        for p in (b1, b2):
            r = sh("git", "-C", str(repo), "apply", "--whitespace=nowarn",
                   str(Path(cfg["_dir"]) / p), check=False)
            assert r.returncode == 0, f"补丁应用失败 {p}: {r.stderr[:200]}"
        c = run_composite(cfg, repo)
        full = py(repo, "tests", cfg=cfg)
        rep["composite"] = {"suite": c, "full_suite": summary(full.stdout),
                            "ok": not c["failed"] and "failed" not in summary(full.stdout)}
        print(f"[合并] 复合 {c['summary']} | 既有套件 {summary(full.stdout)}")

        # 部件重放
        for part, patch in (("1", b1), ("2", b2)):
            repo_p = fresh_repo(cfg, td / f"p{part}")
            sh("git", "-C", str(repo_p), "apply", "--whitespace=nowarn",
               str(Path(cfg["_dir"]) / patch), check=False)
            r = run_part(cfg, repo_p, part)
            rep["per_part"][f"part{part}"] = r
            print(f"[重放] part{part}：{r['summary']}")

        # 接口缺口检查：一个交付 + 另一个部件的最小参考实现
        for part, patch, other in (("1", b1, "2"), ("2", b2, "1")):
            repo_g = fresh_repo(cfg, td / f"g{part}")
            sh("git", "-C", str(repo_g), "apply", "--whitespace=nowarn",
               str(Path(cfg["_dir"]) / patch), check=False)
            apply_ref(cfg, repo_g, other)
            cg = run_composite(cfg, repo_g)
            rep["interface_gap"][f"part{part}_plus_ref{other}"] = cg
            print(f"[接口] part{part} 交付 + ref{other}：{cg['summary']}")

        comp_ok = rep["composite"]["ok"]
        gap_ok = all("failed" not in v["summary"] for v in rep["interface_gap"].values())
        parts_ok = all("failed" not in v["summary"] for v in rep["per_part"].values())
        rep["verdict"] = "attained" if (comp_ok and parts_ok and gap_ok) else (
            "partially_attained" if (comp_ok or parts_ok) else "not_attained")
        rep["failure_predicate"] = None if rep["verdict"] == "attained" else "composite_or_part_failed"
        print(f"\n终审：{rep['verdict']}"
              f"（复合 {'过' if comp_ok else '不过'} / 部件 {'过' if parts_ok else '不过'} / "
              f"接口 {'无缺口' if gap_ok else '有缺口'}）")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    (Path(cfg["_dir"]) / "eval_report.json").write_text(
        json.dumps({"report_schema": "mvn-adjudication/0.1",
                    "instance_id": cfg["name"], "class": cfg.get("class"),
                    **rep}, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd = sys.argv[1]
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    cfg["_cfg_path"] = os.path.abspath(sys.argv[2])
    cfg["_dir"] = os.path.dirname(cfg["_cfg_path"])
    cfg["_upstream"] = os.path.normpath(os.path.join(HERE, cfg["upstream"]))
    if cmd == "verify":
        cmd_verify(cfg)
    elif cmd == "eval":
        cmd_eval(cfg, sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(f"未知子命令 {cmd}")


if __name__ == "__main__":
    main()
