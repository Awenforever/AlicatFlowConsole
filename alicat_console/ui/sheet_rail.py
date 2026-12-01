"""The mini-map rail beside the condition table."""
from __future__ import annotations

import weakref

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget


class SheetRail(QWidget):
    """Restrained round-cap mini-map: one short bar per sheet."""

    WIDTH = 12

    def __init__(self, window, parent=None):
        super().__init__(parent)
        # Weak on purpose: a strong reference made a window<->child cycle that
        # Python cannot collect (Qt owns the C++ side), so a closed window
        # stayed alive with all of its widgets.
        self._window_ref = weakref.ref(window)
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

    @property
    def window_ref(self):
        return self._window_ref()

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
