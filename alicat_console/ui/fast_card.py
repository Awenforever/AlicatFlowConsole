"""Compact paint-first DeviceCard prototype.

This is intentionally isolated from MainWindow while the rewrite is validated
against the tracked goldens.  It keeps the public signal names the window uses.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..models import DeviceConfig
from .theme import device_color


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
                 port_label: str = "", view_mode: str = "list", parent=None):
        super().__init__(parent)
        self.device = device
        self.port_label = port_label or device.port_id or "未配置串口"
        self.color = device_color(index)
        self.view_mode = view_mode
        self.is_grid = view_mode == "grid"
        self.actual_text = "--"
        self.setpoint_text = "0.000"
        self.unit_text = device.unit or "sccm"
        self.status_text = "离线"
        self._waiting = True
        self.setObjectName("deviceCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMinimumHeight(116)
        self.setMaximumHeight(116 if not self.is_grid else 165)

    def sizeHint(self):  # noqa: N802
        from PySide6.QtCore import QSize
        return QSize(599, 116 if not self.is_grid else 165)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 10, 10)
        p.fillPath(path, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E9EEF4"), 1))
        p.drawPath(path)
        # left identity rail
        rail = QPainterPath()
        rail.addRoundedRect(r.adjusted(0, 0, 0, 0), 10, 10)
        p.setClipPath(rail)
        p.fillRect(r.left(), r.top(), 4, r.height(), QColor(self.color))
        p.setClipping(False)

        # top row
        y = 16
        role = str(self.device.role or "unknown").lower()
        glyph = {"fuel": "◈", "diluent": "◇", "coflow": "○"}.get(role, "◌")
        p.setPen(QColor(self.color))
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(12, y + 15, glyph)
        f.setPixelSize(17)
        p.setFont(f)
        p.setPen(QColor("#182235"))
        p.drawText(32, y + 16, self.device.gas or "气体")
        p.setPen(QColor("#98A2B3"))
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(84, y + 14, f"Unit {self.device.unit_id} · {self.port_label}")

        # status chip
        badge = self.status_text
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F2F4F7"))
        p.drawRoundedRect(470, 11, 56, 18, 7, 7)
        p.setPen(QColor("#475467"))
        f.setPixelSize(9)
        p.setFont(f)
        p.drawText(478, 24, badge)

        # actions approximated by quiet glyphs
        p.setPen(QColor("#667085"))
        p.setFont(f)
        p.drawText(540, 24, "⚙  ☰  ⠿")

        # body labels
        p.setPen(QColor("#667085"))
        f.setPixelSize(9)
        p.setFont(f)
        p.drawText(12, 52, "实际流量")
        p.drawText(70, 52, "设定流量")
        p.setPen(QColor("#B0BAC9"))
        p.drawText(340, 82, "等待数据")

        # actual / setpoint
        p.setPen(QColor(self.color))
        f.setPixelSize(22)
        f.setBold(True)
        p.setFont(f)
        p.drawText(10, 82, self.actual_text)
        p.setPen(QColor("#667085"))
        f.setPixelSize(11)
        f.setBold(False)
        p.setFont(f)
        p.drawText(58, 82, self.unit_text)
        p.setPen(QColor("#182235"))
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(145, 82, self.setpoint_text)
        p.end()

    # API surface used by MainWindow; filled in when integration starts.
    def update_snapshot(self, state=None, snap=None) -> None:
        if state is not None:
            self.status_text = getattr(state, "status_text", None) or self.status_text
        self.update()

    def set_mapping(self, mapping=None) -> None:
        self.mapping = mapping
        self.update()

    def set_trend(self, points=None) -> None:
        self._trend = points
        self.update()

    def set_unit(self, unit: str) -> None:
        self.unit_text = str(unit or self.unit_text)
        self.update()

    def set_connecting(self, *_args) -> None:
        self.status_text = "正在连接"
        self.update()

    def set_manual_enabled(self, *_args) -> None:
        pass

    def set_source_pick(self, *_args) -> None:
        pass

    def set_grid_height(self, *_args) -> None:
        pass

    def set_ui_scale(self, *_args) -> None:
        pass

    def set_drag_active(self, *_args) -> None:
        pass
