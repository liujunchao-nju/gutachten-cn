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

import html
import re

from .schemas import load_unified_laws, ordered_stages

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

# Full-line declarations only (tolerating Markdown bold/italic emphasis and standard legal lead-ins).
# A term inside a question, quotation, conditional, or denial (e.g. "无法认定正当防卫成立，仍需审查")
# must NOT exempt later stages.
STOP_PATTERN = (
    r"^(?:(?:结论|综上|因此|据此|故)[：:，,]\s*)?(" + "|".join(_STOP_DECLARATIONS) + r")"
    r"(?:[，,。；;]\s*(?:" + "|".join(_STOP_DECLARATIONS) + r"))*[。.!！]?$"
)
_STOP_LINE = re.compile(STOP_PATTERN)
_EMPHASIS_STRIP_RE = re.compile(r"[*_`]+")
_HEADING_LEVEL_RE = re.compile(r"^(#+)\s*(.*)$")
_STANDALONE_UNIT_RE = re.compile(
    r"^(?:[一二三四五六七八九十\d]+[、.．]\s*)?(?:事实)?单元[一二三四五六七八九十\d]+(?:\s*[（(][^）)]*[）)])?$"
)
_LAW_CITE_RE = re.compile(r"《([^》]{2,40})》\s*第([零一二三四五六七八九十百千]+|\d+)条")

# Pseudo-justification fillers and premature result anticipation markers (non-blocking style reminders,
# adapted from Eisengallus/recht-skills under MIT License).
_PSEUDO_JUSTIFICATION_TERMS = (
    "显而易见",
    "毋庸置疑",
    "毫无疑问",
    "不言而喻",
    "不言自明",
    "无需赘述",
    "显然成立",
    "显系",
)
_PSEUDO_JUSTIFICATION_RE = re.compile("|".join(_PSEUDO_JUSTIFICATION_TERMS))
_PREMATURE_CONCLUSION_RE = re.compile(
    r"(?:鉴于|既然).{0,24}(?:已构成|已成立|不构成犯罪|请求权不成立).{0,12}(?:故|因此|遂|应|需|须).{0,6}(?:检视|检验|分析|审查)"
)

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}


def _parse_art_num(raw: str) -> int | None:
    if raw.isdigit():
        return int(raw)
    section = 0
    number = 0
    for ch in raw:
        if ch in _CN_DIGITS:
            number = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            section += (number or 1) * _CN_UNITS[ch]
            number = 0
        else:
            return None
    return section + number


def _norm_law_name(name: str) -> str:
    cleaned = "".join(name.split()).replace("〈", "《").replace("〉", "》")
    return cleaned[len("中华人民共和国"):] if cleaned.startswith("中华人民共和国") else cleaned


def _verify_cited_laws(cited: list[str]) -> dict:
    """将报告中提取的引用法条对照统一 106+ 条白名单自动核验。"""
    unified = load_unified_laws()
    if not unified or not cited:
        return {"total_cited": len(cited), "verified": [], "unverified": list(cited), "whitelist_size": len(unified)}
    known_pairs: set[tuple[str, int]] = set()
    for rec in unified.values():
        try:
            art = int(rec["article"])
        except (TypeError, ValueError):
            continue
        known_pairs.add((_norm_law_name(rec["law"]), art))
        key = str(rec.get("key", ""))
        if "第" in key:
            known_pairs.add((_norm_law_name(key.split("第", 1)[0]), art))
    verified: list[str] = []
    unverified: list[str] = []
    for item in cited:
        m = _LAW_CITE_RE.fullmatch(item)
        if not m:
            unverified.append(item)
            continue
        num = _parse_art_num(m.group(2))
        if num is not None and (_norm_law_name(m.group(1)), num) in known_pairs:
            verified.append(item)
        else:
            unverified.append(item)
    return {"total_cited": len(cited), "verified": verified, "unverified": unverified, "whitelist_size": len(unified)}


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


def _active_lines(text: str) -> list[tuple[int, str]]:
    """过滤 fenced 代码块（```）与 HTML 注释，保留原始 1-based 行号。"""
    out: list[tuple[int, str]] = []
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or stripped.startswith("<!--"):
            continue
        out.append((lineno, line))
    return out


def _headings_from_lines(active_lines: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """提取 Markdown 标题的 (1-based 行号, 级别, 文本)。"""
    out: list[tuple[int, int, str]] = []
    for lineno, line in active_lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            m = _HEADING_LEVEL_RE.match(stripped)
            if m:
                out.append((lineno, len(m.group(1)), m.group(2).strip()))
    return out


def _headings_with_lines(text: str) -> list[tuple[int, str]]:
    """提取 Markdown 标题行及其 1-based 行号（排除代码块内 `#` 注释）。"""
    return [(lineno, title) for lineno, _, title in _headings_from_lines(_active_lines(text))]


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


def _find_style_warnings(active_lines: list[tuple[int, str]]) -> list[str]:
    """检测常见假性论证修饰语与设问预设结论（非阻断提醒，不影响 complete）。"""
    warnings: list[str] = []
    for lineno, line in active_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|") or stripped.startswith(">"):
            continue
        cleaned = _EMPHASIS_STRIP_RE.sub("", stripped)
        m_pseudo = _PSEUDO_JUSTIFICATION_RE.search(cleaned)
        if m_pseudo:
            warnings.append(
                f"第 {lineno} 行出现「{m_pseudo.group(0)}」：疑似用结论性修饰语替代具体涵摄论证，建议复核（可参考 references/gutachten-style-check.md）"
            )
        if _PREMATURE_CONCLUSION_RE.search(cleaned):
            warnings.append(
                f"第 {lineno} 行疑似在设问/检视前预设结论：鉴定式设问宜保持结果开放"
            )
    return warnings


def _find_stop_line_in_lines(active_lines: list[tuple[int, str]]) -> tuple[int, str] | None:
    """在指定行集合内查找最早出现的递进阻断声明及其原始行号。"""
    for lineno, line in active_lines:
        if line.lstrip().startswith("|"):
            continue
        cleaned = _EMPHASIS_STRIP_RE.sub("", line.strip()).strip()
        match = _STOP_LINE.fullmatch(cleaned)
        if match:
            return lineno, match.group(1)
    return None


def _find_stop_line(text: str) -> tuple[int, str] | None:
    """查找最早出现的递进阻断声明及其行号（剥离加粗/斜体标记）。"""
    return _find_stop_line_in_lines(_active_lines(text))


def _section_heading_checks(system: dict, section_headings: list[str]) -> set[tuple[int, str]]:
    """返回某节内通过标题命中的必检环节集合 {(stage_idx, check_label)}。"""
    hits: set[tuple[int, str]] = set()
    for s_idx, stage in enumerate(ordered_stages(system)):
        for chk in stage.get("checks") or []:
            if not chk.get("required"):
                continue
            for alias in _aliases(chk):
                if any(alias in h for h in section_headings):
                    hits.add((s_idx, chk["label"]))
                    break
    return hits


def _split_fact_units(
    system: dict,
    active_lines: list[tuple[int, str]],
) -> list[tuple[str, list[tuple[int, str]]]] | None:
    """识别报告中的多个独立事实单元，确保阻断声明仅在所属单元内生效。

    判定原则（自顶向下扫描标题级别 L）：
    1. 同级兄弟节中，若存在至少 2 个独立单元标题（如「# 事实单元一」「# 事实单元二」，
       不含「## 三、事实单元二：构成要件该当性」这类分阶层标题），则按独立单元拆分；
    2. 或若至少 2 个同级兄弟节的标题命中了同一个必检环节（如两节各自含「## 客观构成要件」），
       说明各节各自构成一次完整检验，亦按独立单元拆分。
    未满足上述条件时返回 None，维持单单元整体校验，避免误拆单案分阶层报告。
    """
    headings = _headings_from_lines(active_lines)
    if len(headings) < 2:
        return None
    line_pos = {lineno: idx for idx, (lineno, _) in enumerate(active_lines)}

    for level in sorted({lvl for _, lvl, _ in headings}):
        anchors = [h for h in headings if h[1] == level]
        if len(anchors) < 2:
            continue
        sections: list[tuple[str, list[tuple[int, str]], list[str]]] = []
        for lineno, _, title in anchors:
            start_idx = line_pos[lineno]
            end_lineno = next(
                (h_ln for h_ln, h_lvl, _ in headings if h_ln > lineno and h_lvl <= level),
                None,
            )
            end_idx = line_pos[end_lineno] if end_lineno is not None else len(active_lines)
            sec_lines = active_lines[start_idx:end_idx]
            sec_headings = [t for _, _, t in _headings_from_lines(sec_lines)]
            sections.append((title, sec_lines, sec_headings))

        standalone = [(title, sec_lines) for title, sec_lines, _ in sections if _STANDALONE_UNIT_RE.fullmatch(title)]
        if len(standalone) >= 2:
            return standalone

        stage_labels = [st["label"] for st in ordered_stages(system) if st.get("label")]
        candidate_sections = [
            (title, sec_lines, sec_headings[1:])
            for title, sec_lines, sec_headings in sections
            if not any(lbl in title for lbl in stage_labels)
        ]
        if len(candidate_sections) < 2:
            continue
        check_owners: dict[tuple[int, str], int] = {}
        sec_hits = [_section_heading_checks(system, child_headings) for _, _, child_headings in candidate_sections]
        for hits in sec_hits:
            for key in hits:
                check_owners[key] = check_owners.get(key, 0) + 1
        if any(count >= 2 for count in check_owners.values()):
            return [
                (title, sec_lines)
                for (title, sec_lines, _), hits in zip(candidate_sections, sec_hits)
                if hits
            ]

    return None


def _check_single_scope(
    system: dict,
    active_lines: list[tuple[int, str]],
    raw_lines: list[str],
    unit_name: str | None = None,
) -> dict:
    """在单个事实单元（或整篇单单元报告）范围内执行必检环节、阻断、顺序与深度校验。"""
    headings = [(ln, title) for ln, _, title in _headings_from_lines(active_lines)]
    active_body_lines = [
        (lineno, line)
        for lineno, line in active_lines
        if not line.lstrip().startswith("|")
    ]
    stop_info = _find_stop_line_in_lines(active_lines)
    scope_end_line = active_lines[-1][0] + 1 if active_lines else len(raw_lines) + 1

    details: list[dict] = []
    stage_first_line: list[tuple[int, str, int]] = []
    stages = ordered_stages(system)

    for s_idx, stage in enumerate(stages):
        stage_min_line: int | None = None
        for chk in stage.get("checks") or []:
            if not chk.get("required"):
                continue
            aliases = _aliases(chk)
            hit = None
            for alias in aliases:
                for lineno, h in headings:
                    if alias in h:
                        hit = {"status": STATUS_HEADING, "matched_via": alias, "line": lineno}
                        break
                if hit is not None:
                    break
            if hit is None:
                for lineno, line in active_body_lines:
                    for alias in aliases:
                        if alias in line:
                            hit = {"status": STATUS_BODY, "matched_via": alias, "line": lineno}
                            break
                    if hit is not None:
                        break
            if hit is not None and hit.get("line"):
                if stage_min_line is None or hit["line"] < stage_min_line:
                    stage_min_line = hit["line"]
            if hit is None:
                hit = {"status": STATUS_MISSING, "matched_via": None, "line": None}
            row = {
                "stage_idx": s_idx,
                "stage": stage["label"],
                "check": chk["label"],
                **hit,
            }
            if unit_name is not None:
                row["unit"] = unit_name
            details.append(row)
        if stage_min_line is not None:
            stage_first_line.append((s_idx, stage["label"], stage_min_line))

    # 1. 递进阻断豁免：若前阶出现阻断声明，且阻断前已有环节命中，则本单元后续未命中的环节标为「已阻断」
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

    # 3. 论证深度比例分析（使用互斥区间：截止到本单元内下一标题、下一命中项或单元末尾）
    boundary_lines = sorted(
        {ln for ln, _ in headings}
        | {d["line"] for d in details if d["status"] in (STATUS_HEADING, STATUS_BODY) and d.get("line")}
    )
    depth_profile: list[dict] = []
    depth_warnings: list[str] = []
    for d in details:
        if d["status"] not in (STATUS_HEADING, STATUS_BODY) or not d.get("line"):
            continue
        start_ln = d["line"]
        next_b = next((bl for bl in boundary_lines if bl > start_ln), scope_end_line)
        seg_lines = [
            ln_txt.strip()
            for ln_txt in raw_lines[start_ln : next_b - 1]
            if ln_txt.strip() and not ln_txt.lstrip().startswith("|")
        ]
        if d["status"] == STATUS_BODY and start_ln - 1 < len(raw_lines):
            seg_lines.insert(0, raw_lines[start_ln - 1].strip())
        char_count = sum(len(re.sub(r"\s+", "", s)) for s in seg_lines)
        tier = "核心详论" if char_count >= 240 else ("标准涵摄" if char_count >= 60 else "简略带过")
        dp = {
            "stage": d["stage"],
            "check": d["check"],
            "status": d["status"],
            "chars": char_count,
            "tier": tier,
        }
        if unit_name is not None:
            dp["unit"] = unit_name
        depth_profile.append(dp)
        if d["status"] == STATUS_HEADING and not char_count:
            depth_warnings.append(f"「{d['stage']} / {d['check']}」只有标题，未见紧随标题的论证正文")
        if d["status"] == STATUS_BODY and char_count < 30:
            depth_warnings.append(
                f"「{d['stage']} / {d['check']}」仅在正文提及且篇幅极短（约 {char_count} 字），请复核是否需要补足涵摄论证"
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
        "found": found,
        "missing": missing,
        "details": details,
        "total_required": len(details),
        "coverage": round(coverage, 1),
        "complete": not missing,
        "order_issues": order_issues,
        "stopped_at": stopped_at,
        "depth_profile": depth_profile,
        "depth_warnings": depth_warnings,
    }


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

    若报告包含多个独立事实单元，则分别校验各单元，阻断声明仅在所属单元内生效，
    避免某一单元的阻断声明掩盖其他单元的缺失环节。

    返回 dict 保留既有键（found / missing / coverage / complete），
    并包含 details / order_issues / stopped_at / cited_laws（多单元时另附 units）。
    """
    raw_lines = text.splitlines()
    active_lines = _active_lines(text)
    cited_laws = _extract_cited_laws(text)
    law_verification = _verify_cited_laws(cited_laws)
    style_warnings = _find_style_warnings(active_lines)

    units_split = _split_fact_units(system, active_lines)
    if units_split is None:
        single = _check_single_scope(system, active_lines, raw_lines)
        return {
            "system": system["system"],
            "label": system["label"],
            **single,
            "cited_laws": cited_laws,
            "law_verification": law_verification,
            "style_warnings": style_warnings,
        }

    unit_results: list[dict] = []
    all_details: list[dict] = []
    all_found: list[str] = []
    all_missing: list[str] = []
    all_order_issues: list[str] = []
    all_depth_profile: list[dict] = []
    all_depth_warnings: list[str] = []
    stopped_notes: list[str] = []

    for unit_title, unit_lines in units_split:
        u_res = _check_single_scope(system, unit_lines, raw_lines, unit_name=unit_title)
        unit_results.append({"unit": unit_title, **u_res})
        all_details.extend(u_res["details"])
        all_found.extend(f"{unit_title} / {item}" for item in u_res["found"])
        all_missing.extend(f"{unit_title} / {item}" for item in u_res["missing"])
        all_order_issues.extend(f"[{unit_title}] {issue}" for issue in u_res["order_issues"])
        all_depth_profile.extend(u_res["depth_profile"])
        all_depth_warnings.extend(f"[{unit_title}] {warn}" for warn in u_res["depth_warnings"])
        if u_res["stopped_at"]:
            stopped_notes.append(f"{unit_title}：{u_res['stopped_at']}")

    active_total = sum(1 for d in all_details if d["status"] != STATUS_STOPPED)
    coverage = (len(all_found) / active_total * 100) if active_total else 100.0
    return {
        "system": system["system"],
        "label": system["label"],
        "found": all_found,
        "missing": all_missing,
        "details": all_details,
        "total_required": len(all_details),
        "coverage": round(coverage, 1),
        "complete": not all_missing,
        "order_issues": all_order_issues,
        "stopped_at": "；".join(stopped_notes) if stopped_notes else None,
        "cited_laws": cited_laws,
        "law_verification": law_verification,
        "depth_profile": all_depth_profile,
        "depth_warnings": all_depth_warnings,
        "style_warnings": style_warnings,
        "units": unit_results,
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
    n_stop = sum(1 for d in result["details"] if d["status"] == STATUS_STOPPED)
    lines = [
        f"# 检视校验报告：{result['label']}",
        "",
        f"- 体系：`{result['system']}`",
        f"- 必检环节：{result['total_required']} 项"
        f"（标题命中 {n_head} / 正文命中 {n_body} / 已阻断 {n_stop} / 缺失 {len(result['missing'])}）",
        f"- 覆盖率：{result['coverage']}%",
    ]
    if result.get("stopped_at"):
        lines.append(f"- 递进阻断：{result['stopped_at']}")
    lines.extend([
        "",
        "| 阶层 | 必检环节 | 结果 | 命中方式 |",
        "|---|---|---|---|",
    ])
    for d in result["details"]:
        via = d["matched_via"] or "-"
        lines.append(f"| {d['stage']} | {d['check']} | {d['status']} | {via} |")
    lines.append("")
    if result.get("order_issues"):
        lines.append("**阶层顺序预警**：")
        lines.append("")
        for issue in result["order_issues"]:
            lines.append(f"- {issue}")
        lines.append("")
    if result.get("depth_warnings"):
        lines.append("**论证深度提醒（比例原则）**：")
        lines.append("")
        for warn in result["depth_warnings"]:
            lines.append(f"- {warn}")
        lines.append("")
    if result.get("style_warnings"):
        lines.append("**文风与论证提醒（非阻断）**：")
        lines.append("")
        for warn in result["style_warnings"]:
            lines.append(f"- {warn}")
        lines.append("")
    if result["missing"]:
        lines.append("**缺失环节**：")
        lines.append("")
        for item in result["missing"]:
            lines.append(f"- {item}")
    else:
        lines.append("全部有效必检环节已覆盖。")
    if result.get("cited_laws"):
        lines.append("")
        lines.append("**报告引用法条清单（请复核现行有效性）**：")
        lines.append("")
        lines.append("、".join(result["cited_laws"]))
    lines.append("")
    lines.append("> 本报告仅作提醒，不判分；缺失可能是遗漏，也可能是换用了未收录的同义表述。")
    return "\n".join(lines)


def format_result_html(result: dict) -> str:
    """生成零外部依赖的离线交互式 HTML 检视校验报告。"""
    n_head = sum(1 for d in result["details"] if d["status"] == STATUS_HEADING)
    n_body = sum(1 for d in result["details"] if d["status"] == STATUS_BODY)
    n_stop = sum(1 for d in result["details"] if d["status"] == STATUS_STOPPED)
    cls_map = {
        STATUS_HEADING: "ok",
        STATUS_BODY: "warn",
        STATUS_STOPPED: "stop",
        STATUS_MISSING: "miss",
    }
    depth_by_key = {(p["stage"], p["check"]): p for p in (result.get("depth_profile") or [])}
    max_chars = max((p["chars"] for p in (result.get("depth_profile") or [])), default=1) or 1

    rows = []
    for d in result["details"]:
        cls = cls_map.get(d["status"], "miss")
        dp = depth_by_key.get((d["stage"], d["check"]))
        if dp:
            pct = min(100, int(dp["chars"] / max_chars * 100))
            depth_cell = (
                f'<div class="bar-wrap"><div class="bar" style="width:{pct}%"></div></div>'
                f'<span class="muted">{dp["chars"]} 字 · {html.escape(dp["tier"])}</span>'
            )
        else:
            depth_cell = '<span class="muted">-</span>'
        rows.append(
            f"<tr><td>{html.escape(d['stage'])}</td><td>{html.escape(d['check'])}</td>"
            f'<td><span class="badge b-{cls}">{html.escape(d["status"])}</span></td>'
            f"<td>{html.escape(str(d.get('matched_via') or '-'))}</td>"
            f"<td>{depth_cell}</td></tr>"
        )

    alerts = []
    if result.get("stopped_at"):
        alerts.append(f'<div class="alert stop">递进阻断生效：{html.escape(result["stopped_at"])}</div>')
    for issue in result.get("order_issues") or []:
        alerts.append(f'<div class="alert miss">阶层倒置预警：{html.escape(issue)}</div>')
    for warn in result.get("depth_warnings") or []:
        alerts.append(f'<div class="alert warn">论证深度提醒：{html.escape(warn)}</div>')
    for warn in result.get("style_warnings") or []:
        alerts.append(f'<div class="alert warn">文风与论证提醒：{html.escape(warn)}</div>')

    laws_html = (
        "".join(f'<span class="law-tag">{html.escape(law)}</span>' for law in result.get("cited_laws") or [])
        or '<span class="muted">未检出《法律》第X条格式引用</span>'
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>鉴定式校验报告：{html.escape(result['label'])}</title>
<style>
body {{ margin:0; padding:28px 16px; background:#f8fafc; color:#0f172a;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; line-height:1.6; }}
.wrap {{ max-width:980px; margin:0 auto; }}
.kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:12px; margin:16px 0 20px; }}
.kpi {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:14px; }}
.kpi .v {{ font-size:24px; font-weight:700; }}
.kpi .k {{ font-size:12px; color:#64748b; }}
.alert {{ padding:10px 14px; border-radius:8px; margin-bottom:10px; font-size:14px; }}
.alert.miss {{ background:#fee2e2; color:#991b1b; }}
.alert.warn {{ background:#fef3c7; color:#92400e; }}
.alert.stop {{ background:#e0e7ff; color:#3730a3; }}
.card {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:16px; margin-bottom:16px; overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:14px; }}
th, td {{ text-align:left; padding:10px 8px; border-bottom:1px solid #e2e8f0; vertical-align:middle; }}
th {{ color:#475569; font-weight:600; }}
.badge {{ padding:2px 10px; border-radius:999px; font-size:12px; font-weight:600; }}
.b-ok {{ background:#dcfce7; color:#166534; }}
.b-warn {{ background:#fef3c7; color:#92400e; }}
.b-stop {{ background:#e0e7ff; color:#3730a3; }}
.b-miss {{ background:#fee2e2; color:#991b1b; }}
.bar-wrap {{ width:110px; height:8px; background:#e2e8f0; border-radius:4px; overflow:hidden; display:inline-block; vertical-align:middle; margin-right:8px; }}
.bar {{ height:100%; background:#2563eb; }}
.muted {{ color:#64748b; font-size:12px; }}
.law-tag {{ display:inline-block; background:#f1f5f9; border:1px solid #cbd5e1; border-radius:6px; padding:2px 8px; margin:4px 6px 0 0; font-size:13px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>鉴定式检视校验报告：{html.escape(result['label'])}</h1>
  <p class="muted">体系标识：{html.escape(result['system'])} · 离线自包含报告</p>
  <div class="kpis">
    <div class="kpi"><div class="v">{result['coverage']}%</div><div class="k">有效覆盖率</div></div>
    <div class="kpi"><div class="v" style="color:#166534">{n_head}</div><div class="k">标题命中</div></div>
    <div class="kpi"><div class="v" style="color:#92400e">{n_body}</div><div class="k">正文命中</div></div>
    <div class="kpi"><div class="v" style="color:#3730a3">{n_stop}</div><div class="k">递进阻断</div></div>
    <div class="kpi"><div class="v" style="color:#991b1b">{len(result['missing'])}</div><div class="k">缺失环节</div></div>
  </div>
  {"".join(alerts)}
  <div class="card">
    <table>
      <thead><tr><th>阶层</th><th>必检环节</th><th>状态</th><th>命中方式</th><th>论证篇幅分布</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
  <div class="card">
    <h3>报告引用法条清单（请复核现行有效版本）</h3>
    <div>{laws_html}</div>
  </div>
</div>
</body>
</html>
"""
