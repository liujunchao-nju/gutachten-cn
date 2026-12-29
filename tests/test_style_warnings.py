"""非阻断文风与论证提醒测试（灵感源自 Eisengallus/recht-skills，MIT）。"""

from __future__ import annotations

from gutachten_cn import check_report, format_result_html, format_result_md, load_system


def test_pseudo_justification_triggers_non_blocking_warning():
    sys_tt = load_system("three-tier")
    text = (
        "# 客观构成要件\n甲的行为显而易见构成盗窃。\n"
        "# 主观构成要件\n乙具有故意。\n"
        "# 违法阻却事由\n无。\n"
        "# 责任能力\n具有。\n"
        "# 罪过形式\n直接故意。\n"
    )
    res = check_report(sys_tt, text)
    assert res["complete"] is True
    assert any("显而易见" in w for w in res["style_warnings"])
    assert "文风与论证提醒" in format_result_md(res)
    assert "文风与论证提醒" in format_result_html(res)


def test_premature_conclusion_triggers_warning():
    sys_tt = load_system("three-tier")
    text = "# 客观构成要件\n鉴于甲已构成盗窃罪，因此需检视其是否着手。\n"
    res = check_report(sys_tt, text)
    assert any("预设结论" in w for w in res["style_warnings"])


def test_code_and_table_and_quote_ignored_for_style_warnings():
    sys_tt = load_system("three-tier")
    text = (
        "# 客观构成要件\n"
        "> 辩方称“毫无疑问甲无罪”。\n"
        "| 规则 | 显而易见 |\n"
        "```md\n无需赘述。\n```\n"
    )
    res = check_report(sys_tt, text)
    assert res["style_warnings"] == []
