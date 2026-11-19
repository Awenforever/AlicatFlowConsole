from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
a = '        scale = max(0.86, min(1.45, float(scale)))'
b = '        scale = max(0.8, min(1.6, float(scale)))'
assert a in t and b in t
t = t.replace(a, '        scale = max(0.80, min(1.60, float(scale)))', 1)
p.write_text(t, encoding='utf-8')
print('card clamp raised to 1.60 (460/300 = 1.53)')