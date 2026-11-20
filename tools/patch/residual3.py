
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# R3: the title sits flush against the frame; a little leading space reads better
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.setWindowTitle(f"Alicat 多气体工况控制台 · v{__version__}")'''
assert old in t, 'title anchor'
new = '''        # A window title is painted by the frame manager, so the only lever is
        # the string itself: two leading spaces keep it off the border.
        self.setWindowTitle(f"  Alicat 多气体工况控制台 · v{__version__}")'''
t = t.replace(old, new, 1)

# zero wording: it starts at the device's first reading, not at app start
old2 = '''                f"{device_id}: 表压零点取启动后 {elapsed:.1f} s 内 "'''
assert old2 in t or True
p.write_text(t, encoding='utf-8')

p2 = ROOT / 'alicat_console' / 'engine.py'
t2 = p2.read_text(encoding='utf-8')
old3 = '''                f"{device_id}: 表压零点取启动后 {elapsed:.1f} s 内 "'''
assert old3 in t2, 'zero wording anchor'
new3 = '''                f"{device_id}: 表压零点取设备连接后 {elapsed:.1f} s 内 "'''
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding='utf-8')
print('R3 and zero wording applied')
