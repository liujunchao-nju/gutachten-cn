"""性能、零依赖、AST 阻断容错、互斥区间深度、统一法条核验与 MCP 回归测试。"""

from __future__ import annotations

import json
import time

from gutachten_cn.check import check_report
from gutachten_cn.mcp_server import handle_request
from gutachten_cn.schemas import list_systems, load_system, load_unified_laws


def test_zero_dep_bundle_cache_and_unified_laws():
    assert len(list_systems()) == 20
    assert len(load_unified_laws()) >= 106
    t0 = time.perf_counter()
    for _ in range(50):
        list_systems()
    assert (time.perf_counter() - t0) * 1000 < 20


def test_stop_pattern_bold_and_no_hedged_stop():
    sys_tt = load_system("three-tier")
    # 加粗阻断声明应生效（前阶存在真实必检项命中时）
    r1 = check_report(
        sys_tt,
        "# 构成要件该当性\n## 客观构成要件\n行为符合客观构成要件。\n## 违法阻却事由\n**综上，正当防卫成立，不构成犯罪。**\n",
    )
    assert r1["stopped_at"] is not None
    # 条件/保留式表述不得触发阻断
    r2 = check_report(
        sys_tt,
        "# 构成要件该当性\n## 客观构成要件\n行为符合客观构成要件。\n无法认定正当防卫成立，仍需审查。",
    )
    assert r2["stopped_at"] is None


def test_fenced_code_ignored_and_law_verification():
    sys_tt = load_system("three-tier")
    md = (
        "# 构成要件该当性\n"
        "依据《民法典》第577条与《未知法律》第999条。\n"
        "```md\n"
        "# 违法性\n"
        "```\n"
    )
    res = check_report(sys_tt, md)
    assert res["law_verification"]["whitelist_size"] >= 106
    assert "《民法典》第577条" in res["law_verification"]["verified"]
    assert "《未知法律》第999条" in res["law_verification"]["unverified"]
    # 代码块里的 "# 违法性" 不得计为标题命中
    wl = [d for d in res["details"] if d["stage"] == "违法性"]
    assert all(d["status"] != "标题" for d in wl)


def test_depth_profile_disjoint_spans():
    sys_tt = load_system("three-tier")
    md = (
        "# 构成要件该当性\n"
        "## 客观构成要件\n"
        "第一句讨论客观行为与因果关系，仅简短说明。\n"
        "## 主观构成要件\n"
        "第二句讨论主观故意，这里补充了较长一段话用于测试互斥区间切分是否避免了重复统计字数的问题。"
    )
    res = check_report(sys_tt, md)
    assert len(res["depth_profile"]) >= 2
    total_chars = sum(p["chars"] for p in res["depth_profile"])
    assert total_chars < len(md)


def test_mcp_resources_compact_json():
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    assert init["result"]["protocolVersion"] == "2025-03-26"
    rr = handle_request({"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": "gutachten://laws"}})
    txt = rr["result"]["contents"][0]["text"]
    assert "\n  " not in txt
    assert json.loads(txt)["count"] >= 106
