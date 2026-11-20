
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\excel_loader.py')
t = p.read_text(encoding='utf-8')
old = '''                target = float(raw) * float(mapping.scale) + float(mapping.offset)
                if not math.isfinite(target):'''
assert old in t, 'second site'
new = '''                target = _declared_to_device(
                    float(raw) * float(mapping.scale) + float(mapping.offset),
                    mapping, device_map.get(mapping.device_id))
                if not math.isfinite(target):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('second target site converted')
