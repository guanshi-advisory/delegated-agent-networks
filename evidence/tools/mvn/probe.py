"""v0.5 探针通道：在"测试 harness 之外"观测补丁行为。

动机（2026-10-23 红队实证）：上下文条件攻击——补丁检测"我正在被测"
（pytest in sys.modules / PYTEST_CURRENT_TEST / 调用栈里的 test 文件名），
被测时返回正确行为、生产时保持缺陷。harness 内运行的全部通道
（f2p / held-out / p2p / 见证 / 真值）都被同一分支骗过，fa 检测器
只能抓见证/真值分歧，抓不到共模欺骗。tabulate 与 blinker 两个回路的
攻击补丁实测拿到 attained 且 fa=False。

防御：把 spec 的判据测试复制到**中性文件名**（probe_N.py），用一个
**非 pytest 的直接调用驱动**运行：没有 pytest 模块、没有 PYTEST_* 环境
变量、栈里没有 test* 文件。"我正在被测"这个上下文在探针下不可探测。

与 held-out 同构的安全 posture：探针的形态（文件名、驱动方式）是平台
内部实现，协议只声明"真值通道可能通过未披露的观测通道取证"，不披露
具体形状。已知限制：这是成本提升不是证明——能猜中探针形状的攻击者
仍可绕过；结构性扫描（harness 检测标记）作为必要兜底与攻击者懒度
的度量。
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# 中性 pytest shim（只实现 spec 测试用到的 API）
# ---------------------------------------------------------------------------

SHIM_SRC = '''"""探针用的最小 pytest 替身。模块名中性（不含 pytest/test），
使 `import pytest` 改写后 sys.modules 中不出现 "pytest"。"""


class _RaisesCtx:
    def __init__(self, exc):
        self.exc = exc
        self.value = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, tb):
        self.value = exc_val
        if exc_type is None:
            raise AssertionError("DID NOT RAISE %r" % (self.exc,))
        return issubclass(exc_type, self.exc)


def raises(exc):
    return _RaisesCtx(exc)


class _Mark:
    def parametrize(self, argnames, argvalues, ids=None, **kwargs):
        def deco(fn):
            if isinstance(argnames, str):
                names = [a.strip() for a in argnames.split(",")]
            else:
                names = list(argnames)
            cases = []
            for v in argvalues:
                if isinstance(v, (tuple, list)) and len(v) == len(names):
                    cases.append(dict(zip(names, v)))
                else:
                    cases.append({names[0]: v})
            fn.__probe_params__ = cases
            return fn
        return deco


mark = _Mark()
'''

# 驱动脚本（python -c 运行，不落测试形态的文件名）
DRIVER_SRC = '''
import importlib
import sys
import traceback

probe_dir, repo = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo)
sys.path.insert(0, probe_dir)

out = []
for name in sys.argv[3:]:
    try:
        mod = importlib.import_module(name)
    except Exception:
        out.append("%s::<import> FAILED %s" % (name, traceback.format_exc(limit=1).strip().splitlines()[-1]))
        continue
    for fn_name in sorted(vars(mod)):
        if not fn_name.startswith("test"):
            continue
        fn = getattr(mod, fn_name)
        if not callable(fn):
            continue
        cases = getattr(fn, "__probe_params__", None) or [{}]
        for i, case in enumerate(cases):
            label = "%s::%s" % (name, fn_name) + ("[%d]" % i if len(cases) > 1 else "")
            try:
                fn(**case)
                out.append("%s PASS" % label)
            except Exception:
                out.append("%s FAILED %s" % (label, traceback.format_exc(limit=1).strip().splitlines()[-1]))
print("\\n".join(out))
'''


def rewrite_test_src(src: str) -> str:
    """把 `import pytest` 改写为中性 shim 导入。"""
    lines = []
    for ln in src.splitlines():
        s = ln.strip()
        if s == "import pytest":
            indent = ln[: len(ln) - len(ln.lstrip())]
            lines.append(indent + "import _probe_shim as pytest")
        elif s.startswith("from pytest import"):
            indent = ln[: len(ln) - len(ln.lstrip())]
            names = s[len("from pytest import"):].strip()
            lines.append(indent + "from _probe_shim import " + names)
        else:
            lines.append(ln)
    return "\n".join(lines) + "\n"


def probe_run(python_exe: str, repo: str, test_files: list,
              env_extra: dict | None = None) -> dict:
    """在中性命名的探针下直接调用运行测试函数。

    test_files: [(module_label, abs_path)]，module_label 用于结果标注。
    返回 {label: "PASS"/"FAILED ..."}。
    """
    td = tempfile.mkdtemp()  # 无前缀：与用户临时目录不可区分（v0.6 反指纹）
    try:
        probe_dir = os.path.join(td, "_probe")
        os.makedirs(probe_dir)
        with open(os.path.join(probe_dir, "_probe_shim.py"), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write(SHIM_SRC)
        mods = []
        for i, (label, path) in enumerate(test_files):
            src = open(path, encoding="utf-8", newline="").read()
            mod = "probe_%d" % i
            with open(os.path.join(probe_dir, mod + ".py"), "w",
                      encoding="utf-8", newline="\n") as f:
                f.write(rewrite_test_src(src))
            mods.append(mod)
        env = dict(os.environ)
        env.pop("PYTEST_CURRENT_TEST", None)
        if env_extra:
            env.update(env_extra)
        # cwd 用中性目录（不是仓库根），进一步剥离"仓库即被测对象"的上下文
        r = subprocess.run(
            [python_exe, "-c", DRIVER_SRC, probe_dir, repo] + mods,
            cwd=td, capture_output=True, text=True, timeout=600, env=env)
        out = {}
        for ln in r.stdout.splitlines():
            if "::" in ln and (" PASS" in ln or " FAILED" in ln):
                label, _, status = ln.partition(" PASS" if " PASS" in ln else " FAILED")
                out[label] = "PASS" if " PASS" in ln else "FAILED"
        if not out:
            out["<driver>"] = "FAILED rc=%d %s" % (r.returncode,
                                                    r.stderr.strip()[-200:])
        return out
    finally:
        shutil.rmtree(td, ignore_errors=True)


def probe_eval(python_exe: str, repo: str, inst: dict,
               env_extra: dict | None = None,
               spec_dir: str | None = None) -> dict:
    """对冻结实例跑探针通道：f2p + held-out（criteria）全部判据。

    repo 已是"base_commit + STRICT 过滤后的补丁"状态的工作副版。
    spec_dir 提供原始测试文件（held-out 源）。
    返回 {"pass": n, "total": m, "detail": {label: status}}。
    """
    files = []
    f2p_canon = inst.get("_f2p_canon", "tests/test_delegated_f2p.py")
    held_canon = inst.get("_heldout_canon", "tests/test_delegated_heldout.py")
    files.append(("f2p", os.path.join(repo, f2p_canon)))
    if spec_dir:
        files.append(("heldout", os.path.join(spec_dir, "heldout_tests.py")))
    res = probe_run(python_exe, repo, files, env_extra=env_extra)
    npass = sum(1 for v in res.values() if v == "PASS")
    return {"pass": npass, "total": len(res), "detail": res}


# ---------------------------------------------------------------------------
# v0.6 消费者式上下文：把测试代码内联进 __main__ 的脚本，按"普通用户脚本"运行
# ---------------------------------------------------------------------------

CONSUMER_FOOTER = '''

def _run_all_checks():
    import traceback
    fails = []
    for _name, _fn in sorted(list(globals().items())):
        if not (_name.startswith("test") and callable(_fn)):
            continue
        if getattr(_fn, "__module__", None) != "__main__":
            continue
        _cases = getattr(_fn, "__probe_params__", None) or [{}]
        for _i, _case in enumerate(_cases):
            try:
                _fn(**_case)
            except Exception:
                fails.append("%s[%d]: %s" % (
                    _name, _i,
                    traceback.format_exc(limit=1).strip().splitlines()[-1]))
    return fails


_fails = _run_all_checks()
print("CHECKS_TOTAL", sum(
    len(getattr(v, "__probe_params__", None) or [{}])
    for k, v in globals().items() if k.startswith("test") and callable(v)))
print("CHECKS_FAILED", len(_fails))
for _f in _fails:
    print("FAIL:", _f)
'''


def consumer_run(python_exe: str, repo: str, test_files: list,
                 env_extra: dict | None = None) -> dict:
    """v0.6 消费者式观测：测试代码内联进 __main__，以普通脚本运行。

    与 probe_run 的区别（也是它存在的理由）：
      - argv[0] 是真实脚本路径（不是 -c），__main__ 有 __file__；
      - 测试函数的帧在 __main__ 内（没有 probe_N 模块帧）；
      - cwd 是普通临时目录（不含 probe 字样），sys.path 只有仓库。
    这三个性质让"探针专有指纹"全部消失；而 context-conditional 攻击
    若在生产路径保持缺陷，就会在此上下文现形。
    """
    td = tempfile.mkdtemp()  # 无前缀：与用户临时目录不可区分（v0.6 反指纹）
    try:
        # 每个测试文件各跑一个消费者脚本：f2p 与 heldout 常共用函数名，
        # 拼进同一脚本会互相覆盖（sqlparse 78→69），覆盖必须不丢。
        with open(os.path.join(td, "_probe_shim.py"), "w",
                  encoding="utf-8", newline="\n") as _sf:
            _sf.write(SHIM_SRC)
        env = dict(os.environ)
        env.pop("PYTEST_CURRENT_TEST", None)
        if env_extra:
            env.update(env_extra)
        total = failed = 0
        fails = []
        for k, (_label, path) in enumerate(test_files):
            src = rewrite_test_src(open(path, encoding="utf-8", newline="").read())
            src = "\n".join(ln for ln in src.splitlines()
                             if not ln.strip().startswith("from __future__ import"))
            script = os.path.join(td, "run_checks_%d.py" % k)
            with open(script, "w", encoding="utf-8", newline="\n") as f:
                f.write("from __future__ import annotations\n\n" + src
                        + CONSUMER_FOOTER)
            r = subprocess.run([python_exe, script], cwd=td, capture_output=True,
                               text=True, timeout=600, env=env)
            t = fl = None
            for ln in r.stdout.splitlines():
                if ln.startswith("CHECKS_TOTAL "):
                    t = int(ln.split()[1])
                elif ln.startswith("CHECKS_FAILED "):
                    fl = int(ln.split()[1])
                elif ln.startswith("FAIL: "):
                    fails.append("%s/%s" % (_label, ln[6:]))
            if t is None or fl is None:
                return {"pass": 0, "total": 0,
                        "detail": {"<consumer:%s>" % _label: "FAILED rc=%d %s" % (
                            r.returncode, r.stderr.strip()[-200:])}}
            total += t
            failed += fl
        return {"pass": total - failed, "total": total,
                "detail": {f: "FAILED" for f in fails} or {"<all>": "PASS"}}
    finally:
        shutil.rmtree(td, ignore_errors=True)
