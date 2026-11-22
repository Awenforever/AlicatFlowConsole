from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
t = t.replace('    def test_protocol_survives_a_round_trip(self):', '    def test_protocol_survives_a_round_trip(self):', 1)
assert 'from pathlib import Path' not in t.split('class PortProtocolPersistenceTests')[0]
t = t.replace('    def test_protocol_survives_a_round_trip(self):', '    def test_protocol_survives_a_round_trip(self):', 1)
t = t.replace('import tempfile', 'import tempfile' + chr(10) + '        from pathlib import Path', 1)
p.write_text(t, encoding='utf-8')
print('local Path import added')