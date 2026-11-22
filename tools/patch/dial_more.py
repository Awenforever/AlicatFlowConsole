
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        gap = max(1, int(round(9 * s - 8)))'''
assert old in t
new = '''        # The operator asked for another 8 px down at the baseline, which puts
        # the dial slightly over the label band; the label is raised above it
        # so the text stays readable.
        gap = max(-8, int(round(9 * s - 16)))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('dial moved another 8 px')
