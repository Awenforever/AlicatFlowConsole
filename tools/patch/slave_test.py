from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
anchor = '    def test_poll_maps_readings_to_the_frame_order(self):'
assert anchor in t
new = '''    def test_explicit_slave_address_wins_over_the_letter(self):
        self.device.slave_address = 17
        self.assertEqual(ModbusBus.slave_address(self.device), 17)

''' + anchor
t = t.replace(anchor, new, 1)
p.write_text(t, encoding='utf-8')
print('slave address test added')
