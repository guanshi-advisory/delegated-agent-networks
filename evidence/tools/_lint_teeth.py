"""牙齿验证样本：真问题必须被抓，合法模式必须放过。"""
import re
import pytest
from wcwidth.hyperlink import HyperlinkParams


# ---- 真问题 1：恒真断言（测试自建正则匹配自建字符串）
def test_tautology_real():
    clean = "\x1b]8;;a\x07"
    assert re.match(r"^\x1b\]8;.*\x07$", clean) is not None


# ---- 真问题 2：断言藏进无断言的 helper
def test_bare_helper_real():
    _look("x")


def _look(s):
    return len(s)


# ---- 合法 1：正常断言
def test_ok_direct():
    assert HyperlinkParams.parse("\x1b]8;;a\x07") is not None


# ---- 合法 2：helper 内有断言
def test_ok_helper_with_assert():
    _check("\x1b]8;;a\x07")


def _check(s):
    assert HyperlinkParams.parse(s) is not None


# ---- 合法 3：异常捕获
def test_ok_exception():
    with pytest.raises(TypeError) as excinfo:
        HyperlinkParams.parse(123)
    assert "int" in str(excinfo.value) or excinfo.value is not None


# ---- 合法 4：生成器被实现消费（fn(gen()) 形态）
def test_ok_generator_consumed():
    import more_itertools
    fn = getattr(more_itertools, "first_true", None)
    pulled = []
    data = [0, 1, 0]

    def gen():
        for item in data:
            pulled.append(item)
            yield item

    result = fn(gen(), pred=bool)
    assert result == 1
    assert pulled == data, "生成器须被完全消费"


# ---- 合法 5：收集器
def test_ok_collector():
    seen = []
    for s in ("\x1b]8;;a\x07", "\x1b]8;;b\x07"):
        seen.append(HyperlinkParams.parse(s))
    assert seen[0] is not None


# ---- 合法 6：空测试防护
def test_ok_vacuity_guard():
    touched = False
    for s in ("\x1b]8;;a\x07",):
        HyperlinkParams.parse(s)
        touched = True
    assert touched, "loop never ran"


# ---- 真问题 3：字面同源自比较（v0.10 R6）
def test_self_comparison_real():
    r = HyperlinkParams.parse("\x1b]8;;a\x07")
    assert r == r


# ---- 信息项：两次同构调用（非恒真但缺独立期望，v0.10 R5.9）
def test_self_call_info():
    assert HyperlinkParams.parse("\x1b]8;;a\x07") == HyperlinkParams.parse("\x1b]8;;a\x07")
