from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus.py'
t = p.read_text(encoding='utf-8')
t = t.replace('        self.assertEqual(frame[5], 4)', '        self.assertEqual(frame[6], 4)', 1)
p.write_text(t, encoding='utf-8')
print('offset fixed')