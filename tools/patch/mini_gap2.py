
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        gap = max(6, int(round(9 * s)))
        range_h = max(12, int(round(16 * s)))'''
assert old in t
new = '''        # The full-scale label keeps its place; the dial sits closer to it
        # than the first fix did (the operator wanted them pulled together).
        gap = max(4, int(round(5 * s)))
        range_h = max(12, int(round(16 * s)))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('mini dial pulled closer')
