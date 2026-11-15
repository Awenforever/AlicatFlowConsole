
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

def sub(path, pairs):
    p = root / path
    text = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"NOT FOUND in {path}: {old[:80]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("patched", path)

sub("alicat_console/ui/dialogs.py", [
    ("        if (m.enabled and m.associated and m.column == column",
     "        if (m.enabled and m.column == column"),
    ("        assoc_item.setCheckState(Qt.Checked if m.associated else Qt.Unchecked)",
     "        assoc_item.setCheckState(Qt.Checked if m.column else Qt.Unchecked)"),
])
sub("alicat_console/ui/device_dialog.py", [
    ('        associated = bool(self.mapping.associated) if mapped else False',
     '        associated = bool(current)'),
])
sub("alicat_console/ui/main_window.py", [
    ('        bound = self.mapping is not None and self.mapping.associated',
     '        bound = self.mapping is not None and bool(self.mapping.column)'),
    ("            mapping.column, mapping.header, mapping.associated,",
     "            mapping.column, mapping.header, bool(mapping.column),"),
    ("            if mapping and mapping.associated",
     "            if mapping and mapping.column"),
    ("            if not mapping or not mapping.associated:",
     "            if not mapping or not mapping.column:"),
    ("            if mapping and mapping.associated",
     "            if mapping and mapping.column"),
    ("        if not any(m.associated for m in self._mappings.values()):",
     "        if not any(m.column for m in self._mappings.values()):"),
    ("            m.enabled, m.associated)",
     "            m.enabled, bool(m.column))"),
])
