
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

def sub(path, pairs):
    p = root / path
    text = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"NOT FOUND in {path}: {old[:70]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("patched", path)

sub("alicat_console/ui/dialogs.py", [
    ("            index = 0\n            if m.associated:\n                index = max(0, combo.findData(m.column))",
     "            index = 0\n            if m.column:\n                index = max(0, combo.findData(m.column))"),
    ("            associated = bool(\n                assoc_item and assoc_item.checkState() == Qt.Checked and column\n            )",
     "            associated = bool(column)"),
    ("            is_bound = bool(mapping and mapping.associated and mapping.column)",
     "            is_bound = bool(mapping and mapping.column)"),
])
sub("alicat_console/ui/device_dialog.py", [
    ('        index = 0\n        if associated and current:\n            index = max(0, self.source_combo.findData(current))',
     '        index = 0\n        if current:\n            index = max(0, self.source_combo.findData(current))'),
])
sub("alicat_console/excel_loader.py", [
    ("            if not mapping.associated:\n                continue",
     "            if not mapping.column:\n                continue"),
    ("    active = [m for m in mappings if m.enabled and m.associated]",
     "    active = [m for m in mappings if m.enabled and m.column]"),
])
sub("alicat_console/config.py", [
    ('        MappingConfig(device_id="ch4_main", column="H", header="CH4 MFC (sccm)",\n                       scale=1000.0),',
     '        MappingConfig(device_id="ch4_main", column=""),'),
])
