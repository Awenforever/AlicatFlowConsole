
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")

old = """        result["devices"] = devices_out"""
new = """        for entry in devices_out:
            snap = engine.snapshots.get(entry["device"])
            entry["data_table_keys"] = sorted(
                getattr(snap, "data_table", {}) or {})
            entry["unit_label_snapshot"] = getattr(snap, "unit_label", "")
        result["devices"] = devices_out
        result["connection_warnings"] = list(
            getattr(engine, "connection_warnings", []) or [])"""
assert old in text, "devices anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("probe reports table diagnostics")
