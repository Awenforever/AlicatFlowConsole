
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'modbus_bus.py'
t = p.read_text(encoding='utf-8')
old = '''            current_id = (regs[0] << 16) | regs[1]
            status = (regs[2] << 16) | regs[3]
            result = (regs[4] << 16) | regs[5]'''
assert old in t
new = '''            current_id = (regs[0] << 16) | regs[1]
            status = (regs[4] << 16) | regs[5]
            result = (regs[6] << 16) | regs[7]'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

q = ROOT / 'tests' / 'test_modbus_bus.py'
s = q.read_text(encoding='utf-8')
s = s.replace('''        self.assertEqual(frame.numeric[0], 14.7)   # pressure
        self.assertEqual(frame.numeric[1], 24.0)   # temperature
        self.assertEqual(frame.numeric[2], 400.0)  # volumetric flow
        self.assertEqual(frame.numeric[3], 500.0)  # mass flow
        self.assertEqual(frame.numeric[4], 12.5)   # setpoint''',
'''        self.assertAlmostEqual(frame.numeric[0], 14.7, places=3)
        self.assertAlmostEqual(frame.numeric[1], 24.0, places=3)
        self.assertAlmostEqual(frame.numeric[2], 400.0, places=3)
        self.assertAlmostEqual(frame.numeric[3], 500.0, places=3)
        self.assertAlmostEqual(frame.numeric[4], 12.5, places=3)''')
s = s.replace('''    registers[1093] = 0
    registers[1094] = 66740''',
'''    registers[1093] = 1
    registers[1094] = 1204''')
old2 = '''        self.assertEqual((self.transport.registers[1003] << 16)
                         | self.transport.registers[1004], 1)'''
assert old2 in s
new2 = '''        argument = ((self.transport.registers[1003] << 16)
                    | self.transport.registers[1004])
        self.assertEqual(argument, 1)'''
s = s.replace(old2, new2, 1)
q.write_text(s, encoding='utf-8')
print('fixed')
