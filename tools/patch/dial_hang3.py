
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        painted = int(round(0.58 * mini_h + 0.23 * min(width, mini_h)))'''
assert old in t
new = '''        # At 0 % the needle points into the lower-left end of the dial and its
        # tip is the visible bottom, about 0.98 of the widget height.  The
        # operator measures that edge, so the label hangs one pixel below it.
        painted = int(round(0.98 * mini_h))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('painted = 0.98h')
