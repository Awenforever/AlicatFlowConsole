"""Flow trend charts for list and grid cards.

Actual flow is a solid identity-coloured line.  Setpoint is a dashed
*historical* step line, never a fabricated current-value horizontal line.
Compact cards also retain a faint temperature band from the baseline design.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import dim_color, mix_with_white


def _axis_text(value: float) -> str:
    """Compact axis label: no trailing zeros, sane width for a 34 px gutter."""
    magnitude = abs(value)
    if magnitude >= 1000:
        return f"{value:.0f}"
    if magnitude >= 100:
        return f"{value:.1f}"
    if magnitude >= 10:
        return f"{value:.1f}"
    return f"{value:.2f}"


@dataclass(frozen=True)
class TrendPoint:
    t: float
    actual: float | None
    setpoint: float | None
    temperature: float | None = None
    online: bool = True


class FlowTrendChart(QWidget):
    """A dependency-free 60 s flow chart with an optional compact mode."""

    def __init__(self, color: str, parent=None, *, compact: bool = False,
                 window_s: float = 60.0):
        super().__init__(parent)
        self.color = color
        self.compact = compact
        self.window_s = max(10.0, float(window_s))
        self.points: list[TrendPoint] = []
        self.unit = ""
        self.setMinimumHeight(28 if compact else 76)
        self.setFixedHeight(30 if compact else 82)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip("实际流量实线 · 设定流量虚线 · 最近 60 秒")

    def set_color(self, color: str) -> None:
        if color != self.color:
            self.color = color
            self.update()

    def set_window(self, seconds: float) -> None:
        self.window_s = max(10.0, float(seconds))
        self.update()

    def set_unit(self, unit: str) -> None:
        self.unit = unit or ""
        self.update()

    def set_history(self, points: list[TrendPoint] | tuple[TrendPoint, ...]) -> None:
        # Keep the caller's buffer; copying thousands of points on every poll
        # was pure churn and doubled the trend footprint.  Painting already
        # slices whatever falls inside the visible window.
        self.points = points
        self.update()

    def set_series(self, flow, temperature) -> None:
        """Compatibility for baseline tools that fed two simple series."""
        pts = []
        for i, value in enumerate(flow):
            temp = temperature[i] if i < len(temperature) else None
            pts.append(TrendPoint(float(i), value, None, temp,
                                  value is not None))
        self.set_history(pts)

    # ------------------------------------------------------------------
    def _window(self) -> tuple[float, float]:
        """Right edge is "now"; the left edge grows until the window is full.

        A freshly opened card only owns a few seconds of history.  Anchoring
        the left edge to the configured window would squeeze that trace into
        the last centimetre of the chart, which reads as an empty chart.
        """
        if not self.points:
            return 0.0, self.window_s
        # Only samples that carry a reading define the visible span; the
        # reconnect gaps must not push the first point off the left edge.
        stamps = [p.t for p in self.points if p.online and p.actual is not None]
        stamps = stamps or [
            p.t for p in self.points if p.online and p.setpoint is not None
        ] or [p.t for p in self.points]
        end = max(stamps)
        start = min(stamps)
        span = max(0.0, end - start)
        width = min(self.window_s, max(1.0, span))
        return end - width, end

    @staticmethod
    def _finite(values) -> list[float]:
        return [float(v) for v in values if v is not None]

    @staticmethod
    def _range(values: list[float]) -> tuple[float, float]:
        if not values:
            return 0.0, 1.0
        low, high = min(values), max(values)
        if high - low < 1e-9:
            pad = max(abs(high) * 0.01, 0.02)
            return low - pad, high + pad
        pad = max((high - low) * 0.18, abs(high) * 0.005, 0.01)
        return low - pad, high + pad

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = max(1, self.width()), max(1, self.height())
        has_data = any(
            pt.online and (pt.actual is not None or pt.setpoint is not None)
            for pt in self.points
        )
        if not has_data:
            p.setPen(QColor("#98A2B3"))
            p.setFont(QFont("Microsoft YaHei UI", 8))
            text = "已断开" if self.points else "等待数据"
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, text)
            p.end()
            return
        if not self.compact and len([
                1 for pt in self.points
                if pt.online and pt.actual is not None
        ]) < 2:
            # A single sample cannot form a curve; say so instead of drawing
            # a dot that reads like a spike.
            p.setPen(QColor("#B0BAC9"))
            p.setFont(QFont("Microsoft YaHei UI", 8))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, "采集中…")
            p.end()
            return
        if self.compact:
            self._paint_compact(p, w, h)
        else:
            self._paint_full(p, w, h)
        p.end()

    def _actual_values(self) -> list[float]:
        return self._finite([pt.actual for pt in self.points if pt.online])

    def _setpoint_values(self) -> list[float]:
        return self._finite([pt.setpoint for pt in self.points if pt.online])

    def _range_values(self) -> list[float]:
        """Scale to the visible actual trace, not the whole session.

        The old behaviour included every buffered sample (and the setpoint),
        so a change from minutes ago could flatten the current 60 s curve into
        a straight line.  The y-axis now follows the actual values inside the
        current window; the setpoint is only a fallback when no actual sample
        exists.  The setpoint line may clip at the edges, which is preferable
        to hiding the variation we are trying to inspect.
        """
        x0, x1 = self._window()
        visible = [
            pt for pt in self.points
            if pt.online and x0 - 1e-6 <= pt.t <= x1 + 1e-6
        ]
        actual = self._finite([pt.actual for pt in visible])
        if actual:
            # A freshly opened card briefly records 0 before the first real
            # measurement.  Drop that leading zero run so it cannot flatten
            # the whole 60 s trace; later genuine zero returns stay visible.
            start = next(
                (i for i, value in enumerate(actual) if abs(value) > 1e-9),
                0,
            )
            return actual[start:] if start else actual
        return self._finite([pt.setpoint for pt in visible])

    def _project(self, pt: TrendPoint, plot: QRectF, x0: float, x1: float) -> float:
        x = 0.0 if x1 <= x0 else (pt.t - x0) / (x1 - x0)
        return plot.left() + max(0.0, min(1.0, x)) * plot.width()

    def _line_points(self, plot: QRectF, x0: float, x1: float,
                     low: float, high: float) -> list[QPointF | None]:
        out: list[QPointF | None] = []
        span = max(1e-9, high - low)
        visible = [
            pt for pt in self.points
            if pt.online and pt.actual is not None
            and x0 - 1e-6 <= pt.t <= x1 + 1e-6
        ]
        first_real = next(
            (i for i, pt in enumerate(visible) if abs(pt.actual or 0.0) > 1e-9),
            None,
        )
        for i, pt in enumerate(visible):
            if first_real is not None and i < first_real and abs(pt.actual or 0.0) < 1e-9:
                out.append(None)
                continue
            x = self._project(pt, plot, x0, x1)
            y = plot.bottom() - (pt.actual - low) / span * plot.height()
            out.append(QPointF(x, y))
        return out

    @staticmethod
    def _smooth_run(points: list[QPointF]) -> list[QPointF]:
        if len(points) < 3:
            return points
        weights = (1.0, 2.0, 3.0, 2.0, 1.0)
        out: list[QPointF] = []
        for i, point in enumerate(points):
            total = 0.0
            weight = 0.0
            for offset, w in zip(range(-2, 3), weights):
                j = i + offset
                if 0 <= j < len(points):
                    total += points[j].y() * w
                    weight += w
            out.append(QPointF(point.x(), total / weight))
        # Keep the live endpoint truthful while smoothing the history.
        out[0] = points[0]
        out[-1] = points[-1]
        return out

    @staticmethod
    def _smooth_path(points: list[QPointF]) -> QPainterPath:
        """Catmull-Rom style cubic interpolation for a silky actual trace."""
        path = QPainterPath()
        if not points:
            return path
        path.moveTo(points[0])
        for i in range(len(points) - 1):
            p0 = points[max(0, i - 1)]
            p1 = points[i]
            p2 = points[i + 1]
            p3 = points[min(len(points) - 1, i + 2)]
            c1 = QPointF(
                p1.x() + (p2.x() - p0.x()) / 6.0,
                p1.y() + (p2.y() - p0.y()) / 6.0,
            )
            c2 = QPointF(
                p2.x() - (p3.x() - p1.x()) / 6.0,
                p2.y() - (p3.y() - p1.y()) / 6.0,
            )
            path.cubicTo(c1, c2, p2)
        return path

    def _draw_polyline(self, p: QPainter, points: list[QPointF | None],
                       color: str, width: float) -> None:
        path = QPainterPath()
        run: list[QPointF] = []
        for point in points:
            if point is None:
                if run:
                    run = self._smooth_run(run)
                if len(run) == 1:
                    path.moveTo(run[0])
                elif run:
                    path.addPath(self._smooth_path(run))
                run = []
                continue
            run.append(point)
        if run:
            run = self._smooth_run(run)
        if len(run) == 1:
            path.moveTo(run[0])
        elif run:
            path.addPath(self._smooth_path(run))
        pen = QPen(QColor(color), max(1.5, width))
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        tail = next((x for x in reversed(points) if x is not None), None)
        if tail is not None:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(tail, 1.8, 1.8)

    def _fill_under(self, p: QPainter, points: list[QPointF | None],
                    plot: QRectF) -> None:
        """Soft area under the actual trace; skipped for gaps."""
        run: list[QPointF] = []
        runs: list[list[QPointF]] = []
        for point in points:
            if point is None:
                if run:
                    runs.append(run)
                run = []
                continue
            run.append(point)
        if run:
            runs.append(run)
        for segment in runs:
            if len(segment) < 2:
                continue
            path = QPainterPath()
            path.moveTo(segment[0].x(), plot.bottom())
            for point in segment:
                path.lineTo(point)
            path.lineTo(segment[-1].x(), plot.bottom())
            path.closeSubpath()
            grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
            base = QColor(self.color)
            base.setAlpha(46)
            clear = QColor(self.color)
            clear.setAlpha(0)
            grad.setColorAt(0.0, base)
            grad.setColorAt(1.0, clear)
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawPath(path)

    def _draw_setpoint_step(self, p: QPainter, plot: QRectF, x0: float,
                            x1: float, low: float, high: float) -> None:
        span = max(1e-9, high - low)
        path = QPainterPath()
        prev = None
        started = False
        for pt in self.points:
            if (not pt.online or pt.setpoint is None
                    or pt.t < x0 - 1e-6 or pt.t > x1 + 1e-6):
                started = False
                prev = None
                continue
            x = self._project(pt, plot, x0, x1)
            y = plot.bottom() - (pt.setpoint - low) / span * plot.height()
            if not started:
                path.moveTo(x, y)
                started = True
                prev = y
                continue
            if abs(prev - y) > 0.25:
                path.lineTo(x, prev)
                path.lineTo(x, y)
            else:
                path.lineTo(x, y)
            prev = y
        pen = QPen(QColor(mix_with_white(self.color, 0.35)), 1.2, Qt.DashLine)
        pen.setDashPattern([3.0, 2.5])
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    def _paint_full(self, p: QPainter, w: int, h: int) -> None:
        values = self._range_values()
        low, high = self._range(values)
        x0, x1 = self._window()
        # Slim value gutter: the range endpoints, the unit-free numbers an
        # operator actually compares against the readout.
        font = QFont("Cascadia Mono", 7)
        p.setFont(font)
        gutter = 34.0
        label_color = QColor("#AEB8C6")
        plot = QRectF(gutter, 6.0, max(1.0, w - gutter - 5.0),
                      max(1.0, h - 13.0))
        span = max(1e-9, high - low)

        p.setPen(QPen(QColor("#EDF1F6"), 1.0))
        p.drawLine(QPointF(plot.left(), plot.bottom()),
                   QPointF(plot.right(), plot.bottom()))
        mid = (high + low) / 2.0
        p.setPen(label_color)
        for value, y in ((high, plot.top()), (mid, plot.center().y()),
                         (low, plot.bottom())):
            p.drawText(
                QRectF(0.0, y - 6.0, gutter - 4.0, 12.0),
                Qt.AlignRight | Qt.AlignVCenter, _axis_text(value),
            )

        actual = self._line_points(plot, x0, x1, low, high)
        p.save()
        p.setClipRect(plot)
        self._fill_under(p, actual, plot)
        # Setpoint first: when actual sits on the target the solid trace must
        # stay readable instead of being masked by the pale dashed step.
        self._draw_setpoint_step(p, plot, x0, x1, low, high)
        self._draw_polyline(p, actual, self.color, 1.5)
        p.restore()

    def _paint_compact(self, p: QPainter, w: int, h: int) -> None:
        values = self._range_values()
        low, high = self._range(values)
        x0, x1 = self._window()
        top_h = max(12.0, h * 0.72)
        plot = QRectF(1.0, 1.0, max(1.0, w - 2.0), max(1.0, top_h - 1.0))
        actual = self._line_points(plot, x0, x1, low, high)
        self._draw_polyline(p, actual, self.color, 1.35)
        self._draw_setpoint_step(p, plot, x0, x1, low, high)

        temps = self._finite([pt.temperature for pt in self.points if pt.online])
        if temps:
            t_low, t_high = self._range(temps)
            t_span = max(1e-9, t_high - t_low)
            band = QRectF(1.0, top_h + 1.0, max(1.0, w - 2.0),
                          max(1.0, h - top_h - 1.0))
            path = QPainterPath()
            started = False
            for pt in self.points:
                if not pt.online or pt.temperature is None:
                    started = False
                    continue
                x = self._project(pt, band, x0, x1)
                y = band.bottom() - (pt.temperature - t_low) / t_span * band.height()
                if not started:
                    path.moveTo(x, y)
                    started = True
                else:
                    path.lineTo(x, y)
            pen = QPen(QColor("#B5C0CE"), 0.9)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)



    def _legend(self, p: QPainter, w: int) -> None:
        p.setFont(QFont("Microsoft YaHei UI", 7))
        y = 8
        x = max(34, w - 104)
        p.setPen(QPen(QColor(self.color), 1.5))
        p.drawLine(QPointF(x, y), QPointF(x + 14, y))
        p.setPen(QColor("#64748B"))
        p.drawText(QRectF(x + 17, y - 5, 32, 10), Qt.AlignLeft, "实际")
        p.setPen(QPen(QColor(dim_color(self.color, 0.25)), 1.2, Qt.DashLine))
        p.drawLine(QPointF(x + 51, y), QPointF(x + 65, y))
        p.setPen(QColor("#64748B"))
        p.drawText(QRectF(x + 68, y - 5, 32, 10), Qt.AlignLeft, "设定")
