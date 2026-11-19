from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
old = 'from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QRegion'
assert old in t
new = 'from PySide6.QtGui import (QColor, QCursor, QPainter, QPainterPath, QPalette,' + chr(10) + '                           QRegion)'
t = t.replace(old, new, 1)
c.write_text(t, encoding='utf-8')
print('QPalette imported')