
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])"""
new = """            dt = getattr(snap, "data_table", {}) or {}
            entry["mass_unit"] = (dt.get("mass flow") or dt.get("mass") or {}).get(
                "unit", "")
            entry["pressure_unit"] = (dt.get("pressure") or dt.get("abs press")
                                      or {}).get("unit", "")
            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("probe reports parsed units")
