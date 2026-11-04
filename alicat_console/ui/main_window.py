"""Main window: modern glass-like UI, dynamic Excel-to-device mapping."""
from __future__ import annotations

import html
import math
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEasingCurve, QMimeData, QPoint, QPointF, QPropertyAnimation,
    QParallelAnimationGroup, QRectF, QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QCursor, QAction, QColor, QDrag, QFont, QIcon, QKeySequence, QPainter,
    QPalette, QPen, QPixmap, QPolygonF, QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
    QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QTextEdit,
    QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from ..config import load_config, save_config
from ..excel_loader import ExcelLoadError, load_workbook_data
from ..models import (
    ApplyResult, AppConfig, Condition, ConnectionResult, DeviceConfig,
    DeviceSnapshot, MappingConfig, ShutResult, WorkbookData,
)
from ..protocol import gas_matches, round_to_decimals
from ..session import SessionLogger
from ..supply import SupplyMonitor, SupplyWarning
from ..worker import EngineWorker
from .dialogs import (
    DeviceConfigDialog, DeviceScanDialog, DiagnosticsDialog, SettingsDialog,
)
from .trend import TrendStrip
from .theme import (
    GLASS_STYLE, POPUP_STYLE, card_style, device_color, dim_color,
    mix_with_white, rgba, tint,
)

STATE_TEXT = {
    "disconnected": "未连接",
    "connecting": "连接中",
    "ready": "就绪",
    "degraded": "降级",
    "applying": "应用中",
    "shutting": "归零中",
    "shut": "已归零",
    "fault": "故障",
    "scanning": "扫描中",
}

SOURCE_COL = 4


def _fmt(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def _velocity_mps(volumetric: float | None, unit: str,
                  pipe_diameter_mm: float) -> float | None:
    """Standard volumetric flow / pipe area, in m/s.

    SCCM/SLPM etc. are converted as standard volumetric flow.  This is a
    *standard* velocity estimate; actual local velocity depends on P/T and the
    meter's reference conditions, so the UI labels it as v_std.
    """
    if volumetric is None or pipe_diameter_mm <= 0:
        return None
    factors = {
        "SCCM": 1e-6 / 60.0,   # cm3/min -> m3/s
        "CCM": 1e-6 / 60.0,
        "SLPM": 1e-3 / 60.0,   # L/min -> m3/s
        "LPM": 1e-3 / 60.0,
        "CMM": 1.0 / 60.0,     # m3/min -> m3/s
    }
    factor = factors.get((unit or "").strip().upper())
    if factor is None:
        return None
    radius_m = pipe_diameter_mm / 2000.0
    area = math.pi * radius_m * radius_m
    if area <= 0:
        return None
    return abs(volumetric) * factor / area


class DragHandle(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("按住拖动调整设备卡片顺序")
        self.setMouseTracking(True)
        self.setFixedSize(18, 18)
        self.setAttribute(Qt.WA_Hover, True)
        self._hover = False

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#667085" if self._hover else "#98A2B3"))
        for row in range(3):
            for col in range(2):
                painter.drawEllipse(5 + col * 5, 4 + row * 4, 2, 2)
        painter.end()


class ViewToggleButton(QToolButton):
    """Single icon button that flips list/grid; icon shows the next view."""

    toggled = Signal()

    def __init__(self, mode: str = "list", parent=None):
        super().__init__(parent)
        self._mode = mode
        self.setFixedSize(30, 26)
        self.setAutoRaise(True)
        self.setIconSize(QSize(18, 18))
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self.toggled.emit)
        self.set_mode(mode)

    def set_mode(self, mode: str) -> None:
        self._mode = "grid" if mode == "grid" else "list"
        pix = QPixmap(18, 18)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#475467"))
        if self._mode == "list":
            # Current view is a list.
            for r in range(3):
                p.drawRoundedRect(QRectF(1, 2 + r * 5, 16, 2.5), 1.2, 1.2)
        else:
            # Current view is a grid.
            for r in range(2):
                for c in range(2):
                    p.drawRoundedRect(QRectF(1 + c * 8, 1 + r * 8, 6, 6), 1.5, 1.5)
        p.end()
        self.setIcon(QIcon(pix))
        self.setToolTip(
            "当前列表视图，点击切换为网格"
            if self._mode == "list" else "当前网格视图，点击切换为列表"
        )

    @property
    def mode(self) -> str:
        return self._mode


class CardBoard(QWidget):
    """List stack or 2-column grid, both drag-reorderable."""

    order_changed = Signal(list)

    def __init__(self, mode: str = "list", parent=None):
        super().__init__(parent)
        self.mode = mode if mode in ("list", "grid") else "list"
        self.cards: dict[str, DeviceCard] = {}
        self._order: list[str] = []
        self._drag_id: str | None = None
        self._press_pos = QPoint()
        self._drag_original_order: list[str] = []
        self._drag_active_id: str | None = None
        self._drag_effect = None
        self._anim_group: QParallelAnimationGroup | None = None
        self._relayouting = False
        self._drag_timer = QTimer(self)
        self._drag_timer.setInterval(30)
        self._drag_timer.timeout.connect(self._drag_tick)
        if self.mode == "grid":
            self._layout = QGridLayout(self)
            self._layout.setContentsMargins(0, 0, 0, 0)
            self._layout.setSpacing(8)
            self._layout.setAlignment(Qt.AlignTop)
        else:
            self._layout = QVBoxLayout(self)
            self._layout.setContentsMargins(0, 0, 0, 0)
            self._layout.setSpacing(8)
            self._layout.addStretch(1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def add_card(self, card: "DeviceCard") -> None:
        self.cards[card.device.id] = card
        self._order.append(card.device.id)
        card.drag_handle.installEventFilter(self)
        card.installEventFilter(self)
        if self.mode == "grid":
            self._layout.addWidget(card, 0, 0)
        else:
            self._layout.insertWidget(max(0, self._layout.count() - 1), card)

    def clear_cards(self) -> None:
        for card in list(self.cards.values()):
            self._layout.removeWidget(card)
            card.deleteLater()
        self.cards.clear()
        self._order.clear()

    def set_order(self, order: list[str]) -> None:
        clean = [d for d in order if d in self.cards]
        clean.extend(d for d in self.cards if d not in clean)
        self._order = clean
        self._apply_order()

    def _apply_order(self, animate: bool = False) -> None:
        if self._relayouting:
            return
        self._relayouting = True
        try:
            self._apply_order_inner(animate)
        finally:
            self._relayouting = False

    def _apply_order_inner(self, animate: bool) -> None:
        self._stop_animation()
        old_geometry = {
            device_id: card.geometry() for device_id, card in self.cards.items()
        }
        for card in self.cards.values():
            self._layout.removeWidget(card)
        if self.mode == "grid":
            for i, device_id in enumerate(self._order):
                self._layout.addWidget(self.cards[device_id], i // 2, i % 2)
        else:
            for i, device_id in enumerate(self._order):
                self._layout.insertWidget(i, self.cards[device_id])
        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()
        if animate and len(self.cards) > 1:
            QApplication.processEvents()
            target = {
                device_id: card.geometry() for device_id, card in self.cards.items()
            }
            self._animate_cards(old_geometry, target)

    def _animate_cards(self, old: dict, target: dict) -> None:
        self._layout.setEnabled(False)
        group = QParallelAnimationGroup(self)
        for device_id, card in self.cards.items():
            if device_id not in old or device_id not in target:
                continue
            card.setGeometry(old[device_id])
            animation = QPropertyAnimation(card, b"geometry", group)
            animation.setDuration(145)
            animation.setEasingCurve(QEasingCurve.OutCubic)
            animation.setStartValue(old[device_id])
            animation.setEndValue(target[device_id])
            group.addAnimation(animation)
        group.finished.connect(self._finish_animation)
        self._anim_group = group
        group.start()

    def _finish_animation(self) -> None:
        self._anim_group = None
        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()

    def _stop_animation(self) -> None:
        if self._anim_group is not None:
            self._anim_group.stop()
            self._anim_group.deleteLater()
            self._anim_group = None
        self._layout.setEnabled(True)

    def _target_index(self, device_id: str, x: int, y: int) -> int:
        rest = [d for d in self._order if d != device_id]
        if not rest:
            return 0
        if self.mode == "list":
            slot_h = max(self.cards[d].height() for d in rest) + 8
            index = int((y + 4) // slot_h)
            return max(0, min(len(rest), index))
        slot_w = max(self.cards[d].width() for d in rest) + 8
        slot_h = max(self.cards[d].height() for d in rest) + 8
        col = 0 if x < slot_w else 1
        row = max(0, int((y + 4) // slot_h))
        return max(0, min(len(rest), row * 2 + col))

    def _drag_tick(self) -> None:
        device_id = self._drag_active_id
        if not device_id or device_id not in self.cards:
            return
        pos = self.mapFromGlobal(QCursor.pos())
        if not self.rect().contains(pos):
            return
        target = self._target_index(device_id, pos.x(), pos.y())
        current = self._order.index(device_id)
        if target == current:
            return
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._apply_order(animate=True)

    def eventFilter(self, obj, event) -> bool:
        if not isinstance(obj, (DragHandle, DeviceCard)):
            return super().eventFilter(obj, event)
        if event.type() == event.Type.MouseButtonPress and event.button() == Qt.LeftButton:
            card = obj.parent() if isinstance(obj, DragHandle) else obj
            if isinstance(card, DeviceCard):
                self._drag_id = card.device.id
                self._press_pos = event.globalPosition().toPoint()
        elif event.type() == event.Type.MouseMove and self._drag_id:
            if (event.globalPosition().toPoint() - self._press_pos).manhattanLength() >= 8:
                device_id = self._drag_id
                self._drag_id = None
                self._start_drag(device_id)
        elif event.type() == event.Type.MouseButtonRelease:
            self._drag_id = None
        return super().eventFilter(obj, event)

    def _start_drag(self, device_id: str) -> None:
        card = self.cards.get(device_id)
        if not card:
            return
        mime = QMimeData()
        mime.setData("application/x-alicat-device", device_id.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        pixmap = card.grab()
        if not pixmap.isNull():
            drag.setPixmap(pixmap.scaledToWidth(
                min(420, max(220, pixmap.width())), Qt.SmoothTransformation
            ))
            drag.setHotSpot(QPoint(24, 18))
        self._drag_original_order = list(self._order)
        self._drag_active_id = device_id
        effect = QGraphicsOpacityEffect(card)
        effect.setOpacity(0.0)
        card.setGraphicsEffect(effect)
        self._drag_effect = effect
        self._drag_timer.start()
        try:
            drag.exec(Qt.MoveAction)
        finally:
            self._drag_timer.stop()
            self._drag_active_id = None
            if self._drag_effect is not None:
                card.setGraphicsEffect(None)
                self._drag_effect.deleteLater()
                self._drag_effect = None
            pos = self.mapFromGlobal(QCursor.pos())
            if self.rect().contains(pos):
                self._drop_at(device_id, pos.x(), pos.y())
            elif self._drag_original_order:
                self._order = list(self._drag_original_order)
                self._apply_order(animate=True)
            if self._order != self._drag_original_order:
                self.order_changed.emit(list(self._order))

    def _drop_at(self, device_id: str, x: int, y: int) -> None:
        target = self._target_index(device_id, x, y)
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._apply_order(animate=True)


class DeviceCellDelegate(QStyledItemDelegate):
    """Draws a narrow color edge in each device column, matching the cards."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.device_colors: dict[int, str] = {}

    def paint(self, painter: QPainter, option, index) -> None:
        super().paint(painter, option, index)
        color = self.device_colors.get(index.column())
        if not color:
            return
        painter.save()
        painter.fillRect(option.rect.left(), option.rect.top(), 4,
                         option.rect.height(), QColor(color))
        painter.restore()


class DeviceHeaderView(QHeaderView):
    """Paints device columns as solid color blocks matching their cards."""

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.device_colors: dict[int, str] = {}
        self.pick_mode = False
        self.pick_columns: set[int] = set()
        self.pick_color = "#2F6FED"
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setDefaultAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)

    def set_pick_mode(self, active: bool, columns: set[int] | None = None,
                      color: str | None = None) -> None:
        self.pick_mode = active
        self.pick_columns = set(columns or ())
        if color:
            self.pick_color = color
        self.viewport().update()

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        color = self.device_colors.get(logical_index)
        if not color:
            super().paintSection(painter, rect, logical_index)
            if self.pick_mode and logical_index in self.pick_columns:
                painter.save()
                painter.fillRect(rect.left(), rect.bottom() - 3, rect.width(), 3,
                                 QColor(self.pick_color))
                painter.restore()
            return
        painter.save()
        painter.fillRect(rect, tint(color, 0.88))
        painter.fillRect(rect.left(), rect.top(), 4, rect.height(), QColor(color))
        painter.setPen(QColor("#1D2939"))
        painter.setFont(self.font())
        text = self.model().headerData(
            logical_index, Qt.Horizontal, Qt.DisplayRole
        ) if self.model() else ""
        painter.drawText(
            rect.adjusted(7, 4, -5, -4),
            Qt.AlignCenter | Qt.TextWordWrap,
            str(text or ""),
        )
        if self.pick_mode and logical_index in self.pick_columns:
            painter.fillRect(rect.left(), rect.bottom() - 3, rect.width(), 3,
                             QColor(self.pick_color))
        painter.restore()


def _flow_visual(actual: float | None, setpoint: float | None,
                 full_scale: float, tolerance_pct: float,
                 device_color_hex: str) -> tuple[str, float, float, str, bool, bool]:
    """Return (colour, actual fraction, setpoint fraction, label, perfect, alarm).

    Perfect uses the device identity colour; the intermediate state uses a
    desaturated version of that same colour; red is reserved for alarm.
    """
    if actual is None or setpoint is None or full_scale <= 0:
        return "#98A2B3", 0.0, 0.0, "无数据", False, False
    af = max(0.0, min(1.0, actual / full_scale))
    sf = max(0.0, min(1.0, setpoint / full_scale))
    if abs(setpoint) < 1e-12:
        error_pct = abs(actual) / full_scale * 100.0
    else:
        error_pct = abs(actual - setpoint) / abs(setpoint) * 100.0
    if actual > full_scale:
        return "#B42318", af, sf, "超出满量程", False, True
    if error_pct <= tolerance_pct:
        return device_color_hex, af, sf, "完美", True, False
    if error_pct <= max(8.0, tolerance_pct * 2):
        return dim_color(device_color_hex), af, sf, "有偏差", False, False
    return "#B42318", af, sf, "告警", False, True


class FlowBar(QWidget):
    """Full-scale flow bar with a setpoint cursor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.actual: float | None = None
        self.setpoint: float | None = None
        self.full_scale = 0.0
        self.tolerance_pct = 2.0
        self.device_color = "#2F6FED"
        self.color = "#98A2B3"
        self.af = 0.0
        self.sf = 0.0
        self.status = "无数据"
        self.perfect = False
        self.alarm = False
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(10)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _tick(self) -> None:
        self._phase = (self._phase + 1) % 8
        self.update()

    def _sync_timer(self) -> None:
        if self.perfect:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def set_values(self, actual: float | None, setpoint: float | None,
                   full_scale: float, tolerance_pct: float,
                   device_color_hex: str) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale
        self.tolerance_pct = tolerance_pct
        self.device_color = device_color_hex
        self.color, self.af, self.sf, self.status, self.perfect, self.alarm = (
            _flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color_hex)
        )
        self.setToolTip(
            f"读数 {_fmt(actual)} / 设定 {_fmt(setpoint)} / 满量程 {full_scale:g}\n"
            f"{self.status}；容差 ±{tolerance_pct:g}%"
        )
        self._sync_timer()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        track = QRectF(0, (h - 4) / 2, self.width(), 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(185, 198, 216, 71))
        painter.drawRoundedRect(track, 2, 2)
        if self.af > 0:
            painter.setBrush(QColor(self.color))
            painter.drawRoundedRect(
                QRectF(0, (h - 4) / 2, self.width() * self.af, 4), 2, 2
            )
        if self.setpoint is not None and self.full_scale > 0:
            x = self.width() * self.sf
            painter.setPen(QPen(QColor("#475467"), 1))
            painter.drawLine(int(x), 1, int(x), h - 1)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawPolygon(QPolygonF([
                QPointF(x, 0), QPointF(x + 3, 3),
                QPointF(x, 6), QPointF(x - 3, 3),
            ]))
            if self.perfect:
                painter.setBrush(QColor(self.device_color))
                for i in range(4):
                    angle = self._phase * 0.6 + i * 1.6
                    px = x + math.cos(angle) * 7
                    py = h / 2 + math.sin(angle) * 5
                    painter.drawEllipse(QPointF(px, py), 1.2, 1.2)
        painter.end()


class FlowGauge(QWidget):
    """Half-circle automotive-style flow gauge, full-scale referenced."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.actual: float | None = None
        self.setpoint: float | None = None
        self.full_scale = 0.0
        self.tolerance_pct = 2.0
        self.unit = ""
        self.device_color = "#2F6FED"
        self.color = "#98A2B3"
        self.af = self.sf = 0.0
        self.status = "无数据"
        self.perfect = False
        self.alarm = False
        self.show_setpoint_text = True
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._tick)
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(180, 118)

    def _tick(self) -> None:
        self._phase = (self._phase + 1) % 8
        self.update()

    def _sync_timer(self) -> None:
        if self.perfect:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def set_values(self, actual: float | None, setpoint: float | None,
                   full_scale: float, tolerance_pct: float, unit: str,
                   device_color_hex: str) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale
        self.tolerance_pct = tolerance_pct
        self.unit = unit
        self.device_color = device_color_hex
        self.color, self.af, self.sf, self.status, self.perfect, self.alarm = (
            _flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color_hex)
        )
        self.setToolTip(
            f"读数 {_fmt(actual)} / 设定 {_fmt(setpoint)} / 满量程 {full_scale:g} {unit}\n"
            f"{self.status}；容差 ±{tolerance_pct:g}%"
        )
        self._sync_timer()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h * 0.79
        radius = min(w * 0.42, h * 0.64)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        painter.setPen(QPen(QColor(185, 198, 216, 89), 9,
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, 180 * 16, -180 * 16)
        if self.af > 0:
            painter.setPen(QPen(QColor(self.color), 9,
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect, 180 * 16, -int(self.af * 180 * 16))

        if self.setpoint is not None and self.full_scale > 0:
            angle = math.radians(180 - 180 * self.sf)
            p1 = (cx + (radius - 11) * math.cos(angle),
                  cy - (radius - 11) * math.sin(angle))
            p2 = (cx + (radius + 5) * math.cos(angle),
                  cy - (radius + 5) * math.sin(angle))
            painter.setPen(QPen(QColor("#475467"), 1))
            painter.drawLine(QPointF(*p1), QPointF(*p2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawPolygon(QPolygonF([
                QPointF(p2[0], p2[1] - 3.2), QPointF(p2[0] + 3.2, p2[1]),
                QPointF(p2[0], p2[1] + 3.2), QPointF(p2[0] - 3.2, p2[1]),
            ]))
            if self.perfect:
                painter.setBrush(QColor(self.device_color))
                for i in range(4):
                    phase = self._phase * 0.55 + i * 1.55
                    px = p2[0] + math.cos(phase) * 8
                    py = p2[1] + math.sin(phase) * 8
                    painter.drawEllipse(QPointF(px, py), 1.4, 1.4)

        font = QFont(self.font())
        font.setPointSizeF(7.0)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#98A2B3"))
        painter.drawText(QRectF(2, 1, 24, 12), Qt.AlignLeft | Qt.AlignVCenter, "0")
        painter.drawText(QRectF(w - 82, 1, 80, 12),
                         Qt.AlignRight | Qt.AlignVCenter, f"满量程 {self.full_scale:g}")

        font.setPointSizeF(21)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(self.color))
        actual_text = "—" if self.actual is None else _fmt(self.actual, 1)
        painter.drawText(QRectF(0, cy - 49, w, 32), Qt.AlignCenter, actual_text)

        font.setPointSizeF(8.5)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#667085"))
        painter.drawText(QRectF(0, cy - 16, w, 15), Qt.AlignCenter, self.unit)

        if self.show_setpoint_text:
            font.setPointSizeF(9)
            painter.setFont(font)
            painter.setPen(QColor("#344054"))
            sp = "—" if self.setpoint is None else _fmt(self.setpoint, 1)
            painter.drawText(QRectF(0, h - 17, w, 15), Qt.AlignCenter,
                             f"设定 {sp} {self.unit}")
        painter.end()


class SetpointInput(QLineEdit):
    """A setpoint line edit that tells the main window when it owns focus."""

    focus_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("setpointInput")
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setFixedHeight(22)
        self.setToolTip("输入设定值；Enter 或 ✓ 确认，Esc 取消")
        self.setStyleSheet(
            "QLineEdit#setpointInput {"
            " font-size:11px; font-family:'Cascadia Mono','Consolas',monospace;"
            " color:#101828; background:#FFFFFF;"
            " border:1px solid rgba(185,198,216,0.75); border-radius:6px;"
            " padding:2px 5px; }"
            "QLineEdit#setpointInput:focus {"
            " border:2px solid #2F6FED; background:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled {"
            " color:#98A2B3; background:rgba(248,250,252,0.7); }"
        )

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.focus_changed.emit(False)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class SetpointEditor(QWidget):
    """Editable setpoint with an explicit check affordance."""

    submitted = Signal(str)
    editing_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, unit: str, decimals: int = 4, compact: bool = False,
                 parent=None):
        super().__init__(parent)
        self.unit = unit
        self.decimals = max(0, min(8, int(decimals)))
        self._value: float | None = None
        self._compact = compact
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        self.caption = QLabel("设定")
        self.caption.setStyleSheet("font-size:9.5px; color:#667085;")
        self.input = SetpointInput(self)
        self.check = QToolButton(self)
        self.check.setText("")
        self.check.setObjectName("setpointCheck")
        self.check.setFixedSize(20, 20)
        self.check.setIcon(self._check_icon())
        self.check.setIconSize(QSize(12, 12))
        self.check.setCursor(Qt.PointingHandCursor)
        self.check.setFocusPolicy(Qt.NoFocus)
        self.check.setToolTip("确认手动设定（Enter）")
        self.check.setStyleSheet(
            "QToolButton#setpointCheck {"
            " border:1px solid rgba(47,111,237,0.30); border-radius:6px;"
            " background:rgba(239,248,255,0.9); color:#175CD3;"
            " font-size:13px; font-weight:700; padding:0; }"
            "QToolButton#setpointCheck:hover { background:#DCEBFF; }"
            "QToolButton#setpointCheck:disabled {"
            " color:#98A2B3; border-color:rgba(152,162,179,0.25);"
            " background:rgba(248,250,252,0.55); }"
        )
        row.addWidget(self.caption)
        row.addWidget(self.input, 1)
        row.addWidget(self.check)
        self.input.returnPressed.connect(self._submit)
        self.check.clicked.connect(self._submit)
        self.input.focus_changed.connect(self.editing_changed)
        self.input.cancelled.connect(self._cancel)
        self.set_compact(compact)
        self.set_value(None)

    @staticmethod
    def _check_icon() -> QIcon:
        pix = QPixmap(14, 14)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#175CD3"), 2.0, Qt.SolidLine,
                            Qt.RoundCap, Qt.RoundJoin))
        painter.drawPolyline(QPolygonF([
            QPointF(2.5, 7.2), QPointF(5.7, 10.4), QPointF(11.8, 3.8)
        ]))
        painter.end()
        return QIcon(pix)

    def set_compact(self, compact: bool) -> None:
        self._compact = compact
        self.caption.setVisible(not compact)
        self.input.setFixedWidth(57 if compact else 78)
        self.setFixedHeight(24 if compact else 30)

    def set_value(self, value: float | None, decimals: int | None = None) -> None:
        if decimals is not None:
            self.decimals = max(0, min(8, int(decimals)))
        self._value = value
        if not self.input.hasFocus():
            self.input.setText(
                "" if value is None else f"{value:.{self.decimals}f}"
            )
        self.input.setToolTip(
            f"输入设定值（{self.unit}）；精度 {self.decimals} 位；"
            "Enter 或 ✓ 确认，Esc 取消"
        )

    def set_enabled(self, enabled: bool) -> None:
        self.input.setEnabled(enabled)
        self.check.setEnabled(enabled)
        if not enabled:
            self.input.setToolTip("连接成功且非只读/空闲时才能手动设定")

    def _submit(self) -> None:
        text = self.input.text().strip()
        self.input.clearFocus()
        self.submitted.emit(text)

    def _cancel(self) -> None:
        self.input.setText(
            "" if self._value is None else f"{self._value:.{self.decimals}f}"
        )
        self.input.clearFocus()
        self.cancelled.emit()


class DeviceCard(QFrame):
    """List card or half-gauge grid card for one device."""

    configure_requested = Signal(str)
    gas_change_requested = Signal(str, str)
    source_change_requested = Signal(str, str, str)
    source_pick_requested = Signal(str)
    manual_setpoint_requested = Signal(str, str)
    manual_editing_changed = Signal(str, bool)

    def __init__(self, device: DeviceConfig, index: int,
                 port_label: str = "",
                 source_columns: list[tuple[str, str]] | None = None,
                 view_mode: str = "list",
                 tolerance_pct: float = 2.0,
                 parent=None):
        super().__init__(parent)
        self.device = device
        self.color = device_color(index)
        self.port_label = port_label or device.port_id or "未配置串口"
        self.source_columns = list(source_columns or [])
        self.view_mode = view_mode if view_mode in ("list", "grid") else "list"
        self.tolerance_pct = tolerance_pct
        self.is_grid = self.view_mode == "grid"
        self.mapping: MappingConfig | None = None
        self._accent = self.color
        self._editing = False
        self._warning_key = ""
        self.setObjectName("deviceCard")
        self.setStyleSheet(card_style(self.color))
        # Fixed heights prevent status text/warnings from making cards grow.
        self.setFixedHeight(198 if self.is_grid else 136)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 8, 13, 7)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(4 if self.is_grid else 7)
        self.gas_button = QToolButton(self)
        self.gas_button.setObjectName("gasButton")
        self.gas_button.setPopupMode(QToolButton.InstantPopup)
        self.gas_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.gas_button.setCursor(Qt.PointingHandCursor)
        self.gas_button.setAutoRaise(True)
        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setToolTip(
            "点击选择该设备的气体；菜单底部可打开设备与来源列设置"
        )
        self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            f" font-weight:700; font-size:{15 if self.is_grid else 16}px; color:#101828; padding:0 1px; }}"
            "QToolButton#gasButton::menu-indicator { width:10px; }"
        )
        self._build_gas_menu(device)
        identity_text = (
            f"· {device.unit_id} · {self.port_label}" if self.is_grid
            else f"· Unit {device.unit_id} · {self.port_label}"
        )
        self.identity = QLabel(identity_text)
        self.identity.setStyleSheet(
            "font-size:9px; color:#98A2B3;" if self.is_grid
            else "font-size:10px; color:#98A2B3;"
        )
        self.identity.setToolTip(
            f"Unit ID {device.unit_id}；串口 {self.port_label}（未填 COM 时自动匹配）；"
            f"满量程 {device.full_scale:g} {device.unit}；"
            f"设定精度 {device.decimals} 位；配置气体 {device.gas or '—'}"
            + (f"；备注 {device.notes}" if device.notes else "")
        )
        self.state = QLabel()
        self.state.setFixedSize(8, 8)
        self.state.setToolTip("离线")
        self.state.setStyleSheet("background:#98A2B3; border-radius:4px;")
        self.drag_handle = DragHandle(self)
        self.source_btn = QToolButton(self)
        self.source_btn.setCheckable(True)
        self.source_btn.setAutoRaise(True)
        self.source_btn.setFixedSize(16, 16)
        self.source_btn.setIconSize(QSize(14, 14))
        self.source_btn.setFocusPolicy(Qt.NoFocus)
        self.source_btn.setCursor(Qt.PointingHandCursor)
        self.source_btn.setToolTip("选择数据来源列：开启后点击左侧任意表头")
        self.source_btn.setStyleSheet(
            "QToolButton#sourceButton { border:none; background:transparent;"
            " border-radius:4px; padding:0; }"
            "QToolButton#sourceButton:hover { background:rgba(152,162,179,0.18); }"
            "QToolButton#sourceButton:pressed { background:rgba(47,111,237,0.20); }"
            "QToolButton#sourceButton:checked { background:rgba(47,111,237,0.20); }"
        )
        self.source_btn.setObjectName("sourceButton")
        self._set_source_icon()
        self.source_btn.clicked.connect(
            lambda: self.source_pick_requested.emit(self.device.id)
        )
        top.addWidget(self.drag_handle)
        top.addWidget(self.source_btn)
        top.addWidget(self.gas_button)
        top.addWidget(self.identity)
        top.addStretch(1)
        top.addWidget(self.state)
        layout.addLayout(top)

        self.setpoint_box = SetpointEditor(
            device.unit, device.decimals, compact=self.is_grid, parent=self
        )
        self.setpoint_box.submitted.connect(
            lambda text: self.manual_setpoint_requested.emit(self.device.id, text)
        )
        self.setpoint_box.editing_changed.connect(self._on_manual_focus)
        self.setpoint_box.cancelled.connect(self._cancel_manual_edit)

        self.flow_bar: FlowBar | None = None
        self.gauge: FlowGauge | None = None
        if self.is_grid:
            self.gauge = FlowGauge(self)
            self.gauge.show_setpoint_text = False
            layout.addWidget(self.gauge, 1)
        else:
            actual_row = QHBoxLayout()
            actual_row.setSpacing(5)
            actual_row.setAlignment(Qt.AlignVCenter)
            self.actual = QLabel("—")
            self.actual.setStyleSheet(
                f"font-size:26px; font-weight:600; color:{self.color};"
                "font-family:'Cascadia Mono','Consolas',monospace;"
            )
            self.actual.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
            self.unit = QLabel(device.unit)
            self.unit.setStyleSheet("font-size:10.5px; color:#667085;")
            self.unit.setAlignment(Qt.AlignVCenter)
            actual_row.addWidget(self.actual)
            actual_row.addWidget(self.unit)
            actual_row.addStretch(1)
            actual_row.addWidget(self.setpoint_box)
            layout.addLayout(actual_row)

            self.flow_bar = FlowBar(self)
            layout.addWidget(self.flow_bar)

        self.telemetry = QLabel("P —  ·  T —  ·  Qv —")
        self.telemetry.setStyleSheet("font-size:10px; color:#667085;")
        self.telemetry.setToolTip("P/T 单位以设备设置为准；Qv 为体积流量，不单独标单位。")
        if self.is_grid:
            self.telemetry.setAlignment(Qt.AlignCenter)
            self.telemetry.setWordWrap(True)
        layout.addWidget(self.telemetry)

        # Kept as data holders for diagnostics/tooltips, but deliberately not
        # placed in the card layout: the card must never grow on a warning.
        self.warning = QLabel("")
        self.warning.setVisible(False)
        self.notes = QLabel("")
        self.notes.setVisible(False)

        self.trend = TrendStrip(self.color, self)
        trend_row = QHBoxLayout()
        trend_row.setContentsMargins(0, 0, 0, 0)
        trend_row.setSpacing(3)
        trend_row.addWidget(self.trend, 1)
        if self.is_grid:
            trend_row.addWidget(self.setpoint_box, 0, Qt.AlignVCenter)
        layout.addLayout(trend_row)

    def set_trend(self, history) -> None:
        if not hasattr(self, "trend"):
            return
        flow = [entry[1] for entry in history]
        temperature = [entry[2] for entry in history]
        self.trend.set_series(flow, temperature)

    def _set_source_icon(self, active: bool = False) -> None:
        pix = QPixmap(16, 16)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.color if active else "#667085")
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for i in range(3):
            painter.drawRoundedRect(QRectF(2 + i * 5, 2, 3, 12), 1.2, 1.2)
        painter.end()
        self.source_btn.setIcon(QIcon(pix))

    def _on_manual_focus(self, active: bool) -> None:
        self._set_manual_editing(active)
        self.manual_editing_changed.emit(self.device.id, active)

    def _cancel_manual_edit(self) -> None:
        self._set_manual_editing(False)
        self.manual_editing_changed.emit(self.device.id, False)

    def _set_manual_editing(self, active: bool) -> None:
        if active == self._editing:
            return
        self._editing = active
        self.setStyleSheet(card_style(self._accent, editing=active))
        if active:
            self.setpoint_box.input.selectAll()

    def set_manual_enabled(self, enabled: bool) -> None:
        self.setpoint_box.set_enabled(enabled)
        if not enabled:
            self._set_manual_editing(False)

    def set_source_pick(self, active: bool) -> None:
        self.source_btn.setChecked(active)
        self._set_source_icon(active)
        self.source_btn.setToolTip(
            "已进入来源选择：请点击左侧表头；Esc 取消"
            if active else "选择数据来源列：开启后点击左侧任意表头"
        )

    def _build_gas_menu(self, device: DeviceConfig) -> None:
        menu = QMenu(self.gas_button)
        menu.setStyleSheet(POPUP_STYLE)
        palette = menu.palette()
        palette.setColor(QPalette.Window, QColor("#FFFFFF"))
        palette.setColor(QPalette.Base, QColor("#FFFFFF"))
        palette.setColor(QPalette.Text, QColor("#1D2939"))
        palette.setColor(QPalette.WindowText, QColor("#1D2939"))
        palette.setColor(QPalette.ButtonText, QColor("#1D2939"))
        palette.setColor(QPalette.Highlight, QColor("#EEF4FF"))
        palette.setColor(QPalette.HighlightedText, QColor("#175CD3"))
        menu.setPalette(palette)
        self._gas_menu = menu
        gases = ["CH4", "C2H4", "N2", "Air", "CO2", "Ar", "H2", "O2", "He"]
        current = device.gas or "气体"
        if current not in gases:
            gases.insert(0, current)
        for gas in gases:
            action = menu.addAction(gas)
            action.setCheckable(True)
            action.setChecked(gas == current)
            action.triggered.connect(
                lambda _checked=False, g=gas: QTimer.singleShot(
                    0,
                    lambda: self.gas_change_requested.emit(self.device.id, g),
                )
            )
        menu.addSeparator()
        source_menu = menu.addMenu("数据来源列")
        source_menu.setStyleSheet(POPUP_STYLE)
        source_menu.setPalette(menu.palette())
        self._source_menu = source_menu
        choices = list(self.source_columns)
        current_col = self.mapping.column if self.mapping else ""
        if current_col and current_col not in [c[0] for c in choices]:
            choices.append((current_col, self.mapping.header if self.mapping else current_col))
        for letter, header in choices:
            action = source_menu.addAction(f"{letter} — {header}")
            action.setCheckable(True)
            action.setChecked(letter == current_col)
            action.triggered.connect(
                lambda _checked=False, c=letter, h=header: QTimer.singleShot(
                    0,
                    lambda: self.source_change_requested.emit(self.device.id, c, h),
                )
            )
        advanced = menu.addAction("设备与来源列设置…")
        advanced.triggered.connect(
            lambda: QTimer.singleShot(
                0, lambda: self.configure_requested.emit(self.device.id)
            )
        )
        self.gas_button.setMenu(menu)

    def _set_accent(self, accent: str) -> None:
        if accent == self._accent:
            return
        self._accent = accent
        self.setStyleSheet(card_style(accent, editing=self._editing))

    def set_mapping(self, mapping: MappingConfig | None) -> None:
        self.mapping = mapping
        if mapping:
            source = mapping.header or f"列 {mapping.column}"
            self.identity.setToolTip(
                f"Unit ID {self.device.unit_id}；串口 {self.port_label}"
                "（未填 COM 时自动匹配）；"
                f"来源列 {mapping.column} · {source}；"
                f"满量程 {self.device.full_scale:g} {self.device.unit}；"
                f"配置气体 {self.device.gas or '—'}"
                + (f"；备注 {self.device.notes}" if self.device.notes else "")
            )
        else:
            self.identity.setToolTip(
                f"Unit ID {self.device.unit_id}；串口 {self.port_label}；未映射来源列"
            )
        self._build_gas_menu(self.device)

    def _base_height(self) -> int:
        return 198 if self.is_grid else 136

    def _set_state_dot(self, color: str, tooltip: str) -> None:
        self.state.setStyleSheet(
            f"background:{color}; border-radius:4px;"
        )
        self.state.setToolTip(tooltip)

    def set_connecting(self) -> None:
        self._set_state_dot("#2F6FED", "正在连接")

    def update_snapshot(self, snap: DeviceSnapshot | None,
                        target: float | None,
                        supply_warning=None) -> None:
        setpoint = snap.setpoint if snap else None
        self.setpoint_box.set_value(setpoint, self.device.decimals)
        self.setpoint_box.setToolTip(
            f"输入设定值（{self.device.unit}）；精度 {self.device.decimals} 位；"
            f"Excel 目标 {_fmt(target)}；满量程 "
            f"{self.device.full_scale:g} {self.device.unit}；Enter 或 ✓ 确认"
        )
        self.gas_button.setText(self.device.gas or "气体")
        self.gas_button.setToolTip(
            f"配置气体 {self.device.gas or '—'}"
            + (f"；设备回读 {snap.gas}" if snap and snap.gas else "")
            + "；点击选择气体，菜单底部打开设备与来源列设置。"
        )

        if snap is None:
            self._set_state_dot("#98A2B3", "离线：暂无回读")
            self.setpoint_box.set_value(None, self.device.decimals)
            if self.flow_bar is not None:
                self.flow_bar.set_values(
                    None, None, self.device.full_scale, self.tolerance_pct, self.color
                )
            if self.gauge is not None:
                self.gauge.set_values(None, None, self.device.full_scale,
                                      self.tolerance_pct, self.device.unit, self.color)
            if hasattr(self, "actual"):
                self.actual.setText("—")
            self.warning.setText("")
            self.notes.setText("")
            self.telemetry.setText("P —  ·  T —  ·  Qv —")
            return

        mismatch = bool(snap.online and snap.gas and self.device.gas
                        and not gas_matches(self.device.gas, snap.gas))
        critical = bool(snap.critical_status)
        dev_pct: float | None = None
        if snap.mass_flow is not None and snap.setpoint is not None:
            if abs(snap.setpoint) < 1e-12:
                dev_pct = (abs(snap.mass_flow) / max(self.device.full_scale, 1e-9)
                           * 100.0)
            else:
                dev_pct = (abs(snap.mass_flow - snap.setpoint)
                           / abs(snap.setpoint) * 100.0)
        dev_limit = max(8.0, self.tolerance_pct * 2)
        velocity = _velocity_mps(
            snap.volumetric_flow, self.device.unit, self.device.pipe_diameter_mm
        )

        if snap.online:
            if mismatch:
                state, color = "气体不一致", "#F04438"
            elif critical:
                state, color = "设备故障", "#F04438"
            elif snap.error:
                state, color = "通讯异常", "#F04438"
            elif dev_pct is not None and dev_pct > dev_limit:
                state, color = f"流量异常 {dev_pct:.0f}%", "#F04438"
            else:
                state, color = "在线", "#12B76A"
            self._set_state_dot(color, state)
        else:
            if snap.retry_count:
                wait = f" · {snap.next_retry_s:.0f}s 后重试" if snap.next_retry_s is not None else ""
                self._set_state_dot("#2F6FED", f"重连中{wait}")
            else:
                self._set_state_dot("#98A2B3", f"离线{('：' + snap.error) if snap.error else ''}")

        if hasattr(self, "actual"):
            self.actual.setText(_fmt(snap.mass_flow))
        if self.flow_bar is not None:
            self.flow_bar.set_values(snap.mass_flow, snap.setpoint,
                                     self.device.full_scale, self.tolerance_pct,
                                     self.color)
        if self.gauge is not None:
            self.gauge.set_values(snap.mass_flow, snap.setpoint,
                                  self.device.full_scale, self.tolerance_pct,
                                  self.device.unit, self.color)
        flow_color = self.color
        if self.flow_bar is not None:
            flow_color = self.flow_bar.color
        elif self.gauge is not None:
            flow_color = self.gauge.color
        if hasattr(self, "actual"):
            self.actual.setStyleSheet(
                f"font-size:26px; font-weight:600; color:{flow_color};"
                "font-family:'Cascadia Mono','Consolas',monospace;"
            )
        p = _fmt(snap.pressure, 1)
        t = _fmt(snap.temperature, 1)
        qv = _fmt(snap.volumetric_flow, 3)
        flow_text = f"P {p}  ·  T {t}  ·  Qv {qv}"
        if velocity is not None:
            flow_text += f"  ·  v_std {velocity:.2f} m/s"
        self.telemetry.setText(flow_text)
        self.telemetry.setToolTip(
            "P/T 单位以设备设置为准；Qv 是设备原始体积流量字段，"
            "设备协议不单独回报体积单位，软件不再标成 SCCM/SLPM；"
            "v_std 按配置管径和标准体积流量估算。"
            + (f"\n满量程利用率 {snap.mass_flow / self.device.full_scale * 100:.1f}%"
               if snap.mass_flow is not None and self.device.full_scale > 0 else "")
            + (f"\n相对设定偏差 {dev_pct:.2f}%"
               if dev_pct is not None else "")
            + (f"\n固件 {snap.firmware}" if snap.firmware else "")
            + (f"\n控制变量 {snap.control_variable}" if snap.control_variable else "")
        )

        bits = []
        if mismatch:
            bits.append(f"气体：配置 {self.device.gas} / 回读 {snap.gas}")
        if critical:
            bits.append("故障状态 " + ", ".join(snap.critical_status))
        if (dev_pct is not None and dev_pct > dev_limit
                and supply_warning is None and not mismatch and not critical):
            bits.append(f"流量偏差 {dev_pct:.1f}%")
        if snap.status:
            bits.append(", ".join(snap.status))
        if snap.control_variable and snap.control_variable != "mass_flow":
            bits.append(snap.control_variable)
        self.notes.setText(" · ".join(bits))
        self.notes.setToolTip(snap.control_variable or "")
        detail = self.state.toolTip()
        if bits:
            detail += "\n" + " · ".join(bits)
        if snap.error:
            detail += "\n" + snap.error

        if supply_warning is not None:
            accent = "#F04438"
            self._set_accent(accent)
            if hasattr(self, "actual"):
                self.actual.setStyleSheet(
                    f"font-size:26px; font-weight:600; color:{accent};"
                    "font-family:'Cascadia Mono','Consolas',monospace;"
                )
            self.warning.setText("供气异常 · " + supply_warning.text)
            self._set_state_dot(
                accent, "流量异常 · " + supply_warning.text + "\n" + detail
            )
        else:
            self._set_accent(self.color)
            if hasattr(self, "actual"):
                self.actual.setStyleSheet(
                    f"font-size:26px; font-weight:600; color:{flow_color};"
                    "font-family:'Cascadia Mono','Consolas',monospace;"
                )
            self.warning.setText("")
            if snap.online and snap.error:
                self.notes.setText(snap.error)
                self._set_state_dot(
                    "#F04438", "通讯异常： " + snap.error + "\n" + detail
                )
            else:
                self.state.setToolTip(detail)


class MainWindow(QMainWindow):
    def __init__(self, cfg: AppConfig, demo: bool = False,
                 excel_path: str | None = None, read_only: bool = False,
                 parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.demo = demo
        self.read_only = read_only
        self.session = SessionLogger()
        self.worker: EngineWorker | None = None
        self.workbook: WorkbookData | None = None
        self.conditions: list[Condition] = []
        self.current_index = 0
        self.applied_index: int | None = None
        self.applied_history: set[int] = set()
        self.connected = False
        self.applying = False
        self.state = "disconnected"
        self._pending_index: int | None = None
        self._close_after_shut = False
        self._last_snapshots: dict[str, DeviceSnapshot] = {}
        self._status_detail = "尚未应用工况"
        self._available_columns: list[tuple[str, str]] = []
        self._devices = [d for d in cfg.devices if d.enabled]
        self._mappings = {m.device_id: m for m in cfg.excel.mappings if m.enabled}
        self.supply_monitor = SupplyMonitor()
        self._supply_warnings: dict[str, SupplyWarning] = {}
        self._trend_history: dict[str, deque[tuple[float, float | None, float | None]]] = {}
        self._source_pick_device_id: str | None = None
        self._header_source_letters: list[str | None] = []
        self._identity_known = bool(cfg.ui_scan_confirmed or demo)
        self._manual_edit_active = False
        self._build_ui()
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(GLASS_STYLE)
        self.setWindowTitle("Alicat 多气体工况控制台")
        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)
        self._source_shortcut = QShortcut(QKeySequence("Esc"), self)
        self._source_shortcut.activated.connect(self._cancel_source_pick)
        self._update_identity_ui()
        self._update_mode_labels()
        self._update_actions()
        if excel_path:
            QTimer.singleShot(0, lambda: self.load_excel(excel_path))
        # Demo starts with simulated hardware.  A real profile starts
        # connecting only after the first explicit scan has been confirmed;
        # later launches reconnect automatically.
        if demo or (cfg.ui_scan_confirmed and cfg.devices):
            QTimer.singleShot(250, self.connect_clicked)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        toolbar = QToolBar("主工具栏", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.action_open = QAction("打开 Excel", self)
        self.action_open.triggered.connect(self.choose_excel)
        self.action_reload = QAction("重新加载", self)
        self.action_reload.triggered.connect(self.reload_excel)
        self.action_scan = QAction("扫描设备", self)
        self.action_scan.triggered.connect(self.scan_devices)
        self.action_settings = QAction("设置", self)
        self.action_settings.triggered.connect(self.open_settings)
        self.action_diag = QAction("诊断", self)
        self.action_diag.triggered.connect(self.open_diagnostics)
        self.action_demo = QAction("演示模式", self)
        self.action_demo.setCheckable(True)
        self.action_demo.setChecked(self.demo)
        self.action_demo.toggled.connect(self.set_demo_mode)
        self.action_readonly = QAction("只读模式", self)
        self.action_readonly.setCheckable(True)
        self.action_readonly.setChecked(self.read_only)
        self.action_readonly.toggled.connect(self.set_read_only_mode)
        self.action_about = QAction("关于", self)
        self.action_about.triggered.connect(self.show_about)
        for a in (self.action_open, self.action_reload, self.action_scan,
                  self.action_settings, self.action_diag,
                  self.action_demo, self.action_readonly):
            toolbar.addAction(a)
        toolbar.addSeparator()
        toolbar.addAction(self.action_about)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(spacer)

        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(18, 12, 18, 14)
        outer.setSpacing(10)

        # No top summary strip.  The condition, connection and safety state
        # live in the bottom status bar so the table/cards get the height.
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)

        left_panel = QFrame()
        left_panel.setObjectName("glassPanel")
        ll = QVBoxLayout(left_panel)
        ll.setContentsMargins(14, 12, 14, 12)
        ll.setSpacing(8)
        table_header = QHBoxLayout()
        title = QLabel("工况表")
        title.setStyleSheet("font-size:12px; font-weight:600; color:#344054;")
        self.progress_label = QLabel("已做 0/0")
        self.progress_label.setStyleSheet("font-size:10.5px; color:#667085;")
        table_header.addWidget(title)
        table_header.addStretch(1)
        table_header.addWidget(self.progress_label)
        ll.addLayout(table_header)

        self.table = QTableWidget(0, 0)
        self.table.setHorizontalHeader(DeviceHeaderView(self.table))
        self.table.setItemDelegate(DeviceCellDelegate(self.table))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setToolTip(
            "单击选中；双击直接应用该工况（只读模式只切换预览）。"
            "焦点在工况表时 Enter 应用；焦点在卡片设定框时 Enter 确认手动值。"
            "表格显示 Excel 源值，设备卡片显示换算后的设定值。"
        )
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.cellClicked.connect(self._on_cell_clicked)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.table.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.table.setStyleSheet(
            "QTableWidget { border:1px solid transparent; }"
            "QTableWidget:focus { border:1px solid rgba(47,111,237,0.55); }"
        )
        ll.addWidget(self.table, 1)

        self.log_view = QTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setAcceptRichText(True)
        self.log_view.setMaximumHeight(104)
        self.log_view.setPlaceholderText("运行日志")
        ll.addWidget(self.log_view)
        split.addWidget(left_panel)

        right_panel = QFrame()
        right_panel.setObjectName("glassPanel")
        rv = QVBoxLayout(right_panel)
        rv.setContentsMargins(12, 12, 12, 12)
        rv.setSpacing(8)
        rhead = QHBoxLayout()
        rtitle = QLabel("设备")
        rtitle.setStyleSheet("font-size:12px; font-weight:600; color:#344054;")
        rhead.addWidget(rtitle)
        rhead.addStretch(1)
        self.view_btn = ViewToggleButton(self.cfg.ui_view_mode)
        self.view_btn.toggled.connect(self._on_view_toggle)
        rhead.addWidget(self.view_btn)
        rv.addLayout(rhead)
        self.device_placeholder = QLabel(
            "尚未扫描设备。\n\n"
            "点击工具栏“扫描设备”，在对话框中勾选 Alicat 后一次连接。\n"
            "连接成功后，设备列表和设置才会解锁。"
        )
        self.device_placeholder.setWordWrap(True)
        self.device_placeholder.setAlignment(Qt.AlignCenter)
        self.device_placeholder.setStyleSheet(
            "font-size:11px; color:#667085; background:rgba(255,255,255,0.55);"
            "border:1px dashed rgba(152,162,179,0.55); border-radius:10px;"
            "padding:20px;"
        )
        rv.addWidget(self.device_placeholder, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.card_scroll = scroll
        self._create_card_board()
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 5px; margin: 0; }"
            "QScrollBar::handle:vertical { background: rgba(152,162,179,0.45);"
            " border-radius: 2px; min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )
        rv.addWidget(scroll, 1)
        split.addWidget(right_panel)
        split.setSizes([900, 460])
        outer.addWidget(split, 1)

        action_bar = QFrame()
        action_bar.setObjectName("cardActions")
        self.action_bar = action_bar
        bl = QHBoxLayout(action_bar)
        bl.setContentsMargins(0, 8, 0, 0)
        bl.setSpacing(7)
        self.previous_btn = QPushButton("上一工况")
        self.previous_btn.clicked.connect(self.previous_condition)
        self.next_btn = QPushButton("下一工况")
        self.next_btn.clicked.connect(self.next_condition)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self.apply_current)
        self.shut_btn = QPushButton("全部归零")
        self.shut_btn.setObjectName("danger")
        self.shut_btn.clicked.connect(self.shut_all)
        for b in (self.previous_btn, self.next_btn, self.apply_btn, self.shut_btn):
            b.setMinimumHeight(32)
            bl.addWidget(b, 1)
        # Part of the device-card panel footer, not a full-width window row.
        rv.addWidget(action_bar)

        self.state_label = QLabel("尚未应用工况")
        self.state_label.setStyleSheet("color:#667085; padding-left:4px;")
        self.status_label = self.state_label
        self.condition_title = QLabel("尚未加载工况")
        self.condition_title.setStyleSheet(
            "font-size:11px; font-weight:600; color:#344054;"
        )
        self.condition_meta = QLabel("打开 Excel 后，用 W / S 或 ↑ / ↓ 逐条运行。")
        self.condition_meta.setStyleSheet("font-size:10px; color:#667085;")
        self.conn_pill = QLabel("●")
        self.conn_pill.setToolTip("未连接")
        self.conn_pill.setStyleSheet("font-size:11px; color:#98A2B3;")
        self.safety_pill = QLabel("只读")
        self.safety_pill.setStyleSheet("font-size:10px; color:#B54708;")
        self.safety_pill.setVisible(False)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.state_label, 0)
        self.statusBar().addWidget(self.condition_title, 1)
        self.statusBar().addPermanentWidget(self.condition_meta)
        self.statusBar().addPermanentWidget(self.conn_pill)
        self.statusBar().addPermanentWidget(self.safety_pill)

        # Window-level shortcuts work even when the condition table has focus.
        self._shortcuts: list[QShortcut] = []
        self._navigation_shortcuts: list[QShortcut] = []
        for key, slot in (
            ("W", self.previous_condition),
            ("Up", self.previous_condition),
            ("S", self.next_condition),
            ("Down", self.next_condition),
            ("Return", self.apply_current),
            ("Enter", self.apply_current),
            ("F12", self.shut_all),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            # ApplicationShortcut keeps the keys working when the table
            # (or a card) has focus; modal dialogs block the main window.
            shortcut.setContext(Qt.ApplicationShortcut)
            shortcut.activated.connect(slot)
            self._shortcuts.append(shortcut)
            if key != "F12":
                self._navigation_shortcuts.append(shortcut)

        self._rebuild_table_columns()
        self._rebuild_cards()
        self._update_header()
        self._update_cards()
        self._update_connection_pill()

    # ------------------------------------------------------------------
    # table and mapping
    # ------------------------------------------------------------------
    def _enabled_devices(self) -> list[DeviceConfig]:
        return [d for d in self.cfg.devices if d.enabled]

    def _device_index(self, device_id: str) -> int:
        for i, d in enumerate(self.cfg.devices):
            if d.id == device_id:
                return i
        return 0

    def _device_color(self, device_id: str) -> str:
        return device_color(self._device_index(device_id))

    def _port_label(self, device: DeviceConfig) -> str:
        for port in self.cfg.ports:
            if port.id == device.port_id:
                return port.port.strip() or port.id
        return device.port_id or "未配置串口"

    def _create_card_board(self) -> None:
        old = getattr(self, "card_board", None)
        if old is not None:
            old.setParent(None)
            old.deleteLater()
        board = CardBoard(self.cfg.ui_view_mode)
        board.setStyleSheet("background: transparent;")
        board.order_changed.connect(self._on_card_order_changed)
        self.card_scroll.setWidget(board)
        self.card_board = board

    def _on_view_toggle(self) -> None:
        mode = "grid" if self.cfg.ui_view_mode == "list" else "list"
        self.cfg.ui_view_mode = mode
        save_config(self.cfg)
        self.view_btn.set_mode(mode)
        self._create_card_board()
        self._rebuild_cards()

    def _rebuild_cards(self) -> None:
        if not hasattr(self, "card_board"):
            return
        if self._source_pick_device_id is not None:
            self._cancel_source_pick()
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        self.card_board.clear_cards()
        ids = [d.id for d in self._devices]
        order = [d for d in self.cfg.ui_card_order if d in ids]
        order.extend(d for d in ids if d not in order)
        for device_id in order:
            device = next(d for d in self._devices if d.id == device_id)
            card = DeviceCard(
                device, self._device_index(device_id), self._port_label(device),
                self._available_columns, self.cfg.ui_view_mode,
                self.cfg.ui_gauge_tolerance_pct,
            )
            card.set_mapping(self._mappings.get(device_id))
            card.configure_requested.connect(self.open_device_config)
            card.gas_change_requested.connect(self.change_device_gas)
            card.source_change_requested.connect(self.change_device_source)
            card.source_pick_requested.connect(self._begin_source_pick)
            card.manual_setpoint_requested.connect(self._manual_setpoint_requested)
            card.manual_editing_changed.connect(self._on_manual_editing)
            self.card_board.add_card(card)
        self.card_board.set_order(order)
        self.cards = self.card_board.cards
        self.supply_monitor.reset()
        self._supply_warnings.clear()
        self._update_cards()

    def _on_card_order_changed(self, order: list[str]) -> None:
        self.cfg.ui_card_order = list(order)
        save_config(self.cfg)

    def _rebuild_table_columns(self) -> None:
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        headers = ["#", "压力", "配比", "序号"]
        for device in self._devices:
            mapping = self._mappings.get(device.id)
            header = (mapping.header if mapping and mapping.header
                      else (mapping.column if mapping else "未映射"))
            headers.append(header)
        headers.append("状态")
        self._header_source_letters = [
            None,
            (self.cfg.excel.pressure_column or "B").upper(),
            (self.cfg.excel.mixture_column or "C").upper(),
            (self.cfg.excel.sequence_column or "A").upper(),
            *[
                (self._mappings[d.id].column.upper()
                 if d.id in self._mappings and self._mappings[d.id].column else None)
                for d in self._devices
            ],
            None,
        ]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setColumnWidth(0, 36)
        self.table.setColumnWidth(1, 72)
        self.table.setColumnWidth(2, 160)
        self.table.setColumnWidth(3, 42)
        self.table.horizontalHeader().setFixedHeight(50)
        for i, device in enumerate(self._devices):
            col = SOURCE_COL + i
            self.table.setColumnWidth(col, 108)
            header_item = self.table.horizontalHeaderItem(col)
            if header_item:
                color = self._device_color(device.id)
                header_item.setBackground(tint(color, 0.88))
                header_item.setForeground(QColor("#1D2939"))
                mapping = self._mappings.get(device.id)
                header_item.setToolTip(
                    f"{device.label} ← 来源列 {mapping.column if mapping else '未映射'}"
                    + (f" · {mapping.header}" if mapping and mapping.header else "")
                )
        self.table.setColumnWidth(SOURCE_COL + len(self._devices), 78)
        self.table.horizontalHeader().setStretchLastSection(False)
        header = self.table.horizontalHeader()
        if isinstance(header, DeviceHeaderView):
            header.device_colors = {
                SOURCE_COL + i: self._device_color(device.id)
                for i, device in enumerate(self._devices)
            }
            header.viewport().update()
        delegate = self.table.itemDelegate()
        if isinstance(delegate, DeviceCellDelegate):
            delegate.device_colors = {
                SOURCE_COL + i: self._device_color(device.id)
                for i, device in enumerate(self._devices)
            }
            self.table.viewport().update()
        if self.table.horizontalHeaderItem(SOURCE_COL + len(self._devices)):
            self.table.horizontalHeaderItem(SOURCE_COL + len(self._devices)).setText("状态")
        # Refresh rows because column count changed.
        if self.conditions:
            self._populate_table()
            self._refresh_row_states()

    def _populate_table(self) -> None:
        self.table.setRowCount(len(self.conditions))
        state_col = SOURCE_COL + len(self._devices)
        for row, cond in enumerate(self.conditions):
            values = [
                str(row + 1),
                "" if cond.pressure_kpa is None else f"{cond.pressure_kpa:g}",
                cond.mixture,
                cond.sequence,
            ]
            for device in self._devices:
                value = cond.raw.get(device.id)
                values.append("—" if value is None else f"{value:.8g}")
            values.append(self._row_state_text(cond, row))
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col in (0, 1, 3) or (SOURCE_COL <= col < state_col):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if SOURCE_COL <= col < state_col:
                    device = self._devices[col - SOURCE_COL]
                    color = self._device_color(device.id)
                    item.setBackground(tint(color, 0.88))
                    item.setForeground(QColor("#243B53"))
                    mapping = self._mappings.get(device.id)
                    target = cond.targets.get(device.id)
                    target_text = "—" if target is None else f"{target:.3f} {device.unit}"
                    item.setToolTip(
                        f"源值 {value}\n设备目标 {target_text}\n"
                        f"来源列 {mapping.column if mapping else '—'}"
                        + (f" · {mapping.header}" if mapping and mapping.header else "")
                    )
                if cond.errors:
                    item.setBackground(QColor("#FFF1F0"))
                    item.setForeground(QColor("#B42318"))
                self.table.setItem(row, col, item)

    def _row_state_text(self, cond: Condition, index: int) -> str:
        if cond.errors:
            return "错误"
        if self._supply_warnings and index in (self.current_index, self.applied_index):
            return "供气异常"
        if self.applied_index == index:
            return "已归零" if self.state == "shut" else "已生效"
        if index in self.applied_history:
            return "已做"
        if self.current_index == index:
            return "当前"
        return ""

    def _refresh_row_states(self) -> None:
        state_col = SOURCE_COL + len(self._devices)
        for row, cond in enumerate(self.conditions):
            item = self.table.item(row, state_col)
            if item:
                text = self._row_state_text(cond, row)
                item.setText(text)
                font = item.font()
                font.setBold(text == "已生效")
                item.setFont(font)
                if text == "供气异常":
                    item.setForeground(QColor("#B42318"))
                    item.setBackground(QColor("#FEF3F2"))
                elif text == "错误":
                    item.setForeground(QColor("#B42318"))
                    item.setData(Qt.BackgroundRole, None)
                elif text in ("已生效", "已做"):
                    item.setForeground(QColor("#067647"))
                    item.setData(Qt.BackgroundRole, None)
                elif text == "当前":
                    item.setForeground(QColor("#1D4ED8"))
                    item.setData(Qt.BackgroundRole, None)
                else:
                    item.setForeground(QColor("#475467"))
                    item.setData(Qt.BackgroundRole, None)

    def _update_progress(self) -> None:
        total = len(self.conditions)
        done = len([i for i in self.applied_history if 0 <= i < total])
        self.progress_label.setText(f"已做 {done}/{total}" if total else "已做 0/0")

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        self.select_index(row)

    def _on_cell_double_clicked(self, row: int, _col: int) -> None:
        self.select_index(row)
        if not self.read_only:
            self.apply_current()

    def select_index(self, index: int) -> None:
        if not self.conditions:
            return
        index = max(0, min(index, len(self.conditions) - 1))
        self.current_index = index
        self.table.blockSignals(True)
        self.table.selectRow(index)
        self.table.blockSignals(False)
        item = self.table.item(index, 0)
        if item:
            self.table.scrollToItem(item)
        self._update_header()
        self._update_cards()
        self._refresh_row_states()
        self._update_actions()

    # ------------------------------------------------------------------
    # data
    # ------------------------------------------------------------------
    def choose_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择实验工况 Excel", str(Path.home()),
            "Excel 文件 (*.xlsx *.xlsm);;所有文件 (*)",
        )
        if path:
            self.load_excel(path)

    def load_excel(self, path: str) -> None:
        try:
            data = load_workbook_data(self.cfg.excel, path, self.cfg.devices)
        except ExcelLoadError as exc:
            QMessageBox.critical(self, "Excel 读取失败", str(exc))
            return
        self.workbook = data
        self.conditions = data.conditions
        self._trend_history.clear()
        self.supply_monitor.reset()
        self._supply_warnings.clear()
        self.current_index = 0
        self.applied_index = None
        self.applied_history.clear()
        self.cfg.excel.path = data.path
        self.cfg.excel.header_signature = str(data.stats.get("signature", ""))
        save_config(self.cfg)
        self._available_columns = self._collect_available_columns(data)
        self._rebuild_table_columns()
        self._rebuild_cards()
        self._populate_table()
        if self.conditions:
            self.table.selectRow(0)
            self.select_index(0)
        self._append_log(
            "INFO",
            f"已加载 {len(self.conditions)} 条工况，{len(data.sheets)} 个 sheet；"
            f"签名 {data.stats.get('signature', '')}",
        )
        for warning in data.warnings[:20]:
            self._append_log("WARN", warning)
        bad = sum(1 for c in self.conditions if c.errors)
        if bad:
            self._append_log("WARN", f"有 {bad} 条工况存在列/量程错误，应用前会被拦截。")
        self._update_connection_pill()
        self._update_header()
        self._update_progress()
        self._update_actions()

    def _collect_available_columns(self, data: WorkbookData) -> list[tuple[str, str]]:
        if not data.headers:
            return []
        first = data.sheets[0] if data.sheets else next(iter(data.headers))
        headers = data.headers.get(first, [])
        out: list[tuple[str, str]] = []
        for i, header in enumerate(headers, start=1):
            letter = self._col_letter(i)
            out.append((letter, header or f"列 {letter}"))
        return out

    @staticmethod
    def _col_letter(index: int) -> str:
        from openpyxl.utils import get_column_letter
        return get_column_letter(index)

    def reload_excel(self) -> None:
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        else:
            self.choose_excel()

    # ------------------------------------------------------------------
    # connection / worker
    # ------------------------------------------------------------------
    def connect_clicked(self) -> None:
        # No manual connect/disconnect button: this is the startup, scan and
        # config-change entry point.  The worker owns reconnection retries.
        if self.worker:
            self.stop_worker()
        self.worker = EngineWorker(
            self.cfg, self.session, demo=self.demo, read_only=self.read_only
        )
        self.worker.connected.connect(self.on_connected)
        self.worker.snapshots_changed.connect(self.on_snapshots)
        self.worker.apply_finished.connect(self.on_apply_finished)
        self.worker.manual_finished.connect(self.on_manual_finished)
        self.worker.shut_finished.connect(self.on_shut_finished)
        self.worker.scan_finished.connect(self.on_scan_finished)
        self.worker.state_changed.connect(self.on_state_changed)
        self.worker.log.connect(self._append_log)
        self.worker.start()
        self.worker.connect_devices()
        self._status_detail = "正在连接"
        self._set_state("connecting", "正在连接…")

    def reconnect_devices(self) -> None:
        if not self.worker or not self.connected:
            QMessageBox.information(self, "尚未连接", "请先连接设备。")
            return
        self._set_state("connecting", "正在重新连接…")
        self._update_actions()
        self.worker.reconnect_devices()

    def stop_worker(self) -> None:
        if self.worker:
            try:
                self.worker.stop()
                if not self.worker.wait(10000):
                    self._append_log("ERROR", "工作线程未能在 10 秒内退出。")
            except Exception:
                pass
            self.worker = None
        self.connected = False
        self.state = "disconnected"
        self._last_snapshots = {}
        self.supply_monitor.reset()
        self._supply_warnings.clear()
        self._status_detail = "未连接"
        self._set_state("disconnected", "已断开")
        self._update_cards()
        self._refresh_row_states()
        self._update_connection_pill()
        self._update_header()
        self._update_actions()

    def on_connected(self, result: ConnectionResult) -> None:
        self.connected = bool(result.connected)
        if result.connected:
            self._identity_known = True
            if not self.demo and not self.cfg.ui_scan_confirmed:
                self.cfg.ui_scan_confirmed = True
                save_config(self.cfg)
        self._update_identity_ui()
        self._last_snapshots = {s.device_id: s for s in result.snapshots}
        if not result.connected:
            self._append_log("ERROR", result.message)
        for warning in result.warnings:
            self._append_log("WARN", warning)
        if result.connected:
            online = sum(1 for s in result.snapshots if s.online)
            total = len(result.snapshots)
            if self.applied_index is None:
                self._status_detail = "尚未应用工况"
            self._set_state("ready" if online == total and total else "degraded",
                            result.message)
            self._update_cards()
        else:
            self._status_detail = "连接失败"
            self._set_state("fault", result.message)
            self._append_log(
                "WARN", "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。"
            )
            self._update_cards()
        self._update_connection_pill()
        self._update_header()
        self._update_actions()

    def on_state_changed(self, state: str, message: str) -> None:
        if state in ("connecting", "applying", "shutting", "scanning",
                     "ready", "degraded", "shut", "fault", "disconnected"):
            self.state = state
            if state == "connecting":
                self._status_detail = "正在连接"
            elif state == "applying":
                self._status_detail = "正在应用"
            elif state == "shutting":
                self._status_detail = "正在归零"
            elif state == "scanning":
                self._status_detail = "正在扫描"
            elif state == "disconnected":
                self.connected = False
                self._last_snapshots = {}
                self._update_cards()
                self._refresh_row_states()
                self._update_header()
            elif state in ("connecting", "fault"):
                self._update_cards()
            self._set_state(state, message)
            self._update_connection_pill()
            self._update_actions()

    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:
        self._last_snapshots = {s.device_id: s for s in snapshots}
        now = time.monotonic()
        precision_changed = False
        for device in self._devices:
            snap = self._last_snapshots.get(device.id)
            if snap is not None and snap.decimals != device.decimals:
                device.decimals = snap.decimals
                precision_changed = True
                self._append_log(
                    "INFO",
                    f"{device.label}: 自动识别设定精度为 {device.decimals} 位小数。",
                )
            if not snap or not snap.online:
                self.supply_monitor.reset(device.id)
                warning = None
            else:
                warning = self.supply_monitor.update(
                    device.id, device.full_scale,
                    snap.setpoint, snap.mass_flow, now,
                )
            previous = self._supply_warnings.get(device.id)
            if warning:
                self._supply_warnings[device.id] = warning
                if previous is None or previous.text != warning.text:
                    self._append_log("WARN", f"{device.label}: {warning.text}")
            else:
                if previous is not None:
                    self._append_log("INFO", f"{device.label}: 供气恢复正常。")
                self._supply_warnings.pop(device.id, None)
        self._append_trends(snapshots, now)
        self._update_cards()
        self._refresh_row_states()
        self._update_connection_pill()
        online = sum(1 for s in snapshots if s.online)
        total = len(snapshots)
        if (self.connected and total
                and self.state in ("ready", "degraded")):
            new_state = "ready" if online == total else "degraded"
            if new_state != self.state:
                self._set_state(new_state, f"在线 {online}/{total}")
        if precision_changed:
            save_config(self.cfg)
        self._update_actions()

    def on_apply_finished(self, result: ApplyResult) -> None:
        self.applying = False
        self.session.apply_result(result)
        if not result.success:
            self._append_log("ERROR", result.message)
        target_index = self.current_index if self._pending_index is None else self._pending_index
        self._pending_index = None
        if result.success:
            self.supply_monitor.reset()
            self._supply_warnings.clear()
            if target_index is not None:
                self.applied_index = target_index
                self.applied_history.add(target_index)
            detail = f"最近应用 #{target_index + 1 if target_index is not None else '—'}"
            detail += f" · {result.duration_ms:.0f} ms"
            if result.skew_ms is not None:
                detail += f" · 首尾差 {result.skew_ms:.0f} ms"
            self._status_detail = detail
            self._set_state("ready", f"已生效 {result.duration_ms:.0f} ms")
            self._refresh_row_states()
            self._update_header()
            self._update_progress()
        else:
            self._status_detail = "应用失败"
            self._set_state("fault", "应用失败")
            self._refresh_row_states()
            QMessageBox.critical(self, "应用失败", result.message)
        self._update_actions()

    def on_shut_finished(self, result: ShutResult) -> None:
        if not result.success:
            self._append_log("ERROR", result.message)
        if result.success:
            self.supply_monitor.reset()
            self._supply_warnings.clear()
        self._status_detail = "已全部归零" if result.success else "归零失败"
        self._set_state("shut" if result.success else "fault", result.message)
        if not result.success:
            QMessageBox.warning(self, "归零结果", result.message)
        self._refresh_row_states()
        self._update_header()
        self._update_actions()
        if self._close_after_shut:
            self._close_after_shut = False
            self.stop_worker()
            self.session.close()
            self.close()

    def on_scan_finished(self, found: list[dict[str, Any]]) -> None:
        self._status_detail = f"扫描到 {len(found)} 台"
        self._set_state("ready" if self.connected else "disconnected", "扫描完成")
        if not found:
            QMessageBox.information(self, "扫描结果", "没有扫描到任何设备。")
            return
        lines = [
            f"{item.get('port', '')} {item.get('unit_id', '')}: {item.get('raw', '')}"
            for item in found
        ]
        QMessageBox.information(self, "扫描结果", "\n".join(lines[:30]))

    # ------------------------------------------------------------------
    # operation
    # ------------------------------------------------------------------
    def next_condition(self) -> None:
        if not self.conditions:
            return
        if self.read_only:
            target = self.current_index + 1
        else:
            target = (self.current_index
                      if self.applied_index is None else self.current_index + 1)
        if target >= len(self.conditions):
            return
        self.select_index(target)
        if not self.read_only:
            self.apply_current()

    def previous_condition(self) -> None:
        if not self.conditions or self.current_index <= 0:
            return
        self.select_index(self.current_index - 1)
        if not self.read_only:
            self.apply_current()

    def apply_current(self) -> None:
        if self.read_only:
            QMessageBox.information(self, "只读安全模式", "只读模式下不能写任何流量设定。")
            return
        if not self.conditions:
            return
        cond = self.conditions[self.current_index]
        if cond.errors:
            QMessageBox.warning(self, "工况有错误", "\n".join(cond.errors[:8]))
            return
        if not self.worker or not self.connected:
            QMessageBox.information(
                self, "尚未连接",
                "请先连接设备。没有硬件时可勾选顶部“演示模式”。",
            )
            return
        if self.applying:
            return
        self.applying = True
        self._pending_index = self.current_index
        self._status_detail = "正在应用"
        self._set_state("applying", f"正在应用 {cond.display_name}")
        self._update_actions()
        self.worker.apply(cond)

    def shut_all(self) -> None:
        if self.read_only:
            QMessageBox.information(self, "只读安全模式", "只读模式下禁止归零/关阀写入。")
            return
        if not self.worker or not self.connected:
            QMessageBox.information(self, "尚未连接", "没有可用的设备连接。")
            return
        self.applying = False
        self._status_detail = "正在归零"
        self._set_state("shutting", "正在全部归零…")
        self._update_actions()
        self.worker.shut()

    def set_demo_mode(self, checked: bool) -> None:
        if self.worker:
            self.stop_worker()
        self.demo = bool(checked)
        self.action_demo.setChecked(self.demo)
        self._append_log("INFO", "演示模式已开启。" if self.demo else "演示模式已关闭。")
        self._update_mode_labels()
        self._update_actions()
        if self._identity_known and self.cfg.devices:
            QTimer.singleShot(0, self.connect_clicked)

    def set_read_only_mode(self, checked: bool) -> None:
        if self.worker:
            self.stop_worker()
        self.read_only = bool(checked)
        self.action_readonly.setChecked(self.read_only)
        self._append_log(
            "INFO",
            "只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。"
            if self.read_only else "只读安全模式已关闭。",
        )
        self._update_mode_labels()
        self._update_connection_pill()
        self._update_actions()
        if self._identity_known and self.cfg.devices:
            QTimer.singleShot(0, self.connect_clicked)

    def scan_devices(self) -> None:
        """Open the independent read-only discovery dialog."""
        if self.worker is not None and self.connected:
            answer = QMessageBox.question(
                self, "重新扫描设备",
                "扫描会断开当前连接。建议先全部归零。是否继续？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        was_connected = bool(self.worker)
        if self.worker is not None:
            self.stop_worker()
        dialog = DeviceScanDialog(self.cfg, demo=self.demo, parent=self)
        if not dialog.exec():
            if was_connected or self.cfg.ui_scan_confirmed or self.demo:
                self.connect_clicked()
            return
        self._apply_discovered_devices(dialog.selected_devices)

    def _apply_discovered_devices(self, discovered: list) -> None:
        if not discovered:
            return
        old_devices = list(self.cfg.devices)
        old_ports = list(self.cfg.ports)
        used_ports: dict[str, PortConfig] = {}
        new_ports: list[PortConfig] = []
        new_devices: list[DeviceConfig] = []

        def port_for(name: str) -> PortConfig:
            key = "" if name == "DEMO" else name
            if key in used_ports:
                return used_ports[key]
            existing = next((p for p in old_ports if p.port == key), None)
            if existing is None:
                existing = next(
                    (p for p in old_ports
                     if not p.port and p.id not in {x.id for x in new_ports}),
                    None,
                )
            if existing is None:
                existing = PortConfig(
                    id=f"port{len(new_ports) + 1}", port=key,
                    baud=19200, timeout_ms=450, retries=2,
                )
            else:
                existing.port = key
            used_ports[key] = existing
            new_ports.append(existing)
            return existing

        for item in discovered:
            port_cfg = port_for(item.port)
            match = next(
                (d for d in old_devices
                 if d.unit_id.upper() == item.unit_id.upper()
                 and (not d.port_id or d.port_id == port_cfg.id)),
                None,
            )
            if match is None:
                match = next(
                    (d for d in old_devices
                     if d.unit_id.upper() == item.unit_id.upper()
                     and d.id not in {x.id for x in new_devices}),
                    None,
                )
            if match is not None:
                match.port_id = port_cfg.id
                match.gas = item.gas or match.gas
                match.decimals = int(getattr(item, "decimals", match.decimals))
                match.enabled = True
                device = match
            else:
                base = f"scan_{item.unit_id.lower()}"
                device_id = base
                suffix = 2
                while any(d.id == device_id for d in new_devices):
                    device_id = f"{base}_{suffix}"
                    suffix += 1
                device = DeviceConfig(
                    id=device_id,
                    label=f"{item.gas or 'Alicat'} {item.unit_id} · {port_cfg.port or 'demo'}",
                    gas=item.gas or "Air",
                    port_id=port_cfg.id,
                    unit_id=item.unit_id.upper(),
                    unit="SCCM",
                    full_scale=0.0,
                    max_setpoint=0.0,
                    decimals=int(getattr(item, "decimals", 4)),
                    gas_check=True,
                    notes="扫描创建；必须先确认满量程/单位，未确认前禁止应用",
                )
            if device not in new_devices:
                new_devices.append(device)

        self._identity_known = True
        if not self.demo:
            self.cfg.ui_scan_confirmed = True
        self._update_identity_ui()
        self.cfg.ports = new_ports or old_ports
        self.cfg.devices = new_devices
        keep_ids = {d.id for d in new_devices}
        self.cfg.excel.mappings = [
            m for m in self.cfg.excel.mappings if m.device_id in keep_ids
        ]
        self.cfg.ui_card_order = [d for d in self.cfg.ui_card_order if d in keep_ids]
        save_config(self.cfg)
        self._trend_history.clear()
        self._last_snapshots = {}
        self._devices = [d for d in self.cfg.devices if d.enabled]
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        self._rebuild_table_columns()
        self._rebuild_cards()
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        self._append_log(
            "INFO",
            f"扫描选中 {len(new_devices)} 台设备；正在建立连接。",
        )
        self.connect_clicked()

    def change_device_gas(self, device_id: str, gas: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not gas or device.gas == gas:
            return
        device.gas = gas
        save_config(self.cfg)
        self._rebuild_cards()
        self._append_log(
            "INFO",
            f"{device.label}: 软件期望气体改为 {gas}；未写设备，连接保持。",
        )

    def _begin_source_pick(self, device_id: str) -> None:
        if not self.conditions or not self._available_columns:
            QMessageBox.information(
                self, "先打开 Excel",
                "来源列来自工况表表头；请先打开 Excel，再选择来源列。",
            )
            return
        if self._source_pick_device_id == device_id:
            self._cancel_source_pick()
            return
        device = next((d for d in self._devices if d.id == device_id), None)
        if device is None:
            return
        self._cancel_source_pick()
        self._source_pick_device_id = device_id
        card = self.cards.get(device_id)
        if card:
            card.set_source_pick(True)
        header = self.table.horizontalHeader()
        pick_columns = {
            i for i, letter in enumerate(self._header_source_letters)
            if letter is not None
        }
        if isinstance(header, DeviceHeaderView):
            header.set_pick_mode(True, pick_columns, self._device_color(device_id))
        self._status_detail = f"选择来源列 · {device.label} · Esc 取消"
        self._refresh_status()

    def _cancel_source_pick(self) -> None:
        if self._source_pick_device_id is None:
            return
        self._source_pick_device_id = None
        for card in self.cards.values():
            card.set_source_pick(False)
        if isinstance(self.table.horizontalHeader(), DeviceHeaderView):
            self.table.horizontalHeader().set_pick_mode(False)
        self._status_detail = "尚未应用工况" if self.applied_index is None else self._status_detail
        self._refresh_status()

    def _on_header_clicked(self, index: int) -> None:
        if self._source_pick_device_id is None:
            return
        device_id = self._source_pick_device_id
        if index < 0 or index >= len(self._header_source_letters):
            return
        letter = self._header_source_letters[index]
        if not letter:
            self._status_detail = "该列不能作为流量来源"
            self._refresh_status()
            return
        header_item = self.table.horizontalHeaderItem(index)
        header = header_item.text() if header_item else letter
        available = dict(self._available_columns)
        header = available.get(letter, header)
        self._cancel_source_pick()
        self.change_device_source(device_id, letter, header)
        device = next((d for d in self._devices if d.id == device_id), None)
        self._append_log(
            "INFO",
            f"{device.label if device else device_id}: 来源列改为 {letter} · {header}。",
        )

    def _on_manual_editing(self, device_id: str, active: bool) -> None:
        self._manual_edit_active = bool(active)
        for shortcut in self._navigation_shortcuts:
            shortcut.setEnabled(not active)
        # The source-picker Esc shortcut must not swallow Esc while editing a
        # card setpoint; the line edit owns that key in this state.
        if hasattr(self, "_source_shortcut"):
            self._source_shortcut.setEnabled(not active)
        if active:
            device = next((d for d in self._devices if d.id == device_id), None)
            label = device.label if device else device_id
            self._status_detail = (
                f"手动设定 · {label} · Enter 确认 · Esc 取消"
            )
        elif self._status_detail.startswith("手动设定"):
            self._status_detail = (
                "尚未应用工况" if self.applied_index is None else "已应用工况"
            )
        self._refresh_status()

    def _manual_setpoint_requested(self, device_id: str, text: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        if not self.worker or not self.connected:
            self._status_detail = "手动设定失败 · 尚未连接"
            self._append_log("WARN", f"{device.label}: 尚未连接，忽略手动设定。")
            self._refresh_status()
            return
        if self.read_only:
            self._status_detail = "手动设定失败 · 只读模式"
            self._append_log("WARN", f"{device.label}: 只读模式禁止手动设定。")
            self._refresh_status()
            return
        if self.state in ("connecting", "applying", "shutting", "scanning"):
            self._status_detail = "手动设定失败 · 当前忙"
            self._refresh_status()
            return
        try:
            raw_value = float(text)
        except (TypeError, ValueError):
            self._status_detail = "手动设定失败 · 请输入数字"
            self._append_log("WARN", f"{device.label}: 手动设定不是数字：{text!r}")
            self._refresh_status()
            return
        if not math.isfinite(raw_value) or raw_value < 0:
            self._status_detail = "手动设定失败 · 必须是非负有限数字"
            self._refresh_status()
            return
        if device.full_scale <= 0 or device.max_setpoint <= 0:
            self._status_detail = "手动设定失败 · 满量程未确认"
            self._append_log(
                "WARN", f"{device.label}: 满量程/最大设定未确认，禁止手动写入。"
            )
            self._refresh_status()
            return
        target = round_to_decimals(raw_value, device.decimals)
        limit = min(device.full_scale, device.max_setpoint)
        if target > limit + 1e-12:
            self._status_detail = f"手动设定失败 · 上限 {limit:g} {device.unit}"
            self._refresh_status()
            return
        if abs(raw_value - target) > 1e-12:
            self._append_log(
                "INFO",
                f"{device.label}: 手动输入 {raw_value:g} 按 {device.decimals} 位"
                f"四舍五入为 {target:.{device.decimals}f}。",
            )
        card = self.cards.get(device_id)
        if card:
            card.setpoint_box.set_value(target, device.decimals)
        self._status_detail = (
            f"手动设定 · {device.label} → {target:.{device.decimals}f} "
            f"{device.unit}"
        )
        self._refresh_status()
        self.worker.manual_setpoint(device_id, target)

    def on_manual_finished(self, ok: bool, message: str) -> None:
        self._append_log("INFO" if ok else "ERROR", message)
        self._status_detail = "手动设定完成" if ok else "手动设定失败"
        if ok:
            self.applied_index = None
            self._update_header()
            self._refresh_row_states()
        self._refresh_status()
        self._update_actions()

    def change_device_source(self, device_id: str, column: str, header: str) -> None:
        mapping = self._mappings.get(device_id)
        if mapping and mapping.column == column:
            return
        if mapping is None:
            mapping = MappingConfig(device_id=device_id, column=column, header=header)
            self.cfg.excel.mappings.append(mapping)
        else:
            mapping.column = column
            mapping.header = header
        save_config(self.cfg)
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        else:
            self._rebuild_table_columns()
        self._rebuild_cards()
        self._append_log("INFO", f"设备 {device_id}: 来源列改为 {column}，连接保持。")

    def open_device_config(self, device_id: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        dialog = DeviceConfigDialog(
            self.cfg, device, self._mappings.get(device_id),
            self._available_columns, self._last_snapshots.get(device_id), self,
        )
        if not dialog.exec():
            return
        if dialog.result_device is None or dialog.result_mapping is None:
            return
        was_connected = bool(self.worker)
        if self.worker:
            self.stop_worker()
        for i, d in enumerate(self.cfg.devices):
            if d.id == device_id:
                self.cfg.devices[i] = dialog.result_device
                break
        found = False
        for i, m in enumerate(self.cfg.excel.mappings):
            if m.device_id == device_id:
                self.cfg.excel.mappings[i] = dialog.result_mapping
                found = True
                break
        if not found:
            self.cfg.excel.mappings.append(dialog.result_mapping)
        save_config(self.cfg)
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        else:
            self._rebuild_table_columns()
        self._rebuild_cards()
        self._append_log(
            "INFO",
            f"{device.label}: 设备设置已保存；气体 {dialog.result_device.gas}，"
            f"来源列 {dialog.result_mapping.column}。",
        )
        self._update_mode_labels()
        self._update_actions()
        if was_connected or self.cfg.ui_scan_confirmed or self.demo:
            self.connect_clicked()

    def open_settings(self) -> None:
        if self.worker and self.connected:
            answer = QMessageBox.question(
                self, "修改设置",
                "修改设备/串口/Excel 映射会断开当前连接。\n"
                "建议先全部归零，再继续。是否打开设置？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        dialog = SettingsDialog(self.cfg, self._available_columns, self)
        if not dialog.exec():
            return
        self.cfg = dialog.cfg
        was_connected = bool(self.worker)
        if self.worker:
            self.stop_worker()
        save_config(self.cfg)
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        else:
            self._rebuild_table_columns()
        self._rebuild_cards()
        self._append_log("INFO", "设置已保存；正在按新配置自动重连。")
        self._update_mode_labels()
        self._update_actions()
        if was_connected or self.cfg.ui_scan_confirmed or self.demo:
            self.connect_clicked()

    def open_diagnostics(self) -> None:
        dialog = DiagnosticsDialog(
            self.cfg,
            lambda: list(self._last_snapshots.values()),
            self.session,
            self,
        )
        dialog.exec()

    def show_about(self) -> None:
        QMessageBox.about(
            self, "关于",
            "Alicat 多气体工况控制台 v0.2\n\n"
            "通过 Alicat ASCII 串口协议控制多台 MFC；\n"
            "支持 Excel 列映射、上一/下一工况、全归零、\n"
            "回读校验、自动重连和只读安全模式。\n\n"
            "不是安全仪表，不能替代物理急停和硬件联锁。",
        )

    # ------------------------------------------------------------------
    # rendering
    # ------------------------------------------------------------------
    def _update_mode_labels(self) -> None:
        self.action_demo.setChecked(self.demo)
        self.action_readonly.setChecked(self.read_only)
        if self.read_only:
            self.safety_pill.setText("只读")
            self.safety_pill.setStyleSheet("font-size:10px; color:#B54708;")
            self.safety_pill.setVisible(True)
        else:
            self.safety_pill.setVisible(False)

    def _update_identity_ui(self) -> None:
        if not hasattr(self, "card_scroll"):
            return
        show = bool(self._identity_known or self.connected)
        self.card_scroll.setVisible(show)
        self.device_placeholder.setVisible(not show)
        if hasattr(self, "view_btn"):
            self.view_btn.setEnabled(show and self.state not in (
                "connecting", "applying", "shutting", "scanning"
            ))
        if hasattr(self, "action_bar"):
            self.action_bar.setVisible(show)

    def _update_connection_pill(self) -> None:
        if self.connected:
            online = sum(1 for s in self._last_snapshots.values() if s.online)
            total = len(self._last_snapshots)
            if total and online < total:
                color = "#B54708"
                tip = f"{online}/{total} 台设备在线，其余自动重连中"
            else:
                color = "#12B76A"
                tip = f"{online}/{total} 台设备在线" if total else "连接已建立"
            text = f"● {online}/{total}" if total else "●"
        elif self.worker and self.state in ("connecting", "scanning"):
            color, text, tip = "#2F6FED", "●", "正在连接"
        else:
            color, text, tip = "#98A2B3", "●", "未连接"
        self.conn_pill.setText(text)
        self.conn_pill.setToolTip(tip)
        self.conn_pill.setStyleSheet(f"font-size:11px; color:{color}; padding:0 2px;")

    def _update_header(self) -> None:
        if not self.conditions:
            self.condition_title.setText("尚未加载工况")
            self.condition_meta.setText("打开 Excel 后，用 W / S 或 ↑ / ↓ 逐条运行。")
            return
        cond = self.conditions[self.current_index]
        self.condition_title.setText(cond.display_name)
        bits = [
            f"压力 {cond.pressure_kpa:g} kPa" if cond.pressure_kpa is not None else "压力 —"
        ]
        bits.append(f"第 {self.current_index + 1}/{len(self.conditions)} 条")
        if self.applied_index == self.current_index:
            bits.append("已生效")
        elif self.read_only:
            bits.append("只读预览")
        else:
            bits.append("未应用")
        bits.append(f"源行 {cond.source_row}")
        self.condition_meta.setText(" · ".join(bits))

    def _append_trends(self, snapshots: list[DeviceSnapshot], now: float) -> None:
        by_id = {snap.device_id: snap for snap in snapshots}
        for device in self._devices:
            history = self._trend_history.setdefault(
                device.id, deque(maxlen=300)
            )
            snap = by_id.get(device.id)
            if snap is not None and snap.online:
                history.append((now, snap.mass_flow, snap.temperature))
            else:
                history.append((now, None, None))

    def _update_cards(self) -> None:
        cond = self.conditions[self.current_index] if self.conditions else None
        for device in self._devices:
            card = self.cards.get(device.id)
            if not card:
                continue
            card.set_mapping(self._mappings.get(device.id))
            snap = self._last_snapshots.get(device.id)
            card.update_snapshot(
                snap,
                cond.targets.get(device.id) if cond else None,
                self._supply_warnings.get(device.id),
            )
            if snap is None and self.state in ("connecting", "scanning"):
                card.set_connecting()
            card.set_trend(self._trend_history.get(device.id, ()))
        if hasattr(self, "card_board"):
            self.card_board.updateGeometry()

    def _set_state(self, state: str, message: str = "") -> None:
        self.state = state
        text = STATE_TEXT.get(state, state)
        colors = {
            "ready": ("rgba(236,253,243,0.9)", "#067647"),
            "degraded": ("rgba(255,250,235,0.9)", "#B54708"),
            "fault": ("rgba(254,243,242,0.9)", "#B42318"),
            "applying": ("rgba(239,248,255,0.9)", "#175CD3"),
            "shutting": ("rgba(254,243,242,0.9)", "#B42318"),
            "shut": ("rgba(255,250,235,0.9)", "#B54708"),
        }
        bg, fg = colors.get(state, ("rgba(242,244,247,0.8)", "#475467"))
        self._status_style = (
            f"color:{fg}; background:{bg}; padding:3px 8px; border-radius:7px;"
        )
        self.state_label.setStyleSheet(self._status_style)
        self._status_tooltip = f"{text}" + (f" · {message}" if message else "")
        self._refresh_status()

    def _refresh_status(self) -> None:
        poll = self.cfg.safety.poll_interval_ms
        detail = self._status_detail or STATE_TEXT.get(self.state, self.state)
        self.state_label.setText(f"{detail} · 轮询 {poll} ms")
        log_dir = getattr(self.session, "dir", "")
        self.state_label.setToolTip(
            f"{getattr(self, '_status_tooltip', '')}\n日志目录：{log_dir}"
        )

    def _update_actions(self) -> None:
        connected = bool(self.worker and self.connected)
        busy = self.state in ("connecting", "applying", "shutting", "scanning")
        has = bool(self.conditions)
        self.action_reload.setEnabled(bool(self.cfg.excel.path))
        self.previous_btn.setEnabled(has and not busy and self.current_index > 0)
        last = has and self.current_index >= len(self.conditions) - 1
        can_next = has and not busy and not (
            last and (self.read_only or self.applied_index is not None)
        )
        self.next_btn.setEnabled(can_next)
        self.action_settings.setEnabled(
            not busy and (connected or self._identity_known)
        )
        self.apply_btn.setEnabled(has and connected and not busy and not self.read_only)
        self.shut_btn.setEnabled(connected and not busy and not self.read_only)
        manual_enabled = connected and not busy and not self.read_only
        for card in self.cards.values():
            card.set_manual_enabled(manual_enabled)
        self.action_demo.setEnabled(not busy)
        self.action_readonly.setEnabled(not busy)
        self.view_btn.setEnabled(
            not busy and (self._identity_known or self.connected)
        )
        self._refresh_status()
        self.table.setEnabled(not busy)

    def _append_log(self, level: str, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        colors = {
            "ERROR": "#B42318",
            "WARN": "#B54708",
            "INFO": "#475467",
            "DEBUG": "#98A2B3",
        }
        color = colors.get(level.upper(), "#475467")
        if level.upper() == "INFO" and any(
            token in message for token in ("成功", "已连接", "已加载", "已归零", "完成")
        ):
            color = "#067647"
        self.session.ui_log(level, message, stamp)
        safe = html.escape(message.replace("\n", " "))
        self.log_view.append(
            f"<span style='color:#98A2B3'>[{stamp}]</span> "
            f"<span style='color:{color}; font-weight:600'>{html.escape(level.upper())}</span> "
            f"<span style='color:#344054'>{safe}</span>"
        )
        bar = self.log_view.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.session.event(level, message)

    def closeEvent(self, event) -> None:
        if self.applying:
            QMessageBox.information(self, "正在应用", "请等待应用完成后再关闭。")
            event.ignore()
            return
        if self.worker and self.connected and not self.read_only:
            box = QMessageBox(self)
            box.setWindowTitle("关闭")
            box.setText("设备仍在运行。关闭前要全部归零吗？")
            zero = box.addButton("归零后退出", QMessageBox.AcceptRole)
            keep = box.addButton("保持当前并退出", QMessageBox.DestructiveRole)
            box.addButton("取消", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is zero:
                self._close_after_shut = True
                self.shut_all()
                event.ignore()
                return
            if box.clickedButton() is not keep:
                event.ignore()
                return
        self.stop_worker()
        self.session.close()
        event.accept()

