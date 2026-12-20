#!/usr/bin/env python3
"""构建零后端、零外链的离线鉴定式案例分析工作台（docs/index.html），供 GitHub Pages 发布。"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gutachten_cn import __version__, list_systems  # noqa: E402


from gutachten_cn.check import STOP_PATTERN  # noqa: E402


def build() -> pathlib.Path:
    systems = list_systems()
    sample = (ROOT / "examples" / "criminal_sample.md").read_text(encoding="utf-8")
    payload = {"version": __version__, "systems": systems, "sample": sample, "stopPattern": STOP_PATTERN}
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>gutachten-cn v{__version__} · 鉴定式案例分析在线工作台</title>
<style>
:root {{
  --bg:#faf9f5; --surface:#ffffff; --ink:#171717; --muted:#52525b; --line:#e4e4e7;
  --brand:#7f1d1d; --brand-soft:#fef2f2; --ok:#166534; --ok-bg:#dcfce7; --warn:#92400e; --warn-bg:#fef3c7;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; line-height:1.65; }}
header {{ background:var(--brand); color:#fff; padding:28px 20px; }}
.wrap {{ max-width:1080px; margin:0 auto; padding:0 16px; }}
h1 {{ margin:4px 0 8px; font-size:26px; }}
.lead {{ margin:0; opacity:.92; font-size:14px; max-width:780px; }}
.tabs {{ display:flex; gap:8px; margin:20px 0 16px; flex-wrap:wrap; }}
.tab {{ border:1px solid var(--line); background:#fff; padding:8px 16px; border-radius:8px; cursor:pointer; font-weight:600; font-size:14px; color:var(--muted); }}
.tab.active {{ background:var(--brand); color:#fff; border-color:var(--brand); }}
.panel {{ display:none; }}
.panel.active {{ display:block; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; align-items:start; }}
.card {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:18px; margin-bottom:14px; }}
label {{ display:block; font-size:13px; font-weight:600; color:var(--muted); margin:8px 0 4px; }}
select, textarea {{ width:100%; padding:9px 10px; border:1px solid #d4d4d8; border-radius:8px; font-size:14px; font-family:inherit; }}
textarea {{ min-height:280px; resize:vertical; }}
.btn {{ border:1px solid var(--line); background:#fff; padding:8px 14px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }}
.btn.primary {{ background:var(--brand); color:#fff; border-color:var(--brand); }}
.stage {{ border-left:3px solid var(--brand); padding-left:14px; margin-bottom:16px; }}
.badge {{ display:inline-block; padding:2px 9px; border-radius:999px; font-size:12px; font-weight:600; }}
.b-ok {{ background:var(--ok-bg); color:var(--ok); }}
.b-warn {{ background:var(--warn-bg); color:var(--warn); }}
.b-miss {{ background:var(--brand-soft); color:var(--brand); }}
.b-stop {{ background:#e0e7ff; color:#3730a3; }}
.muted {{ color:var(--muted); font-size:13px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th, td {{ text-align:left; padding:8px; border-bottom:1px solid var(--line); }}
footer {{ text-align:center; color:var(--muted); font-size:12px; padding:24px 16px; }}
@media (max-width:780px) {{ .grid {{ grid-template-columns:1fr; }} }}
main, .grid > *, .card, .panel, .wrap {{ min-width:0; }}
.card {{ overflow-wrap:anywhere; }}
button:focus-visible,a:focus-visible {{ outline:3px solid #b88630; outline-offset:3px; }}
.btn:disabled {{ opacity:.55; cursor:not-allowed; }}
.actions {{ display:flex; flex-wrap:wrap; gap:8px; margin:12px 0; align-items:center; }}
.review-note {{ background:#f4f6f3; border-left:3px solid var(--brand); padding:12px 14px; margin:12px 0; line-height:1.7; font-size:14px; }}
.review-note p {{ margin:4px 0; }}
.review-note button, .jump {{ font:inherit; color:var(--brand); border:0; background:none; cursor:pointer; text-decoration:underline; text-underline-offset:3px; padding:4px; }}
details > summary {{ cursor:pointer; color:var(--brand); font-weight:600; }}
.card mark {{ background:#ffe7a3; color:#302317; }}
.grid select, .grid input {{ max-width:100%; }}
@media(max-width:600px) {{
  .grid {{ display:block; }}
  .card {{ padding:14px; }}
  h1 {{ font-size:23px; }}
  .tabs {{ gap:5px; }}
  .tab {{ padding:9px; font-size:13px; }}
  .wrap {{ padding-inline:12px; }}
  .card pre {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
  .card textarea {{ font-size:16px; }}
}}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <div style="font-size:12px;opacity:.85;font-weight:700;">gutachten-cn v{__version__} · 20 套鉴定式检视体系 · 纯前端离线运行</div>
    <h1>鉴定式案例分析（Gutachten）在线工作台</h1>
    <p class="lead">先按检视体系列出论证，再把报告贴进结构自检。点击命中行回读原文，或将遗漏的环节导出为复习卡片。</p>
  </div>
</header>

<main class="wrap">
  <div style="font:14px/1.65 sans-serif;color:var(--muted)">本页在浏览器内处理，刷新后清空。请只使用虚构或脱敏内容。 <a style="color:var(--brand)" href="https://github.com/liujunchao-nju/gutachten-cn">源码与使用说明</a></div>
  <div class="tabs">
    <button class="tab active" onclick="switchTab('outline', this)">20 套体系大纲与练习卷</button>
    <button class="tab" onclick="switchTab('check', this)">案例报告结构自检</button>
  </div>

  <section id="tab-outline" class="panel active">
    <div class="card">
      <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:end;">
        <div style="min-width:260px;flex:1;"><label>选择检视体系（共 20 套）</label><select id="sysSelect" onchange="renderSystem()"></select></div>
        <div style="min-width:200px;"><label>展示模式</label>
          <select id="modeSelect" onchange="renderSystem()">
            <option value="outline">完整检视大纲（含要素清单）</option>
            <option value="practice">只问不答练习卷（仅设问与要素数量）</option>
          </select>
        </div>
      </div>
      <div id="sysMeta" class="muted" style="margin:12px 0;"></div>
      <div class="actions">
        <strong id="progress" aria-live="polite"></strong>
        <button id="todo" class="btn" aria-pressed="false">只看未完成</button>
        <button id="resetPractice" class="btn">重练本体系</button>
      </div>
      <div id="sysBody"></div>
    </div>
  </section>

  <section id="tab-check" class="panel">
    <div class="grid">
      <div class="card">
        <label>校验所用检视体系</label>
        <select id="chkSys" onchange="byId('sysSelect').value=this.value;renderSystem();runCheck()"></select>
        <label>粘贴 Markdown 案例分析报告（已预置公开案例范文）</label>
        <textarea id="reportInput" oninput="runCheck()"></textarea>
        <div style="margin-top:10px;display:flex;gap:8px;">
          <button class="btn primary" onclick="runCheck()">执行结构校验</button>
          <button class="btn" onclick="resetSample()">恢复公开案例范文</button>
        </div>
      </div>
      <div class="card">
        <div id="chkSummary"></div>
        <div class="actions"><button id="cards" class="btn primary">导出漏项卡片</button></div>
        <p class="muted">点击行号回看原句。TSV 只含大纲问答，跳过已阻断的环节。导入 Anki 时选制表符分隔。</p>
        <div id="diagnosis" class="review-note" role="status"></div>
        <label><input id="ignoreStop" type="checkbox" style="width:auto" onchange="runCheck()"> 展开检查全部阶层，忽略终止声明</label>
        <div id="chkTable" style="margin-top:12px;overflow-x:auto;"></div>
      </div>
    </div>
  </section>
</main>

<footer>gutachten-cn · 开源仓库 github.com/liujunchao-nju/gutachten-cn · 仅作方法论训练与结构自检，不构成法律意见。</footer>

<script>
const DATA = {data_json};
const byId = id => document.getElementById(id);
function make(tag, text, parent, cls = "") {{
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}}
function downloadText(name, content) {{
  const url = URL.createObjectURL(new Blob([content], {{type:"text/plain;charset=utf-8"}}));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}}
const stopLinePattern = new RegExp(DATA.stopPattern);

function switchTab(id, btn) {{
  document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("tab-" + id).classList.add("active");
}}

function getSystem(id) {{ return DATA.systems.find(s => s.system === id) || DATA.systems[0]; }}

const practice = new Map();
let pendingOnly = false;
byId("todo").onclick = () => {{
  pendingOnly = !pendingOnly;
  byId("todo").setAttribute("aria-pressed", String(pendingOnly));
  byId("todo").textContent = pendingOnly ? "显示全部" : "只看未完成";
  renderSystem();
}};
byId("resetPractice").onclick = () => {{
  practice.delete(byId("sysSelect").value);
  renderSystem();
}};

function renderSystem() {{
  const sys = getSystem(document.getElementById("sysSelect").value);
  const mode = document.getElementById("modeSelect").value;
  if (byId("chkSys").value !== sys.system) {{
    byId("chkSys").value = sys.system;
    runCheck();
  }}
  document.getElementById("sysMeta").innerHTML = `<strong>${{sys.label}}</strong>（<code>${{sys.system}}</code>）· 依据：${{(sys.source || "").replace(/\\n/g, " ")}}`;
  const stages = [...sys.stages].sort((a,b) => (a.order||999) - (b.order||999));
  document.getElementById("sysBody").innerHTML = stages.map(st => {{
    const checks = (st.checks || []).map(chk => {{
      const req = chk.required ? '<span class="badge b-miss">必检</span>' : '<span class="badge b-warn">可选</span>';
      const elems = chk.elements || [];
      if (mode === "practice") {{
        return `<div style="margin:8px 0;"><label style="display:flex;gap:8px;color:var(--ink);font-weight:600;margin:0;"><input type="checkbox" style="width:auto;"><span>${{chk.label}} ${{req}}</span></label><div class="muted" style="margin-left:22px;">提示：本环节包含 ${{elems.length}} 项待涵摄要素，请独立作答后再切回大纲模式对照。</div></div>`;
      }}
      const list = elems.map(e => `<li>${{e}}</li>`).join("");
      return `<div style="margin:10px 0;"><label style="display:flex;gap:8px;color:var(--ink);font-weight:600;margin:0;"><input type="checkbox" style="width:auto;"><span>${{chk.label}} ${{req}}</span></label><ul style="margin:4px 0 0 22px;font-size:13px;color:var(--muted);">${{list}}</ul></div>`;
    }}).join("");
    return `<div class="stage"><h3 style="margin:0 0 6px;">${{st.order ? st.order + ". " : ""}}${{st.label}} <span class="muted">${{st.nature || ""}}</span></h3>${{checks}}</div>`;
  }}).join("");
  const done = practice.get(sys.system) || new Set();
  practice.set(sys.system, done);
  const boxes = byId("sysBody").querySelectorAll("input[type=checkbox]");
  function refresh() {{
    byId("progress").textContent = "本页已练 " + done.size + " / " + boxes.length;
    boxes.forEach(box => box.closest("div").hidden = pendingOnly && box.checked);
    byId("sysBody").querySelectorAll(".stage").forEach(stage => {{
      stage.hidden = pendingOnly && !stage.querySelector("input:not(:checked)");
    }});
  }}
  boxes.forEach((box, i) => {{
    box.checked = done.has(i);
    box.onchange = () => {{
      if (box.checked) done.add(i);
      else done.delete(i);
      refresh();
    }};
  }});
  refresh();
}}

function runCheck() {{
  const sys = getSystem(document.getElementById("chkSys").value);
  const lines = document.getElementById("reportInput").value.split(/\\r?\\n/);
  const headings = lines.map((l, i) => [i + 1, l.trim()]).filter(([_, t]) => t.startsWith("#")).map(([n, t]) => [n, t.replace(/^#+/, "").trim()]);
  let stopLine = null, stopKw = null;
  for (let i = 0; i < lines.length; i++) {{
    if (lines[i].trim().startsWith("|")) continue;
    const kw = !byId("ignoreStop").checked && stopLinePattern.exec(lines[i].trim())?.[1];
    if (kw) {{ stopLine = i + 1; stopKw = kw; break; }}
  }}
  const stages = [...sys.stages].sort((a,b) => (a.order||999) - (b.order||999));
  const details = [];
  const stageFirst = [];
  stages.forEach((st, sIdx) => {{
    let minLine = null;
    (st.checks || []).filter(c => c.required).forEach(chk => {{
      const names = [chk.label, ...(chk.aliases || [])];
      let hit = null;
      for (const a of names) {{
        const h = headings.find(([_, txt]) => txt.includes(a));
        if (h) {{ hit = {{ status: "标题", via: a, line: h[0] }}; break; }}
      }}
      if (!hit) {{
        for (let i = 0; i < lines.length; i++) {{
          if (lines[i].trim().startsWith("|")) continue;
          const a = names.find(x => lines[i].includes(x));
          if (a) {{ hit = {{ status: "正文", via: a, line: i + 1 }}; break; }}
        }}
      }}
      if (hit && (minLine === null || hit.line < minLine)) minLine = hit.line;
      details.push({{ sIdx, stage: st.label, check: chk.label, status: hit ? hit.status : "缺失", via: hit ? hit.via : "-", line: hit ? hit.line : null }});
    }});
    if (minLine !== null) stageFirst.push([sIdx, st.label, minLine]);
  }});
  if (stopLine !== null) {{
    const before = details.filter(d => d.status !== "缺失" && d.line <= stopLine);
    if (before.length) {{
      const lastStage = Math.max(...before.map(d => d.sIdx));
      details.forEach(d => {{ if (d.status === "缺失" && d.sIdx > lastStage) {{ d.status = "已阻断"; d.via = stopKw; }} }});
    }}
  }}
  const orderIssues = [];
  for (let i = 0; i < stageFirst.length - 1; i++) {{
    if (stageFirst[i+1][2] < stageFirst[i][2]) orderIssues.push(`「${{stageFirst[i+1][1]}}」出现在前置阶层「${{stageFirst[i][1]}}」之前`);
  }}
  const found = details.filter(d => d.status === "标题" || d.status === "正文").length;
  const active = details.filter(d => d.status !== "已阻断").length;
  const cov = active ? (found / active * 100).toFixed(1) : "100.0";
  const cls = {{ "标题": "b-ok", "正文": "b-warn", "已阻断": "b-stop", "缺失": "b-miss" }};
  document.getElementById("chkSummary").innerHTML = `
    <div style="font-size:18px;font-weight:700;margin-bottom:6px;">结构命中率：${{cov}}%（命中 ${{found}} / ${{active}}）</div>
    ${{orderIssues.length ? `<div style="color:var(--brand);font-size:13px;">阶层顺序预警：${{orderIssues.join("；")}}</div>` : ""}}`;
  document.getElementById("chkTable").innerHTML = `<table><thead><tr><th>阶层</th><th>必检环节</th><th>状态</th><th>命中方式</th></tr></thead><tbody>`
    + details.map(d => `<tr><td>${{d.stage}}</td><td>${{d.check}}</td><td><span class="badge ${{cls[d.status]}}">${{d.status}}</span></td><td>${{d.via}}</td></tr>`).join("")
    + `</tbody></table>`;
  const box = byId("diagnosis");
  box.replaceChildren();
  make("strong", "当前体系 · " + sys.label, box);
  make("p","按所选体系匹配标题和关键词。命中不代表适用该体系，也无法据此判断论证是否成立。",box);
  if (stopLine && details.some(d => d.status === "已阻断"))
    make("p", "第 " + stopLine + " 行含单独的终止声明「" + stopKw + "」。请核对是否确需跳过后续环节。",box);
  const empty = details.filter(d => {{
    if (d.status !== "标题") return false;
    const next = headings.find(([n]) => n > d.line);
    return !lines.slice(d.line, next ? next[0]-1 : lines.length).some(s => s.trim() && !s.trim().startsWith("|"));
  }});
  if (empty.length) make("p","仅有标题，未见紧随其后的正文 " + empty.map(d=>d.check).join("、"),box);
  if (details.some(d => d.status === "正文")) make("p","仅在正文中出现的术语请回看上下文，确认是否实际分析过。",box);
  const cards = [];
  const body = byId("chkTable").querySelector("tbody");
  details.forEach((d, i) => {{
    if (d.line) {{
      const link = make("button", "第 " + d.line + " 行", body.rows[i].cells[3], "btn");
      link.onclick = () => {{
        const field = byId("reportInput");
        const offset = lines.slice(0, d.line - 1).reduce((sum, line) => sum + line.length + 1, 0);
        field.focus();
        field.setSelectionRange(offset, offset + lines[d.line - 1].length);
      }};
    }}
    if (d.status !== "缺失") return;
    const parts = stages[d.sIdx].checks.find(c => c.label === d.check).elements || [];
    cards.push([sys.label + " / " + d.stage + " / " + d.check + " 要核对哪些要素？",
      parts.join("、") || "请回看该环节的检视大纲"].map(t => t.replace(/\\s+/g," ").trim()).join("\\t"));
  }});
  byId("cards").disabled = !cards.length;
  byId("cards").textContent = "导出漏项卡片 · " + cards.length + " 张";
  byId("cards").onclick = () => downloadText(sys.system + ".tsv", cards.join("\\n") + "\\n");
}}

function resetSample() {{ byId("chkSys").value=byId("sysSelect").value="three-tier"; byId("ignoreStop").checked=false; renderSystem(); document.getElementById("reportInput").value = DATA.sample; runCheck(); }}

const opts = DATA.systems.map(s => `<option value="${{s.system}}">[${{s.domain}}] ${{s.label}} (${{s.system}})</option>`).join("");
document.getElementById("sysSelect").innerHTML = opts;
document.getElementById("chkSys").innerHTML = opts;
document.getElementById("sysSelect").value = "three-tier";
document.getElementById("chkSys").value = "three-tier";
renderSystem();
resetSample();
</script>
</body>
</html>
"""
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    p = build()
    print(f"已生成 {p} ({p.stat().st_size / 1024:.1f} KB)")
