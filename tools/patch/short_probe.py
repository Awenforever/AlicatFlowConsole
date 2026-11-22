from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'd_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win.resize(1500, 380)', 'win.setMinimumSize(900, 300)' + chr(10) + 'win.resize(1500, 380)')
p.write_text(t, encoding='utf-8')
print('probe allows short window')