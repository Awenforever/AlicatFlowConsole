from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus.py'
t = p.read_text(encoding='utf-8')
t = t.replace('    FloatPair, ModbusError, build_read, build_write, check_crc, crc16,', '    FloatPair, ModbusError, build_read, build_write, build_write_multiple, check_crc, crc16,')
t = t.replace('    parse_read, parse_write, registers_to_float,', '    parse_read, parse_write, parse_write_multiple, registers_to_float,')
old = '''    def test_write_reply_must_echo(self):'''
new = '''    def test_write_multiple_reply_must_echo(self):
        frame = with_crc(bytes((0x01, 0x10, 0x03, 0xE8, 0x00, 0x02)))
        parse_write_multiple(frame, 1, 0x03E8, 2)
        bad = with_crc(bytes((0x01, 0x10, 0x03, 0xE8, 0x00, 0x01)))
        with self.assertRaises(ModbusError):
            parse_write_multiple(bad, 1, 0x03E8, 2)

    def test_write_multiple_builds_a_float_pair(self):
        high, low = FloatPair.from_value(12.5).registers()
        frame = build_write_multiple(1, 0x03F1, [high, low])
        self.assertEqual(frame[1], 0x10)
        self.assertEqual(frame[5], 4)
        check_crc(frame)

    def test_write_reply_must_echo(self):'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('FC16 tests added')