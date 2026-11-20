
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\icons.py')
t = p.read_text(encoding='utf-8')
old = '''    elif name == "unknown":
        p.drawRoundedRect(QRectF(3.0, 4.0, 12.0, 10.0), 2.0, 2.0)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(11.8, 10.0), 1.0, 1.0)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(5.8, 10.0), QPointF(8.6, 10.0))'''
assert old in t, 'unknown glyph'
new = '''    elif name == "unknown":
        # Drawn to the same optical weight as the flame: the old 12x10 box
        # filled more of the 18 px canvas than any role glyph did.
        p.drawRoundedRect(QRectF(4.2, 5.0, 9.6, 8.0), 1.8, 1.8)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(11.2, 9.0), 0.85, 0.85)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(6.4, 9.0), QPointF(8.6, 9.0))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('unknown glyph shrunk')
