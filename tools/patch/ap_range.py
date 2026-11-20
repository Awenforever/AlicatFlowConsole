
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\apply_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    decimals=2, raw="F +014.82 +017.33 +0.00 +0.00 +0.00 C2H4",'''
assert old in t
new = '''    decimals=2, raw="F +014.82 +017.33 +0.00 +0.00 +0.00 C2H4",
    setpoint_raw="F +000.00 +000.00 12 SCCM", full_scale=12.0, unit="SCCM",'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe carries the scanned range')
