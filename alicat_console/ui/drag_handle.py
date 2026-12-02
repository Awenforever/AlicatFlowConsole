"""The six-dot drag grip shared by the board and the cards."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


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
