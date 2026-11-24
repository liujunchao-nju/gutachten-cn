"""校验一份案例分析报告是否遗漏了必需的检视环节。

匹配分三级证据，由强到弱：

1. **标题命中**：必检环节的名称或其别称出现在 Markdown 标题中，
   是「该环节已独立展开」的最强证据；
2. **正文命中**：出现在正文行（排除 Markdown 表格行）中，
   说明报告提及了该环节，但可能只是一带而过；
3. **缺失**：标题与正文均未出现。

同义词（别称）随检视程式定义在 YAML 的 ``aliases`` 字段中，
与「方法论即数据」的仓库立场一致：新增一套体系或其同义表述，
都不需要改代码。

设计定位仍是「提醒」而非「判分」：缺失仅表示报告中找不到对应环节，
由使用者自行判断是遗漏还是换用了本工具未收录的表述。
"""

from __future__ import annotations

import re

from .schemas import ordered_stages

STATUS_HEADING = "标题"
STATUS_BODY = "正文"
STATUS_MISSING = "缺失"
STATUS_STOPPED = "已阻断"

_STOP_DECLARATIONS = (
    "不进入下一阶层",
    "无需进入下一阶层",
    "不再审查",
    "不必再审查",
    "不构成犯罪",
    "阻却违法",
    "阻却责任",
    "正当防卫成立",
    "紧急避险成立",
    "构成要件不该当",
    "请求权不成立",
)

_LAW_CITE_RE = re.compile(r"《([^》]{2,40})》\s*第([零一二三四五六七八九十百千]+|\d+)条")


def required_checks(system: dict) -> list[tuple[str, str, str]]:
    """返回 (阶层, 检验项, 是否必检) 三元组列表，仅含必检项。"""
    out: list[tuple[str, str, str]] = []
    for stage in ordered_stages(system):
        for chk in stage.get("checks") or []:
            if chk.get("required"):
                out.append((stage["label"], chk["label"], "必检"))
    return out


def _aliases(chk: dict) -> list[str]:
    """一个检验项的全部可匹配名称：主名称 + YAML 中声明的别称。"""
    names = [chk["label"]]
    for alias in chk.get("aliases") or []:
        if alias and alias not in names:
            names.append(alias)
    return names


def _headings_with_lines(text: str) -> list[tuple[int, str]]:
    """提取 Markdown 标题行及其 1-based 行号。"""
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            out.append((lineno, stripped.lstrip("#").strip()))
    return out


def _headings(text: str) -> list[str]:
    """提取 Markdown 标题行的文字（去掉 # 前缀与首尾空白）。"""
    return [h for _, h in _headings_with_lines(text)]


def _extract_cited_laws(text: str) -> list[str]:
    """提取报告中引用的《法律》第X条列表（去重保序）。"""
    seen: list[str] = []
    for m in _LAW_CITE_RE.finditer(text):
        item = f"《{m.group(1)}》第{m.group(2)}条"
        if item not in seen:
            seen.append(item)
    return seen


def _find_stop_line(text: str) -> tuple[int, str] | None:
    """查找最早出现的递进阻断声明及其行号。"""
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("|"):
            continue
        for kw in _STOP_DECLARATIONS:
            if kw in line:
                return lineno, kw
    return None


def _matchable(text: str) -> str:
    """排除 Markdown 表格行后再做匹配。

    说明性表格（如论证深度一览）中提及的要件名并不等于该要件已展开论证，
    若不过滤会把「表格里提了一句」误判为「已覆盖」。
    """
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("|")
    )


def check_report(system: dict, text: str) -> dict:
    """比对报告正文与检视程式，输出命中、缺失、阶层顺序与递进阻断信息。

    返回 dict 保留既有键（found / missing / coverage / complete），
    并新增 details / order_issues / stopped_at / cited_laws。
    """
    headings = _headings_with_lines(text)
    raw_lines = text.splitlines()
    stop_info = _find_stop_line(text)

    details: list[dict] = []
    stage_first_line: list[tuple[int, str, int]] = []
    stages = ordered_stages(system)

    for s_idx, stage in enumerate(stages):
        stage_min_line: int | None = None
        for chk in stage.get("checks") or []:
            if not chk.get("required"):
                continue
            hit = None
            for alias in _aliases(chk):
                for lineno, h in headings:
                    if alias in h:
                        hit = {"status": STATUS_HEADING, "matched_via": alias, "line": lineno}
                        break
                if hit is not None:
                    break
            if hit is None:
                for lineno, line in enumerate(raw_lines, 1):
                    if line.lstrip().startswith("|"):
                        continue
                    if any(alias in line for alias in _aliases(chk)):
                        hit = {
                            "status": STATUS_BODY,
                            "matched_via": next(
                                a for a in _aliases(chk) if a in line
                            ),
                            "line": lineno,
                        }
                        break
            if hit is not None and hit.get("line"):
                if stage_min_line is None or hit["line"] < stage_min_line:
                    stage_min_line = hit["line"]
            if hit is None:
                hit = {"status": STATUS_MISSING, "matched_via": None, "line": None}
            details.append(
                {
                    "stage_idx": s_idx,
                    "stage": stage["label"],
                    "check": chk["label"],
                    **hit,
                }
            )
        if stage_min_line is not None:
            stage_first_line.append((s_idx, stage["label"], stage_min_line))

    # 1. 递进阻断豁免：若前阶出现阻断声明，且阻断前已有环节命中，则后续未命中的环节标为「已阻断」
    stopped_at: str | None = None
    if stop_info is not None:
        stop_line, stop_kw = stop_info
        has_hit_before_stop = any(
            d["status"] != STATUS_MISSING and (d["line"] or 0) <= stop_line
            for d in details
        )
        if has_hit_before_stop:
            last_hit_stage = max(
                (d["stage_idx"] for d in details if d["status"] != STATUS_MISSING and (d["line"] or 0) <= stop_line),
                default=-1,
            )
            stopped_count = 0
            for d in details:
                if d["status"] == STATUS_MISSING and d["stage_idx"] > last_hit_stage:
                    d["status"] = STATUS_STOPPED
                    d["matched_via"] = stop_kw
                    stopped_count += 1
            if stopped_count:
                stopped_at = f"第 {stop_line} 行（{stop_kw}）"

    # 2. 阶层顺序校验
    order_issues: list[str] = []
    for i in range(len(stage_first_line) - 1):
        idx_a, label_a, line_a = stage_first_line[i]
        idx_b, label_b, line_b = stage_first_line[i + 1]
        if line_b < line_a:
            order_issues.append(
                f"「{label_b}」（第 {line_b} 行）出现在前置阶层「{label_a}」（第 {line_a} 行）之前，疑似阶层顺序倒置"
            )

    found = [
        f"{d['stage']} / {d['check']}"
        for d in details
        if d["status"] in (STATUS_HEADING, STATUS_BODY)
    ]
    missing = [
        f"{d['stage']} / {d['check']}"
        for d in details
        if d["status"] == STATUS_MISSING
    ]
    active_total = sum(1 for d in details if d["status"] != STATUS_STOPPED)
    coverage = (len(found) / active_total * 100) if active_total else 100.0
    return {
        "system": system["system"],
        "label": system["label"],
        "found": found,
        "missing": missing,
        "details": details,
        "total_required": len(details),
        "coverage": round(coverage, 1),
        "complete": not missing,
        "order_issues": order_issues,
        "stopped_at": stopped_at,
        "cited_laws": _extract_cited_laws(text),
    }


def format_result(result: dict) -> str:
    """纯文本报告（默认输出）。"""
    n_head = sum(1 for d in result["details"] if d["status"] == STATUS_HEADING)
    n_body = sum(1 for d in result["details"] if d["status"] == STATUS_BODY)
    n_stop = sum(1 for d in result["details"] if d["status"] == STATUS_STOPPED)
    lines = [
        f"体系：{result['label']}（{result['system']}）",
        f"必检环节：{result['total_required']} 项，"
        f"标题命中 {n_head} 项，正文命中 {n_body} 项，"
        f"已阻断 {n_stop} 项，"
        f"缺失 {len(result['missing'])} 项，"
        f"覆盖率 {result['coverage']}%",
    ]
    if result.get("stopped_at"):
        lines.append(f"递进阻断：{result['stopped_at']}")
    if result.get("order_issues"):
        lines.append("")
        lines.append("阶层顺序预警：")
        for issue in result["order_issues"]:
            lines.append(f"  - {issue}")
    if result["missing"]:
        lines.append("")
        lines.append("缺失环节：")
        for item in result["missing"]:
            lines.append(f"  - {item}")
    else:
        lines.append("")
        lines.append("全部有效必检环节已覆盖。")
    return "\n".join(lines)


def format_result_md(result: dict) -> str:
    """Markdown 报告，便于留档或贴进 issue。"""
    n_head = sum(1 for d in result["details"] if d["status"] == STATUS_HEADING)
    n_body = sum(1 for d in result["details"] if d["status"] == STATUS_BODY)
    lines = [
        f"# 检视校验报告：{result['label']}",
        "",
        f"- 体系：`{result['system']}`",
        f"- 必检环节：{result['total_required']} 项"
        f"（标题命中 {n_head} / 正文命中 {n_body} / 缺失 {len(result['missing'])}）",
        f"- 覆盖率：{result['coverage']}%",
        "",
        "| 阶层 | 必检环节 | 结果 | 命中方式 |",
        "|---|---|---|---|",
    ]
    for d in result["details"]:
        via = d["matched_via"] or "-"
        lines.append(f"| {d['stage']} | {d['check']} | {d['status']} | {via} |")
    lines.append("")
    if result["missing"]:
        lines.append("**缺失环节**：")
        lines.append("")
        for item in result["missing"]:
            lines.append(f"- {item}")
    else:
        lines.append("全部必检环节已覆盖。")
    lines.append("")
    lines.append("> 本报告仅作提醒，不判分；缺失可能是遗漏，也可能是换用了未收录的同义表述。")
    return "\n".join(lines)
