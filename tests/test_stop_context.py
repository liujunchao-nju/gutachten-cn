import pytest
from gutachten_cn.check import _find_stop_line, check_report
from gutachten_cn.schemas import load_system


@pytest.mark.parametrize("text", [
    "无法认定正当防卫成立，仍需审查。", "不构成犯罪吗？", "若正当防卫成立，则不构成犯罪。",
    "辩方称“正当防卫成立”。", "# 不构成犯罪", "不构成犯罪的观点并不成立。",
])
def test_ambiguous_words_do_not_skip(text):
    result = check_report(load_system("three-tier"), "# 客观构成要件\n" + text)
    assert result["stopped_at"] is None
    assert not any(row["status"] == "已阻断" for row in result["details"])


def test_stop_requires_an_explicit_line():
    assert _find_stop_line("不构成犯罪吗？\n结论：正当防卫成立，不构成犯罪。") == (2, "正当防卫成立")


def test_empty_heading_is_flagged():
    result = check_report(load_system("three-tier"), "# 客观构成要件\n# 主观构成要件\n")
    assert any("只有标题" in warning for warning in result["depth_warnings"])
