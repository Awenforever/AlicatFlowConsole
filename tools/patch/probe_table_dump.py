
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])"""
new = """            entry["data_table"] = {
                name: {"unit": value.get("unit", ""),
                       "min": value.get("min", ""),
                       "max": value.get("max", "")}
                for name, value in dt.items()
            }
            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("probe dumps parsed capability table")
