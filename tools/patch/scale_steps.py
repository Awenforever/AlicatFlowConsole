from pathlib import Path
root = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
app = root / 'alicat_console' / 'app.py'
t = app.read_text(encoding='utf-8')
start = t.index('    # Quarter steps keep')
end = t.index('def _apply_configured_scale')
body = ('    # Only ratios the rasteriser lands on cleanly: 1.33 blurred text and' + chr(10) +
        '    # hairlines.  Auto may pick 1.25 or 1.5; the edges stay reachable.' + chr(10) +
        '    allowed = (0.9, 1.0, 1.25, 1.5, 1.6)' + chr(10) +
        '    return min(allowed, key=lambda step: abs(step - value))' + chr(10) +
        chr(10) + chr(10))
t = t[:start] + body + t[end:]
app.write_text(t, encoding='utf-8')
test = root / 'tests' / 'test_ui_scale_setting.py'
tt = test.read_text(encoding='utf-8')
tt = tt.replace('        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.5)', '        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.6)', 1)
test.write_text(tt, encoding='utf-8')
print('allowed-step snapping installed')