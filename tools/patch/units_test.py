from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
anchor = '    def test_read_only_refuses_writes(self):'
assert anchor in t
new = '''    def test_set_units_uses_the_reading_offset_and_code(self):
        self.bus.set_units(self.device, "SCCM")
        command_id = ((self.transport.registers[1001] << 16)
                      | self.transport.registers[1002])
        argument = ((self.transport.registers[1003] << 16)
                    | self.transport.registers[1004])
        self.assertEqual(command_id, 65300 + 7)   # mass flow reading
        self.assertEqual(argument, 12)            # Appendix B: SCCM

    def test_unknown_unit_is_rejected(self):
        with self.assertRaises(Exception):
            self.bus.set_units(self.device, "BANANAS")

''' + anchor
t = t.replace(anchor, new, 1)
p.write_text(t, encoding='utf-8')
print('unit tests added')
