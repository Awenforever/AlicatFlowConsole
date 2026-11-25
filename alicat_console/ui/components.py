"""Reusable shell components: section headers, pills and the status strip."""
from __future__ import annotations

import logging
import time
from datetime import datetime

from PySide6.QtCore import (
    Property, QEvent, QObject, QPropertyAnimation, QRect, QRectF,
    QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import (QColor, QCursor, QPainter, QPainterPath, QPalette,
                           QRegion)
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractScrollArea, QApplication, QFrame,
    QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QHBoxLayout,
    QHeaderView, QLabel, QScrollBar, QSizePolicy, QVBoxLayout, QWidget,
)

from .icons import icon
from .theme import BADGE

logger = logging.getLogger(__name__)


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

    def fullText(self) -> str:
        return self._full

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._full, Qt.ElideRight, max(0, self.width())
        )
        super().setText(shown)


    def minimumSizeHint(self):  # noqa: N802 - Qt API
        """An elided label may shrink to nothing.

        Without this a plain QLabel keeps its text width as a hard
        minimum, so the row squeezed whatever sat beside it - the
        temperature reading - instead of eliding the long identity it
        was there to compress.
        """
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint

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
        # A second timer so a newly shown toast can cancel the pending hide
        # of the previous one; a bare singleShot() could not be stopped and
        # killed the replacement about 170 ms after it appeared.
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, tone: str = "ok", hold_ms: int = 1800) -> None:
        color = {"ok": "#4ADE80", "warn": "#FBBF24", "error": "#FCA5A5"}.get(
            tone, "#4ADE80"
        )
        self.icon_label.setPixmap(
            icon("check_circle" if tone == "ok" else "warning", color, 14)
            .pixmap(14, 14)
        )
        self.label.setText(text)
        self.adjustSize()
        self._reposition()
        self.raise_()
        self._hide.stop()
        self.show()
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hold.start(hold_ms)

    def _fade_out(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()
        self._hide.start(170)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        margin = 22
        bottom_offset = getattr(parent, "TOAST_BOTTOM_OFFSET", 68)
        x = max(margin, (parent.width() - self.width()) // 2)
        y = max(margin, parent.height() - self.height() - bottom_offset)
        self.move(x, y)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reposition()


class TooltipPopup(QWidget):
    """Flat, rounded, delayed tooltip that never steals the pointer."""

    MAX_WIDTH = 380

    def __init__(self):
        # A tool window, never re-parented: parenting it to the main window
        # turned it into an alien widget that Qt stopped compositing, which is
        # why every hint vanished.  Transient-for is handled by the platform.
        # A child of the window under the pointer, not a top-level window: a
        # tool window gets an OS frame (that is where the hard shadow came
        # from) and can also be decorated into a stray titled box.
        super().__init__(None)
        # Never let the platform decorate it: as a plain top-level window a
        # stray show() produced a tiny titled box for one frame.
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        # Paint the background ourselves and pin the palette: a popup that
        # loses its stylesheet on a re-parent turns into a black rectangle,
        # which is exactly how an unreadable hint appeared on the rig.
        self.setAttribute(Qt.WA_StyledBackground, True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#FFFFFF"))
        palette.setColor(QPalette.Base, QColor("#FFFFFF"))
        palette.setColor(QPalette.WindowText, QColor("#344054"))
        palette.setColor(QPalette.Text, QColor("#344054"))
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
        # No drop shadow at all: the operator asked for a flat card, and a
        # shadow reads as a smudged border on this UI.
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(110)

    def show_text(self, text: str, global_pos) -> None:
        same = (self.isVisible() and self.label.text() == text)
        anchor = QApplication.widgetAt(global_pos)
        modal = QApplication.activeModalWidget()
        owner = modal or (anchor.window() if anchor is not None else None)
        if owner is None:
            owner = QApplication.activeWindow()
        if owner is None:
            # Never drop a hint silently: fall back to the last active
            # window so the operator still sees it.
            owner = QApplication.activeWindow()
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
        x = local.x() + 14
        y = local.y() + 18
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
        """Size the card from the current text only.

        A word-wrapped QLabel keeps its old size when the next tooltip is
        shorter, so the box is measured explicitly every time.
        """
        metrics = self.label.fontMetrics()
        content_max = self.MAX_WIDTH - 44
        # Measure the widest LINE, not the whole string: horizontalAdvance on
        # multi-line text measures every character until the newline is
        # ignored ... which is how a two-line hint was sized to 380 px.
        lines = text.splitlines() or [text]
        single = max(metrics.horizontalAdvance(line) for line in lines) + 2
        # No artificial floor: "30kPa" must produce a narrow box, not inherit
        # the width of the longest earlier tooltip.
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
        # The platform can hide the popup without telling the controller;
        # dropping the pending text keeps the next show honest.
        super().hideEvent(event)
        owner = getattr(self, "owner", None)
        if owner is not None:
            owner.forget_pending()


class NativeToolTipBlocker(QObject):
    """Stop Qt from ever drawing its own tooltip.

    The platform tooltip ignores the stylesheet under a dark system theme and
    comes out as a black box over the reading.  Every hint goes through the
    flat popup instead.
    """

    def __init__(self, app):
        super().__init__(app)
        self._controller = getattr(app, "_flat_tooltip_controller", None)
        self._seen = 0
        app.installEventFilter(self)
        logger.info("提示通道自检：原生提示拦截器已安装")

    def eventFilter(self, obj, event):
        if event.type() != QEvent.ToolTip:
            return False
        # Swallow the platform tooltip and answer with the flat popup, so
        # no hint can ever be drawn by the system theme.
        self._seen += 1
        app = QApplication.instance()
        controller = getattr(app, "_flat_tooltip_controller", None)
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
            if index.isValid():
                text = index.data(Qt.ToolTipRole)
                if text:
                    return str(text)
        if isinstance(widget, QHeaderView):
            section = widget.logicalIndexAt(widget.mapFromGlobal(global_pos))
            if section >= 0 and widget.model() is not None:
                text = widget.model().headerData(section, Qt.Horizontal,
                                                 Qt.ToolTipRole)
                if text:
                    return str(text)
        # Walk up until a tooltip is found: the cursor is usually over an
        # inner label, while the hint is set on the button that owns it.
        node = widget
        while node is not None:
            text = node.toolTip()
            if text:
                return text
            node = node.parentWidget()
        return ""

    def suspend(self) -> None:
        """Hold tooltips off briefly while the board is rebuilt.

        A time box, not a counter: a rebuild that returns early would
        otherwise leave the hold on forever and silently kill every hint.
        """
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

    def _cancel(self) -> None:
        self.timer.stop()
        self._pending_text = ""
        self._pending_pos = None
        self._pending_anchor = None
        self.popup.hide_now()

    def _show_pending(self) -> None:
        if self._suspended:
            return
        if not self._pending_text or self._pending_pos is None:
            return
        anchor = self._pending_anchor
        if anchor is not None and not TooltipController._alive_visible(anchor):
            # The widget was destroyed or hidden while waiting; showing the
            # popup at stale coordinates is exactly what looked like a stray
            # window flashing over the board.
            self.forget_pending()
            return
        try:
            self.popup.show_text(self._pending_text, self._pending_pos)
        except RuntimeError:
            # The window the popup was parented to has been destroyed with it;
            # rebuild rather than touching a dead C++ object.
            self.popup = TooltipPopup()
            self.popup.owner = self
            self.popup.show_text(self._pending_text, self._pending_pos)

    def eventFilter(self, obj, event):
        etype = event.type()
        if etype == QEvent.ToolTip:
            # Qt delivers this only after its own hover delay, so show at once
            # rather than waiting our timer out on top of it.  This is what
            # makes the hint appear reliably on every button again.
            widget = event.widget() if hasattr(event, "widget") else None
            text = self._text_at(event.globalPos(), widget)
            if text and not self._suspended:
                self._pending_text = text
                self._pending_pos = event.globalPos()
                self.timer.stop()
                self._show_pending()
            return True
        if etype in (QEvent.Enter, QEvent.HoverEnter):
            # Enter fires whenever the layout changes under a stationary
            # pointer (an alert appearing is enough).  Cancelling here was the
            # remaining "flash": the popup vanished because a widget moved,
            # not because the operator left it.
            if not self.popup.isVisible():
                self._schedule(QCursor.pos())
        elif etype == QEvent.MouseMove:
            pos = QCursor.pos()
            if self.popup.isVisible():
                text = self._text_at(pos)
                if text and text != self._pending_text:
                    self._cancel()
                    self._schedule(pos)
                return False
            self._schedule(pos)
        elif etype == QEvent.Leave:
            position = QCursor.pos()
            if self._text_at(position):
                self._schedule(position)
            else:
                self._cancel()
        elif etype in (QEvent.MouseButtonPress, QEvent.Wheel,
                       QEvent.KeyPress, QEvent.WindowDeactivate):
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
        color = QColor("#94A3B8" if self.underMouse() else "#CBD5E1")
        painter.setBrush(color)
        span = self.maximum() - self.minimum() + self.pageStep()
        if span <= 0:
            return
        if self.orientation() == Qt.Vertical:
            width = self.width()
            length = self.height()
            handle = self.height() * self.pageStep() / span
            handle = length if self.maximum() == self.minimum() else max(24.0, handle)
            travel = max(0.0, length - handle)
            offset = 0.0
            if self.maximum() > self.minimum():
                offset = travel * (self.value() - self.minimum()) / (
                    self.maximum() - self.minimum()
                )
            painter.drawRoundedRect(
                QRectF(1, offset, width - 2, handle),
                (width - 2) / 2, (width - 2) / 2,
            )
        else:
            width = self.width()
            height = self.height()
            handle = self.width() * self.pageStep() / span
            handle = width if self.maximum() == self.minimum() else max(24.0, handle)
            travel = max(0.0, width - handle)
            offset = 0.0
            if self.maximum() > self.minimum():
                offset = travel * (self.value() - self.minimum()) / (
                    self.maximum() - self.minimum()
                )
            painter.drawRoundedRect(
                QRectF(offset, 1, handle, height - 2),
                (height - 2) / 2, (height - 2) / 2,
            )


def use_rounded_scrollbars(area) -> None:
    """Replace both scrollbars on a scroll area with pill-handle versions."""
    if not isinstance(area, QAbstractScrollArea):
        return
    vertical = RoundedScrollBar(Qt.Vertical, area)
    vertical.setFixedWidth(8)
    horizontal = RoundedScrollBar(Qt.Horizontal, area)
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

    def set_hole(self, hole: QRect) -> None:
        self._hole = QRect(hole)
        self.setGeometry(self.parentWidget().rect())
        path = QPainterPath()
        path.addRoundedRect(
            QRectF(hole), float(self._radius), float(self._radius)
        )
        rounded = QRegion(path.toFillPolygon().toPolygon())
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
        path = QPainterPath()
        path.addRoundedRect(
            QRectF(self._hole).adjusted(-2, -2, 2, 2),
            float(self._radius + 2), float(self._radius + 2)
        )
        painter.setPen(QColor(143, 180, 255, 220))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ShiftWheelFilter(QObject):
    """Use Shift+wheel for horizontal scrolling on a table viewport."""

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Wheel and event.modifiers() & Qt.ShiftModifier:
            table = obj.parent()
            bar = getattr(table, "horizontalScrollBar", lambda: None)()
            if bar is not None:
                delta = event.angleDelta().y() or event.angleDelta().x()
                bar.setValue(bar.value() - delta // 2)
                event.accept()
                return True
        return super().eventFilter(obj, event)


def pill(text: str, tone: str = "muted") -> QLabel:
    label = QLabel(text)
    label.setObjectName("statusPill")
    label.setStyleSheet(_pill_style(tone))
    label.setAlignment(Qt.AlignCenter)
    return label


def _pill_style(tone: str) -> str:
    bg, fg = BADGE.get(tone, BADGE["muted"])
    return (
        f"QLabel#statusPill {{ background:{bg}; color:{fg};"
        " border-radius:8px; padding:2px 7px; font-size:9.5px;"
        " font-weight:600; }"
    )


def set_pill(label: QLabel, text: str, tone: str = "muted") -> None:
    label.setText(text)
    label.setStyleSheet(_pill_style(tone))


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
        self.title = QLabel(title)
        self.title.setObjectName("sectionTitle")
        text_col.addWidget(self.title)
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("sectionSub")
        self.subtitle.setVisible(bool(subtitle))
        text_col.addWidget(self.subtitle)
        row.addLayout(text_col)
        row.addStretch(1)
        self.trailing = QHBoxLayout()
        self.trailing.setContentsMargins(0, 0, 0, 0)
        self.trailing.setSpacing(6)
        row.addLayout(self.trailing)


class StatusStrip(QFrame):
    """Segmented instrument footer modelled on the reference console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusStrip")
        # QStatusBar adds a 3 px frame margin, so the strip must be the bar
        # minus those margins or its text axis drifts against the docked
        # memory chip.  38 - 2*3 = 32.
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        row = QHBoxLayout(self)
        # No right margin: the last item is the separator that introduces
        # the memory chip, so the strip ends flush at 8 px after 轮询.
        row.setContentsMargins(18, 0, 0, 0)
        row.setSpacing(8)

        # The left-most tick IS the daemon state: no second glyph, no words.
        # The tooltip carries the detail, because the footer is already dense.
        self._daemon_state = "local"
        self._daemon_blink = False
        from PySide6.QtCore import QTimer as _QTimer

        self._daemon_timer = _QTimer(self)
        self._daemon_timer.setInterval(650)
        self._daemon_timer.timeout.connect(self._blink_daemon)

        # The current-condition segment is the visual anchor of the footer.
        self.health_icon = self._icon_label("check_circle", "#12B76A", 15)
        row.addWidget(self.health_icon)
        self.condition_title = QLabel("尚未加载工况")
        self.condition_title.setObjectName("statusStrong")
        row.addWidget(self.condition_title)
        self.condition_meta = QLabel("")
        self.condition_meta.setObjectName("statusMixPill")
        self.condition_meta.setVisible(False)
        self.meta_row = QHBoxLayout()
        self.meta_row.setContentsMargins(0, 0, 0, 0)
        self.meta_row.setSpacing(6)
        row.addLayout(self.meta_row)

        self.pressure_icon = self._icon_label("pressure", "#3B82F6", 14)
        row.addWidget(self.pressure_icon)
        self.pressure_label = QLabel("压力 —")
        self.pressure_label.setObjectName("statusText")
        row.addWidget(self.pressure_label)

        # The mode has its own toolbar control and a safety pill; repeating
        # "模式: …" in the footer only added noise between the separators.
        self.mode_icon = self._icon_label("mode", "#8B5CF6", 14)
        self.mode_label = QLabel("模式: 实际设备")
        self.mode_label.setObjectName("statusModePill")
        self.safety_pill = QLabel("只读")
        self.safety_pill.setObjectName("statusSafetyPill")
        # Give the hidden pill no width: it kept a stale 640 px slot and
        # squeezed the condition label below its own text width.
        self.safety_pill.setMaximumWidth(0)
        self.safety_pill.setVisible(False)
        row.addWidget(self.safety_pill)

        # The device count belongs to the device panel header, not here:
        # repeating it in the footer only widened the strip.
        row.addStretch(1)

        # Right-hand statistics: no pill backgrounds, one icon per item with
        # its own colour, separated by the same rule the left half uses.
        self.hold_icon = self._icon_label("clock", "#7A5AF8", 13)
        self.hold_label = QLabel("当前工况 —")
        self.hold_label.setObjectName("statusText")
        row.addWidget(self.hold_icon)
        row.addWidget(self.hold_label)
        row.addWidget(self._sep())
        self.experiment_icon = self._icon_label("diagnostics", "#0E9384", 13)
        self.experiment_label = QLabel("实验 0s · 平均 —")
        self.experiment_label.setObjectName("statusText")
        row.addWidget(self.experiment_icon)
        row.addWidget(self.experiment_label)
        row.addWidget(self._sep())
        self.apply_icon = self._icon_label("save", "#B54708", 13)
        self.apply_label = QLabel("最近应用 —")
        self.apply_label.setObjectName("statusText")
        row.addWidget(self.apply_icon)
        row.addWidget(self.apply_label)
        row.addWidget(self._sep())
        self.skew_icon = self._icon_label("range", "#475467", 13)
        self.skew_label = QLabel("首尾差 —")
        self.skew_label.setObjectName("statusText")
        row.addWidget(self.skew_icon)
        row.addWidget(self.skew_label)
        row.addWidget(self._sep())
        self.poll_icon = self._icon_label("reload", "#1D4ED8", 13)
        self.poll_label = QLabel("轮询 1000 ms")
        self.poll_label.setObjectName("statusText")
        row.addWidget(self.poll_icon)
        row.addWidget(self.poll_label)
        # The memory chip lives outside this strip (it is a status-bar item),
        # but its separator belongs to the same rhythm as every other one.
        # The memory chip lives outside this strip, so its separator may only
        # exist while that chip does; a dangling rule is what the operator saw.
        self.memory_sep = self._sep()
        row.addWidget(self.memory_sep)
        # Footer texts change at runtime and the strip layout is often not
        # re-activated afterwards, leaving a label narrower than its own text
        # ("当前工况 #1/3" instead of "#1/318").  Re-fit until nothing is short.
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

        # A styled QLabel fills its whole widget rect with its background, so
        # without an explicit vertical alignment every pill stretched to the
        # full 52 px bar and turned into a tall slab.  Centring every item makes
        # each pill take its natural height and puts all of them (and anything
        # the status bar docks next to it) on one common text axis.
        for index in range(row.count()):
            item = row.itemAt(index)
            if item is not None:
                item.setAlignment(Qt.AlignVCenter)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def set_meta_fields(self, fields: list[tuple[str, str]]) -> None:
        """One compact chip per source field, never a joined sentence."""
        while self.meta_row.count():
            item = self.meta_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        palette = (
            ("#EAF2FF", "#175CD3"),
            ("#ECFDF3", "#067647"),
            ("#F4F3FF", "#5925DC"),
            ("#FFF6ED", "#B54708"),
            ("#FDF2FA", "#C11574"),
        )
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
        """Reuse the leading tick: green check, red cross, blinking dot."""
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
        self._daemon_state = state
        self.health_icon.setToolTip(tooltip)
        if state == "degraded":
            if not self._daemon_timer.isActive():
                self._daemon_blink = False
                self._daemon_timer.start()
        else:
            self._daemon_timer.stop()
        if changed or state != "degraded":
            self._paint_daemon()

    def _blink_daemon(self) -> None:
        self._daemon_blink = not self._daemon_blink
        self._paint_daemon()

    def _paint_daemon(self) -> None:
        """One 15x15 canvas for all four states, drawn not assembled.

        The three live states share the same circle: green with a tick, red
        with a cross, amber/red without a glyph and blinking.  Drawing them
        here keeps the optical size identical; three separate icon files
        drifted in weight and centring.
        """
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

        size = 15
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        state = getattr(self, "_daemon_state", "local")
        if state == "local":
            colour = QColor("#98A2B3")
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(7.5, 7.5), 4.0, 4.0)
        else:
            if state == "healthy":
                colour = QColor("#12B76A")
            elif state == "down":
                colour = QColor("#D92D20")
            else:
                colour = QColor("#F79009" if self._daemon_blink else "#D92D20")
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(7.5, 7.5), 7.0, 7.0)
            if state == "healthy":
                pen = QPen(QColor("white"), 1.8, Qt.SolidLine, Qt.RoundCap,
                           Qt.RoundJoin)
                painter.setPen(pen)
                from PySide6.QtGui import QPolygonF

                painter.drawPolyline(QPolygonF(
                    [QPointF(4.2, 7.8), QPointF(6.6, 10.2),
                     QPointF(11.0, 5.0)]))
            elif state == "down":
                pen = QPen(QColor("white"), 1.8, Qt.SolidLine, Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(QPointF(4.8, 4.8), QPointF(10.2, 10.2))
                painter.drawLine(QPointF(10.2, 4.8), QPointF(4.8, 10.2))
        painter.end()
        self.health_icon.setPixmap(pix)
        self.health_icon.setFixedSize(size, size)

    @staticmethod
    def _icon_label(name: str, color: str, size: int) -> QLabel:
        label = QLabel()
        label.setPixmap(icon(name, color, size).pixmap(size, size))
        label.setFixedSize(size + 2, size + 2)
        label.setAlignment(Qt.AlignCenter)
        return label

    def _fit_labels(self) -> None:
        """Pin any footer label that is narrower than its own text."""
        changed = False
        for label in self.findChildren(QLabel):
            if not label.isVisible() or not label.text():
                continue
            hint = label.sizeHint().width()
            # statusText labels are the right-hand statistics.  Their width
            # must track the current text: a stale minimum from a longer
            # value used to leave one separator far away from its neighbours.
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
        if getattr(self, "_daemon_state", "local") != "local":
            return  # the tick belongs to the daemon while it is in charge
        # The glyph has to follow the state: a green-on-red check said "fine"
        # even while the console was reporting an error.
        color, glyph = {
            "ok": ("#12B76A", "check_circle"),
            "warn": ("#B54708", "warning"),
            "error": ("#F04438", "error"),
        }.get(tone, ("#98A2B3", "dot"))
        self.health_icon.setPixmap(icon(glyph, color, 15).pixmap(15, 15))

    def set_state_style(self, style: str) -> None:
        self.state_label.setStyleSheet(style)

    def set_safety(self, read_only: bool) -> None:
        # A hidden QLabel keeps its stale geometry until the next layout
        # pass and kept a 640 px slot, squeezing every other footer label
        # (which is why the condition text was clipped).
        self.safety_pill.setMaximumWidth(16777215 if read_only else 0)
        self.safety_pill.setVisible(read_only)


class ContextStrip(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("contextStrip")
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(9)
        self.condition = QLabel("当前工况 —")
        self.condition.setObjectName("contextValue")
        self.pressure = QLabel("压力 —")
        self.pressure.setObjectName("contextValue")
        self.mixture = QLabel("配比 —")
        self.mixture.setObjectName("contextValue")
        self.stability = QLabel("")
        row.addWidget(self.condition)
        row.addStretch(1)
        row.addWidget(self.pressure)
        row.addWidget(self.mixture)
        row.addWidget(self.stability)
