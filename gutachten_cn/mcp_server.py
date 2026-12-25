"""零第三方依赖的 Model Context Protocol (MCP) Server（JSON-RPC 2.0 over stdio）。

启动方式：
    gutachten-cn mcp

支持：UTF-8 Windows stdio、紧凑 JSON（节省 LLM Token）、Resources、Prompts、
JSON-RPC Batch 请求与基础参数校验。
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .check import check_report
from .practice import render_practice
from .render import render_outline
from .schemas import default_system, list_systems, load_system, load_unified_laws

__all__ = ["TOOLS", "RESOURCES", "PROMPTS", "handle_request", "serve_stdio"]

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_VERSIONS = ("2025-03-26", "2024-11-05")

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
        "description": "校验鉴定式案例分析报告：三级证据命中、阶层顺序倒置预警、递进阻断豁免、互斥区间论证深度诊断与统一法条白名单自动核验。",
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

RESOURCES: list[dict[str, Any]] = [
    {"uri": "gutachten://systems", "name": "20套鉴定式检视体系索引", "mimeType": "application/json"},
    {"uri": "gutachten://laws", "name": "统一核验法条白名单（106+条）", "mimeType": "application/json"},
]

PROMPTS: list[dict[str, Any]] = [
    {
        "name": "examine_case",
        "description": "按鉴定式三阶层/请求权基础框架审查案例分析报告",
        "arguments": [{"name": "system", "description": "检视体系标识", "required": False}],
    }
]


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _validate_required(tool_name: str, args: dict[str, Any]) -> None:
    if not isinstance(args, dict):
        raise ValueError("arguments must be an object")
    schema = next((t["inputSchema"] for t in TOOLS if t["name"] == tool_name), None)
    if schema:
        missing = [k for k in schema.get("required") or [] if k not in args]
        if missing:
            raise ValueError(f"Missing required argument(s) for {tool_name}: {', '.join(missing)}")


def _resolve_system(args: dict[str, Any]) -> dict:
    if args.get("system"):
        return load_system(args["system"])
    return default_system(args.get("domain"))


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    _validate_required(name, args)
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


def _read_resource(uri: str) -> dict[str, Any]:
    if uri == "gutachten://systems":
        return {"systems": [{"system": s["system"], "label": s["label"], "domain": s.get("domain", "")} for s in list_systems()]}
    if uri == "gutachten://laws":
        laws = load_unified_laws()
        return {"count": len(laws), "laws": laws}
    raise KeyError(f"Unknown resource URI: {uri}")


def handle_request(req: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any] | list[dict[str, Any]] | None:
    if isinstance(req, list):
        replies = [r for item in req if (r := handle_request(item)) is not None]
        return replies or None

    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        client_ver = params.get("protocolVersion")
        ver = client_ver if client_ver in SUPPORTED_VERSIONS else PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": ver,
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "serverInfo": {"name": "gutachten-cn", "version": "0.4.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": RESOURCES}}
    if method == "resources/read":
        uri = params.get("uri", "")
        try:
            data = _read_resource(uri)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": _dump(data)}]},
            }
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32002, "message": str(exc)}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": PROMPTS}}
    if method == "prompts/get":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name != "examine_case":
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown prompt: {name}"}}
        sys_id = args.get("system") or "three-tier"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "description": "按鉴定式体系校验案例分析报告",
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": f"请调用 gutachten_check（system='{sys_id}'）校验以下报告，并关注阶层顺序、阻断声明、论证深度分布与法条白名单核验结果。",
                        },
                    }
                ],
            },
        }
    if method == "tools/call":
        try:
            payload = _call_tool(params.get("name", ""), params.get("arguments") or {})
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": _dump(payload)}],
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


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def serve_stdio() -> int:
    _ensure_utf8_stdio()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(
                _dump({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}) + "\n"
            )
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(_dump(resp) + "\n")
            sys.stdout.flush()
    return 0
