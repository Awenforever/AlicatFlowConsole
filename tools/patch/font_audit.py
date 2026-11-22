
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

SANS_OLD = '"Microsoft YaHei UI", "Microsoft YaHei", sans-serif'
SANS_NEW = '"Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif'
MONO_OLD = "'Cascadia Mono','Consolas',monospace"
MONO_NEW = "'SF Mono','Cascadia Mono','Consolas',monospace"
MONO_OLD2 = "'Cascadia Mono', 'Consolas', monospace"
MONO_NEW2 = "'SF Mono', 'Cascadia Mono', 'Consolas', monospace"
MONO_OLD3 = '"Cascadia Mono", Consolas, monospace'
MONO_NEW3 = '"SF Mono", "Cascadia Mono", Consolas, monospace'

files = ['alicat_console/app.py', 'alicat_console/ui/components.py',
         'alicat_console/ui/device_dialog.py', 'alicat_console/ui/dialogs.py',
         'alicat_console/ui/diagnostics_dialog.py', 'alicat_console/ui/main_window.py',
         'alicat_console/ui/theme.py']
changed = 0
for rel in files:
    p = ROOT / rel
    t = p.read_text(encoding='utf-8')
    before = t
    t = t.replace(SANS_OLD, SANS_NEW)
    t = t.replace(MONO_OLD, MONO_NEW)
    t = t.replace(MONO_OLD2, MONO_NEW2)
    t = t.replace(MONO_OLD3, MONO_NEW3)
    if t != before:
        p.write_text(t, encoding='utf-8')
        changed += 1
        print('patched', rel)

# tooltip label inherits the app font instead of hardcoding YaHei
p = ROOT / 'alicat_console/ui/components.py'
t = p.read_text(encoding='utf-8')
old = '''        font = self.label.font()
        font.setPixelSize(12)
        font.setFamily("Microsoft YaHei UI")
        self.label.setFont(font)'''
assert old in t
new = '''        font = QApplication.font()
        font.setPixelSize(12)
        self.label.setFont(font)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('tooltip uses the app font stack')
