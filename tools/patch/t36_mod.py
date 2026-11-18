from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
mod = root / 'alicat_console' / 'gases.py'
source = '''"""Gas names the console offers in the per-card gas menu.

The list is not authored here: FlowVision ships AlicatStandardGases.json and
AlicatNonstandardFluids.json, and those are the authority.  This module looks
for them in the usual install locations and falls back to the vendored copy
(alicat_console/data/alicat_gases.json) so the menu still works on a machine
without FlowVision.  The vendored list is marked unverified until someone
compares it against a real export."""
from __future__ import annotations

import json
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CACHE: list[str] | None = None

_FLOWVISION_FILES = ("AlicatStandardGases.json", "AlicatNonstandardFluids.json")


def _flowvision_dirs() -> list[Path]:
    candidates = [
        Path(r"C:/Program Files (x86)/Alicat Scientific/FlowVision"),
        Path(r"C:/Program Files/Alicat Scientific/FlowVision"),
    ]
    for root in (Path(r"C:/Alicat"), Path.home() / "Alicat"):
        candidates.append(root)
    return [path for path in candidates if path.exists()]


def _names_from(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    names: list[str] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key.lower() in {"name", "gascode", "gasname", "fullname"} and isinstance(value, str):
                    names.append(value.strip())
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return [name for name in names if name]


def _vendored() -> list[str]:
    path = _HERE / "data" / "alicat_gases.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    gases = payload.get("gases")
    return [str(name) for name in gases] if isinstance(gases, list) else []


def gas_names() -> list[str]:
    """FlowVision's list when it is installed, otherwise the vendored one."""
    global _CACHE
    if _CACHE is not None:
        return list(_CACHE)
    found: list[str] = []
    for folder in _flowvision_dirs():
        for filename in _FLOWVISION_FILES:
            path = folder / filename
            if path.exists():
                found.extend(_names_from(path))
    if not found:
        found = _vendored()
    seen: list[str] = []
    for name in found:
        if name not in seen:
            seen.append(name)
    seen.sort(key=lambda item: item.lower())
    _CACHE = seen
    return list(seen)


def gas_catalogue_source() -> str:
    """Where the current list came from, for the tooltip."""
    for folder in _flowvision_dirs():
        for filename in _FLOWVISION_FILES:
            if (folder / filename).exists():
                return f"FlowVision 气体表（{folder}）"
    return "内置气体表（尚未与 FlowVision 核对）"
'''
mod.write_text(source, encoding='utf-8')
print('gases.py written')