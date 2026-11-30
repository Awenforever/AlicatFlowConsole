"""Main window: modern scientific instrument console with dynamic device mapping."""
from __future__ import annotations

import copy
import logging
import math
import os
import re
import shutil
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEasingCurve, QFileSystemWatcher, QMimeData, QPoint, QPointF,
    Property, QPropertyAnimation, QRect, QEvent, QParallelAnimationGroup,
    QSequentialAnimationGroup, QRectF, QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import (QGuiApplication, 
    QBrush, QCursor, QAction, QColor, QDrag, QFont, QIcon, QKeySequence,
    QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap,
    QPolygonF, QShortcut,
)
import openpyxl
from openpyxl.utils import column_index_from_string

from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFrame,
    QGraphicsOpacityEffect, QGridLayout, QHeaderView, QHBoxLayout, QLabel,
    QLayout, QLineEdit, QMainWindow,
    QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QStackedWidget,
    QAbstractItemDelegate, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QToolBar,
    QToolButton, QVBoxLayout, QWidget,
)

from .. import __version__
from ..config import APP_TITLE, load_config, logs_dir, save_config
from ..header_truth import detect_gas, detect_unit
from ..demo_profile import apply_demo_labels
from ..discovery import DiscoveredDevice
from ..excel_loader import (
    ExcelLoadError, _parse_number, load_workbook_data, retarget_conditions,
)
from ..models import (
    ApplyResult, AppConfig, Condition, ConnectionResult, DeviceConfig,
    DeviceSnapshot, MappingConfig, PortConfig, ShutResult, WorkbookData,
)
from ..experiment_stats import ExperimentStats
from ..dwell import SummaryRecorder
from ..protocol import (build_register_read, build_register_write,
                        normalize_gas, round_to_decimals)
from ..session import SessionLogger
from ..units import (conversion_factor, normalize_unit, same_unit)
from ..supply import SupplyMonitor, SupplyWarning
from openpyxl.utils import get_column_letter

from ..memory import Watchdog as MemoryWatchdog
from ..memory import sample as memory_sample
from ..memory import write_diagnostics as write_memory_diagnostics
from ..worker import EngineWorker
from .components import (
    AdaptiveLabel, ContextStrip, ElidedLabel, SectionHeader,
    ShiftWheelFilter,
    SpotlightOverlay, StatusStrip, Toast, TooltipController, use_rounded_scrollbars,
)
from .dialogs import (
    AboutDialog, DeviceConfigDialog, DeviceScanDialog,
    FlatCombo as _FlatCombo,
    ExcelFileDialog, ExcelImportDialog, ExitConfirmDialog, SettingsDialog,
)
from .diagnostics_dialog import DiagnosticsDialog
from .card_metrics import CardMetrics
from .titlebar import (ResizeGrip, TitleBar,
                       edge_at, rects_for_grips, title_bar_enabled)
from .icons import alicat_mark_icon, alicat_mark_pixmap, icon, role_icon
from .log_panel import LogPanel
from .theme import (
    GLASS_STYLE, POPUP_STYLE, card_style, device_color, dim_color,
    mix_with_white, tint,
)
from .trend import FlowTrendChart, TrendPoint
from .view_state import (
    ROLE_LABELS, SettleTracker, build_device_view_state, condition_status,
    deviation_pct,
)

ABNORMAL_CELL_ROLE = Qt.UserRole + 41
EDITED_CELL_ROLE = Qt.UserRole + 42
SPACER_ROLE = Qt.UserRole + 43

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


def _fmt_flow(value: float | None, unit: str = "") -> str:
    """Format a reading with as much precision as it actually has.

    One decimal was fine for 250 sccm but turned every sub-0.1 reading into
    "0.0"; the dial now shows three decimals when the number is small, two in
    the units range and one once it is tens or more.
    """
    if value is None:
        return "—"
    size = abs(value)
    digits = 3 if size < 1 else (2 if size < 10 else 1)
    return f"{value:.{digits}f}"


class DragHandle(QWidget):
    """Compact six-dot grip; borderless, always occupies its slot."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("拖动排序")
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

    def set_scale(self, scale: float) -> None:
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
                    dot, dot)
        p.end()


class SourceButton(QToolButton):
    """Click to pick a column; press-and-drag onto the table to bind it."""

    activated = Signal()
    drag_started = Signal()
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._press = QPoint()
        self._dragging = False

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        self._press = event.globalPosition().toPoint()
        self._dragging = False
        self.setDown(True)
        self.grabMouse()
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        if not self.isDown():
            super().mouseMoveEvent(event)
            return
        pos = event.globalPosition().toPoint()
        if not self._dragging:
            if (pos - self._press).manhattanLength() < 5:
                event.accept()
                return
            self._dragging = True
            self.drag_started.emit()
        self.drag_moved.emit(pos)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if not self.isDown():
            super().mouseReleaseEvent(event)
            return
        self.setDown(False)
        self.releaseMouse()
        pos = event.globalPosition().toPoint()
        if self._dragging:
            self._dragging = False
            self.drag_finished.emit(pos)
        else:
            self.activated.emit()
        event.accept()


class UnitButton(QToolButton):
    """Read-only unit label: the instrument decides, we only show it."""

    unit_changed = Signal(str)

    def __init__(self, unit: str, parent=None):
        super().__init__(parent)
        self.setObjectName("unitButton")
        self.setText((unit or "sccm").lower())
        self.setCursor(Qt.ArrowCursor)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setEnabled(False)
        self.setToolTip("设备单位（只读）：软件只按这个单位换算显示")
        self.setStyleSheet(
            "QToolButton#unitButton { border:none; background:transparent;"
            " font-size:11.2px; color:#667085; padding:0 1px; }"
        )


class CardBorder(QWidget):
    """Animated rounded ring painted over a card.

    Re-applying a stylesheet on hover/focus re-polishes the whole card and
    every child, which stutters on entry into the setpoint editor.  Painting
    a single rounded rect is cheap, so the ring can animate smoothly.
    """

    def __init__(self, parent, color: str):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self._color = QColor(color)
        self._progress = 0.0
        self._editing = False
        self._link = "offline"
        self._pulse = 1.0

    def set_link(self, mode: str) -> None:
        self._link = mode if mode in ("online", "offline", "connecting") else "offline"
        self.update()

    def pulse_value(self) -> float:
        return self._pulse

    def set_pulse(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._pulse) > 0.004:
            self._pulse = value
            self.update()

    pulse = Property(float, pulse_value, set_pulse)

    def _paint_link_bar(self, p: QPainter) -> None:
        h = self.height()
        if h <= 18:
            return
        if self._link == "offline":
            bar = QColor("#CBD5E1")
            alpha = 255
        elif self._link == "connecting":
            bar = QColor(self._color)
            alpha = int(70 + 170 * self._pulse)
        else:
            bar = QColor(self._color)
            alpha = 255
        bar.setAlpha(alpha)
        bar_rect = QRectF(1.4, 9.0, 3.2, max(1.0, h - 18.0))
        p.setPen(Qt.NoPen)
        p.setBrush(bar)
        p.drawRoundedRect(bar_rect, 1.6, 1.6)

    def progress_value(self) -> float:
        return self._progress

    def set_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._progress) > 0.002:
            self._progress = value
            self.update()

    progress = Property(float, progress_value, set_progress)

    def set_editing(self, active: bool) -> None:
        self._editing = bool(active)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._paint_link_bar(p)
        alpha = self._progress
        if alpha > 0.004:
            # Editing is shown by weight, not by swapping the identity colour:
            # a blue ring on a green device read as "this card became someone
            # else's".
            color = QColor(self._color)
            color.setAlpha(int(235 * alpha))
            rect = QRectF(self.rect()).adjusted(1.1, 1.1, -1.1, -1.1)
            p.setPen(QPen(color, 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, 9.6, 9.6)
        p.end()


class ViewToggleButton(QToolButton):
    """Compact icon-only switch between list and grid."""

    toggled = Signal()

    def __init__(self, mode: str = "list", parent=None):
        super().__init__(parent)
        self._mode = "grid" if mode == "grid" else "list"
        self.setObjectName("viewFlip")
        self.setFixedSize(34, 30)
        self.setIconSize(QSize(17, 17))
        self.setCursor(Qt.PointingHandCursor)
        self.setAutoRaise(True)
        self.clicked.connect(self._flip)
        self.set_mode(self._mode)

    def _flip(self) -> None:
        self.set_mode("grid" if self._mode == "list" else "list")
        self.toggled.emit()

    def set_mode(self, mode: str) -> None:
        self._mode = "grid" if mode == "grid" else "list"
        # Spring-like arrows plus the destination glyph communicate the flip.
        self.setIcon(icon("list" if self._mode == "grid" else "grid",
                          "#316CF4", 17))
        self.setToolTip("切换到列表" if self._mode == "grid" else "切换到网格")

    @property
    def mode(self) -> str:
        return self._mode


class CardBoard(QWidget):
    """List stack or grid, both drag-reorderable.

    The grid is always two columns; the tile grows from the 300 px design to
    its maximum, and past that the panel switches to the list instead of
    leaving a wide empty cell.
    """

    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8
    GRID_COLS = 2
    MAX_CELL_W = 520
    GRID_CARD_MIN = 300.0
    GRID_CARD_MAX = 460.0

    @classmethod
    def switch_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MAX + (cls.GRID_COLS - 1) * cls.GRID_GAP

    @classmethod
    def grid_min_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MIN + (cls.GRID_COLS - 1) * cls.GRID_GAP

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
        self._dragging_id: str | None = None
        self._pending_drag_id: str | None = None
        self._drag_press = QPoint()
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
        self._grid_cols = 2
        # Column changes are applied once the drag settles: rebuilding the grid
        # on every pixel of a splitter drag removed and re-added every card,
        # which showed up as the cards vanishing for a frame.
        self._grid_relayout = QTimer(self)
        self._grid_relayout.setSingleShot(True)
        self._grid_relayout.setInterval(90)
        self._grid_relayout.timeout.connect(self._apply_pending_columns)

    def _reset_horizontal_scroll(self) -> None:
        """A tile that was focused can leave the hidden h-scroll off-centre.

        The scroll bar is hidden (the grid is meant to fit the panel), so an
        offset is invisible in the UI but shows up as one tile at the far right
        with blank space to its left.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                widget.horizontalScrollBar().setValue(0)
                return
            widget = widget.parentWidget()

    def _budget_width(self) -> int:
        """Width the panel actually offers, not the width the tiles demand.

        Reading self.width() fed the layout's own result back in: cards forced
        a wide board, the wide board asked for more columns, and one tile grew
        without bound on a maximised window.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                return max(1, widget.viewport().width())
            widget = widget.parentWidget()
        return max(1, self.width())

    def _columns(self) -> int:
        # Two columns is the operator's hard boundary for this board: more
        # devices stack downwards, never sideways.
        return self.GRID_COLS if self.mode == "grid" else 1

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.mode == "grid":
            cols = self._columns()
            if getattr(self, "_splitter_dragging", False):
                # While the operator drags the divider only the cell size
                # changes; re-ordering tiles mid-drag is what made them blink.
                self._sync_grid_heights(cols)
                return
            self._sync_grid_heights(cols)
            if cols != self._grid_cols:
                self._wire_pending_cols = cols
                self._grid_relayout.start()

    def _apply_pending_columns(self) -> None:
        cols = self._columns()
        if cols == self._grid_cols:
            return
        self._grid_cols = cols
        self._apply_order()

    def _sync_grid_heights(self, cols: int) -> None:
        """Size every tile from one cell width, so its ratio never changes."""
        gap = self.GRID_GAP
        budget = self._budget_width()
        cell = (budget - (cols - 1) * gap) / max(1, cols)
        # A tile wider than this stops reading as a card; the panel switches
        # to the list view instead (see DevicePanel.LIST_AUTO_WIDTH).
        cell = min(cell, self.MAX_CELL_W)
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        width = int(round(cell))
        scale = max(0.85, min(2.6, cell / self.DESIGN_W))
        for card in self.cards.values():
            size_changed = card.width() != width
            if size_changed:
                card.setFixedWidth(width)
            # Height comes from the width the card really has: using the
            # board's guess here is what left a blank band under a tile when
            # the two disagreed.
            real_height = int(round(card.width() * self.DESIGN_H
                                    / self.DESIGN_W))
            if card.height() != real_height:
                card.set_grid_height(real_height)
            if hasattr(card, "set_ui_scale"):
                # From the target cell, not the card's current width: the old
                # order painted new-sized tiles with the previous scale, which
                # read as "the contents shrink, then grow".
                new_scale = scale
                changed = abs(getattr(card, "_applied_scale", 0.0) - new_scale) > 0.005
                if size_changed or changed:
                    try:
                        card.set_ui_scale(new_scale)
                        card._applied_scale = new_scale
                    except Exception as exc:  # noqa: BLE001 - one tile must not stop the rest
                        import logging
                        logging.getLogger(__name__).warning(
                            "card %s could not apply scale %.3f: %s",
                            card.device.id, new_scale, exc)

    def normalize_scales(self) -> None:
        """Re-apply one scale to every tile after a resize or DPI change.

        A screenshot showed two columns at different interior scales even
        though their boxes matched.  Whatever left a tile behind (a failed
        apply, a deferred polish, a monitor DPI change), this forces every
        card back to the same metrics once the resize has settled.
        """
        if self.mode != "grid" or not self.cards:
            return
        for card in self.cards.values():
            card._applied_scale = 0.0
        self._sync_grid_heights(max(1, self._grid_cols or self._columns()))
        self._enforce_grid_geometry()

    def _enforce_grid_geometry(self) -> None:
        """Give every tile the same cell geometry, whatever just happened.

        The layout plus the drag animation could leave a tile at a different
        size or a few pixels lower than its neighbours (the operator saw two
        columns with different card sizes).  After any relayout this stamps
        the exact rectangle for every index, so a tile can never drift.
        """
        if self.mode != "grid":
            return
        cols = max(1, self._grid_cols or self._columns())
        gap = self.GRID_GAP
        budget = self._budget_width()
        cell = int(round((budget - (cols - 1) * gap) / max(1, cols)))
        if cell <= 0:
            return
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        for index, device_id in enumerate(self._order):
            card = self.cards.get(device_id)
            if card is None:
                continue
            row, col = divmod(index, cols)
            card.setGeometry(col * (cell + gap), row * (height + gap),
                             cell, height)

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
        if self.mode == "grid":
            # A rebuild (Excel import, device add/remove) recreates cards at
            # their design size.  The board never resizes in that path, so
            # without this pass the new tiles kept different heights and
            # scales until the window was resized by hand.
            self._sync_grid_heights(max(1, self._grid_cols or self._columns()))
            self._enforce_grid_geometry()

    def _apply_order(self, animate: bool = False) -> None:
        if self._relayouting:
            return
        self._relayouting = True
        try:
            self._apply_order_inner(animate)
        finally:
            self._relayouting = False

    def _apply_order_inner(self, animate: bool) -> None:
        # One transaction: without this the cards are painted between the
        # removeWidget loop and the re-add, which is the blank frame.
        self.setUpdatesEnabled(False)
        try:
            self._apply_order_inner_body(animate)
        finally:
            self.setUpdatesEnabled(True)
            self.update()

    def _apply_order_inner_body(self, animate: bool) -> None:
        self._stop_animation()
        old_geometry = {
            device_id: card.geometry() for device_id, card in self.cards.items()
        }
        for card in self.cards.values():
            self._layout.removeWidget(card)
        if self.mode == "grid":
            cols = self._columns()
            self._grid_cols = cols
            for i, device_id in enumerate(self._order):
                # Fill the grid cell instead of centring a fixed-width card:
                # the panel width is the budget the operator gave us.
                self._layout.addWidget(
                    self.cards[device_id], i // cols, i % cols
                )
        else:
            for i, device_id in enumerate(self._order):
                self._layout.insertWidget(i, self.cards[device_id])
        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()
        if self.mode == "grid":
            self._reset_horizontal_scroll()
            QTimer.singleShot(0, self._reset_horizontal_scroll)
            self._enforce_grid_geometry()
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
        self._enforce_grid_geometry()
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
        cols = self._columns()
        col = min(cols - 1, max(0, int(x // slot_w)))
        row = max(0, int((y + 4) // slot_h))
        return max(0, min(len(rest), row * cols + col))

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

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if isinstance(obj, DragHandle):
            etype = event.type()
            if (etype == QEvent.Type.MouseButtonPress
                    and event.button() == Qt.LeftButton):
                card = obj.parentWidget()
                if isinstance(card, DeviceCard):
                    self._pending_drag_id = card.device.id
                    self._drag_press = event.globalPosition().toPoint()
                    obj.setCursor(Qt.ClosedHandCursor)
                    obj.grabMouse()
                    return True
            if etype == QEvent.Type.MouseMove and (
                    self._pending_drag_id or self._dragging_id):
                if self._dragging_id is None:
                    if (event.globalPosition().toPoint()
                            - self._drag_press).manhattanLength() < 4:
                        return True
                    self._begin_inplace_drag(self._pending_drag_id)
                    self._pending_drag_id = None
                self._drag_move(event.globalPosition().toPoint())
                return True
            if etype == QEvent.Type.MouseButtonRelease and (
                    self._pending_drag_id or self._dragging_id):
                obj.releaseMouse()
                obj.setCursor(Qt.OpenHandCursor)
                self._pending_drag_id = None
                self._finish_inplace_drag()
                return True
        # Dragging the card body is intentionally inert: only the grip in the
        # header may reorder a device.
        return super().eventFilter(obj, event)

    # -- in-place reorder (list view) ---------------------------------
    def _begin_inplace_drag(self, device_id: str) -> None:
        if not device_id or device_id not in self.cards:
            return
        self._dragging_id = device_id
        self._drag_candidate = None
        self._drag_candidate_at = 0.0
        self._drag_last_y = self.mapFromGlobal(QCursor.pos()).y()
        self._drag_original_order = list(self._order)
        card = self.cards[device_id]
        card.set_drag_active(True)
        card.raise_()

    def _drag_move(self, global_pos) -> None:
        device_id = self._dragging_id
        if not device_id or device_id not in self.cards:
            return
        pos = self.mapFromGlobal(global_pos)
        card = self.cards[device_id]
        if self._anim_group is None:
            # Follow the pointer while the slot is stable; the layout snaps
            # the card back whenever a reorder animation starts.
            dy = pos.y() - self._drag_last_y
            if dy:
                card.move(card.x(), card.y() + dy)
        self._drag_last_y = pos.y()
        target = self._target_index(device_id, pos.x(), pos.y())
        current = self._order.index(device_id)
        if target == current:
            self._drag_candidate = None
            self._autoscroll(global_pos)
            return
        # Hysteresis: a boundary wobble must not flip two cards back and
        # forth.  The new slot only commits after it is held for 90 ms.
        now = time.monotonic()
        if target != self._drag_candidate:
            self._drag_candidate = target
            self._drag_candidate_at = now
            self._autoscroll(global_pos)
            return
        if now - self._drag_candidate_at < 0.09:
            self._autoscroll(global_pos)
            return
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._drag_candidate = None
            self._apply_order(animate=True)
            self.cards[device_id].raise_()
        self._autoscroll(global_pos)

    def _autoscroll(self, global_pos) -> None:
        area = self._scroll_area()
        if area is None:
            return
        bar = area.verticalScrollBar()
        if bar.maximum() <= bar.minimum():
            return
        local = area.viewport().mapFromGlobal(global_pos)
        if local.y() < 28:
            bar.setValue(bar.value() - 18)
        elif local.y() > area.viewport().height() - 28:
            bar.setValue(bar.value() + 18)

    def _scroll_area(self):
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                return widget
            widget = widget.parentWidget()
        return None

    def _finish_inplace_drag(self) -> None:
        device_id = self._dragging_id
        if not device_id:
            return
        self._dragging_id = None
        card = self.cards.get(device_id)
        if card is not None:
            card.set_drag_active(False)
        changed = self._order != self._drag_original_order
        if changed:
            self.order_changed.emit(list(self._order))
        # The card is moved by hand while dragging, so its geometry no longer
        # matches its layout slot.  Without an explicit re-apply it keeps the
        # few pixels of drift it was dropped at — the "small misalignment" the
        # operator saw after letting go.
        self._stop_animation()
        self._apply_order(animate=changed)
        self._drag_original_order = []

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
            self.order_changed.emit(list(self._order))


ROLE_BY_GAS: dict[str, str] = {
    # fuels
    "CH4": "fuel", "H2": "fuel", "C2H4": "fuel", "C2H6": "fuel",
    "C3H8": "fuel", "C3H6": "fuel", "CO": "fuel", "C4H10": "fuel",
    # diluents / inert
    "N2": "diluent", "CO2": "diluent", "AR": "diluent", "HE": "diluent",
    "NE": "diluent", "KR": "diluent", "XE": "diluent",
    # coflow / oxidiser-ish bulk streams
    "AIR": "coflow", "O2": "coflow",
}


def infer_role(gas: str) -> str:
    """Semantic role from the gas name; never overrides a manual choice."""
    token = (gas or "").strip().upper()
    if not token:
        return "unknown"
    if token in ROLE_BY_GAS:
        return ROLE_BY_GAS[token]
    for key, role in ROLE_BY_GAS.items():
        if token.startswith(key) or key in token:
            return role
    return "unknown"


def _nameplate_detail(device) -> str:
    """Return the model/serial part of a device label, if it carries one.

    Demo labels look like "C2H4 · 21-1-02-0-500-500 · #470593"; the card
    header already shows the gas, so only the remainder is interesting.
    """
    label = (device.label or "").strip()
    gas = (device.gas or "").strip()
    if not label:
        return ""
    if gas and label.lower().startswith(gas.lower()):
        rest = label[len(gas):].lstrip(" ·")
        rest = rest.lstrip("-–—: ").strip(" ·")
        if rest:
            return rest
    # A label that is the instrument's own nameplate ("<model> · S/N 565229")
    # has no gas prefix.  The serial is the part that identifies the unit, so
    # it goes in the header and the full model stays in the tooltip.
    marker = label.upper().find("S/N")
    if marker >= 0:
        # "S/N 565229 · <model>": the header keeps only the serial, because the
        # card is narrow and the serial is what tells two units apart.
        serial = label[marker:].split("·")[0].strip()
        return serial or label
    return label


class RowIndicator(QWidget):
    """Small rounded marker that slides between the selected condition rows."""

    def __init__(self, parent=None, color: str = "#6366F1"):
        super().__init__(parent)
        self._color = QColor(color)
        self._ripple = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.hide()

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def ripple_value(self) -> float:
        return self._ripple

    def set_ripple(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._ripple) > 0.002:
            self._ripple = value
            self.update()

    ripple = Property(float, ripple_value, set_ripple)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        if self._ripple > 0.004:
            # A ring that grows out of the marker and fades: it marks "the
            # condition was applied again" without deforming the marker
            # itself, which read as an unnatural stretch before.
            grow = 0.6 + 1.8 * self._ripple
            halo = QColor(self._color)
            halo.setAlpha(int(110 * (1.0 - self._ripple) ** 1.6))
            painter.setPen(Qt.NoPen)
            painter.setBrush(halo)
            centre = QRectF(self.rect())
            wide = centre.width() * grow + 2.0
            high = centre.height() * grow
            painter.drawRoundedRect(
                QRectF(centre.center().x() - wide / 2.0,
                       centre.center().y() - high / 2.0, wide, high),
                wide / 2.0, wide / 2.0,
            )
        pen = QPen(self._color, 5.0)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        x = self.width() / 2.0
        painter.drawLine(QPointF(x, 3.0), QPointF(x, max(4.0, self.height() - 3.0)))


class IndicatorRipple(QWidget):
    """A fading ring that marks a re-apply, painted over the marker gutter.

    It lives in the gutter rather than inside the 12x16 marker, because a
    widget can only paint inside its own rectangle: the ring has to overflow
    the marker to read as a ring.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._progress = 0.0
        self._center = QPointF(0, 0)
        self._color = QColor("#245FD8")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.hide()

    def progress_value(self) -> float:
        return self._progress

    def set_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._progress) > 0.002:
            self._progress = value
            self.update()

    progress = Property(float, progress_value, set_progress)

    def start_at(self, center: QPointF, color: str) -> None:
        self._center = QPointF(center)
        self._color = QColor(color)
        self._progress = 0.0
        self.resize(self.parentWidget().size())
        self.show()
        self.raise_()

    def paintEvent(self, event) -> None:
        if self._progress <= 0.004:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        grow = 6.0 + 34.0 * self._progress
        alpha = int(150 * (1.0 - self._progress) ** 1.5)
        colour = QColor(self._color)
        colour.setAlpha(alpha)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(colour, 2.6))
        painter.drawEllipse(self._center, grow, grow * 1.15)



class MemoryBar(QWidget):
    """The little usage bar; painted, never a child of a layout font."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 6)
        self.ratio = 0.0
        self.colour = "#12B76A"

    def set_stats(self, used_mb: float, level: str) -> None:
        self.ratio = max(0.0, min(1.0, float(used_mb or 0.0) / 3000.0))
        self.colour = {"ok": "#12B76A", "warn": "#F79009",
                       "shed": "#EF6820", "exit": "#F04438"}.get(level, "#12B76A")
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#E7ECF3"))
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 3, 3)
        if self.ratio > 0:
            painter.setBrush(QColor(self.colour))
            painter.drawRoundedRect(
                QRectF(0, 0, max(3.0, self.width() * self.ratio), self.height()),
                3, 3)
        painter.end()


class MemoryChip(QWidget):
    """Compact memory indicator for the status bar.

    Built from real QLabels so its text is styled by the very same stylesheet
    as every other footer item; hand-painted text kept coming out a pixel or
    two smaller than its neighbours.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("memoryChip")
        self.setFixedHeight(20)
        self._used = 0.0
        self._level = "ok"
        self._font_source = None
        self.setToolTip("内存占用")
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        self.caption = QLabel("内存")
        self.caption.setObjectName("statusText")
        self.bar = MemoryBar(self)
        self.value = QLabel("0 MB")
        self.value.setObjectName("statusValue")
        line.addWidget(self.caption, 0, Qt.AlignVCenter)
        line.addWidget(self.bar, 0, Qt.AlignVCenter)
        line.addWidget(self.value, 0, Qt.AlignVCenter)

    def set_text_font(self, source) -> None:
        """Kept for callers; the stylesheet now owns the font."""
        self._font_source = source

    def _font(self):
        return self.value.font()

    def set_stats(self, used_mb: float, level: str, details: str = "") -> None:
        self._used = float(used_mb or 0.0)
        self._level = level or "ok"
        self.value.setText("{:.0f} MB".format(self._used))
        self.bar.set_stats(self._used, self._level)
        # The value grows with the number; without this the "MB" was clipped
        # by the width the bar allocated for the first "0 MB".
        layout = self.layout()
        if layout is not None:
            layout.activate()
        self.setFixedWidth(self.sizeHint().width())
        if details:
            self.setToolTip(details)

class SheetRail(QWidget):
    """Restrained round-cap mini-map: one short bar per sheet."""

    WIDTH = 12

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window_ref = window
        self.setFixedWidth(self.WIDTH)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._hover_index = -1
        self._levels: dict[int, float] = {}
        self._wave_timer = QTimer(self)
        self._wave_timer.setInterval(16)
        self._wave_timer.timeout.connect(self._wave_step)

    def _wave_step(self) -> None:
        groups = self._groups()
        moving = False
        for order in range(len(groups)):
            target = 1.0 if order == self._hover_index else 0.0
            current = self._levels.get(order, 0.0)
            nxt = current + (target - current) * 0.28
            if abs(nxt - target) < 0.01:
                nxt = target
            if abs(nxt - current) > 0.002:
                self._levels[order] = nxt
                moving = True
        if not moving:
            self._wave_timer.stop()
        self.update()

    def _group_at(self, y: float) -> int:
        groups = self._groups()
        gap = 9
        step = 3 + gap
        top = (self.height() - (len(groups) * step - gap)) / 2.0
        for order in range(len(groups)):
            center = top + order * step + 1.5
            if abs(y - center) <= 7:
                return order
        return -1

    def mouseMoveEvent(self, event) -> None:
        order = self._group_at(event.position().y())
        if order != self._hover_index:
            self._hover_index = order
            groups = self._groups()
            self.setToolTip(groups[order][0] if order >= 0 else "")
            controller = getattr(
                QApplication.instance(), "_flat_tooltip_controller", None
            )
            if controller is not None:
                controller.refresh_at(QCursor.pos())
            if not self._wave_timer.isActive():
                self._wave_timer.start()

    def leaveEvent(self, event) -> None:
        self._hover_index = -1
        self.setToolTip("")
        if not self._wave_timer.isActive():
            self._wave_timer.start()
        super().leaveEvent(event)

    def _groups(self):
        conditions = getattr(self.window_ref, "conditions", []) or []
        groups = []
        start = 0
        for i in range(1, len(conditions) + 1):
            if (i == len(conditions)
                    or conditions[i].sheet != conditions[start].sheet):
                groups.append((conditions[start].sheet, start, i - 1))
                start = i
        return groups

    def paintEvent(self, event) -> None:
        groups = self._groups()
        if not groups:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        current = getattr(self.window_ref, "current_index", 0)
        count = len(groups)
        gap = 9
        step = 3 + gap
        top = (self.height() - (count * step - gap)) / 2.0
        for order, (sheet, first, last) in enumerate(groups):
            y = top + order * step + 1.5
            active = first <= current <= last
            base = QColor("#316CF4" if active else "#CBD5E1")
            level = self._levels.get(order, 0.0)
            if level > 0.0:
                target = QColor("#1D4ED8" if active else "#94A3B8")
                base = QColor(
                    int(base.red() + (target.red() - base.red()) * level),
                    int(base.green() + (target.green() - base.green()) * level),
                    int(base.blue() + (target.blue() - base.blue()) * level),
                )
            extend = 3.0 * level
            pen = QPen(base, 3.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(
                QPointF(3 - extend, y), QPointF(self.WIDTH - 3 + extend, y)
            )

    def mousePressEvent(self, event) -> None:
        groups = self._groups()
        if not groups:
            return
        gap = 9
        step = 3 + gap
        top = (self.height() - (len(groups) * step - gap)) / 2.0
        y = event.position().y()
        for order, (sheet, first, last) in enumerate(groups):
            center = top + order * step + 1.5
            if abs(y - center) <= 5:
                self.window_ref.select_index(first)
                rows = getattr(self.window_ref, "_condition_rows", [])
                table_row = rows[first] if first < len(rows) else first
                item = self.window_ref.table.item(table_row, 0)
                if item is not None:
                    self.window_ref.table.scrollToItem(item)
                return


class DeviceCellDelegate(QStyledItemDelegate):
    """Identity rails, current-row marker and execution-status pills."""

    editingStarted = Signal()
    editingFinished = Signal()

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            editor.setObjectName("cellEditor")
            editor.setFrame(False)
            editor.setStyleSheet(
                "QLineEdit#cellEditor {"
                " font-size:12px; font-weight:600;"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
                " color:#182235; background:#FFFFFF;"
                " border:1px solid #316CF4; border-radius:4px;"
                " padding:0 5px;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
                "QLineEdit#cellEditor:focus {"
                " border:1px solid #316CF4; border-radius:4px;"
                " background:#FFFFFF; padding:0 5px;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
            )
            palette = editor.palette()
            palette.setColor(QPalette.Highlight, QColor("#2F6FED"))
            palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
            editor.setPalette(palette)
            alignment = index.data(Qt.TextAlignmentRole)
            editor.setAlignment(
                Qt.Alignment(alignment) if alignment is not None
                else Qt.AlignLeft | Qt.AlignVCenter
            )
            editor.setTextMargins(4, 0, 4, 0)
            editor.setFixedHeight(max(22, option.rect.height() - 3))
            # Commit on focus-out as well: the user does not have to press
            # Enter.  Enter still commits through the same path.
            editor.editingFinished.connect(
                lambda e=editor: self._commit_and_close(e)
            )
            QTimer.singleShot(0, editor.selectAll)
        self.editingStarted.emit()
        return editor

    def _commit_and_close(self, editor) -> None:
        if getattr(editor, "_commit_done", False):
            return
        editor._commit_done = True
        try:
            self.commitData.emit(editor)
        except RuntimeError:
            return
        try:
            self.closeEditor.emit(
                editor, QAbstractItemDelegate.EndEditHint.SubmitModelCache
            )
        except RuntimeError:
            pass

    def updateEditorGeometry(self, editor, option, index):
        rect = option.rect
        height = min(max(22, rect.height() - 3), 26)
        hint = editor.sizeHint().width()
        width = min(max(96, hint), max(96, rect.width() - 4))
        alignment = index.data(Qt.TextAlignmentRole)
        right = bool(alignment is not None and int(alignment) & int(Qt.AlignRight))
        x = rect.right() - width - 2 if right else rect.left() + 2
        editor.setGeometry(x, rect.top() + 1, width, height)

    def destroyEditor(self, editor, index):
        try:
            editor.editingFinished.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.editingFinished.emit()
        super().destroyEditor(editor, index)

    @staticmethod
    def _draw_status_icon(painter: QPainter, rect: QRectF, tone: str) -> None:
        center = rect.center()
        painter.save()
        if tone == "pending":
            pen = QPen(painter.pen().color(), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 4.4, 4.4)
        elif tone == "running":
            painter.setPen(Qt.NoPen)
            path = QPainterPath()
            path.moveTo(center.x() - 3.2, center.y() - 4.6)
            path.lineTo(center.x() + 4.6, center.y())
            path.lineTo(center.x() - 3.2, center.y() + 4.6)
            path.closeSubpath()
            painter.drawPath(path)
        elif tone == "applied":
            pen = QPen(painter.pen().color(), 2.2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPolyline([
                QPointF(center.x() - 4.4, center.y() + 0.2),
                QPointF(center.x() - 1.2, center.y() + 3.4),
                QPointF(center.x() + 4.6, center.y() - 3.6),
            ])
        elif tone == "history":
            pen = QPen(painter.pen().color(), 1.7)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 5.2, 5.2)
            painter.drawPolyline([
                QPointF(center.x() - 2.6, center.y()),
                QPointF(center.x() - 0.4, center.y() + 2.0),
                QPointF(center.x() + 2.8, center.y() - 2.4),
            ])
        else:
            pen = QPen(painter.pen().color(), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 4.6, 4.6)
            painter.drawLine(
                QPointF(center.x() - 2.2, center.y()),
                QPointF(center.x() + 2.2, center.y()),
            )
        painter.restore()

    STATUS_COLORS = {
        "pending": ("#F2F4F7", "#475467"),
        "running": ("#EFF4FF", "#1D4ED8"),
        "applied": ("#ECFDF3", "#067647"),
        "history": ("#F0FDF4", "#3F6212"),
        "shut": ("#FEF3E2", "#B54708"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.device_colors: dict[int, str] = {}
        self.status_column = -1
        self.statuses: dict[int, object] = {}
        self.current_row = -1
        self.error_rows: set[int] = set()
        self.warning_rows: set[int] = set()
        self.abnormal_rows: set[int] = set()
        self.edited_rows: set[int] = set()
        self.row_conditions: list[int] = []
        self.pick_mode = False
        self.hover_column = -1

    def paint(self, painter: QPainter, option, index) -> None:
        if index.data(SPACER_ROLE):
            painter.save()
            painter.fillRect(option.rect, QColor("#FFFFFF"))
            pen = QPen(QColor("#000000"), 3.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            viewport_width = self.parent().viewport().width()
            start = viewport_width / 2.0 - viewport_width / 4.0
            end = viewport_width / 2.0 + viewport_width / 4.0
            left = max(option.rect.left(), start)
            right = min(option.rect.right(), end)
            if right > left:
                y = option.rect.center().y()
                base = QColor("#98A2B3")
                gradient = QLinearGradient(start, y, end, y)
                gradient.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 0))
                gradient.setColorAt(0.2, QColor(base.red(), base.green(), base.blue(), 205))
                gradient.setColorAt(0.8, QColor(base.red(), base.green(), base.blue(), 205))
                gradient.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
                pen = QPen(QBrush(gradient), 3.0)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(QPointF(left, y), QPointF(right, y))
            painter.restore()
            return
        if index.data(EDITED_CELL_ROLE):
            # Draw the corrected cell explicitly: row selection must not hide
            # the orange "edited" text colour, but background stays normal.
            painter.save()
            selected = bool(option.state & QStyle.State_Selected)
            if selected:
                background = QColor("#E8F1FF")
            else:
                background = QColor("#FFFFFF")
            painter.fillRect(option.rect, background)
            painter.setPen(QColor("#B54708"))
            align = index.data(Qt.TextAlignmentRole)
            alignment = Qt.Alignment(int(align)) if align is not None else (
                Qt.AlignLeft | Qt.AlignVCenter)
            text = str(index.data(Qt.DisplayRole) or "")
            painter.drawText(option.rect.adjusted(9, 0, -9, 0), alignment, text)
            painter.restore()
        else:
            super().paint(painter, option, index)
        if index.data(ABNORMAL_CELL_ROLE):
            painter.save()
            if not (option.state & QStyle.State_Selected):
                painter.fillRect(option.rect, QColor(254, 205, 202, 118))
            painter.restore()
        if self.pick_mode and self.hover_column == index.column():
            painter.save()
            painter.fillRect(option.rect, QColor(49, 108, 244, 30))
            painter.restore()
        if index.column() == self.status_column:
            row_key = (self.row_conditions[index.row()]
                       if index.row() < len(self.row_conditions)
                       else index.row())
            status = self.statuses.get(row_key)
            if status is None:
                return
            bg, fg = self.STATUS_COLORS.get(status.tone, self.STATUS_COLORS["pending"])
            painter.save()
            rect = option.rect.adjusted(3, 4, -3, -4)
            pill = QRectF(rect.left() + max(0, (rect.width() - 30) / 2),
                          rect.top(), 30, max(18, rect.height()))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(bg))
            painter.drawRoundedRect(pill, 7, 7)
            painter.setPen(QColor(fg))
            painter.setBrush(QColor(fg))
            self._draw_status_icon(painter, pill, status.tone)
            painter.restore()
            return
        color = self.device_colors.get(index.column())
        if color:
            painter.save()
            rail = QColor(color)
            rail.setAlpha(170)
            painter.fillRect(option.rect.left(), option.rect.top(), 1,
                             option.rect.height(), rail)
            painter.restore()



class DeviceHeaderView(QHeaderView):
    """Paints device columns as solid color blocks matching their cards."""

    hoverSection = Signal(int)

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.device_colors: dict[int, str] = {}
        self.pick_mode = False
        self.pick_columns: set[int] = set()
        self.hovered_section = -1
        self.pick_color = "#2F6FED"
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setDefaultAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

    def mouseMoveEvent(self, event) -> None:
        index = self.logicalIndexAt(event.position().toPoint())
        if index != self.hovered_section:
            self.hovered_section = index
            self.viewport().update()
            self.hoverSection.emit(index)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self.hovered_section != -1:
            self.hovered_section = -1
            self.viewport().update()
            self.hoverSection.emit(-1)
        super().leaveEvent(event)

    def set_pick_mode(self, active: bool, columns: set[int] | None = None,
                      color: str | None = None) -> None:
        self.pick_mode = active
        self.pick_columns = set(columns or ())
        self.hovered_section = -1
        if color:
            self.pick_color = color
        self.viewport().update()

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        painter.save()
        painter.setClipRect(rect)
        color = self.device_colors.get(logical_index)
        eligible = (
            self.pick_mode and logical_index in self.pick_columns
        )
        hovered = eligible and logical_index == self.hovered_section
        if color:
            painter.fillRect(rect, tint(color, 0.94))
            painter.fillRect(rect.left(), rect.top(), 4, rect.height(),
                             QColor(color))
        elif hovered:
            painter.fillRect(rect, QColor("#DDEBFF"))
        else:
            painter.fillRect(rect, QColor("#FFFFFF"))
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1,
                         QColor("#EEF2F6"))
        text = self.model().headerData(
            logical_index, Qt.Horizontal, Qt.DisplayRole
        ) if self.model() else ""
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#175CD3" if hovered else
                              ("#175CD3" if eligible else "#101828")))
        painter.drawText(
            rect.adjusted(7, 3, -5, -3),
            Qt.AlignCenter | Qt.TextWordWrap,
            str(text or ""),
        )
        if eligible:
            painter.fillRect(rect.left(), rect.bottom() - 2, rect.width(), 2,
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
    # A percentage of the setpoint alone is meaningless at small flows: 2 % of
    # 0.05 slpm is 1 count, tighter than the sensor noise, so the card would
    # never read 完美.  The band is therefore the larger of the relative
    # tolerance and 0.5 % of full scale, which is the resolution the meter
    # actually offers.
    error = abs(actual - setpoint)
    band = max(abs(setpoint) * tolerance_pct / 100.0, full_scale * 0.005)
    wide = max(abs(setpoint) * max(8.0, tolerance_pct * 2) / 100.0,
               full_scale * 0.02)
    if actual > full_scale:
        return "#C0322F", af, sf, "超出满量程", False, True
    if error <= band:
        return device_color_hex, af, sf, "完美", True, False
    if error <= wide:
        return dim_color(device_color_hex), af, sf, "有偏差", False, False
    return "#C0322F", af, sf, "告警", False, True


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
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(10)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.16) % (math.pi * 2)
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
        self.setToolTip(f"读数 {_fmt(actual)} · 设定 {_fmt(setpoint)}")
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
        self.alert_tone = ""
        self.window: tuple[float, float] = (0.0, 1.0)
        self.show_setpoint_text = True
        self._phase = 0
        # Particle bursts: one spawn event releases a small group, so the
        # stream reads as puffs rather than a queue of single grains.  The
        # age/life pair drives a short, deterministic trail.
        self._particles: list[dict] = []
        self._spawn_clock = 0.0
        self._spawn_serial = 0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.setMinimumHeight(72)
        self.dial_offset = 0
        # Grid cards grow with the panel; the dial grows with them.
        self.scale = 1.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_scale(self, scale: float) -> None:
        scale = max(0.8, min(2.6, float(scale)))
        if abs(scale - self.scale) > 0.015:
            self.scale = scale
            self.update()

    def sizeHint(self) -> QSize:
        s = getattr(self, "scale", 1.0)
        return QSize(int(180 * s), int(92 * s))

    def set_alert_tone(self, tone: str) -> None:
        if tone != self.alert_tone:
            self.alert_tone = tone
            self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.16) % (math.pi * 2)
        self._advance_particles()
        self.update()

    def _advance_particles(self) -> None:
        """Release 1-3 grains at a time, then age the visible bunch."""
        if (not self.perfect or self.actual is None
                or abs(self.actual) < 1e-9):
            self._particles.clear()
            self._spawn_clock = 0.0
            return
        self._spawn_clock += 0.04
        if self._spawn_clock >= 0.28:
            self._spawn_clock = 0.0
            self._spawn_serial += 1
            burst = 1 + (self._spawn_serial * 5) % 3
            for spot in range(burst):
                seed = (self._spawn_serial * 17 + spot * 7) % 97
                # Each grain enters the arc at its own point instead of at the
                # dial's left end: a burst used to appear as one fat blob
                # because all of its grains were drawn on the same pixel.
                self._particles.append({
                    "age": 0.0,
                    "life": 3.85 + ((seed * 13) % 40) / 100.0,
                    "seed": seed,
                    "head": 0.02 + ((self._spawn_serial * 5 + spot * 3) % 9) * 0.045,
                    "band": ((self._spawn_serial * 2 + spot * 3) % 3) - 1,
                })
        for particle in self._particles:
            particle["age"] += 0.04
        self._particles = [
            particle for particle in self._particles
            if particle["age"] < particle["life"]
        ]

    def _sync_timer(self) -> None:
        if self.perfect:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._particles.clear()
            self._spawn_clock = 0.0

    ALARM_COLOR = "#C0322F"     # 告警: red
    WARN_COLOR = "#B54708"      # 异常: amber

    def tone_color(self) -> str:
        """State colour for the arc and the reading (never the empty slot)."""
        if self.alert_tone == "error":
            return self.ALARM_COLOR
        if self.alert_tone == "warn":
            return self.WARN_COLOR
        return self.color

    def _arc_brush(self) -> QBrush:
        """Same-family gradient: pale -> full colour on target -> darker past."""
        base = QColor(self.tone_color())
        pale = QColor(mix_with_white(base.name(), 0.55))
        dark = base.darker(158)
        grad = QLinearGradient(0, 0, max(1, self.width()), 0)
        grad.setColorAt(0.0, pale)
        grad.setColorAt(0.5, base)
        grad.setColorAt(1.0, dark)
        return QBrush(grad)

    @staticmethod
    def _arc_tone_at(base: QColor, across: float) -> QColor:
        """Colour of the progress arc at a horizontal position (0..1).

        Mirrors the gradient built in _arc_brush: pale at the left, the device
        colour in the middle, darker past the middle.
        """
        pale = QColor(mix_with_white(base.name(), 0.55))
        dark = QColor(base).darker(158)
        if across <= 0.5:
            other = pale
            t = across * 2.0
        else:
            other = dark
            t = (across - 0.5) * 2.0
        return QColor(
            round(base.red() + (other.red() - base.red()) * t),
            round(base.green() + (other.green() - base.green()) * t),
            round(base.blue() + (other.blue() - base.blue()) * t),
        )

    def _paint_particles(self, painter: QPainter, cx: float, cy: float,
                         radius: float, stroke: int) -> None:
        """Locked on target: irregular grains drift from the scale start and
        converge, linearly, onto the setpoint graduation.

        Each grain wanders a little on its own (a few sine terms at
        incommensurate rates read as Brownian drift) while its position along
        the arc advances at a constant rate toward the target tick.
        """
        if self.actual is None or abs(self.actual) < 1e-9:
            return                                  # nothing flowing, no show
        base = QColor(self.tone_color())
        # Converge on the arc's own end (the reading), not on the setpoint
        # graduation: the stream belongs to the filled arc.
        target = self.af
        t = self._phase
        for particle in self._particles:
            u = min(1.0, particle["age"] / particle["life"])
            seed = particle["seed"]
            # Larger exponent: the grains cover the first part of the arc at a
            # fair pace, then bleed off speed so the last stretch crawls into
            # the tick instead of arriving with a snap.  The head offset means
            # grains of one burst start at different points along the arc, so
            # they read as separate beads rather than one swelling dot.
            head = particle.get("head", 0.0)
            ease = 1.0 - (1.0 - u) ** 5.2
            travel = head + (1.0 - head) * ease
            ang = math.pi * (1.0 - target * travel)
            # The lane is clamped by the grain radius so no bead hangs over
            # the arc edge, which read as a stray dot floating outside it.
            size = stroke * (0.085 + 0.055 * (seed % 7) / 7.0)
            room = max(0.0, stroke / 2.0 - size - stroke * 0.07 - 0.5)
            band = particle.get("band", 0)
            r = radius + band * room
            px = math.cos(ang) * r
            py = -math.sin(ang) * r
            # Brownian wobble: two incommensurate sines per axis, calmer as
            # the grain nears the tick.  The seed keeps every grain in a
            # burst on its own path without making the trail a fixed queue.
            wob = stroke * 0.07 * (1.0 - u) ** 0.5
            jx = wob * (math.sin(t * 2.7 + seed * 0.61) * 0.7
                        + math.sin(t * 6.1 + seed * 0.22) * 0.3)
            jy = wob * (math.cos(t * 3.3 + seed * 0.43) * 0.7
                        + math.cos(t * 7.9 + seed * 0.17) * 0.3)
            # Hold the grains near-full strength for most of the run: the old
            # sine fade left them washed out exactly where they should read as
            # a stream, and the tail only dims as it lands on the arc end.
            fade = 0.55 + 0.45 * math.sin(math.pi * u) ** 0.45
            # The grain takes the colour of the arc it is sitting on: a light
            # tint where the arc is pale, the deep tone near the tick.  A
            # single pale colour everywhere made the pile at the tick look
            # white against the dark end of the arc.
            # Take the colour of the arc directly under the grain: the arc is
            # a left-to-right gradient (pale -> colour -> deep), so sampling it
            # by x is the only way to avoid a pale patch before the tick.
            # One deep tone for every grain.  Sampling the arc colour made the
            # beads on the pale half read as white specks, which is exactly
            # what looked unnatural; a deeper tone can never do that.
            grain = QColor(base).darker(122)
            grain.setAlpha(int(120 + 90 * fade) if seed % 3 else 235)
            painter.setPen(Qt.NoPen)
            painter.setBrush(grain)
            # (size is computed above, before the lane clamp)
            if seed % 3 == 0:
                core = QColor(base).darker(146)
                core.setAlpha(190)
                painter.setBrush(core)
                painter.drawEllipse(
                    QPointF(cx + px + jx, cy + py + jy), size * 0.72, size * 0.72)
                painter.setBrush(grain)
            painter.drawEllipse(QPointF(cx + px + jx, cy + py + jy), size, size)

    def set_values(self, actual: float | None, setpoint: float | None,
                   full_scale: float, tolerance_pct: float, unit: str,
                   device_color_hex: str,
                   window: tuple[float, float] | None = None) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale
        self.tolerance_pct = tolerance_pct
        self.unit = unit
        self.device_color = device_color_hex
        # af/sf are display fractions owned by paintEvent (window-relative);
        # the full-scale fractions from _flow_visual must not overwrite them.
        self.color, _af, _sf, self.status, self.perfect, self.alarm = (
            _flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color_hex)
        )
        if window:
            self.window = (float(window[0]), float(window[1]))
        # A stable tooltip: rewriting it every poll made the flat tooltip
        # vanish as soon as the pointer moved over a live card.
        self._sync_timer()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # The dial sits on the bottom edge of its box and the reading lives
        # inside the arc; anchoring at ~2/3 height left a dead band under the
        # number that made the tile look bottom-heavy.
        cx, cy = w / 2, h * 0.96
        radius = min(w * 0.46, h * 0.88)
        lo, hi = self.window or (0.0, self.full_scale)
        if hi - lo < 1e-9:
            lo, hi = 0.0, max(1e-9, self.full_scale)
        span = hi - lo

        def frac(value: float) -> float:
            return max(0.0, min(1.0, (value - lo) / span))

        target_af = frac(self.actual) if self.actual is not None else self.af
        target_sf = frac(self.setpoint) if self.setpoint is not None else self.sf
        self._target_af = target_af
        self._target_sf = target_sf
        # Ease the *drawn* fractions toward the window-relative targets.  The
        # setpoint is the middle graduation, so a converged gauge parks the
        # marker at 0.5 and grows the arc from the centre to the reading.
        moving = False
        for name, target in (("af", target_af), ("sf", target_sf)):
            current = getattr(self, name)
            if abs(target - current) > 0.0004:
                setattr(self, name, current + (target - current) * 0.22)
                moving = True
            else:
                setattr(self, name, target)
        if moving or (self.perfect and not self.alert_tone):
            if not self._timer.isActive():
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()
        cy += getattr(self, "dial_offset", 0)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        # One pixel thicker than before: the grains now ride lanes inside the
        # band, and they need the room to stay separate.
        # A large dial needs a heavier band or it reads as a hairline.
        stroke_boost = 1.0 + 0.32 * max(0.0, self.scale - 1.35)
        stroke = int(round((9 if w < 250 else 10) * self.scale * stroke_boost))

        # The empty slot never changes colour: only the progress arc and the
        # reading speak for the state, so the dial stays calm under an alarm.
        painter.setPen(QPen(QColor(185, 198, 216, 89), stroke,
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, 180 * 16, -180 * 16)
        # Fill from the scale's left end to the reading with a same-family
        # gradient: pale at the low end, the full colour on target, darker
        # past it.  The setpoint sits at the middle graduation, so a settled
        # loop fills exactly half the dial.
        if self.af > 0.001:
            painter.setPen(QPen(self._arc_brush(), stroke,
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect, 180 * 16, -int(self.af * 180 * 16))

        # A gas mismatch is not a "locked on target" moment: the particles
        # belong to a healthy loop only.
        if self.perfect and not self.alert_tone:
            self._paint_particles(painter, cx, cy, radius, stroke)
        if self.perfect and self.actual is not None and abs(self.actual) < 1e-9:
            self.actual_marker_hidden = True
        else:
            self.actual_marker_hidden = False

        if self.setpoint is not None and self.full_scale > 0:
            angle = math.radians(180 - 180 * self.sf)
            mark = self.scale
            p1 = (cx + (radius - 10 * mark) * math.cos(angle),
                  cy - (radius - 10 * mark) * math.sin(angle))
            p2 = (cx + (radius + 4 * mark) * math.cos(angle),
                  cy - (radius + 4 * mark) * math.sin(angle))
            # Slender needle, always neutral: the setpoint graduation is a
            # fixed reference and must not borrow the state colour.
            pen = QPen(QColor("#475467"), 0.9 * self.scale)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(*p1), QPointF(*p2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawEllipse(QPointF(*p2), 1.7 * self.scale,
                                1.7 * self.scale)
            # The halo is suppressed near the top of the arc, where it would
            # bloom over the readout caption.
            top_clear = p2[1] > cy - radius * 0.72
            if self.perfect and top_clear:
                # "Locked on target": two concentric ripples that expand and
                # fade from the marker, plus a steady inner glow.  Reads as a
                # confirmation ring rather than a random sparkle.
                cycle = (self._phase / (2 * math.pi)) % 1.0
                for offset, spread in ((0.0, 13.0), (0.5, 9.0)):
                    t = (cycle + offset) % 1.0
                    ring_r = 2.0 + spread * t
                    alpha = int(120 * (1.0 - t) ** 2)
                    if alpha <= 2:
                        continue
                    ring = QColor(self.device_color)
                    ring.setAlpha(alpha)
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(ring, 1.4))
                    painter.drawEllipse(QPointF(*p2), ring_r, ring_r)
                glow = QColor(self.device_color)
                glow.setAlpha(46)
                painter.setPen(Qt.NoPen)
                painter.setBrush(glow)
                painter.drawEllipse(QPointF(*p2), 4.4, 4.4)

        font = QFont(self.font())
        font.setPointSizeF((8.0 if w < 250 else 8.5) * self.scale)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#98A2B3"))
        font.setPointSizeF((21 if w < 250 else 23) * self.scale)
        font.setBold(True)
        painter.setFont(font)
        # A negative reading keeps a reserved minus slot at the left of the
        # number, so the digits stay put when the sign appears.  Digits and
        # sign are decided here together: letting the tone latch colour one
        # of them and not the other is what made the number look late.
        metrics = painter.fontMetrics()
        sign_w = metrics.horizontalAdvance("-") + 2
        negative = self.actual is not None and self.actual < 0
        painter.setPen(QColor("#C0322F" if negative else self.tone_color()))
        magnitude = abs(self.actual) if self.actual is not None else None
        actual_text = _fmt_flow(magnitude)
        # The number keeps the centre it always had; the sign moves left
        # into space beside it.  Centring sign+number together was what
        # pushed every reading to the right once the slot existed.
        digits_w = metrics.horizontalAdvance(actual_text)
        digits_left = (w - digits_w) / 2.0
        unit_top = h - int(round(19 * self.scale))
        # The reading sits in a box that grows with the dial: a fixed 30 px
        # box clipped the glyphs once the font passed ~22 px, which is why a
        # large tile showed bracket-like fragments instead of digits.
        digits_h = int(round(30 * self.scale))
        if negative:
            painter.drawText(QRectF(digits_left - sign_w,
                                    unit_top - digits_h, sign_w, digits_h),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - digits_h,
                                digits_w, digits_h),
                         Qt.AlignCenter, actual_text)

        font.setPointSizeF((9.5 if w < 250 else 10.5) * self.scale)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#667085"))
        painter.drawText(QRectF(0, unit_top, w, int(round(15 * self.scale))),
                         Qt.AlignCenter, self.unit)





        painter.end()


class MiniGauge(QWidget):
    """Full-scale manometer: thin 240° dial, teardrop needle, window sector."""

    START = -120.0   # dial degrees at 0 % FS (0 deg = straight up)
    SPAN = 240.0     # degrees travelled from 0 % to 100 % FS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.full_scale = 1.0
        self.setpoint = None
        self.actual = None
        self.window = (0.0, 1.0)
        self.color = "#2F6FED"
        self.unit = ""
        self._angle = self.START   # degrees, 0 = up
        self._velocity = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setMinimumSize(44, 54)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # -- geometry ---------------------------------------------------------
    def ratio_for(self, value) -> float:
        if not self.full_scale or value is None:
            return 0.0
        return max(0.0, min(1.0, value / self.full_scale))

    def angle_for(self, ratio) -> float:
        """Dial degrees for a 0..1 ratio: the single mapping used by every
        element (track, sector, ticks, setpoint mark and needle)."""
        ratio = max(0.0, min(1.0, ratio))
        return self.START + ratio * self.SPAN

    @staticmethod
    def qt_angle(degrees: float) -> float:
        """Convert dial degrees (0 = up, clockwise) to Qt's arc convention
        (0 = 3 o'clock, counter-clockwise positive)."""
        return 90.0 - degrees

    # -- animation --------------------------------------------------------
    def set_values(self, actual, setpoint, full_scale, unit, color,
                   window) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale or 1.0
        self.unit = unit
        self.color = color
        self.window = window
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _target_angle(self) -> float:
        return self.angle_for(self.ratio_for(self.actual))

    def _tick(self) -> None:
        target = self._target_angle()
        # Spring + damping: overshoot, settle, never teleport.
        self._velocity += (target - self._angle) * 0.075
        self._velocity *= 0.90
        self._velocity = max(-9.0, min(9.0, self._velocity))
        self._angle += self._velocity
        if abs(target - self._angle) < 0.05 and abs(self._velocity) < 0.05:
            self._angle = target
            self._velocity = 0.0
            self._timer.stop()
        self.update()

    # -- painting ---------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        cx, cy = w / 2.0, h * 0.58
        radius = max(6.0, min(w * 0.46, h * 0.46))
        rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)
        track_w = 2.0

        # 1. Flat thin dial track.
        p.setPen(QPen(QColor("#E7ECF4"), track_w, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(rect, int(self.qt_angle(self.START) * 16),
                  -int(self.SPAN * 16))

        # 2. Magnifier window: sector from the pivot plus a heavier arc on the
        #    track.  Both use angle_for(), so they cannot drift apart.
        if self.full_scale > 0:
            lo, hi = self.window
            start = self.ratio_for(lo)
            end = self.ratio_for(hi)
            if end > start:
                tint = QColor(self.color)
                a0 = self.angle_for(start)
                sweep = (end - start) * self.SPAN
                sector = QPainterPath()
                sector.moveTo(cx, cy)
                sector.arcTo(rect, self.qt_angle(a0), -sweep)
                sector.closeSubpath()
                tint.setAlpha(46)
                p.setPen(Qt.NoPen)
                p.setBrush(tint)
                p.drawPath(sector)
                tint.setAlpha(210)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(tint, track_w + 1.6, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(rect, int(self.qt_angle(a0) * 16), -int(sweep * 16))

        # 3. Five ticks, ends and quarter points.
        p.setPen(QPen(QColor("#C3CCDA"), 1.0, Qt.SolidLine, Qt.FlatCap))
        for i in range(5):
            ang = math.radians(self.angle_for(i / 4.0))
            r1 = radius - 1.0
            r2 = radius - 5.5
            p.drawLine(
                QPointF(cx + r1 * math.sin(ang), cy - r1 * math.cos(ang)),
                QPointF(cx + r2 * math.sin(ang), cy - r2 * math.cos(ang)),
            )

        # 4. Setpoint mark: the magnifier's centre lands here.
        if self.setpoint is not None:
            ang = math.radians(self.angle_for(self.ratio_for(self.setpoint)))
            mark = QColor(self.color)
            mark.setAlpha(150)
            p.setPen(QPen(mark, 1.6, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(
                QPointF(cx + (radius + 1.5) * math.sin(ang),
                        cy - (radius + 1.5) * math.cos(ang)),
                QPointF(cx + (radius - 7.0) * math.sin(ang),
                        cy - (radius - 7.0) * math.cos(ang)),
            )

        # 5. Teardrop needle: hair-thin tail, pointed tip, no end dots.
        ang = math.radians(self._angle)
        ux, uy = math.sin(ang), -math.cos(ang)
        vx, vy = math.cos(ang), math.sin(ang)
        length = radius - 5.0
        tip = QPointF(cx + ux * length, cy + uy * length)
        widest = 0.10 * length
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2B3648"))
        p.drawPolygon(QPolygonF([
            tip,
            QPointF(cx + ux * widest + vx * 1.9, cy + uy * widest + vy * 1.9),
            QPointF(cx - ux * 2.4 + vx * 0.45, cy - uy * 2.4 + vy * 0.45),
            QPointF(cx - ux * 2.4 - vx * 0.45, cy - uy * 2.4 - vy * 0.45),
            QPointF(cx + ux * widest - vx * 1.9, cy + uy * widest - vy * 1.9),
        ]))
        p.end()

class SetpointInput(QLineEdit):
    """A setpoint line edit that tells the main window when it owns focus."""

    focus_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("setpointInput")
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setFixedHeight(22)
        self.setToolTip("输入后 Enter 确认")
        self.setStyleSheet(
            "QLineEdit#setpointInput {"
            " font-size:11px; font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            " color:#101828; background:#FFFFFF;"
            " border:1px solid rgba(185,198,216,0.75); border-radius:6px;"
            " padding:2px 5px;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:focus {"
            " border:2px solid #2F6FED; background:#FFFFFF;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled {"
            " color:#98A2B3; background:rgba(248,250,252,0.7); }"
        )
        pal = self.palette()
        pal.setColor(QPalette.Highlight, QColor("#2F6FED"))
        pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
        self.setPalette(pal)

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
        self._plain = False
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
        self.check.setToolTip("确认（Enter）")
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

    def set_plain(self, plain: bool) -> None:
        """Render the setpoint as typography, with an inline focus edit."""
        self.caption.setVisible(False)
        self.check.setVisible(False)
        self._plain = plain
        self.setFixedHeight(24)
        self.input.setFixedWidth(56)
        self.input.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setFixedWidth(68)
        if plain:
            self.input.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            # Read as typography, never as a form field: the caret is the
            # only cue that it can be edited.
            self.input.setCursor(Qt.IBeamCursor)
            self.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                " font-size:13px; font-weight:600;"
                " color:#182235; background:transparent; border:none;"
                " padding:0; }"
                "QLineEdit#setpointInput:focus {"
                " background:transparent; border:none; padding:0;"
                " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
                "QLineEdit#setpointInput:disabled { color:#98A2B3;"
                " background:transparent; }"
            )

    def set_value(self, value: float | None, decimals: int | None = None) -> None:
        if decimals is not None:
            decimals = max(0, min(8, int(decimals)))
        if (value == self._value and decimals in (None, self.decimals)
                and not self.input.hasFocus()):
            return
        if decimals is not None:
            self.decimals = decimals
        self._value = value
        if not self.input.hasFocus():
            self.input.setText(
                "" if value is None else f"{value:.{self.decimals}f}"
            )
        if self._plain:
            width = max(48, self.input.fontMetrics().horizontalAdvance(
                self.input.text() or "0.000"
            ) + 4)
            self.input.setFixedWidth(width)
            self.setFixedWidth(width + 2)
        self.input.setToolTip(f"设定值（{self.unit}）· Enter 确认")

    def set_tone(self, tone: str) -> None:
        """Colour the setpoint with the card's state.

        The setpoint is part of the same statement as the reading: when the
        loop is in 告警 the target turns red too, instead of staying black
        beside a red reading.
        """
        ink = {"error": "#C0322F", "warn": "#B54708"}.get(tone)
        if ink is None:
            ink = "#98A2B3" if tone == "muted" else "#182235"
        if getattr(self, "_tone_ink", None) == ink:
            return
        self._tone_ink = ink
        base = (
            "QLineEdit#setpointInput {"
            f" font-size:{'13px' if self._plain else '15.5px'};"
            " font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            f" color:{ink}; background:transparent; border:none; padding:0; }}"
            "QLineEdit#setpointInput:focus {"
            " background:transparent; border:none; padding:0;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled { color:#98A2B3;"
            " background:transparent; }"
        )
        self.input.setStyleSheet(base)
        self.caption.setStyleSheet(
            f"font-size:9.5px; color:{ink}; font-weight:600;"
            if ink not in ("#182235", "#98A2B3")
            else "font-size:9.5px; color:#667085;"
        )

    def set_enabled(self, enabled: bool) -> None:
        self.input.setEnabled(enabled)
        self.check.setEnabled(enabled)
        if not enabled:
            self.input.setToolTip("连接后可手动设定")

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


class RoleEmoji(QWidget):
    """Small emoji-style role mark that also works without a colour emoji font."""

    def __init__(self, parent=None):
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
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width() / 15.0, self.height() / 16.0)
        p.setPen(Qt.NoPen)
        ink = QColor(getattr(self, "_color", "#667085") or "#667085")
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
        p.end()


class DeviceCard(QFrame):
    # Height a list card sets aside for its alert strip.  It is part of the
    # card from the start, so an alarm never makes the list jump.  One line of
    # 9.5 px text needs 17; 18 rounds it and costs the list almost nothing.
    ALERT_RESERVE = 18
    """Instrument channel card; list and grid share one data state."""

    configure_requested = Signal(str)
    gas_change_requested = Signal(str, str)
    source_change_requested = Signal(str, str, str)
    source_pick_requested = Signal(str)
    unbind_requested = Signal(str)
    source_drag_started = Signal(str)
    source_drag_moved = Signal(str, QPoint)
    source_drag_finished = Signal(str, QPoint)
    unit_change_requested = Signal(str, str)
    manual_setpoint_requested = Signal(str, str)
    manual_editing_changed = Signal(str, bool)

    def __init__(self, device: DeviceConfig, index: int,
                 port_label: str = "",
                 source_columns: list[tuple[str, str]] | None = None,
                 view_mode: str = "list",
                 tolerance_pct: float = 2.0,
                 trend_window_s: float = 60.0,
                 parent=None):
        super().__init__(parent)
        self.device = device
        self.color = device_color(index)
        self.port_label = port_label or device.port_id or "未配置串口"
        self.source_columns = list(source_columns or [])
        self.view_mode = view_mode if view_mode in ("list", "grid") else "list"
        self.tolerance_pct = tolerance_pct
        self.trend_window_s = trend_window_s
        self.is_grid = self.view_mode == "grid"
        self._settle = SettleTracker()
        self.mapping: MappingConfig | None = None
        self._accent = self.color
        self._editing = False
        self._recent_actuals: list[float | None] = []
        self._state = None
        self.setObjectName("deviceCard")
        self.setStyleSheet(card_style(self.color))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        # Hover/edit ring lives on an overlay: no stylesheet churn per event.
        self._border = CardBorder(self, self.color)
        self._border.setGeometry(self.rect())
        self._hover_anim = QPropertyAnimation(self._border, b"progress", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._link_mode = "offline"
        self._pulse = QPropertyAnimation(self._border, b"pulse", self)
        self._pulse.setDuration(900)
        self._pulse.setStartValue(0.0)
        self._pulse.setEndValue(1.0)
        self._pulse.setEasingCurve(QEasingCurve.InOutSine)
        self._pulse.setLoopCount(-1)

        self.drag_handle = DragHandle(self)
        self.source_btn = SourceButton(self)
        self.source_btn.setCheckable(True)
        self.source_btn.setAutoRaise(True)
        self.source_btn.setFixedSize(20, 20)
        self.source_btn.setIconSize(QSize(15, 15))
        self.source_btn.setFocusPolicy(Qt.NoFocus)
        self.source_btn.setCursor(Qt.PointingHandCursor)
        self.source_btn.setToolTip("选择来源列（可拖到表格列上直接关联）")
        self.source_btn.setStyleSheet(
            "QToolButton#sourceButton { border:none; background:transparent;"
            " border-radius:5px; padding:0; }"
            "QToolButton#sourceButton:hover { background:#EFF4FF; }"
            "QToolButton#sourceButton:pressed { background:#E0EAFF; }"
            "QToolButton#sourceButton:checked { background:#EFF4FF; }"
        )
        self.source_btn.setObjectName("sourceButton")
        self._set_source_icon()
        self.source_btn.activated.connect(
            lambda: self.source_pick_requested.emit(self.device.id)
        )
        self.source_btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.source_btn.customContextMenuRequested.connect(self._source_menu)
        self.source_btn.drag_started.connect(
            lambda: self.source_drag_started.emit(self.device.id)
        )
        self.source_btn.drag_moved.connect(
            lambda pos: self.source_drag_moved.emit(self.device.id, pos)
        )
        self.source_btn.drag_finished.connect(
            lambda pos: self.source_drag_finished.emit(self.device.id, pos)
        )
        self.source_btn.setVisible(True)

        self.role_mark = QLabel()
        self.role_mark.setFixedSize(18, 18)
        self.role_mark.setAlignment(Qt.AlignCenter)
        self.role_text = QLabel(ROLE_LABELS.get(
            (device.role or "unknown").lower(), ROLE_LABELS["unknown"]
        ))
        self.role_text.setStyleSheet(
            "background:#F2F4F7; color:#667085; border-radius:5px;"
            " padding:1px 5px; font-size:9px; font-weight:600;"
        )
        self.role_mark.setVisible(False)
        self.role_text.setVisible(False)
        self._refresh_role()

        self.gas_button = QToolButton(self)
        self.gas_button.setObjectName("gasButton")
        self.gas_button.setPopupMode(QToolButton.InstantPopup)
        self.gas_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.gas_button.setCursor(Qt.PointingHandCursor)
        self.gas_button.setAutoRaise(True)
        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setToolTip("选择气体")
        self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            " font-weight:700; font-size:17px; color:#182235; padding:0 1px; }"
            "QToolButton#gasButton:hover { color:#316CF4; }"
            "QToolButton#gasButton::menu-indicator { width:9px; }"
        )
        self._build_gas_menu(device)
        self._sync_gas_width()

        detail = self.port_label
        nameplate = _nameplate_detail(device)
        if nameplate:
            detail = nameplate
        # The list row has room for the nameplate, so it keeps it.  A grid
        # tile shows the Unit id alone: the serial would crowd the tile.
        self._identity_list = f"Unit {device.unit_id} · {detail}"
        self._identity_grid = f"Unit {device.unit_id}"
        self._identity_text = (self._identity_grid if self.is_grid
                               else self._identity_list)
        self.identity = ElidedLabel(self._identity_text)
        self.identity.setStyleSheet("font-size:11px; color:#98A2B3;")
        self.identity.setTextInteractionFlags(Qt.NoTextInteraction)
        # Never let a long nameplate widen the card: the tooltip carries the
        # full identity.
        self.identity.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.identity.setToolTip(
            f"{device.label} · Unit {device.unit_id} · {self.port_label}"
            f" · 满量程 {device.full_scale:g} {device.unit}"
        )
        self.state = QLabel()
        self.state.setFixedSize(10, 10)
        self.state.setToolTip("离线")
        self.state.setStyleSheet("background:#98A2B3; border-radius:5px;")
        # Parented from birth: a layout-less label with no parent turns into a
        # floating top-level window on the desktop (seen in demo mode).
        self.status_badge = QLabel("离线", self)
        self.status_badge.setVisible(False)
        self.status_badge.setStyleSheet(
            "background:#F2F4F7; color:#475467; border-radius:8px;"
            " padding:2px 8px; font-size:9.5px; font-weight:600;"
        )
        self.settings_btn = QToolButton(self)
        self.settings_btn.setObjectName("cardAction")
        self.settings_btn.setIcon(icon("settings", "#667085", 15))
        self.settings_btn.setIconSize(QSize(15, 15))
        self.settings_btn.setFixedSize(20, 20)
        self.settings_btn.setAutoRaise(True)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setToolTip("设备设置（这台流量计）")
        self.settings_btn.setStyleSheet(
            "QToolButton#cardAction { border:none; background:transparent;"
            " border-radius:5px; padding:0; }"
            "QToolButton#cardAction:hover { background:#F2F4F7; }"
            "QToolButton#cardAction:pressed { background:#E9EEF5; }"
        )
        self.settings_btn.clicked.connect(
            lambda: self.configure_requested.emit(self.device.id)
        )

        self.setpoint_box = SetpointEditor(
            device.unit, device.decimals, compact=self.is_grid, parent=self
        )
        self.setpoint_box.submitted.connect(
            lambda text: self.manual_setpoint_requested.emit(self.device.id, text)
        )
        self.setpoint_box.editing_changed.connect(self._on_manual_focus)
        self.setpoint_box.cancelled.connect(self._cancel_manual_edit)
        if not self.is_grid:
            self.setpoint_box.set_plain(True)
        else:
            self.setpoint_box.set_plain(True)
            self.setpoint_box.setVisible(True)

        self.actual: QLabel | None = None
        self.unit: QLabel | None = None
        self.telemetry = QLabel("P —  ·  Qv —")
        self.telemetry.setStyleSheet("font-size:9.5px; color:#98A2B3;")

        self.trend = FlowTrendChart(
            self.color, self, compact=self.is_grid, window_s=trend_window_s
        )
        self.flow_bar: FlowBar | None = None
        self.gauge: FlowGauge | None = None
        # The alert gets its own reserved band at the bottom of the card, so
        # it never pushes the readout around when one appears mid-run.  The
        # band keeps its height whether or not there is anything to say.
        self.alert = ElidedLabel("", self)
        self.alert.setWordWrap(False)
        self.alert.setVisible(False)
        self.alert.setStyleSheet(
            "background:#FEF3E2; color:#B54708; border-radius:6px;"
            " padding:1px 7px; font-size:9.5px;"
        )
        # The band exists but stays collapsed at zero height: the card only
        # grows while an alert is actually on screen, and the growth is
        # animated.  Reserving the space up front squeezed the readout.
        self._alert_extent = 0.0
        self._alert_target = 0.0
        self._base_height = 0
        self._alert_anim: QPropertyAnimation | None = None
        self.alert_band = QWidget(self)
        self.alert_band.setMaximumHeight(0)
        self.alert_band.setVisible(False)
        self.alert_band.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        band_row = QHBoxLayout(self.alert_band)
        band_row.setContentsMargins(0, 0, 0, 0)
        band_row.setSpacing(0)
        band_row.addWidget(self.alert)
        # Compatibility holders used by older diagnostics/tests.
        self.warning = QLabel("")
        self.warning.setVisible(False)
        self.notes = QLabel("")
        self.notes.setVisible(False)

        if self.is_grid:
            self._build_grid()
        else:
            self._build_list()
        self._refresh_role()
        self._sync_height()

    # ------------------------------------------------------------------
    def _source_menu(self, pos) -> None:
        """Right-click on the source icon: rebind, or drop the binding."""
        menu = QMenu(self)
        choose = menu.addAction("选择来源列…")
        choose.triggered.connect(
            lambda: self.source_pick_requested.emit(self.device.id)
        )
        bound = self.mapping is not None and bool(self.mapping.column)
        unbind = menu.addAction("解除来源列绑定")
        unbind.setEnabled(bound)
        unbind.triggered.connect(
            lambda: self.unbind_requested.emit(self.device.id)
        )
        menu.exec(self.source_btn.mapToGlobal(pos))

    def _copy_identity(self) -> None:
        QApplication.clipboard().setText(
            f"{self.device.gas or '—'} · Unit {self.device.unit_id}"
            f" · {self.port_label}"
        )

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._animate_border(1.0)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        if not self._editing:
            self._animate_border(0.0)

    def _place_status_badge(self) -> None:
        """Float the state text in the blank under the action buttons.

        It is deliberately outside every layout: the tile's geometry must not
        change when a device goes offline, and the free band between the top
        row and the setpoint line is exactly where this label belongs.
        """
        badge = getattr(self, "status_badge", None)
        if badge is None or not getattr(self, "is_grid", False):
            return
        anchor = getattr(self, "drag_handle", None) or getattr(
            self, "settings_btn", None)
        if anchor is None:
            return
        if anchor.width() <= 0:
            return          # the layout has not run yet
        badge.adjustSize()
        pos = anchor.mapTo(self, QPoint(0, 0))
        right = pos.x() + anchor.width()
        top = pos.y() + anchor.height() + 2
        badge.move(max(0, right - badge.width()), top)
        badge.raise_()

    def _sync_border_geometry(self) -> None:
        border = getattr(self, "_border", None)
        if border is not None:
            border.setGeometry(self.rect())
            border.raise_()

    def _animate_border(self, target: float) -> None:
        if self._editing:
            target = 1.0
        anim = getattr(self, "_hover_anim", None)
        if anim is None:
            return
        anim.stop()
        anim.setStartValue(self._border.progress)
        anim.setEndValue(target)
        anim.start()

    def _build_top(self, layout: QVBoxLayout) -> None:
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        # Role mark sits left of the gas name, like a category glyph.
        self.role_emoji = RoleEmoji()
        self.role_emoji.set_color(dim_color(self.color, 0.12))
        brand = QHBoxLayout()
        brand.setContentsMargins(0, 0, 0, 0)
        brand.setSpacing(2)
        brand.addWidget(self.role_emoji)
        brand.addWidget(self.gas_button)
        self._brand = brand
        top.addLayout(brand)
        # The status dot is gone; offline/alert states use the text badge.
        self.state.setVisible(False)
        self.status_badge.setVisible(False)
        self.status_badge.setFixedHeight(18)
        # Grid tiles show the unit beside the gas name as well: it is two
        # words of grey text, and without it a tile cannot be told from its
        # neighbour on another port.
        if self.is_grid:
            self.identity.setSizePolicy(QSizePolicy.Preferred,
                                        QSizePolicy.Preferred)
            # A tile has room for "Unit X": give the label that width instead
            # of letting the layout squeeze it into an ellipsis, which read as
            # "the name is missing".
            unit_text = f"Unit {self.device.unit_id or ''}".strip()
            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)
        else:
            top.addWidget(self.identity, 1)
        if not self.is_grid:
            top.addWidget(self.status_badge)
        else:
            # Outside every layout, so it must be parented explicitly or it
            # becomes a stray top-level window and never paints in the tile.
            self.status_badge.setParent(self)
            self.status_badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(2)
        actions.addWidget(self.settings_btn)
        actions.addWidget(self.source_btn)
        # Right-most: the grip is a permanent, quiet affordance (both views).
        actions.addWidget(self.drag_handle)
        self._actions = actions
        top.addLayout(actions)
        self._top_row = top
        layout.addLayout(top)

    def _build_list(self) -> None:
        root = QVBoxLayout(self)
        # 4 px under the reserved strip: the blank below the content comes to
        # 24 px (18 px strip + 4 px air + rounding), which is the slight
        # increase over the original 19 px that was asked for.
        root.setContentsMargins(11, 16, 11, 4)
        root.setSpacing(1)
        self._root_layout = root
        self._build_top(root)

        # Temperature and velocity are secondary metadata: keep them in the
        # top-right so the trend chart can use the full lower body.
        top_meta = QHBoxLayout()
        self._meta_row = top_meta
        top_meta.setContentsMargins(0, 0, 0, 0)
        # Icon hugs its value (one item); items are separated by 10 px so the
        # three readings stay visually distinct without any words.
        top_meta.setSpacing(3)
        temp_icon = QLabel()
        temp_icon.setPixmap(icon("thermometer", "#EF4444", 12).pixmap(12, 12))
        temp_icon.setFixedSize(13, 13)
        # ElidedLabel, not QLabel: a plain QLabel reports its text width as a
        # minimum, which pushed the panel minimum wider than the window once a
        # third reading joined this row.
        self.temp_label = AdaptiveLabel("—")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#7C3AED", 12).pixmap(12, 12))
        press_icon.setFixedSize(13, 13)
        # The sign owns a fixed slot: a gauge reading crosses zero often, and
        # letting the sign come and go would shift every digit behind it.
        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(6)
        self.pressure_sign.setStyleSheet(
            "font-size:11.8px; color:#667085;")
        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")
        wind_icon = QLabel()
        wind_icon.setPixmap(icon("wind", "#3B82F6", 12).pixmap(12, 12))
        wind_icon.setFixedSize(13, 13)
        self.velocity_label = AdaptiveLabel("—")
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")
        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(10)
        # Icon, sign and number are one zero-spacing group: the reserved
        # sign column must not push the number away from its icon.
        press_group = QHBoxLayout()
        press_group.setContentsMargins(0, 0, 0, 0)
        press_group.setSpacing(0)
        press_group.addWidget(press_icon)
        press_group.addWidget(self.pressure_sign)
        press_group.addWidget(self.pressure_label)
        top_meta.addLayout(press_group)
        top_meta.addSpacing(10)
        top_meta.addWidget(wind_icon)
        top_meta.addWidget(self.velocity_label)
        # Temperature/velocity sit between the identity and the buttons.
        insert_at = self._top_row.indexOf(self.settings_btn)
        if insert_at < 0:
            insert_at = max(0, self._top_row.count() - 1)
        self._top_row.insertLayout(insert_at, top_meta)
        self._meta_row = top_meta

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)

        value_col = QVBoxLayout()
        value_col.setContentsMargins(0, 0, 0, 0)
        value_col.setSpacing(1)
        value_label = QLabel("实际流量")
        value_label.setObjectName("cardLabel")
        value_col.addStretch(1)
        value_col.addWidget(value_label)
        actual_row = QHBoxLayout()
        actual_row.setContentsMargins(0, 0, 0, 0)
        actual_row.setSpacing(4)
        self.actual = QLabel("—")
        self.actual.setStyleSheet(
            f"font-size:22px; font-weight:600; color:{self.color};"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
        )
        self.unit = QLabel(self.display_unit())
        self.unit.setStyleSheet("font-size:11.2px; color:#667085;")
        # A negative reading keeps its digits and puts the sign above the
        # unit, so the number never slides sideways when the sign appears.
        self.actual_sign = QLabel("")
        self.actual_sign.setFixedHeight(10)
        self.actual_sign.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        self.actual_sign.setStyleSheet(
            "font-size:12px; font-weight:700; color:#C0322F; padding:0;")
        unit_col = QVBoxLayout()
        unit_col.setContentsMargins(0, 0, 0, 0)
        unit_col.setSpacing(0)
        unit_col.addWidget(self.actual_sign)
        unit_col.addWidget(self.unit)
        actual_row.addWidget(self.actual)
        actual_row.addLayout(unit_col)
        actual_row.addStretch(0)
        actual_row.addStretch(1)
        value_col.addLayout(actual_row)
        value_col.setSizeConstraint(QLayout.SetMinimumSize)
        body.addLayout(value_col, 0)

        setpoint_col = QVBoxLayout()
        setpoint_col.setContentsMargins(0, 0, 0, 0)
        setpoint_col.setSpacing(1)
        self.setpoint_caption = QLabel("设定流量")
        self.setpoint_caption.setObjectName("cardLabel")
        setpoint_col.addStretch(1)
        setpoint_col.addWidget(self.setpoint_caption)
        setpoint_row = QHBoxLayout()
        self._setpoint_row = setpoint_row
        setpoint_row.setContentsMargins(0, 0, 0, 0)
        setpoint_row.setSpacing(4)
        setpoint_row.addWidget(self.setpoint_box, 0)
        self.setpoint_unit = UnitButton(self.device.unit)
        setpoint_row.addWidget(self.setpoint_unit, 0, Qt.AlignBottom)
        self._unit_labels = []
        setpoint_row.addStretch(1)
        setpoint_col.addLayout(setpoint_row)
        setpoint_col.setSizeConstraint(QLayout.SetMinimumSize)
        body.addLayout(setpoint_col, 0)

        self.trend.setMinimumWidth(150)
        self.trend.setMinimumHeight(44)
        self.trend.setMaximumHeight(16777215)
        self.trend.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # Breathing room so the axis labels never read as part of the
        # setpoint column.
        body.addSpacing(10)
        body.addWidget(self.trend, 1)
        root.addLayout(body)
        # The alert band is a real layout row of fixed height: the space is
        # reserved before anything is wrong, so an alarm fills it instead of
        # growing the card and pushing the rest of the list around.
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert_band.setVisible(True)
        root.addWidget(self.alert_band)
        self.telemetry.setVisible(False)

    def _build_grid(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(9, 6, 9, 5)
        root.setSpacing(0)
        self._root_layout = root
        self._build_top(root)
        self.trend.setVisible(False)
        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(6)
        self.grid_setpoint = QLabel("设定")
        self.grid_setpoint.setStyleSheet(
            "font-size:9px; color:#667085; padding-top:1px;"
        )
        self.grid_setpoint.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.grid_setpoint.setFixedHeight(16)
        self.grid_setpoint.setFixedWidth(26)
        self.grid_scale = QLabel("")
        self.grid_scale.setVisible(False)
        self.setpoint_box.setFixedHeight(24)
        self.setpoint_box.set_plain(True)
        self.setpoint_box.setVisible(True)
        self.setpoint_box.input.setCursor(Qt.IBeamCursor)
        self.setpoint_box.input.setStyleSheet(
            "QLineEdit#setpointInput {"
            " font-size:15.5px; font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            " color:#182235; background:transparent; border:none; padding:0; }"
            "QLineEdit#setpointInput:focus {"
            " background:transparent; border:none; padding:0;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled { color:#98A2B3;"
            " background:transparent; }"
        )
        # No fixed width: set_value() sizes the plain field to its own text,
        # which is what keeps the number and its unit close together.
        self.setpoint_box.input.setSizePolicy(QSizePolicy.Fixed,
                                              QSizePolicy.Fixed)
        self.grid_setpoint_unit = UnitButton(self.device.unit)
        self.grid_setpoint_unit.setStyleSheet(
            "QToolButton#unitButton { border:none; background:transparent;"
            " font-size:9.5px; color:#98A2B3; padding:0 1px; }"
            "QToolButton#unitButton:hover { color:#316CF4; }"
            "QToolButton#unitButton::menu-indicator { width:7px; }"
        )
        self._unit_labels = []
        scale_row.addWidget(self.grid_setpoint, 0)
        scale_row.addWidget(self.setpoint_box, 0)
        scale_row.addWidget(self.grid_setpoint_unit, 0)
        scale_row.addSpacing(14)
        scale_row.addStretch(1)
        self._scale_frame = QWidget(self)
        self._scale_frame.setLayout(scale_row)
        self._scale_frame.setFixedHeight(26)
        root.addWidget(self._scale_frame)
        # The alert is an overlay in the empty band under the setpoint: it is
        # never a layout row, so showing one cannot take height from the dial.
        self.alert_band.setParent(self)
        self.alert_band.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        # Left: the magnified window. Right column: the full-scale manometer
        # with its full-scale value tucked underneath it.
        self.gauge = FlowGauge(self)
        self.gauge.show_setpoint_text = False
        # The tile reserves a strip above the arc for its alert; 3 px of it
        # are given back by drawing the dial a little higher in its own box.
        self.gauge.dial_offset = -3
        gauge_row = QHBoxLayout()
        gauge_row.setContentsMargins(0, 0, 0, 0)
        gauge_row.setSpacing(4)
        gauge_row.addWidget(self.gauge, 1)
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)
        self.grid_range = QLabel(
            f"{self.device.full_scale:g} {self.device.unit}"
            if self.device.full_scale > 0 else "",
            self,
        )
        self.grid_range.setStyleSheet(
            "font-size:9.5px; color:#B0BAC9; padding:0;"
        )
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.mini = MiniGauge(self)
        # A reserved strip beside the dial; the mini dial and the full-scale
        # value are placed inside it by _place_grid_right(), which aligns the
        # value with the reading's unit line and stacks the dial right above.
        self._right_slot = QWidget(self)
        self._right_slot.setFixedWidth(60)
        # The slot is resized by the layout after the card's own resizeEvent,
        # so watching it is the only way to place the dial and its label with
        # final numbers instead of last frame's.
        self._right_slot.installEventFilter(self)
        self._right_slot.setAttribute(Qt.WA_NoSystemBackground, True)
        self._right_slot.setStyleSheet("background: transparent;")
        gauge_row.addWidget(self._right_slot, 0)
        root.addLayout(gauge_row, 1)
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        # Same rule as the list row: tight inside an item, 6 px between items.
        meta_row.setSpacing(3)
        temp_icon = QLabel()
        temp_icon.setPixmap(icon("thermometer", "#98A2B3", 10).pixmap(10, 10))
        temp_icon.setFixedSize(11, 11)
        self.temp_icon = temp_icon
        self.temp_label = AdaptiveLabel("—")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#98A2B3", 10).pixmap(10, 10))
        press_icon.setFixedSize(11, 11)
        self.press_icon = press_icon
        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(5)
        self.pressure_sign.setStyleSheet(
            "font-size:9.5px; color:#667085;")
        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")
        wind_icon = QLabel()
        wind_icon.setPixmap(icon("wind", "#98A2B3", 10).pixmap(10, 10))
        wind_icon.setFixedSize(11, 11)
        self.wind_icon = wind_icon
        self.velocity_label = AdaptiveLabel("—")
        self.velocity_label.setStyleSheet("font-size:9.5px; color:#667085;")
        meta_row.addStretch(1)
        meta_row.addWidget(temp_icon)
        meta_row.addWidget(self.temp_label)
        meta_row.addSpacing(6)
        grid_press = QHBoxLayout()
        grid_press.setContentsMargins(0, 0, 0, 0)
        grid_press.setSpacing(0)
        grid_press.addWidget(press_icon)
        grid_press.addWidget(self.pressure_sign)
        grid_press.addWidget(self.pressure_label)
        meta_row.addLayout(grid_press)
        meta_row.addSpacing(6)
        meta_row.addWidget(wind_icon)
        meta_row.addWidget(self.velocity_label)
        meta_row.addStretch(1)
        root.addLayout(meta_row)
        self.telemetry.setVisible(False)

    def _alert_band_height(self) -> int:
        return 17 if self.is_grid else 19

    def _set_alert_extent(self, value: float) -> None:
        self._alert_extent = max(0.0, min(1.0, float(value)))
        slot = self._alert_band_height()
        if self.is_grid:
            # A grid tile keeps one height: the alert strip lives in the gap
            # that already exists between the setpoint and the dial, and only
            # its label appears.  Nothing on the card is pushed around.
            showing = self._alert_extent > 0.5
            self.alert_band.setVisible(showing)
            # Geometry first: the overlay decides its own height from the
            # requested extent, not from isVisible(), which is still False on
            # a card that has not been shown yet — that deadlock is why a
            # grid tile could never display an alarm the list view showed.
            self._place_alert_overlay()
            self.alert.setVisible(showing)
            self.alert_band.raise_()
            return
        showing = self._alert_extent > 0.5
        # The band keeps its reserved row at all times; only the text appears.
        self.alert_band.setVisible(True)
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert.setVisible(showing)
        # Height stays at the base, so an alarm never moves the list.
        if self._base_height:
            self.setFixedHeight(self._base_height)

    alert_extent = Property(
        float, lambda self: self._alert_extent, _set_alert_extent
    )

    def _animate_alert(self, show: bool) -> None:
        target = 1.0 if show else 0.0
        if abs(target - self._alert_target) < 0.001:
            return
        self._alert_target = target
        if self._alert_anim is None:
            self._alert_anim = QPropertyAnimation(self, b"alert_extent", self)
            self._alert_anim.setDuration(190)
            self._alert_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._alert_anim.stop()
        self._alert_anim.setStartValue(self._alert_extent)
        self._alert_anim.setEndValue(target)
        self._alert_anim.start()
    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if (obj is getattr(self, "_right_slot", None)
                and event.type() == QEvent.Resize):
            self._place_grid_right()
        return super().eventFilter(obj, event)

    def _mini_painted_bottom(self) -> int:
        """Lowest painted row of the mini dial, in its own pixels.

        The dial's visible bottom is the needle at 0 %, not the arc: the
        needle points into the lower-left corner and reaches further than the
        track.  Measuring the rendered widget once per size keeps the label
        exactly on that visible edge instead of on a formula that guessed it.
        """
        mini = self.mini
        key = (mini.width(), mini.height())
        cached = getattr(self, "_mini_bottom_cache", None)
        if cached and cached[0] == key:
            return cached[1]
        offset = int(round(0.98 * mini.height()))
        try:
            pix = mini.grab()
            image = pix.toImage()
            dpr = max(1.0, pix.devicePixelRatio())
            lowest = -1
            for y in range(image.height() - 1, -1, -1):
                for x in range(0, image.width(), 2):
                    color = image.pixelColor(x, y)
                    if color.red() + color.green() + color.blue() < 735:
                        lowest = y
                        break
                if lowest >= 0:
                    break
            if lowest > 0:
                offset = int(round(lowest / dpr))
        except Exception:
            pass
        self._mini_bottom_cache = (key, offset)
        return offset

    def _place_grid_right(self) -> None:
        """Dial on top of the slot, its label hung directly under the widget.

        The label is anchored to the dial's own bottom edge, not to the slot
        bottom: an earlier version placed both against separate references and
        left a gap that grew with the card.
        """
        slot = getattr(self, "_right_slot", None)
        gauge = getattr(self, "gauge", None)
        if slot is None or gauge is None or not self.is_grid:
            return
        rect = slot.geometry()
        if rect.width() <= 0 or gauge.height() <= 0:
            return
        s = getattr(self, "_ui_scale", 1.0)
        range_h = max(12, int(round(16 * s)))
        width = max(1, rect.width())
        bottom = gauge.y() + gauge.height()
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)),
                                            bottom - rect.y() - range_h - 2))
        top = bottom - range_h - mini_h - 1
        self.mini.setGeometry(rect.x(), top, width, mini_h)
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        # The dial only paints to ~0.83 of its widget height (measured on the
        # rendered pixels), so hanging the label off the widget bottom left a
        # visible gap of about ten pixels.
        painted = int(round(0.83 * mini_h))
        self.grid_range.setGeometry(rect.x(), top + painted + 1, width, range_h)
        self.mini.raise_()
        self.grid_range.raise_()

    def _gauge_painted_top(self) -> int:
        """Topmost painted row of the big gauge, in card coordinates."""
        gauge = getattr(self, "gauge", None)
        if gauge is None or gauge.height() <= 0:
            return 0
        key = (gauge.width(), gauge.height())
        cache = getattr(self, "_gauge_top_cache", None)
        if cache is not None and cache[0] == key:
            return cache[1]
        offset = 0
        try:
            pix = gauge.grab()
            image = pix.toImage()
            dpr = max(1.0, pix.devicePixelRatio())
            for y in range(image.height()):
                for x in range(0, image.width(), 2):
                    color = image.pixelColor(x, y)
                    if (color.alpha() > 32
                            and color.red() + color.green() + color.blue() < 735):
                        offset = int(y / dpr)
                        break
                if offset:
                    break
        except Exception:
            offset = 0
        self._gauge_top_cache = (key, offset)
        return offset

    def _place_alert_overlay(self) -> None:
        """Put the grid alert strip in blank space, never over the dial."""
        if not self.is_grid:
            return
        frame = getattr(self, "_scale_frame", None)
        gauge = getattr(self, "gauge", None)
        if frame is None or gauge is None:
            return
        showing = self._alert_extent > 0.5
        height = self._alert_band_height() if showing else 0
        self.alert_band.setMaximumHeight(16777215)
        self.alert_band.setFixedHeight(height)
        if not showing:
            self.alert_band.setGeometry(9, frame.geometry().bottom() + 1,
                                        max(0, self.width() - 18), 0)
            return
        gap_top = frame.geometry().bottom() + 1
        dial_top = gauge.y() + self._gauge_painted_top()
        gap = dial_top - gap_top
        if gap >= height:
            top = gap_top + (gap - height) // 2
            left = 9
            width = max(0, self.width() - 18)
        else:
            # No vertical room: use the scale row's empty right side, which
            # sits above the dial and never takes height from the card.
            top = frame.y() + max(0, (frame.height() - height) // 2)
            unit = getattr(self, "grid_setpoint_unit", None)
            left = 9
            if unit is not None:
                right = unit.geometry().bottomRight().x() + 8
                if 0 < right < self.width() - 120:
                    left = right
            width = max(0, self.width() - left - 9)
        self.alert_band.setGeometry(left, top, width, height)
        self.alert_band.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        # Exactly one resizeEvent may exist in this class: a second definition
        # shadows the first, and the border sync that lives here was the thing
        # that silently stopped running (the ring froze at its old size).
        if getattr(self, "is_grid", False) and self.width() > 0:
            if not getattr(self, "_resizing_metrics", False):
                wanted = max(0.85, min(2.6, self.width() / 300.0))
                if abs(wanted - getattr(self, "_ui_scale", 1.0)) > 0.02:
                    self._resizing_metrics = True
                    try:
                        self._apply_metrics(wanted)
                    finally:
                        self._resizing_metrics = False
        self._sync_border_geometry()
        self._place_status_badge()
        self._place_grid_right()
        self._place_alert_overlay()

        if not getattr(self, "_shown_once", False):
            self._shown_once = True
            self._height_key = None
            self._sync_height()

    def _sync_height(self) -> None:
        """Size from the layout hint; memoised so polling stays cheap."""
        key = (self.is_grid, bool(getattr(self, "_grid_height", 0)))
        if getattr(self, "_height_key", None) == key:
            return
        self._height_key = key
        layout = self.layout()
        # All cards in a board share the same layout height.  Qt's
        # QBoxLayout.sizeHint() walked the full label/style tree for every
        # card (~0.2 s each at 150% scaling); cache the first one.
        hint_key = (self.is_grid, self._fs(1, 1), bool(getattr(self, "_grid_height", 0)))
        cache = getattr(type(self), "_HINT_CACHE", None)
        if cache is None:
            cache = {}
            type(self)._HINT_CACHE = cache
        if hint_key in cache:
            hint = cache[hint_key]
        else:
            hint = layout.sizeHint().height() if layout is not None else 0
            cache[hint_key] = hint
        if self.is_grid:
            self.setMinimumWidth(206)
            # No upper bound: the grid is two fixed columns, so a wide panel
            # must widen the tiles.  Capping them at 460 was why a 1492 px
            # board showed two 460 px cards and 570 px of nothing.
            self.setMaximumWidth(16777215)
            self._base_height = getattr(self, "_grid_height", 0) or max(160, hint)
            self.setFixedHeight(self._base_height)
            self._set_alert_extent(self._alert_extent)
            return
        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        # The reserve already sits inside the hint, so the card keeps its old
        # budget and only grows by what the strip genuinely needs.
        self._base_height = max(116, hint)
        self._set_alert_extent(self._alert_extent)

    def _refresh_role(self) -> None:
        role = (self.device.role or "unknown").strip().lower()
        label = ROLE_LABELS.get(role, ROLE_LABELS["unknown"])
        # "unknown" was drawn as a wide grey box, which read as a bigger
        # icon than the flame/droplet marks.  Same tint as the others, one
        # step smaller.
        # "unknown" used to inherit the card accent, which is grey for that
        # role, so it read as a bigger grey box.  Give it an explicit colour
        # and a smaller canvas than the role glyphs.
        # Fixed semantic colours: the card accent already encodes the device,
        # so the role glyph must encode the role.  Fuel is red, dilution is
        # blue, co-flow violet, and an unclassified channel amber.
        role_color = {
            "fuel": "#D92D20",
            "diluent": "#175CD3",
            "coflow": "#6941C6",
            "unknown": "#B54708",
        }.get(role, "#B54708")
        mark_color = role_color
        mark_size = 13 if role == "unknown" else 16
        self.role_mark.setPixmap(role_icon(role, mark_color, mark_size)
                                 .pixmap(mark_size, mark_size))

        if hasattr(self, "role_text"):
            self.role_text.setText(label)
        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)
            self.role_emoji.set_color(dim_color(self.color, 0.12))

    def set_trend(self, history) -> None:
        # The chart only needs the newest sample's timestamp to know whether
        # anything changed; 300-point copies five times a second are waste.
        last = history[-1] if history else None
        stamp = None if last is None else getattr(last, "t", None)
        if stamp == getattr(self, "_trend_stamp", "__unset__"):
            return
        self._trend_stamp = stamp
        if history and isinstance(history[0], TrendPoint):
            self._history = list(history)
            self.trend.set_history(history)
            return
        points = []
        for entry in history:
            if isinstance(entry, TrendPoint):
                points.append(entry)
            elif len(entry) >= 3:
                t, actual, temp = entry[0], entry[1], entry[2]
                points.append(TrendPoint(float(t), actual, None, temp,
                                         actual is not None))
            elif len(entry) >= 2:
                points.append(TrendPoint(float(entry[0]), entry[1], None))
        self._history = points
        self.trend.set_history(points)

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
        self._border.set_editing(active)
        self._animate_border(1.0 if active or self.underMouse() else 0.0)
        if active:
            # Focus may arrive before the caret is placed; select on the next
            # turn so the whole number is highlighted.
            self.setpoint_box.input.selectAll()
            QTimer.singleShot(0, self.setpoint_box.input.selectAll)

    def set_manual_enabled(self, enabled: bool) -> None:
        self.setpoint_box.set_enabled(enabled)
        if not enabled:
            self._set_manual_editing(False)

    def set_source_pick(self, active: bool) -> None:
        self.source_btn.setChecked(active)
        self._set_source_icon(active)
        self.source_btn.setToolTip(
            "点击表头选择来源；Esc 取消" if active else "选择来源列"
        )

    def _sync_gas_width(self) -> None:
        """Keep the gas name from being clipped by the card edge."""
        text = self.gas_button.text() or "气体"
        metrics = self.gas_button.fontMetrics()
        self.gas_button.setMinimumWidth(
            max(46, metrics.horizontalAdvance(text) + 22)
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
        palette.setColor(QPalette.Highlight, QColor("#EFF4FF"))
        palette.setColor(QPalette.HighlightedText, QColor("#1D4ED8"))
        menu.setPalette(palette)
        self._gas_menu = menu
        self._gas_menu_sig = None
        menu.aboutToShow.connect(self._ensure_gas_menu)
        menu.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self.gas_button.setMenu(menu)

    def _ensure_gas_menu(self) -> None:
        """Populate the ~127 gas actions only when the menu is opened."""
        signature = self.device.gas or "气体"
        if signature == self._gas_menu_sig:
            return
        menu = self._gas_menu
        menu.clear()
        from ..gases import gas_names

        gases = gas_names()
        if signature and signature not in gases:
            gases.insert(0, signature)
        for gas in gases:
            action = menu.addAction(gas)
            action.setCheckable(True)
            action.setChecked(gas == signature)
            action.triggered.connect(
                lambda _checked=False, g=gas: QTimer.singleShot(
                    0,
                    lambda: self.gas_change_requested.emit(self.device.id, g),
                )
            )
        self._gas_menu_sig = signature

    def _set_accent(self, accent: str) -> None:
        if accent == self._accent:
            return
        self._accent = accent
        self.setStyleSheet(card_style(accent, editing=self._editing))

    def set_mapping(self, mapping: MappingConfig | None) -> None:
        # Rebuilding the gas menu is expensive; only do it when the mapping
        # actually changed (this is called on every poll otherwise).
        signature = None if mapping is None else (
            mapping.column, mapping.header, bool(mapping.column),
        )
        if signature == getattr(self, "_mapping_sig", "__unset__"):
            self.mapping = mapping
            return
        self._mapping_sig = signature
        self.mapping = mapping
        if mapping:
            source = mapping.header or f"列 {mapping.column}"
            self.identity.setToolTip(
                f"Unit {self.device.unit_id} · 来源 {mapping.column}"
                f" · {self.device.full_scale:g} {self.device.unit}"
            )
        else:
            self.identity.setToolTip(
                f"Unit {self.device.unit_id} · 未关联来源"
            )
        self._gas_menu_sig = None

    def _base_height(self) -> int:
        return 160 if self.is_grid else 98

    def set_tone_ink(self, tone: str) -> None:
        """Colour the card's side rail with the same ink as the reading.

        A green identity rail beside a red alarm reads as two different
        opinions about the device, so the rail follows the state and only
        falls back to the device colour when the state is healthy.
        """
        ink = {"error": "#C0322F", "warn": "#B54708"}.get(tone, self._accent)
        if getattr(self, "_rail_ink", None) == ink:
            return
        self._rail_ink = ink
        if getattr(self, "_border", None) is not None:
            self._border._color = QColor(ink)
            self._border.update()

    def _set_state_dot(self, color: str, tooltip: str) -> None:
        self.state.setStyleSheet(f"background:{color}; border-radius:5px;")
        self.state.setToolTip(tooltip)

    def set_grid_height(self, height: int) -> None:
        self._grid_height = max(120, int(height))
        self._height_key = None
        self.setFixedHeight(self._grid_height)

    @staticmethod
    def _fs(design: float, s: float) -> str:
        """Stylesheet font size: the baseline literal at 1.0, integer above."""
        if abs(s - 1.0) < 0.001:
            return f"{design:g}"
        return str(max(1, int(round(design * s))))

    def _apply_metrics(self, s: float) -> None:
        """Apply one scale factor to every fixed size the card owns.

        Widgets exist per view mode (a tile paints its reading in the gauge,
        a row uses a label), so every block checks what this card actually
        built before touching it.
        """
        m = CardMetrics.base().scaled(s)
        self._metrics = m
        self._ui_scale = float(s)

        def get(name):
            return getattr(self, name, None)

        root = get("_root_layout")
        if root is not None:
            if self.is_grid:
                root.setContentsMargins(m.grid_margin_left, m.grid_margin_top,
                                        m.grid_margin_right,
                                        m.grid_margin_bottom)
            else:
                root.setContentsMargins(m.list_margin_left, m.list_margin_top,
                                        m.list_margin_right,
                                        m.list_margin_bottom)
        for name, spacing in (("_top_row", m.header_spacing),
                              ("_brand", m.brand_spacing),
                              ("_actions", m.action_spacing),
                              ("_meta_row", m.meta_spacing),
                              ("_setpoint_row", m.setpoint_row_spacing)):
            layout = get(name)
            if layout is not None:
                layout.setSpacing(spacing)

        role = get("role_emoji")
        if role is not None:
            role.setFixedSize(m.role_mark_w, m.role_mark_h)
        gas = get("gas_button")
        if gas is not None:
            gas.setStyleSheet(
                "QToolButton#gasButton { border:none; background:transparent;"
                f" font-size:{m.font(m.gas_font, 1.0)}px; font-weight:700;"
                " color:#182235; padding:0 1px; }"
                "QToolButton#gasButton:hover { color:#316CF4; }"
                "QToolButton#gasButton::menu-indicator { width:9px; }")
            QTimer.singleShot(0, self._sync_gas_width)
        identity = get("identity")
        if identity is not None:
            identity.setStyleSheet(
                f"font-size:{m.font(m.unit_font, 1.0)}px; color:#98A2B3;")
        badge = get("status_badge")
        if badge is not None:
            badge.setFixedHeight(m.badge_height)
            badge.setStyleSheet(
                f"background:#F2F4F7; color:#475467;"
                f" border-radius:{max(6, m.badge_height // 2)}px;"
                f" padding:{m.badge_pad_v}px {m.badge_pad_h}px;"
                f" font-size:{m.font(m.badge_font, 1.0)}px; font-weight:600;")
        drag = get("drag_handle")
        if drag is not None:
            # Same box as the settings/source buttons: the grip used its own
            # 18 px base and read as four pixels shorter at large scales.
            drag.set_scale(m.action_btn / 18.0)
        for name in ("settings_btn", "source_btn"):
            button = get(name)
            if button is not None:
                button.setFixedSize(m.action_btn, m.action_btn)
                button.setIconSize(QSize(m.action_icon, m.action_icon))

        caption = get("setpoint_caption")
        if caption is not None:
            caption.setStyleSheet(
                f"font-size:{m.font(m.setpoint_caption_font, 1.0)}px;"
                " color:#98A2B3;")
        box = get("setpoint_box")
        if box is not None:
            box.setFixedHeight(m.setpoint_box_h)
            box.input.setFixedHeight(m.setpoint_input_h)
            box.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                f" font-size:{m.font(m.setpoint_font, 1.0)}px;"
                " font-weight:600;"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
                " color:#182235; background:transparent; border:none;"
                " padding:0; }"
                "QLineEdit#setpointInput:focus { background:transparent;"
                " border:none; padding:0;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
                "QLineEdit#setpointInput:disabled { color:#98A2B3;"
                " background:transparent; }")
            width = max(m.setpoint_width,
                        box.input.fontMetrics().horizontalAdvance(
                            box.input.text() or "0.000") + 4)
            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        for name in ("setpoint_unit", "grid_setpoint_unit"):
            unit_button = get(name)
            if unit_button is None:
                continue
            unit_button.setFixedHeight(m.unit_btn_h)
            unit_button.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(m.unit_btn_font, 1.0)}px; color:#98A2B3;"
                f" padding:0 {max(1, int(round(2 * s)))}px; }}"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                f"QToolButton#unitButton::menu-indicator {{ width:{m.font(7.0, s):.0f}px; }}")

        actual = get("actual")
        if actual is not None:
            actual.setStyleSheet(
                f"font-size:{m.font(m.actual_font, 1.0)}px; font-weight:600;"
                f" color:{getattr(self, '_actual_color', self.color)};"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;")
        unit = get("unit")
        if unit is not None:
            unit.setStyleSheet(
                f"font-size:{m.font(m.unit_caption_font, 1.0)}px;"
                " color:#667085;")
        sign = get("actual_sign")
        if sign is not None:
            sign.setFixedHeight(m.sign_h)
            sign.setStyleSheet(
                f"font-size:{m.font(m.sign_font, 1.0)}px; font-weight:700;"
                " color:#C0322F; padding:0;")
        for name in ("temp_label", "pressure_label", "velocity_label"):
            label = get(name)
            if label is not None:
                label.setStyleSheet(
                    f"font-size:{m.font(m.meta_font, 1.0)}px;"
                    " color:#667085;")
        pressure_sign = get("pressure_sign")
        if pressure_sign is not None:
            pressure_sign.setFixedWidth(max(2, int(round(6 * s))))
            pressure_sign.setStyleSheet(
                f"font-size:{m.font(m.meta_font, 1.0)}px; color:#667085;")
        for name in ("temp_icon", "press_icon", "wind_icon"):
            label = get(name)
            if label is None:
                continue
            glyph, tint = {"temp_icon": ("thermometer", "#EF4444"),
                           "press_icon": ("pressure", "#7C3AED"),
                           "wind_icon": ("wind", "#3B82F6")}[name]
            size = int(m.meta_icon)
            label.setPixmap(icon(glyph, tint, size).pixmap(size, size))
            label.setFixedSize(size, size)
        telemetry = get("telemetry")
        if telemetry is not None:
            telemetry.setStyleSheet(
                f"font-size:{m.font(m.telemetry_font, 1.0)}px;"
                " color:#98A2B3;")
        alert_band = get("alert_band")
        if alert_band is not None:
            alert_band.setFixedHeight(m.alert_reserve)
        alert = get("alert")
        if alert is not None:
            alert.setStyleSheet(f"font-size:{m.font(m.alert_font, 1.0)}px;")

        if self.is_grid:
            grid_setpoint = get("grid_setpoint")
            if grid_setpoint is not None:
                grid_setpoint.setStyleSheet(
                    f"font-size:{m.font(m.grid_setpoint_font, 1.0)}px;"
                    " color:#667085; padding-top:1px;")
                grid_setpoint.setFixedWidth(m.grid_setpoint_w)
                grid_setpoint.setFixedHeight(m.grid_setpoint_h)
            frame = get("_scale_frame")
            if frame is not None:
                frame.setFixedHeight(m.grid_scale_frame_h)
            grid_range = get("grid_range")
            if grid_range is not None:
                grid_range.setStyleSheet(
                    f"font-size:{m.font(m.grid_range_font, 1.0)}px;"
                    " color:#B0BAC9; padding:0;")
            slot = get("_right_slot")
            if slot is not None:
                slot.setFixedWidth(m.right_slot_w)
            mini = get("mini")
            if mini is not None:
                # Placement owns the size; a minimum here silently clamped the
                # dial and pushed it over the full-scale label.
                mini.setMinimumSize(max(16, int(round(16 * s))),
                                    max(16, int(round(16 * s))))
            gauge = get("gauge")
            if gauge is not None:
                gauge.set_scale(s)
                gauge.dial_offset = -int(round(3 * s))

        self.updateGeometry()
        QTimer.singleShot(0, self._place_grid_right)
        QTimer.singleShot(0, self._place_status_badge)

    def set_ui_scale(self, scale: float) -> None:
        """Grow the whole card interior with the card.

        Every fixed size lives in CardMetrics; this is the one entry point
        that applies them, so a larger tile cannot leave half its contents at
        the 300 px design size.
        """
        self._apply_metrics(float(scale))

    def set_drag_active(self, active: bool) -> None:
        """Visual lift while the card is being reordered in place."""
        if getattr(self, "_drag_active", False) == active:
            return
        self._drag_active = active
        self._border.set_editing(active)
        self._animate_border(1.0 if active else (1.0 if self.underMouse() else 0.0))
        self.setCursor(Qt.ClosedHandCursor if active else Qt.ArrowCursor)

    def declared_unit(self) -> str:
        return getattr(self, "_declared_unit", "") or ""

    def _display_factor(self) -> float:
        """Declared unit / device unit, so every number on the card agrees."""
        from ..units import conversion_factor, normalize_unit

        declared = self.declared_unit()
        device_unit = normalize_unit(self.device.unit or "")
        if not declared or not device_unit or declared == device_unit:
            return 1.0
        factor = conversion_factor(device_unit, declared)
        return float(factor) if factor else 1.0

    def _to_display(self, value):
        if value is None:
            return None
        return float(value) * self._display_factor()

    def display_unit(self) -> str:
        """The unit the instrument reports; configuration is only a fallback.

        The operator asked for WYSIWYG: whatever the frame says is what the
        card shows.  Conversions for Excel mappings happen elsewhere and
        never change the unit printed next to a live reading.
        """
        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")
        if readback:
            return readback.lower()
        return normalize_unit(self.device.unit or "").lower()

    def _refresh_range_label(self) -> None:
        """Full-scale caption uses the same unit (and case) as the dial."""
        label = getattr(self, "grid_range", None)
        if label is None:
            return
        if self.device.full_scale <= 0:
            label.setText("")
            return
        # One unit per card: the caption speaks whatever the dial and the list
        # row speak, so "0.026 slpm" can never sit above "0.25 sccm".
        unit = self.display_unit() or normalize_unit(self.device.unit or "")
        label.setText(f"{self.device.full_scale:g} {str(unit).lower()}")

    def set_unit(self, unit: str) -> None:
        """Re-label every readout after a unit change."""
        self.device.unit = unit
        self._requested_unit = normalize_unit(unit or "")
        text = (unit or "").lower()
        for name in ("setpoint_unit", "grid_setpoint_unit"):
            button = getattr(self, name, None)
            if isinstance(button, UnitButton) and button.text() != text:
                button.setText(text)
        if hasattr(self, "unit") and isinstance(self.unit, QLabel):
            self.unit.setText(text)
        for label in getattr(self, "_unit_labels", []):
            label.setText(text)
        self._refresh_range_label()
        # In grid view the big reading is painted by the gauge itself, so the
        # dial needs the new unit too; otherwise the card shows mlpm in the
        # setpoint and sccm under the reading until the next full repaint.
        for name in ("gauge", "mini"):
            dial = getattr(self, name, None)
            if dial is not None and hasattr(dial, "unit"):
                dial.unit = text
                dial.update()
        self._sync_gas_width()

    def set_link_state(self, mode: str) -> None:
        """Drive the coloured side bar: online / offline / connecting."""
        if mode == self._link_mode:
            return
        self._link_mode = mode
        self._border.set_link(mode)
        if mode == "connecting":
            self._border.set_pulse(0.0)
            self._pulse.start()
        else:
            self._pulse.stop()
            self._border.set_pulse(1.0)

    def set_connecting(self) -> None:
        self.set_link_state("connecting")
        self._set_state_dot("#316CF4", "正在连接")
        # The badge is the only visible place the reason appears; hiding it
        # here left "● 连接中" written but invisible.
        self.status_badge.setText("正在连接")
        self.status_badge.setVisible(True)
        if self.is_grid:
            # Geometry is only final after the event loop has laid the row out.
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)
        self.status_badge.setStyleSheet(
            "background:#EFF4FF; color:#1D4ED8; border-radius:7px;"
            " padding:2px 6px; font-size:9.5px; font-weight:600;"
        )

    def update_snapshot(self, snap: DeviceSnapshot | None,
                        target: float | None,
                        supply_warning=None) -> None:
        phase = self._settle.update(
            time.monotonic(),
            snap.setpoint if snap is not None else None,
            deviation_pct(self.device, snap) if snap is not None else None,
            self.tolerance_pct,
        )
        history = getattr(self, "_history", None) or ()
        recent = [getattr(point, "actual", None) for point in history
                  if getattr(point, "online", True)][-40:]
        recent = [value for value in recent if value is not None]
        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase, recent=recent,
        )
        # The instrument's own nameplate rides along in the tooltip, so the
        # card can stay short without hiding what the device really is.
        if snap is not None and (snap.model or snap.serial):
            parts = [self.device.label or self.device.id]
            if snap.model:
                parts.append(f"型号 {snap.model}")
            if snap.serial:
                parts.append(f"序列号 {snap.serial}")
            if snap.firmware:
                parts.append(f"固件 {snap.firmware}")
            self.setToolTip("\n".join(parts))
        self._state = state
        self._last_snap = snap
        self._recent_actuals.append(
            state.actual if state.online and state.actual is not None else None
        )
        if len(self._recent_actuals) > 60:
            del self._recent_actuals[:20]
        if self.gas_button.text() != (self.device.gas or "气体"):
            self.gas_button.setText(self.device.gas or "气体")
            self._sync_gas_width()
        # A gas that has not been written yet is information, not a fault: the
        # setpoint is an expectation, the frame reports what the meter is set
        # to, and preflight refuses to apply until they agree.
        self.gas_button.setToolTip(state.gas_note or "选择气体")
        if state.online:
            self.setpoint_box.set_value(state.setpoint, 3)
        else:
            self.setpoint_box.set_value(None, 3)
        self.setpoint_box.setToolTip(
            f"设定值（{self.device.unit}）· Enter 确认"
        )

        tone_colors = {
            "ok": "#12B76A", "warn": "#B54708", "error": "#F04438",
            "connecting": "#316CF4", "muted": "#98A2B3",
        }
        self.set_tone_ink(state.status_tone if state.online else "")
        dot = tone_colors.get(state.status_tone, "#98A2B3")
        self._set_state_dot(dot, state.status_text + ("\n" + "\n".join(state.alarms)
                                                     if state.alarms else ""))
        if not state.online:
            self.set_link_state("offline")
        elif state.status_tone == "connecting":
            self.set_link_state("connecting")
        else:
            self.set_link_state("online")
        badge_tone = {"ok": "ok", "warn": "warn", "error": "error",
                      "connecting": "info", "muted": "muted"}.get(state.status_tone)
        if badge_tone:
            bg, fg = {
                "ok": ("#ECFDF3", "#067647"),
                "warn": ("#FEF3E2", "#B54708"),      # 异常: amber
                "error": ("#FEECEC", "#C0322F"),     # 告警: red
                "info": ("#EFF4FF", "#1D4ED8"),
                "muted": ("#F2F4F7", "#475467"),
            }[badge_tone]
            badge_text = (
                "● 告警" if state.warning_text else
                ("● 告警" if state.status_tone == "error"
                 else f"● {state.status_text}")
            )
            self.status_badge.setText(badge_text)
            self.status_badge.setStyleSheet(
                f"background:{bg}; color:{fg}; border-radius:7px;"
                " padding:2px 6px; font-size:9.5px; font-weight:600;"
            )
        # The dot already encodes "online and healthy"; only states that an
        # operator must notice get a text badge.
        show_badge = state.status_tone in ("warn", "error", "muted",
                                           "connecting")
        if badge_tone == "info":
            # Reconnecting: the badge is the only place the reason is visible.
            self.status_badge.setText(state.status_text or "重连中")
            show_badge = True
        elif badge_tone == "muted":
            self.status_badge.setText(state.status_text or "离线")
            show_badge = True
        elif badge_tone == "warn":
            # A settling note used to be floated under the action buttons in
            # the grid; it reads like a stray label there.  Keep the marker
            # and let the normal warn badge carry only real anomalies.
            note = getattr(state, "status_text", "") or ""
            if note.startswith("调整中"):
                show_badge = False
            else:
                self.status_badge.setText("异常")
        elif badge_tone == "error":
            # 告警 = the severe state, red.
            self.status_badge.setText("告警")

        # The text is final here, so the badge can be shown and, in a tile,
        # floated into the free band under the action buttons.
        self.status_badge.setVisible(show_badge)
        if self.is_grid and show_badge:
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)

        if self.is_grid:
            self._update_grid(state, snap)
        else:
            self._update_list(state, snap)
        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)
        # The list card reserves a strip for alerts.  When there is no alarm it
        # is not left empty: the derived physics of the running point (velocity,
        # Reynolds, actual/standard ratio) goes there.  An alarm always wins.
        hint_text = (""
                     if has_alert or self.is_grid
                     else getattr(state, "physics_hint", ""))
        original_alert_lines = list(alert_lines)
        grid_tooltip = "\n".join(original_alert_lines)
        if self.is_grid:
            # A tile has room for one short line: the deviation with its
            # tolerance.  The supply hint is a sentence and never fits, so it
            # stays in the tooltip and the log.
            deviation = [t for t in alert_lines if t.startswith("流量偏差")]
            others = [t for t in alert_lines if not t.startswith("流量偏差")
                      and not t.startswith("疑似供气异常")]
            # No supply fallback: that sentence is a paragraph and a tile can
            # never hold it.  With nothing short to say the tile stays quiet;
            # the full text is still in the tooltip.
            alert_lines = (deviation or others)[:1]
            has_alert = bool(alert_lines)
            grid_tooltip = "\n".join(original_alert_lines)
        # Text and tone first, animation second: animating an empty amber bar
        # that is then recoloured is what looked like a leftover strip.
        self.alert.setText(hint_text or " · ".join(alert_lines))
        if hint_text and not has_alert:
            # Say where the number comes from: it is arithmetic on the pressure
            # and temperature, not something the meter reports, and the
            # reference temperature behind SCCM is still unconfirmed here.
            self.alert.setToolTip(
                hint_text + "\n\n"
                "「实测」= 设备同一帧报的 体积流量 ÷ 质量流量，没有额外假设。\n"
                "「推算」= 由绝压与温度按理想气体算出（参考 0 °C、1 atm）；"
                "两者相差超过 3% 时才一并显示。\n"
                "Re 与比值都是无量纲量。"
            )
        else:
            self.alert.setToolTip(
                grid_tooltip if self.is_grid else "\n".join(alert_lines))
        if has_alert or hint_text:
            self.alert.setVisible(True)
            self._animate_alert(True)
        elif self.is_grid:
            # A grid tile holds its slot with a spacer, so the label itself
            # must vanish at once; leaving an empty styled label paints a
            # coloured strip with no text in it.
            self._alert_target = 0.0
            self.alert.setVisible(False)
            self._set_alert_extent(0.0)
        else:
            self._animate_alert(False)
        severe = state.status_tone == "error"
        if hint_text and not has_alert:
            warning = bool(getattr(state, "physics_warning", False))
            self.alert.setStyleSheet(
                ("background:#FEF3E2; color:#B54708;" if warning
                 else "background:#EEF4FF; color:#316CF4;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        else:
            self.alert.setStyleSheet(
                ("background:#FEECEC; color:#C0322F;" if severe
                 else "background:#FEF3E2; color:#B54708;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        self.warning.setText(self.alert.text() if not self.is_grid else "")
        self.notes.setText(" · ".join(state.alarms))
        self._sync_height()

    def _update_grid(self, state, snap: DeviceSnapshot | None) -> None:
        # Grid tiles are narrow: a centred line reads as a status strip,
        # whereas a left-aligned one looks like it fell out of the layout.
        self.alert.setAlignment(Qt.AlignCenter)
        self.setpoint_box.set_tone(state.status_tone)
        if self.gauge is not None:
            window = self._observation_window(state)
            self.gauge.set_values(self._to_display(state.actual),
                                  self._to_display(state.setpoint),
                                  self._to_display(self.device.full_scale),
                                  self.tolerance_pct,
                                  self.display_unit(), self._accent,
                                  window=window)
            self.gauge.set_alert_tone(
                state.status_tone if state.status_tone in ("warn", "error") else ""
            )
            if self.mini is not None:
                self.mini.set_values(self._to_display(state.actual),
                                     self._to_display(state.setpoint),
                                     self._to_display(self.device.full_scale),
                                     self.display_unit(), self._accent,
                                     window)
            self._refresh_range_label()
        sp = "—" if state.setpoint is None else _fmt(state.setpoint, 1)
        self.grid_setpoint.setText("设定")

        self.temp_label.setText(
            f"{_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "—"
        )
        # The row carries gauge pressure: absolute minus the zero captured at
        # start-up.  The absolute reading stays one hover away.
        self.pressure_sign.setText(getattr(state, "gauge_sign", ""))
        self.pressure_label.setText(state.gauge_text or "—")
        self.pressure_label.setToolTip(
            f"绝压 {state.absolute_text}\n"
            f"表压 {state.gauge_text or '—'}")
        self.velocity_label.setText(
            f"{state.velocity:.2f} m/s"
            if state.velocity is not None else "—"
        )
        if snap:
            self.telemetry.setText(
                f"P {_fmt(state.pressure, 1)}  ·  Qv {_fmt(state.volumetric, 3)}"
            )

    def _observation_window(self, state) -> tuple[float, float]:
        """Magnified band centred on the setpoint.

        The setpoint is the middle graduation, so the band is symmetric about
        it: a 95 % setpoint on a 100 SCCM device shows roughly 90..100.  The
        band widens whenever the reading would otherwise leave the dial and
        closes again once the reading converges.
        """
        full = max(1e-9, self.device.full_scale)
        centre = state.setpoint
        if centre is None:
            centre = state.actual if state.actual is not None else 0.0
        half = getattr(self, "_window_half", None)
        if half is None:
            half = full * 0.02
        # Baseline magnification: +/-2 % FS, an 80:1 zoom on a full-scale dial.
        target = full * 0.02
        # Only the last 1.5 s shapes the band, so the ramp that just landed
        # cannot keep the dial zoomed out once the reading has settled.
        values = [
            value for value in getattr(self, "_recent_actuals", [])[-6:]
            if value is not None
        ]
        if len(values) >= 4:
            mean = sum(values) / len(values)
            spread = max(abs(v - mean) for v in values)
            target = max(target, spread * 2.0)
        # Hard rule: the reading never leaves the dial.  The zoom cap must
        # yield to that, otherwise a large deviation clamps the needle to the
        # end of the scale and the arc disappears entirely.
        need = (abs(state.actual - centre) * 1.35
                if state.actual is not None else 0.0)
        target = max(target, need)
        target = min(target, max(full * 0.30, need))
        # Opening is instant so the needle can never run off the end;
        # closing is eased so the dial does not twitch between samples.
        if target > half:
            half = target
        else:
            half += (target - half) * 0.25
        self._window_half = half
        return centre - half, centre + half

    def _clear_spike(self) -> None:
        self._spike_shown = False
        self.actual.setProperty("spike", False)
        self._actual_color = None            # force the next poll to repaint

    def _transient_spike(self, state) -> bool:
        """True while a single-poll bad value is still worth flagging.

        A switching transient shows up as one reading that is far from the
        median of the last few samples, while the underlying value is still
        moving slowly.  Comparing against that median catches it without
        waiting for the next sample.
        """
        history = [v for v in list(self._recent_actuals)[:-1][-6:] if v is not None]
        if state.actual is None or len(history) < 3:
            return False
        ordered = sorted(history)
        median = ordered[len(ordered) // 2]
        scale = max(abs(median), self.device.full_scale * 0.01, 1e-9)
        jump = abs(state.actual - median) / scale * 100.0
        if jump >= max(6.0, self.tolerance_pct * 2):
            self._spike_until = time.monotonic() + 1.4
        return time.monotonic() < getattr(self, "_spike_until", 0.0)

    def _update_list(self, state, snap: DeviceSnapshot | None) -> None:
        self.alert.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # The unit follows the same source the grid paints with.  It used to be
        # frozen at construction, so after a readback changed it the list said
        # sccm while the tile said slpm for the same device.
        unit = self.display_unit()
        if self.unit is not None and self.unit.text() != unit:
            self.unit.setText(unit)
        button = getattr(self, "setpoint_unit", None)
        if isinstance(button, UnitButton) and button.text() != unit:
            button.setText(unit)
        self.setpoint_box.set_tone(state.status_tone)
        # Remember the previous sign locally: the recovery checks below run
        # before and after the spike test, and both need the old value.
        was_negative = getattr(self, "_was_negative", False)
        negative = state.actual is not None and state.actual < 0
        self._was_negative = negative
        if was_negative and not negative:
            # The sign just cleared; the spike latch would otherwise hold the
            # number red for another 1.4 s and the two would visibly disagree.
            self._spike_until = 0.0
            if getattr(self, "_spike_shown", False):
                self._clear_spike()
        shown = abs(state.actual) if negative else state.actual
        self.actual.setText(_fmt(shown) if shown is not None else "—")
        self.actual_sign.setText("-" if negative else "")
        spike = state.online and self._transient_spike(state)
        if was_negative and not negative:
            # Coming back from a negative excursion is a recovery, not a
            # transient: the jump from -x to 0 must not re-latch the red that
            # the sign has just given up.
            self._spike_until = 0.0
            spike = False
        if spike and not getattr(self, "_spike_timer", None):
            # One timer, reused: it just clears the highlight after the spike
            # window closes, so the badge cannot stick.
            self._spike_timer = QTimer(self)
            self._spike_timer.setSingleShot(True)
            self._spike_timer.timeout.connect(self._clear_spike)
        if spike:
            self._spike_timer.start(1500)
        if spike != getattr(self, "_spike_shown", False):
            self._spike_shown = spike
            self.actual.setProperty("spike", spike)
        # One ink for the card: the reading follows the state tone, so a
        # green device under alarm no longer shows a green number next to a
        # red badge.
        tone_ink = {"error": "#C0322F", "warn": "#B54708"}.get(
            state.status_tone, "")
        # The colour is decided in the same statement that publishes the sign:
        # a negative reading is red on its own (it is not an alarm and writes
        # no log line), everything else follows the status tone.  The spike
        # latch deliberately plays no part, so the two can never disagree.
        actual_color = ("#C0322F" if negative else
                        (tone_ink or (self._accent if state.online
                                      else "#98A2B3")))
        # Re-parsing a stylesheet on every poll is expensive; only touch it
        # when the colour actually changes.
        if getattr(self, "_actual_color", None) != actual_color:
            self._actual_color = actual_color
            self.actual.setStyleSheet(
                f"font-size:22px; font-weight:600; color:{actual_color};"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            )
        self.temp_label.setText(
            f"{_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "—"
        )
        # The row carries gauge pressure: absolute minus the zero captured at
        # start-up.  The absolute reading stays one hover away.
        self.pressure_sign.setText(getattr(state, "gauge_sign", ""))
        self.pressure_label.setText(state.gauge_text or "—")
        self.pressure_label.setToolTip(
            f"绝压 {state.absolute_text}\n"
            f"表压 {state.gauge_text or '—'}")
        self.velocity_label.setText(
            f"{state.velocity:.2f} m/s"
            if state.velocity is not None else "—"
        )
        if snap:
            self.telemetry.setText(
                f"P {_fmt(state.pressure, 1)}    ·    Qv {_fmt(state.volumetric, 3)}"
            )


class MainWindow(QMainWindow):
    def __init__(self, cfg: AppConfig, demo: bool = False,
                 excel_path: str | None = None, read_only: bool = False,
                 parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowIcon(alicat_mark_icon(64))
        self.demo = demo
        self._pre_demo_cfg = copy.deepcopy(cfg) if demo else None
        self._condition_applied_at: float | None = None
        self._real_workbook = None
        self._workbook_cache = None
        self._switching_mode = False
        if demo:
            # Demo mode must behave exactly like production: the simulator
            # replaces the hardware, nothing else.  In particular it does NOT
            # pre-bind source columns — otherwise demo hides the very mistakes
            # (unbound device, wrong column) that production would hit.
            self._apply_demo_labels(cfg)
        self.read_only = read_only
        # Roles are filled in only once the window knows whether it is a demo
        # (the migration persists the config, and that check needs self.demo).
        self._infer_missing_roles()
        self.session = SessionLogger()
        self.experiment_stats = ExperimentStats()
        self.worker: EngineWorker | None = None
        self._accept_worker_signals = True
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
        self._force_close = False
        self._last_snapshots: dict[str, DeviceSnapshot] = {}
        self._status_detail = "尚未应用工况"
        self._available_columns: list[tuple[str, str]] = []
        # The experiment role is the operator's description of a channel, not
        # something to guess from a gas name: an O2 oxidiser channel would
        # otherwise be labelled 伴流气体 just because air usually is.
        self._devices = [d for d in cfg.devices if d.enabled]
        self._mappings = {m.device_id: m for m in cfg.excel.mappings if m.enabled}
        self.supply_monitor = SupplyMonitor()
        self._supply_warnings: dict[str, SupplyWarning] = {}
        # Log state is deliberately separate from the on-screen warning: a
        # continuously changing percentage must not become a new log event.
        self._supply_log_seen: dict[str, str] = {}
        # Unit changes requested from a column header, awaiting readback.
        self._pending_units: dict[str, str] = {}
        self._auto_step = False
        self._dwell_recorder: SummaryRecorder | None = None
        self._dwell_condition = ""
        self._dwell_seconds = 0.0
        self._dwell_deadline = 0.0
        self._dwell_timer = QTimer(self)
        self._dwell_timer.setSingleShot(True)
        self._dwell_timer.timeout.connect(self._finish_dwell)
        self._dwell_ticker = QTimer(self)
        self._dwell_ticker.setInterval(1000)
        self._dwell_ticker.timeout.connect(self._update_dwell_status)
        self._trend_history: dict[str, deque[TrendPoint]] = {}
        self._source_pick_device_id: str | None = None
        self._pending_edits: dict[tuple[str, int, str], object] = {}
        self._edited_cells: set[tuple[str, int, str]] = set()
        self._suspend_item_changes = False
        self._table_edit_active = False
        self._source_linked = False
        self._source_sync_guard = 0.0
        self._source_expected_mtime: float | None = None
        self._source_watcher = QFileSystemWatcher(self)
        self._source_watcher.fileChanged.connect(self._on_source_file_changed)
        self._source_reload_timer = QTimer(self)
        self._source_reload_timer.setSingleShot(True)
        self._source_reload_timer.setInterval(350)
        self._source_reload_timer.timeout.connect(self._reload_linked_source)
        self._header_source_letters: list[str | None] = []
        self._identity_known = bool(cfg.ui_scan_confirmed or demo)
        self._manual_edit_active = False
        self._executing_index: int | None = None
        self._device_states = {}
        self._connection_log_sig: tuple | None = None
        self._filter_text = ""
        self._filter_status = "全部状态"
        self._filter_role = "全部角色"
        self._build_ui()
        self._experiment_idle_timer = QTimer(self)
        self._experiment_idle_timer.setSingleShot(True)
        self._experiment_idle_timer.setInterval(60_000)
        self._experiment_idle_timer.timeout.connect(self._settle_experiment_idle)
        self._experiment_ui_timer = QTimer(self)
        self._experiment_ui_timer.setInterval(1_000)
        self._experiment_ui_timer.timeout.connect(self._update_experiment_stats)
        self._experiment_ui_timer.start()
        # Memory guard: a soak run must never be able to take the machine down
        # with it (Windows Event 2004 on 2026-11-08 saw one console at 74 GB).
        self._memory_watchdog = MemoryWatchdog()
        self._memory_sample = None
        self._memory_reduced = False
        self._trend_shed = False
        self._memory_timer = QTimer(self)
        self._memory_timer.setInterval(5_000)
        self._memory_timer.timeout.connect(self._check_memory)
        self._memory_timer.start()
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(GLASS_STYLE)
            app.aboutToQuit.connect(self._allow_process_exit)
            # The flat popup is back, but as a shadowless child of the window
            # under the pointer.  Native QToolTip always carries an OS frame
            # shadow that no stylesheet can remove, which is what the operator
            # kept seeing as a smudged edge.
            if getattr(app, "_flat_tooltip_controller", None) is None:
                app._flat_tooltip_controller = TooltipController(app)
        # A window title is painted by the frame manager, so the only lever is
        # the string itself: two leading spaces keep it off the border.
        self.setWindowTitle(f"  {APP_TITLE} · v{__version__}")
        self._install_window_chrome()
        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)
        # A laptop panel is often smaller than 1380x900.  Ask for the design
        # size, then clamp to what this screen actually offers, otherwise the
        # right column and the status bar sit outside the visible area and the
        # window looks broken rather than merely large.
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(1380, available.width())
            height = min(900, available.height())
            self.setMinimumSize(min(1120, width), min(700, height))
            self.resize(width, height)
            self.move(available.x() + max(0, (available.width() - width) // 2),
                      available.y() + max(0, (available.height() - height) // 2))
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
    def _install_window_chrome(self) -> None:
        """Swap the native caption for the app's own macOS-style bar."""
        self._title_bar = None
        self._grips: list = []
        if not title_bar_enabled():
            return
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        bar = TitleBar(APP_TITLE, f"v{__version__}", self)
        bar.close_requested.connect(self.close)
        bar.minimize_requested.connect(self.showMinimized)
        bar.maximize_requested.connect(self._toggle_maximized)
        self.setMenuWidget(bar)
        self._title_bar = bar
        # A window-level filter catches an edge press even when the widget
        # under the pointer is a card or the table.
        QApplication.instance().installEventFilter(self)
        # Keep the in-app masthead hidden: the custom bar is the caption now.
        self._apply_title_styles()

    def _apply_title_styles(self) -> None:
        if getattr(self, "_title_bar", None) is None:
            return
        self._title_bar.setStyleSheet(
            "QWidget#titleBar { background:#F7F8FA;"
            " border-bottom:1px solid #E4E7EC; }"
            "QLabel#titleBarText { color:#344054; font-size:13px;"
            " font-weight:600; }"
            "QLabel#titleBarSubtitle { color:#98A2B3; font-size:11px; }")

    def _toggle_maximized(self) -> None:
        # Native maximise: Windows keeps the window in the maximised state and
        # places it below the shell dock's top bar once the window has been
        # shown.  Custom geometry left the window "normal" (rounded corners,
        # and shell decorations reappeared).
        if self.isMaximized():
            self.showNormal()
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(False)
        else:
            self.showMaximized()
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(True)

    _HIT_TEST = {
        "top": 12, "bottom": 15, "left": 10, "right": 11,
        "topleft": 13, "topright": 14, "bottomleft": 16, "bottomright": 17,
    }

    def _create_grips(self) -> None:
        """Build the eight edge strips once; resize only moves them."""
        self._grips = []
        for _rect, edges in rects_for_grips(1, 1):
            grip = ResizeGrip(self, edges, self)
            grip.setGeometry(0, 0, 0, 0)
            self._grips.append(grip)

    def _sync_window_chrome(self) -> None:
        """Keep the caption state and the edge strips in step with the window.

        Guarded against re-entry: this runs from resize/show/state events, and
        creating widgets from inside those events can fire them again.
        """
        if getattr(self, "_syncing_chrome", False):
            return
        bar = getattr(self, "_title_bar", None)
        if bar is None:
            return
        self._syncing_chrome = True
        try:
            bar.set_maximized(self.isMaximized())
            if not getattr(self, "_grips", None):
                self._create_grips()
            # Keep the strips even when maximised: the window can be restored
            # by the system (Win+Down) without Qt noticing, and hidden strips
            # would then never come back.
            for grip, (rect, _edges) in zip(
                    self._grips, rects_for_grips(self.width(), self.height())):
                grip.setGeometry(rect)
                grip.show()
                grip.raise_()
        finally:
            self._syncing_chrome = False

    def _announce_recovery(self) -> None:
        """Tell the operator the last run ended badly, once."""
        if not getattr(self, "_recovered_run", False):
            return
        self._recovered_run = False
        message = "上次运行未正常退出，已重新接管设备；设定值请确认后再继续。"
        try:
            self._append_log("WARN", message)
        except Exception:
            pass
        try:
            self.show_toast(message, "warn", 8000)
        except Exception:
            pass

    def _dump_layout(self) -> None:
        """ALICAT_UI_DEBUG_LAYOUT=1 writes the grid's numbers to the log."""
        import os as _os

        from ..config import app_data_dir

        flag = app_data_dir() / "layout_debug.flag"
        if _os.environ.get("ALICAT_UI_DEBUG_LAYOUT") != "1" and not flag.exists():
            return
        board = getattr(self, "card_board", None)
        if board is None:
            return
        scroll = getattr(self, "card_scroll", None)
        info = {
            "window": (self.width(), self.height()),
            "panel": self._panel_width(),
            "viewport": scroll.viewport().width() if scroll else None,
            "board": (board.width(), board.height()),
            "stack": (self.card_stack.width(), self.card_stack.height()),
            "budget": board._budget_width() if hasattr(board, "_budget_width") else None,
            "cols": board._columns() if hasattr(board, "_columns") else None,
            "grid_cols": board._grid_cols,
            "grips": [(g.x(), g.y(), g.width(), g.height(), g.isVisible())
                      for g in getattr(self, "_grips", [])],
            "card_limits": {c.device.unit_id: (c.minimumWidth(),
                                               c.maximumWidth(),
                                               c.width(), c.height())
                            for c in board.cards.values()},
            "cards": {d.unit_id: (c.x(), c.y(), c.width(), c.height())
                      for d, c in ((card.device, card) for card in board.cards.values())},
        }
        self._append_log("INFO", "布局诊断: " + str(info))
        print("LAYOUT-DUMP", info, flush=True)
        try:
            from ..config import app_data_dir as _data_dir

            (_data_dir() / "layout_dump.txt").write_text(
                str(info), encoding="utf-8")
            self.grab().save(str(_data_dir() / "layout_grab.png"), "PNG")
        except OSError:
            pass

    def _edge_filter(self, obj, event) -> bool:
        if getattr(self, "_title_bar", None) is None:
            return False
        try:
            if not isinstance(obj, QWidget) or obj.window() is not self:
                return False
            kind = event.type()
            if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress):
                return False
            pos = obj.mapTo(self, event.position().toPoint())
            edges = edge_at(pos.x(), pos.y(), self.width(), self.height())
            if edges is None:
                return False
            if kind == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    if self._request_resize(edges):
                        return True
                return False
            # Cursor shape belongs to the grip widgets on the rim; setting it
            # on the window leaked a resize cursor across the whole client
            # area.  Only the press is handled here.
            return False
        except Exception:
            return False

    def _request_resize(self, edges) -> bool:
        """Ask the window manager to resize; split out so it can be tested."""
        handle = self.windowHandle()
        if handle is None or not hasattr(handle, "startSystemResize"):
            return False
        handle.startSystemResize(edges)
        return True

    @staticmethod
    def _edge_cursor(edges):
        horizontal = bool(edges & Qt.LeftEdge) or bool(edges & Qt.RightEdge)
        vertical = bool(edges & Qt.TopEdge) or bool(edges & Qt.BottomEdge)
        if horizontal and vertical:
            same_side = bool(edges & Qt.TopEdge) == bool(edges & Qt.LeftEdge)
            return Qt.SizeFDiagCursor if same_side else Qt.SizeBDiagCursor
        return Qt.SizeHorCursor if horizontal else Qt.SizeVerCursor

    def moveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().moveEvent(event)
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            self._sync_window_chrome()

    def _build_ui(self) -> None:
        header = QFrame()
        header.setObjectName("appHeader")
        header.setFixedHeight(50)
        hrow = QHBoxLayout(header)
        hrow.setContentsMargins(18, 0, 18, 1)
        hrow.setSpacing(11)
        self.app_mark = QLabel()
        self.app_mark.setObjectName("appMark")
        self.app_mark.setFixedSize(30, 30)
        self.app_mark.setAlignment(Qt.AlignCenter)
        self.app_mark.setPixmap(alicat_mark_pixmap(26))
        hrow.addWidget(self.app_mark)
        self.app_title = QLabel(APP_TITLE)
        self.app_title.setObjectName("appTitle")
        hrow.addWidget(self.app_title, 1)
        # Version and explanatory subtitles stay out of the primary chrome.
        self.app_version = QLabel(f"v{__version__}")
        self.app_version.setVisible(False)
        self.app_subtitle = QLabel()
        self.app_subtitle.setVisible(False)
        self.mode_summary = QLabel("实际设备")
        self.mode_summary.setVisible(False)
        # The native window caption already carries the app icon/title.  The
        # large in-app masthead is intentionally omitted; the toolbar is the
        # top chrome now.
        header.setVisible(False)

        toolbar = QToolBar("主工具栏", self)
        toolbar.setObjectName("mainToolbar")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(18, 18))
        if toolbar.layout() is not None:
            # Measured on the rig: the panel border sits at x=20, so the
            # margin plus the lead spacer below add up to the same column.
            toolbar.layout().setContentsMargins(0, 4, 10, 4)
        toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.TopToolBarArea, toolbar)
        # Pinned after addToolBar: adding it to a QMainWindow re-negotiates
        # the size constraints and cleared the fixed height.  46 px instead of
        # 36: the operator asked for a taller menu bar on 2026-11-19.
        toolbar.setFixedHeight(46)
        self.toolbar = toolbar
        # Qt turns QToolBar padding into equal margins on all four sides, so the
        # horizontal inset is a spacer widget instead of a stylesheet value.
        lead = QWidget(toolbar)
        # The button frame starts at x=6 so its icon lands on x=18, the
        # visible left border of the panel below it (the frame carries its own
        # padding, which is why the widget edge is not the visual edge).
        lead.setFixedWidth(0)
        toolbar.addWidget(lead)

        self.action_open = QAction("打开 Excel", self)
        self.action_open.setIcon(icon("excel", "#15803D"))
        self.action_open.triggered.connect(self.choose_excel)
        self.action_reload = QAction("重新加载", self)
        self.action_reload.setIcon(icon("reload", "#2563EB"))
        self.action_reload.triggered.connect(self.reload_excel)
        self.action_scan = QAction("扫描设备", self)
        self.action_scan.setIcon(icon("scan", "#2563EB"))
        self.action_scan.triggered.connect(self.scan_devices)
        self.action_settings = QAction("全局设置", self)
        self.action_settings.setIcon(icon("sliders", "#475467"))
        self.action_settings.setToolTip("串口、Excel、安全、显示、运行（应用级设置）")
        self.action_settings.setStatusTip("打开全局设置")
        self.action_settings.triggered.connect(self.open_settings)
        self.action_diag = QAction("诊断", self)
        self.action_diag.setIcon(icon("diagnostics", "#0E7490"))
        self.action_diag.triggered.connect(self.open_diagnostics)
        self.action_demo = QAction("演示模式", self)
        self.action_demo.setCheckable(True)
        self.action_demo.setIcon(icon("demo"))
        self.action_demo.setChecked(self.demo)
        self.action_demo.toggled.connect(self.set_demo_mode)
        self.action_readonly = QAction("只读模式", self)
        self.action_readonly.setCheckable(True)
        self.action_readonly.setIcon(icon("readonly"))
        self.action_readonly.setChecked(self.read_only)
        self.action_readonly.toggled.connect(self.set_read_only_mode)
        self.action_help = QAction("帮助", self)
        self.action_help.setIcon(icon("help"))
        self.action_help.triggered.connect(self.show_help)
        self.action_about = QAction("关于", self)
        self.action_about.setIcon(icon("about"))
        self.action_about.triggered.connect(self.show_about)
        for a in (self.action_open, self.action_reload):
            toolbar.addAction(a)
        toolbar.addSeparator()
        for a in (self.action_scan, self.action_settings, self.action_diag):
            toolbar.addAction(a)
        toolbar.addSeparator()
        toolbar.addAction(self.action_demo)
        toolbar.addAction(self.action_readonly)
        toolbar.addSeparator()
        toolbar.addAction(self.action_help)
        toolbar.addAction(self.action_about)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(spacer)

        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(16, 8, 16, 8)
        outer.setSpacing(8)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(6)
        split.setOpaqueResize(True)
        split.setStyleSheet(
            "QSplitter::handle { background: transparent; }"
            "QSplitter::handle:hover { background: #DBEAFE; }"
        )
        self.main_split = split
        # One flag for the whole drag: while it is set the board only resizes
        # its cells instead of rebuilding the grid on every mouse move.

        left_panel = QFrame()
        left_panel.setObjectName("sectionPanel")
        ll = QVBoxLayout(left_panel)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.setSpacing(6)
        self.condition_header = SectionHeader(
            "实验工况表", "", "table"
        )
        self.progress_label = QLabel("0 / 0")
        self.progress_label.setObjectName("sectionCount")
        self.condition_header.trailing.addWidget(self.progress_label)
        self.column_btn = QToolButton()
        self.column_btn.setText("")
        self.column_btn.setObjectName("quietButton")
        self.column_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.column_btn.setIcon(icon("eye", "#475467", 16))
        self.column_btn.setIconSize(QSize(16, 16))
        self.column_btn.setAutoRaise(True)
        self.column_btn.setFixedSize(24, 24)
        self.column_btn.setStyleSheet(
            "QToolButton { border:none; padding:0; margin:0; }"
            "QToolButton:hover { background:#F2F4F7; border-radius:4px; }"
        )
        self.column_btn.setToolTip("显示列")
        self.column_btn.clicked.connect(self._reopen_import_preview)
        self.condition_header.trailing.addWidget(self.column_btn)
        self.link_btn = QToolButton()
        self.link_btn.setText("")
        self.link_btn.setObjectName("linkButton")
        self.link_btn.setCheckable(True)
        self.link_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.link_btn.setIcon(icon("link", "#475467", 16))
        self.link_btn.setIconSize(QSize(16, 16))
        self.link_btn.setAutoRaise(True)
        self.link_btn.setFixedSize(24, 24)
        self.link_btn.setToolTip("链接 Excel")
        self.link_btn.setStyleSheet(
            "QToolButton#linkButton { border:none; padding:0; margin:0;"
            " background:transparent; }"
            "QToolButton#linkButton:hover { background:#F2F4F7;"
            " border-radius:4px; }"
            "QToolButton#linkButton:checked { background:#EAF2FF;"
            " border-radius:4px; }"
        )
        self.link_btn.toggled.connect(self.toggle_source_link)
        self.condition_header.trailing.addWidget(self.link_btn)
        self.locate_btn = QToolButton()
        self.locate_btn.setText("")
        self.locate_btn.setObjectName("locateButton")
        self.locate_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.locate_btn.setIcon(icon("locate", "#475467", 16))
        self.locate_btn.setIconSize(QSize(16, 16))
        self.locate_btn.setAutoRaise(True)
        self.locate_btn.setFixedSize(24, 24)
        self.locate_btn.setToolTip("定位当前工况")
        self.locate_btn.setStyleSheet(
            "QToolButton#locateButton { border:none; padding:0; margin:0;"
            " background:transparent; }"
            "QToolButton#locateButton:hover { background:#F2F4F7;"
            " border-radius:4px; }"
        )
        self.locate_btn.clicked.connect(self._locate_current)
        self.condition_header.trailing.addWidget(self.locate_btn)
        ll.addWidget(self.condition_header)

        self.table = QTableWidget(0, 0)
        header = DeviceHeaderView(self.table)
        self.table.setHorizontalHeader(header)
        header.hoverSection.connect(self._set_pick_hover)
        delegate = DeviceCellDelegate(self.table)
        self.table.setItemDelegate(delegate)
        delegate.editingStarted.connect(lambda: self._on_table_edit_state(True))
        delegate.editingFinished.connect(lambda: self._on_table_edit_state(False))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.viewport().setMouseTracking(True)
        self.table.viewport().installEventFilter(self)
        self.table.horizontalHeader().setMouseTracking(True)
        self.table.horizontalHeader().viewport().installEventFilter(self)
        self.table.setFrameShape(QFrame.NoFrame)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        use_rounded_scrollbars(self.table)

        # No tooltip on the table itself: hovering its blank area popped a hint
        # even when no workbook was loaded.  Cells carry their own tooltips.
        self.table_empty = QLabel("尚未导入 Excel\n点击“打开 Excel”选择文件",
                                  self.table.viewport())
        self.table_empty.setAlignment(Qt.AlignCenter)
        self.table_empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.table_empty.setStyleSheet(
            "background:transparent; color:#98A2B3; font-size:12px;"
        )
        self.table_empty.hide()
        self.table.verticalHeader().setDefaultSectionSize(27)
        # Fixed row heights: resizing the panel otherwise re-measures all 318
        # rows on every splitter tick, which is what made the drag stutter.
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.viewport().setStyleSheet("background:#FFFFFF;")
        self.table.horizontalHeader().setFixedHeight(52)
        self.table.cellClicked.connect(self._on_cell_clicked)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.table.itemChanged.connect(self._on_source_item_changed)
        self.table.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.table.setStyleSheet(
            "QTableWidget { border:none; background:#FFFFFF;"
            " gridline-color:transparent; selection-background-color:#EEF1FF;"
            " selection-color:#101828; }"
            "QTableWidget::item { border:none; padding:4px 9px; }"
            "QHeaderView::section { background:#FFFFFF; border:none;"
            " padding:4px 9px; color:#101828; font-weight:600; }"
            "QAbstractScrollArea::corner { background:#FFFFFF; border:none; }"
            "QScrollBar:vertical { background:transparent; width:8px;"
            " margin:4px 1px; }"
            "QScrollBar::handle:vertical { background:#CBD5E1;"
            " border-radius:4px; min-height:28px; }"
            "QScrollBar::handle:vertical:hover { background:#94A3B8; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
            " height:0; }"
        )
        self._shift_wheel = ShiftWheelFilter(self.table)
        self.table.viewport().installEventFilter(self._shift_wheel)
        self.table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { border:none; background:transparent; }"
        )
        self.table.verticalScrollBar().setStyleSheet(
            "QScrollBar:vertical { background:transparent; width:8px;"
            " margin:3px 1px; }"
            "QScrollBar::handle:vertical { background:#CBD5E1;"
            " border-radius:4px; min-height:26px; }"
            "QScrollBar::handle:vertical:hover { background:#94A3B8; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
            " height:0; }"
        )
        self.sheet_rail = SheetRail(self)
        self.marker_gutter = QWidget()
        self.marker_gutter.setFixedWidth(16)
        self.table_body = QWidget()
        body_layout = QHBoxLayout(self.table_body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        body_layout.addWidget(self.sheet_rail)
        body_layout.addWidget(self.marker_gutter)
        body_layout.addWidget(self.table, 1)
        self._row_indicator = RowIndicator(self.marker_gutter)
        self._indicator_group = None
        self.table.verticalScrollBar().valueChanged.connect(
            lambda _value: self._sync_row_indicator(animate=False)
        )
        self.log_panel = LogPanel()
        self.log_panel.copied.connect(self._on_logs_copied)
        self.log_panel.setMinimumHeight(170)
        use_rounded_scrollbars(self.log_panel.view)
        self.log_view = self.log_panel
        # The table owns this card now; the log is its own card below it.
        ll.addWidget(self.table_body, 1)

        # Three sibling panels: 实验工况表 / 运行日志 / MFC 设备控制.  The log
        # used to sit inside the table card, which read as a sub-section.
        left_split = QSplitter(Qt.Vertical)
        left_split.setChildrenCollapsible(False)
        left_split.setHandleWidth(6)
        left_split.setOpaqueResize(True)
        left_split.setStyleSheet(
            "QSplitter::handle { background: transparent; }"
            "QSplitter::handle:hover { background: #DBEAFE; }"
        )
        left_split.addWidget(left_panel)
        left_split.addWidget(self.log_panel)
        left_split.setStretchFactor(0, 4)
        left_split.setStretchFactor(1, 1)
        left_split.setSizes([560, 220])
        self.left_split = left_split
        split.addWidget(left_split)

        right_panel = QFrame()
        right_panel.setObjectName("sectionPanel")
        right_panel.setMinimumWidth(480)
        self.right_panel = right_panel
        rv = QVBoxLayout(right_panel)
        rv.setContentsMargins(12, 10, 12, 10)
        rv.setSpacing(7)
        right_header = SectionHeader(
            "MFC 设备监控", "", "mfc"
        )
        self.device_header = right_header
        self.device_count_label = QLabel("0/0 在线")
        self.device_count_label.setObjectName("sectionCount")
        right_header.trailing.addWidget(self.device_count_label)
        self.view_btn = ViewToggleButton(self.cfg.ui_view_mode)
        self.view_btn.toggled.connect(self._on_view_toggle)
        right_header.trailing.addWidget(self.view_btn)
        rv.addWidget(right_header)

        self.filter_bar = QFrame()
        self.filter_bar.setObjectName("filterBar")
        frow = QHBoxLayout(self.filter_bar)
        frow.setContentsMargins(7, 5, 7, 5)
        frow.setSpacing(6)
        self.device_filter = _FlatCombo()
        self.device_filter.setObjectName("deviceFilter")
        self.device_filter.addItem("全部设备", None)
        self.device_filter.currentIndexChanged.connect(self._apply_device_filters)
        frow.addWidget(self.device_filter)
        self.status_filter = _FlatCombo()
        self.status_filter.setObjectName("deviceFilter")
        self.status_filter.addItems(["全部状态", "在线", "需关注", "离线"])
        self.status_filter.currentTextChanged.connect(self._apply_device_filters)
        frow.addWidget(self.status_filter)
        self.role_filter = _FlatCombo()
        self.role_filter.setObjectName("deviceFilter")
        self.role_filter.addItems(["按设备类型", "燃料", "稀释气", "伴流气体", "未分类"])
        self.role_filter.currentTextChanged.connect(self._apply_device_filters)
        frow.addWidget(self.role_filter)
        self.device_search = QLineEdit()
        self.device_search.setObjectName("deviceSearch")
        self.device_search.setPlaceholderText("搜索设备（名称、Unit、Bus、状态…）")
        self.device_search.setClearButtonEnabled(True)
        self.device_search.addAction(icon("search", "#98A2B3", 14),
                                     QLineEdit.LeadingPosition)
        self.device_search.textChanged.connect(self._apply_device_filters)
        # The filter row decides the panel minimum width.  Left at their
        # natural size the three combos plus the placeholder asked for about
        # 690 px, which the splitter could not honour next to the condition
        # table; the row then overflowed and the search box fell off the panel.
        for combo in (self.device_filter, self.status_filter, self.role_filter):
            combo.setMinimumWidth(88)
            combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.device_search.setMinimumWidth(72)
        frow.addWidget(self.device_search, 1)
        rv.addWidget(self.filter_bar)

        self.device_placeholder = QLabel("尚未扫描设备")
        self.device_placeholder.setWordWrap(True)
        self.device_placeholder.setAlignment(Qt.AlignCenter)
        self.device_placeholder.setStyleSheet(
            "font-size:11px; color:#667085; background:#FFFFFF;"
            "border:1px dashed #CBD5E1; border-radius:10px; padding:20px;"
        )
        rv.addWidget(self.device_placeholder, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.card_scroll = scroll
        use_rounded_scrollbars(scroll)
        # Both views are built once and stacked: switching is a page flip,
        # not a destroy/rebuild cycle.
        self.card_stack = QStackedWidget()
        self._boards: dict[str, CardBoard] = {}
        for board_mode in ("list", "grid"):
            board = CardBoard(board_mode)
            board.setStyleSheet("background: transparent;")
            board.order_changed.connect(self._on_card_order_changed)
            self.card_stack.addWidget(board)
            self._boards[board_mode] = board
        self.card_board = self._boards[self.cfg.ui_view_mode]
        self.card_stack.setCurrentWidget(self.card_board)
        self._dirty_boards = {"list", "grid"}
        scroll.setWidget(self.card_stack)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 7px; margin: 0; }"
            "QScrollBar::handle:vertical { background: #CBD5E1;"
            " border-radius: 3px; min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )
        rv.addWidget(scroll, 1)

        self.context_strip = ContextStrip()
        self.context_strip.setVisible(False)

        action_bar = QFrame()
        action_bar.setObjectName("cardActions")
        self.action_bar = action_bar
        bl = QHBoxLayout(action_bar)
        bl.setContentsMargins(0, 7, 0, 0)
        bl.setSpacing(6)
        self.previous_btn = QPushButton("上一工况")
        self.previous_btn.setIcon(icon("chevron_left", "#475467", 14))
        self.previous_btn.clicked.connect(self.previous_condition)
        self.next_btn = QPushButton("下一工况")
        self.next_btn.setIcon(icon("chevron_right", "#475467", 14))
        self.next_btn.clicked.connect(self.next_condition)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.setIcon(icon("ok", "#FFFFFF", 14))
        self.apply_btn.clicked.connect(self.apply_current)
        self.shut_btn = QPushButton("全部归零")
        self.shut_btn.setObjectName("danger")
        self.shut_btn.clicked.connect(self.shut_all)
        self.auto_step_btn = QPushButton("自动步进")
        self.auto_step_btn.setCheckable(True)
        self.auto_step_btn.setToolTip(
            "应用成功后按 Excel 保温列自动进入下一条；随时可取消")
        self.auto_step_btn.toggled.connect(self.set_auto_step)
        for b in (self.previous_btn, self.next_btn, self.apply_btn,
                  self.auto_step_btn, self.shut_btn):
            b.setMinimumHeight(32)
            bl.addWidget(b, 1)
        rv.addWidget(action_bar)
        split.addWidget(right_panel)
        split.setSizes([720, 628])
        outer.addWidget(split, 1)

        # The splitter is a first-class layout control: dragging the device
        # panel across the thresholds flips the card mode, while the compact
        # icon button snaps the panel to a width that suits the chosen mode.
        self._panel_view_timer = QTimer(self)
        self._panel_view_timer.setSingleShot(True)
        self._panel_view_timer.setInterval(140)
        self._panel_view_timer.timeout.connect(self._check_panel_view_mode)
        # Column fitting walks every row; debounce it so dragging the window
        # edge cannot recompute widths on every pixel.
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.setInterval(30)
        self._fit_timer.timeout.connect(self._fit_table_columns)
        self._column_min_widths: list[int] = []
        self._resize_settle = QTimer(self)
        self._resize_settle.setSingleShot(True)
        self._resize_settle.setInterval(180)
        self._resize_settle.timeout.connect(self._end_panel_resize)
        self._resizing_panel = False
        self._splitter_dragging = False
        self._splitter_settle = QTimer(self)
        self._splitter_settle.setSingleShot(True)
        self._splitter_settle.setInterval(120)
        self._splitter_settle.timeout.connect(self._end_splitter_drag)
        self._splitter_dragged = False
        self.main_split.splitterMoved.connect(self._note_splitter_drag)
        self.main_split.splitterMoved.connect(self._on_splitter_moved)

        self.status_strip = StatusStrip()
        # Transient confirmations dock just above the footer.
        self._toast = Toast(self)
        self.TOAST_BOTTOM_OFFSET = 50
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().setFixedHeight(38)
        self.statusBar().addWidget(self.status_strip, 1)
        self.memory_chip = MemoryChip()
        self.memory_chip.setStyleSheet("background: transparent;")
        # Wrapped so the bar's own items and the chip share one vertical axis.
        chip_holder = QWidget()
        # The separator belongs to the strip, so this holder keeps no extra
        # leading margin: the gap after 轮询 must match every other item.
        chip_layout = QHBoxLayout(chip_holder)
        # The separator is the strip's last item.  QStatusBar adds 6 px of its
        # own between a widget and a permanent widget, so this holder only
        # contributes the remaining 2 px to make the gap 8 like every other.
        # The value must end as far from the right edge as the health glyph
        # sits from the left (18 px); the status bar swallows 5 px of margin.
        chip_layout.setContentsMargins(2, 0, 21, 0)
        chip_layout.setSpacing(0)
        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)
        # Same font object as the pills, so the two cannot drift apart.
        self.memory_chip.set_text_font(self.status_strip.poll_label)
        self.statusBar().addPermanentWidget(chip_holder)
        self._memory_timer = QTimer(self)
        self._memory_timer.setInterval(3000)
        self._memory_timer.timeout.connect(self._refresh_memory_chip)
        self._memory_timer.start()
        QTimer.singleShot(500, self._refresh_memory_chip)
        self.state_label = self.status_strip.state_label
        self.status_label = self.state_label
        self.condition_title = self.status_strip.condition_title
        self.condition_meta = self.status_strip.condition_meta
        self.safety_pill = self.status_strip.safety_pill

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
        self._update_actions()
        self._polish_combos()
        QTimer.singleShot(0, self._normalize_view_for_panel)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Crude but effective: freeze the device board while the window is
        # being dragged, then repaint once the drag settles.
        if hasattr(self, "card_board") and hasattr(self, "_resize_settle"):
            if not self._resizing_panel:
                self._resizing_panel = True
                self.card_board.setUpdatesEnabled(False)
            self._resize_settle.start()
        self._position_table_empty()
        toast = getattr(self, "_toast", None)
        if toast is not None and toast.isVisible():
            toast._reposition()
        if (hasattr(self, "_spotlight") and self._spotlight.isVisible()):
            self._spotlight.set_hole(self._spotlight_hole())
        if getattr(self, "_panel_view_timer", None) is not None and self.isVisible():
            self._clamp_panel_width()
        self._schedule_panel_view_check()
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def _end_panel_resize(self) -> None:
        self._resizing_panel = False
        if hasattr(self, "card_board"):
            self.card_board.setUpdatesEnabled(True)
            if hasattr(self.card_board, "normalize_scales"):
                self.card_board.normalize_scales()
            self.card_board.update()
        self._schedule_panel_view_check()

    def _position_table_empty(self) -> None:
        if not hasattr(self, "table_empty"):
            return
        self.table_empty.setGeometry(self.table.viewport().rect())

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
        """Kept for callers that expect the legacy hook."""
        mode = self.cfg.ui_view_mode
        if not hasattr(self, "_boards"):
            return
        self.card_board = self._boards[mode]
        self.card_stack.setCurrentWidget(self.card_board)
        self.cards = self.card_board.cards

    # Panel-width driven view mode -------------------------------------
    # Wide panel -> readable list; narrow panel -> compact gauge grid.
    # The two different thresholds form a small hysteresis band so dragging
    # the splitter near a threshold does not flicker between modes.
    # Grid cannot grow past two maximum tiles, so that width hands over to the
    # list.  The list hands back to the grid at the width the frozen baseline
    # used (610): below it a list row starts dropping fields.
    LIST_AUTO_WIDTH = 610
    # Grid cards stop at MAX_CELL_W each, so a wider panel would only add
    # whitespace: cap it and let the operator use the list view instead.
    PANEL_MAX_WIDTH = 1180
    GRID_AUTO_WIDTH = 510
    PANEL_MIN_LEFT = 460

    def _panel_width(self) -> int:
        try:
            width = self.right_panel.width()
        except AttributeError:
            width = 0
        if width <= 0:
            sizes = self.main_split.sizes()
            width = sizes[-1] if sizes else 0
        return width

    def _panel_target_width(self, mode: str) -> int:
        total = max(self.width(), self.main_split.width(), 1100)
        if mode == "list":
            wanted = 650
        else:
            wanted = 480
        # Keep the experiment table wide enough to remain useful.
        wanted = min(wanted, max(480, total - self.PANEL_MIN_LEFT))
        return max(480, wanted)

    def _adjust_panel_for_view(self, mode: str) -> None:
        total = max(self.main_split.width(), self.width())
        if total <= 0:
            return
        width = self._panel_target_width(mode)
        width = min(width, max(480, total - self.PANEL_MIN_LEFT))
        self.main_split.setSizes([max(0, total - width), width])
        self._schedule_panel_view_check()

    def _on_splitter_moved(self, _pos: int, _index: int) -> None:
        # Freeze the table while the handle moves: refitting columns for every
        # tick painted partial columns and grey bands.  One clean snap on
        # release reads as instant.
        if not self._splitter_dragging:
            self._splitter_dragging = True
            board = getattr(self, "card_board", None)
            if board is not None:
                board._splitter_dragging = True
            self.table.setUpdatesEnabled(False)
            # Freeze the card board too: every intermediate width otherwise
            # re-lays out four cards, their gauges and their labels, which is
            # what made the handle feel stuck.
            if hasattr(self, "card_board"):
                self.card_board.setUpdatesEnabled(False)
        self._splitter_settle.start()

    def _end_splitter_drag(self) -> None:
        if not self._splitter_dragging:
            return
        self._splitter_dragging = False
        board = getattr(self, "card_board", None)
        if board is not None:
            board._splitter_dragging = False
        self.table.setUpdatesEnabled(True)
        self._fit_table_columns()
        self.table.viewport().update()
        if hasattr(self, "card_board"):
            self.card_board.setUpdatesEnabled(True)
            self.card_board.updateGeometry()
            for card in self.card_board.cards.values():
                card.updateGeometry()
                card.update()
        self._schedule_panel_view_check()

    def _clamp_panel_width(self) -> None:
        if self.cfg.ui_view_mode != "grid":
            return
        total = max(self.main_split.width(), self.width())
        sizes = self.main_split.sizes()
        if len(sizes) != 2 or sizes[1] <= self.PANEL_MAX_WIDTH:
            return
        clamped = self.PANEL_MAX_WIDTH
        self.main_split.setSizes([max(0, total - clamped), clamped])

    def _schedule_panel_view_check(self) -> None:
        timer = getattr(self, "_panel_view_timer", None)
        if timer is not None:
            timer.start()

    def _check_panel_view_mode(self) -> None:
        # Do not rebuild the device board while the user is still dragging a
        # splitter or window edge; wait until the mouse button is released.
        if QApplication.mouseButtons() & Qt.LeftButton:
            self._panel_view_timer.start()
            return
        width = self._panel_width()
        # Before the first layout the panel reports a near-zero width, and the
        # width rule then "corrects" a saved list view to grid at startup.
        if width < 200:
            return
        self._update_panel_controls(width)
        self._fit_timer.start()
        # Falling back to the list when the height cannot hold two rows is not
        # a preference.  The return trip needs a dead band, otherwise a window
        # sitting exactly on the threshold flips back and forth on every pixel.
        if (self.cfg.ui_view_mode == "list"
                and getattr(self, "_auto_list_for_height", False)
                and self._grid_fits_with_margin()):
            self._auto_list_for_height = False
            self._set_view_mode("grid", adjust_width=False, auto=True)
            return
        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):
            self._auto_list_for_height = True
            self._set_view_mode("list", adjust_width=False, auto=True)
            return
        if getattr(self.cfg, "ui_view_mode_manual", False):
            # The operator chose this view; width alone must not undo it.
            return
        if self.cfg.ui_view_mode == "list" and width < self.GRID_AUTO_WIDTH:
            self._set_view_mode("grid", adjust_width=False)
        elif self.cfg.ui_view_mode == "grid" and width > self.LIST_AUTO_WIDTH:
            self._set_view_mode("list", adjust_width=False)

    HEIGHT_HYSTERESIS = 28

    def _grid_height_room(self) -> float:
        """Pixels left over when two rows are laid out (negative = too tall)."""
        board = getattr(self, "card_board", None)
        if board is None or len(board.cards) <= 2:
            return 10_000.0
        scroll = board.parentWidget()
        while scroll is not None and not isinstance(scroll, QScrollArea):
            scroll = scroll.parentWidget()
        if scroll is None:
            return 10_000.0
        budget = max(1, board._budget_width())
        cell = min((budget - board.GRID_GAP) / 2.0, board.MAX_CELL_W)
        tile = cell * board.DESIGN_H / board.DESIGN_W
        return scroll.viewport().height() - (2 * tile + board.GRID_GAP)

    def _grid_cannot_fit_two_rows(self) -> bool:
        return self._grid_height_room() < 0

    def _grid_fits_with_margin(self) -> bool:
        return self._grid_height_room() > self.HEIGHT_HYSTERESIS

    def _update_panel_controls(self, width: int) -> None:
        # Keep the filter row usable when the panel is intentionally narrow.
        if hasattr(self, "role_filter"):
            self.role_filter.setVisible(width >= 560)
        if hasattr(self, "device_search"):
            self.device_search.setVisible(width >= 430)

    def _normalize_view_for_panel(self) -> None:
        """Apply the width rule once after the first real layout pass."""
        width = self._panel_width()
        if width <= 0:
            return
        self._update_panel_controls(width)
        self._fit_table_columns()
        if getattr(self.cfg, "ui_view_mode_manual", False):
            return
        if width < self.GRID_AUTO_WIDTH and self.cfg.ui_view_mode == "list":
            self._set_view_mode("grid", adjust_width=False)
        elif width > self.LIST_AUTO_WIDTH and self.cfg.ui_view_mode == "grid":
            self._set_view_mode("list", adjust_width=False)

    def _set_view_mode(self, mode: str, adjust_width: bool = False,
                       persist: bool = True, auto: bool = False) -> None:
        mode = "grid" if mode == "grid" else "list"
        if not auto:
            # A deliberate choice clears the automatic-fallback state.
            self._auto_list_for_height = False
        changed = mode != self.cfg.ui_view_mode
        if changed:
            self.cfg.ui_view_mode = mode
            if persist:
                self._persist_config()
            self.view_btn.set_mode(mode)
            # Build the destination BEFORE it becomes visible: flipping first
            # and building after showed an empty panel for as long as the
            # rebuild took (that is the "cards disappear while dragging").
            if mode in self._dirty_boards:
                self._build_board(mode)
            self.card_board = self._boards[mode]
            self.card_stack.setCurrentWidget(self.card_board)
            self.cards = self.card_board.cards
            # A page flip inside a scroll area can leave the new page with a
            # stale 0-size layout (blank panel until the next resize).
            for board in self._boards.values():
                board.setUpdatesEnabled(True)
            self.card_stack.updateGeometry()
            self.card_board.updateGeometry()
            self.card_board.show()
            QTimer.singleShot(0, self._refresh_board_geometry)
            self._update_cards()
        if adjust_width:
            self._adjust_panel_for_view(mode)

    def _refresh_board_geometry(self) -> None:
        board = getattr(self, "card_board", None)
        if board is None:
            return
        board.updateGeometry()
        board.update()
        for card in board.cards.values():
            card.updateGeometry()
            card.update()

    def _on_view_toggle(self) -> None:
        mode = "grid" if self.cfg.ui_view_mode == "list" else "list"
        # An explicit pick wins over the panel-width rule from here on.
        self.cfg.ui_view_mode_manual = True
        self._set_view_mode(mode, adjust_width=True)
        self._persist_config()

    def _rebuild_cards(self) -> None:
        if not hasattr(self, "card_board"):
            return
        if self._source_pick_device_id is not None:
            self._cancel_source_pick()
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        self._dirty_boards = {"list", "grid"}
        self._build_board(self.cfg.ui_view_mode)
        self.cards = self.card_board.cards
        self._sync_device_filter()
        self.supply_monitor.reset()
        self._supply_warnings.clear()
        self._update_cards()
        # Build the other view in the background, one card per event-loop
        # tick: no single long block, and the first toggle is a page flip.
        other = "grid" if self.cfg.ui_view_mode == "list" else "list"
        if other in self._dirty_boards:
            QTimer.singleShot(1500, lambda: self._build_board_chunked(other))

    def _tooltip_controller(self):
        app = QApplication.instance()
        return getattr(app, "_flat_tooltip_controller", None)

    def _suspend_tooltips(self) -> None:
        controller = self._tooltip_controller()
        if controller is not None:
            controller.suspend()

    def _resume_tooltips(self) -> None:
        controller = self._tooltip_controller()
        if controller is not None:
            controller.resume()

    def _build_board_chunked(self, mode: str) -> None:
        if mode not in self._dirty_boards or mode == self.cfg.ui_view_mode:
            return
        board = self._boards[mode]
        self._suspend_tooltips()
        board.clear_cards()
        ids = [d.id for d in self._devices]
        order = [d for d in self.cfg.ui_card_order if d in ids]
        order.extend(d for d in ids if d not in order)
        self._pending_build = {"mode": mode, "order": order, "i": 0}
        board.setUpdatesEnabled(False)
        try:
            for device_id in order:
                card = self._make_card(device_id, mode)
                if card is not None:
                    board.add_card(card)
                    card.ensurePolished()
            board.set_order(order)
        finally:
            board.setUpdatesEnabled(True)
        board.updateGeometry()
        self._dirty_boards.discard(mode)
        self._pending_build = None
        # The cards were created synchronously, so they have not seen a
        # snapshot yet; feed them the latest one before anyone looks.
        self._update_cards()
        self._resume_tooltips()

    def _build_step(self) -> None:
        state = getattr(self, "_pending_build", None)
        if not state:
            return
        mode, order, index = state["mode"], state["order"], state["i"]
        if mode in self._dirty_boards and index < len(order):
            board = self._boards[mode]
            device_id = order[index]
            card = self._make_card(device_id, mode)
            if card is not None:
                board.add_card(card)
                # Pay the first polish/paint here, on the background tick,
                # instead of on the frame where the user flips the view.
                card.ensurePolished()
                card.grab()
            state["i"] = index + 1
            QTimer.singleShot(0, self._build_step)
            return
        board = self._boards[mode]
        board.set_order(order)
        self._dirty_boards.discard(mode)
        self._pending_build = None
        self._resume_tooltips()

    def _make_card(self, device_id: str, mode: str):
        device = next((d for d in self._devices if d.id == device_id), None)
        if device is None:
            return None
        card = DeviceCard(
            device, self._device_index(device_id), self._port_label(device),
            self._available_columns, mode,
            self.cfg.ui_gauge_tolerance_pct,
            self.cfg.ui_trend_window_s,
        )
        card.set_mapping(self._mappings.get(device_id))
        mapping = self._mappings.get(device_id)
        card._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""
        if card._declared_unit:
            from ..units import normalize_unit
            device_unit = normalize_unit(device.unit or "")
            if device_unit and device_unit != card._declared_unit:
                factor = card._display_factor()
                self._append_log(
                    "INFO",
                    f"{device.label}: 表头声明 {card._declared_unit}，设备单位 "
                    f"{device_unit}；显示与写入按 {factor:g} 换算。")
            else:
                self._append_log(
                    "INFO",
                    f"{device.label}: 表头单位 {card._declared_unit} 与设备一致，"
                    "无需换算。")
        card.configure_requested.connect(self.open_device_config)
        card.gas_change_requested.connect(self.change_device_gas)
        card.source_change_requested.connect(self.change_device_source)
        card.source_pick_requested.connect(self._begin_source_pick)
        card.unbind_requested.connect(self.unbind_device_source)
        card.source_drag_started.connect(self._on_source_drag_started)
        card.source_drag_moved.connect(self._on_source_drag_moved)
        card.source_drag_finished.connect(self._on_source_drag_finished)
        card.unit_change_requested.connect(self._on_unit_changed)
        card.manual_setpoint_requested.connect(self._manual_setpoint_requested)
        card.manual_editing_changed.connect(self._on_manual_editing)
        return card

    def _build_board(self, mode: str) -> None:
        # A board rebuild destroys and recreates cards under a stationary
        # pointer; tooltips must stay off until the new cards are in place.
        self._suspend_tooltips()
        self._pending_build = None
        board = self._boards[mode]
        board.clear_cards()
        ids = [d.id for d in self._devices]
        order = [d for d in self.cfg.ui_card_order if d in ids]
        order.extend(d for d in ids if d not in order)
        for device_id in order:
            card = self._make_card(device_id, mode)
            if card is not None:
                board.add_card(card)
        board.set_order(order)
        self._dirty_boards.discard(mode)

    def _on_card_order_changed(self, order: list[str]) -> None:
        self.cfg.ui_card_order = list(order)
        self._persist_config()

    def _sync_device_filter(self) -> None:
        if not hasattr(self, "device_filter"):
            return
        previous = self.device_filter.currentData()
        self.device_filter.blockSignals(True)
        self.device_filter.clear()
        self.device_filter.addItem("全部设备", None)
        for card in self.card_board.cards.values():
            self.device_filter.addItem(
                f"{card.device.gas or card.device.label} · {card.device.unit_id}",
                card.device.id,
            )
        index = self.device_filter.findData(previous)
        self.device_filter.setCurrentIndex(max(0, index))
        self.device_filter.blockSignals(False)

    def _source_columns(self) -> list[tuple[str, str]]:
        """Return source columns, never a hard-coded experiment schema."""
        data = getattr(self, "workbook", None)
        if data is None:
            return []
        columns = list(getattr(data, "display_columns", []) or [])
        known = {letter for letter, _header in columns}
        # A mapped column can be outside the visible header union (e.g. an
        # empty header); keep it usable rather than silently dropping it.
        for mapping in self._mappings.values():
            letter = (mapping.column or "").upper()
            if letter and letter not in known:
                columns.append((letter, mapping.header or f"列 {letter}"))
                known.add(letter)
        return columns

    def _all_sheet_columns(self, data: WorkbookData) -> dict[str, set[str]]:
        return {
            sheet: {
                get_column_letter(index + 1).upper()
                for index, _header in enumerate(data.headers.get(sheet, []))
            }
            for sheet in data.sheets
        }

    def _normalized_sheet_columns(
        self, data: WorkbookData, saved: dict[str, set[str]] | None
    ) -> dict[str, set[str]]:
        available = self._all_sheet_columns(data)
        if saved is None:
            return available
        return {
            sheet: {str(letter).upper() for letter in saved.get(sheet, available[sheet])}
            & available[sheet]
            for sheet in data.sheets
        }

    def _filtered_conditions(self, selections: dict[str, set[str]]) -> list:
        if self.workbook is None:
            return []
        active_sheets = {
            sheet for sheet, letters in selections.items() if letters
        }
        return [
            condition for condition in self.workbook.conditions
            if condition.sheet in active_sheets
        ]

    def _apply_sheet_columns(self, selections: dict[str, set[str]]) -> None:
        if self.workbook is None:
            return
        normalized = self._normalized_sheet_columns(self.workbook, selections)
        self._sheet_visible_columns = normalized
        key = getattr(self, "_table_columns_key", "")
        if key:
            self.cfg.ui_sheet_columns[key] = {
                sheet: sorted(letters) for sheet, letters in normalized.items()
            }
            self._persist_config()
        self.conditions = self._filtered_conditions(normalized)
        self.current_index = 0
        self.applied_index = None
        self.applied_history.clear()
        self._rebuild_table_columns(populate=True)
        self._update_header()
        self._update_progress()
        self._update_actions()

    def _reopen_import_preview(self) -> None:
        if self.workbook is None:
            self.choose_excel()
            return
        saved_raw = self.cfg.ui_sheet_columns.get(
            getattr(self, "_table_columns_key", "")
        )
        if saved_raw is None:
            initial = None
        else:
            initial = {
                str(sheet): {str(letter).upper() for letter in letters}
                for sheet, letters in saved_raw.items()
            }
        dialog = ExcelImportDialog(self.workbook, initial, self)
        if dialog.exec():
            self._apply_sheet_columns(dialog.selected_columns)

    def _status_table_column(self) -> int:
        return max(0, self.table.columnCount() - 1)

    def _rebuild_table_columns(self, populate: bool = True) -> None:
        previous_letters = list(getattr(self, "_header_source_letters", []))
        previous_has_sheet = bool(getattr(self, "_table_has_sheet", False))
        previous_widths = [
            self.table.columnWidth(col)
            for col in range(self.table.columnCount())
        ] if self.table.columnCount() == len(previous_letters) else []
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        all_source = self._source_columns()
        if getattr(self, "workbook", None) is None or not all_source:
            self._table_source_columns = []
            self._table_has_sheet = False
            self._header_source_letters = []
            self._source_col_index = {}
            self._table_base_widths = []
            self.table.clear()
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.horizontalHeader().setVisible(False)
            self.table_empty.show()
            self._position_table_empty()
            if hasattr(self, "_row_indicator"):
                self._row_indicator.hide()
            self._refresh_sheet_rail()
            return
        self.table.horizontalHeader().setVisible(True)
        self.table_empty.hide()
        sheet_columns = getattr(self, "_sheet_visible_columns", None)
        if sheet_columns is not None:
            visible = {
                str(letter).upper()
                for letters in sheet_columns.values() for letter in letters
            }
            # display_columns keys a multi-sheet workbook as "sheet!H"; compare
            # the LETTER part, otherwise every header fell through to the
            # generic "列 H" name (the workbook headers looked deleted).
            def _letter_of(key: str) -> str:
                return str(key).split("!")[-1].upper()

            picked: dict[str, tuple[str, str]] = {}
            for key, header in all_source:
                letter = _letter_of(key)
                if letter not in visible:
                    continue
                current = picked.get(letter)
                label = (header or "").strip()
                if current is None or (not current[1].strip() and label):
                    picked[letter] = (letter, label)
            order = {}
            for index, letter in enumerate(sorted(picked)):
                order[letter] = index
            source = [picked[letter] for letter in
                      sorted(picked, key=lambda item: column_index_from_string(item))]
            known = set(picked)
            for letter in sorted(visible - known,
                                 key=column_index_from_string):
                source.append((letter, f"列 {letter}"))
        else:
            source = all_source
        has_sheet = bool(getattr(self, "workbook", None)
                         and len(self.workbook.sheets) > 1)
        headers: list[str] = []
        letters: list[str | None] = []
        if has_sheet:
            headers.append("Sheet")
            letters.append(None)
        for letter, header in source:
            headers.append(header or f"列 {letter}")
            letters.append(letter)
        headers.append("状态")
        letters.append(None)
        self._table_source_columns = source
        self._table_has_sheet = has_sheet
        self._header_source_letters = letters
        self._source_col_index = {
            letter: i + (1 if has_sheet else 0)
            for i, (letter, _header) in enumerate(source)
        }
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setFixedHeight(52)
        self.table.horizontalHeader().setMinimumSectionSize(30)
        base_widths: list[int] = []
        if has_sheet:
            base_widths.append(86)
        for letter, header in source:
            base_widths.append(max(72, min(210, 8 * max(4, len(header)) + 44)))
        base_widths.append(78)
        self._table_base_widths = base_widths
        restore = (
            bool(previous_widths)
            and previous_letters == letters
            and previous_has_sheet == has_sheet
        )
        widths = list(previous_widths) if restore else list(base_widths)
        for col, width in enumerate(widths):
            self.table.setColumnWidth(col, width)
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.Interactive
            )
        self.table.horizontalHeader().setStretchLastSection(False)
        if not restore:
            QTimer.singleShot(0, self._fit_table_columns)
        elif populate and self.conditions:
            self._column_min_widths = []

        self._refresh_source_column_colors()
        # Refresh rows because column count changed.
        if populate and self.conditions:
            self._populate_table()
            self._refresh_row_states()
            row = min(self.current_index, len(self.conditions) - 1)
            rows = getattr(self, "_condition_rows", [])
            self.table.selectRow(rows[row] if row < len(rows) else row)

    def _refresh_source_column_colors(self) -> None:
        if self.table.columnCount() == 0:
            return
        device_colors: dict[int, str] = {}
        tooltips: dict[int, str] = {}
        for device in self._devices:
            mapping = self._mappings.get(device.id)
            if not mapping or not mapping.column:
                continue
            col = self._source_col_index.get((mapping.column or "").upper())
            if col is None:
                continue
            device_colors[col] = self._device_color(device.id)
            tooltips[col] = f"{mapping.column} ← {device.label}"
        for col in range(self.table.columnCount()):
            item = self.table.horizontalHeaderItem(col)
            if item:
                item.setToolTip(tooltips.get(col, ""))
        header = self.table.horizontalHeader()
        if isinstance(header, DeviceHeaderView):
            header.device_colors = device_colors
            header.viewport().update()
        delegate = self.table.itemDelegate()
        if isinstance(delegate, DeviceCellDelegate):
            delegate.device_colors = device_colors
            delegate.status_column = self._status_table_column()
            self.table.viewport().update()

    def _measure_column_minimums(self) -> None:
        """Measure content widths once per data change, not per resize tick."""
        if self.table.columnCount() == 0:
            self._column_min_widths = []
            return
        self.table.resizeColumnsToContents()
        status_col = self._status_table_column()
        has_sheet = bool(getattr(self, "_table_has_sheet", False))
        minimum: list[int] = []
        for col in range(self.table.columnCount()):
            if col == status_col:
                minimum.append(74)
            elif col == 0 and has_sheet:
                minimum.append(84)
            else:
                minimum.append(
                    min(240, max(48, self.table.columnWidth(col) + 4))
                )
        self._column_min_widths = minimum

    def _fit_table_columns(self) -> None:
        if self.table.columnCount() == 0:
            return
        status_col = self._status_table_column()
        has_sheet = bool(getattr(self, "_table_has_sheet", False))
        cached = getattr(self, "_column_min_widths", [])
        if len(cached) != self.table.columnCount():
            self._measure_column_minimums()
            cached = getattr(self, "_column_min_widths", [])
        if not cached:
            return
        minimum = list(cached)
        # Always reserve the vertical scrollbar: the list has hundreds of
        # rows, and a bar that appears after the fit would eat 12 px and
        # force a horizontal one.
        bar = self.table.verticalScrollBar()
        reserve = bar.sizeHint().width() if bar is not None else 0
        available = self.table.viewport().width()
        if not bar.isVisible():
            available = self.table.width() - reserve - 2
        growable = [
            col for col in range(self.table.columnCount())
            if col != status_col and not (col == 0 and has_sheet)
        ]
        if available > 0 and growable:
            # Scale the data columns to land exactly on the viewport width.
            # Growing fills the panel and shrinking removes the horizontal
            # gap that a stale column set used to leave on screen.
            fixed = sum(minimum[c] for c in range(len(minimum))
                        if c not in growable)
            base = sum(max(1, cached[c]) for c in growable)
            # Do not crush columns below a readable floor; if the panel is
            # too narrow the table scrolls instead of showing "...".
            target = max(len(growable) * 46, available - fixed)
            scale = target / base if base else 1.0
            for col in growable:
                scaled = int(round(cached[col] * scale))
                # Never shrink a data column below its measured content
                # width: an elided "196.6…" hides exactly the value the
                # operator is checking. A narrow panel scrolls instead.
                minimum[col] = max(cached[col], scaled)
            # Absorb only a positive rounding residue; a deficit means the
            # table must scroll rather than elide.
            drift = available - sum(minimum)
            if drift > 0:
                last = growable[-1]
                minimum[last] += drift
        # Apply as one batch: each setColumnWidth otherwise triggers a
        # relayout + repaint, which shows up as grey bands while dragging the
        # splitter quickly.
        self.table.setUpdatesEnabled(False)
        header = self.table.horizontalHeader()
        header.setUpdatesEnabled(False)
        try:
            for col, width in enumerate(minimum):
                if self.table.columnWidth(col) != width:
                    self.table.setColumnWidth(col, width)
        finally:
            header.setUpdatesEnabled(True)
            self.table.setUpdatesEnabled(True)
            self.table.viewport().update()

    @staticmethod
    def _source_text(value) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "是" if value else "否"
        if isinstance(value, float):
            if value.is_integer():
                return str(int(value))
            return f"{value:.10g}"
        return " ".join(str(value).split())

    def _populate_table(self) -> None:
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        try:
            self._populate_table_rows()
        finally:
            self.table.blockSignals(False)
            self.table.setUpdatesEnabled(True)
            self.table.viewport().update()
        self._measure_column_minimums()
        self._fit_table_columns()
        # The first fit runs before the viewport has its final size; re-fit
        # once the layout has settled so the table starts flush.
        QTimer.singleShot(60, self._fit_table_columns)
        self._sync_row_indicator(animate=False)
        self._refresh_sheet_rail()

    def _mappings_for_letter(self, letter: str):
        upper = (letter or "").upper()
        return [
            (device, mapping)
            for device in self._devices
            for mapping in [self._mappings.get(device.id)]
            if mapping and mapping.column
            and (mapping.column or "").upper() == upper
        ]

    def _cell_anomalies(self, cond: Condition, letter: str) -> list[str]:
        messages: list[str] = []
        raw = cond.source_values.get(letter)
        number, status = _parse_number(raw)
        for device, mapping in self._mappings_for_letter(letter):
            if status == "invalid":
                messages.append(f"{device.label}: 非数字 {raw!r}")
                continue
            if status == "blank":
                messages.append(f"{device.label}: 空值")
                continue
            target = number * float(mapping.scale) + float(mapping.offset)
            if not math.isfinite(target):
                messages.append(f"{device.label}: 目标值不是有限数字")
                continue
            if target < 0:
                messages.append(f"{device.label}: 目标 {target:g} < 0")
            limit = (
                min(device.full_scale, device.max_setpoint)
                if device.full_scale > 0 else device.max_setpoint
            )
            if limit > 0 and abs(target) > limit + 1e-9:
                messages.append(
                    f"{device.label}: 目标 {target:g} 超出 {limit:g} {device.unit}"
                )
        return messages

    def _style_source_cell(self, item: QTableWidgetItem, cond: Condition,
                           letter: str, allowed: bool = True) -> None:
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        item.setData(ABNORMAL_CELL_ROLE, False)
        item.setData(EDITED_CELL_ROLE, False)
        item.setToolTip("")
        if not allowed:
            return
        mappings = self._mappings_for_letter(letter)
        edited_key = (cond.sheet, cond.source_row, letter.upper())
        number, status = _parse_number(cond.source_values.get(letter))
        item.setTextAlignment(Qt.AlignCenter)
        if mappings:
            device, mapping = mappings[0]
            color = self._device_color(device.id)
            item.setBackground(tint(color, 0.94))
            item.setForeground(QColor("#243B53"))
            target = cond.targets.get(device.id)
            target_text = "—" if target is None else f"{target:.3f} {device.unit}"
            item.setToolTip(f"{device.label} → {target_text}")
        anomalies = self._cell_anomalies(cond, letter)
        if anomalies:
            item.setBackground(QColor("#FECDCA"))
            item.setForeground(QColor("#912018"))
            item.setData(ABNORMAL_CELL_ROLE, True)
            item.setFlags(item.flags() | Qt.ItemIsEditable)
            item.setToolTip(
                item.toolTip() + "\n异常单元格（双击编辑）：\n"
                + "\n".join(anomalies[:4])
            )
        elif edited_key in self._edited_cells:
            item.setForeground(QColor("#B54708"))
            item.setData(EDITED_CELL_ROLE, True)
            item.setFlags(item.flags() | Qt.ItemIsEditable)
            item.setToolTip(item.toolTip() + "\n已修正 · 双击修改")

    def _refresh_cell_styles(self) -> None:
        self._suspend_item_changes = True
        try:
            sheet_columns = getattr(self, "_sheet_visible_columns", None)
            rows = getattr(self, "_condition_rows", [])
            for index, cond in enumerate(self.conditions):
                if index >= len(rows):
                    break
                row = rows[index]
                selected_for_sheet = (
                    sheet_columns.get(cond.sheet) if sheet_columns is not None else None
                )
                for col, letter in enumerate(self._header_source_letters):
                    if letter is None or col >= self.table.columnCount():
                        continue
                    item = self.table.item(row, col)
                    if item is None:
                        continue
                    allowed = (
                        selected_for_sheet is None
                        or letter.upper() in selected_for_sheet
                    )
                    self._style_source_cell(item, cond, letter, allowed)
        finally:
            self._suspend_item_changes = False
        self._refresh_row_states()

    def _revalidate_device_mapping(self, device_id: str) -> None:
        mapping = self._mappings.get(device_id)
        if mapping is None:
            return
        device = next((d for d in self._devices if d.id == device_id), None)
        if device is None:
            return
        letter = (mapping.column or "").upper()
        previous: dict[str, float] = {}
        conditions = (
            self.workbook.conditions if self.workbook is not None else self.conditions
        )
        prefix = f"{device_id} "
        for cond in conditions:
            cond.errors = [
                e for e in cond.errors if not e.startswith(prefix)
            ]
            cond.warnings = [
                w for w in cond.warnings if not w.startswith(prefix)
            ]
            raw = cond.source_values.get(letter)
            number, status = _parse_number(raw)
            cond.raw[device_id] = number
            if status == "invalid":
                cond.errors.append(
                    f"{device_id} 的 Excel 值不是有效数字：{raw!r}。"
                )
                cond.targets.pop(device_id, None)
                previous.pop(cond.sheet, None)
                continue
            if status == "blank":
                if mapping.blank == "zero":
                    number = 0.0
                    cond.warnings.append(
                        f"{device_id} 空值，按空值策略填 0。"
                    )
                elif mapping.blank == "hold" and cond.sheet in previous:
                    number = previous[cond.sheet]
                    cond.warnings.append(
                        f"{device_id} 空值，沿用上一工况 {number:.4f}。"
                    )
                else:
                    cond.errors.append(
                        f"{device_id} 空值且没有可沿用的上一工况。"
                        if mapping.blank == "hold"
                        else f"{device_id} 的 Excel 单元格为空。"
                    )
                    cond.targets.pop(device_id, None)
                    previous.pop(cond.sheet, None)
                    continue
            target = number * float(mapping.scale) + float(mapping.offset)
            if not math.isfinite(target):
                cond.errors.append(f"{device_id} 目标值不是有限数字。")
                cond.targets.pop(device_id, None)
                previous.pop(cond.sheet, None)
                continue
            limit = (
                min(device.full_scale, device.max_setpoint)
                if device.full_scale > 0 else device.max_setpoint
            )
            if target < 0:
                cond.errors.append(f"{device_id} 目标 {target:g} < 0。")
            if limit > 0 and abs(target) > limit + 1e-9:
                cond.errors.append(
                    f"{device_id} 目标 {target:g} 超出允许上限 {limit:g}。"
                )
            if any(e.startswith(prefix) for e in cond.errors):
                cond.targets.pop(device_id, None)
                previous.pop(cond.sheet, None)
            else:
                cond.targets[device_id] = target
                previous[cond.sheet] = target

    def _populate_table_rows(self) -> None:
        entries: list[tuple[int, int | None]] = []
        rows_conditions: list[int] = []
        condition_rows: list[int] = []
        row = 0
        for index, cond in enumerate(self.conditions):
            if (index > 0
                    and cond.sheet != self.conditions[index - 1].sheet):
                entries.append((row, None))
                rows_conditions.append(-1)
                row += 1
            condition_rows.append(row)
            entries.append((row, index))
            rows_conditions.append(index)
            row += 1
        self._row_conditions = rows_conditions
        self._condition_rows = condition_rows
        self.table.setRowCount(row)
        for table_row, condition_index in entries:
            self.table.setRowHeight(
                table_row, 27 if condition_index is not None else 22
            )
        state_col = self._status_table_column()
        source = getattr(self, "_table_source_columns", [])
        has_sheet = getattr(self, "_table_has_sheet", False)
        sheet_columns = getattr(self, "_sheet_visible_columns", None)
        for row, condition_index in entries:
            if condition_index is None:
                for col in range(len(self._header_source_letters)):
                    item = QTableWidgetItem("")
                    item.setFlags(Qt.ItemIsEnabled)
                    item.setData(SPACER_ROLE, True)
                    self.table.setItem(row, col, item)
                continue
            cond = self.conditions[condition_index]
            values: list[str] = []
            if has_sheet:
                values.append(cond.sheet)
            selected_for_sheet = (
                sheet_columns.get(cond.sheet) if sheet_columns is not None else None
            )
            for letter, _header in source:
                if (selected_for_sheet is not None
                        and letter.upper() not in selected_for_sheet):
                    values.append("")
                else:
                    values.append(self._source_text(
                        cond.source_values.get(letter)
                    ))
            values.append("")
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                # One alignment for every column: centred reads as a table,
                # not as a mix of left- and right-ranged columns.
                item.setTextAlignment(Qt.AlignCenter)
                letter = (
                    self._header_source_letters[col]
                    if col < len(self._header_source_letters) else None
                )
                if letter:
                    allowed = (
                        selected_for_sheet is None
                        or letter.upper() in selected_for_sheet
                    )
                    self._style_source_cell(item, cond, letter, allowed)
                if cond.errors:
                    item.setToolTip(
                        item.toolTip() + "\n" + "\n".join(cond.errors[:4])
                    )
                if cond.warnings:
                    item.setToolTip(
                        item.toolTip() + "\n" + "\n".join(cond.warnings[:4])
                    )
                self.table.setItem(row, col, item)

    def _row_state_text(self, cond: Condition, index: int) -> str:
        return condition_status(
            cond, index, current=self.current_index,
            applied=self.applied_index, history=self.applied_history,
            executing=self._executing_index, state=self.state,
            supply_warning=index in self._supply_warnings,
            read_only=self.read_only,
        ).label

    def _refresh_row_states(self) -> None:
        state_col = self._status_table_column()
        delegate = self.table.itemDelegate()
        statuses = {}
        errors = set()
        warnings = set()
        rows = getattr(self, "_condition_rows", [])
        for index, cond in enumerate(self.conditions):
            if index >= len(rows):
                break
            row = rows[index]
            status = condition_status(
                cond, index, current=self.current_index,
                applied=self.applied_index, history=self.applied_history,
                executing=self._executing_index, state=self.state,
                supply_warning=index in self._supply_warnings,
                read_only=self.read_only,
            )
            statuses[index] = status
            if cond.errors:
                errors.add(index)
            if index in self._supply_warnings:
                warnings.add(index)
            item = self.table.item(row, state_col)
            if item:
                item.setText("")
                detail = []
                if cond.errors:
                    detail.extend(cond.errors[:4])
                if index in self._supply_warnings:
                    detail.append("疑似供气异常：" + self._supply_warnings[index].text)
                item.setToolTip("\n".join(detail) or status.label)
        if isinstance(delegate, DeviceCellDelegate):
            delegate.conditions = self.conditions
            delegate.statuses = statuses
            delegate.error_rows = errors
            delegate.warning_rows = warnings
            delegate.current_row = self.current_index
            delegate.status_column = state_col
            delegate.row_conditions = list(getattr(self, "_row_conditions", []))
            self.table.viewport().update()
        self._update_progress()
        self._refresh_sheet_rail()

    def _refresh_sheet_rail(self) -> None:
        if not hasattr(self, "sheet_rail"):
            return
        visible = (
            len({cond.sheet for cond in self.conditions}) > 1
            if self.conditions else False
        )
        if self.sheet_rail.isVisible() != visible:
            self.sheet_rail.setVisible(visible)
        self.sheet_rail.update()

    def _update_progress(self) -> None:
        total = len(self.conditions)
        loaded = min(self.current_index + 1, total) if total else 0
        self.progress_label.setText(
            f"{loaded} / {total}" if total else "0 / 0"
        )

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        rows = getattr(self, "_row_conditions", [])
        if not (0 <= row < len(rows)) or rows[row] < 0:
            return
        self.select_index(rows[row])

    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        rows = getattr(self, "_row_conditions", [])
        if not (0 <= row < len(rows)) or rows[row] < 0:
            return
        index = rows[row]
        # The first click of the double-click already moved the selection, so
        # self.current_index is no longer the row the marker is drawn on; use
        # the marker's own position as the animation origin.
        previous = getattr(self, "_indicator_prev_row",
                           getattr(self, "_indicator_row", self.current_index))
        self.select_index(index)
        letter = (
            self._header_source_letters[col]
            if 0 <= col < len(self._header_source_letters) else None
        )
        cond = self.conditions[index] if 0 <= index < len(self.conditions) else None
        edited = (
            cond is not None and letter is not None
            and (cond.sheet, cond.source_row, letter.upper()) in self._edited_cells
        )
        if letter and cond is not None and (
                edited or self._cell_anomalies(cond, letter)):
            item = self.table.item(row, col)
            if item is not None:
                self.table.editItem(item)
            return
        if not self.read_only:
            # The bus write blocks the UI thread; running it inside the
            # animation window is what made the marker stutter.  Play the
            # travel first, then apply once it has landed.
            if previous is not None and previous != index:
                self._slide_row_indicator(previous, index)
                QTimer.singleShot(470, self.apply_current)
            else:
                self._pulse_row_indicator()
                QTimer.singleShot(220, self.apply_current)

    def _slide_row_indicator(self, old_row: int, new_row: int) -> None:
        """Animate a full travel from one condition row to another.

        The three-phase squeeze is deliberate: the marker collapses to a
        hairline on the row it leaves, travels, then grows on the row it
        enters, which is what makes a condition switch read as a move rather
        than a teleport.
        """
        indicator = getattr(self, "_row_indicator", None)
        if indicator is None:
            return
        old_rect = self._indicator_rect(old_row)
        new_rect = self._indicator_rect(new_row)
        if old_rect is None or new_rect is None:
            self._sync_row_indicator(animate=False)
            return
        group = getattr(self, "_indicator_group", None)
        if group is not None:
            group.stop()
        squeeze_old = QRect(old_rect.left(), old_rect.center().y() - 1,
                            old_rect.width(), 2)
        squeeze_new = QRect(new_rect.left(), new_rect.center().y() - 1,
                            new_rect.width(), 2)
        group = QSequentialAnimationGroup(self)
        for start, end, duration, curve in (
            (old_rect, squeeze_old, 120, QEasingCurve.InCubic),
            (squeeze_old, squeeze_new, 170, QEasingCurve.InOutCubic),
            (squeeze_new, new_rect, 140, QEasingCurve.OutBack),
        ):
            step = QPropertyAnimation(indicator, b"geometry", self)
            step.setDuration(duration)
            step.setStartValue(start)
            step.setEndValue(end)
            step.setEasingCurve(curve)
            group.addAnimation(step)
        old_color = self._row_marker_color(old_row)
        new_color = self._row_marker_color(new_row)
        indicator.set_color(old_color)
        if old_color != new_color:
            def _recolour(anim=None) -> None:
                if anim is None or group.indexOfAnimation(anim) >= 1:
                    indicator.set_color(new_color)
            group.currentAnimationChanged.connect(_recolour)
            group.finished.connect(lambda: indicator.set_color(new_color))
        self._indicator_group = group
        indicator.setGeometry(old_rect)
        indicator.show()
        indicator.raise_()
        group.start()
        self._indicator_row = new_row

    def _on_source_item_changed(self, item: QTableWidgetItem) -> None:
        if self._suspend_item_changes:
            return
        table_row, col = item.row(), item.column()
        rows = getattr(self, "_row_conditions", [])
        if not (0 <= table_row < len(rows)) or rows[table_row] < 0:
            return
        row = rows[table_row]
        if not (0 <= row < len(self.conditions)):
            return
        letter = (
            self._header_source_letters[col]
            if 0 <= col < len(self._header_source_letters) else None
        )
        if not letter:
            return
        cond = self.conditions[row]
        selected_for_sheet = (
            self._sheet_visible_columns.get(cond.sheet)
            if getattr(self, "_sheet_visible_columns", None) is not None else None
        )
        if selected_for_sheet is not None and letter.upper() not in selected_for_sheet:
            return
        text = item.text()
        cond.source_values[letter] = text if text.strip() else None
        key = (cond.sheet, cond.source_row, letter.upper())
        self._pending_edits[key] = cond.source_values[letter]
        self._edited_cells.add(key)
        mappings = self._mappings_for_letter(letter)
        for device, _mapping in mappings:
            self._revalidate_device_mapping(device.id)
        if self._source_linked:
            self._sync_pending_to_source()
        self._refresh_cell_styles()
        self._column_min_widths = []
        self._measure_column_minimums()
        self._fit_table_columns()
        self._update_dirty_indicator()
        anomalies = len(self._cell_anomalies(cond, letter))
        scope = (
            "已同步到源 Excel。" if self._source_linked
            else "未链接源 Excel，修改仅本次会话生效。"
        )
        self._append_log(
            "INFO",
            f"编辑 {cond.sheet} 第 {cond.source_row} 行 {letter} 列"
            + (f"；仍有 {anomalies} 项异常。" if anomalies else "；数值已通过检查。")
            + scope,
        )

    def _on_table_edit_state(self, active: bool) -> None:
        self._table_edit_active = bool(active)
        for shortcut in getattr(self, "_shortcuts", []):
            key = shortcut.key().toString()
            if key in ("Return", "Enter"):
                shortcut.setEnabled(not active)

    def _update_dirty_indicator(self) -> None:
        self._update_link_button()

    def _update_link_button(self) -> None:
        if not hasattr(self, "link_btn"):
            return
        self.link_btn.blockSignals(True)
        self.link_btn.setChecked(self._source_linked)
        self.link_btn.setIcon(
            icon("link", "#175CD3" if self._source_linked else "#475467", 16)
        )
        self.link_btn.setToolTip(
            "已链接 Excel" if self._source_linked else "链接 Excel"
        )
        self.link_btn.blockSignals(False)

    def toggle_source_link(self, checked: bool) -> None:
        path = (self.workbook.path if self.workbook else self.cfg.excel.path) or ""
        if checked and not path:
            self._source_linked = False
            self._update_link_button()
            return
        self._source_linked = bool(checked)
        self._source_sync_guard = time.monotonic() + 0.8
        if self._source_linked:
            self._source_watcher.addPath(path)
            if self._pending_edits:
                self._sync_pending_to_source()
            self._append_log(
                "INFO", f"已链接源 Excel：{path}；双向实时同步开启。"
            )
        else:
            for watched in self._source_watcher.files():
                self._source_watcher.removePath(watched)
            self._append_log("INFO", "已取消源 Excel 链接；双向同步停止。")
        self._update_link_button()

    def _source_backup_dir(self) -> Path:
        return logs_dir().parent / "excel-backups"

    def _backup_source(self, path: Path) -> Path | None:
        """Copy the workbook before we touch it; keep the last ten copies."""
        try:
            target_dir = self._source_backup_dir()
            target_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            dest = target_dir / f"{path.stem}.{stamp}{path.suffix}"
            shutil.copy2(path, dest)
            copies = sorted(target_dir.glob(f"{path.stem}.*{path.suffix}"),
                            key=lambda item: item.stat().st_mtime)
            for stale in copies[:-10]:
                try:
                    stale.unlink()
                except OSError:
                    pass
            return dest
        except Exception as exc:
            self._append_log("WARN", f"写入前备份失败：{exc}")
            return None

    @staticmethod
    def _source_is_locked(path: Path) -> bool:
        """Excel keeps the workbook open with a lock file we can detect."""
        if path.with_name("~$" + path.name).exists():
            return True
        try:
            with open(path, "r+b"):
                return False
        except PermissionError:
            return True
        except OSError:
            return False

    def _sync_pending_to_source(self) -> bool:
        if not self._pending_edits:
            return True
        path = (self.workbook.path if self.workbook else self.cfg.excel.path) or ""
        if not path:
            self._append_log("ERROR", "链接同步失败：没有 Excel 文件路径。")
            return False
        count = len(self._pending_edits)
        source = Path(path)
        if self._source_is_locked(source):
            self._append_log(
                "ERROR",
                "链接同步已跳过：文件正被 Excel 打开。请先保存并关闭该文件。",
            )
            self._status_detail = "源 Excel 正被占用，未写入"
            self._refresh_status()
            return False
        try:
            wb = openpyxl.load_workbook(
                path, data_only=False, keep_vba=path.lower().endswith(".xlsm"))
        except Exception as exc:
            self._append_log("ERROR", f"链接同步失败（读取源文件）：{exc}")
            return False

        # A formula cell keeps its formula but loses the cached result when
        # openpyxl saves, so our own data_only reader would see a blank until
        # Excel recalculates.  Say so instead of silently blanking a column.
        formulas = []
        for (sheet, row, letter) in self._pending_edits:
            if sheet not in wb.sheetnames:
                continue
            cell = wb[sheet].cell(row=row,
                                  column=column_index_from_string(letter))
            if isinstance(cell.value, str) and cell.value.startswith("="):
                formulas.append(f"{sheet} {letter}{row}")

        target = source
        if formulas:
            preview = "、".join(formulas[:6])
            box = QMessageBox(self)
            box.setWindowTitle("该列是公式")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(
                f"这次要写入的 {len(formulas)} 个单元格是公式：\n\n{preview}\n\n"
                "写回原文件后，公式结果要等 Excel 重新计算才可见。")
            overwrite = box.addButton("写入原文件",
                                      QMessageBox.ButtonRole.DestructiveRole)
            copy_btn = box.addButton("写入副本",
                                     QMessageBox.ButtonRole.AcceptRole)
            box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(copy_btn)
            box.exec()
            clicked = box.clickedButton()
            if clicked is overwrite:
                target = source
            elif clicked is copy_btn:
                target = source.with_name(f"{source.stem}.alicat{source.suffix}")
            else:
                self._append_log(
                    "INFO", "链接同步已取消，表格里的修改仍保留在本次会话。")
                return False

        backup = self._backup_source(target if target.exists() else source)
        applied = []
        try:
            for (sheet, row, letter), raw in self._pending_edits.items():
                if sheet not in wb.sheetnames:
                    continue
                number, status = _parse_number(raw)
                if status == "ok":
                    value = number
                elif status == "blank":
                    value = None
                else:
                    value = raw
                cell = wb[sheet].cell(row=row,
                                      column=column_index_from_string(letter))
                applied.append(f"{sheet} R{row} {letter}: {cell.value} -> {raw}")
                cell.value = value
            wb.save(target)
        except Exception as exc:
            self._append_log("ERROR", f"链接同步失败（表 → Excel）：{exc}")
            return False
        try:
            self._source_expected_mtime = os.path.getmtime(target)
        except OSError:
            self._source_expected_mtime = None
        self._pending_edits.clear()
        self._source_sync_guard = time.monotonic() + 1.0
        detail = "；".join(applied[:20])
        if len(applied) > 20:
            detail += f"；等共 {len(applied)} 处"
        self._append_log(
            "INFO",
            f"链接同步：表 → {target.name}，{count} 处修改（{detail}）"
            + (f"；写入前已备份 {backup.name}" if backup else ""),
        )
        return True

    def _on_source_file_changed(self, path: str) -> None:
        if not self._source_linked:
            return
        # Ignore the echo of our own write: linking must not reload the table.
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = None
        if (self._source_expected_mtime is not None and mtime is not None
                and abs(mtime - self._source_expected_mtime) < 0.05):
            # One save can emit several watcher events; keep ignoring the
            # echo until the file's timestamp actually moves again.
            return
        if self._source_expected_mtime is not None:
            self._source_expected_mtime = None
        # Coalesce bursts and always retry after the write guard expires;
        # dropping the event here would lose the external save entirely.
        self._source_reload_timer.start(400)

    def _reload_linked_source(self) -> None:
        if not self._source_linked or self.workbook is None:
            return
        path = self.workbook.path or self.cfg.excel.path
        if not path:
            return
        remaining = self._source_sync_guard - time.monotonic()
        if remaining > 0:
            self._source_reload_timer.start(int(remaining * 1000) + 60)
            return
        try:
            data = load_workbook_data(self.cfg.excel, path, self.cfg.devices)
        except ExcelLoadError as exc:
            self._append_log("ERROR", f"链接同步失败（Excel → 表）：{exc}")
            return
        old_sheet = (
            self.conditions[self.current_index].sheet
            if 0 <= self.current_index < len(self.conditions) else ""
        )
        old_row = (
            self.conditions[self.current_index].source_row
            if 0 <= self.current_index < len(self.conditions) else None
        )
        self.workbook = data
        self.conditions = self._filtered_conditions(self._sheet_visible_columns)
        self._pending_edits.clear()
        self._rebuild_table_columns(populate=False)
        self._populate_table()
        target = 0
        if old_row is not None:
            for i, cond in enumerate(self.conditions):
                if cond.sheet == old_sheet and cond.source_row == old_row:
                    target = i
                    break
        if self.conditions:
            self.select_index(min(target, len(self.conditions) - 1))
        self._update_header()
        self._update_progress()
        self._update_actions()
        self._source_sync_guard = time.monotonic() + 0.8
        if path not in self._source_watcher.files():
            self._source_watcher.addPath(path)
        self._append_log(
            "INFO",
            f"链接同步：源 Excel → 表，已重新载入 {len(self.conditions)} 条工况。",
        )

    def select_index(self, index: int) -> None:
        if not self.conditions:
            return
        index = max(0, min(index, len(self.conditions) - 1))
        previous = self.current_index
        # Remember where the marker came from: the first click of a
        # double-click already moved the selection, so a later replay needs
        # the row the operator actually started from.
        self._indicator_prev_row = previous
        hbar = self.table.horizontalScrollBar().value()
        self.current_index = index
        rows = getattr(self, "_condition_rows", [])
        table_row = rows[index] if index < len(rows) else index
        self.table.blockSignals(True)
        self.table.selectRow(table_row)
        self.table.blockSignals(False)
        item = self.table.item(table_row, 0)
        if item:
            self.table.scrollToItem(item)
        # Only the user may change the horizontal viewport.  scrollToItem()
        # would otherwise snap the table back to column 0 on every click.
        self._update_header()
        self._update_cards()
        self._refresh_row_states()
        self._update_actions()
        # Restore after all refreshes: selection changes elsewhere in this
        # method can ask the view to scroll back to column 0.
        self.table.horizontalScrollBar().setValue(hbar)
        self._sync_row_indicator(animate=previous != index, old_row=previous)
        if hasattr(self, "sheet_rail"):
            self.sheet_rail.update()

    def _locate_current(self) -> None:
        if not self.conditions:
            return
        index = self.applied_index
        if index is None or not (0 <= index < len(self.conditions)):
            index = self.current_index
        if not (0 <= index < len(self.conditions)):
            return
        rows = getattr(self, "_condition_rows", [])
        table_row = rows[index] if index < len(rows) else index
        item = self.table.item(table_row, 0)
        if item is None:
            return
        hbar = self.table.horizontalScrollBar().value()
        self.table.scrollToItem(item, QAbstractItemView.PositionAtCenter)
        self.table.horizontalScrollBar().setValue(hbar)
        # Move the cursor as well: leaving the selection on row 0 made the
        # button look like it jumped back to the first condition.
        if index != self.current_index:
            self.select_index(index)
        else:
            rows = getattr(self, "_condition_rows", [])
            table_row = rows[index] if index < len(rows) else index
            self.table.blockSignals(True)
            self.table.selectRow(table_row)
            self.table.blockSignals(False)
            self._sync_row_indicator(animate=False)

    def _indicator_rect(self, index: int) -> QRect | None:
        rows = getattr(self, "_condition_rows", [])
        if not (0 <= index < len(rows)):
            return None
        row = rows[index]
        if not (0 <= row < self.table.rowCount()):
            return None
        y = self.table.rowViewportPosition(row)
        height = self.table.rowHeight(row)
        viewport = self.table.viewport()
        if y + height < 0 or y > viewport.height():
            return None
        top = self.table.horizontalHeader().height() + y
        marker = 16
        return QRect(2, top + (height - marker) // 2, 12, marker)

    def _row_marker_color(self, row: int) -> str:
        if not (0 <= row < len(self.conditions)):
            return "#245FD8"
        cond = self.conditions[row]
        sheet_columns = getattr(self, "_sheet_visible_columns", None)
        allowed = sheet_columns.get(cond.sheet) if sheet_columns is not None else None
        letters = [
            letter for letter in self._header_source_letters
            if letter and (allowed is None or letter.upper() in allowed)
        ]
        for letter in letters:
            if (cond.sheet, cond.source_row, letter.upper()) in self._edited_cells:
                continue
            if self._cell_anomalies(cond, letter):
                return "#D92D20"
        for letter in letters:
            if (cond.sheet, cond.source_row, letter.upper()) in self._edited_cells:
                return "#B54708"
        return "#245FD8"

    def _sync_row_indicator(self, animate: bool = False,
                            old_row: int | None = None) -> None:
        indicator = getattr(self, "_row_indicator", None)
        if indicator is None:
            return
        if getattr(self, "_indicator_animating", False) and not animate:
            return
        if not self.conditions or not (
                0 <= self.current_index < len(self.conditions)):
            indicator.hide()
            return
        rect = self._indicator_rect(self.current_index)
        if rect is None:
            indicator.hide()
            return
        new_color = self._row_marker_color(self.current_index)
        group = getattr(self, "_indicator_group", None)
        if group is not None:
            group.stop()
        if not animate or old_row is None or old_row == self.current_index:
            self._indicator_animating = False
            indicator.set_color(new_color)
            indicator.setGeometry(rect)
            indicator.show()
            indicator.raise_()
            self._indicator_row = self.current_index
            return
        old_rect = self._indicator_rect(old_row)
        if old_rect is None:
            indicator.set_color(new_color)
            indicator.setGeometry(rect)
            indicator.show()
            indicator.raise_()
            return
        # The marker must leave in the colour of the row it is leaving: a
        # normal row stays blue and an abnormal row stays red/orange until it
        # has fully disappeared, then the marker takes the new row's colour.
        squeeze_old = QRect(old_rect.left(), old_rect.center().y() - 1,
                            old_rect.width(), 2)
        squeeze_new = QRect(rect.left(), rect.center().y() - 1,
                            rect.width(), 2)
        group = QSequentialAnimationGroup(self)
        for start, end, duration, curve in (
            (old_rect, squeeze_old, 80, QEasingCurve.InOutCubic),
            (squeeze_old, squeeze_new, 50, QEasingCurve.OutCubic),
            (squeeze_new, rect, 60, QEasingCurve.OutCubic),
        ):
            step = QPropertyAnimation(indicator, b"geometry", self)
            step.setDuration(duration)
            step.setStartValue(start)
            step.setEndValue(end)
            step.setEasingCurve(curve)
            group.addAnimation(step)
        old_color = self._row_marker_color(old_row)
        indicator.set_color(old_color)
        if old_color != new_color:
            # Recolour while the marker is a thin travelling line, so neither
            # the source row nor the destination row ever shows the other
            # row's colour.
            def _recolour(anim=None) -> None:
                if anim is None or group.indexOfAnimation(anim) >= 1:
                    indicator.set_color(new_color)
            group.currentAnimationChanged.connect(_recolour)
            group.finished.connect(lambda: indicator.set_color(new_color))
        self._indicator_group = group
        indicator.setGeometry(old_rect)
        indicator.show()
        indicator.raise_()
        self._indicator_animating = True

        def _finish_indicator() -> None:
            self._indicator_animating = False
            self._sync_row_indicator(animate=False)

        group.finished.connect(_finish_indicator)
        group.start()
        self._indicator_row = self.current_index

    def _pulse_row_indicator(self) -> None:
        """Mark a re-apply on the already-selected row without deforming it.

        Stretching the marker read as an unnatural zoom.  A ring that grows
        out of it and fades says "applied again" while the row marker keeps
        its exact geometry; the ring is painted by an overlay in the gutter
        because a child widget cannot paint outside its own rectangle.
        """
        indicator = getattr(self, "_row_indicator", None)
        if indicator is None or not self.conditions:
            return
        rect = self._indicator_rect(self.current_index)
        if rect is None:
            return
        indicator.set_color(self._row_marker_color(self.current_index))
        indicator.setGeometry(rect)
        indicator.show()
        indicator.raise_()
        gutter = getattr(self, "marker_gutter", None)
        if gutter is None:
            return
        ripple = getattr(self, "_indicator_ripple", None)
        if ripple is None:
            ripple = IndicatorRipple(gutter)
            self._indicator_ripple = ripple
        group = getattr(self, "_indicator_group", None)
        if group is not None:
            group.stop()
        centre = QPointF(rect.center().x(), rect.center().y())
        ripple.start_at(centre, self._row_marker_color(self.current_index))
        anim = QPropertyAnimation(ripple, b"progress", self)
        anim.setDuration(520)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda: ripple.hide())
        self._indicator_group = anim
        anim.start()

    # ------------------------------------------------------------------
    # data
    # ------------------------------------------------------------------
    def choose_excel(self) -> None:
        # The picker defaults to the Desktop and never waits on a UNC share
        # before appearing; network paths can be pasted into 位置.
        QTimer.singleShot(0, self._show_excel_dialog)

    def _show_excel_dialog(self) -> None:
        dialog = ExcelFileDialog(
            self, str(Path.home() / "Desktop")
        )
        if dialog.exec() and dialog.selected_path:
            self.load_excel(dialog.selected_path, interactive=True)

    def _workbook_signature(self, path: str) -> str | None:
        """Cheap fingerprint: re-parsing 300+ rows costs about a second."""
        import hashlib as _hashlib
        target = Path(path).expanduser()
        try:
            stat = target.stat()
        except OSError:
            return None
        cfg = self.cfg.excel
        payload = [
            str(target.resolve()), stat.st_mtime_ns, stat.st_size,
            cfg.layout, cfg.header_token, cfg.header_row,
            cfg.data_start_row, str(cfg.data_end_row), tuple(cfg.sheets),
            cfg.pressure_column, cfg.mixture_column, cfg.sequence_column,
            tuple(
                (m.device_id, m.column, m.header, m.scale, m.offset, m.blank,
                 m.enabled, bool(m.column))
                for m in cfg.mappings
            ),
            tuple(
                (d.id, d.enabled, d.full_scale, d.max_setpoint, d.notes)
                for d in self.cfg.devices
            ),
        ]
        return _hashlib.sha256(repr(payload).encode("utf-8")).hexdigest()

    def load_excel(self, path: str, interactive: bool = False) -> None:
        signature = None if interactive else self._workbook_signature(path)
        cached = getattr(self, "_workbook_cache", None)
        data = None
        if signature is not None and cached and cached[0] == signature:
            data = cached[1]
        try:
            if data is None:
                data = load_workbook_data(self.cfg.excel, path, self.cfg.devices)
        except ExcelLoadError as exc:
            headless = QApplication.platformName() in ("offscreen", "minimal")
            if headless:
                self._append_log("ERROR", f"Excel 读取失败：{exc}")
                return
            if self.isVisible() and self.cfg.excel.layout != "auto":
                choice = QMessageBox.question(
                    self,
                    "Excel 读取失败",
                    f"{exc}\n\n是否改用自动识别表头并重新导入？\n"
                    "自动识别会读取每个工作表的首个有效表头，"
                    "之后可在设备设置中选择任意来源列。",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes,
                )
                if choice == QMessageBox.Yes:
                    self.cfg.excel.layout = "auto"
                    self._persist_config()
                    self.load_excel(path, interactive=interactive)
                    return
            self.notify(
                "ERROR", f"Excel 读取失败：{exc}",
                f"Excel 读取失败：{str(exc)[:60]}", 5000,
            )
            return
        if signature is not None:
            self._workbook_cache = (signature, data)
        import hashlib
        workbook_key = hashlib.sha256(
            (data.path + "|" + repr(data.sheets) + "|"
             + repr(data.headers)).encode("utf-8")
        ).hexdigest()[:16]
        saved_raw = self.cfg.ui_sheet_columns.get(workbook_key)
        saved = (
            {str(sheet): {str(letter).upper() for letter in letters}
             for sheet, letters in saved_raw.items()}
            if saved_raw is not None else None
        )
        if interactive:
            dialog = ExcelImportDialog(data, saved, self)
            if not dialog.exec():
                return
            selections = dialog.selected_columns
        else:
            selections = self._normalized_sheet_columns(data, saved)
        self.workbook = data
        self.conditions = data.conditions
        self._pending_edits.clear()
        self._edited_cells.clear()
        self._source_linked = False
        for watched in self._source_watcher.files():
            self._source_watcher.removePath(watched)
        self._update_link_button()
        self._trend_history.clear()
        self.supply_monitor.reset()
        self._supply_warnings.clear()
        self.current_index = 0
        self.applied_index = None
        self.applied_history.clear()
        self.cfg.excel.path = data.path
        self.cfg.excel.header_signature = str(data.stats.get("signature", ""))
        # Keep the experiment clock tied to the workbook, not to a source
        # mapping edit; changing a device's Excel column must not reset the
        # accumulated experiment time.
        changed = self.experiment_stats.open(data.path, workbook_key)
        self._experiment_idle_timer.stop()
        self._update_experiment_stats()
        if changed and self.experiment_stats.applied_count == 0:
            self._append_log("INFO", "实验计时已随工作簿切换清零。")
        self._table_columns_key = workbook_key
        self._sheet_visible_columns = self._normalized_sheet_columns(data, selections)
        self.conditions = self._filtered_conditions(self._sheet_visible_columns)
        # A startup auto-load may display all columns, but it is not a user
        # choice.  Only an explicit import or an existing saved choice is
        # persisted, so the next import preview starts with no checks.
        if interactive or saved is not None:
            self.cfg.ui_sheet_columns[workbook_key] = {
                sheet: sorted(letters)
                for sheet, letters in self._sheet_visible_columns.items()
            }
            self._persist_config()
        self._available_columns = self._collect_available_columns(data)
        self._rebuild_table_columns(populate=False)
        self._rebuild_cards()
        self._populate_table()
        if self.conditions:
            self.table.selectRow(0)
            self.select_index(0)
        self._append_log(
            "INFO",
            f"已加载 {len(self.conditions)} 条工况，{len(data.sheets)} 个 sheet。",
        )
        for warning in data.warnings[:20]:
            self._append_log("WARN", warning)
        bad = sum(1 for c in self.conditions if c.errors)
        if bad:
            self._append_log("WARN", f"有 {bad} 条工况存在列/量程错误，应用前会被拦截。")
        warned = sum(1 for c in self.conditions if c.warnings)
        if warned:
            self._append_log(
                "WARN", f"有 {warned} 条工况使用了空值/精度回退，应用时会记录警告。"
            )
        abnormal = sum(
            1 for cond in self.conditions
            for letter in (cond.source_values or {})
            if self._cell_anomalies(cond, letter)
        )
        if abnormal:
            self._append_log(
                "WARN", f"有 {abnormal} 个已关联单元格异常（淡红色）；双击可编辑。"
            )
        self._update_connection_pill()
        self._update_header()
        self._update_progress()
        self._update_actions()

    def _collect_available_columns(self, data: WorkbookData) -> list[tuple[str, str]]:
        """Offer every source column from every selected sheet.

        The source picker and device dialog must not be limited to the first
        sheet or to a pre-baked experiment schema.  Duplicate headers collapse
        to one entry; a mapped column with an empty header is still listed.
        """
        if not data.display_columns and not data.headers:
            return []
        columns = list(data.display_columns or [])
        seen = {letter for letter, _header in columns}
        for mapping in self.cfg.excel.mappings:
            letter = (mapping.column or "").upper()
            if letter and letter not in seen:
                columns.append((letter, mapping.header or f"列 {letter}"))
                seen.add(letter)
        # Several sheets: every column is offered per sheet ("20kPa!H"), so a
        # device binds to one sheet instead of to a letter that means three
        # different things.  Single-sheet workbooks keep plain letters.
        if len(data.sheets) > 1:
            out: list[tuple[str, str]] = []
            seen_pairs: set[str] = set()
            for sheet in data.sheets:
                headers = data.headers.get(sheet, [])
                for i, header in enumerate(headers, start=1):
                    letter = self._col_letter(i)
                    key = f"{sheet}!{letter}"
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        out.append((key, header or f"{sheet} · 列 {letter}"))
            return out or columns
        return columns

    @staticmethod
    def _col_letter(index: int) -> str:
        from openpyxl.utils import get_column_letter
        return get_column_letter(index)

    def reload_excel(self) -> None:
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path, interactive=True)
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
        if (getattr(self.cfg, "io_daemon", False) and not self.demo
                and QApplication.platformName() not in ("offscreen", "minimal")):
            from ..daemon_boot import ensure_daemon
            ok = ensure_daemon(
                self.cfg,
                log=lambda message: self._append_log(
                    "WARN" if "回退" in message else "INFO", message))
            if not ok:
                self.cfg.io_daemon = False
            else:
                from PySide6.QtCore import QTimer as _QTimer

                _QTimer.singleShot(
                    800, lambda: self.show_toast(
                        "守护进程已就绪；扫描设备后由界面接管", "info", 12000))
        self._accept_worker_signals = True
        self.worker = EngineWorker(
            self.cfg, self.session, demo=self.demo, read_only=self.read_only
        )
        self.worker.connected.connect(self.on_connected)
        self.worker.snapshots_changed.connect(self.on_snapshots)
        self.worker.apply_finished.connect(self.on_apply_finished)
        self.worker.manual_finished.connect(self.on_manual_finished)
        self.worker.units_finished.connect(self.on_units_finished)
        self.worker.gas_finished.connect(self.on_gas_finished)
        self.worker.tare_finished.connect(self.on_tare_finished)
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
            self.show_toast("请先连接设备", "warn")
            return
        self._set_state("connecting", "正在重新连接…")
        self._update_actions()
        self.worker.reconnect_devices()

    def stop_worker(self) -> None:
        # Stop accepting queued snapshot/state signals before waiting for the
        # thread.  Otherwise a final poll can repopulate an already-disconnected
        # UI after stop_worker() has cleared it.
        self.connected = False
        self._accept_worker_signals = False
        if self.worker:
            try:
                self.worker.stop()
                if not self.worker.wait(10000):
                    self._append_log("ERROR", "工作线程未能在 10 秒内退出。")
            except Exception:
                pass
            self.worker = None
        self.state = "disconnected"
        self._last_snapshots = {}
        self._connection_log_sig = None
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
        self._accept_worker_signals = True
        self.connected = bool(result.connected)
        if result.connected:
            self._identity_known = True
            if not self.demo and not self.cfg.ui_scan_confirmed:
                self.cfg.ui_scan_confirmed = True
                self._persist_config()
        self._update_identity_ui()
        self._last_snapshots = {s.device_id: s for s in result.snapshots}
        if not result.connected:
            self._append_log("ERROR", result.message)
        for warning in result.warnings:
            self._append_log("WARN", warning)
        connection_sig = tuple(
            (snap.device_id, snap.online, snap.error) for snap in result.snapshots
        )
        if connection_sig != self._connection_log_sig:
            self._connection_log_sig = connection_sig
            for snap in result.snapshots:
                device = next((d for d in self._devices if d.id == snap.device_id), None)
                label = device.label if device else snap.device_id
                if snap.online:
                    self._append_log(
                        "INFO",
                        f"设备连接：{label} · Unit {snap.unit_id} · 在线",
                    )
                else:
                    self._append_log(
                        "WARN",
                        f"设备连接：{label} · Unit {snap.unit_id} · 离线"
                        + (f"（{snap.error}）" if snap.error else ""),
                    )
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
        if not getattr(self, "_accept_worker_signals", True):
            return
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

    def _cancel_dwell(self, reason: str) -> None:
        """Drop a running hold window without writing a summary."""
        if self._dwell_recorder is None:
            return
        self._dwell_recorder = None
        self._dwell_timer.stop()
        self._dwell_ticker.stop()
        self._append_log("INFO", f"{reason}：已取消保温窗口。")

    def set_auto_step(self, enabled: bool) -> None:
        """Arm or disarm automatic advance between timed conditions."""
        self._auto_step = bool(enabled)
        if enabled:
            self._append_log(
                "INFO", "已开启自动步进：每个工况按 Excel 保温列自动推进。")
        else:
            self._append_log("INFO", "已关闭自动步进；当前工况继续保温。")

    def _maybe_start_dwell(self, index: int | None) -> None:
        """Start the hold window for the condition that just applied."""
        if index is None or index < 0 or index >= len(self.conditions):
            return
        condition = self.conditions[index]
        seconds = float(condition.dwell_seconds or 0.0)
        if seconds <= 0:
            return
        rows = {d.id: d for d in self.cfg.devices}
        recorder = SummaryRecorder(condition.display_name, seconds)
        for device_id, target in (condition.targets or {}).items():
            device = rows.get(device_id)
            recorder.window(
                device_id,
                unit_id=getattr(device, "unit_id", "") if device else "",
                unit=getattr(device, "unit", "") if device else "",
                target=target,
            )
        self._dwell_recorder = recorder
        self._dwell_condition = condition.display_name
        self._dwell_seconds = seconds
        self._dwell_deadline = time.monotonic() + seconds
        self._feed_dwell_samples()
        self._dwell_timer.start(int(seconds * 1000))
        self._dwell_ticker.start()
        self._update_dwell_status()

    def _feed_dwell_samples(self) -> None:
        recorder = self._dwell_recorder
        if recorder is None:
            return
        for device_id, window in recorder.windows.items():
            snap = self._last_snapshots.get(device_id)
            if snap is None or not snap.online:
                continue
            recorder.add_sample(
                device_id, snap.mass_flow, snap.setpoint,
                unit_id=snap.unit_id, unit=window.unit, target=window.target)

    def _dwell_sample_count(self) -> int:
        recorder = self._dwell_recorder
        if recorder is None:
            return 0
        return max((w.count for w in recorder.windows.values()), default=0)

    def _update_dwell_status(self) -> None:
        if self._dwell_recorder is None:
            return
        remaining = max(0, int(round(self._dwell_deadline - time.monotonic())))
        self._status_detail = (
            f"保温 {self._dwell_condition} · 剩余 {remaining}s"
            f" · 已采样 {self._dwell_sample_count()}")
        self._refresh_status()

    def _finish_dwell(self) -> None:
        recorder = self._dwell_recorder
        self._dwell_ticker.stop()
        if recorder is None:
            return
        self._feed_dwell_samples()
        self._dwell_recorder = None
        rows = recorder.rows()
        elapsed = max(0.0, float(recorder.seconds))
        if rows:
            try:
                self.session.condition_summary(
                    recorder.condition_name, rows, elapsed)
            except Exception as exc:  # noqa: BLE001 - logging must not break runs
                self._append_log("WARN", f"稳态摘要写入失败：{exc}")
            for row in rows:
                self._append_log(
                    "INFO",
                    f"{row['condition']} · {row['device_id']}: "
                    f"均值 {row['mean']:g}（{row['samples']} 点，"
                    f"{elapsed:g}s，极差 {row['max'] - row['min']:g}）")
        else:
            self._append_log(
                "WARN", f"{recorder.condition_name}: 保温期间没有采到样本。")
        if self._auto_step and not self.read_only:
            next_index = (self.current_index if self.applied_index is None
                          else self.current_index + 1)
            if 0 <= next_index < len(self.conditions):
                self.select_index(next_index)
                self.apply_current()
            else:
                self._append_log("INFO", "自动步进：已到最后一个工况。")
                self._auto_step = False
                if hasattr(self, "auto_step_btn"):
                    self.auto_step_btn.setChecked(False)

    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:
        if not getattr(self, "_accept_worker_signals", True) or not self.connected:
            return
        self._last_snapshots = {s.device_id: s for s in snapshots}
        if self._dwell_recorder is not None:
            self._feed_dwell_samples()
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
            # Tell the operator where to fix a missing bore, once per session,
            # instead of nagging on every poll.
            if snap and snap.online and device.pipe_diameter_mm <= 0:
                noticed = getattr(self, "_bore_noticed", None)
                if noticed is None:
                    noticed = self._bore_noticed = set()
                if device.id not in noticed:
                    flowing = (snap.mass_flow is not None
                               and device.full_scale > 0
                               and abs(snap.mass_flow) > 0.005 * device.full_scale)
                    if flowing:
                        noticed.add(device.id)
                        self._append_log(
                            "INFO",
                            f"{device.label}: 管径未配置，流速/雷诺数暂不可用；"
                            "在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。",
                        )
            if not snap or not snap.online:
                self.supply_monitor.reset(device.id)
                warning = None
            else:
                warning = self.supply_monitor.update(
                    device.id, device.full_scale,
                    snap.setpoint, snap.mass_flow, now,
                    pressure=snap.pressure,
                )
            previous = self._supply_warnings.get(device.id)
            logged = self._supply_log_seen.get(device.id)
            if warning:
                self._supply_warnings[device.id] = warning
                if warning.severity != logged:
                    self._supply_log_seen[device.id] = warning.severity
                    level = "ERROR" if warning.severity == "critical" else "WARN"
                    self._append_log(level, f"{device.label}: {warning.text}")
            else:
                if logged is not None:
                    online_now = bool(snap and snap.online)
                    high_enough = (
                        online_now and device.full_scale > 0
                        and snap.setpoint is not None
                        and abs(snap.setpoint) >= device.full_scale * 0.9
                    )
                    if high_enough:
                        self._append_log(
                            "INFO", f"{device.label}: 供气恢复正常。"
                        )
                    else:
                        self._append_log(
                            "INFO",
                            f"{device.label}: 供气告警解除（"
                            + ("设备离线" if not online_now else "设定值低于判定阈值")
                            + "），判断暂停。",
                        )
                    self._supply_log_seen.pop(device.id, None)
                self._supply_warnings.pop(device.id, None)
        self._append_trends(snapshots, now)
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is not None:
            dialog.refresh_live()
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
            self._persist_config()
        self._update_actions()

    def on_apply_finished(self, result: ApplyResult) -> None:
        self.applying = False
        self._executing_index = None
        if result.success and not result.entries:
            result.success = False
            result.message = "应用未产生任何设备写入，已按失败处理。"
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
            self._record_experiment_apply()
            self._condition_applied_at = time.monotonic()
            self._update_experiment_stats()
            detail = f"上次下发 #{target_index + 1 if target_index is not None else '—'}"
            detail += f" · {result.duration_ms:.0f} ms"
            if result.skew_ms is not None:
                detail += f" · 首尾差 {result.skew_ms:.0f} ms"
            self._status_detail = detail
            self._set_state("ready", f"已生效 {result.duration_ms:.0f} ms")
            self._maybe_start_dwell(target_index)
            self._refresh_row_states()
            self._update_header()
            self._update_progress()
        else:
            self._status_detail = "应用失败"
            self._set_state("fault", "应用失败")
            self._refresh_row_states()
            self.show_toast("应用失败，详见运行日志", "error", 4000)
        self._update_actions()

    def on_shut_finished(self, result: ShutResult) -> None:
        if not result.success:
            self._append_log("ERROR", result.message)
        if result.success:
            self.supply_monitor.reset()
            self._supply_warnings.clear()
            self._condition_applied_at = None
            self.experiment_stats.record_shut()
            self._experiment_idle_timer.start()
            self._update_experiment_stats()
        self._status_detail = "已全部归零" if result.success else "归零失败"
        self._set_state("shut" if result.success else "fault", result.message)
        if not result.success:
            self.show_toast("归零未完成，详见运行日志", "error", 4000)
        self._refresh_row_states()
        self._update_header()
        self._update_actions()
        if self._close_after_shut:
            self._close_after_shut = False
            if not result.success:
                return
            self._force_close = True
            self.stop_worker()
            self.session.close()
            self.close()

    def on_scan_finished(self, found: list[dict[str, Any]]) -> None:
        self._status_detail = f"扫描到 {len(found)} 台"
        self._set_state("ready" if self.connected else "disconnected", "扫描完成")
        if not found:
            self._append_log("INFO", "扫描完成：未发现设备。")
            return
        lines = [
            f"{item.get('port', '')} {item.get('unit_id', '')}"
            for item in found
        ]
        self._append_log(
            "INFO",
            f"扫描完成：发现 {len(found)} 台设备（" + " · ".join(lines[:8]) + "）",
        )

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
        if self._table_edit_active:
            return
        if self.read_only:
            self.notify("WARN", "只读安全模式：只读模式下不能写任何流量设定。",
                        "只读模式下不能写流量设定")
            return
        if not self.conditions:
            return
        cond = self.conditions[self.current_index]
        # "Nothing is bound" and "bound, but this row is empty" are different
        # faults; reporting the first when the second happened sends the
        # operator to the wrong screen.
        if not any(m.column for m in self._mappings.values()):
            self.notify(
                "WARN",
                "还没有任何设备关联来源列，未执行任何写入；"
                "请在设备卡片的来源按钮中选择列。",
                "没有已关联的设备来源列，未写入",
                2600,
            )
            return
        if cond.errors:
            self.notify(
                "WARN",
                f"{cond.display_name} 存在 {len(cond.errors)} 个错误："
                + "；".join(cond.errors[:8])
                + "。双击异常单元格可修改。",
                f"该工况有 {len(cond.errors)} 处错误，双击单元格修改",
                3200,
            )
            return
        if not self.worker or not self.connected:
            self.notify(
                "WARN",
                "尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。",
                "尚未连接设备",
                2600,
            )
            return
        if self.applying:
            return
        self.applying = True
        self._pending_index = self.current_index
        self._executing_index = self.current_index
        self._status_detail = "正在应用"
        self._set_state("applying", f"正在应用 {cond.display_name}")
        self._refresh_row_states()
        self._update_header()
        self._update_actions()
        self.worker.apply(cond)

    def shut_all(self) -> None:
        if self.read_only:
            self.notify("WARN", "只读安全模式：禁止归零/关阀写入。",
                        "只读模式下不能归零")
            return
        if not self.worker or not self.connected:
            self.notify("WARN", "尚未连接设备，无法归零。", "尚未连接设备")
            return
        self.applying = False
        self._cancel_dwell("全部归零")
        self._status_detail = "正在归零"
        self._set_state("shutting", "正在全部归零…")
        self._update_actions()
        self.worker.shut()

    @staticmethod
    def _apply_demo_labels(cfg) -> None:
        apply_demo_labels(cfg)

    def set_demo_mode(self, checked: bool) -> None:
        if self._switching_mode:
            # Dropping the request is fine, but the button must go back to the
            # real state: a checked box that was never applied made 扫描设备
            # probe real COM ports while the window claimed to be in demo mode.
            self.action_demo.blockSignals(True)
            self.action_demo.setChecked(self.demo)
            self.action_demo.blockSignals(False)
            self._append_log("INFO", "模式正在切换，演示开关已复位，请稍后再试。")
            return
        if checked and self.read_only:
            # Demo and read-only are opposite promises: one simulates a rig so
            # it can be exercised, the other forbids writing anything.  Turning
            # demo on leaves read-only first.
            self.set_read_only_mode(False)
        if checked == self.demo:
            self.action_demo.blockSignals(True)
            self.action_demo.setChecked(self.demo)
            self.action_demo.blockSignals(False)
            return
        if self.worker:
            self.stop_worker()
        if checked:
            self._pre_demo_cfg = copy.deepcopy(self.cfg)
            self._real_workbook = self.workbook
            self.demo = True
            self._apply_demo_labels(self.cfg)
            self.action_demo.blockSignals(True)
            self.action_demo.setChecked(True)
            self.action_demo.blockSignals(False)
            self._append_log("INFO", "演示模式已开启。")
            self._update_mode_labels()
            self._update_identity_ui()
            self._update_actions()
            self._switching_mode = True
            QTimer.singleShot(0, self._rebuild_after_mode_switch)
            return
        self.demo = False
        self.action_demo.blockSignals(True)
        self.action_demo.setChecked(False)
        self.action_demo.blockSignals(False)
        self._restore_real_profile()
        self._append_log("INFO", "已退出演示模式：演示设备与连接已清理。")
        self._update_mode_labels()
        self._update_actions()
        # Repaint the toolbar first, then rebuild the heavy widgets while the
        # event loop keeps breathing.
        self._switching_mode = True
        QTimer.singleShot(0, self._rebuild_after_mode_switch)

    def _rebuild_after_mode_switch(self) -> None:
        """Rebuild in two short steps so the window keeps repainting."""
        try:
            self._rebuild_cards()
        except Exception:
            logging.exception("mode switch: card rebuild failed")
        # The table still shows the previous mode's association tint and
        # targets; repaint it before the grid can be touched again.
        QTimer.singleShot(0, self._finish_mode_switch)

    def _finish_mode_switch(self) -> None:
        try:
            self._rebuild_table_columns()
            self._refresh_row_states()
            self._update_header()
            self._update_progress()
            self._update_actions()
        except Exception:
            logging.exception("mode switch: table rebuild failed")
        finally:
            self._switching_mode = False

    def _restore_real_profile(self) -> None:
        """Undo the in-memory demo overrides.  The workbook is untouched."""
        backup = self._pre_demo_cfg
        self._pre_demo_cfg = None
        self._real_workbook = None
        self.cfg = copy.deepcopy(backup) if backup is not None else load_config()
        self._devices = [d for d in self.cfg.devices if d.enabled]
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        self._identity_known = bool(
            self.cfg.ui_scan_confirmed and self.cfg.devices
        )
        self._trend_history.clear()
        self._last_snapshots = {}
        self._supply_warnings.clear()
        self.supply_monitor.reset()
        self._connection_log_sig = None
        self._edited_cells.clear()
        self._pending_edits.clear()
        # Demo mode forces every mapping to be associated; the real profile
        # must drop those associations and their targets again.
        if self.workbook is not None:
            retarget_conditions(self.conditions, self.cfg.excel.mappings)
        self.state = "disconnected"
        self.connected = False
        self._set_state("disconnected", "已退出演示模式")
        self._update_identity_ui()
        self._update_connection_pill()
        self._update_mode_labels()
        self._update_header()
        self._update_actions()

    def _infer_missing_roles(self) -> None:
        """Give devices whose role was never chosen one from their gas.

        A device created before the gas table existed carries "unknown" and
        draws the fallback badge; the gas itself already says what it is.
        """
        changed = False
        for device in getattr(self.cfg, "devices", []) or []:
            if (device.role or "unknown").strip().lower() != "unknown":
                continue
            guessed = infer_role(device.gas or "")
            if guessed and guessed != "unknown":
                device.role = guessed
                changed = True
        if changed:
            self._persist_config()

    def _persist_config(self) -> None:
        if not self.demo:
            save_config(self.cfg)

    def set_read_only_mode(self, checked: bool) -> None:
        if checked and self.demo:
            # Read-only wins over demo: leave the simulated rig first.
            self.set_demo_mode(False)
        # A permission flag is not a link change.  Restarting the worker here
        # dropped every serial port, which is exactly what must never happen.
        self.read_only = bool(checked)
        if self.worker:
            self.worker.set_read_only(self.read_only)
        self.action_readonly.blockSignals(True)
        self.action_readonly.setChecked(self.read_only)
        self.action_readonly.blockSignals(False)
        self._append_log(
            "INFO",
            "只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。"
            if self.read_only else "只读安全模式已关闭。",
        )
        self._update_mode_labels()
        self._update_connection_pill()
        self._update_actions()

    def _scan_context(self) -> tuple[list[DiscoveredDevice], set[str]]:
        """Describe the live session without touching its serial transports."""
        if not (self.worker is not None and self.connected):
            return [], set()
        ports = {p.id: p for p in self.cfg.ports}
        known: list[DiscoveredDevice] = []
        connected_ports: set[str] = set()
        for device in self._devices:
            port = ports.get(device.port_id)
            port_name = (port.port if port else "") or "DEMO"
            connected_ports.add(port_name)
            snap = self._last_snapshots.get(device.id)
            online = bool(snap and snap.online)
            known.append(DiscoveredDevice(
                port=port_name,
                description="当前连接 · 扫描期间保持连接",
                unit_id=device.unit_id,
                gas=(snap.gas if snap and snap.gas else device.gas),
                pressure=snap.pressure if snap else None,
                temperature=snap.temperature if snap else None,
                mass_flow=snap.mass_flow if snap else None,
                setpoint=snap.setpoint if snap else None,
                status=[] if online else ["离线"],
                firmware=snap.firmware if snap else "",
                control=snap.control_variable if snap else "",
                manufacturer="Alicat Scientific (当前会话)",
                decimals=device.decimals,
                raw="",
                selected=online,
                connected=online,
            ))
        return known, connected_ports

    def scan_devices(self) -> None:
        known, connected_ports = self._scan_context()
        dialog = getattr(self, "_prebuilt_scan", None)
        self._prebuilt_scan = None
        if (dialog is None
                or getattr(self, "_prebuilt_scan_cfg", None) != self.cfg):
            dialog = DeviceScanDialog(self.cfg, demo=self.demo, parent=self)

        dialog._known_devices = list(known)
        dialog._connected_ports = set(connected_ports)
        result = dialog.exec()
        self.statusBar().clearMessage()
        if not result:
            return
        if getattr(dialog, "disconnect_all", False):
            self._disconnect_everything("扫描窗口未勾选任何设备")
            return
        try:
            self._apply_discovered_devices(dialog.selected_devices)
        except Exception as exc:  # a Qt slot swallows this otherwise
            self._append_log("ERROR", f"应用扫描结果失败：{exc}")
            self.show_toast(f"应用扫描结果失败：{exc}", "error", 4200)
            raise

    def _disconnect_everything(self, reason: str) -> None:
        """Close every port on request: the operator needs them elsewhere."""
        was_connected = bool(self.worker) or self.connected
        if self.worker:
            self.stop_worker()
        self._last_snapshots = {}
        self._update_cards()
        self._update_connection_pill()
        self._update_actions()
        self._append_log(
            "INFO",
            f"{reason}：已断开全部设备并释放串口。",
        )
        self.show_toast(
            "已断开全部设备，串口已释放" if was_connected
            else "当前没有连接，串口本来就空闲",
            "info", 3200,
        )

    def _apply_discovered_devices(self, discovered: list) -> None:
        if not discovered:
            return
        old_devices = list(self.cfg.devices)
        old_ports = list(self.cfg.ports)
        # What is on the wire right now, so an apply that changes nothing new
        # does not tear the live session down.
        baud_by_port = {p.id: p.baud for p in old_ports}
        before_signature = {
            (d.unit_id.upper(), d.port_id, baud_by_port.get(d.port_id))
            for d in old_devices if d.enabled
        }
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
                if (match.role or "unknown").lower() == "unknown":
                    match.role = infer_role(match.gas)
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
                scanned_scale = float(getattr(item, "full_scale", None) or 0.0)
                device = DeviceConfig(
                    id=device_id,
                    label=f"{item.gas or 'Alicat'} {item.unit_id} · {port_cfg.port or 'demo'}",
                    gas=item.gas or "Air",
                    port_id=port_cfg.id,
                    unit_id=item.unit_id.upper(),
                    unit=(getattr(item, "unit", "") or "SCCM").upper(),
                    role=infer_role(item.gas or ""),
                    full_scale=scanned_scale,
                    max_setpoint=scanned_scale,
                    decimals=int(getattr(item, "decimals", 4)),
                    gas_check=True,
                    notes=("扫描创建；读数来自设备 LS"
                           if scanned_scale > 0 else
                           "扫描创建；必须先确认满量程/单位，未确认前禁止应用"),
                )
            device.enabled = True
            if device not in new_devices:
                new_devices.append(device)

        # Ticking a device means "connect it".  Anything already configured
        # but left unticked is disconnected by disabling it, never deleted:
        # its label, range and Excel mapping stay for the next scan.
        ticked_ids = {device.id for device in new_devices}
        for old_device in old_devices:
            if old_device.id not in ticked_ids:
                old_device.enabled = False
                new_devices.append(old_device)

        self._identity_known = True
        if not self.demo:
            self.cfg.ui_scan_confirmed = True
        self._update_identity_ui()
        # Keep every port, including the ones only the now-disabled devices
        # use: dropping them left those devices pointing at a port id that no
        # longer existed.
        for port in old_ports:
            if all(port.id != p.id for p in new_ports):
                new_ports.append(port)
        self.cfg.ports = new_ports
        self.cfg.devices = new_devices
        keep_ids = {d.id for d in new_devices}
        self.cfg.excel.mappings = [
            m for m in self.cfg.excel.mappings if m.device_id in keep_ids
        ]
        self.cfg.ui_card_order = [d for d in self.cfg.ui_card_order if d in keep_ids]
        self._persist_config()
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
        baud_by_port = {p.id: p.baud for p in self.cfg.ports}
        after_signature = {
            (d.unit_id.upper(), d.port_id, baud_by_port.get(d.port_id))
            for d in self.cfg.devices if d.enabled
        }
        if self.connected and after_signature == before_signature:
            # Nothing on the wire changed: keep the healthy links, do not
            # reopen ports just because a dialog was accepted.
            self._append_log(
                "INFO",
                "设备与端口均未变化，保持现有连接不重连。",
            )
            self.show_toast("设备未变化，已保持现有连接", "info", 2600)
            return
        self.connect_clicked()

    def change_device_gas(self, device_id: str, gas: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not gas or device.gas == gas:
            return
        if self.worker is None or not self.connected:
            self._append_log("WARN", f"{device.label}: 尚未连接，无法写入气体。")
            self.show_toast("尚未连接设备，气体未写入", "warn", 3000)
            return
        self.worker.change_gas(device_id, gas)
        return

    def on_gas_finished(self, device_id: str, ok: bool, message: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        label = device.label if device else device_id
        if ok:
            self._persist_config()
            self._rebuild_cards()
            self._append_log("INFO", message)
            self.show_toast(f"{label}: {message}", "info", 3200)
        else:
            self._append_log("WARN", message)
            self.show_toast(f"{label}: {message}", "warn", 4000)

    def _legacy_change_device_gas(self, device_id: str, gas: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not gas or device.gas == gas:
            return
        device.gas = gas
        self._persist_config()
        self._rebuild_cards()
        # Writing a gas is a configured change and costs an EEPROM cycle,
        # exactly like a unit change.  The command itself is still
        # unverified on the rig, so only the software expectation moves
        # here and the operator is told plainly.
        self._append_log(
            "INFO",
            f"{device.label}: 软件期望气体改为 {gas}；设备侧写入尚未验证，未下发。",
        )
        self.show_toast(
            f"{device.label}: 气体已记录为 {gas}（尚未写入设备，需真机验证）。",
            "warn", 3600,
        )

    def eventFilter(self, obj, event) -> bool:
        etype = event.type()
        # Only four event kinds matter anywhere in this filter; every widget
        # event of every kind used to pay the full Python cost.
        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove):
            # Card drag is owned by CardBoard's own filter; this window-wide
            # filter only serves the resize edges.
            if self._edge_filter(obj, event):
                return True
        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):
            self._position_table_empty()
            timer = getattr(self, "_fit_timer", None)
            if timer is not None:
                timer.start()
            else:
                QTimer.singleShot(0, self._fit_table_columns)
            self._sync_row_indicator(animate=False)
        if getattr(self, "_source_pick_device_id", None) is not None:
            table = getattr(self, "table", None)
            header = table.horizontalHeader() if table is not None else None
            if event.type() == QEvent.Type.MouseMove:
                column = -1
                if table is not None and obj is table.viewport():
                    column = table.columnAt(event.position().toPoint().x())
                elif header is not None and obj is header.viewport():
                    column = header.logicalIndexAt(event.position().toPoint())
                self._set_pick_hover(column)
            elif event.type() == QEvent.Type.Leave and table is not None:
                if obj in (table.viewport(),
                           header.viewport() if header is not None else None):
                    self._set_pick_hover(-1)
        return super().eventFilter(obj, event)

    def _set_pick_hover(self, column: int) -> None:
        header = self.table.horizontalHeader()
        delegate = self.table.itemDelegate()
        eligible = -1
        if (column is not None and 0 <= column < len(self._header_source_letters)
                and self._header_source_letters[column] is not None):
            eligible = column
        if isinstance(header, DeviceHeaderView):
            if header.hovered_section != eligible:
                header.hovered_section = eligible
                header.viewport().update()
        if isinstance(delegate, DeviceCellDelegate):
            if delegate.hover_column != eligible:
                delegate.hover_column = eligible
                self.table.viewport().update()

    def _spotlight_hole(self) -> QRect:
        header_pos = self.condition_header.mapTo(self, QPoint(0, 0))
        table_pos = self.table.mapTo(self, QPoint(0, 0))
        left = min(header_pos.x(), table_pos.x()) - 6
        top = header_pos.y() - 6
        right = table_pos.x() + self.table.width() + 6
        bottom = table_pos.y() + self.table.height() + 6
        return QRect(left, top, max(1, right - left), max(1, bottom - top))

    def _show_spotlight(self) -> None:
        if not hasattr(self, "_spotlight"):
            self._spotlight = SpotlightOverlay(self)
            self._spotlight.clicked.connect(self._cancel_source_pick)
            # Animate the overlay's own opacity instead of a
            # QGraphicsOpacityEffect: the effect re-renders the whole window
            # into an offscreen buffer on every frame and made the spotlight
            # visibly stutter.
            self._spotlight_anim = QPropertyAnimation(
                self._spotlight, b"opacityValue", self
            )
            self._spotlight_anim.setDuration(130)
            self._spotlight_anim.setStartValue(0.0)
            self._spotlight_anim.setEndValue(1.0)
            self._spotlight_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._spotlight.set_hole(self._spotlight_hole())
        self._spotlight.set_opacity(0.0)
        self._spotlight.show()
        self._spotlight.raise_()
        self._spotlight_anim.stop()
        self._spotlight_anim.start()

    def _column_at_global(self, pos: QPoint) -> int:
        """Column under the cursor in the condition table, or -1."""
        table = getattr(self, "table", None)
        if table is None or table.columnCount() == 0:
            return -1
        header = table.horizontalHeader()
        local = header.mapFromGlobal(pos)
        if header.rect().contains(local):
            return header.logicalIndexAt(local)
        viewport = table.viewport()
        local = viewport.mapFromGlobal(pos)
        if viewport.rect().contains(local):
            return table.columnAt(local.x())
        return -1

    def _on_unit_changed(self, device_id: str, unit: str) -> None:
        """Make the instrument measure in the chosen unit.

        Picking a unit on a card is a request to change the device, not a
        preference about how to read it.  When the instrument is reachable
        the change is written and then verified by readback; the local
        config only follows a confirmed readback, so the panel can never
        show a unit the device is not actually using.
        """
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        unit = normalize_unit(unit)
        snap = self._last_snapshots.get(device.id)
        readback = normalize_unit(getattr(snap, "unit_label", ""))
        label = device.label or device_id
        if readback and same_unit(readback, unit):
            device.unit = unit
            self._persist_config()
            card = self.cards.get(device_id) if hasattr(self, "cards") else None
            if card is not None:
                card.set_unit(unit)
            self._append_log("INFO", f"{label}: 设备单位已经是 {unit}，无需改动。")
            return
        if self.worker is not None and self.connected and not self.read_only:
            self._pending_units[device.id] = unit
            self.worker.change_units(device.id, unit)
            self._status_detail = f"正在把 {label} 的单位切到 {unit}…"
            self._refresh_status()
            return
        reason = "只读模式" if self.read_only else "未连接设备"
        self._append_log(
            "WARN",
            f"{label}: 无法在{reason}下修改设备单位；{unit} 仅记录为待下发。",
        )
        self._pending_units[device.id] = unit

    def _on_source_drag_started(self, device_id: str) -> None:
        if self._source_pick_device_id != device_id:
            self._begin_source_pick(device_id)
        self._source_drag_active = True
        self.setCursor(Qt.CrossCursor)

    def _on_source_drag_moved(self, device_id: str, pos: QPoint) -> None:
        column = self._column_at_global(pos)
        if column >= 0:
            self._set_pick_hover(column)
        else:
            self._set_pick_hover(-1)

    def _on_source_drag_finished(self, device_id: str, pos: QPoint) -> None:
        self._source_drag_active = False
        self.unsetCursor()
        column = self._column_at_global(pos)
        if column >= 0:
            self._on_header_clicked(column)
        else:
            self._cancel_source_pick()

    def _begin_source_pick(self, device_id: str) -> None:
        if not self.conditions or not self._available_columns:
            self.notify(
                "WARN",
                "来源列来自工况表表头；请先打开 Excel，再选择来源列。",
                "请先打开 Excel 工况表",
                2800,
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
        delegate = self.table.itemDelegate()
        if isinstance(delegate, DeviceCellDelegate):
            delegate.pick_mode = True
            delegate.hover_column = -1
        self._show_spotlight()

    def _cancel_source_pick(self) -> None:
        if self._source_pick_device_id is None:
            return
        self._source_pick_device_id = None
        for card in self.cards.values():
            card.set_source_pick(False)
        if isinstance(self.table.horizontalHeader(), DeviceHeaderView):
            self.table.horizontalHeader().set_pick_mode(False)
        delegate = self.table.itemDelegate()
        if isinstance(delegate, DeviceCellDelegate):
            delegate.pick_mode = False
            delegate.hover_column = -1
        if hasattr(self, "_spotlight"):
            self._spotlight.hide()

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
        # change_device_source() reports its own refusal; announcing success
        # here made a blocked bind look applied in the run log.
        self.change_device_source(device_id, letter, header)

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

    def _device_bus(self):
        worker = self.worker
        engine = getattr(worker, "engine", None) if worker else None
        return getattr(engine, "bus", None)

    def read_device_register(self, device_id: str, reg: int) -> str:
        """Read one Alicat register ($$R).  Read-only, no EEPROM write."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        return transport.transact(build_register_read(device.unit_id, reg), retries=0)

    def write_device_register_same(self, device_id: str, reg: int) -> dict:
        """Write a register back with the value it already holds.

        One EEPROM cycle, and the device state cannot change: any mismatch
        between the read and the write target aborts before writing.
        """
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        before = transport.transact(build_register_read(device.unit_id, reg), retries=0)
        match = None
        for token in before.replace("=", " ").split():
            if token.lstrip("+-").isdigit():
                match = token
        if match is None:
            raise RuntimeError(f"回读里没有数值：{before!r}")
        command = build_register_write(device.unit_id, reg, match)
        after = transport.transact(command, retries=0)
        return {"register": int(reg), "value": match,
                "command": command, "before": before, "after": after}

    def read_device_units(self, device_id: str) -> str:
        """The LS answer: setpoint, unit code and unit text as the device sees it."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        return transport.transact(f"{device.unit_id}LS", retries=0)

    def read_device_table(self, device_id: str) -> str:
        """The MB-style register table (??D*), read only."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        lines = transport.transact_lines(f"{device.unit_id}??D*",
                                        timeout_ms=900, max_lines=40)
        return " | ".join(line.strip() for line in lines)

    def write_device_register(self, device_id: str, reg: int, value: int,
                              expect_current: int) -> dict:
        """Write one register, but only if it still holds expect_current.

        The expected value is the operator's declaration of the device state;
        a mismatch aborts before anything is written, which is what keeps a
        unit or gas change from landing on a surprise.
        """
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        before = transport.transact(build_register_read(device.unit_id, reg), retries=0)
        digits = ""
        for token in before.replace("=", " ").split():
            if token.lstrip("+-").isdigit():
                digits = token
        if not digits:
            raise RuntimeError(f"回读里没有数值：{before!r}")
        current = int(digits.lstrip("+-"))
        if current != int(expect_current):
            raise RuntimeError(
                f"寄存器 {reg} 当前是 {current}，与声明的 {expect_current} 不符，"
                "未写入")
        command = build_register_write(device.unit_id, reg, int(value))
        reply = transport.transact(command, retries=0)
        after = transport.transact(build_register_read(device.unit_id, reg), retries=0)
        return {"register": int(reg), "current": current, "target": int(value),
                "command": command, "reply": reply, "after": after}

    def _run_control_step(self, device_id: str, value: float,
                          hold_s: float) -> None:
        """One step from the loopback control port.

        It goes through the same manual-setpoint path the UI uses, so every
        safety check, log line and session record applies; the only addition is
        the automatic return to zero after hold_s seconds.
        """
        from PySide6.QtCore import QTimer

        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        text = f"{value:.{max(0, int(device.decimals))}f}"
        self._append_log(
            "INFO",
            f"控制口：{device.label} → {text} {device.unit}"
            f"（{hold_s:g} 秒后自动归零）",
        )
        self._manual_setpoint_requested(device_id, text)
        if hold_s > 0:
            QTimer.singleShot(int(hold_s * 1000),
                              lambda: self._auto_zero(device_id))

    def _auto_zero(self, device_id: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        self._append_log("INFO", f"控制口：{device.label} 自动归零。")
        self._manual_setpoint_requested(device_id, "0")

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

    def _tare_from_diagnostics(self, device_id: str) -> None:
        """Ask the worker to tare; it runs on the serial thread, not the UI."""
        if self.read_only:
            self._append_log("WARN", "只读安全模式：未执行零点校验。")
            return
        self.worker.tare(device_id)

    def on_tare_finished(self, device_id: str, ok: bool, message: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        label = device.label if device else device_id
        self._append_log("INFO" if ok else "ERROR", message)
        if self.session is not None:
            try:
                self.session.event(
                    "INFO" if ok else "ERROR", f"零点校验：{message}",
                    device=device_id,
                )
            except Exception:
                pass
        dialog = getattr(self, "_diagnostics_dialog", None)
        if dialog is not None:
            try:
                dialog.tare_btn.setEnabled(True)
                dialog.refresh()
            except Exception:
                pass
        self._refresh_status()

    def on_units_finished(self, device_id: str, ok: bool, message: str) -> None:
        """Adopt a unit change only after the instrument confirmed it."""
        wanted = self._pending_units.pop(device_id, None)
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        label = device.label or device_id
        if not ok:
            self._append_log(
                "ERROR",
                f"{label}: 单位切换失败（{message}）；配置未改。",
            )
            self._refresh_status()
            return
        readback = None
        snap = self._last_snapshots.get(device_id)
        if snap is not None:
            readback = normalize_unit(getattr(snap, "unit_label", ""))
        if wanted and readback and same_unit(readback, wanted):
            old_unit = normalize_unit(device.unit)
            device.unit = normalize_unit(readback)
            # The device's numbers are now expressed in the new unit, so the
            # full scale and the setpoint ceiling must be rescaled with it.
            # Leaving 500 SCCM as "500 SLPM" would let the operator command a
            # thousand times the intended flow.
            factor = conversion_factor(old_unit, device.unit)
            if factor is not None and abs(factor - 1.0) > 1e-12:
                if device.full_scale:
                    device.full_scale = round(device.full_scale * factor, 6)
                if device.max_setpoint:
                    device.max_setpoint = round(device.max_setpoint * factor, 6)
                self._append_log(
                    "INFO",
                    f"{label}: 满量程与上限按 {old_unit}→{device.unit} 换算为 "
                    f"{device.full_scale:g} {device.unit}。",
                )
            mapping = self._mappings.get(device_id)
            if mapping is not None:
                # The sheet column keeps its own declared unit; the scale must
                # express that unit in the device's new one, not be forced to
                # 1.  Otherwise 157 SCCM would be sent as 157 SLPM.
                declared = detect_unit(mapping.header or "")
                factor_map = (conversion_factor(declared, device.unit)
                              if declared else None)
                mapping.scale = factor_map if factor_map else 1.0
                if declared and factor_map:
                    self._append_log(
                        "INFO",
                        f"{label}: 来源列按 {declared} 解释，设备按 {device.unit}"
                        f" 收发（×{factor_map:g}）。",
                    )
            self._persist_config()
            # Recompute every condition's target with the new scale: the
            # targets were resolved when the workbook was loaded, so without
            # this the panel would keep pushing the old numbers.
            if self.workbook is not None and self.conditions:
                retarget_conditions(self.conditions, self.cfg.excel.mappings)
                self._populate_table()
                self._refresh_row_states()
            card = self.cards.get(device_id) if hasattr(self, "cards") else None
            if card is not None:
                card.set_unit(device.unit)
            self._update_cards()
            self._append_log(
                "INFO",
                f"{label}: 设备单位已改为 {device.unit}（回读确认），配置已同步。",
            )
            self.show_toast(
                f"{label}: 单位已写入设备并回读确认（{device.unit}）。 注意：每次改变单位都会写入 EEPROM，这是有磨损的操作。",
                "ok", 4200,
            )
        else:
            self._append_log("WARN", f"{label}: {message}；配置未改。")
        self._refresh_status()

    def on_manual_finished(self, ok: bool, message: str) -> None:
        self._append_log("INFO" if ok else "ERROR", message)
        self._status_detail = "手动设定完成" if ok else "手动设定失败"
        if ok:
            self.applied_index = None
            self._update_header()
            self._refresh_row_states()
        self._refresh_status()
        self._update_actions()

    def _declared_from_header(self, device, header: str,
                              column: str | None = None,
                              interactive: bool = True) -> list[str]:
        """Propose the gas/unit the source column declares, then ask.

        The header is a useful hint when a sheet is hand-maintained — a
        mismatched gas is usually noticed halfway through a run — but it is
        still only text in a spreadsheet.  It never rewrites a device silently:
        the operator sees exactly what would change and confirms it.
        """
        notes: list[str] = []
        candidates = [header]
        if column:
            for cond in self.conditions[:40]:
                value = cond.source_values.get(column)
                if value is None:
                    continue
                text = str(value).strip()
                if text:
                    candidates.append(text)
        gas = next((found for found in (detect_gas(text) for text in candidates)
                    if found), None)
        unit = next((found for found in (detect_unit(text) for text in candidates)
                     if found), None)
        gas_change = (f"气体 {device.gas or '—'} → {gas}"
                      if gas and normalize_gas(device.gas or "") != gas else "")
        unit_change = ""
        if unit and normalize_unit(device.unit) != unit:
            unit_change = f"单位 {device.unit} → {unit}"
        label = device.label or device.id
        # The operator's rules for a bound column:
        #   unit differs -> never overwrite the instrument, convert instead;
        #   gas differs  -> the column wins, and say so;
        #   neither declared -> the sheet cannot be trusted, ask for a look.
        if gas and normalize_gas(device.gas or "") != gas:
            previous_gas = device.gas or "—"
            device.gas = gas
            notes.append(f"气体 {previous_gas} → {gas}")
            self.show_toast(
                f"{label}: 气体已按来源列覆写为 {gas}。", "ok", 3200)
        if unit and normalize_unit(device.unit) != unit:
            declared = normalize_unit(unit)
            factor = conversion_factor(declared, device.unit)
            mapping = self._mappings.get(device.id)
            if mapping is not None and factor:
                mapping.scale = factor
                # The cell may now be out of range (or editable again);
                # restyle immediately instead of waiting for the next refresh.
                if hasattr(self, "_refresh_cell_styles"):
                    self._refresh_cell_styles()
            notes.append(
                f"来源列 {declared} → 设备 {device.unit}"
                + (f"，软件 ×{factor:g} 换算" if factor else "，倍率未知"))
            self.show_toast(
                f"{label}: 来源列单位 {declared} 与设备 {device.unit} 不同，"
                "软件会自动换算，不改设备单位。", "warn", 3600)
        if not gas and not unit:
            notes.append("来源列未声明单位与气体")
            self.show_toast(
                f"{label}: 来源列没有单位与气体，请自行确认参数是否正确。",
                "warn", 3800)
        elif not unit:
            self.show_toast(
                f"{label}: 来源列没有单位，请自行确认参数是否正确。",
                "warn", 3600)
        elif not gas:
            self.show_toast(
                f"{label}: 来源列没有气体，请自行确认参数是否正确。",
                "warn", 3600)
        return notes
        if not interactive:
            return ["表头建议：" + "；".join(proposed) + "（需在界面确认后才会应用）"]
        text = ("来源列表头「{}」与当前设备定义不一致：\n\n{}\n\n"
                "是否按表头修改这台设备？").format(
            header, "\n".join(proposed))
        reply = QMessageBox.question(
            self, "按表头修改设备定义？", text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return ["已保留原定义，忽略表头建议：" + "；".join(proposed)]
        if gas and normalize_gas(device.gas or "") != gas:
            notes.append(f"气体 {device.gas or '—'} → {gas}")
            device.gas = gas
        if unit:
            old_unit = normalize_unit(device.unit)
            snap = self._last_snapshots.get(device.id)
            readback = normalize_unit(getattr(snap, "unit_label", ""))
            if same_unit(readback, unit):
                device.unit = unit
                mapping = self._mappings.get(device.id)
                if mapping is not None:
                    mapping.scale = 1.0
                notes.append(f"设备单位已是 {unit}，配置同步为 {unit}")
            else:
                notes.append(
                    f"设备保持 {readback or old_unit or '—'}；表头声明的 {unit} "
                    f"由软件换算，不写设备单位"
                )
        return notes
    @staticmethod
    def _unit_factor(source: str, target: str) -> float | None:
        """How many target units one source unit is worth (flow units)."""
        return conversion_factor(source, target)

    def _live_flow_reason(self) -> str:
        """Why a source binding must not change right now, or "" if it may.

        Rebinding a column changes which number feeds a meter.  Doing that
        while any meter is commanded or actually flowing risks sending a
        different target to a live valve, so it waits for everything to be 0.
        """
        for device in self._devices:
            snap = self._last_snapshots.get(device.id)
            if snap is None:
                continue
            # Only a commanded (non-zero) setpoint blocks a rebinding.  The
            # measured value sits in the noise floor even at rest, so it must
            # not lock the columns.
            setpoint = getattr(snap, "setpoint", None)
            if setpoint is not None and abs(float(setpoint)) > 1e-9:
                return f"{device.label}: 设定 {setpoint:g} {device.unit}"
        return ""

    def _block_source_change(self, action: str, device_id: str) -> bool:
        reason = self._live_flow_reason()
        if not reason:
            return False
        device = next((d for d in self._devices if d.id == device_id), None)
        label = device.label if device else device_id
        message = f"{label}: 有设备非零，禁止{action}（{reason}）。请先全部归零。"
        self._append_log("WARN", message)
        self.show_toast("有设备非零，请先全部归零再改来源列", "warn", 3200)
        return True

    def unbind_device_source(self, device_id: str) -> None:
        """Drop a device's source-column binding.

        This is the only way to free a column for another device: a column in
        use must never be stolen silently, so the transfer is always
        unbind-then-bind, and both steps are written to the run log.
        """
        if self._block_source_change("解除来源列绑定", device_id):
            return
        device = next((d for d in self._devices if d.id == device_id), None)
        mapping = self._mappings.get(device_id)
        label = device.label if device else device_id
        if mapping is None or not mapping.column:
            self._append_log("INFO", f"{label}: 没有需要解除的来源列绑定。")
            return
        column = mapping.column
        # Choosing a column IS the binding, so unbinding must clear the column;
        # keeping it would leave the device fed while the UI says "unbound".
        mapping.column = ""
        mapping.header = ""
        self._persist_config()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        if self.conditions:
            retarget_conditions(self.conditions, self.cfg.excel.mappings)
        self._refresh_source_column_colors()
        self._refresh_cell_styles()
        self._update_cards()
        self._append_log(
            "INFO", f"{label}: 已解除来源列 {column} 的绑定，该列现在可供其他设备使用。"
        )

    def change_device_source(self, device_id: str, column: str, header: str,
                             interactive: bool = True) -> bool:
        if self._live_flow_reason():
            self._block_source_change("更换来源列", device_id)
            return False
        device = next((d for d in self._devices if d.id == device_id), None)
        # First-order error: a source column belongs to exactly one device.
        # Reporting "量程超限" here would describe a consequence, not the cause.
        owner = next(
            (m.device_id for m in self.cfg.excel.mappings
             if m.enabled and m.column == column and m.device_id != device_id),
            None,
        )
        if owner is not None:
            other = next((d for d in self._devices if d.id == owner), None)
            label = (other.label if other else owner)
            self._append_log(
                "ERROR",
                f"{device.label if device else device_id}: 不能关联 {column} · "
                f"{header}，该列已绑定设备 {label}（{owner}）。"
                "请先解除该设备的关联，或为它选择另一列。",
            )
            self._status_detail = f"来源列 {column} 已被 {label} 占用"
            self._refresh_status()
            return False
        mapping = self._mappings.get(device_id)
        previous = (mapping.column, mapping.header) if mapping else None
        snap = self._last_snapshots.get(device_id)
        actual = snap.mass_flow if snap is not None and snap.online else None
        full = max(1e-9, getattr(device, "full_scale", 0.0) or 1.0)
        flowing = actual is not None and abs(actual) > full * 0.005
        # No confirmation box here.  Binding a column no longer writes a
        # flow value, so there is nothing to confirm — and a modal box opened
        # by a drag release was dismissed by that same release, which is the
        # window the operator saw flash.  In-flow devices are reported in the
        # log and on the card instead.
        if flowing:
            self._append_log(
                "WARN",
                f"{device.label if device else device_id}: 设备仍在出流 "
                f"{actual:.3g}，仅更换来源列，未下发任何数值。",
            )
        if mapping is None:
            mapping = MappingConfig(device_id=device_id, column=column, header=header)
            self.cfg.excel.mappings.append(mapping)
        else:
            mapping.column = column
            mapping.header = header
        from ..units import parse_declared_unit
        mapping.unit = parse_declared_unit(header) or ""
        # A header that declares no unit leaves the scale at 1.0, which is only
        # right when the sheet already uses the device unit.  Say so instead of
        # letting a 1000x mismatch surface as a failed setpoint.
        if header and detect_unit(header) is None:
            self._append_log(
                "WARN",
                f"{device.label if device else device_id}: 表头未声明单位，"
                f"倍率保持 {mapping.scale:g}；请确认列值与设备单位一致。",
            )
        if device is not None:
            notes = self._declared_from_header(
                device, header, column=column, interactive=interactive)
            if notes:
                self._append_log(
                    "INFO",
                    f"{device.label}: 已按表头同步（{'；'.join(notes)}）。",
                )
                # The card must show the corrected unit at once, and the change
                # has to survive a restart — otherwise it looks like nothing
                # happened even though the check now passes.
                card = self.cards.get(device_id) if hasattr(self, "cards") else None
                if card is not None:
                    card.set_unit(device.unit)
                self._update_cards()
        self._persist_config()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        # Rewriting every header tooltip under a stationary pointer dismisses
        # the flat tooltip mid-show; drop it first so it cannot flicker.
        controller = self._tooltip_controller()
        if controller is not None:
            controller._cancel()
        self._revalidate_device_mapping(device_id)
        self._refresh_source_column_colors()
        self._refresh_cell_styles()
        checked = sum(
            1 for cond in self.conditions
            if self._cell_anomalies(cond, column)
        )
        self._append_log(
            "INFO",
            f"设备 {device_id}: 来源列改为 {column}；"
            f"快速检查发现 {checked} 个异常单元格。",
        )
        # Binding a column is not "set this flow".  The target is only pushed
        # when the operator presses 应用, so an association cannot change the
        # rig behind their back.
        if self.conditions:
            cond = self.conditions[self.current_index]
            target = cond.targets.get(device_id)
            self._append_log(
                "INFO",
                f"{device_id}: 已关联，当前工况的目标值为 "
                + ("—" if target is None else f"{target:g}")
                + "；按“应用”后才会下发。",
            )
        return True

    def _apply_device_source_value(self, device_id: str) -> None:
        """Push one device to the value of its newly bound source column.

        Applying the whole condition here was wrong: the operator changed one
        device's column, yet every other device was re-validated and unrelated
        faults (an old unit mismatch on a diluent controller) surfaced as if
        the rebind had failed.
        """
        cond = (self.conditions[self.current_index]
                if self.conditions else None)
        if cond is None:
            return
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        target = cond.targets.get(device_id)
        if device is None or target is None:
            self._append_log(
                "INFO",
                f"{device_id}: 该工况在此列没有可用数值，未下发。",
            )
            return
        if not math.isfinite(target):
            self._append_log("WARN", f"{device_id}: 目标值不是有效数字，未下发。")
            return
        self._append_log(
            "INFO",
            f"{device_id}: 按新来源列下发 {target:g}。",
        )
        self.worker.manual_setpoint(device_id, float(target))

    @staticmethod
    def _warm_dialog_surface(dialog) -> None:
        """Pay the first-show polish cost while the splash still covers it."""
        from PySide6.QtCore import Qt as _Qt

        dialog.setAttribute(_Qt.WA_DontShowOnScreen, True)
        dialog.show()
        QApplication.processEvents()
        dialog.hide()
        dialog.setAttribute(_Qt.WA_DontShowOnScreen, False)

    def _prebuild_settings_dialog(self, force: bool = False) -> None:
        if getattr(self, "_prebuilt_settings", None) is not None:
            return
        if getattr(self, "_settings_dialog", None) is not None:
            return
        if not force and not self.isVisible():
            return
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName() == "offscreen":
            return
        try:
            dialog = SettingsDialog(
                self.cfg, self._available_columns, self,
                stats_provider=self._memory_summary,
                snapshot_for=self._last_snapshots.get,
            )
            dialog.reset_buffers_requested.connect(self._reset_buffers)
            if force:
                try:
                    from .mac_chrome import attach_mac_chrome

                    attach_mac_chrome(dialog, dialog.windowTitle() or "")
                    dialog._mac_ready = True
                    from .theme import DIALOG_BUTTON_QSS
                    dialog.setStyleSheet(dialog.styleSheet() + DIALOG_BUTTON_QSS)
                    dialog._dialog_buttons_ready = True
                except Exception:
                    pass
            self._prebuilt_settings = dialog
            self._prebuilt_settings_cfg = copy.deepcopy(self.cfg)
            if force:
                try:
                    self._warm_dialog_surface(dialog)
                except Exception:
                    pass
        except Exception:
            self._prebuilt_settings = None

    def _prebuild_diagnostics_dialog(self, force: bool = False) -> None:
        if getattr(self, "_prebuilt_diagnostics", None) is not None:
            return
        if not force and not self.isVisible():
            return
        try:
            dialog = DiagnosticsDialog(
                self.cfg,
                lambda: list(self._last_snapshots.values()),
                self.session,
                self,
                on_restart=self.connect_clicked,
                on_reconnect=self.reconnect_devices,
                on_open_settings=self.open_settings,
                on_open_device=self.open_device_config,
                on_save_config=self._persist_config,
                on_tare=self._tare_from_diagnostics,
                read_only=self.read_only,
            )
            dialog.live_transports = self._live_transports
            if force:
                from .mac_chrome import attach_mac_chrome
                from .theme import DIALOG_BUTTON_QSS

                attach_mac_chrome(dialog, dialog.windowTitle() or "")
                dialog._mac_ready = True
                dialog.setStyleSheet(dialog.styleSheet() + DIALOG_BUTTON_QSS)
                dialog._dialog_buttons_ready = True
            self._prebuilt_diagnostics = dialog
            self._prebuilt_diagnostics_cfg = copy.deepcopy(self.cfg)
        except Exception:
            self._prebuilt_diagnostics = None

    def _prebuild_device_dialog(self, force: bool = False) -> None:
        if getattr(self, "_prebuilt_device", None) is not None:
            return
        if not force and not self.isVisible():
            return
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName() == "offscreen":
            return
        device = self.cfg.devices[0] if self.cfg.devices else None
        if device is None:
            return
        try:
            self._prebuilt_device = DeviceConfigDialog(
                self.cfg, device, self._mappings.get(device.id),
                self._available_columns,
                self._last_snapshots.get(device.id), self,
                snapshot_for=self._last_snapshots.get,
            )
            if force:
                try:
                    from .mac_chrome import attach_mac_chrome

                    attach_mac_chrome(self._prebuilt_device,
                                      self._prebuilt_device.windowTitle() or "")
                    self._prebuilt_device._mac_ready = True
                    from .theme import DIALOG_BUTTON_QSS
                    self._prebuilt_device.setStyleSheet(
                        self._prebuilt_device.styleSheet() + DIALOG_BUTTON_QSS)
                    self._prebuilt_device._dialog_buttons_ready = True
                except Exception:
                    pass
            self._prebuilt_device_id = device.id
            self._prebuilt_device_cfg = copy.deepcopy(self.cfg)
            if force:
                try:
                    self._warm_dialog_surface(self._prebuilt_device)
                except Exception:
                    pass
        except Exception:
            self._prebuilt_device = None

    def open_device_config(self, device_id: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        dialog = getattr(self, "_prebuilt_device", None)
        if (dialog is not None
                and getattr(self, "_prebuilt_device_id", None) == device_id
                and getattr(self, "_prebuilt_device_cfg", None) == self.cfg):
            self._prebuilt_device = None
        else:
            dialog = None
            self._prebuilt_device = None
            dialog = DeviceConfigDialog(
                self.cfg, device, self._mappings.get(device_id),
                self._available_columns, self._last_snapshots.get(device_id), self,
                snapshot_for=self._last_snapshots.get,
            )
        if not dialog.exec():
            self.statusBar().clearMessage()
            return
        self.statusBar().clearMessage()
        if dialog.result_device is None or dialog.result_mapping is None:
            return
        # A save that moves a source column is a rebinding; it waits for zero.
        old_mapping = self._mappings.get(device_id)
        new_column = dialog.result_mapping.column or ""
        old_column = (old_mapping.column if old_mapping else "") or ""
        if new_column != old_column and self._live_flow_reason():
            self._block_source_change("更换来源列", device_id)
            return
        # Every page edited in the dialog is written, not only the last one.
        devices_out = list(getattr(dialog, "result_devices", []) or
                           [dialog.result_device])
        mappings_out = list(getattr(dialog, "result_mappings", []) or
                            [dialog.result_mapping])
        wire_before = copy.deepcopy(self.cfg)
        for new_device in devices_out:
            for i, d in enumerate(self.cfg.devices):
                if d.id == new_device.id:
                    self.cfg.devices[i] = new_device
                    break
        for new_mapping in mappings_out:
            found = False
            for i, m in enumerate(self.cfg.excel.mappings):
                if m.device_id == new_mapping.device_id:
                    self.cfg.excel.mappings[i] = new_mapping
                    found = True
                    break
            if not found:
                self.cfg.excel.mappings.append(new_mapping)
        needs_reconnect = self._link_config_changed(wire_before, self.cfg)
        was_connected = bool(self.worker)
        if needs_reconnect and self.worker:
            self.stop_worker()
        self._persist_config()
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
            f"单位 {dialog.result_device.unit}，"
            + ("来源列 " + dialog.result_mapping.column
               if dialog.result_mapping.column else "未关联来源列")
            + "。",
        )
        self._update_mode_labels()
        self._update_actions()
        if needs_reconnect and (was_connected or self.cfg.ui_scan_confirmed
                                or self.demo):
            self.connect_clicked()

    @staticmethod
    def _link_config_changed(before, after) -> bool:
        """True when the change touches the live serial link.

        Ports, the device list and each device's port/Unit ID are read when
        the worker starts; everything else (display, safety limits, Excel
        mapping) can be applied without dropping the connection.
        """
        def ports(cfg):
            return sorted(
                (p.id, p.port, p.baud, p.vid, p.pid, p.serial_number)
                for p in cfg.ports
            )

        def devices(cfg):
            return sorted(
                (d.id, bool(d.enabled), d.port_id, d.unit_id) for d in cfg.devices
            )

        return ports(before) != ports(after) or devices(before) != devices(after)

    def open_settings(self) -> None:
        # Opening settings must not disturb a running session: the dialog works
        # on a deep copy, and only a change that touches the live link forces a
        # reconnect afterwards.
        before = copy.deepcopy(self.cfg)
        dialog = getattr(self, "_prebuilt_settings", None)
        if (dialog is not None
                and getattr(self, "_prebuilt_settings_cfg", None) == self.cfg):
            self._prebuilt_settings = None
        else:
            dialog = None
            self._prebuilt_settings = None
            dialog = SettingsDialog(self.cfg, self._available_columns, self,
                                    stats_provider=self._memory_summary,
                                    snapshot_for=self._last_snapshots.get)
            dialog.reset_buffers_requested.connect(self._reset_buffers)
        self._settings_dialog = dialog
        try:
            accepted = dialog.exec()
        finally:
            self._settings_dialog = None
            self.statusBar().clearMessage()
        # Warm the next open in the background: rebuilding on every open was
        # what made it feel slow (300 ms+ after the first use).
        if not accepted:
            return
        self.cfg = dialog.cfg
        needs_reconnect = self._link_config_changed(before, self.cfg)
        was_connected = bool(self.worker)
        if needs_reconnect and self.worker:
            self.stop_worker()
        self._persist_config()
        self._devices = self._enabled_devices()
        self._mappings = {
            m.device_id: m for m in self.cfg.excel.mappings if m.enabled
        }
        if self.cfg.excel.path:
            self.load_excel(self.cfg.excel.path)
        else:
            self._rebuild_table_columns()
        self._rebuild_cards()
        will_reconnect = needs_reconnect and bool(
            was_connected or self.cfg.ui_scan_confirmed or self.demo
        )
        if needs_reconnect:
            self._append_log(
                "INFO",
                "设置已保存；串口/设备连接换过，正在按新配置自动重连。"
                if will_reconnect else "设置已保存；连接未改动，保持在线。",
            )
        else:
            self._append_log("INFO", "设置已保存；本次改动不影响连接，保持在线。")
        self._update_mode_labels()
        self._update_actions()
        if will_reconnect:
            self.connect_clicked()

    def _refresh_memory_chip(self) -> None:
        """Keep the status-bar memory chip in step with the real usage."""
        chip = getattr(self, "memory_chip", None)
        if chip is None:
            return
        try:
            stats = self._memory_summary()
        except Exception:
            return
        used = float(stats.get("memory_mb", 0) or 0)
        details = "当前 {:.0f} MB · 峰值 {:.0f} MB · 曲线 {} 点 · 日志 {} 行".format(
            used, float(stats.get("peak_mb", 0) or 0),
            stats.get("trend_points", 0), stats.get("log_rows", 0))
        chip.set_stats(used, stats.get("level", "ok"), details)

    def _live_transports(self) -> dict:
        """Port id to transport for every port this window already holds."""
        worker = getattr(self, "worker", None)
        engine = getattr(worker, "engine", None) if worker is not None else None
        bus = getattr(engine, "bus", None) if engine is not None else None
        transports = getattr(bus, "transports", None)
        return dict(transports) if isinstance(transports, dict) else {}
    def open_diagnostics(self) -> None:
        dialog = getattr(self, "_prebuilt_diagnostics", None)
        self._prebuilt_diagnostics = None
        if (dialog is None
                or getattr(self, "_prebuilt_diagnostics_cfg", None) != self.cfg):
            dialog = DiagnosticsDialog(
                self.cfg,
                lambda: list(self._last_snapshots.values()),
                self.session,
                self,
                on_restart=self.connect_clicked,
                on_reconnect=self.reconnect_devices,
                on_open_settings=self.open_settings,
                on_open_device=self.open_device_config,
                on_save_config=self._persist_config,
                on_tare=self._tare_from_diagnostics,
                read_only=self.read_only,
            )
        # The self test runs inside this process, which already owns the
        # ports; hand it the live transports so it reports the real link
        # instead of "拒绝访问".
        dialog.live_transports = self._live_transports
        self._diagnostics_dialog = dialog
        dialog.exec()
        self._diagnostics_dialog = None
        self.statusBar().clearMessage()
        # A repair inside the dialog may have edited the config; make sure the
        # new definition reaches the cards even when the dialog was closed
        # without a reload.
        self._update_cards()
        self._update_actions()

    def _balance_splitter(self) -> None:
        """Give the device column a fixed share of the width."""
        if getattr(self, "_splitter_dragged", False):
            return
        split = getattr(self, "main_split", None)
        if split is None or split.count() != 2:
            return
        width = max(1, split.width())
        if abs(width - getattr(self, "_split_balanced_width", 0)) < 8:
            return
        self._split_balanced_width = width
        left = int(width * 0.52)
        self._balancing = True
        try:
            split.setSizes([left, max(1, width - left)])
        finally:
            self._balancing = False

    def _note_splitter_drag(self, *_args) -> None:
        """A hand-set ratio wins over the automatic balance."""
        if getattr(self, "_balancing", False):
            return
        self._splitter_dragged = True

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if os.environ.get("ALICAT_CLICK_SCAN_AFTER_SHOW"):
            from PySide6.QtCore import QTimer as _T

            _T.singleShot(1500, self.action_scan.trigger)
        if not getattr(self, "_layout_restored", False):
            self._layout_restored = True
            self._restore_layout()
        self._sync_window_chrome()
        QTimer.singleShot(0, self._balance_splitter)
        QTimer.singleShot(400, self._balance_splitter)
        QTimer.singleShot(900, self._balance_splitter)
        QTimer.singleShot(4000, self._dump_layout)
        QTimer.singleShot(1200, self._announce_recovery)
        # Build the two heavy dialogs after the window is interactive, so the
        # first open is instant.  They are never shown here.

    def _restore_layout(self) -> None:
        """Saved window geometry and split ratio, or the first-run default.

        First launch opens the smallest grid the app allows; later launches
        come back exactly where the operator left the window.
        """
        from PySide6.QtCore import QByteArray

        saved_geometry = getattr(self.cfg, "ui_window_geometry", "") or ""
        saved_split = getattr(self.cfg, "ui_splitter_state", "") or ""
        if saved_geometry:
            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))
            if saved_split:
                self.main_split.restoreState(
                    QByteArray.fromBase64(saved_split.encode()))
            # A restored ratio is the operator's own choice: keep the automatic
            # 52/48 balance from overwriting it on the next resize.
            self._splitter_dragged = True
            self._split_balanced_width = self.main_split.width()
            self._fit_to_work_area()
            return
        self.resize(self.minimumSize())
        # First launch defaults to the grid, but a saved *manual* choice must
        # win: the operator explicitly picked the list and it has to come back.
        if (getattr(self.cfg, "ui_view_mode", "list") != "grid"
                and not getattr(self.cfg, "ui_view_mode_manual", False)):
            self._set_view_mode("grid", persist=False)
    def maximize_to_work_area(self) -> None:
        """Maximise inside the available area, not the raw screen.

        Qt's showMaximized() fills the whole screen for a frameless window,
        which puts our title bar underneath a shell dock's top bar.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        self._pre_max_rect = self.geometry()
        self._custom_max = True
        self.setGeometry(screen.availableGeometry())
        if getattr(self, "_title_bar", None) is not None:
            self._title_bar.set_maximized(True)

    def _fit_to_work_area(self) -> None:
        """Keep the window inside the desktop's available area.

        Shell docks (MyDockFinder on invictus) publish a top menu bar in the
        available geometry.  A restored full-screen rect ignores it, so the
        custom title bar ends up underneath the dock bar.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        full = screen.geometry()
        geometry = self.geometry()
        too_big = (geometry.width() >= full.width()
                   and geometry.height() >= full.height())
        outside = (geometry.top() < available.top()
                   or geometry.left() < available.left()
                   or geometry.right() > available.right()
                   or geometry.bottom() > available.bottom())
        if not (too_big or outside):
            return
        self._pre_max_rect = geometry
        self._custom_max = True
        self.setGeometry(available)
        if getattr(self, "_title_bar", None) is not None:
            self._title_bar.set_maximized(True)

    def show_help(self) -> None:
        from .help_dialog import HelpDialog

        dialog = HelpDialog(self)
        dialog.exec()

    def show_about(self) -> None:
        AboutDialog(self).exec()

    # ------------------------------------------------------------------
    # rendering
    # ------------------------------------------------------------------
    def _update_mode_labels(self) -> None:
        for action, state in (
            (self.action_demo, self.demo),
            (self.action_readonly, self.read_only),
        ):
            if action.isChecked() != state:
                action.blockSignals(True)
                action.setChecked(state)
                action.blockSignals(False)
        if self.read_only:
            mode_text = "只读模式"
            mode_bg, mode_fg = "#FEF3E2", "#B54708"
        elif self.demo:
            mode_text = "演示模式"
            mode_bg, mode_fg = "#EFF4FF", "#1D4ED8"
        else:
            mode_text = "实际设备"
            mode_bg, mode_fg = "#ECFDF3", "#067647"
        if hasattr(self, "mode_summary"):
            self.mode_summary.setText(mode_text)
            self.mode_summary.setStyleSheet(
                f"background:{mode_bg}; color:{mode_fg}; border-radius:7px;"
                " padding:4px 9px; font-size:10.5px; font-weight:600;"
            )
        if hasattr(self, "status_strip"):
            # Kept in sync but not shown: the footer no longer carries 模式.
            self.status_strip.mode_label.setText(f"模式: {mode_text}")
            self.status_strip.set_safety(self.read_only)
        self.safety_pill.setText("只读")

    def _update_identity_ui(self) -> None:
        if not hasattr(self, "card_scroll"):
            return
        show = bool(self._identity_known or self.connected)
        self.card_scroll.setVisible(show)
        self.device_placeholder.setVisible(not show)
        if hasattr(self, "filter_bar"):
            self.filter_bar.setVisible(show)
        if hasattr(self, "view_btn"):
            self.view_btn.setEnabled(show and self.state not in (
                "connecting", "applying", "shutting", "scanning"
            ))
        if hasattr(self, "action_bar"):
            self.action_bar.setVisible(show)

    def _update_connection_pill(self) -> None:
        online = 0
        total = 0
        if self.connected:
            online = sum(1 for s in self._last_snapshots.values() if s.online)
            total = len(self._last_snapshots)
            if total and online < total:
                color = "#B54708"
                tip = f"{online}/{total} 台设备在线，其余自动重连中"
            else:
                color = "#12B76A"
                tip = f"{online}/{total} 台设备在线" if total else "连接已建立"
            text = "●"
        elif self.worker and self.state in ("connecting", "scanning"):
            color, text, tip = "#2F6FED", "●", "正在连接"
        else:
            color, text, tip = "#98A2B3", "●", "未连接"
        alert_count = len(self._supply_warnings)
        alert_count += sum(
            1 for state in self._device_states.values()
            if getattr(state, "status_tone", "") == "error"
        )
        if alert_count and self.connected:
            color = "#B54708"
            tip = f"{online}/{total} 台在线；{alert_count} 个设备需要关注"
        if hasattr(self, "status_strip"):
            self.status_strip.set_daemon_state(
                *self._daemon_status(online, total, alert_count))
        if hasattr(self, "device_count_label"):
            self.device_count_label.setText(
                f"{online}/{total} 在线" if self.connected and total else "未连接"
            )

    def _daemon_status(self, online: int, total: int,
                       alert_count: int) -> tuple[str, str]:
        """What the footer glyph says about alicatd, in four states."""
        if getattr(self, "demo", False):
            return "local", "演示模式：使用内置模拟器，不需要 alicatd"
        if not getattr(self.cfg, "io_daemon", False):
            return "local", "未启用守护进程：串口由界面直接管理"
        engine = getattr(self.worker, "engine", None) if self.worker else None
        # A live daemon is a fact about the loopback port, not about one
        # engine object.  The direct-serial fallback used to leave this footer
        # saying "alicatd 未运行" while the daemon was in fact polling.
        try:
            from ..daemon_boot import daemon_reachable

            reachable = daemon_reachable(
                getattr(self.cfg, "io_daemon_host", "127.0.0.1"),
                getattr(self.cfg, "io_daemon_port", 8767))
        except Exception:
            reachable = False
        if not reachable and engine is not None and hasattr(engine, "ping"):
            try:
                reachable = bool(engine.ping())
            except Exception:
                reachable = False
        if not reachable:
            return "down", (                "alicatd 未运行，设备当前无人控制。"                "解决：先启动 alicatd（AlicatFlowConsole.exe --daemon）再打开本窗口；"                "或在配置里把 io_daemon 设为 false，让本窗口直连串口。")
        if not self.connected:
            if total <= 0:
                return "degraded", "守护进程在运行；扫描设备后由界面接管"
            return "degraded", f"守护进程在运行；{total} 台设备尚未连接"
        problems = max(0, total - online) + max(0, alert_count)
        if problems:
            detail = []
            if total > online:
                detail.append(f"{total - online} 台离线")
            if alert_count:
                detail.append(f"{alert_count} 个告警")
            return "degraded", "守护进程正常：" + "、".join(detail)
        return "healthy", f"守护进程 alicatd 正常：{online}/{total} 在线，无告警"

    def _text_source_columns(self) -> list[tuple[str, str]]:
        """Columns whose cells are mostly free text rather than pure numbers.

        The rule is derived from the workbook itself: a visible, unmapped
        source column qualifies when at least two cells hold text and text
        cells dominate its non-empty cells.  Nothing is hard-coded to a
        pressure/mixture schema, and columns with no text never appear.
        """
        source = getattr(self, "_table_source_columns", []) or self._source_columns()
        if not source or not self.conditions:
            return []
        mapped = {
            (mapping.column or "").upper()
            for mapping in self._mappings.values()
            if mapping
        }
        result: list[tuple[str, str]] = []
        for letter, header in source:
            if (letter or "").upper() in mapped:
                continue
            nonempty = 0
            textish = 0
            for cond in self.conditions:
                value = cond.source_values.get(letter)
                if value is None:
                    continue
                text = self._source_text(value).strip()
                if not text:
                    continue
                nonempty += 1
                if _parse_number(value)[1] != "ok":
                    textish += 1
            if nonempty and textish >= 2 and textish / nonempty >= 0.6:
                result.append((letter, header or f"列 {letter}"))
        return result

    def _condition_meta_fields(self, cond: Condition) -> list[tuple[str, str]]:
        fields: list[tuple[str, str]] = []
        sheets = self.workbook.sheets if self.workbook is not None else []
        if len(sheets) > 1 and cond.sheet:
            fields.append(("Sheet", cond.sheet))
        for letter, header in self._text_source_columns():
            value = cond.source_values.get(letter)
            text = "" if value is None else self._source_text(value).strip()
            if text:
                fields.append((header, text))
        return fields

    def _update_header(self) -> None:
        if not self.conditions:
            self.condition_title.setText("尚未加载工况")
            self.condition_meta.setText("")
            if hasattr(self, "status_strip"):
                self.status_strip.set_meta_fields([])
            if hasattr(self, "status_strip"):
                self.status_strip.pressure_label.setText("")
                self.status_strip.pressure_label.setVisible(False)
                self.status_strip.pressure_icon.setVisible(False)
            if hasattr(self, "context_strip"):
                self.context_strip.condition.setText("当前工况 —")
                self.context_strip.pressure.setText("源字段 —")
                self.context_strip.mixture.setText("")
                self.context_strip.stability.setText("")
            return
        cond = self.conditions[self.current_index]
        self.condition_title.setText(
            f"当前工况 #{self.current_index + 1}/{len(self.conditions)}"
        )
        meta = self._condition_meta_fields(cond)
        self.status_strip.set_meta_fields(meta)
        if hasattr(self, "status_strip"):
            # Source metadata is already rendered in condition_meta; a
            # separate hard-coded pressure segment would duplicate it and
            # imply every workbook has a pressure column.
            self.status_strip.pressure_label.setText("")
            self.status_strip.pressure_label.setVisible(False)
            self.status_strip.pressure_icon.setVisible(False)
        if hasattr(self, "context_strip"):
            self.context_strip.condition.setText(
                f"当前工况 #{self.current_index + 1}/{len(self.conditions)}"
            )
            self.context_strip.pressure.setText(
                " · ".join(f"{label}: {value}" for label, value in meta)
            )
            self.context_strip.mixture.setText("")


    def _polish_combos(self) -> None:
        for combo in self.findChildren(QComboBox):
            view = combo.view()
            view.setStyleSheet(
                "QAbstractItemView { background:#FFFFFF; color:#1D2939;"
                " border:none; outline:0; padding:4px;"
                " selection-background-color:#EAF2FF;"
                " selection-color:#1D4ED8; }"
            )
            view.setFrameShape(QFrame.NoFrame)
            combo.setMaxVisibleItems(10)

    def _update_experiment_stats(self) -> None:
        if not hasattr(self, "status_strip"):
            return
        self.status_strip.experiment_label.setText(self.experiment_stats.summary())
        self.status_strip.hold_label.setText(self._hold_text())

    def _hold_text(self) -> str:
        """How long the current condition has been applied."""
        started = getattr(self, "_condition_applied_at", None)
        if started is None or self.applied_index is None:
            return "当前工况 —"
        elapsed = max(0.0, time.monotonic() - started)
        from ..experiment_stats import format_duration
        return f"当前工况 {format_duration(elapsed)}"

    def _settle_experiment_idle(self) -> None:
        if self.experiment_stats.settle_idle():
            self._update_experiment_stats()

    def _record_experiment_apply(self) -> None:
        if not self.conditions:
            return
        cond = self.conditions[self.current_index]
        self.experiment_stats.record_apply(cond.condition_id)
        self._experiment_idle_timer.stop()
        self._update_experiment_stats()

    TREND_SPAN_S = 1800.0      # half an hour of trace is plenty
    TREND_MAX_POINTS = 2400    # hard cap per device, whatever the poll rate

    def _trend_capacity(self) -> int:
        poll_s = max(0.05, (self.cfg.safety.poll_interval_ms or 200) / 1000.0)
        return int(min(self.TREND_MAX_POINTS,
                       max(600, self.TREND_SPAN_S / poll_s)))

    def _check_memory(self) -> None:
        """Sample the process and step down the ladder when it grows too fat."""
        value = memory_sample()
        if value is None:
            return
        self._memory_sample = value
        step = self._memory_watchdog.update(value)
        if step == "warn":
            self._memory_reduced = True
            self.cfg.safety.poll_interval_ms = max(
                1000, int(self.cfg.safety.poll_interval_ms or 200)
            )
            self._append_log(
                "WARN",
                f"内存 {value.private_mb:.0f} MB 超过 1.5 GB，轮询已降到 1 Hz。",
            )
        elif step == "shed":
            self._trend_shed = True
            self._trim_buffers()
            self.cfg.safety.poll_interval_ms = 2000
            self._append_log(
                "ERROR",
                f"内存 {value.private_mb:.0f} MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。",
            )
        elif step == "exit":
            self._write_memory_diagnostics()
            self._append_log(
                "ERROR",
                f"内存 {value.private_mb:.0f} MB 超过 3 GB，控制台将自行退出。",
            )
            self.close()

    def _trim_buffers(self) -> None:
        for device_id, history in self._trend_history.items():
            if len(history) > 600:
                self._trend_history[device_id] = deque(
                    list(history)[-600:], maxlen=history.maxlen
                )
        panel = getattr(self, "log_panel", None)
        if panel is not None and len(getattr(panel, "entries", [])) > 200:
            panel.entries = panel.entries[-200:]
            panel._render()
        self._update_cards()

    def _reset_buffers(self) -> None:
        """Operator escape hatch: drop trace history and the log view."""
        for device_id, history in list(self._trend_history.items()):
            history.clear()
        self._trend_shed = False
        self._memory_reduced = False
        panel = getattr(self, "log_panel", None)
        if panel is not None:
            panel.entries = []
            panel._render()
        self._update_cards()
        self._append_log("INFO", "已重置曲线与日志缓冲。")

    def _memory_summary(self) -> dict[str, object]:
        value = self._memory_sample or memory_sample()
        trend_points = sum(len(h) for h in self._trend_history.values())
        panel = getattr(self, "log_panel", None)
        return {
            "memory_mb": (value.private_mb if value else 0.0),
            "working_set_mb": (value.working_set_mb if value else 0.0),
            "peak_mb": round(self._memory_watchdog.peak_mb, 1),
            "level": self._memory_watchdog.level,
            "trend_points": trend_points,
            "log_rows": len(getattr(panel, "entries", []) if panel else []),
            "poll_ms": self.cfg.safety.poll_interval_ms,
        }

    def _write_memory_diagnostics(self) -> None:
        try:
            path = write_memory_diagnostics(
                logs_dir(), {"summary": self._memory_summary(),
                             "devices": [d.id for d in self._devices]}
            )
            self._append_log("INFO", f"内存诊断已写入 {path}")
        except OSError as exc:            # a full disk must not mask the exit
            self._append_log("ERROR", f"内存诊断写入失败：{exc}")

    def _append_trends(self, snapshots: list[DeviceSnapshot], now: float) -> None:
        by_id = {snap.device_id: snap for snap in snapshots}
        # Bounded by both wall time and point count: at 200 ms polling the old
        # fixed 3600 deque covered only 12 minutes and held 14k points at once.
        if self._trend_shed:
            return
        cap = self._trend_capacity()
        for device in self._devices:
            history = self._trend_history.get(device.id)
            if history is None or history.maxlen != cap:
                history = deque(history or (), maxlen=cap)
                self._trend_history[device.id] = history
            snap = by_id.get(device.id)
            if snap is not None and snap.online:
                history.append(TrendPoint(
                    now, snap.mass_flow, snap.setpoint, snap.temperature, True
                ))
            else:
                history.append(TrendPoint(now, None, None, None, False))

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
            state = getattr(card, "_state", None)
            self._device_states[device.id] = state
            self._log_device_alarms(device, state)
        self._apply_device_filters(refresh=False)

    def _log_device_alarms(self, device: DeviceConfig, state) -> None:
        """Mirror card alarms into the run log, once per change.

        Keyed on the alarm set itself, so a reading that sits on the edge of
        tolerance does not flood the log every poll.
        """
        if state is None:
            return
        seen = getattr(self, "_alarm_seen", None)
        if seen is None:
            seen = self._alarm_seen = {}
        pending = getattr(self, "_alarm_clear_at", None)
        if pending is None:
            pending = self._alarm_clear_at = {}
        # What was already announced, which is not the same as what is on
        # screen: an alarm that flaps off and on every poll is one event.
        announced_all = getattr(self, "_alarm_logged", None)
        if announced_all is None:
            announced_all = self._alarm_logged = {}
        texts = list(getattr(state, "alarms", ()) or ())
        # One physical event, one line: the supply monitor already writes the
        # cause ("实际仅 68% 设定值…"), so the alarm mirror must not write the
        # same thing again under a second level, and the derived deviation is
        # a symptom of that same cause.
        supply = getattr(state, "supply_warning", None)
        texts = [text for text in texts
                 if not text.startswith("疑似供气异常")]
        if supply is not None:
            texts = [text for text in texts if not text.startswith("流量偏差")]
        tone = getattr(state, "status_tone", "") or ""
        current = {
            self._alarm_kind(text): (text, tone) for text in texts
        }
        previous = seen.get(device.id, {})
        label = f"{device.label}（{device.gas or '—'}）"
        now = time.monotonic()
        if current == previous:
            # A reading that sits on the tolerance edge flips the alarm set on
            # and off every poll.  Hold the clear message for a moment so the
            # log gets one event, not a flap.
            if not current and device.id in pending:
                if now - pending[device.id] >= 4.0:
                    pending.pop(device.id, None)
                    announced_all.pop(device.id, None)
                    self._append_log("INFO", f"{label} 告警解除")
            return
        seen[device.id] = current
        if current:
            pending.pop(device.id, None)
            announced = announced_all.get(device.id, {})
            # A severity change (warn -> error) is a new event worth one line;
            # a changing percentage is not, because the identity already
            # removes live numbers; a flap that returns inside the hold window
            # is the same event and stays silent.
            changed = {
                kind for kind in current
                if kind not in announced
                or announced[kind][1] != current[kind][1]
            }
            for kind in sorted(changed):
                text, current_tone = current[kind]
                level = "ERROR" if current_tone == "error" else "WARN"
                self._append_log(level, f"{label} {text}")
            announced_all[device.id] = current
            return
        # The alarm set went empty: remember when, and only announce the clear
        # once it has stayed empty long enough to be a real recovery.
        if previous:
            pending[device.id] = now

    @staticmethod
    def _alarm_kind(text: str) -> str:
        """Alarm identity without its live numbers.

        The deviation percentage changes on every poll, so the raw text would
        write a new line per sample; the shape of the message is the identity.
        """
        return re.sub(r"[-+]?\d+(?:[.,]\d+)?", "#", text)

    def _apply_device_filters(self, *_args, refresh: bool = True) -> None:
        if not hasattr(self, "card_board"):
            return
        text = (self.device_search.text() if hasattr(self, "device_search")
                else "").strip().lower()
        status_key = (self.status_filter.currentText()
                      if hasattr(self, "status_filter") else "全部状态")
        role_key = (self.role_filter.currentText()
                    if hasattr(self, "role_filter") else "按设备类型")
        device_key = (self.device_filter.currentData()
                      if hasattr(self, "device_filter") else None)
        role_map = {"燃料": "fuel", "稀释气": "diluent",
                    "伴流气体": "coflow", "未分类": "unknown"}
        visible = 0
        for device in self._devices:
            card = self.cards.get(device.id)
            if card is None:
                continue
            state = self._device_states.get(device.id)
            haystack = " ".join((
                device.label, device.gas, device.unit_id,
                card.port_label, device.id,
                getattr(state, "status_text", ""),
                getattr(state, "warning_text", ""),
            )).lower()
            match = not text or text in haystack
            if device_key:
                match = match and device.id == device_key
            if status_key == "在线":
                match = match and bool(state and state.online)
            elif status_key == "离线":
                match = match and not bool(state and state.online)
            elif status_key == "需关注":
                match = match and bool(state and (
                    state.status_tone in ("warn", "error")
                    or state.connection == "reconnecting"
                ))
            if role_key not in ("按设备类型", "全部角色"):
                match = match and (device.role or "unknown") == role_map.get(role_key)
            # setVisible() invalidates layouts; only touch it on a change.
            if card.isVisibleTo(self.card_board) != match:
                card.setVisible(match)
            visible += int(match)
        text = self._status_online_text()
        if hasattr(self, "device_count_label") and (
                self.device_count_label.text() != text):
            self.device_count_label.setText(text)
        if refresh:
            self.card_board.updateGeometry()

    def _status_online_text(self) -> str:
        if self.connected:
            online = sum(1 for s in self._last_snapshots.values() if s.online)
            total = len(self._last_snapshots)
            return f"{online}/{total} 在线" if total else "已连接"
        return "未连接"

    def _set_state(self, state: str, message: str = "") -> None:
        self.state = state
        text = STATE_TEXT.get(state, state)
        colors = {
            "ready": ("rgba(236,253,243,0.9)", "#067647"),
            "degraded": ("rgba(255,250,235,0.9)", "#B54708"),
            "fault": ("rgba(254,243,242,0.9)", "#C0322F"),
            "applying": ("rgba(239,248,255,0.9)", "#175CD3"),
            "shutting": ("rgba(254,243,242,0.9)", "#C0322F"),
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
        if detail.startswith("手动设定"):
            headline = detail
        elif self.state == "ready":
            # Aggregate the worst state among devices: an error must read as
            # 告警 in red, not be flattened into an amber "注意" while the
            # cards themselves say 告警.
            tones = {getattr(s, "status_tone", "")
                     for s in self._device_states.values()}
            if "error" in tones:
                headline = "告警"
                self._headline_tone = "error"
                self.state_label.setStyleSheet(
                    "color:#C0322F; background:#FEECEC; padding:3px 8px;"
                    " border-radius:7px; font-weight:600;"
                )
            elif "warn" in tones or self._supply_warnings:
                headline = "注意"
                self._headline_tone = "warn"
                self.state_label.setStyleSheet(
                    "color:#B54708; background:#FEF3E2; padding:3px 8px;"
                    " border-radius:7px;"
                )
            else:
                headline = "系统正常"
                self._headline_tone = "ok"
                self.state_label.setStyleSheet(self._status_style)
        else:
            headline = STATE_TEXT.get(self.state, detail)
        self.state_label.setText(headline)
        if hasattr(self, "status_strip"):
            tone = getattr(self, "_headline_tone", "ok")
            self.status_strip.set_health(
                "error" if (tone == "error" or self.state in ("fault", "shutting"))
                else ("warn" if tone == "warn" else "ok")
            )
            self.status_strip.poll_label.setText(f"轮询: {poll} ms")
            detail_text = self._status_detail or ""
            if detail_text.startswith("上次下发"):
                parts = [p.strip() for p in detail_text.split(" · ")]
                apply_part = "上次下发"
                if not (
                    self.applied_index is not None
                    and self.applied_index == self.current_index
                ):
                    apply_part = parts[0].replace("上次下发 ", "上次下发: ")
                if len(parts) > 1 and "ms" in parts[1]:
                    apply_part = f"{apply_part} · {parts[1]}"
                self.status_strip.apply_label.setText(apply_part)
                skew_part = next((p for p in parts if p.startswith("首尾差")), "")
                skew_part = skew_part.replace("首尾差 ", "首尾差: ")
                self.status_strip.skew_label.setText(skew_part or "首尾差: —")
            else:
                self.status_strip.apply_label.setText("上次下发: —")
                self.status_strip.skew_label.setText("首尾差: —")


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

    def _on_logs_copied(self, count: int) -> None:
        # Copy feedback belongs in the UI, not in the log stream itself.
        if count:
            self.show_toast(f"已复制 {count} 条日志到剪贴板")
        else:
            self.show_toast("没有可复制的日志", tone="warn")

    def show_toast(self, text: str, tone: str = "ok",
                   hold_ms: int = 1800) -> None:
        toast = getattr(self, "_toast", None)
        if toast is None:
            return
        toast.show_message(text, tone, hold_ms)

    def notify(self, level: str, message: str, toast_text: str | None = None,
               hold_ms: int = 2200) -> None:
        """Log the detail and surface the summary as a transient toast."""
        self._append_log(level, message)
        tone = "error" if level == "ERROR" else (
            "warn" if level == "WARN" else "ok"
        )
        self.show_toast(toast_text or message, tone, hold_ms)

    def _append_log(self, level: str, message: str) -> None:
        # One line per event: a repeated identical message inside a few
        # seconds (double dispatch, poll-driven repeats) is the same event,
        # and printing it twice is what made the log look like it was
        # flooding.
        now = time.monotonic()
        seen = getattr(self, "_log_recent", None)
        if seen is None:
            seen = self._log_recent = {}
        key = (level, message)
        if now - seen.get(key, -1e9) < 3.0:
            return
        seen[key] = now
        if len(seen) > 400:
            cutoff = now - 30.0
            self._log_recent = {k: v for k, v in seen.items() if v >= cutoff}
        stamp = datetime.now().strftime("%H:%M:%S")
        self.session.ui_log(level, message, stamp)
        if hasattr(self, "log_panel"):
            self.log_panel.append(level, message, stamp)
        self.session.event(level, message)

    def _allow_process_exit(self) -> None:
        self._force_close = True

    def _device_zero_state(self) -> str:
        online = [
            snap for snap in self._last_snapshots.values()
            if snap is not None and snap.online
        ]
        if not online:
            return "unknown"
        for snap in online:
            for value in (snap.setpoint, snap.mass_flow):
                if value is not None and abs(float(value)) > 1e-9:
                    return "unzeroed"
        return "zero"

    def _save_layout(self) -> None:
        """Remember the window and the split ratio for the next launch."""
        try:
            self.cfg.ui_window_geometry = bytes(
                self.saveGeometry().toBase64()).decode("ascii")
            self.cfg.ui_splitter_state = bytes(
                self.main_split.saveState().toBase64()).decode("ascii")
            self._persist_config()
        except Exception:
            pass

    def _shutdown_daemon(self) -> None:
        if (not getattr(self.cfg, "io_daemon", False) or self.demo
                or QApplication.platformName() in ("offscreen", "minimal")):
            return
        try:
            from ..daemon_boot import stop_daemon

            stop_daemon(self.cfg, log=lambda m: self._append_log("INFO", m))
        except Exception:
            pass

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        try:
            from ..taskbar_icon import force_taskbar_icon

            force_taskbar_icon(self)
        except Exception:
            pass

    def closeEvent(self, event) -> None:
        self._save_layout()
        if (self._force_close or QApplication.closingDown()
                or not self.isVisible() or not event.spontaneous()):
            self.experiment_stats.close()
            self.stop_worker()
            self._shutdown_daemon()
            self.session.close()
            try:
                from ..config import app_data_dir

                (app_data_dir() / "session.running").unlink(missing_ok=True)
            except OSError:
                pass
            event.accept()
            return
        if self.applying:
            self.show_toast("正在应用工况，完成后再关闭", "warn", 2600)
            event.ignore()
            return
        zero_state = self._device_zero_state()
        can_zero = bool(
            zero_state == "unzeroed" and not self.read_only
            and self.worker and self.connected
        )
        reason = (
            "当前为只读模式，无法自动归零。"
            if self.read_only else "设备未连接，无法自动归零。"
        )
        dialog = ExitConfirmDialog(self, zero_state, can_zero, reason)
        if dialog.exec() != QDialog.Accepted:
            event.ignore()
            return
        if dialog.choice == "zero":
            self._close_after_shut = True
            self.shut_all()
            event.ignore()
            return
        self.experiment_stats.close()
        self.stop_worker()
        self._shutdown_daemon()
        self.session.close()
        event.accept()


