from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old1 = '        scale = max(0.8, min(1.6, float(scale)))'
assert old1 in t
t = t.replace(old1, '        scale = max(0.7, min(2.2, float(scale)))', 1)
old2 = '        scale = max(0.86, min(1.45, float(scale)))'
assert old2 in t
t = t.replace(old2, '        scale = max(0.70, min(2.20, float(scale)))', 1)
p.write_text(t, encoding='utf-8')
print('scale clamps widened to 0.70..2.20')