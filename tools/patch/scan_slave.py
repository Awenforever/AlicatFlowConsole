from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'modbus_bus.py'
t = p.read_text(encoding='utf-8')
old = '''                probe = DeviceConfig(id="probe", label="probe", gas="",
                                     port_id=port_cfg.id,
                                     unit_id=chr(ord("A") + index - 1))'''
assert old in t, 'scan probe'
new = '''                probe = DeviceConfig(id="probe", label="probe", gas="",
                                     port_id=port_cfg.id,
                                     unit_id=chr(ord("A") + index - 1),
                                     slave_address=index)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('scan sweeps explicit slave addresses')
