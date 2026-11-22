
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
old = '''        layout.addWidget(buttons)'''
assert old in t
new = '''        layout.addWidget(buttons)

        from .mac_chrome import attach_mac_chrome

        attach_mac_chrome(self, "全局设置")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('settings chrome attached')
