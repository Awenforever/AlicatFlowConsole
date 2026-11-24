# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'protocol.py'
t = p.read_text(encoding='utf-8')
t = t.replace('return f"{unit_id.strip().upper()}FPS 1 0 0 {int(group)} {int(code)}"',
              'return f"{unit_id.strip().upper()} FPS 1 0 0 {int(group)} {int(code)}"')
t = t.replace('return f"{unit_id.strip().upper()}$$R{int(location)}"',
              'return f"{unit_id.strip().upper()} $$R{int(location)}"')
t = t.replace('return f"{unit_id.strip().upper()}$$W{int(location)}={value}"',
              'return f"{unit_id.strip().upper()} $$W{int(location)}={value}"')
t = t.replace('return unit_id.strip().upper() + "$$T"', 'return unit_id.strip().upper() + " $$T"')
t = t.replace('return unit_id.strip().upper() + "$$P"', 'return unit_id.strip().upper() + " $$P"')
t = t.replace('return unit_id.strip().upper() + "$$L"', 'return unit_id.strip().upper() + " $$L"')
t = t.replace('return unit_id.strip().upper() + "$$U"', 'return unit_id.strip().upper() + " $$U"')
t = t.replace('return unit_id.strip().upper() + "$$V"', 'return unit_id.strip().upper() + " $$V"')
p.write_text(t, encoding='utf-8')

tp = ROOT / 'tests' / 'test_units_write.py'
x = tp.read_text(encoding='utf-8')
x = x.replace('"A FPS 1 0 0 5 7"', '"A FPS 1 0 0 5 7"')
tp.write_text(x, encoding='utf-8')

tt = ROOT / 'tests' / 'test_physics_and_tare.py'
y = tt.read_text(encoding='utf-8')
y = y.replace('"A$$V"', '"A $$V"').replace('"B$$V"', '"B $$V"')
y = y.replace('"A$$P"', '"A $$P"').replace('"A$$T"', '"A $$T"')
tt.write_text(y, encoding='utf-8')
print('spacing fixed')
