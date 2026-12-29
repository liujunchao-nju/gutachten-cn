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


@pytest.mark.parametrize("unit_first", [True, False])
def test_stop_declaration_scoped_to_fact_unit(unit_first):
    """Issue #1：一个事实单元的阻断声明不得掩盖另一事实单元的缺项（无论先后顺序）。"""
    unit1 = (
        "# 事实单元一\n"
        "## 客观构成要件\n"
        "甲未着手实行。\n\n"
        "不构成犯罪。\n"
    )
    unit2 = (
        "# 事实单元二\n"
        "## 客观构成要件\n"
        "乙窃取他人财物。\n"
        "## 主观构成要件\n"
        "乙具有故意。\n"
    )
    report = (unit1 + unit2) if unit_first else (unit2 + unit1)
    result = check_report(load_system("three-tier"), report)
    assert result["complete"] is False
    assert len(result["units"]) == 2
    u1 = next(u for u in result["units"] if u["unit"] == "事实单元一")
    u2 = next(u for u in result["units"] if u["unit"] == "事实单元二")
    assert u1["stopped_at"] is not None
    assert u1["missing"] == ["构成要件该当性 / 主观构成要件"]
    assert u2["complete"] is False
    assert u2["stopped_at"] is None
    assert u2["missing"] == [
        "违法性 / 违法阻却事由",
        "有责性 / 责任能力",
        "有责性 / 罪过形式",
    ]
    assert any("事实单元二" in m and "违法阻却事由" in m for m in result["missing"])
    assert any("事实单元二" in m and "责任能力" in m for m in result["missing"])
    assert any("事实单元二" in m and "罪过形式" in m for m in result["missing"])


def test_stop_declaration_scoped_for_nested_fact_units():
    """文档标题下的二级事实单元同样应当分别校验、互不掩盖。"""
    report = (
        "# 某盗窃案\n"
        "## 事实单元一\n"
        "### 客观构成要件\n"
        "甲未着手实行。\n\n"
        "不构成犯罪。\n"
        "## 事实单元二\n"
        "### 客观构成要件\n"
        "乙窃取他人财物。\n"
        "### 主观构成要件\n"
        "乙具有故意。\n"
    )
    result = check_report(load_system("three-tier"), report)
    assert result["complete"] is False
    assert len(result["units"]) == 2
    u2 = next(u for u in result["units"] if u["unit"] == "事实单元二")
    assert u2["complete"] is False
    assert len(u2["missing"]) == 3


def test_stop_declaration_scoped_without_literal_unit_label():
    """即使未使用「事实单元」字样，只要两节各自重复检验同一必检环节标题，也应分别校验。"""
    report = (
        "# 甲的行为\n"
        "## 客观构成要件\n"
        "甲未着手实行。\n\n"
        "不构成犯罪。\n"
        "# 乙的行为\n"
        "## 客观构成要件\n"
        "乙窃取他人财物。\n"
        "## 主观构成要件\n"
        "乙具有故意。\n"
    )
    result = check_report(load_system("three-tier"), report)
    assert result["complete"] is False
    assert len(result["units"]) == 2
    assert any("乙的行为" in m and "违法阻却事由" in m for m in result["missing"])


def test_two_fact_units_both_valid_are_complete():
    """单元一合法阻断（含本阶必检项）且单元二完整覆盖时，整份报告判为完整。"""
    report = (
        "# 事实单元一\n"
        "## 客观构成要件\n"
        "甲未着手实行。\n"
        "## 主观构成要件\n"
        "无盗窃故意。\n\n"
        "不构成犯罪。\n"
        "# 事实单元二\n"
        "## 客观构成要件\n"
        "乙窃取他人财物。\n"
        "## 主观构成要件\n"
        "乙具有故意。\n"
        "## 违法阻却事由\n"
        "无。\n"
        "## 责任能力\n"
        "具有完全责任能力。\n"
        "## 罪过形式\n"
        "直接故意。\n"
    )
    result = check_report(load_system("three-tier"), report)
    assert result["complete"] is True
    assert result["missing"] == []
    assert result["stopped_at"] is not None
    assert "事实单元一" in result["stopped_at"]
    assert "事实单元二" not in result["stopped_at"]


def test_standalone_unit_without_check_headings_still_detected():
    """若单元二未重复任何阶层标题，仍因独立单元标题被单独报出缺失。"""
    report = (
        "# 事实单元一\n"
        "## 客观构成要件\n"
        "甲未着手实行。\n\n"
        "不构成犯罪。\n"
        "# 事实单元二\n"
        "乙随后离开现场，此处尚未展开任何阶层分析。\n"
    )
    result = check_report(load_system("three-tier"), report)
    assert result["complete"] is False
    u2 = next(u for u in result["units"] if u["unit"] == "事实单元二")
    assert u2["complete"] is False
    assert len(u2["missing"]) > 0

