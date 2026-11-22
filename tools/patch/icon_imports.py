from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'ui' / 'icons.py'
t = p.read_text(encoding='utf-8')
t = t.replace('        from PySide6.QtGui import QColor, QPainterPath' + chr(10), '')
t = t.replace('        from PySide6.QtGui import QColor' + chr(10), '')
p.write_text(t, encoding='utf-8')
print('local imports removed')