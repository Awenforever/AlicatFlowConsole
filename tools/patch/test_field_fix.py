from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_field_fixes.py'
t = p.read_text(encoding='utf-8')
old = '            rolled = [name for name in names if name.startswith("measurements.")]'
assert old in t
new = ('            rolled = [name for name in names' + chr(10) +
       '                      if name.startswith("measurements.")' + chr(10) +
       '                      and name != "measurements.csv"]')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('rotation test counts generations only')