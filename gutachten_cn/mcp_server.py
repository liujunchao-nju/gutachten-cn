"""零第三方依赖的 Model Context Protocol (MCP) Server（JSON-RPC 2.0 over stdio）。

启动方式：
    gutachten-cn mcp
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .check import check_report
from .practice import render_practice
from .render import render_outline
from .schemas import default_system, list_systems, load_system

__all__ = ["TOOLS", "handle_request", "serve_stdio"]

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "gutachten_list_systems",
        "description": "列出全部 20 套鉴定式案例分析检视体系（刑法阶层与罪名程式、民法请求权基础与各论、行政行为合法性审查）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "gutachten_show_system",
        "description": "查看指定检视体系的完整阶层、必检环节、同义词与规则依据。",
        "inputSchema": {
            "type": "object",
            "properties": {"system": {"type": "string", "description": "体系标识，如 three-tier / claim-basis / offense-theft"}},
            "required": ["system"],
        },
    },
    {
        "name": "gutachten_outline",
        "description": "按指定体系或法律领域生成结构化鉴定式检视大纲（Markdown 或离线 HTML）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "system": {"type": "string", "description": "体系标识"},
                "domain": {"type": "string", "enum": ["criminal", "civil", "administrative"]},
                "case": {"type": "object", "description": "可选案件元信息，如 title / case_number / court"},
                "format": {"type": "string", "enum": ["md", "html"], "default": "md"},
            },
        },
    },
    {
        "name": "gutachten_practice",
        "description": "生成「只问不答」苏格拉底式训练练习卷，仅展示设问与要素数量提示。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "system": {"type": "string"},
                "domain": {"type": "string", "enum": ["criminal", "civil", "administrative"]},
                "case": {"type": "object"},
            },
        },
    },
    {
        "name": "gutachten_check",
        "description": "校验鉴定式案例分析报告：三级证据命中、阶层顺序倒置预警、递进阻断豁免、论证深度（字数比例）诊断与引用法条抽取。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "待校验的案例分析报告文本"},
                "system": {"type": "string", "description": "体系标识"},
                "domain": {"type": "string", "enum": ["criminal", "civil", "administrative"]},
            },
            "required": ["text"],
        },
    },
]


def _resolve_system(args: dict[str, Any]) -> dict:
    if args.get("system"):
        return load_system(args["system"])
    return default_system(args.get("domain"))


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "gutachten_list_systems":
        return {
            "count": len(list_systems()),
            "systems": [
                {"system": s["system"], "label": s["label"], "domain": s.get("domain", ""), "default": bool(s.get("default"))}
                for s in list_systems()
            ],
        }
    if name == "gutachten_show_system":
        return load_system(args["system"])
    if name == "gutachten_outline":
        sys_obj = _resolve_system(args)
        fmt = args.get("format", "md")
        return {"system": sys_obj["system"], "format": fmt, "content": render_outline(sys_obj, args.get("case"), fmt=fmt)}
    if name == "gutachten_practice":
        sys_obj = _resolve_system(args)
        return {"system": sys_obj["system"], "content": render_practice(sys_obj, args.get("case"))}
    if name == "gutachten_check":
        sys_obj = _resolve_system(args)
        return check_report(sys_obj, args["text"])
    raise KeyError(f"Unknown tool: {name}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "gutachten-cn", "version": "0.4.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            payload = _call_tool(params.get("name", ""), params.get("arguments") or {})
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }
    if req_id is None:
        return None
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve_stdio() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}) + "\n"
            )
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
