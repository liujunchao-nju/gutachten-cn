"""零第三方依赖的 Word (.docx) 报告提取器。

将 Word 文档的 Heading 样式（Heading1-6 / 标题 1-6）还原为 Markdown 标题级别，
保留三级证据模型中的「标题命中」语义，使 `gutachten-cn check` 可直接校验 `.docx` 案例报告。
"""

from __future__ import annotations

import pathlib
import re
import zipfile
from xml.etree import ElementTree as ET

__all__ = ["DocxError", "extract_docx_markdown"]

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS
_HEADING_STYLE_RE = re.compile(r"^(?:heading|标题|title)\s*(\d)?$", re.I)


class DocxError(RuntimeError):
    """DOCX 读取失败。"""


def _heading_level(p_elem: ET.Element) -> int:
    ppr = p_elem.find(f"{W}pPr")
    if ppr is None:
        return 0
    pstyle = ppr.find(f"{W}pStyle")
    if pstyle is not None:
        val = (pstyle.get(f"{W}val") or "").strip()
        m = _HEADING_STYLE_RE.match(val)
        if m:
            return min(6, max(1, int(m.group(1) or 1)))
    outline = ppr.find(f"{W}outlineLvl")
    if outline is not None:
        raw = outline.get(f"{W}val")
        if raw is not None and raw.isdigit():
            return min(6, int(raw) + 1)
    return 0


def extract_docx_markdown(path: str | pathlib.Path) -> str:
    """读取 .docx 正文段落并还原标题层级为 Markdown 文本。"""
    src = pathlib.Path(path)
    with zipfile.ZipFile(src) as zf:
        if "word/document.xml" not in zf.namelist():
            raise DocxError(f"{src.name} 不是有效的 .docx 文件（缺少 word/document.xml）")
        root = ET.fromstring(zf.read("word/document.xml"))

    body = root.find(f"{W}body")
    if body is None:
        return ""

    lines: list[str] = []
    for child in body:
        if child.tag == f"{W}p":
            text = "".join(t.text or "" for t in child.iter(f"{W}t")).strip()
            if not text:
                continue
            lvl = _heading_level(child)
            lines.append(f"{'#' * lvl} {text}" if lvl else text)
        elif child.tag == f"{W}tbl":
            # 表格行按 Markdown 表格格式输出，确保与 check_report 表格行过滤逻辑一致
            for tr in child.findall(f"{W}tr"):
                cells = [
                    "".join(t.text or "" for t in tc.iter(f"{W}t")).strip()
                    for tc in tr.findall(f"{W}tc")
                ]
                if any(cells):
                    lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)
