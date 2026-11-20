
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''            extra = 1.06 + 0.10 * max(0.0, (scale - 1.30)) / 0.23
            scale = min(1.78, scale * extra)'''
assert old in t, 'ramp anchor'
new = '''            extra = 1.06 + 0.112 * max(0.0, (scale - 1.30)) / 0.23
            scale = min(1.82, scale * extra)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('clamp 1.82, slope 0.112')
