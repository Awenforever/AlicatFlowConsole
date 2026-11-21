from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_ui_scale_setting.py'
t = p.read_text(encoding='utf-8')
old = '        Cfg.ui_scale = 5.0'
new = ('        Cfg.ui_scale = 5.0' + chr(10) +
       '        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.6)' + chr(10) +
       '        Cfg.ui_scale = 1.33' + chr(10) +
       '        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.25)')
assert old in t
first = t.index(old)
second = t.index('        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.6)', first)
second_end = t.index(chr(10), second)
t = t[:first] + new + t[second_end:]
p.write_text(t, encoding='utf-8')
print('scale test updated')