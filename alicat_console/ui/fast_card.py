"""Compact paint-first DeviceCard prototype (list mode first)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QMenu, QSizePolicy,
                               QToolButton, QWidget)

from ..models import DeviceConfig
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
        self.input.editingFinished.connect(lambda: self.editing_changed.emit(False))
        self.setFixedSize(72, 24)

    def resizeEvent(self, event):  # noqa: N802
        self.input.setGeometry(0, 1, self.width(), 22)

    def _submit(self):
        self.submitted.emit(self.input.text())

    def set_value(self, value, decimals=3):
        if value is None:
            self.input.setText("—")
        else:
            self.input.setText(f"{float(value):.{max(0, int(decimals))}f}")

    def set_tone(self, tone: str):
        color = {"warn": "#B54708", "error": "#C0322F"}.get(tone, "#182235")
        self.input.setStyleSheet(
            f"QLineEdit#setpointInput {{ border:none; background:transparent;"
            f" color:{color}; font-size:15px; font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace; }")

    def set_enabled(self, enabled: bool):
        self.input.setEnabled(enabled)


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
        self.setpoint_text = "0.000"
        self.unit_text = device.unit or "sccm"
        self.status_text = "离线"
        self._state = None
        self._declared_unit = ""
        self._applied_scale = 1.0
        self.setObjectName("deviceCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        self.setFixedHeight(116)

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

        self.settings_btn = QToolButton(self)
        self.settings_btn.setText("⚙")
        self.settings_btn.setAutoRaise(True)
        self.settings_btn.clicked.connect(
            lambda: self.configure_requested.emit(self.device.id))
        self.source_btn = QToolButton(self)
        self.source_btn.setText("☰")
        self.source_btn.setAutoRaise(True)
        self.source_btn.clicked.connect(
            lambda: self.source_pick_requested.emit(self.device.id))
        self.drag_handle = QWidget(self)
        self.drag_handle.setFixedSize(16, 18)
        self.setpoint_box = FastSetpoint(self)
        self.setpoint_box.submitted.connect(
            lambda text: self.manual_setpoint_requested.emit(self.device.id, text))
        self.setpoint_box.set_tone("ok")
        self._place_children()

    def _place_children(self):
        w = self.width()
        self.gas_button.setGeometry(28, 6, 64, 26)
        self.settings_btn.setGeometry(w - 74, 8, 22, 22)
        self.source_btn.setGeometry(w - 50, 8, 22, 22)
        self.drag_handle.setGeometry(w - 24, 8, 16, 18)
        self.setpoint_box.setGeometry(132, 52, 72, 24)

    def resizeEvent(self, event):  # noqa: N802
        self._place_children()

    def sizeHint(self):  # noqa: N802
        return QSize(599, 116)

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

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.fillPath(path, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E9EEF4"), 1))
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        p.fillRect(rect.left(), rect.top(), 4, rect.height(), QColor(self.color))
        p.restore()

        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor("#98A2B3"))
        p.drawText(100, 25, f"Unit {self.device.unit_id} · {self.port_label}")
        p.drawText(12, 52, "实际流量")
        p.drawText(112, 52, "设定流量")
        p.setPen(QColor("#B0BAC9"))
        p.drawText(340, 82, "等待数据")
        p.setPen(QColor(self.color))
        f.setPixelSize(22); f.setBold(True); p.setFont(f)
        p.drawText(10, 82, self.actual_text)
        p.setPen(QColor("#667085")); f.setPixelSize(11); f.setBold(False); p.setFont(f)
        p.drawText(58, 82, self.unit_text)
        p.setPen(QColor("#475467"))
        p.drawRoundedRect(470, 11, 56, 18, 7, 7)
        p.setPen(QColor("#475467")); f.setPixelSize(9); p.setFont(f)
        p.drawText(478, 24, self.status_text)
        p.end()

    def update_snapshot(self, snap=None, target=None, supply_warning=None):
        from .view_state import build_device_view_state

        state = build_device_view_state(
            self.device, snap, target, supply_warning, 2.0)
        self._state = state
        self.status_text = state.status_text or self.status_text
        self.actual_text = "—" if state.actual is None else f"{state.actual:.3f}"
        self.unit_text = self.device.unit or self.unit_text
        self.setpoint_box.set_value(state.setpoint, self.device.decimals)
        self.update()

    def set_mapping(self, mapping=None):
        self.mapping = mapping
        self._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""

    def _display_factor(self):
        return 1.0

    def set_trend(self, points=None):
        self._trend = points

    def set_unit(self, unit):
        self.unit_text = str(unit or self.unit_text); self.update()

    def set_connecting(self, *_):
        self.status_text = "正在连接"; self.update()

    def set_manual_enabled(self, enabled):
        self.setpoint_box.set_enabled(bool(enabled))

    def set_source_pick(self, *_):
        pass

    def set_grid_height(self, *_):
        pass

    def set_ui_scale(self, *_):
        pass

    def set_drag_active(self, *_):
        pass
