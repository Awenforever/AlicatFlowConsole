"""Full-width live flow monitor using one lane per device.

Different MFCs have very different full scales.  A single absolute y-axis makes
small deviations invisible, so each device gets its own compact lane with a
local SCCM range.  X (time) is shared; setpoint bands, traces, endpoints and
current-condition averages preserve the device identity colour.  Red is used
only for alarm rings.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import dim_color


@dataclass
class MonitorDevice:
    device_id: str
    label: str
    gas: str
    unit_id: str
    unit: str
    color: str
    full_scale: float


class FlowMonitor(QWidget):
    """Low-cost live lane chart; no external plotting dependency."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.devices: list[MonitorDevice] = []
        self.history: dict[str, Deque[tuple[float, float | None, float | None]]] = {}
        self.tolerance_pct = 2.0
        self.x_span = 300.0
        self.lane_zoom = 1.0
        self.condition_start: float | None = None
        self.condition_label = ""
        self._plot = QRectF()
        self._drag: str | None = None
        self._drag_start = QPoint()
        self._drag_span = 0.0
        self._drag_zoom = 1.0
        self.setMouseTracking(True)
        self.setMinimumHeight(188)
        self.setMaximumHeight(240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def sizeHint(self) -> QSize:
        return QSize(900, 200)

    def set_devices(self, devices: list[MonitorDevice]) -> None:
        old = {d.device_id: d for d in self.devices}
        merged: list[MonitorDevice] = []
        for device in devices:
            if device.device_id in old:
                device = MonitorDevice(
                    device.device_id, device.label, device.gas, device.unit_id,
                    device.unit, old[device.device_id].color, device.full_scale,
                )
            else:
                self.history.setdefault(device.device_id, deque())
            merged.append(device)
        self.devices = merged
        self.update()

    def clear(self) -> None:
        self.history.clear()
        for device in self.devices:
            self.history[device.device_id] = deque()
        self.condition_start = None
        self.condition_label = ""
        self.x_span = 300.0
        self.lane_zoom = 1.0
        self.update()

    def begin_condition(self, label: str, when: float | None = None) -> None:
        self.condition_start = when if when is not None else time.monotonic()
        self.condition_label = label
        self.update()

    def set_tolerance(self, pct: float) -> None:
        self.tolerance_pct = max(0.1, pct)
        self.update()

    def add_snapshots(self, snapshots, now: float | None = None) -> None:
        now = now if now is not None else time.monotonic()
        by_id = {s.device_id: s for s in snapshots}
        for device in self.devices:
            snap = by_id.get(device.device_id)
            actual = snap.mass_flow if snap and snap.online else None
            setpoint = snap.setpoint if snap else None
            self.history.setdefault(device.device_id, deque()).append(
                (now, actual, setpoint)
            )
        cutoff = now - 7200.0
        for points in self.history.values():
            while points and points[0][0] < cutoff:
                points.popleft()
        self.setToolTip(self._tooltip_text())
        self.update()

    def _latest_setpoint(self, device_id: str) -> float | None:
        for _ts, _actual, setpoint in reversed(self.history.get(device_id, ())):
            if setpoint is not None:
                return setpoint
        return None

    def _current_end(self) -> float:
        latest = 0.0
        for points in self.history.values():
            if points:
                latest = max(latest, points[-1][0])
        return latest or time.monotonic()

    def _band(self, device: MonitorDevice) -> tuple[float, float] | None:
        setpoint = self._latest_setpoint(device.device_id)
        if setpoint is None:
            return None
        tol = abs(setpoint) * self.tolerance_pct / 100.0
        if abs(setpoint) < 1e-12:
            tol = device.full_scale * self.tolerance_pct / 100.0
        return setpoint - tol, setpoint + tol

    def _lane_range(self, device: MonitorDevice, begin: float, end: float) -> tuple[float, float]:
        setpoint = self._latest_setpoint(device.device_id)
        if setpoint is None:
            setpoint = 0.0
        band = self._band(device)
        tol = max(abs(band[1] - band[0]) / 2.0, device.full_scale * 0.001, 0.05) if band else max(device.full_scale * 0.005, 0.1)
        deviations = [
            abs(actual - point_setpoint)
            for ts, actual, point_setpoint in self.history.get(device.device_id, ())
            if begin <= ts <= end and actual is not None and point_setpoint is not None
        ]
        max_dev = max(deviations) if deviations else 0.0
        half = max(tol * 2.6, max_dev * 1.35, device.full_scale * 0.0025, 0.08)
        half *= self.lane_zoom
        return setpoint - half, setpoint + half

    def _avg(self, device: MonitorDevice) -> float | None:
        if self.condition_start is None:
            return None
        values = [
            actual for ts, actual, _sp in self.history.get(device.device_id, ())
            if ts >= self.condition_start and actual is not None
        ]
        return sum(values) / len(values) if values else None

    def _map_x(self, ts: float, begin: float, end: float, plot: QRectF) -> float:
        if end <= begin:
            return plot.left()
        return plot.left() + (ts - begin) / (end - begin) * plot.width()

    @staticmethod
    def _map_y(value: float, low: float, high: float, top: float, bottom: float) -> float:
        if high <= low:
            return bottom
        return bottom - (value - low) / (high - low) * (bottom - top)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        plot = QRectF(88, 16, max(100, w - 108), max(80, h - 48))
        self._plot = plot

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 150))
        painter.drawRoundedRect(QRectF(0, 0, w, h), 10, 10)

        font = QFont(self.font())
        font.setPointSizeF(7.2)
        painter.setFont(font)
        painter.setPen(QColor("#98A2B3"))
        painter.drawText(
            QRectF(10, 1, w - 20, 15), Qt.AlignRight | Qt.AlignVCenter,
            f"x {self.x_span:.0f}s   ·   分道 SCCM   ·   拖动右侧缩放",
        )

        end = self._current_end()
        begin = end - self.x_span

        painter.setPen(QPen(QColor(228, 231, 236, 170), 1))
        for i in range(5):
            x = plot.left() + i * plot.width() / 4
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))

        devices = self.devices
        if not devices:
            painter.setPen(QColor("#98A2B3"))
            painter.drawText(plot, Qt.AlignCenter, "尚无设备")
            painter.end()
            return

        lane_h = plot.height() / len(devices)
        for index, device in enumerate(devices):
            lane_top = plot.top() + index * lane_h
            lane_bottom = lane_top + lane_h
            low, high = self._lane_range(device, begin, end)
            if index % 2 == 0:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(248, 250, 252, 110))
                painter.drawRect(QRectF(plot.left(), lane_top, plot.width(), lane_h))
            painter.setPen(QPen(QColor(234, 236, 240, 180), 1))
            painter.drawLine(QPointF(plot.left(), lane_bottom),
                             QPointF(plot.right(), lane_bottom))

            # Setpoint ± tolerance band.
            band = self._band(device)
            if band:
                cy1 = self._map_y(band[0], low, high, lane_top, lane_bottom)
                cy2 = self._map_y(band[1], low, high, lane_top, lane_bottom)
                top, bottom = min(cy1, cy2), max(cy1, cy2)
                fill = QColor(device.color)
                fill.setAlpha(52)
                painter.setPen(Qt.NoPen)
                painter.setBrush(fill)
                height = max(3.0, bottom - top)
                band_top = max(lane_top, min(lane_bottom - height, (top + bottom) / 2 - height / 2))
                painter.drawRect(QRectF(plot.left(), band_top, plot.width(), height))
                line = QColor(device.color)
                line.setAlpha(110)
                painter.setPen(QPen(line, 0.8))
                painter.drawLine(QPointF(plot.left(), top), QPointF(plot.right(), top))
                painter.drawLine(QPointF(plot.left(), bottom), QPointF(plot.right(), bottom))
                setpoint = self._latest_setpoint(device.device_id)
                if setpoint is not None:
                    sy = self._map_y(setpoint, low, high, lane_top, lane_bottom)
                    painter.setPen(QPen(QColor(149, 160, 174, 130), 0.8, Qt.DashLine))
                    painter.drawLine(QPointF(plot.left(), sy), QPointF(plot.right(), sy))

            points = [
                (ts, actual) for ts, actual, _sp in self.history.get(device.device_id, ())
                if begin <= ts <= end and actual is not None
            ]
            if points:
                painter.setPen(QPen(QColor(device.color), 1.6))
                painter.setBrush(Qt.NoBrush)
                painter.drawPolyline(QPolygonF([
                    QPointF(self._map_x(ts, begin, end, plot),
                            self._map_y(actual, low, high, lane_top, lane_bottom))
                    for ts, actual in points
                ]))
                last_ts, last_actual = points[-1]
                ex = self._map_x(last_ts, begin, end, plot)
                ey = self._map_y(last_actual, low, high, lane_top, lane_bottom)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(device.color))
                painter.drawEllipse(QPointF(ex, ey), 3.6, 3.6)
                setpoint = self._latest_setpoint(device.device_id)
                if setpoint is not None and abs(setpoint) > 1e-12:
                    alarm = (abs(last_actual - setpoint) / abs(setpoint) * 100.0
                             > max(8.0, self.tolerance_pct * 2))
                elif device.full_scale > 0:
                    alarm = (abs(last_actual) / device.full_scale * 100.0
                             > max(8.0, self.tolerance_pct * 2))
                else:
                    alarm = False
                if alarm:
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(QColor("#C0322F"), 1.3))
                    painter.drawEllipse(QPointF(ex, ey), 5.8, 5.8)

            avg = self._avg(device)
            if avg is not None:
                band = self._band(device)
                inside = band is not None and band[0] <= avg <= band[1]
                color = device.color if inside else dim_color(device.color)
                painter.setPen(QPen(QColor(color), 1.1, Qt.DashLine))
                painter.setBrush(Qt.NoBrush)
                ay = self._map_y(avg, low, high, lane_top, lane_bottom)
                painter.drawLine(QPointF(plot.left(), ay), QPointF(plot.right(), ay))

            # Lane label left: identity + local SCCM window.
            painter.setFont(font)
            painter.setPen(QColor("#475467"))
            label = f"{device.gas or device.device_id}·{device.unit_id}"
            painter.drawText(QRectF(4, lane_top + 2, 80, 11),
                             Qt.AlignLeft | Qt.AlignVCenter, label)
            painter.setPen(QColor("#98A2B3"))
            painter.drawText(
                QRectF(4, lane_top + 13, 80, 11), Qt.AlignLeft | Qt.AlignVCenter,
                f"{low:.1f}–{high:.1f}",
            )

        # Shared x axis.
        painter.setFont(font)
        painter.setPen(QColor("#667085"))
        painter.drawText(QRectF(plot.left(), plot.bottom() + 4, 60, 14),
                         Qt.AlignLeft | Qt.AlignVCenter, f"-{self.x_span:.0f}s")
        painter.drawText(QRectF(plot.right() - 60, plot.bottom() + 4, 60, 14),
                         Qt.AlignRight | Qt.AlignVCenter, "现在")

        # Handles: x bottom edges, y right edge for lane zoom.
        painter.setBrush(QColor("#98A2B3"))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(QPolygonF([
            QPointF(plot.left() - 5, plot.bottom() - 4),
            QPointF(plot.left() + 5, plot.bottom() - 4),
            QPointF(plot.left(), plot.bottom() + 3),
        ]))
        painter.drawPolygon(QPolygonF([
            QPointF(plot.right() - 5, plot.bottom() - 4),
            QPointF(plot.right() + 5, plot.bottom() - 4),
            QPointF(plot.right(), plot.bottom() + 3),
        ]))
        y_hi = plot.top() + plot.height() * 0.25
        y_lo = plot.top() + plot.height() * 0.75
        painter.drawPolygon(QPolygonF([
            QPointF(plot.right() + 4, y_hi + 5),
            QPointF(plot.right() + 4, y_hi - 5),
            QPointF(plot.right() - 3, y_hi),
        ]))
        painter.drawPolygon(QPolygonF([
            QPointF(plot.right() + 4, y_lo + 5),
            QPointF(plot.right() + 4, y_lo - 5),
            QPointF(plot.right() - 3, y_lo),
        ]))
        painter.end()

    def _tooltip_text(self) -> str:
        lines = ["实时流量 · 分道 SCCM"]
        if self.condition_label:
            lines.append(f"当前工况：{self.condition_label}")
        for device in self.devices:
            points = self.history.get(device.device_id, ())
            last = points[-1] if points else None
            current = last[1] if last else None
            avg = self._avg(device)
            if current is None:
                lines.append(f"{device.device_id}: 当前无数据")
            else:
                lines.append(
                    f"{device.device_id}: 实际 {current:.2f} · 平均 {avg:.2f}"
                    if avg is not None else f"{device.device_id}: 实际 {current:.2f}"
                )
        lines.append("拖动底部/右侧三角可缩放 x 时间窗 / 各道 y 范围；双击复位。")
        return "\n".join(lines)

    def _hit_handle(self, pos: QPoint) -> str | None:
        p = self._plot
        if p.isEmpty():
            return None
        if abs(pos.x() - p.left()) <= 9 and abs(pos.y() - p.bottom()) <= 9:
            return "x_left"
        if abs(pos.x() - p.right()) <= 9 and abs(pos.y() - p.bottom()) <= 9:
            return "x_right"
        if abs(pos.x() - p.right()) <= 9:
            if abs(pos.y() - (p.top() + p.height() * 0.25)) <= 9:
                return "y_in"
            if abs(pos.y() - (p.top() + p.height() * 0.75)) <= 9:
                return "y_out"
        return None

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        handle = self._hit_handle(event.pos())
        if handle:
            self._drag = handle
            self._drag_start = event.pos()
            self._drag_span = self.x_span
            self._drag_zoom = self.lane_zoom

    def mouseMoveEvent(self, event) -> None:
        if not self._drag:
            handle = self._hit_handle(event.pos())
            if handle in ("x_left", "x_right"):
                self.setCursor(Qt.SizeHorCursor)
            elif handle in ("y_in", "y_out"):
                self.setCursor(Qt.SizeVerCursor)
            else:
                self.unsetCursor()
            return
        plot = self._plot
        if plot.isEmpty():
            return
        dx = event.pos().x() - self._drag_start.x()
        dy = event.pos().y() - self._drag_start.y()
        if self._drag == "x_left":
            factor = max(0.05, (plot.width() - dx) / plot.width())
            self.x_span = max(10.0, min(3600.0, self._drag_span * factor))
        elif self._drag == "x_right":
            factor = max(0.05, (plot.width() + dx) / plot.width())
            self.x_span = max(10.0, min(3600.0, self._drag_span * factor))
        elif self._drag == "y_in":
            factor = max(0.08, (plot.height() - dy) / plot.height())
            self.lane_zoom = max(0.15, min(20.0, self._drag_zoom * factor))
        elif self._drag == "y_out":
            factor = max(0.08, (plot.height() + dy) / plot.height())
            self.lane_zoom = max(0.15, min(20.0, self._drag_zoom * factor))
        self.update()

    def mouseReleaseEvent(self, _event) -> None:
        self._drag = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, _event) -> None:
        self.x_span = 300.0
        self.lane_zoom = 1.0
        self.update()
