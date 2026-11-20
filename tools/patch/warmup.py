
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\blank_sweep.py')
t = p.read_text(encoding='utf-8')

old = '''widths = (300, 330, 360, 390, 420, 460)
results = {}'''
assert old in t, 'sweep anchor'
new = '''widths = (300, 330, 360, 390, 420, 460)
results = {}
# The first card of a process renders with cold font caches (1.2 pp denser).
# Build one throwaway tile first so every measurement is a warm render.
share(300)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('sweep warms up first')
