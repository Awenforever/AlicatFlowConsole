
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
old = '''        self.title = QLabel("可直接扫描，不需要先连接设备")'''
assert old in t
new = '''        self.title = QLabel("可直接扫描，不需要先连接设备")
        # The macOS chrome already shows the window title; a second big
        # heading inside the body would repeat it.
        self.title.setVisible(False)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('duplicate heading hidden')
