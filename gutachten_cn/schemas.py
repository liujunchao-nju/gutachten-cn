"""检视程式加载（零依赖 bundle.json 主源 + 进程内缓存 + 统一法条库联动）。

所有方法论写在 schemas/*.yaml 中，构建期编译为 schemas/bundle.json（含 20 套检视体系与 106 条统一核验法条）。
运行时无需 PyYAML；开发期修改 YAML 后仍可通过 PyYAML 回退或重建 bundle.json 生效。
"""

from __future__ import annotations

import json
import pathlib

try:
    import yaml

    _YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
except ImportError:  # pragma: no cover - 零依赖运行时
    yaml = None
    _YAML_LOADER = None

_SCHEMA_CACHE: dict[tuple[str, int], dict] = {}
_BUNDLE_CACHE: dict | None = None
_SYSTEMS_LIST_CACHE: list[dict] | None = None
_SYSTEMS_MAP_CACHE: dict[str, dict] | None = None

SCHEMAS_DIR = pathlib.Path(__file__).parent / "schemas"
BUNDLE_FILE = SCHEMAS_DIR / "bundle.json"

REQUIRED_KEYS = ("system", "label", "stages")


class SchemaError(ValueError):
    """检视程式文件不合法。"""


def clear_cache() -> None:
    global _BUNDLE_CACHE, _SYSTEMS_LIST_CACHE, _SYSTEMS_MAP_CACHE
    _BUNDLE_CACHE = None
    _SYSTEMS_LIST_CACHE = None
    _SYSTEMS_MAP_CACHE = None
    _SCHEMA_CACHE.clear()


def _load_bundle() -> dict | None:
    global _BUNDLE_CACHE
    if _BUNDLE_CACHE is not None:
        return _BUNDLE_CACHE
    if BUNDLE_FILE.is_file():
        _BUNDLE_CACHE = json.loads(BUNDLE_FILE.read_text(encoding="utf-8"))
        return _BUNDLE_CACHE
    return None


def _read(path: pathlib.Path) -> dict:
    if yaml is None:
        raise SchemaError("缺少 schemas/bundle.json 且未安装 PyYAML")
    resolved = path.resolve()
    mtime = resolved.stat().st_mtime_ns
    key = (str(resolved), mtime)
    cached = _SCHEMA_CACHE.get(key)
    if cached is not None:
        return cached
    with resolved.open(encoding="utf-8") as fh:
        doc = yaml.load(fh, Loader=_YAML_LOADER)
    if not isinstance(doc, dict):
        raise SchemaError(f"{path.name} 内容必须是映射")
    _SCHEMA_CACHE[key] = doc
    return doc


def _validate_system(doc: dict, source: str) -> dict:
    missing = [k for k in REQUIRED_KEYS if k not in doc]
    if missing:
        raise SchemaError(f"{source} 缺少必要字段: {', '.join(missing)}")
    if not isinstance(doc["stages"], list) or not doc["stages"]:
        raise SchemaError(f"{source} 的 stages 必须是非空列表")
    return doc


def list_systems() -> list[dict]:
    """返回全部检视体系，按 domain 与 system 排序（进程内常驻缓存）。"""
    global _SYSTEMS_LIST_CACHE, _SYSTEMS_MAP_CACHE
    if _SYSTEMS_LIST_CACHE is not None:
        return _SYSTEMS_LIST_CACHE

    bundle = _load_bundle()
    systems: list[dict] = []
    if bundle is not None and "systems" in bundle:
        for doc in bundle["systems"].values():
            _validate_system(doc, doc.get("_file", doc.get("system", "?")))
            systems.append(doc)
    else:
        for path in sorted(SCHEMAS_DIR.rglob("*.yaml")):
            doc = _read(path)
            _validate_system(doc, path.name)
            doc["_file"] = str(path.relative_to(SCHEMAS_DIR))
            systems.append(doc)
    if not systems:
        raise SchemaError(f"没有找到任何检视程式: {SCHEMAS_DIR}")
    systems.sort(key=lambda d: (d.get("domain", ""), d["system"]))
    _SYSTEMS_LIST_CACHE = systems
    _SYSTEMS_MAP_CACHE = {d["system"]: d for d in systems}
    return systems


def load_system(name: str) -> dict:
    """按 system 标识加载一套检视体系。"""
    if _SYSTEMS_MAP_CACHE is None:
        list_systems()
    if _SYSTEMS_MAP_CACHE and name in _SYSTEMS_MAP_CACHE:
        return _SYSTEMS_MAP_CACHE[name]
    available = ", ".join(s["system"] for s in list_systems())
    raise KeyError(f"未知的检视体系: {name}；可用: {available}")


def load_unified_laws() -> dict[str, dict]:
    """读取跨仓统一核验法条白名单（106+ 条），返回 {key: 记录}。"""
    bundle = _load_bundle()
    if bundle is not None and "unified_laws" in bundle:
        return {r["key"]: r for r in bundle["unified_laws"]}
    return {}


def default_system(domain: str | None = None) -> dict:
    """返回默认体系；同域内 default:true 优先，否则取该域第一个。"""
    systems = list_systems()
    if domain:
        systems = [s for s in systems if s.get("domain") == domain] or systems
    for system in systems:
        if system.get("default"):
            return system
    return systems[0]


def ordered_stages(system: dict) -> list[dict]:
    """按 order 字段排序阶层。"""
    return sorted(system["stages"], key=lambda s: s.get("order", 999))
