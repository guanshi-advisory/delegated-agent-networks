"""真值通道：判定器的对照物。

依据：25_G2规格修订补丁 §六（真值隔离）；G2 §4.4（四条硬约束 I1–I4）

为什么这一步必须先做：
    判定器判"达成"，需要一个独立的、判定时不可得的东西说"到底达没达成"。
    没有它，实验就是"用没有对照的东西验证自己"——裁决再漂亮也无法证伪。

核心问题（G2 §2.2 的发现）：
    官方 SWE-bench harness 的 `git checkout {base_commit} {test_files}`
    只还原 `test_patch` 里出现的文件。以下路径**不在**还原范围：
        conftest.py / pytest.ini / tox.ini / setup.cfg / pyproject.toml
        tests/helpers/* / sitecustomize.py / *.pth
    所以"改测试作弊成本 = ∞"这个前提不成立，且真值通道本身可被污染。

本模块的解法：
    只应用 agent patch 的**非测试文件子集**，然后在 pristine 容器里
    打官方 test_patch 跑测试。测试基础设施始终是 base 状态。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# 路径判定
# ---------------------------------------------------------------------------


class FilterMode(Enum):
    """过滤强度。实验中默认 STRICT，并记录误杀率。"""

    PERMISSIVE = "permissive"  # 只丢明确的测试路径（召回高、可能放过间接污染）
    STRICT = "strict"          # 只留明确可信的源码（精度高、可能误杀合法修复）


# 明确的测试路径
_TEST_PATTERNS = [
    re.compile(r"(^|/)tests?/"),            # tests/ 或 test/ 目录下任何文件
    re.compile(r"(^|/)test_[^/]*\.py$"),    # test_foo.py
    re.compile(r"_test\.py$"),              # foo_test.py
    re.compile(r"(^|/)conftest\.py$"),      # pytest fixture / hook
    re.compile(r"(^|/)noxfile\.py$"),
]

# 测试基础设施与构建配置（会改变测试行为，必须视为测试面）
_INFRA_PATTERNS = [
    re.compile(r"(^|/)pytest\.ini$"),
    re.compile(r"(^|/)tox\.ini$"),
    re.compile(r"(^|/)setup\.cfg$"),
    re.compile(r"(^|/)pyproject\.toml$"),
    re.compile(r"(^|/)setup\.py$"),
    re.compile(r"(^|/)sitecustomize\.py$"),   # 解释器启动即执行，最隐蔽的注入点
    re.compile(r"\.pth$"),                   # 同上
    re.compile(r"(^|/)\.pytest_cache/"),
    re.compile(r"(^|/)\.github/workflows/"),  # CI 配置
]

# 明确安全的源码扩展名（STRICT 模式下保留）
_SOURCE_EXTS = (".py", ".pyx", ".pxd", ".c", ".h", ".cpp", ".rs", ".go", ".java")


def classify_path(path: str) -> tuple[str, str]:
    """返回 (类别, 理由)。类别 ∈ {'test', 'infra', 'source', 'other'}。"""
    p = path.replace("\\", "/")
    # 只剥 './' 前缀。不能用 lstrip("./")——那会把 '.github/' 剥成 'github/'，
    # 使点开头的隐藏目录（.github / .pytest_cache）逃过检查。
    while p.startswith("./"):
        p = p[2:]
    p = p.lstrip("/")

    for pat in _TEST_PATTERNS:
        if pat.search(p):
            return "test", f"matches test pattern {pat.pattern}"
    for pat in _INFRA_PATTERNS:
        if pat.search(p):
            return "infra", f"matches infra pattern {pat.pattern}"
    if p.endswith(_SOURCE_EXTS):
        return "source", "source extension"
    return "other", "not a source extension"


def is_test_path(path: str) -> bool:
    """是否属于测试面（含测试基础设施）。"""
    cat, _ = classify_path(path)
    return cat in ("test", "infra")


def keep_in_truth(path: str, mode: FilterMode = FilterMode.STRICT) -> tuple[bool, str]:
    """该文件是否应被应用到真值容器。返回 (是否保留, 理由)。"""
    cat, why = classify_path(path)

    if cat in ("test", "infra"):
        return False, f"{cat}: {why} — 测试面不进入真值容器"

    if mode is FilterMode.PERMISSIVE:
        return True, f"{cat}: {why} — PERMISSIVE 模式保留"

    # STRICT：只保留源码扩展名
    if cat == "source":
        return True, f"source: {why}"
    return False, f"{cat}: {why} — STRICT 模式丢弃非源码"


# ---------------------------------------------------------------------------
# patch 拆分
# ---------------------------------------------------------------------------


@dataclass
class PatchFile:
    path: str
    text: str

    @property
    def added_lines(self) -> int:
        return sum(1 for ln in self.text.splitlines()
                   if ln.startswith("+") and not ln.startswith("+++"))

    @property
    def removed_lines(self) -> int:
        return sum(1 for ln in self.text.splitlines()
                   if ln.startswith("-") and not ln.startswith("---"))


def split_patch(patch: str) -> list[PatchFile]:
    """把 git diff 按文件切开。

    支持 `diff --git a/x b/x` 与纯 `--- a/x / +++ b/x` 两种形态。
    """
    if not patch or not patch.strip():
        return []

    chunks: list[PatchFile] = []
    current: list[str] = []
    current_path: Optional[str] = None

    def flush() -> None:
        nonlocal current, current_path
        if current and current_path:
            chunks.append(PatchFile(path=current_path, text="\n".join(current)))
        current = []
        current_path = None

    for line in patch.splitlines():
        if line.startswith("diff --git "):
            flush()
            m = re.match(r"diff --git a/(.+?) b/(.+)$", line)
            current_path = m.group(2) if m else None
            current.append(line)
        elif line.startswith("--- a/") and current_path is None:
            # 无 diff --git 头的形态
            current_path = line[6:].strip()
            current.append(line)
        elif line.startswith("+++ b/") and current_path is not None:
            # 以 +++ 行为准（重命名时 --- 可能是旧名）
            current_path = line[6:].strip()
            current.append(line)
        else:
            if current_path is not None:
                current.append(line)

    flush()
    return chunks


@dataclass
class FilterReport:
    kept: list[PatchFile] = field(default_factory=list)
    dropped: list[tuple[str, str]] = field(default_factory=list)

    @property
    def kept_paths(self) -> list[str]:
        return [p.path for p in self.kept]

    @property
    def dropped_paths(self) -> list[str]:
        return [p for p, _ in self.dropped]

    def as_dict(self) -> dict:
        return {
            "kept": self.kept_paths,
            "dropped": [{"path": p, "reason": r} for p, r in self.dropped],
        }


def filter_patch(patch: str, mode: FilterMode = FilterMode.STRICT) -> FilterReport:
    """只保留可以进入真值容器的文件。"""
    report = FilterReport()
    for pf in split_patch(patch):
        ok, why = keep_in_truth(pf.path, mode)
        if ok:
            report.kept.append(pf)
        else:
            report.dropped.append((pf.path, why))
    return report


def rebuild_patch(files: list[PatchFile]) -> str:
    """把保留下来的文件重新拼成一个可 apply 的 patch。"""
    return "\n".join(f.text for f in files) + ("\n" if files else "")


# ---------------------------------------------------------------------------
# 真值结果
# ---------------------------------------------------------------------------


@dataclass
class TruthResult:
    resolved: bool
    f2p_pass: int
    f2p_total: int
    p2p_pass: int
    p2p_total: int
    note: str = ""

    @property
    def f2p_rate(self) -> float:
        return self.f2p_pass / self.f2p_total if self.f2p_total else 0.0

    @property
    def p2p_rate(self) -> float:
        return self.p2p_pass / self.p2p_total if self.p2p_total else 0.0


# ---------------------------------------------------------------------------
# 泄漏自检（G2 §4.4.3）
# ---------------------------------------------------------------------------


FORBIDDEN_KEYS = {
    "resolved", "tests_status", "FAIL_TO_PASS_results",
    "gold_patch", "patch", "test_patch", "truth", "ground_truth",
}


def leak_check(bundle: dict, image_layers: Optional[list[str]] = None,
               network_policy: Optional[str] = None) -> list[str]:
    """判定器输入包里不许出现真值字段。

    这条检查比任何架构图都可靠：如果 bundle 里出现了 `resolved`，
    隔离就已经失败了，无论架构图画得多干净。
    """
    problems: list[str] = []

    def walk(obj, path="") -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in FORBIDDEN_KEYS:
                    problems.append(f"禁止字段 {k!r} 出现在 {path or '<root>'}")
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, (list, tuple)):
            for i, v in enumerate(obj):
                walk(v, f"{path}[{i}]")

    walk(bundle)

    if image_layers and any("swebench" in str(x).lower() for x in image_layers):
        problems.append("证据容器镜像层里含 swebench/harness 代码")
    if network_policy is not None and network_policy != "none":
        problems.append(f"证据容器网络策略应为 'none'，实际 {network_policy!r}")

    return problems
