
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'icons.py'
t = p.read_text(encoding='utf-8')
old = '''    elif name == "drive":'''
assert old in t
new = '''    elif name == "folder_mac":
        # Finder-style: a solid blue body with a slightly darker tab, no
        # outline, one soft highlight along the top edge.
        from PySide6.QtGui import QColor, QPainterPath
        body = QPainterPath()
        body.addRoundedRect(QRectF(2.0, 5.2, 14.0, 8.6), 1.8, 1.8)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#5AA7F0"))
        p.drawPath(body)
        tab = QPainterPath()
        tab.addRoundedRect(QRectF(2.0, 3.6, 6.4, 3.6), 1.6, 1.6)
        p.setBrush(QColor("#3F8FE0"))
        p.drawPath(tab)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRoundedRect(QRectF(3.0, 6.2, 12.0, 1.4), 0.7, 0.7)
        p.restore()
    elif name == "drive_mac":
        from PySide6.QtGui import QColor
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#D5DCE7"))
        p.drawRoundedRect(QRectF(2.0, 4.4, 14.0, 7.6), 2.2, 2.2)
        p.setBrush(QColor("#B9C4D4"))
        p.drawRoundedRect(QRectF(2.0, 9.4, 14.0, 2.6), 1.4, 1.4)
        p.setBrush(QColor("#34C759"))
        p.drawEllipse(QRectF(12.2, 6.0, 1.8, 1.8))
        p.setBrush(QColor("#9AA7B8"))
        p.drawRoundedRect(QRectF(4.4, 7.0, 5.2, 1.2), 0.6, 0.6)
        p.restore()
    elif name == "file_mac":
        from PySide6.QtGui import QColor, QPainterPath
        page = QPainterPath()
        page.moveTo(4.0, 2.6)
        page.lineTo(9.6, 2.6)
        page.lineTo(12.6, 5.6)
        page.lineTo(12.6, 14.0)
        page.lineTo(4.0, 14.0)
        page.closeSubpath()
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(page)
        fold = QPainterPath()
        fold.moveTo(9.6, 2.6)
        fold.lineTo(9.6, 5.6)
        fold.lineTo(12.6, 5.6)
        fold.closeSubpath()
        p.setBrush(QColor("#DCE4EF"))
        p.drawPath(fold)
        p.setPen(QColor("#C6D0DE"))
        for y, x1 in ((8.2, 6.2), (10.2, 6.2), (12.0, 6.2)):
            p.drawLine(QPointF(x1, y), QPointF(10.8, y))
        p.restore()
    elif name == "drive":'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('mac icons added')
