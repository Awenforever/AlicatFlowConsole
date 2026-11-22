
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'runtime' / 'perf_probe.py'
t = p.read_text(encoding='utf-8')
old = '''    for _ in range(repeat):
        start = time.perf_counter()
        try:
            value = fn()
        except Exception as exc:
            rows.append((name, -1.0, f"ERROR {exc!r}"))
            return None
        pump(settle)
        cost = (time.perf_counter() - start) * 1000.0'''
assert old in t
new = '''    for _ in range(repeat):
        start = time.perf_counter()
        try:
            value = fn()
        except Exception as exc:
            rows.append((name, -1.0, f"ERROR {exc!r}"))
            return None
        cost = (time.perf_counter() - start) * 1000.0
        pump(settle)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('timing excludes settle')
