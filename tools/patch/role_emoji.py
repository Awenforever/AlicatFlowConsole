
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# fuel: a red flame, not the orange accent tone
sub('''        if self._role == "fuel":
            p.setBrush(QColor("#F97316"))''',
    '''        if self._role == "fuel":
            p.setBrush(QColor("#D92D20"))''')
sub('''            p.setBrush(QColor("#FBBF24"))
            p.drawEllipse(QPointF(7.4, 10.3), 1.5, 2.1)''',
    '''            p.setBrush(QColor("#F97066"))
            p.drawEllipse(QPointF(7.4, 10.3), 1.5, 2.1)''')

# unknown: amber molecule, not grey
sub('''            colour = QColor("#C6CDD8")''',
    '''            colour = QColor("#B54708")''')

# diluent: two streams merging into one, which is what dilution does
sub('''        elif self._role == "diluent":
            drop = QPainterPath()
            drop.moveTo(7.5, 2.0)
            drop.cubicTo(12.0, 7.0, 11.5, 13.2, 7.5, 13.2)
            drop.cubicTo(3.5, 13.2, 3.0, 7.0, 7.5, 2.0)
            p.setBrush(QColor("#38BDF8"))
            p.drawPath(drop)
            p.setBrush(QColor("#BAE6FD"))
            p.drawEllipse(QPointF(6.2, 7.8), 1.2, 1.8)''',
    '''        elif self._role == "diluent":
            # Two thin streams joining into one thick stream: dilution, not
            # another droplet (the fuel glyph already owns "a drop of stuff").
            pen = QPen(QColor("#175CD3"), 1.5, Qt.SolidLine, Qt.RoundCap,
                       Qt.RoundJoin)
            p.setPen(pen)
            left = QPainterPath()
            left.moveTo(1.8, 3.0)
            left.cubicTo(4.6, 4.4, 5.4, 6.4, 7.2, 8.4)
            p.drawPath(left)
            right = QPainterPath()
            right.moveTo(13.2, 3.0)
            right.cubicTo(10.4, 4.4, 9.6, 6.4, 7.8, 8.4)
            p.drawPath(right)
            merged = QPainterPath()
            merged.moveTo(7.5, 8.4)
            merged.cubicTo(7.5, 10.4, 7.4, 11.8, 7.5, 13.6)
            p.setPen(QPen(QColor("#175CD3"), 2.6, Qt.SolidLine, Qt.RoundCap,
                          Qt.RoundJoin))
            p.drawPath(merged)''')

# coflow keeps its shape but takes the violet role colour
sub('''            p.setPen(QPen(QColor("#14B8A6"), 1.6, Qt.SolidLine,
                          Qt.RoundCap, Qt.RoundJoin))''',
    '''            p.setPen(QPen(QColor("#6941C6"), 1.6, Qt.SolidLine,
                          Qt.RoundCap, Qt.RoundJoin))''')
p.write_text(t, encoding='utf-8')
print('role glyphs recoloured and redrawn')
