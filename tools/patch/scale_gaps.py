
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# 1. setpoint input height follows the box height (was clipped at the bottom)
sub('alicat_console/ui/main_window.py',
    '''        box = get("setpoint_box")
        if box is not None:
            box.setFixedHeight(m.setpoint_box_h)''',
    '''        box = get("setpoint_box")
        if box is not None:
            box.setFixedHeight(m.setpoint_box_h)
            box.input.setFixedHeight(m.setpoint_input_h)''')

# 2. the unit pill grows in BOTH views; the grid one had its own stylesheet
sub('alicat_console/ui/main_window.py',
    '''        unit_button = get("setpoint_unit")
        if unit_button is not None:
            unit_button.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(9.5, 1.0)}px; color:#98A2B3;"
                " padding:0 1px; }"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                "QToolButton#unitButton::menu-indicator { width:7px; }")''',
    '''        for name in ("setpoint_unit", "grid_setpoint_unit"):
            unit_button = get(name)
            if unit_button is None:
                continue
            unit_button.setFixedHeight(m.unit_btn_h)
            unit_button.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(m.unit_btn_font, 1.0)}px; color:#98A2B3;"
                f" padding:0 {max(1, int(round(2 * s)))}px; }}"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                f"QToolButton#unitButton::menu-indicator {{ width:{m.font(7.0, s):.0f}px; }}")''')

# 3. meta icons: redraw the pixmaps at the scaled size
sub('alicat_console/ui/main_window.py',
    '''        for name in ("temp_icon", "press_icon", "wind_icon"):
            icon = get(name)
            if icon is not None:
                icon.setFixedSize(m.meta_icon, m.meta_icon)''',
    '''        for name in ("temp_icon", "press_icon", "wind_icon"):
            label = get(name)
            if label is None:
                continue
            glyph = {"temp_icon": "thermometer", "press_icon": "pressure",
                     "wind_icon": "wind"}[name]
            size = int(m.meta_icon)
            label.setPixmap(icon(glyph, "#98A2B3", size).pixmap(size, size))
            label.setFixedSize(size, size)''')

# 4. the drag grip grows with the card and its dots scale
sub('alicat_console/ui/main_window.py',
    '''        for name in ("settings_btn", "source_btn"):''',
    '''        drag = get("drag_handle")
        if drag is not None:
            drag.set_scale(m.drag_handle / 18.0)
        for name in ("settings_btn", "source_btn"):''')

sub('alicat_console/ui/main_window.py',
    '''    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#98A2B3" if self._hover else "#C6CDD8"))
        for row in range(3):
            for col in range(2):
                p.drawEllipse(QPointF(6.0 + col * 5.0, 5.0 + row * 4.5), 1.15, 1.15)''',
    '''    def set_scale(self, scale: float) -> None:
        self._scale = max(0.85, min(2.6, float(scale)))
        self.setFixedSize(int(round(18 * self._scale)),
                          int(round(18 * self._scale)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#98A2B3" if self._hover else "#C6CDD8"))
        scale = getattr(self, "_scale", 1.0)
        step_x = 5.0 * scale
        step_y = 4.5 * scale
        dot = 1.15 * scale
        for row in range(3):
            for col in range(2):
                p.drawEllipse(
                    QPointF(6.0 * scale + col * step_x, 5.0 * scale + row * step_y),
                    dot, dot)''')

# 5. the setpoint marker scales with the dial
sub('alicat_console/ui/main_window.py',
    '''            p1 = (cx + (radius - 10) * math.cos(angle),
                  cy - (radius - 10) * math.sin(angle))
            p2 = (cx + (radius + 4) * math.cos(angle),
                  cy - (radius + 4) * math.sin(angle))''',
    '''            mark = self.scale
            p1 = (cx + (radius - 10 * mark) * math.cos(angle),
                  cy - (radius - 10 * mark) * math.sin(angle))
            p2 = (cx + (radius + 4 * mark) * math.cos(angle),
                  cy - (radius + 4 * mark) * math.sin(angle))''')

sub('alicat_console/ui/main_window.py',
    '''            pen = QPen(QColor("#475467"), 0.9)''',
    '''            pen = QPen(QColor("#475467"), 0.9 * self.scale)''')

sub('alicat_console/ui/main_window.py',
    '''            painter.drawEllipse(QPointF(*p2), 1.7, 1.7)''',
    '''            painter.drawEllipse(QPointF(*p2), 1.7 * self.scale,
                                1.7 * self.scale)''')
print('scaling gaps closed')
