from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
m = ROOT / 'alicat_console' / 'models.py'
t = m.read_text(encoding='utf-8')
old = '''    # "auto" means'''
assert old in t
add1 = '''    # 0 = derive from unit_id (A=1 .. Z=26); set explicitly when the
    # instrument's Modbus slave address was changed from the unit letter.
    slave_address: int = 0

''' + old
t = t.replace(old, add1, 1)
m.write_text(t, encoding='utf-8')

b = ROOT / 'alicat_console' / 'modbus_bus.py'
s = b.read_text(encoding='utf-8')
old2 = '''        unit = str(device.unit_id or "").strip().upper()
        if len(unit) == 1 and unit.isalpha():'''
assert old2 in s
new2 = '''        explicit = int(getattr(device, "slave_address", 0) or 0)
        if explicit:
            return explicit
        unit = str(device.unit_id or "").strip().upper()
        if len(unit) == 1 and unit.isalpha():'''
s = s.replace(old2, new2, 1)
b.write_text(s, encoding='utf-8')
print('slave address configurable')
