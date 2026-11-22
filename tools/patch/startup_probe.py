from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'max_seq.py'
t = p.read_text(encoding='utf-8')
t = t.replace('win._force_close = True', 'pix = win.grab()' + chr(10) + 'pix.copy(0, 0, min(1400, pix.width()), 110).save(r"E:\\\\__VIVE__\\\\Documents\\\\deepseek-harness\\\\default-workspace\\\\alicat-flow-console\\\\runtime\\\\startup-top.png", "PNG")' + chr(10) + 'win._force_close = True')
p.write_text(t, encoding='utf-8')
print('probe grabs startup top')