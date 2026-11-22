from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'max_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('print("isMaximized", win.isMaximized(), "state", int(win.windowState()))', 'print("isMaximized", win.isMaximized(), "state", win.windowState())')
p.write_text(t, encoding='utf-8')
print('probe fixed')