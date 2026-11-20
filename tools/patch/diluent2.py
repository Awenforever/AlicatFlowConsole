
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
start = t.index('        elif self._role == "diluent":')
end = t.index('        elif self._role == "coflow":')
new = '''        elif self._role == "diluent":
            # Two streams feeding one: dilution is a mixing operation, so the
            # glyph shows a junction rather than yet another droplet.
            thin = QPen(QColor("#175CD3"), 1.4, Qt.SolidLine, Qt.RoundCap,
                        Qt.RoundJoin)
            p.setPen(thin)
            upper = QPainterPath()
            upper.moveTo(1.4, 4.2)
            upper.cubicTo(4.4, 4.6, 5.6, 7.2, 7.0, 7.9)
            p.drawPath(upper)
            lower = QPainterPath()
            lower.moveTo(1.4, 12.0)
            lower.cubicTo(4.4, 11.6, 5.6, 9.0, 7.0, 8.3)
            p.drawPath(lower)
            out = QPainterPath()
            out.moveTo(7.0, 8.1)
            out.cubicTo(9.4, 8.1, 11.4, 8.0, 13.6, 8.0)
            p.setPen(QPen(QColor("#175CD3"), 2.7, Qt.SolidLine, Qt.RoundCap,
                          Qt.RoundJoin))
            p.drawPath(out)
'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('diluent glyph is now a mixing junction')
