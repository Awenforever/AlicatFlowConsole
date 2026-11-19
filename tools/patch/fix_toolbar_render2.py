from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\render_toolbar.py')
t = p.read_text(encoding='utf-8')
t = t.replace('crop = crop.scaled(crop.width(), crop.height(), 1, 1)' + chr(10), '')
p.write_text(t, encoding='utf-8')
print('scaled call removed')