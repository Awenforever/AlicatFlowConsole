
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# snapshot keeps the raw table rows for diagnostics
p = root / "alicat_console" / "models.py"
text = p.read_text(encoding="utf-8")
old = """    data_table: dict = field(default_factory=dict)"""
new = """    data_table: dict = field(default_factory=dict)
    table_rows: list = field(default_factory=list)"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# engine records rows even when no unit was recognised
p2 = root / "alicat_console" / "engine.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """                rows = self.bus.read_data_table(device)
                table = parse_data_table(rows)
                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")"""
new2 = """                rows = self.bus.read_data_table(device)
                snap.table_rows = list(rows)[:40]
                table = parse_data_table(rows)
                snap.data_table = table
                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")"""
assert old2 in t2
t2 = t2.replace(old2, new2, 1)
t2 = t2.replace("""                if unit and unit != "_":
                    snap.unit_label = unit
                    snap.data_table = table
""", """                if unit and unit != "_":
                    snap.unit_label = unit
""", 1)
p2.write_text(t2, encoding="utf-8")

# probe prints what came back
p3 = root / "alicat_console" / "app.py"
t3 = p3.read_text(encoding="utf-8")
old3 = """            entry["unit_label_snapshot"] = getattr(snap, "unit_label", "")"""
new3 = """            entry["unit_label_snapshot"] = getattr(snap, "unit_label", "")
            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])
            entry["table_rows_head"] = list(
                getattr(snap, "table_rows", []) or [])[:8]"""
assert old3 in t3
t3 = t3.replace(old3, new3, 1)
p3.write_text(t3, encoding="utf-8")
print("raw table diagnostics wired")
