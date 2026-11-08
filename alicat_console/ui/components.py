"""Reusable shell components: section headers, pills and the status strip."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QEvent, QObject, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRegion
from PySide6.QtWidgets import (
    QAbstractScrollArea, QFrame, QHBoxLayout, QLabel, QScrollBar,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .icons import icon
from .theme import BADGE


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

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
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
        self.setFixedHeight(52)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 0, 16, 0)
        row.setSpacing(8)

        # The current-condition segment is the visual anchor of the footer.
        self.health_icon = self._icon_label("check_circle", "#12B76A", 15)
        row.addWidget(self.health_icon)
        row.addSpacing(7)
        self.condition_title = QLabel("尚未加载工况")
        self.condition_title.setObjectName("statusStrong")
        row.addWidget(self.condition_title)
        row.addSpacing(8)
        self.condition_meta = QLabel("")
        self.condition_meta.setObjectName("statusMixPill")
        self.condition_meta.setVisible(False)
        self.meta_row = QHBoxLayout()
        self.meta_row.setContentsMargins(0, 0, 0, 0)
        self.meta_row.setSpacing(6)
        row.addLayout(self.meta_row)

        self.pressure_icon = self._icon_label("pressure", "#3B82F6", 14)
        row.addWidget(self.pressure_icon)
        row.addSpacing(5)
        self.pressure_label = QLabel("压力 —")
        self.pressure_label.setObjectName("statusText")
        row.addWidget(self.pressure_label)
        row.addWidget(self._sep())

        self.mode_icon = self._icon_label("mode", "#8B5CF6", 14)
        row.addWidget(self.mode_icon)
        row.addSpacing(5)
        self.mode_label = QLabel("模式: 实际设备")
        self.mode_label.setObjectName("statusModePill")
        row.addWidget(self.mode_label)
        self.safety_pill = QLabel("只读")
        self.safety_pill.setObjectName("statusSafetyPill")
        self.safety_pill.setVisible(False)
        row.addWidget(self.safety_pill)
        row.addWidget(self._sep())

        self.device_icon = self._icon_label("device", "#0E9384", 14)
        row.addWidget(self.device_icon)
        row.addSpacing(5)
        self.conn_pill = QLabel("●")
        self.conn_pill.setStyleSheet("color:#98A2B3; font-size:9px;")
        self.conn_pill.setVisible(False)
        self.device_label = QLabel("在线设备 0/0")
        self.device_label.setObjectName("statusText")
        row.addWidget(self.device_label)
        row.addStretch(1)

        self.experiment_label = QLabel("实验 0s · 平均 —")
        self.experiment_label.setObjectName("statusText")
        row.addWidget(self.experiment_label)
        row.addWidget(self._sep())
        self.apply_label = QLabel("最近应用: —")
        self.apply_label.setObjectName("statusText")
        row.addWidget(self.apply_label)
        row.addWidget(self._sep())
        self.skew_label = QLabel("首尾差: —")
        self.skew_label.setObjectName("statusText")
        row.addWidget(self.skew_label)
        row.addWidget(self._sep())
        self.poll_label = QLabel("轮询 1000 ms")
        self.poll_label.setObjectName("statusText")
        row.addWidget(self.poll_label)

        # Compatibility labels retained for old diagnostics/tests, not shown.
        self.state_label = QLabel("未连接")
        self.state_label.setVisible(False)
        self.clock_label = QLabel("")
        self.clock_label.setVisible(False)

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

    @staticmethod
    def _icon_label(name: str, color: str, size: int) -> QLabel:
        label = QLabel()
        label.setPixmap(icon(name, color, size).pixmap(size, size))
        label.setFixedSize(size + 2, size + 2)
        label.setAlignment(Qt.AlignCenter)
        return label

    @staticmethod
    def _sep() -> QFrame:
        line = QFrame()
        line.setObjectName("statusSep")
        line.setFixedSize(1, 20)
        return line

    def _tick(self) -> None:
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))

    def set_health(self, tone: str) -> None:
        color = {"ok": "#12B76A", "warn": "#D97706",
                 "error": "#F04438"}.get(tone, "#98A2B3")
        self.health_icon.setPixmap(icon("check_circle", color, 15).pixmap(15, 15))

    def set_state_style(self, style: str) -> None:
        self.state_label.setStyleSheet(style)

    def set_safety(self, read_only: bool) -> None:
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
