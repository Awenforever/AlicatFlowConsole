
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# --- 1. settings must not touch removed widgets -------------------------
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
drop = [line for line in text.splitlines(True) if line.strip().startswith(
    ("new.excel.layout", "new.excel.header_token", "new.excel.header_row",
     "new.excel.data_start_row", "new.excel.data_end_row",
     "new.excel.pressure_column", "new.excel.mixture_column",
     "new.excel.sequence_column", "new.excel.condition_id_column"))]
print("dropping", len(drop), "collect lines")
for line in drop:
    text = text.replace(line, "")
p.write_text(text, encoding="utf-8")

# --- 2. validation: one generic reader, layout value is irrelevant ------
c = root / "alicat_console" / "config.py"
ctext = c.read_text(encoding="utf-8")
old = '''    if cfg.excel.layout not in ("blocked", "flat"):\n        errors.append("Excel layout 必须是 blocked 或 flat。")\n'''
if old not in ctext:
    raise SystemExit("validation block not found")
ctext = ctext.replace(old, "")
# an unbound mapping must not count as a duplicate column
ctext = ctext.replace(
    "        if m.enabled and m.column == column",
    "        if m.enabled and m.column and m.column == column")
c.write_text(ctext, encoding="utf-8")
print("config patched")
