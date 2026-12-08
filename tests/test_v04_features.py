"""v0.4.0 新特性测试：DOCX 标题还原校验、论证深度分析、HTML 校验报告、新增三罪程式与 MCP Server。"""

from __future__ import annotations

import json
import zipfile

from gutachten_cn import (
    check_report,
    extract_docx_markdown,
    format_result_html,
    format_result_md,
    load_system,
)
from gutachten_cn.cli import main as cli_main
from gutachten_cn.mcp_server import handle_request


def _make_heading_docx(path, items: list[tuple[int, str]]) -> None:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    chunks = []
    for lvl, text in items:
        if lvl > 0:
            chunks.append(
                f'<w:p><w:pPr><w:pStyle w:val="Heading{lvl}"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'
            )
        else:
            chunks.append(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>")
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{ns}"><w:body>{"".join(chunks)}</w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)


def test_docx_extraction_preserves_headings_and_passes_check(tmp_path):
    docx = tmp_path / "report.docx"
    _make_heading_docx(
        docx,
        [
            (1, "一、构成要件该当性"),
            (2, "（一）客观构成要件"),
            (0, "依据《刑法》第263条，甲当场实施暴力压制被害人反抗并劫取财物，符合客观要件。"),
            (2, "（二）主观构成要件"),
            (0, "甲明知暴力压制反抗并具有非法占有目的，具备抢劫故意。"),
            (1, "二、违法性"),
            (2, "违法阻却事由"),
            (0, "本案不存在正当防卫、紧急避险等违法阻却事由。"),
            (1, "三、有责性"),
            (2, "责任能力"),
            (0, "甲已满十八周岁，具备完全刑事责任能力。"),
            (2, "罪过形式"),
            (0, "甲系直接故意犯罪。"),
            (1, "四、加重情节"),
            (2, "第 263 条八种加重情节"),
            (0, "经核查本案构成入户抢劫。"),
        ],
    )
    md_text = extract_docx_markdown(docx)
    assert "# 一、构成要件该当性" in md_text
    assert "## （一）客观构成要件" in md_text
    res = check_report(load_system("offense-robbery"), md_text)
    assert res["complete"] is True
    assert "《刑法》第263条" in res["cited_laws"]
    assert res["depth_profile"]

    html_out = format_result_html(res)
    assert "<!DOCTYPE html>" in html_out
    assert "http://" not in html_out and "https://" not in html_out

    md_report = format_result_md(res)
    assert "《刑法》第263条" in md_report


def test_new_offense_schemas_load_and_cli_html(tmp_path):
    for name in ("offense-robbery", "offense-assault", "offense-embezzlement"):
        sys_obj = load_system(name)
        assert sys_obj["domain"] == "criminal"
        assert len(sys_obj["stages"]) == 4

    out_html = tmp_path / "check.html"
    rc = cli_main(["check", "--system", "three-tier", "--file", "examples/criminal_sample.md", "--format", "html", "--out", str(out_html)])
    assert rc == 0
    html_text = out_html.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert "论证篇幅分布" in html_text


def test_gutachten_mcp_server():
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "gutachten-cn"
    listed = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "gutachten_list_systems", "arguments": {}}})
    payload = json.loads(listed["result"]["content"][0]["text"])
    assert payload["count"] == 20
