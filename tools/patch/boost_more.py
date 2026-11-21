
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# stronger optical boost, starting a little earlier
p = ROOT / 'alicat_console' / 'ui' / 'card_metrics.py'
t = p.read_text(encoding='utf-8')
old = '''        boost = 1.0 + 0.10 * max(0.0, s - 1.5)'''
assert old in t, 'boost anchor'
new = '''        boost = 1.0 + 0.14 * max(0.0, s - 1.35)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old2 = '''        stroke_boost = 1.0 + 0.18 * max(0.0, self.scale - 1.5)'''
assert old2 in t, 'stroke boost anchor'
new2 = '''        stroke_boost = 1.0 + 0.28 * max(0.0, self.scale - 1.35)'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('boost raised: type +14%/unit above 1.35, arc +28%')
