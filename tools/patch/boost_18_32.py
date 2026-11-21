
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'alicat_console' / 'ui' / 'card_metrics.py'
t = p.read_text(encoding='utf-8')
old = '''        boost = 1.0 + 0.14 * max(0.0, s - 1.35)'''
assert old in t, 'type boost'
t = t.replace(old, '''        boost = 1.0 + 0.18 * max(0.0, s - 1.35)''', 1)
p.write_text(t, encoding='utf-8')

p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old2 = '''        stroke_boost = 1.0 + 0.28 * max(0.0, self.scale - 1.35)'''
assert old2 in t, 'arc boost'
t = t.replace(old2, '''        stroke_boost = 1.0 + 0.32 * max(0.0, self.scale - 1.35)''', 1)
p.write_text(t, encoding='utf-8')
print('boost now +18% type/controls, +32% arc')
