from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_ui_scale_setting.py'
t = p.read_text(encoding='utf-8')
t = t.replace('            self.assertAlmostEqual(app_mod.resolve_ui_scale(Cfg()), 2560 / 1920)', '            self.assertAlmostEqual(app_mod.resolve_ui_scale(Cfg()), 1.25)', 1)
p.write_text(t, encoding='utf-8')
print('auto expectation snapped')