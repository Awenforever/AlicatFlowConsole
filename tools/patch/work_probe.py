from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'work_area_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win.show()' + chr(10) + 'for _ in range(30):', 'win.show()' + chr(10) + 'win.maximize_to_work_area()' + chr(10) + 'for _ in range(30):')
p.write_text(t, encoding='utf-8')
print('probe maximises to work area')