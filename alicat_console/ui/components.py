"""Reusable shell components: section headers, pills and the status strip."""
from __future__ import annotations

import logging
import time
from datetime import datetime

from PySide6.QtCore import (
    Property, QEvent, QObject, QPointF, QPropertyAnimation,
    QRect, QRectF, QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QCursor, QPainter, QPainterPath, QPalette, QPen, QPixmap,
    QPolygonF, QRegion,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractScrollArea, QApplication, QFrame,
    QGraphicsOpacityEffect, QHBoxLayout, QHeaderView, QLabel, QScrollBar,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .icons import icon


def readonly_table(table, headers=None):
    """The shape every dialog table shares: rows only, no grid, read-only.

    Five lines of the same configuration were repeated in settings, the scan
    dialog and the diagnostics page; keeping them here is the difference
    between three copies drifting apart and one behaviour."""
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    if headers is not None:
        table.setHorizontalHeaderLabels(list(headers))
    return table

# Event kinds as plain ints.  These filters receive every event of the
# whole application (tens of thousands during a window resize), and each
# `QEvent.ToolTip` lookup plus enum comparison costs more than the body.
_EV_TOOLTIP = int(QEvent.Type.ToolTip)
_EV_ENTER = int(QEvent.Type.Enter)
_EV_HOVER_ENTER = int(QEvent.Type.HoverEnter)
_EV_MOUSE_MOVE = int(QEvent.Type.MouseMove)
_EV_LEAVE = int(QEvent.Type.Leave)
_EV_CANCEL = frozenset(int(kind) for kind in (
    QEvent.Type.MouseButtonPress, QEvent.Type.Wheel, QEvent.Type.KeyPress,
    QEvent.Type.WindowDeactivate))

from .theme import BADGE

logger = logging.getLogger(__name__)


def _label(text: str, object_name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(object_name)
    return label


class AdaptiveLabel(QLabel):
    """A label that asks for its full text but paints it elided."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setTextInteractionFlags(Qt.NoTextInteraction)

    def minimumSizeHint(self):  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint

    def paintEvent(self, event):  # noqa: N802 - Qt API
        text = self.text()
        metrics = self.fontMetrics()
        if metrics.horizontalAdvance(text) <= self.width():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        elided = metrics.elidedText(text, Qt.ElideRight, max(0, self.width()))
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.rect(), int(self.alignment()), elided)
        painter.end()


class ElidedLabel(QLabel):
    """QLabel that shortens its text instead of forcing the layout wider."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = text
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt API
        self._full = text
        self._elide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._full, Qt.ElideRight, max(0, self.width())
        )
        super().setText(shown)

    def minimumSizeHint(self):  # noqa: N802 - Qt API
        """May shrink to nothing so a long identity elides, not the reading."""
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint


class Toast(QFrame):
    """Small transient confirmation card, docked above the status strip."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("toastCard")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setStyleSheet(
            "QFrame#toastCard { background:#101828; border:none;"
            " border-radius:10px; }"
            "QLabel { color:#FFFFFF; background:transparent;"
            " font-size:12px; font-weight:500; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 9, 16, 9)
        row.setSpacing(8)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(14, 14)
        row.addWidget(self.icon_label)
        self.label = QLabel("")
        row.addWidget(self.label)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(140)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.timeout.connect(self._fade_out)
        # Two timers: showing a new toast must cancel the previous one's hide.
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self.hide)
        self.hide()

    def _fade_to(self, value: float) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(value)
        self._fade.start()

    def show_message(self, text: str, tone: str = "ok", hold_ms: int = 1800) -> None:
        color = {"ok": "#4ADE80", "warn": "#FBBF24",
                 "error": "#FCA5A5"}.get(tone, "#4ADE80")
        glyph = "check_circle" if tone == "ok" else "warning"
        self.icon_label.setPixmap(icon(glyph, color, 14).pixmap(14, 14))
        self.label.setText(text)
        self.adjustSize()
        self._reposition()
        self.raise_()
        self._hide.stop()
        self.show()
        self._fade_to(1.0)
        self._hold.start(hold_ms)

    def _fade_out(self) -> None:
        self._fade_to(0.0)
        self._hide.start(170)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        margin, bottom = 22, getattr(parent, "TOAST_BOTTOM_OFFSET", 68)
        self.move(max(margin, (parent.width() - self.width()) // 2),
                  max(margin, parent.height() - self.height() - bottom))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reposition()


class TooltipPopup(QWidget):
    """Flat, rounded, delayed tooltip that never steals the pointer."""

    MAX_WIDTH = 380

    def __init__(self):
        # Top-level and un-parented: a Qt.ToolTip window needs no OS frame,
        # which is where the hard shadow and the stray titled box came from.
        super().__init__(None)
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        # Pin the palette too: a popup that loses its stylesheet goes black.
        self.setAttribute(Qt.WA_StyledBackground, True)
        palette = self.palette()
        for role, colour in ((QPalette.Window, "#FFFFFF"),
                             (QPalette.Base, "#FFFFFF"),
                             (QPalette.WindowText, "#344054"),
                             (QPalette.Text, "#344054")):
            palette.setColor(role, QColor(colour))
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 12)
        self.card = QFrame()
        self.card.setObjectName("flatTooltip")
        self.card.setStyleSheet(
            "QFrame#flatTooltip { background:#FFFFFF;"
            " border:1px solid #DDE3EC; border-radius:7px; }"
        )
        self.label = QLabel("")
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)
        font = QApplication.font()
        font.setPixelSize(12)
        self.label.setFont(font)
        self.label.setStyleSheet("color:#344054; background:transparent;")
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.addWidget(self.label)
        outer.addWidget(self.card)
        # No drop shadow: a shadow reads as a smudged border on this UI.
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(110)

    def show_text(self, text: str, global_pos) -> None:
        same = self.isVisible() and self.label.text() == text
        anchor = QApplication.widgetAt(global_pos)
        owner = (QApplication.activeModalWidget()
                 or (anchor.window() if anchor is not None else None)
                 or QApplication.activeWindow())
        if owner is None:
            visible = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
            owner = visible[0] if visible else None
        if owner is None:
            return
        if self.parentWidget() is not owner:
            self.setParent(owner)
        self.label.setText(text)
        self.label.setFixedSize(self._measure(text))
        self.layout().activate()
        local = owner.mapFromGlobal(global_pos)
        x, y = local.x() + 14, local.y() + 18
        if x + self.width() > owner.width() - 8:
            x = local.x() - self.width() - 12
        if y + self.height() > owner.height() - 8:
            y = local.y() - self.height() - 12
        x = max(8, min(x, max(8, owner.width() - self.width() - 8)))
        y = max(8, min(y, max(8, owner.height() - self.height() - 8)))
        self.move(x, y)
        if same and self.isVisible():
            self.raise_()
            return
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(1.0)
        self._fade.start()

    def _measure(self, text: str) -> QSize:
        """Size from this text alone: a word-wrapped label keeps its old size."""
        metrics = self.label.fontMetrics()
        content_max = self.MAX_WIDTH - 44
        lines = text.splitlines() or [text]
        single = max(metrics.horizontalAdvance(line) for line in lines) + 2
        width = min(content_max, max(20, single))
        rect = metrics.boundingRect(
            QRect(0, 0, width, 10_000), Qt.TextWordWrap, text
        )
        height = max(metrics.height(), rect.height())
        self.setFixedSize(width + 44, height + 34)
        return QSize(width, height)

    def hide_now(self) -> None:
        self._fade.stop()
        self.setWindowOpacity(0.0)
        self.hide()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        # A platform hide bypasses the controller; drop the pending text.
        super().hideEvent(event)
        owner = getattr(self, "owner", None)
        if owner is not None:
            owner.forget_pending()


class NativeToolTipBlocker(QObject):
    """Stop Qt's native tooltip: under a dark theme it is a black box."""

    def __init__(self, app):
        super().__init__(app)
        self._seen = 0
        app.installEventFilter(self)
        logger.info("提示通道自检：原生提示拦截器已安装")

    def eventFilter(self, obj, event):
        if event.type() != QEvent.ToolTip:
            return False
        # Swallow it and answer with the flat popup, never the system theme.
        self._seen += 1
        controller = getattr(QApplication.instance(),
                             "_flat_tooltip_controller", None)
        if self._seen == 1:
            logger.info("已拦截第一个原生提示事件（%s）；自定义控制器=%s",
                        type(obj).__name__,
                        "有" if controller is not None else "无")
        if controller is not None:
            try:
                widget = event.widget() if hasattr(event, "widget") else obj
                text = controller._text_at(event.globalPos(), widget)
                if text and not controller._suspended:
                    controller.popup.show_text(text, event.globalPos())
            except Exception:
                pass
        return True


class TooltipController(QObject):
    """Replaces native tooltips: 1s dwell, flat popup, never on quick pass."""

    DELAY_MS = 1000

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.popup = TooltipPopup()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(self.DELAY_MS)
        self.timer.timeout.connect(self._show_pending)
        self._pending_text = ""
        self._pending_pos = None
        self._pending_anchor = None      # QPointer to the hovered widget
        self._suspended_until = 0.0
        self.popup.owner = self
        app.installEventFilter(self)

    @staticmethod
    def _text_at(global_pos, widget=None) -> str:
        if widget is None:
            widget = QApplication.widgetAt(global_pos)
        if widget is None:
            return ""
        parent = widget.parentWidget()
        if isinstance(parent, QAbstractItemView):
            index = parent.indexAt(parent.viewport().mapFromGlobal(global_pos))
            if index.isValid() and index.data(Qt.ToolTipRole):
                return str(index.data(Qt.ToolTipRole))
        if isinstance(widget, QHeaderView):
            section = widget.logicalIndexAt(widget.mapFromGlobal(global_pos))
            if section >= 0 and widget.model() is not None:
                text = widget.model().headerData(section, Qt.Horizontal,
                                                 Qt.ToolTipRole)
                if text:
                    return str(text)
        # Walk up: the cursor is usually over an inner label of the owner.
        node = widget
        while node is not None:
            text = node.toolTip()
            if text:
                return text
            node = node.parentWidget()
        return ""

    def suspend(self) -> None:
        """Hold tooltips off briefly while the board is rebuilt (a time box)."""
        self._suspended_until = time.monotonic() + 1.5
        self._cancel()

    def resume(self) -> None:
        self._suspended_until = 0.0

    @property
    def _suspended(self) -> bool:
        return time.monotonic() < self._suspended_until

    @staticmethod
    def _alive_visible(widget) -> bool:
        """True only while the Qt object still exists and is on screen."""
        try:
            return bool(widget.isVisible())
        except RuntimeError:            # the C++ object was already destroyed
            return False

    def forget_pending(self) -> None:
        self.timer.stop()
        self._pending_text = ""
        self._pending_pos = None
        self._pending_anchor = None

    def _schedule(self, global_pos) -> None:
        if self._suspended:
            return
        text = self._text_at(global_pos)
        if not text:
            self._cancel()
            return
        if text == self._pending_text and self.timer.isActive():
            return
        self._pending_text = text
        self._pending_pos = global_pos
        self._pending_anchor = QApplication.widgetAt(global_pos)
        self.timer.start()

    def refresh_at(self, global_pos) -> None:
        """Re-evaluate the hovered text without changing the dwell delay."""
        self._schedule(global_pos)

    def hide_now(self) -> None:
        """Cancel the pending dwell and take any visible tooltip down.

        Public counterpart of _cancel(): opening a modal dialog has to clear
        the pill, otherwise it stays on screen after the dialog closes (the
        operator saw 打开全局设置 hovering over a closed window).
        """
        self._cancel()

    def _cancel(self) -> None:
        self.forget_pending()
        self.popup.hide_now()

    def _show_pending(self) -> None:
        if self._suspended:
            return
        if not self._pending_text or self._pending_pos is None:
            return
        anchor = self._pending_anchor
        if anchor is not None and not TooltipController._alive_visible(anchor):
            # Destroyed or hidden while waiting; stale coordinates would flash.
            self.forget_pending()
            return
        try:
            self.popup.show_text(self._pending_text, self._pending_pos)
        except RuntimeError:
            # Its parent window died with it; rebuild, never touch a dead object.
            self.popup = TooltipPopup()
            self.popup.owner = self
            self.popup.show_text(self._pending_text, self._pending_pos)

    def eventFilter(self, obj, event):
        etype = event.type().value
        if etype == _EV_TOOLTIP:
            # Qt already waited its hover delay; show at once, do not stack.
            widget = event.widget() if hasattr(event, "widget") else None
            text = self._text_at(event.globalPos(), widget)
            if text and not self._suspended:
                self._pending_text = text
                self._pending_pos = event.globalPos()
                self.timer.stop()
                self._show_pending()
            return True
        if etype == _EV_ENTER or etype == _EV_HOVER_ENTER:
            # Enter also fires on layout changes; cancelling here flashed.
            if not self.popup.isVisible():
                self._schedule(QCursor.pos())
        elif etype == _EV_MOUSE_MOVE:
            pos = QCursor.pos()
            if self.popup.isVisible():
                text = self._text_at(pos)
                if text and text != self._pending_text:
                    self._cancel()
                    self._schedule(pos)
                return False
            self._schedule(pos)
        elif etype == _EV_LEAVE:
            position = QCursor.pos()
            if self._text_at(position):
                self._schedule(position)
            else:
                self._cancel()
        elif etype in _EV_CANCEL:
            self._cancel()
        return False


class RoundedScrollBar(QScrollBar):
    """Paints its own pill handle so the ends are always rounded."""

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setStyleSheet("QScrollBar { background: transparent;"
                           " border: none; margin: 0; }")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#94A3B8" if self.underMouse() else "#CBD5E1"))
        low, high = self.minimum(), self.maximum()
        span = high - low + self.pageStep()
        if span <= 0:
            return
        vertical = self.orientation() == Qt.Vertical
        length, breadth = ((self.height(), self.width()) if vertical
                           else (self.width(), self.height()))
        handle = length if high == low else max(24.0, length * self.pageStep() / span)
        offset = 0.0
        if high > low:
            offset = max(0.0, length - handle) * (self.value() - low) / (high - low)
        if vertical:
            handle_rect = QRectF(1, offset, breadth - 2, handle)
        else:
            handle_rect = QRectF(offset, 1, handle, breadth - 2)
        radius = (breadth - 2) / 2
        painter.drawRoundedRect(handle_rect, radius, radius)


def use_rounded_scrollbars(area) -> None:
    """Replace both scrollbars on a scroll area with pill-handle versions."""
    if not isinstance(area, QAbstractScrollArea):
        return
    vertical, horizontal = (RoundedScrollBar(orient, area)
                            for orient in (Qt.Vertical, Qt.Horizontal))
    vertical.setFixedWidth(8)
    horizontal.setFixedHeight(8)
    area.setVerticalScrollBar(vertical)
    area.setHorizontalScrollBar(horizontal)


class SpotlightOverlay(QWidget):
    """Dim everything except a rectangular hole over the condition table."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self._hole = QRect()
        self._radius = 14
        self._opacity = 1.0
        self.hide()

    def _path(self, pad: float = 0.0) -> QPainterPath:
        radius = float(self._radius + pad)
        path = QPainterPath()
        path.addRoundedRect(
            QRectF(self._hole).adjusted(-pad, -pad, pad, pad), radius, radius)
        return path

    def set_hole(self, hole: QRect) -> None:
        self._hole = QRect(hole)
        self.setGeometry(self.parentWidget().rect())
        rounded = QRegion(self._path().toFillPolygon().toPolygon())
        self.setMask(QRegion(self.rect()).subtracted(rounded))
        self.update()

    def set_opacity(self, value: float) -> None:
        self._opacity = max(0.0, min(1.0, float(value)))
        self.update()

    def opacity(self) -> float:
        return self._opacity

    opacityValue = Property(float, opacity, set_opacity)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        painter.fillRect(self.rect(), QColor(15, 23, 42, 80))
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QColor(143, 180, 255, 220))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(self._path(2))
        painter.end()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ShiftWheelFilter(QObject):
    """Use Shift+wheel for horizontal scrolling on a table viewport."""

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Wheel and event.modifiers() & Qt.ShiftModifier:
            bar = getattr(obj.parent(), "horizontalScrollBar", lambda: None)()
            if bar is not None:
                delta = event.angleDelta().y() or event.angleDelta().x()
                bar.setValue(bar.value() - delta // 2)
                event.accept()
                return True
        return super().eventFilter(obj, event)


def pill(text: str, tone: str = "muted") -> QLabel:
    label = QLabel(text)
    label.setObjectName("statusPill")
    bg, fg = BADGE.get(tone, BADGE["muted"])
    label.setStyleSheet(
        f"QLabel#statusPill {{ background:{bg}; color:{fg};"
        " border-radius:8px; padding:2px 7px; font-size:9.5px;"
        " font-weight:600; }"
    )
    label.setAlignment(Qt.AlignCenter)
    return label


class SectionHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", icon_name: str = "",
                 parent=None):
        super().__init__(parent)
        self.setObjectName("sectionHeader")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        if icon_name:
            mark = QLabel()
            mark.setPixmap(icon(icon_name, "#316CF4", 20).pixmap(20, 20))
            mark.setFixedSize(22, 22)
            mark.setAlignment(Qt.AlignCenter)
            row.addWidget(mark)
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        self.title = _label(title, "sectionTitle")
        self.subtitle = _label(subtitle, "sectionSub")
        self.subtitle.setVisible(bool(subtitle))
        text_col.addWidget(self.title)
        text_col.addWidget(self.subtitle)
        row.addLayout(text_col)
        row.addStretch(1)
        self.trailing = QHBoxLayout()
        self.trailing.setContentsMargins(0, 0, 0, 0)
        self.trailing.setSpacing(6)
        row.addLayout(self.trailing)


# Rendered daemon glyphs keyed by (state, blink): the poll path asks for the
# same state five times a second, and each paint built a fresh pixmap.
_DAEMON_PIXMAPS: dict[tuple, QPixmap] = {}


class StatusStrip(QFrame):
    """Segmented instrument footer modelled on the reference console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusStrip")
        # QStatusBar adds a 3 px frame margin; 38 - 2*3 = 32 keeps the text
        # axis aligned with the docked memory chip.
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        row = QHBoxLayout(self)
        # No right margin: the last item is the separator that introduces the
        # memory chip, so the strip ends flush at 8 px after 轮询.
        row.setContentsMargins(18, 0, 0, 0)
        row.setSpacing(8)

        # The left-most tick IS the daemon state; the tooltip carries detail.
        self._daemon_state = "local"
        self._daemon_blink = False
        self._daemon_tooltip = ""
        self._health_tone = None
        self._daemon_timer = QTimer(self)
        self._daemon_timer.setInterval(650)
        self._daemon_timer.timeout.connect(self._blink_daemon)

        def stat(glyph: str, colour: str, text: str) -> tuple[QLabel, QLabel]:
            icon_label = self._icon_label(glyph, colour, 13)
            label = QLabel(text)
            label.setObjectName("statusText")
            row.addWidget(icon_label)
            row.addWidget(label)
            return icon_label, label

        # The current-condition segment is the visual anchor of the footer.
        self.health_icon = self._icon_label("check_circle", "#12B76A", 15)
        self.health_icon.setFixedSize(15, 15)
        row.addWidget(self.health_icon)
        self.condition_title = QLabel("尚未加载工况")
        self.condition_title.setObjectName("statusStrong")
        row.addWidget(self.condition_title)
        self.meta_row = QHBoxLayout()
        self.meta_row.setContentsMargins(0, 0, 0, 0)
        self.meta_row.setSpacing(6)
        row.addLayout(self.meta_row)

        self.pressure_icon = self._icon_label("pressure", "#3B82F6", 14)
        row.addWidget(self.pressure_icon)
        self.pressure_label = QLabel("压力 —")
        self.pressure_label.setObjectName("statusText")
        row.addWidget(self.pressure_label)

        # The mode has its own toolbar control, so the footer keeps the pill
        # without repeating the label between separators.
        self.safety_pill = QLabel("只读")
        self.safety_pill.setObjectName("statusSafetyPill")
        # A hidden pill must take no width, or it keeps a stale slot and
        # squeezes the condition label.
        self.safety_pill.setMaximumWidth(0)
        self.safety_pill.setVisible(False)
        row.addWidget(self.safety_pill)

        row.addStretch(1)

        # Right-hand statistics: one icon per item, no pill backgrounds,
        # separated by the same 1 px rule the left half uses.
        self.hold_icon, self.hold_label = stat(
            "clock", "#7A5AF8", "当前工况 —")
        row.addWidget(self._sep())
        self.experiment_icon, self.experiment_label = stat(
            "diagnostics", "#0E9384", "实验 0s · 平均 —")
        row.addWidget(self._sep())
        self.apply_icon, self.apply_label = stat(
            "save", "#B54708", "最近应用 —")
        row.addWidget(self._sep())
        self.skew_icon, self.skew_label = stat(
            "range", "#475467", "首尾差 —")
        row.addWidget(self._sep())
        self.poll_icon, self.poll_label = stat(
            "reload", "#1D4ED8", "轮询 1000 ms")
        # The memory chip is a status-bar item outside this strip, but its
        # separator follows the same rhythm and must vanish with the chip.
        self.memory_sep = self._sep()
        row.addWidget(self.memory_sep)
        # Footer texts change at runtime and the layout is often not
        # re-activated afterwards; re-fit until nothing is short.
        self._fit_signature = None
        self._fit_timer = QTimer(self)
        self._fit_timer.setInterval(300)
        self._fit_timer.timeout.connect(self._fit_labels)
        self._fit_timer.start()
        self._paint_daemon()

        # Compatibility labels retained for old diagnostics/tests, not shown.
        self.state_label = QLabel("未连接")
        self.state_label.setVisible(False)
        self.clock_label = QLabel("")
        self.clock_label.setVisible(False)

        # A styled QLabel fills its whole rect, so without explicit vertical
        # alignment every pill would stretch to the full bar height.
        for index in range(row.count()):
            item = row.itemAt(index)
            if item is not None:
                item.setAlignment(Qt.AlignVCenter)

        # The clock label is retained for compatibility only and is never
        # shown, so ticking it once and leaving the timer off costs nothing.
        self._tick()

    def set_meta_fields(self, fields: list[tuple[str, str]]) -> None:
        """One compact chip per source field, never a joined sentence."""
        while (item := self.meta_row.takeAt(0)) is not None:
            if (widget := item.widget()) is not None:
                widget.deleteLater()
        palette = (("#EAF2FF", "#175CD3"), ("#ECFDF3", "#067647"),
                   ("#F4F3FF", "#5925DC"), ("#FFF6ED", "#B54708"),
                   ("#FDF2FA", "#C11574"))
        for order, (label, value) in enumerate(fields):
            text = str(value)
            if label and label.lower() != "sheet":
                text = f"{label} {value}"
            chip = QLabel(text)
            background, foreground = palette[order % len(palette)]
            chip.setStyleSheet(
                f"background:{background}; color:{foreground};"
                " border-radius:6px; padding:2px 8px;"
                " font-size:10.5px; font-weight:600;"
            )
            self.meta_row.addWidget(chip)

    def set_daemon_state(self, state: str, tooltip: str) -> None:
        """One glyph for the daemon: green tick, amber pulse, red cross."""
        state = state if state in ("healthy", "degraded", "down",
                                   "local") else "local"
        if not tooltip:
            tooltip = {
                "healthy": "守护进程正常",
                "degraded": "守护进程正常，但有设备需要关注",
                "down": "守护进程不可达",
                "local": "界面直接管理串口",
            }[state]
        changed = state != self._daemon_state
        tooltip_changed = tooltip != self._daemon_tooltip
        self._daemon_state = state
        self._daemon_tooltip = tooltip
        # setToolTip() re-lays out the label and re-registers the tooltip, and
        # the poll path used to call this 5x/s with identical text.
        if tooltip_changed:
            self.health_icon.setToolTip(tooltip)
        if state == "degraded":
            if not self._daemon_timer.isActive():
                self._daemon_blink = False
                self._daemon_timer.start()
        else:
            self._daemon_timer.stop()
        # Repaint only on a real change: an unchanged state used to redraw the
        # glyph on every poll.  The degraded blink drives its own repaints.
        if changed:
            self._paint_daemon()

    def _blink_daemon(self) -> None:
        self._daemon_blink = not self._daemon_blink
        self._paint_daemon()

    def _paint_daemon(self) -> None:
        """Draw all four states on one 15 px canvas, not assembled icons.

        Keeping one circle keeps the optical size and centring identical;
        separate icon files drifted in weight and centring.  The result only
        depends on (state, blink), so it is rendered once per combination.
        """
        key = (self._daemon_state, bool(self._daemon_blink))
        cached = _DAEMON_PIXMAPS.get(key)
        if cached is not None:
            self.health_icon.setPixmap(cached)
            return
        size = 15
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        state = self._daemon_state
        if state == "local":
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#98A2B3"))
            painter.drawEllipse(QPointF(7.5, 7.5), 4.0, 4.0)
        else:
            colour = {"healthy": "#12B76A", "down": "#D92D20"}.get(
                state, "#F79009" if self._daemon_blink else "#D92D20"
            )
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(colour))
            painter.drawEllipse(QPointF(7.5, 7.5), 7.0, 7.0)
            if state == "healthy":
                painter.setPen(QPen(QColor("white"), 1.8, Qt.SolidLine,
                                    Qt.RoundCap, Qt.RoundJoin))
                painter.drawPolyline(QPolygonF([
                    QPointF(4.2, 7.8), QPointF(6.6, 10.2), QPointF(11.0, 5.0),
                ]))
            elif state == "down":
                painter.setPen(QPen(QColor("white"), 1.8, Qt.SolidLine,
                                    Qt.RoundCap))
                painter.drawLine(QPointF(4.8, 4.8), QPointF(10.2, 10.2))
                painter.drawLine(QPointF(10.2, 4.8), QPointF(4.8, 10.2))
        painter.end()
        _DAEMON_PIXMAPS[key] = pix
        self.health_icon.setPixmap(pix)

    @staticmethod
    def _icon_label(name: str, color: str, size: int) -> QLabel:
        label = QLabel()
        label.setPixmap(icon(name, color, size).pixmap(size, size))
        label.setFixedSize(size + 2, size + 2)
        label.setAlignment(Qt.AlignCenter)
        return label

    def _fit_labels(self) -> None:
        """Pin any footer label that is narrower than its own text.

        Runs from a 300 ms timer, and sizeHint() is a font-metrics call; the
        texts rarely change while the timer keeps firing, so pass over the
        labels first and do nothing when nothing was retyped."""
        signature = tuple((label.objectName(), label.text())
                          for label in self.findChildren(QLabel)
                          if label.isVisible() and label.text())
        if signature == self._fit_signature:
            return
        self._fit_signature = signature
        changed = False
        for label in self.findChildren(QLabel):
            if not label.isVisible() or not label.text():
                continue
            hint = label.sizeHint().width()
            # statusText width must track the current text: a stale minimum
            # from a longer value left a separator far from its neighbours.
            if label.objectName() == "statusText":
                if label.minimumWidth() != hint or label.maximumWidth() != hint:
                    label.setMinimumWidth(hint)
                    label.setMaximumWidth(hint)
                    changed = True
                continue
            if label.width() < hint:
                label.setMinimumWidth(hint)
                changed = True
        if changed:
            layout = self.layout()
            if layout is not None:
                layout.activate()
            self.update()

    @staticmethod
    def _sep() -> QFrame:
        line = QFrame()
        line.setObjectName("statusSep")
        line.setFixedSize(1, 20)
        return line

    def _tick(self) -> None:
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))

    def set_health(self, tone: str) -> None:
        if self._daemon_state != "local":
            return  # the tick belongs to the daemon while it is in charge
        if tone == self._health_tone:
            return  # called on every poll; the pixmap would be identical
        self._health_tone = tone
        # The glyph must follow the state: green-on-red read as "fine".
        color, glyph = {
            "ok": ("#12B76A", "check_circle"),
            "warn": ("#B54708", "warning"),
            "error": ("#F04438", "error"),
        }.get(tone, ("#98A2B3", "dot"))
        self.health_icon.setPixmap(icon(glyph, color, 15).pixmap(15, 15))

    def set_safety(self, read_only: bool) -> None:
        # A hidden QLabel keeps its stale geometry until the next layout pass,
        # so clear the width explicitly as well.
        self.safety_pill.setMaximumWidth(16777215 if read_only else 0)
        self.safety_pill.setVisible(read_only)
