from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '            scale = min(1.70, scale * 1.05)'
assert old in t
t = t.replace(old, '            scale = min(1.72, scale * 1.06)', 1)
p.write_text(t, encoding='utf-8')
print('compensation 6%')