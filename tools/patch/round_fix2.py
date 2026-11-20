
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# ---------- 1. negative flow is NOT an alarm again ----------
p = ROOT / 'alicat_console' / 'ui' / 'view_state.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''    critical = bool(snap.critical_status)
    # Flow against the arrow is a fault in its own right.  Making it a state
    # value means the badge, the alert line and the number colour are decided
    # once, in the same update, instead of each latching on its own clock.
    negative = snap.mass_flow is not None and float(snap.mass_flow) < 0''',
              '''    critical = bool(snap.critical_status)''', 1)
t = t.replace('''    if negative:
        alarms.append(f"负流量 {float(snap.mass_flow):.3f}"
                      f"（逆着流向，属故障信号）")
''', '', 1)
t = t.replace('''        tone = "error" if (negative or critical or snap.error
                           or flow_state == "alarm") else (''',
              '''        tone = "error" if (critical or snap.error
                           or flow_state == "alarm") else (''', 1)
t = t.replace('''        if negative:
            text = "负流量"
        elif mismatch:''', '''        if mismatch:''', 1)
p.write_text(t, encoding='utf-8')

# ---------- 2. role glyph follows the card colour; droplet restored ----------
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def __init__(self, parent=None):
        super().__init__(parent)
        self._role = "unknown"
        self.setFixedSize(23, 25)

    def set_role(self, role: str) -> None:
        self._role = role if role in ("fuel", "diluent", "coflow") else "unknown"
        self.setVisible(bool(self._role))
        self.update()''',
    '''    def __init__(self, parent=None):
        super().__init__(parent)
        self._role = "unknown"
        self._color = "#667085"
        self.setFixedSize(23, 25)

    def set_color(self, color: str) -> None:
        if color and color != self._color:
            self._color = color
            self.update()

    def set_role(self, role: str) -> None:
        self._role = role if role in ("fuel", "diluent", "coflow") else "unknown"
        self.setVisible(bool(self._role))
        self.update()''')

start = t.index('        if self._role == "fuel":')
end = t.index('        p.end()\n\n\nclass DeviceCard')
body = '''        ink = QColor(getattr(self, "_color", "#667085") or "#667085")
        if self._role == "fuel":
            # One colour per card: the glyph is a category mark, not a second
            # palette, so it takes the card accent (slightly deepened for the
            # inner flame).
            p.setBrush(ink)
            flame = QPainterPath()
            flame.moveTo(7.5, 2.0)
            flame.cubicTo(11.5, 5.3, 12.5, 8.0, 10.3, 11.5)
            flame.cubicTo(9.1, 13.3, 5.6, 14.0, 3.6, 11.2)
            flame.cubicTo(1.6, 8.4, 4.0, 6.0, 6.4, 3.8)
            flame.cubicTo(6.1, 6.2, 7.2, 7.8, 8.3, 8.7)
            flame.cubicTo(8.8, 6.4, 8.0, 4.2, 7.5, 2.0)
            p.drawPath(flame)
            p.setBrush(QColor(255, 255, 255, 120))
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
            p.setBrush(QColor(255, 255, 255, 140))
            p.drawEllipse(QPointF(6.2, 7.8), 1.2, 1.8)
        elif self._role == "coflow":
            p.setPen(QPen(ink, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for y, x in ((5.0, 2.0), (8.0, 4.2), (11.0, 3.0)):
                path = QPainterPath()
                path.moveTo(x, y)
                path.cubicTo(x + 4, y - 2.5, x + 7, y + 2.5, 13.0, y)
                p.drawPath(path)
'''
t = t[:start] + body + t[end:]

# the card tells the glyph which accent to use
sub('''        self.role_emoji = RoleEmoji()''',
    '''        self.role_emoji = RoleEmoji()
        self.role_emoji.set_color(dim_color(self.color, 0.12))''')
sub('''        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)''',
    '''        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)
            self.role_emoji.set_color(dim_color(self.color, 0.12))''')

# ---------- 3. grid: the badge moves under the action buttons ----------
sub('''            # A tile has room for "Unit X": give the label that width instead
            # of letting the layout squeeze it into an ellipsis, which read as
            # "the name is missing".
            unit_text = f"Unit {self.device.unit_id or ''}".strip()
            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            # The badge is hidden when healthy, but its slot must stay: the
            # unit label used to run underneath a visible 离线 pill.
            self.status_badge.setFixedWidth(44)
            top.addSpacing(6)
            top.addStretch(1)''',
    '''            # A tile has room for "Unit X": give the label that width instead
            # of letting the layout squeeze it into an ellipsis, which read as
            # "the name is missing".
            unit_text = f"Unit {self.device.unit_id or ''}".strip()
            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)''')

sub('''        top.addWidget(self.status_badge)
        actions = QHBoxLayout()''',
    '''        if not self.is_grid:
            top.addWidget(self.status_badge)
        actions = QHBoxLayout()''')

sub('''        actions.addWidget(self.drag_handle)
        top.addLayout(actions)''',
    '''        actions.addWidget(self.drag_handle)
        if self.is_grid:
            # Under the action buttons, right aligned: the tile keeps its top
            # line for name and unit only, and no state text can overlap them.
            right_col = QVBoxLayout()
            right_col.setContentsMargins(0, 0, 0, 0)
            right_col.setSpacing(1)
            right_col.addLayout(actions)
            right_col.addWidget(self.status_badge, 0, Qt.AlignRight)
            top.addLayout(right_col)
        else:
            top.addLayout(actions)''')
p.write_text(t, encoding='utf-8')
print('negative alarm reverted, glyphs follow the card, badge moved for grid')
