from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'hyst_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win._auto_list_for_height = False', 'win.main_split.setSizes([940, 560])' + chr(10) + 'pump(0.3)' + chr(10) + 'print("panel", win._panel_width())' + chr(10) + 'win._auto_list_for_height = False')
p.write_text(t, encoding='utf-8')
print('probe narrows the panel')