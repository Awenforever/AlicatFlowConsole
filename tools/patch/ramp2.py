
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '            extra = 1.06 + 0.09 * max(0.0, (scale - 1.30)) / 0.23'
assert old in t
t = t.replace(old, '            extra = 1.06 + 0.10 * max(0.0, (scale - 1.30)) / 0.23', 1)
p.write_text(t, encoding='utf-8')
print('ramp slope 0.10')
