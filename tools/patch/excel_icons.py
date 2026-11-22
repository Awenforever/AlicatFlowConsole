
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
for old, new in (
    ('QListWidgetItem(icon("folder", self.QUICK_ICON, 16), label)',
     'QListWidgetItem(icon("folder_mac", self.QUICK_ICON, 18), label)'),
    ('QListWidgetItem(icon("drive", self.DRIVE_ICON, 16), label)',
     'QListWidgetItem(icon("drive_mac", self.DRIVE_ICON, 18), label)'),
    ('''            if is_dir:
                glyph, color = "folder", self.QUICK_ICON
            elif suffix in (".xlsx", ".xlsm"):
                glyph, color = "excel", "#12B76A"
            else:
                glyph, color = "file", "#98A2B3"
            item = QListWidgetItem(icon(glyph, color, 16), entry.name)''',
     '''            if is_dir:
                glyph, color, size = "folder_mac", self.QUICK_ICON, 18
            elif suffix in (".xlsx", ".xlsm"):
                glyph, color, size = "excel", "#12B76A", 18
            else:
                glyph, color, size = "file_mac", "#98A2B3", 18
            item = QListWidgetItem(icon(glyph, color, size), entry.name)'''),
):
    assert old in t, old[:60]
    t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('excel dialog uses mac icons')
