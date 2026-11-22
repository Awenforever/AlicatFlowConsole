from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'list_wide.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win.main_split.setSizes([600, 1600])', 'win._splitter_dragged = True' + chr(10) + 'win.main_split.setSizes([600, 1600])')
p.write_text(t, encoding='utf-8')
print('wide probe keeps its split')