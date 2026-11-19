from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\render_toolbar.py')
t = p.read_text(encoding='utf-8')
t = t.replace('crop = win.grab().copy(0, 0, win.width(), 120)', 'pixmap = win.grab()' + chr(10) + 'crop = pixmap.copy(0, 0, pixmap.width(), 120)')
p.write_text(t, encoding='utf-8')
print('crop fixed')