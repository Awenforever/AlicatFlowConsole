"""Compact paint-first DeviceCard prototype (list mode first)."""
from __future__ import annotations

import math

from PySide6.QtCore import (Qt, Signal, QSize, QEvent, Property, QRectF, QPointF,
                            QPropertyAnimation, QEasingCurve)
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QLineEdit, QMenu, QSizePolicy,
                               QToolButton, QWidget)

from ..models import DeviceConfig
from .drag_handle import DragHandle
from .theme import device_color


class FastSetpoint(QWidget):
    submitted = Signal(str)
    editing_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.input = QLineEdit(self)
        self.input.setObjectName("setpointInput")
        self.input.setAlignment(Qt.AlignCenter)
        self.input.setFixedHeight(22)
        self.input.setText("0.000")
        self.input.returnPressed.connect(self._submit)
        self.input.installEventFilter(self)
        self.input.editingFinished.connect(lambda: self.editing_changed.emit(False))
        self.setFixedSize(72, 24)

    def eventFilter(self, obj, event):  # noqa: N802
        if obj is self.input:
            if event.type() == QEvent.FocusIn:
                self.editing_changed.emit(True)
            elif event.type() == QEvent.FocusOut:
                self.editing_changed.emit(False)
        return False

    def resizeEvent(self, event):  # noqa: N802
        self.input.setGeometry(0, 1, self.width(), 22)

    def _submit(self):
        self.submitted.emit(self.input.text())

    def set_value(self, value, decimals=3):
        # setText() clears the cursor/selection and fires textChanged even when
        # the string is identical, and the poll path called this 5x/s.
        text = ("—" if value is None
                else f"{float(value):.{max(0, int(decimals))}f}")
        if self.input.text() != text:
            self.input.setText(text)

    def set_tone(self, tone: str):
        color = {"warn": "#B54708", "error": "#C0322F"}.get(tone, "#182235")
        self.input.setStyleSheet(
            f"QLineEdit#setpointInput {{ border:none; background:transparent;"
            f" color:{color}; font-size:15px; font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace; }")

    def set_enabled(self, enabled: bool):
        self.input.setEnabled(enabled)


class FastSourceButton(QToolButton):
    drag_started = Signal()
    drag_moved = Signal(object)
    drag_finished = Signal(object)
    activated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._press = None
        self._dragging = False

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event); return
        self._press = event.globalPosition().toPoint()
        self._dragging = False
        self.setDown(True)
        self.grabMouse()
        event.accept()

    def mouseMoveEvent(self, event):  # noqa: N802
        if not self.isDown() or self._press is None:
            super().mouseMoveEvent(event); return
        pos = event.globalPosition().toPoint()
        if not self._dragging:
            if (pos - self._press).manhattanLength() < 5:
                event.accept(); return
            self._dragging = True
            self.drag_started.emit()
        self.drag_moved.emit(pos)
        event.accept()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if not self.isDown():
            super().mouseReleaseEvent(event); return
        self.setDown(False)
        self.releaseMouse()
        pos = event.globalPosition().toPoint()
        if self._dragging:
            self._dragging = False
            self.drag_finished.emit(pos)
        else:
            self.activated.emit()
        event.accept()


class FastDrag(QWidget):
    def paintEvent(self, event):  # noqa: N802
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#B0BAC9"))
        for x in (3, 9):
            for y in (2, 7, 12):
                p.drawEllipse(x, y, 2, 2)
        p.end()


class FastDeviceCard(QWidget):
    configure_requested = Signal(str)
    gas_change_requested = Signal(str, str)
    source_change_requested = Signal(str, str, str)
    source_pick_requested = Signal(str)
    unbind_requested = Signal(str)
    source_drag_started = Signal(str)
    source_drag_moved = Signal(str, object)
    source_drag_finished = Signal(str, object)
    unit_change_requested = Signal(str, str)
    manual_setpoint_requested = Signal(str, str)
    manual_editing_changed = Signal(str, bool)

    def __init__(self, device: DeviceConfig, index: int = 0,
                 port_label: str = "", source_columns=None,
                 view_mode: str = "list", parent=None):
        super().__init__(parent)
        self.device = device
        self.port_label = port_label or device.port_id or "未配置串口"
        self.source_columns = list(source_columns or [])
        self.color = device_color(index)
        self.view_mode = view_mode
        self.is_grid = view_mode == "grid"
        self.actual_text = "—"
        self._actual_value = None
        self.setpoint_text = "0.000"
        self.unit_text = device.unit or "sccm"
        self.status_text = "离线"
        self.temp_text = "—"
        self.pressure_text = "—"
        self.velocity_text = "—"
        self._tone = "muted"
        self._alarms = ()
        self._hover = False
        self._drag_active = False
        self._hover_progress = 0.0
        self._state = None
        self._declared_unit = ""
        self._applied_scale = 1.0
        self.setObjectName("deviceCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        self.setFixedHeight(116 if not self.is_grid else 165)

        self.gas_button = QToolButton(self)
        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setPopupMode(QToolButton.InstantPopup)
        self.gas_button.setAutoRaise(True)
        self.gas_button.setStyleSheet(
            "QToolButton { border:none; background:transparent;"
            " font-size:17px; font-weight:700; color:#182235; padding:0; }")
        self._gas_menu = QMenu(self.gas_button)
        self._gas_menu.aboutToShow.connect(self._populate_gas_menu)
        self.gas_button.setMenu(self._gas_menu)

        from .icons import icon

        self.settings_btn = QToolButton(self)
        self.settings_btn.setIcon(icon("settings", "#667085", 14))
        self.settings_btn.setIconSize(QSize(14, 14))
        self.settings_btn.setAutoRaise(True)
        self.settings_btn.clicked.connect(
            lambda: self.configure_requested.emit(self.device.id))
        self.source_btn = FastSourceButton(self)
        self.source_btn.setIcon(icon("table", "#667085", 14))
        self.source_btn.setIconSize(QSize(14, 14))
        self.source_btn.setAutoRaise(True)
        self.source_btn.activated.connect(
            lambda: self.source_pick_requested.emit(self.device.id))
        self.source_btn.drag_started.connect(
            lambda: self.source_drag_started.emit(self.device.id))
        self.source_btn.drag_moved.connect(
            lambda pos: self.source_drag_moved.emit(self.device.id, pos))
        self.source_btn.drag_finished.connect(
            lambda pos: self.source_drag_finished.emit(self.device.id, pos))
        try:
            # The board identifies grips by type; reuse the shared DragHandle
            # when integrated, and fall back to the paint-only grip in isolation.
            self.drag_handle = DragHandle(self)
        except Exception:
            self.drag_handle = FastDrag(self)
            self.drag_handle.setFixedSize(16, 18)
        self.setpoint_box = FastSetpoint(self)
        self.setpoint_box.submitted.connect(
            lambda text: self.manual_setpoint_requested.emit(self.device.id, text))
        self.setpoint_box.editing_changed.connect(self._on_editing)
        self.setpoint_box.set_tone("ok")
        self.setToolTip(
            f"{self.device.label} · Unit {self.device.unit_id} · {self.port_label}"
            f" · 满量程 {self.device.full_scale:g} {self.device.unit}")
        self.gas_button.setToolTip("选择气体")
        for button in (self.settings_btn, self.source_btn):
            button.setStyleSheet(
                "QToolButton { border:none; background:transparent; padding:0; }"
                "QToolButton:hover { background:#F2F4F7; border-radius:5px; }")
        self.settings_btn.setToolTip("设备设置")
        self.source_btn.setToolTip("选择来源列")
        self.source_btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.source_btn.customContextMenuRequested.connect(self._source_menu)
        self._place_children()
        # Painted by update_snapshot()/set_trend(); initialising them here keeps
        # the card usable before the first snapshot arrives.
        self._trend = ()
        self._render_signature = None

    def _get_hover_progress(self) -> float:
        return self._hover_progress

    def _set_hover_progress(self, value: float) -> None:
        self._hover_progress = max(0.0, min(1.0, float(value)))
        self.update()

    hoverProgress = Property(float, _get_hover_progress, _set_hover_progress)

    def _animate_hover(self, on: bool) -> None:
        anim = getattr(self, "_hover_anim", None)
        if anim is None:
            anim = QPropertyAnimation(self, b"hoverProgress", self)
            anim.setDuration(150)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            self._hover_anim = anim
        anim.stop()
        anim.setStartValue(self._hover_progress)
        anim.setEndValue(1.0 if on else 0.0)
        anim.start()

    def _on_editing(self, editing: bool) -> None:
        self.manual_editing_changed.emit(self.device.id, bool(editing))

    def _source_menu(self, pos) -> None:
        menu = QMenu(self)
        pick = menu.addAction("选择来源列…")
        pick.triggered.connect(lambda: self.source_pick_requested.emit(self.device.id))
        unbind = menu.addAction("解除来源绑定")
        unbind.triggered.connect(lambda: self.unbind_requested.emit(self.device.id))
        menu.exec(self.source_btn.mapToGlobal(pos))

    def _place_children(self):
        w = self.width()
        if self.is_grid:
            self.gas_button.setGeometry(28, 4, 64, 26)
            self.settings_btn.setGeometry(w - 74, 8, 22, 22)
            self.source_btn.setGeometry(w - 50, 8, 22, 22)
            self.drag_handle.setGeometry(w - 24, 8, 16, 18)
            self.setpoint_box.setGeometry(58, 28, 70, 24)
        else:
            self.gas_button.setGeometry(28, 6, 64, 26)
            self.settings_btn.setGeometry(w - 74, 8, 22, 22)
            self.source_btn.setGeometry(w - 50, 8, 22, 22)
            self.drag_handle.setGeometry(w - 24, 8, 16, 18)
            self.setpoint_box.setGeometry(132, 52, 72, 24)

    def resizeEvent(self, event):  # noqa: N802
        self._place_children()

    def sizeHint(self):  # noqa: N802
        return QSize(599 if not self.is_grid else 223, 165 if self.is_grid else 116)

    def _populate_gas_menu(self):
        if self._gas_menu.actions():
            return
        from ..gases import gas_names
        names = gas_names()
        current = self.device.gas or ""
        if current and current not in names:
            names.insert(0, current)
        for gas in names:
            action = self._gas_menu.addAction(gas)
            action.setCheckable(True)
            action.setChecked(gas == current)
            action.triggered.connect(
                lambda _=False, g=gas: self.gas_change_requested.emit(self.device.id, g))

    def _paint_grid(self, p: QPainter) -> None:
        w = self.width()
        f = QFont(self.font())
        try:
            from .icons import role_icon
            pm = role_icon(str(self.device.role or "unknown").lower(), self.color, 16).pixmap(16, 16)
            p.drawPixmap(8, 10, pm)
        except Exception:
            pass
        f.setPixelSize(9)
        p.setFont(f)
        p.setPen(QColor("#667085"))
        p.drawText(10, 42, "设定")
        p.setPen(QColor("#98A2B3"))
        p.drawText(100, 22, f"Unit {self.device.unit_id}")
        # full-scale arc
        cx, cy, radius = 98, 124, 64
        arc = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#EEF2F7"), 11, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(arc, 0, 180 * 16)
        full = float(self.device.full_scale or 0)
        frac = 0.0
        if full > 0 and self._actual_value is not None:
            frac = max(0.0, min(1.0, abs(float(self._actual_value)) / full))
        if frac > 0:
            # Segmented ramp: the low end is pale, the high end is the device
            # identity colour, matching the old gauge's direction cue.
            base = QColor(self.color)
            steps = 14
            for i in range(steps):
                a0 = i / steps * frac
                a1 = min(frac, (i + 1) / steps * frac)
                c = QColor(base).lighter(165 - int(i / max(1, steps - 1) * 45))
                p.setPen(QPen(c, 11, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(arc, int(180 * 16 * (1.0 - a1)),
                          max(1, int(180 * 16 * (a1 - a0))))
            angle = math.radians(180.0 * (1.0 - frac))
            p.setPen(QPen(QColor("#475467"), 2.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(angle) * (radius - 12),
                                                cy - math.sin(angle) * (radius - 12)))
            p.setPen(Qt.NoPen); p.setBrush(QColor("#475467"))
            p.drawEllipse(QPointF(cx, cy), 3.2, 3.2)
        p.setPen(QColor(self.color))
        f.setPixelSize(22); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(20, 92, 156, 30), Qt.AlignHCenter | Qt.AlignVCenter,
                   self.actual_text)
        p.setPen(QColor("#667085")); f.setPixelSize(10); f.setBold(False); p.setFont(f)
        p.drawText(QRectF(20, 122, 156, 16), Qt.AlignHCenter, self.unit_text)
        # mini full-scale dial
        mx, my, mr = w - 38, 100, 22
        mar = QRectF(mx - mr, my - mr, mr * 2, mr * 2)
        p.setPen(QPen(QColor("#EEF2F7"), 4)); p.drawArc(mar, 0, 180 * 16)
        if frac > 0:
            p.setPen(QPen(QColor(self.color), 4))
            p.drawArc(mar, int(180 * 16 * (1.0 - frac)), int(180 * 16 * frac))
        angle = math.radians(180.0 * (1.0 - frac))
        p.setPen(QPen(QColor("#667085"), 1.4))
        p.drawLine(QPointF(mx, my), QPointF(mx + math.cos(angle) * (mr - 5), my - math.sin(angle) * (mr - 5)))
        p.setPen(QColor("#98A2B3")); f.setPixelSize(8); p.setFont(f)
        p.drawText(QRectF(mx - 30, my + 26, 60, 12), Qt.AlignHCenter,
                   f"{full:g} {self.device.unit}" if full else "—")
        # bottom metrics
        p.setPen(QColor("#667085")); f.setPixelSize(8.5); p.setFont(f)
        p.drawText(8, 158, f"温度 {self.temp_text}")
        p.drawText(74, 158, f"压力 {self.pressure_text}")
        p.drawText(140, 158, f"流速 {self.velocity_text}")
        if self._alarms:
            p.fillRect(6, 146, w - 12, 12, QColor("#FEF3E2"))
            p.setPen(QColor("#B54708"))
            p.drawText(9, 155, " · ".join(self._alarms)[:40])

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.fillPath(path, QColor("#FFFFFF"))
        border = QColor("#E9EEF4")
        if self._hover_progress > 0:
            border = QColor("#84ADFF")
            border.setAlphaF(0.55 + 0.45 * self._hover_progress)
        p.setPen(QPen(border, 1 + 0.6 * self._hover_progress))
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        p.fillRect(rect.left(), rect.top(), 4, rect.height(), QColor(self.color))
        p.restore()

        if self.is_grid:
            self._paint_grid(p)
            p.end()
            return

        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor("#98A2B3"))
        try:
            from .icons import role_icon
            pm = role_icon(str(self.device.role or "unknown").lower(), self.color, 16).pixmap(16, 16)
            p.drawPixmap(9, 12, pm)
        except Exception:
            pass
        p.drawText(100, 25, f"Unit {self.device.unit_id} · {self.port_label}")
        p.drawText(12, 52, "实际流量")
        p.drawText(112, 52, "设定流量")
        p.setPen(QColor("#B0BAC9"))
        p.drawText(220, 82, "等待数据")
        p.setPen(QColor(self.color))
        f.setPixelSize(22); f.setBold(True); p.setFont(f)
        p.drawText(10, 82, self.actual_text)
        p.setPen(QColor("#667085")); f.setPixelSize(11); f.setBold(False); p.setFont(f)
        p.drawText(58, 82, self.unit_text)
        tone_bg = {"ok": "#ECFDF3", "warn": "#FEF3E2", "error": "#FEECEC",
                   "connecting": "#EFF4FF", "muted": "#F2F4F7"}.get(self._tone, "#F2F4F7")
        tone_fg = {"ok": "#067647", "warn": "#B54708", "error": "#C0322F",
                   "connecting": "#1D4ED8", "muted": "#475467"}.get(self._tone, "#475467")
        if self._tone != "ok":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(tone_bg))
            p.drawRoundedRect(470, 11, 56, 18, 7, 7)
        p.setPen(QColor("#475467")); f.setPixelSize(9); p.setFont(f)
        if self._tone != "ok":
            p.setPen(QColor(tone_fg))
            p.drawText(478, 24, self.status_text)
        # secondary metrics
        p.setPen(QColor("#667085"))
        f.setPixelSize(9); f.setBold(False); p.setFont(f)
        p.drawText(300, 82, f"温度 {self.temp_text}")
        p.drawText(370, 82, f"压力 {self.pressure_text}")
        p.drawText(440, 82, f"流速 {self.velocity_text}")
        # Tiny trend.  Built from at most two points per pixel:
        # the strip is 160 px wide, so a 600-point history used to
        # build 600 invisible segments every frame.
        points = getattr(self, "_trend", ()) or ()
        vals = [getattr(pt, "actual", None) for pt in points]
        vals = [v for v in vals if v is not None]
        budget = 2 * 160
        if len(vals) > budget:
            stride = (len(vals) + budget - 1) // budget
            vals = vals[::stride] + [vals[-1]]
        if len(vals) > 1:
            lo, hi = min(vals), max(vals)
            span = (hi - lo) or 1.0
            path2 = QPainterPath()
            for i, v in enumerate(vals):
                x = 300 + (i / (len(vals) - 1)) * 160
                y = 94 - ((v - lo) / span) * 28
                path2.moveTo(x, y) if i == 0 else path2.lineTo(x, y)
            p.setPen(QPen(QColor(self.color), 1.4))
            p.drawPath(path2)
        if self._alarms:
            p.fillRect(8, 100, self.width() - 16, 14, QColor("#FEF3E2"))
            p.setPen(QColor("#B54708")); f.setPixelSize(8.5); p.setFont(f)
            p.drawText(12, 111, " · ".join(self._alarms)[:90])
        p.end()

    def update_snapshot(self, snap=None, target=None, supply_warning=None):
        from .view_state import build_device_view_state

        state = build_device_view_state(
            self.device, snap, target, supply_warning, 2.0)
        self._state = state
        previous = getattr(self, "_render_signature", None)
        self.status_text = state.status_text or self.status_text
        self.actual_text = "—" if state.actual is None else f"{state.actual:.3f}"
        self._actual_value = state.actual
        self.unit_text = self.device.unit or self.unit_text
        self.temp_text = "—" if state.temperature is None else f"{state.temperature:.1f} °C"
        self.pressure_text = "—" if state.pressure is None else f"{state.pressure:.1f} kPa"
        self.velocity_text = "—" if state.velocity is None else f"{state.velocity:.2f} m/s"
        self._tone = state.status_tone
        self._alarms = tuple(state.alarms) + ((state.warning_text,) if state.warning_text else ())
        self.setpoint_box.set_value(state.setpoint, self.device.decimals)
        # A steady loop returns the same numbers every poll; repainting an
        # unchanged card is pure waste, so compare what the painter reads.
        signature = (self.actual_text, self.temp_text, self.pressure_text,
                     self.velocity_text, self.status_text, self._tone,
                     self._alarms, self.unit_text, len(self._trend or ()))
        if signature != previous:
            self._render_signature = signature
            self.update()

    def set_mapping(self, mapping=None):
        self.mapping = mapping
        self._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""

    def _display_factor(self):
        return 1.0

    def set_trend(self, points=None):
        """Attach the history and repaint only when a new sample arrived.

        update_snapshot() cannot see this: its signature only counts the
        points, so a steady flow kept the sparkline frozen while the samples
        behind it kept moving.  The newest timestamp is the right trigger.
        """
        self._trend = points
        newest = points[-1].t if points else None
        if newest != getattr(self, "_trend_newest", None):
            self._trend_newest = newest
            self.update()

    def enterEvent(self, event):  # noqa: N802
        self._hover = True
        self._animate_hover(True)

    def leaveEvent(self, event):  # noqa: N802
        self._hover = False
        self._animate_hover(False)

    def set_unit(self, unit):
        self.unit_text = str(unit or self.unit_text); self.update()

    def set_connecting(self, *_):
        self.status_text = "正在连接"; self.update()

    def set_manual_enabled(self, enabled):
        self.setpoint_box.set_enabled(bool(enabled))

    def set_source_pick(self, *_):
        # Kept as a no-op on purpose: the window toggles this around the
        # source-column popup, and the paint-first card needs no highlight.
        pass

    def set_grid_height(self, height):
        self.setFixedHeight(int(height))

    def set_ui_scale(self, *_):
        # The board owns the geometry now (it scales the tile itself), so the
        # card does not scale its own painting any more.  Kept because tools
        # and the board still call it; deleting it would only break callers.
        pass

    def set_drag_active(self, active):
        self._drag_active = bool(active)
        self.update()
