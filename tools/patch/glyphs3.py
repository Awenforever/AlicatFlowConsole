
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# --- 1. role glyphs: unknown back to the molecule, dilution as a flask ---
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('        elif self._role == "unknown":')
end = t.index('        p.end()\n\n\nclass DeviceCard')
new = '''        elif self._role == "unknown":
            # Neutral molecule: it says "an unclassified channel", not "empty".
            colour = QColor("#B54708")
            p.setPen(QPen(colour, 1.1))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(7.5, 4.2), 2.1, 2.1)
            p.drawEllipse(QPointF(3.4, 12.0), 2.1, 2.1)
            p.drawEllipse(QPointF(11.6, 12.0), 2.1, 2.1)
            p.drawLine(QPointF(6.4, 6.0), QPointF(4.2, 10.1))
            p.drawLine(QPointF(8.6, 6.0), QPointF(10.8, 10.1))
            p.drawLine(QPointF(5.4, 12.0), QPointF(9.6, 12.0))
        elif self._role == "diluent":
            # A flask with a liquid line: dilution is done in a vessel, and it
            # cannot be mistaken for the flame, the waves or the molecule.
            pen = QPen(QColor("#175CD3"), 1.3, Qt.SolidLine, Qt.RoundCap,
                       Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            flask = QPainterPath()
            flask.moveTo(6.2, 2.2)
            flask.lineTo(6.2, 6.2)
            flask.lineTo(3.2, 12.6)
            flask.cubicTo(2.6, 13.9, 3.4, 14.4, 4.6, 14.4)
            flask.lineTo(10.4, 14.4)
            flask.cubicTo(11.6, 14.4, 12.4, 13.9, 11.8, 12.6)
            flask.lineTo(8.8, 6.2)
            flask.lineTo(8.8, 2.2)
            p.drawPath(flask)
            p.drawLine(QPointF(5.4, 2.2), QPointF(9.6, 2.2))
            p.setPen(QPen(QColor("#175CD3"), 1.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(4.3, 10.8), QPointF(10.7, 10.8))
        elif self._role == "coflow":
            p.setPen(QPen(QColor("#6941C6"), 1.6, Qt.SolidLine,
                          Qt.RoundCap, Qt.RoundJoin))
            for y, x in ((5.0, 2.0), (8.0, 4.2), (11.0, 3.0)):
                path = QPainterPath()
                path.moveTo(x, y)
                path.cubicTo(x + 4, y - 2.5, x + 7, y + 2.5, 13.0, y)
                p.drawPath(path)
'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('role glyphs: molecule restored, flask for dilution')
