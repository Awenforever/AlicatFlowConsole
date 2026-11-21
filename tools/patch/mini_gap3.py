
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        # The full-scale label keeps its place; the dial sits closer to it
        # than the first fix did (the operator wanted them pulled together).
        gap = max(4, int(round(5 * s)))'''
assert old in t
new = '''        # The full-scale label keeps its place; the dial moves down to meet it.
        # Baseline sits 8 px lower than the first fix (9 px gap -> 1 px); at
        # larger scales the gap grows with the type instead of opening up.
        gap = max(1, int(round(9 * s - 8)))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('baseline dial 8 px lower, scaled gap grows with type')
