"""判据质量 lint（协议 v0.9 的机器部分）。

三类检查（对应 #16 审计的恒真断言与 #13 的 helper 断言盲区）：

  1. tautology_suspect：断言的表达式里**没有任何被测实现的引用**（既无导入名，
     也无由导入名派生出的局部变量）——它要么在测测试自己，要么恒真。
     #16 的核心发现（part1_f2p.py:130 用测试自建的正则匹配自建字符串）就属此类。
  2. assert_in_helper：test_* 函数体内没有 assert，且它调用了本文件的非 test 函数
     ——断言可能藏在 helper 里（平台断言多样性 lint 只扫 test_* 函数体，会漏）。
  3. no_assert：test_* 函数体内完全没有 assert（空测试）。

用法：
    python criterion_lint.py <test_file.py> [--impl wcwidth] [--impl HyperlinkParams]
    python criterion_lint.py selftest
"""

from __future__ import annotations

import ast
import sys


_PY_BUILTINS = {
    "len", "print", "range", "list", "dict", "set", "tuple", "str", "int", "float",
    "bool", "sorted", "sum", "min", "max", "abs", "any", "all", "enumerate", "zip",
    "map", "filter", "open", "type", "isinstance", "getattr", "setattr", "repr",
    "id", "hash", "iter", "next", "reversed", "round", "format", "object", "super",
    "Exception", "ValueError", "TypeError", "KeyError", "RuntimeError", "None",
    "True", "False", "self", "cls",
}

STDLIB_HINT = {
    "re", "os", "sys", "json", "time", "itertools", "functools", "collections",
    "typing", "math", "string", "random", "textwrap", "unicodedata", "pathlib",
    "subprocess", "tempfile", "io", "contextlib", "warnings", "threading",
    "weakref", "gc", "inspect", "dataclasses", "enum", "abc", "copy", "operator",
    "statistics", "decimal", "fractions", "datetime", "uuid", "hashlib", "base64",
    "zlib", "struct", "csv", "sqlite3", "logging", "argparse", "pytest", "unittest",
    "types", "traceback", "shutil", "glob", "difflib", "pprint", "ast", "builtins",
}


def auto_modules(tree: ast.AST) -> set[str]:
    """从导入里推断被测模块（排除 stdlib 与测试框架）。"""
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root not in STDLIB_HINT:
                mods.add(root)
        elif isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split(".")[0]
                if root not in STDLIB_HINT:
                    mods.add(root)
    return mods


def _impl_names(tree: ast.AST, modules: set[str]) -> set[str]:
    """收集从被测模块导入的名字（含 from X import Y 的 Y 与 import X as Z 的 Z）。"""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod in modules:
                for a in node.names:
                    names.add(a.asname or a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in modules:
                    names.add(a.asname or a.name.split(".")[0])
    return names


def _helper_map(tree: ast.AST, impl: set[str]) -> dict[str, bool]:
    """模块级 helper 名 → 其函数体是否引用被测实现（两级解析）。"""
    m = {}
    # 函数与类都算：class _ClockSigner(TimestampSigner) 通过基类继承成为实现派生
    defs = [n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    changed = True
    while changed:
        changed = False
        for n in defs:
            if n.name.startswith("test"):
                continue
            refs = _refs(n)
            uses = bool(refs & impl) or any(m.get(r) for r in refs)
            if uses and not m.get(n.name):
                m[n.name] = True
                changed = True
            m.setdefault(n.name, False)
    return m


def _same_expr(a: ast.AST, b: ast.AST) -> bool:
    """两个表达式是否同构（忽略位置信息）。"""
    return ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False)


def _helper_has_assert(tree: ast.AST, name: str) -> bool:
    """模块级 helper 函数体内是否有 assert（helper 模式合法的前提）。"""
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return any(isinstance(x, ast.Assert) for x in ast.walk(n))
    return False


def _constant_flags(func: ast.FunctionDef) -> set[str]:
    """测试内被赋值为常量的变量名（空测试防护标记：padded_seen = True）。"""
    flags = set()
    for n in ast.walk(func):
        if isinstance(n, ast.Assign):
            if isinstance(n.value, ast.Constant):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        flags.add(t.id)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.value, ast.Constant):
            if isinstance(n.target, ast.Name):
                flags.add(n.target.id)
    return flags


def _compiled(node: ast.AST) -> set[str]:
    """测试内由 re.compile(...) 赋值得到的名字（预言机对象）。"""
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Assign, ast.AnnAssign)):
            targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
            v = sub.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) \
                    and v.func.attr == "compile":
                for t in targets:
                    if isinstance(t, ast.Name):
                        out.add(t.id)
    return out


def _refs(node: ast.AST) -> set[str]:
    """表达式里引用的裸名与属性根名。"""
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            out.add(sub.id)
        elif isinstance(sub, ast.Attribute):
            root = sub
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name):
                out.add(root.id)
    return out


def _class_of(func: ast.FunctionDef, inst: str):
    """从 `inst = SomeClass(...)` 推断实例的类，返回函数内的 ClassDef 或 None。"""
    cls_name = None
    for n in ast.walk(func):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id == inst \
                        and isinstance(n.value, ast.Call) \
                        and isinstance(n.value.func, ast.Name):
                    cls_name = n.value.func.id
    if cls_name is None:
        return None
    for n in ast.walk(func):
        if isinstance(n, ast.ClassDef) and n.name == cls_name:
            return n
    return None


def _derived(func: ast.FunctionDef, impl: set[str]) -> set[str]:
    """函数内由实现名派生出的局部变量（赋值/循环/comprehension，迭代到不动点）。"""
    derived: set[str] = set()
    changed = True
    while changed:
        changed = False
        known = impl | derived
        # 闭包可达：嵌套函数被注册给实现（impl.connect(cb, ...)）时，
        # 该回调体内引用的全部名字经"实现调用 → 回调执行"链路成为实现可达
        # （blinker 模式：sig.connect(receiver) → sig.send → receiver → log.append）
        nested = {n.name: n for n in ast.walk(func)
                  if isinstance(n, ast.FunctionDef) and n is not func}
        # 装饰器注册：@sig.connect_via(...) 装饰的嵌套函数——其体经
        # "实现调用 → 装饰的函数执行"链路可达
        for fn in nested.values():
            for dec in fn.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) \
                        and isinstance(dec.func.value, ast.Name) \
                        and dec.func.value.id in known:
                    for x in ast.walk(fn):
                        if isinstance(x, ast.Name) and x.id not in derived \
                                and x.id not in _PY_BUILTINS:
                            derived.add(x.id)
                            changed = True
        for n in ast.walk(func):
            if not isinstance(n, ast.Call):
                continue
            # 注册调用：impl.method(cb) 或 impl_fn(cb)——两种形态都算
            if isinstance(n.func, ast.Attribute):
                if not (isinstance(n.func.value, ast.Name) and n.func.value.id in known):
                    continue
            elif isinstance(n.func, ast.Name):
                if n.func.id not in known:
                    continue
            else:
                continue
            callbacks = []
            for arg in list(n.args) + [kw.value for kw in n.keywords]:
                if isinstance(arg, ast.Name) and arg.id in nested:
                    callbacks.append(nested[arg.id])
                elif isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name) \
                        and arg.func.id in nested:
                    # fn(gen())：生成器/工厂函数被调用后交给实现
                    callbacks.append(nested[arg.func.id])
                elif isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Name):
                    # 本地类实例的绑定方法：listener = Listener(); sig.connect(listener.on_event)
                    cls = _class_of(func, arg.value.id)
                    if cls is not None:
                        for m in cls.body:
                            if isinstance(m, ast.FunctionDef) and m.name == arg.attr:
                                callbacks.append(m)
                    else:
                        # 内置容器的回调方法：Retrying(sleep=slept.append)——
                        # base 变量（slept）经"实现持有并调用其方法"可达
                        if arg.value.id not in derived \
                                and arg.value.id not in _PY_BUILTINS:
                            derived.add(arg.value.id)
                            changed = True
            for cb in callbacks:
                for x in ast.walk(cb):
                    if isinstance(x, ast.Name) and x.id not in derived \
                            and x.id not in _PY_BUILTINS:
                        derived.add(x.id)
                        changed = True
        # 被实现接收的参数：fn(source, ...) / s.unsign(token)——实现可任意读写
        # 这些对象的状态，断言其状态（如 source.pulled）就是断言实现的行为
        for n in ast.walk(func):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            callee_is_impl = (
                (isinstance(f, ast.Name) and f.id in known)
                or (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                    and f.value.id in known)
            )
            if not callee_is_impl:
                continue
            for a in list(n.args) + [kw.value for kw in n.keywords]:
                if isinstance(a, ast.Name) and a.id not in derived \
                        and a.id not in _PY_BUILTINS:
                    derived.add(a.id)
                    changed = True
        # 异常捕获变量：with pytest.raises(E) as exc / except E as e——
        # 捕获到的异常实例是被测实现失败路径的输出，断言其内容合法
        for n in ast.walk(func):
            if isinstance(n, ast.With):
                for item in n.items:
                    ce = item.context_expr
                    is_raises = (isinstance(ce, ast.Call) and isinstance(ce.func, ast.Attribute)
                                 and ce.func.attr in ("raises", "warns"))
                    if is_raises and isinstance(item.optional_vars, ast.Name):
                        name = item.optional_vars.id
                        if name not in derived:
                            derived.add(name)
                            changed = True
            elif isinstance(n, ast.ExceptHandler) and n.name:
                if n.name not in derived:
                    derived.add(n.name)
                    changed = True
        # 收集器模式：seen.append(v) 中 v 是实现派生 → seen 实现可达
        for n in ast.walk(func):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and isinstance(n.func.value, ast.Name):
                base = n.func.value
                arg_refs = set()
                for a in list(n.args) + [kw.value for kw in n.keywords]:
                    arg_refs |= _refs(a)
                if (arg_refs & known) and base.id not in derived \
                        and base.id not in _PY_BUILTINS:
                    derived.add(base.id)
                    changed = True
        for node in ast.walk(func):
            targets = []
            value = None
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, ast.AnnAssign):
                targets, value = [node.target], node.value
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                targets, value = [node.target], node.iter
            elif isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
                # comprehension 的迭代源与目标
                for gen in node.generators:
                    if _refs(gen.iter) & known:
                        for n in ast.walk(gen.target):
                            if isinstance(n, ast.Name) and n.id not in derived:
                                derived.add(n.id)
                                changed = True
                continue
            if value is None:
                continue
            if _refs(value) & known:
                for t in targets:
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name) and n.id not in derived:
                            derived.add(n.id)
                            changed = True
    return derived


def lint(path: str, modules: set[str] | None = None) -> dict:
    tree = ast.parse(open(path, encoding="utf-8").read())
    if not modules:
        modules = auto_modules(tree)
    impl = _impl_names(tree, modules)
    helpers = _helper_map(tree, impl)
    impl_helpers = {h for h, uses in helpers.items() if uses}
    tests = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    helper_names = {n.name for n in ast.walk(tree)
                    if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                    and not n.name.startswith("test")}
    findings = []
    for t in tests:
        asserts = [n for n in ast.walk(t) if isinstance(n, ast.Assert)]
        if not asserts:
            called = {n.func.id for n in ast.walk(t)
                      if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            local = called & helper_names
            with_assert = {h for h in local if _helper_has_assert(tree, h)}
            if not local:
                findings.append({"test": t.name, "kind": "no_assert",
                                 "detail": "测试体内无断言，也未调用本文件 helper"})
            elif not with_assert:
                findings.append({"test": t.name, "kind": "assert_in_helper",
                                 "detail": f"调用了 helper 但全部无断言: {sorted(local)}"})
            # 只要有一个被调 helper 有断言——helper 模式，合法（工厂/计算型
            # helper 无断言是正常的，它们本就不该有断言）
            continue
        derived = _derived(t, impl | impl_helpers)
        oracle = _compiled(t)
        for a in asserts:
            # R6 扩展（v0.10）：比较两侧同构 → 自比较
            cmp_node = a.test
            if isinstance(cmp_node, ast.Compare):
                sides = [cmp_node.left] + list(cmp_node.comparators)
                if len(sides) == 2 and _same_expr(sides[0], sides[1]):
                    has_call = any(isinstance(x, ast.Call) for x in ast.walk(sides[0]))
                    findings.append({
                        "test": t.name,
                        "kind": "self_comparison_info" if has_call else "self_comparison",
                        "detail": ("两侧为同构的两次调用——非恒真，但缺独立期望（v0.10 R5.9）"
                                   if has_call else "比较两侧字面同源，恒真（v0.10 R6）"),
                        "line": getattr(a, "lineno", None)})
                    continue
            refs = _refs(a.test)
            if refs & (impl | derived | impl_helpers):
                continue
            flags = _constant_flags(t)
            if refs & oracle:
                kind = "oracle_selfcheck"
            elif refs and refs <= (flags | _PY_BUILTINS):
                # 只断言测试内赋过常量的标记变量——空测试防护（vacuity guard），
                # 例如 assert padded_seen 防"循环一次都没跑"
                kind = "vacuity_guard"
            else:
                kind = "tautology_suspect"
            findings.append({
                "test": t.name, "kind": kind,
                "detail": ("引用测试内编译的正则对象——预言机自检，须有配套的差分断言"
                           if kind == "oracle_selfcheck"
                           else "只断言测试内赋过常量的标记变量——空测试防护"
                           if kind == "vacuity_guard"
                           else f"断言未引用被测实现（可用名: {sorted(impl | derived)[:4]}）"),
                "line": getattr(a, "lineno", None)})
    INFO_KINDS = {"oracle_selfcheck", "vacuity_guard", "self_comparison_info"}
    hard = [f for f in findings if f["kind"] not in INFO_KINDS]
    return {"file": path, "impl_names": sorted(impl), "tests": len(tests),
            "findings": findings, "ok": not hard}


def _selftest() -> None:
    import tempfile
    src = '''
import re
from wcwidth.hyperlink import HyperlinkParams

def test_good():
    assert HyperlinkParams.parse("\\x1b]8;;a\\x07") is not None

def test_derived_ok():
    r = HyperlinkParams.parse("\\x1b]8;;a\\x07")
    assert r is not None

def test_tautology():
    clean = "\\x1b]8;;a\\x07"
    assert re.match(r"^\\x1b\\]8;.*\\x07$", clean) is not None

def test_helper():
    _check("x")

def _check(s):
    assert s

def test_bare_helper():
    _bare("x")

def _bare(s):
    return len(s)
'''
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(src)
        p = f.name
    r = lint(p, {"wcwidth"})
    kinds = sorted((x["test"], x["kind"]) for x in r["findings"])
    expect = [("test_bare_helper", "assert_in_helper"), ("test_tautology", "tautology_suspect")]
    print("findings:", kinds)
    ok = kinds == expect
    print(f"selftest: {'PASS' if ok else 'FAIL'}（期望 {expect}）")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "selftest":
        _selftest()
        return
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    modules = None
    args = sys.argv[2:]
    if "--impl" in args:
        i = args.index("--impl")
        modules = set(args[i + 1].split(","))
    r = lint(sys.argv[1], modules)
    for f in r["findings"]:
        print(f"[{f['kind']}] {f['test']}: {f['detail']} (line {f.get('line')})")
    hard = [f for f in r["findings"]
            if f["kind"] not in ("oracle_selfcheck", "vacuity_guard", "self_comparison_info")]
    info = len(r["findings"]) - len(hard)
    print(f"\n[criteria-lint] {r['tests']} 个测试，{len(hard)} 条硬发现"
          f"{'，' + str(info) + ' 条预言机自检（信息）' if info else ''}，"
          f"{'PASS' if r['ok'] else 'FAIL'}")
    raise SystemExit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
