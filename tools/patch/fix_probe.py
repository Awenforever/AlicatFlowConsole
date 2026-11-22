from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'bc_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win.device_panel', 'win.right_panel')
p.write_text(t, encoding='utf-8')
print('probe fixed')