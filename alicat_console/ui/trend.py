"""Two ultra-compact trend lines inside a device card: flow and temperature."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class TrendStrip(QWidget):
    """No axes, labels or numbers; only the shape of the recent window."""

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.color = color
        self.flow: list[float | None] = []
        self.temperature: list[float | None] = []
        self.setMinimumHeight(24)
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip("近 5 分钟流量趋势（设备色）与温度趋势（灰蓝）")

    def set_series(self, flow: list[float | None], temperature: list[float | None]) -> None:
        self.flow = flow[-300:]
        self.temperature = temperature[-300:]
        self.update()

    @staticmethod
    def _scaled(values: list[float | None], top: float, height: float) -> list[QPointF | None]:
        nums = [v for v in values if v is not None]
        if not nums:
            return [None] * len(values)
        low, high = min(nums), max(nums)
        pad = max((high - low) * 0.12, 1e-6 if high == low else 0.0)
        low -= pad
        high += pad
        if high <= low:
            high = low + 1.0
        points: list[QPointF | None] = []
        n = max(1, len(values) - 1)
        for i, value in enumerate(values):
            if value is None:
                points.append(None)
                continue
            x = i / n
            y = top + height - (value - low) / (high - low) * height
            points.append(QPointF(x, y))
        return points

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = max(1, self.width())
        h = max(1, self.height())
        top_h = h * 0.58
        gap = 2.0
        temp_top = top_h + gap
        temp_h = max(1.0, h - temp_top)

        flow_points = self._scaled(self.flow, 1.0, top_h - 2.0)
        temp_points = self._scaled(self.temperature, temp_top + 1.0, temp_h - 2.0)
        if not flow_points and not temp_points:
            painter.end()
            return
        # Stretch the normalized x coordinates to the widget width.
        for p in flow_points:
            if p is not None:
                p.setX(p.x() * (w - 2) + 1)
        for p in temp_points:
            if p is not None:
                p.setX(p.x() * (w - 2) + 1)

        self._draw_series(painter, flow_points, self.color, 1.3, 2.2)
        self._draw_series(painter, temp_points, "#8A9AAD", 1.0, 1.8)
        painter.end()

    @staticmethod
    def _draw_series(painter: QPainter, points: list[QPointF | None],
                     color: str, width: float, dot: float) -> None:
        path = QPainterPath()
        started = False
        for point in points:
            if point is None:
                started = False
                continue
            if not started:
                path.moveTo(point)
                started = True
            else:
                path.lineTo(point)
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        # Small endpoint only; no axes or values.
        tail = next((p for p in reversed(points) if p is not None), None)
        if tail is not None:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(tail, dot, dot)
