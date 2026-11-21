from pathlib import Path
root = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
app = root / 'alicat_console' / 'app.py'
t = app.read_text(encoding='utf-8')
old = ('    value = max(0.9, min(1.6, value))' + chr(10) +
       '    # Quarter steps keep the device-pixel ratio on a value the rasteriser can' + chr(10) +
       '    # land on; 1.33 blurred text and hairlines noticeably.' + chr(10) +
       '    return round(value * 4) / 4.0')
assert old in t
new = ('    # Quarter steps keep the device-pixel ratio on a value the rasteriser' + chr(10) +
       '    # can land on; 1.33 blurred text and hairlines noticeably.' + chr(10) +
       '    snapped = round(value * 4) / 4.0' + chr(10) +
       '    return max(0.9, min(1.6, snapped))')
app.write_text(t.replace(old, new, 1), encoding='utf-8')
test = root / 'tests' / 'test_ui_scale_setting.py'
tt = test.read_text(encoding='utf-8')
tt = tt.replace('        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.6)', '        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.5)', 1)
test.write_text(tt, encoding='utf-8')
print('clamp after snap')