from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'gases.py'
text = '''"""Gas names and ids, taken from FlowVision's own table.

FlowVision ships AlicatStandardGases.json (and a non-standard fluids table)
with 127 gases, each carrying the ID the instrument firmware uses.  Reading
that file keeps the menu honest even when the vendor adds a gas; the vendored
copy (alicat_console/data/alicat_gases.json, names and ids only) covers a
machine without FlowVision.
"""
from __future__ import annotations

import json
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CACHE: list[dict] | None = None
_SOURCE: str = ""

_FILENAMES = ("AlicatStandardGases.json",)


def _flowvision_files() -> list[Path]:
    candidates: list[Path] = []
    documents = Path.home() / "Documents"
    for base in (documents / "Alicat_Scientific", documents):
        if not base.exists():
            continue
        for folder in sorted(base.glob("FlowVision*")):
            for name in _FILENAMES:
                path = folder / name
                if path.exists():
                    candidates.append(path)
    for base in (Path(r"C:/Program Files (x86)/Alicat Scientific"),
                 Path(r"C:/Program Files/Alicat Scientific")):
        if base.exists():
            for path in base.rglob(_FILENAMES[0]):
                candidates.append(path)
    return candidates


def _parse(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    rows: list[dict] = []
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            short = str(item.get("NameShort") or "").strip()
            long = str(item.get("NameLong") or "").strip()
            if not short:
                continue
            rows.append({"id": item.get("ID"), "short": short,
                         "long": "" if long in ("", "_") else long})
    return rows


def _vendored() -> list[dict]:
    path = _HERE / "data" / "alicat_gases.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    gases = payload.get("gases") or []
    rows = []
    for item in gases:
        if isinstance(item, dict) and item.get("short"):
            rows.append({"id": item.get("id"), "short": item["short"],
                         "long": item.get("long") or ""})
    return rows


def _load() -> list[dict]:
    global _CACHE, _SOURCE
    if _CACHE is not None:
        return _CACHE
    for path in _flowvision_files():
        rows = _parse(path)
        if rows:
            _CACHE = rows
            _SOURCE = f"FlowVision 气体表（{path}）"
            return _CACHE
    _CACHE = _vendored()
    _SOURCE = "内置气体表（取自 FlowVision 2，随程序分发）"
    return _CACHE


def gas_entries() -> list[dict]:
    return list(_load())


def gas_names() -> list[str]:
    return [row["short"] for row in _load()]


def gas_id(name: str) -> int | None:
    target = (name or "").strip().lower()
    for row in _load():
        if row["short"].lower() == target:
            value = row.get("id")
            return int(value) if isinstance(value, int) else None
    return None


def gas_catalogue_source() -> str:
    _load()
    return _SOURCE
'''
p.write_text(text, encoding='utf-8')
print('gases.py rewritten')