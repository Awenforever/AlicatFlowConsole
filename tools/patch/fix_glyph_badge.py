
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# grid: badge under the action buttons
sub('''        top.addWidget(self.status_badge)
        actions = QHBoxLayout()''',
    '''        if not self.is_grid:
            top.addWidget(self.status_badge)
        actions = QHBoxLayout()''')
sub('''        actions.addWidget(self.drag_handle)
        top.addLayout(actions)''',
    '''        actions.addWidget(self.drag_handle)
        if self.is_grid:
            # Under the action buttons: the top line stays name + unit, and no
            # state text can ever land on top of them in a narrow tile.
            right_col = QVBoxLayout()
            right_col.setContentsMargins(0, 0, 0, 0)
            right_col.setSpacing(1)
            right_col.addLayout(actions)
            right_col.addWidget(self.status_badge, 0, Qt.AlignRight)
            top.addLayout(right_col)
        else:
            top.addLayout(actions)''')

# role glyph: one colour per card, droplet restored
sub('''    def __init__(self, parent=None):
        super().__init__(parent)
        self._role = "unknown"
        self.setFixedSize(23, 25)''',
    '''    def __init__(self, parent=None):
        super().__init__(parent)
        self._role = "unknown"
        self._color = "#667085"
        self.setFixedSize(23, 25)

    def set_color(self, color: str) -> None:
        if color and color != self._color:
            self._color = color
            self.update()''')

start = t.index('        if self._role == "fuel":')
end = t.index('        p.end()\n\n\nclass DeviceCard')
new_body = '''        ink = QColor(getattr(self, "_color", "#667085") or "#667085")
        if self._role == "fuel":
            p.setBrush(ink)
            flame = QPainterPath()
            flame.moveTo(7.5, 2.0)
            flame.cubicTo(11.5, 5.3, 12.5, 8.0, 10.3, 11.5)
            flame.cubicTo(9.1, 13.3, 5.6, 14.0, 3.6, 11.2)
            flame.cubicTo(1.6, 8.4, 4.0, 6.0, 6.4, 3.8)
            flame.cubicTo(6.1, 6.2, 7.2, 7.8, 8.3, 8.7)
            flame.cubicTo(8.8, 6.4, 8.0, 4.2, 7.5, 2.0)
            p.drawPath(flame)
            p.setBrush(QColor(255, 255, 255, 130))
            p.drawEllipse(QPointF(7.4, 10.3), 1.5, 2.1)
        elif self._role == "unknown":
            p.setPen(QPen(ink, 1.1))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(7.5, 4.2), 2.1, 2.1)
            p.drawEllipse(QPointF(3.4, 12.0), 2.1, 2.1)
            p.drawEllipse(QPointF(11.6, 12.0), 2.1, 2.1)
            p.drawLine(QPointF(6.4, 6.0), QPointF(4.2, 10.1))
            p.drawLine(QPointF(8.6, 6.0), QPointF(10.8, 10.1))
            p.drawLine(QPointF(5.4, 12.0), QPointF(9.6, 12.0))
        elif self._role == "diluent":
            drop = QPainterPath()
            drop.moveTo(7.5, 2.0)
            drop.cubicTo(12.0, 7.0, 11.5, 13.2, 7.5, 13.2)
            drop.cubicTo(3.5, 13.2, 3.0, 7.0, 7.5, 2.0)
            p.setBrush(ink)
            p.drawPath(drop)
            p.setBrush(QColor(255, 255, 255, 150))
            p.drawEllipse(QPointF(6.2, 7.8), 1.2, 1.8)
        elif self._role == "coflow":
            p.setPen(QPen(ink, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for y, x in ((5.0, 2.0), (8.0, 4.2), (11.0, 3.0)):
                path = QPainterPath()
                path.moveTo(x, y)
                path.cubicTo(x + 4, y - 2.5, x + 7, y + 2.5, 13.0, y)
                p.drawPath(path)
'''
t = t[:start] + new_body + t[end:]

sub('''        self.role_emoji = RoleEmoji()''',
    '''        self.role_emoji = RoleEmoji()
        self.role_emoji.set_color(dim_color(self.color, 0.12))''')
sub('''        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)''',
    '''        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)
            self.role_emoji.set_color(dim_color(self.color, 0.12))''')
p.write_text(t, encoding='utf-8')
print('grid badge under buttons; glyph colour follows the card; droplet restored')
