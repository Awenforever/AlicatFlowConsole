"""Small, dependency-free vector icons for the instrument console.

The app has no icon asset pipeline.  QPainter paths keep the toolbar and
device-role glyphs crisp on high-DPI displays and avoid emoji-font drift.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
)


def _pen(color: str, width: float = 1.6) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _paint(name: str, painter: QPainter, color: str, size: float) -> None:
    p = painter
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(color))
    p.setBrush(Qt.NoBrush)
    s = size / 18.0
    p.scale(s, s)
    if name == "open":
        path = QPainterPath()
        path.moveTo(1.5, 5.5)
        path.lineTo(6.0, 5.5)
        path.lineTo(7.3, 3.2)
        path.lineTo(14.5, 3.2)
        path.lineTo(16.5, 5.5)
        path.lineTo(16.5, 14.0)
        path.lineTo(1.5, 14.0)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "reload":
        p.drawArc(QRectF(3, 3, 12, 12), 35 * 16, 285 * 16)
        p.drawLine(QPointF(14.6, 3.2), QPointF(15.0, 7.0))
        p.drawLine(QPointF(15.0, 7.0), QPointF(11.5, 6.8))
    elif name == "scan":
        p.drawArc(QRectF(3.5, 5.0, 11.0, 11.0), 30 * 16, 120 * 16)
        p.drawArc(QRectF(6.2, 7.8, 5.6, 5.6), 30 * 16, 120 * 16)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(9.0, 13.0), 1.2, 1.2)
    elif name == "pencil":
        # A pencil, for "change this path": clearly not the cog or the sliders
        # the toolbar already uses for the global settings.
        body = QPolygonF([QPointF(3.2, 14.8), QPointF(4.4, 11.6),
                          QPointF(12.4, 3.6), QPointF(14.6, 5.8),
                          QPointF(6.6, 13.8)])
        p.drawPolygon(body)
        p.drawLine(QPointF(4.4, 11.6), QPointF(6.6, 13.8))
        p.drawLine(QPointF(11.2, 4.8), QPointF(13.4, 7.0))
        p.drawLine(QPointF(3.2, 14.8), QPointF(5.6, 14.2))
    elif name == "sliders":
        for y, offset in ((5.2, 2.2), (9.0, -2.2), (12.8, 1.2)):
            p.drawLine(QPointF(2.4, y), QPointF(15.6, y))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(9.0 + offset, y), 1.9, 1.9)
            p.setBrush(Qt.NoBrush)
    elif name == "settings":
        # A real cog: toothed ring with a hole.  The old circle-plus-spokes
        # read as a sun/brightness control, not as a settings gear.
        gear = QPainterPath()
        gear.addEllipse(QPointF(9, 9), 4.6, 4.6)
        p.setBrush(Qt.NoBrush)
        p.drawPath(gear)
        p.save()
        p.translate(9, 9)
        for angle in range(0, 360, 45):
            p.save()
            p.rotate(angle)
            teeth = QPainterPath()
            teeth.addRect(QRectF(-1.15, -7.6, 2.3, 2.4))
            p.fillPath(teeth, QColor(color))
            p.restore()
        p.restore()
        p.drawEllipse(QPointF(9, 9), 1.9, 1.9)
    elif name == "diagnostics":
        path = QPainterPath()
        path.moveTo(1.5, 9.5)
        path.lineTo(4.6, 9.5)
        path.lineTo(6.4, 4.3)
        path.lineTo(9.1, 14.0)
        path.lineTo(11.2, 8.0)
        path.lineTo(13.0, 9.5)
        path.lineTo(16.5, 9.5)
        p.drawPath(path)
    elif name == "demo":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([
            QPointF(5.0, 3.8), QPointF(14.5, 9.0), QPointF(5.0, 14.2),
        ]))
    elif name == "range":
        # Distance between the first and the last sample: two end stops with a
        # double-headed arrow between them.
        p.setPen(_pen(color, 1.5))
        p.drawLine(QPointF(3.2, 5.6), QPointF(3.2, 12.4))
        p.drawLine(QPointF(14.8, 5.6), QPointF(14.8, 12.4))
        p.drawLine(QPointF(4.6, 9.0), QPointF(13.4, 9.0))
        p.drawLine(QPointF(6.6, 6.9), QPointF(4.4, 9.0))
        p.drawLine(QPointF(6.6, 11.1), QPointF(4.4, 9.0))
        p.drawLine(QPointF(11.4, 6.9), QPointF(13.6, 9.0))
        p.drawLine(QPointF(11.4, 11.1), QPointF(13.6, 9.0))
    elif name == "readonly":
        # A padlock, not an eye: the old glyph meant "hide/show", while what
        # this mode does is forbid writes.
        p.setPen(_pen(color, 1.6))
        p.drawArc(QRectF(5.4, 2.4, 7.2, 7.2), 0 * 16, 180 * 16)
        body = QPainterPath()
        body.addRoundedRect(QRectF(3.4, 7.4, 11.2, 8.2), 2.2, 2.2)
        p.drawPath(body)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(9.0, 11.0), 1.25, 1.25)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(9.0, 12.0), QPointF(9.0, 13.4))
    elif name == "about":
        # A nameplate, not a thin letter "i": two stacked plates read as
        # "product identity" at 16 px and stay legible on any background.
        p.setPen(_pen(color, 1.7))
        plate = QPainterPath()
        plate.addRoundedRect(QRectF(2.6, 2.6, 12.8, 12.8), 2.6, 2.6)
        p.drawPath(plate)
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 6.2), 1.05, 1.05)
        stem = QPainterPath()
        stem.addRoundedRect(QRectF(7.9, 8.2, 2.2, 4.8), 1.1, 1.1)
        p.fillPath(stem, QColor(color))
        p.setBrush(Qt.NoBrush)
    elif name == "help":
        # A question mark in a circle: an "i" nameplate says "about this
        # product", which is what the 关于 button is for.
        p.setPen(_pen(color, 1.6))
        p.drawEllipse(QRectF(2.8, 2.8, 12.4, 12.4))
        p.setPen(_pen(color, 1.8))
        hook = QPainterPath()
        hook.moveTo(6.9, 7.2)
        hook.cubicTo(6.9, 5.0, 11.2, 4.8, 11.2, 7.1)
        hook.cubicTo(11.2, 8.6, 9.1, 8.7, 9.1, 10.3)
        p.drawPath(hook)
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.1, 12.6), 1.02, 1.02)
        p.setBrush(Qt.NoBrush)
    elif name == "fuel":
        path = QPainterPath()
        path.moveTo(9.0, 1.6)
        path.cubicTo(12.8, 5.2, 14.8, 7.2, 14.8, 10.7)
        path.cubicTo(14.8, 14.0, 12.4, 16.1, 9.0, 16.1)
        path.cubicTo(5.2, 16.1, 3.2, 13.5, 4.0, 10.2)
        path.cubicTo(4.6, 7.8, 7.0, 6.0, 8.2, 4.2)
        path.cubicTo(8.6, 3.6, 8.8, 2.7, 9.0, 1.6)
        p.drawPath(path)
        inner = QPainterPath()
        inner.moveTo(9.0, 8.2)
        inner.cubicTo(11.2, 10.0, 11.5, 12.0, 10.6, 13.3)
        inner.cubicTo(9.8, 14.4, 8.2, 14.4, 7.4, 13.3)
        inner.cubicTo(6.5, 12.0, 7.0, 10.2, 9.0, 8.2)
        p.drawPath(inner)
    elif name == "diluent":
        # One droplet joining a stream: that is what dilution looks like, and
        # it says something the old cluster of dots did not.
        stream = QPainterPath()
        stream.moveTo(1.6, 13.4)
        stream.cubicTo(5.0, 11.0, 7.2, 15.4, 10.4, 13.2)
        stream.cubicTo(12.6, 11.7, 14.2, 12.4, 16.4, 13.0)
        p.drawPath(stream)
        drop = QPainterPath()
        drop.moveTo(9.0, 2.2)
        drop.cubicTo(11.2, 5.0, 12.4, 6.6, 12.4, 8.4)
        drop.cubicTo(12.4, 10.2, 10.8, 11.2, 9.0, 11.2)
        drop.cubicTo(7.2, 11.2, 5.6, 10.2, 5.6, 8.4)
        drop.cubicTo(5.6, 6.6, 6.8, 5.0, 9.0, 2.2)
        p.drawPath(drop)
    elif name == "coflow":
        for y in (6.0, 9.5, 13.0):
            path = QPainterPath()
            path.moveTo(1.8, y)
            path.cubicTo(5.2, y - 2.2, 7.0, y + 2.2, 10.2, y)
            path.cubicTo(12.5, y - 1.5, 14.2, y + 1.5, 16.4, y)
            p.drawPath(path)
    elif name == "unknown":
        # Drawn to the same optical weight as the flame: the old 12x10 box
        # filled more of the 18 px canvas than any role glyph did.
        p.drawRoundedRect(QRectF(4.2, 5.0, 9.6, 8.0), 1.8, 1.8)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(11.2, 9.0), 0.85, 0.85)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(6.4, 9.0), QPointF(8.6, 9.0))
    elif name == "ok":
        p.setPen(_pen(color, 2.0))
        p.drawPolyline(QPolygonF([
            QPointF(3.0, 9.4), QPointF(7.2, 13.2), QPointF(15.0, 4.8),
        ]))
    elif name == "warning":
        path = QPainterPath()
        path.moveTo(9.0, 2.2)
        path.lineTo(16.2, 15.0)
        path.lineTo(1.8, 15.0)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(9.0, 6.5), QPointF(9.0, 10.5))
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(9.0, 12.7), 0.8, 0.8)
    elif name == "error":
        p.setPen(_pen(color, 2.0))
        p.drawEllipse(QPointF(9, 9), 6.7, 6.7)
        p.drawLine(QPointF(6.2, 6.2), QPointF(11.8, 11.8))
        p.drawLine(QPointF(11.8, 6.2), QPointF(6.2, 11.8))
    elif name == "chevron":
        p.drawPolyline(QPolygonF([
            QPointF(5.0, 7.0), QPointF(9.0, 11.0), QPointF(13.0, 7.0),
        ]))
    elif name == "chevron_up":
        p.drawPolyline(QPolygonF([
            QPointF(5.0, 11.0), QPointF(9.0, 7.0), QPointF(13.0, 11.0),
        ]))
    elif name == "chevron_left":
        p.drawPolyline(QPolygonF([
            QPointF(11.0, 4.5), QPointF(6.5, 9.0), QPointF(11.0, 13.5),
        ]))
    elif name == "chevron_right":
        p.drawPolyline(QPolygonF([
            QPointF(7.0, 4.5), QPointF(11.5, 9.0), QPointF(7.0, 13.5),
        ]))
    elif name == "search":
        p.drawEllipse(QRectF(3.0, 3.0, 8.5, 8.5))
        p.drawLine(QPointF(10.0, 10.0), QPointF(15.2, 15.2))
    elif name == "copy":
        # Two offset sheets; keep the outlines thick enough to read at 16 px.
        p.drawRoundedRect(QRectF(6.0, 3.0, 7.0, 8.5), 1.4, 1.4)
        p.drawRoundedRect(QRectF(3.2, 6.0, 7.0, 8.5), 1.4, 1.4)
    elif name == "trash":
        p.drawLine(QPointF(3.5, 5.2), QPointF(14.5, 5.2))
        p.drawRoundedRect(QRectF(5.0, 5.2, 8.0, 10.0), 1.5, 1.5)
        p.drawLine(QPointF(7.0, 3.2), QPointF(11.0, 3.2))
    elif name == "save":
        p.drawRoundedRect(QRectF(3.0, 3.0, 12.0, 12.0), 2.0, 2.0)
        p.drawLine(QPointF(6.0, 3.2), QPointF(6.0, 7.0))
        p.drawLine(QPointF(10.0, 11.0), QPointF(12.0, 11.0))
        p.drawLine(QPointF(12.0, 9.0), QPointF(12.0, 13.0))
    elif name == "link":
        p.save()
        p.translate(9.0, 9.0)
        p.rotate(-45.0)
        p.drawRoundedRect(QRectF(-6.6, -2.7, 8.2, 5.4), 2.7, 2.7)
        p.drawRoundedRect(QRectF(-1.6, -2.7, 8.2, 5.4), 2.7, 2.7)
        p.restore()
    elif name == "excel":
        p.drawRoundedRect(QRectF(2.0, 2.0, 14.0, 14.0), 3.0, 3.0)
        p.drawLine(QPointF(2.2, 6.0), QPointF(15.8, 6.0))
        p.drawLine(QPointF(2.2, 10.0), QPointF(15.8, 10.0))
        p.drawLine(QPointF(6.6, 6.2), QPointF(6.6, 15.8))
    elif name == "folder":
        p.drawPath(_rounded_folder(2.0, 4.5, 14.0, 11.0))
    elif name == "file":
        p.drawRoundedRect(QRectF(4.5, 2.0, 9.0, 14.0), 2.0, 2.0)
        p.drawLine(QPointF(6.8, 7.0), QPointF(11.2, 7.0))
        p.drawLine(QPointF(6.8, 10.0), QPointF(11.2, 10.0))
        p.drawLine(QPointF(6.8, 13.0), QPointF(9.6, 13.0))
    elif name == "folder_mac":
        # Finder-style: a solid blue body with a slightly darker tab, no
        # outline, one soft highlight along the top edge.
        body = QPainterPath()
        body.addRoundedRect(QRectF(2.0, 5.2, 14.0, 8.6), 1.8, 1.8)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#5AA7F0"))
        p.drawPath(body)
        tab = QPainterPath()
        tab.addRoundedRect(QRectF(2.0, 3.6, 6.4, 3.6), 1.6, 1.6)
        p.setBrush(QColor("#3F8FE0"))
        p.drawPath(tab)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRoundedRect(QRectF(3.0, 6.2, 12.0, 1.4), 0.7, 0.7)
        p.restore()
    elif name == "drive_mac":
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#D5DCE7"))
        p.drawRoundedRect(QRectF(2.0, 4.4, 14.0, 7.6), 2.2, 2.2)
        p.setBrush(QColor("#B9C4D4"))
        p.drawRoundedRect(QRectF(2.0, 9.4, 14.0, 2.6), 1.4, 1.4)
        p.setBrush(QColor("#34C759"))
        p.drawEllipse(QRectF(12.2, 6.0, 1.8, 1.8))
        p.setBrush(QColor("#9AA7B8"))
        p.drawRoundedRect(QRectF(4.4, 7.0, 5.2, 1.2), 0.6, 0.6)
        p.restore()
    elif name == "file_mac":
        page = QPainterPath()
        page.moveTo(4.0, 2.6)
        page.lineTo(9.6, 2.6)
        page.lineTo(12.6, 5.6)
        page.lineTo(12.6, 14.0)
        page.lineTo(4.0, 14.0)
        page.closeSubpath()
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(page)
        fold = QPainterPath()
        fold.moveTo(9.6, 2.6)
        fold.lineTo(9.6, 5.6)
        fold.lineTo(12.6, 5.6)
        fold.closeSubpath()
        p.setBrush(QColor("#DCE4EF"))
        p.drawPath(fold)
        p.setPen(QColor("#C6D0DE"))
        for y, x1 in ((8.2, 6.2), (10.2, 6.2), (12.0, 6.2)):
            p.drawLine(QPointF(x1, y), QPointF(10.8, y))
        p.restore()
    elif name == "drive":
        p.drawRoundedRect(QRectF(2.0, 5.0, 14.0, 8.0), 2.0, 2.0)
        p.drawLine(QPointF(2.4, 10.2), QPointF(15.6, 10.2))
        p.drawEllipse(QRectF(4.2, 6.4, 1.6, 1.6))
    elif name == "eye":
        p.drawEllipse(QRectF(2.0, 5.0, 14.0, 8.0))
        p.drawEllipse(QRectF(6.7, 6.9, 4.6, 4.6))
    elif name == "locate":
        p.drawEllipse(QRectF(3.0, 3.0, 12.0, 12.0))
        p.drawEllipse(QRectF(7.1, 7.1, 3.8, 3.8))
        p.drawLine(QPointF(9.0, 1.4), QPointF(9.0, 3.8))
        p.drawLine(QPointF(9.0, 14.2), QPointF(9.0, 16.6))
        p.drawLine(QPointF(1.4, 9.0), QPointF(3.8, 9.0))
        p.drawLine(QPointF(14.2, 9.0), QPointF(16.6, 9.0))
    elif name == "inherit":
        for x in (4.2, 9.0, 13.8):
            p.drawLine(QPointF(x, 2.8), QPointF(x, 5.4))
            p.drawLine(QPointF(x, 12.6), QPointF(x, 15.2))
        p.drawLine(QPointF(9.0, 5.8), QPointF(9.0, 12.2))
        p.drawLine(QPointF(6.2, 9.4), QPointF(9.0, 12.2))
        p.drawLine(QPointF(11.8, 9.4), QPointF(9.0, 12.2))
    elif name == "table":
        p.drawRoundedRect(QRectF(2.2, 3.0, 13.6, 12.0), 2.0, 2.0)
        p.drawLine(QPointF(2.5, 7.0), QPointF(15.5, 7.0))
        p.drawLine(QPointF(8.6, 7.2), QPointF(8.6, 14.8))
    elif name == "log":
        p.drawRoundedRect(QRectF(2.4, 3.0, 13.2, 12.0), 2.0, 2.0)
        for y in (6.5, 9.0, 11.5):
            p.drawLine(QPointF(5.6, y), QPointF(12.4, y))
    elif name == "dot":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 9.0), 5.6, 5.6)
    elif name == "more":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        for y in (4.5, 9.0, 13.5):
            p.drawEllipse(QPointF(9.0, y), 1.15, 1.15)
    elif name == "grid":
        for r in range(2):
            for c in range(2):
                p.drawRoundedRect(QRectF(2.0 + c * 7.5, 2.0 + r * 7.5, 5.8, 5.8), 1.2, 1.2)
    elif name == "list":
        for r in range(3):
            p.drawLine(QPointF(3.0, 4.5 + r * 4.5), QPointF(15.0, 4.5 + r * 4.5))
    elif name == "source":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        for x in (4.0, 8.5, 13.0):
            p.drawRoundedRect(QRectF(x, 3.0, 2.6, 12.0), 1.2, 1.2)
    elif name == "pressure":
        p.drawEllipse(QPointF(9.0, 9.0), 6.4, 6.4)
        p.drawLine(QPointF(9.0, 9.0), QPointF(12.3, 5.8))
        p.drawLine(QPointF(9.0, 2.6), QPointF(9.0, 4.0))
        p.drawLine(QPointF(2.6, 9.0), QPointF(4.0, 9.0))
    elif name == "device":
        p.drawRoundedRect(QRectF(2.5, 4.0, 13.0, 10.0), 2.4, 2.4)
        p.drawLine(QPointF(6.0, 7.5), QPointF(6.0, 10.5))
        p.drawLine(QPointF(9.0, 6.5), QPointF(9.0, 11.5))
        p.drawLine(QPointF(12.0, 8.0), QPointF(12.0, 10.0))
    elif name == "mfc":
        # Pressure dial with a needle: the regulator/manometer reading.
        p.drawArc(QRectF(2.4, 3.2, 13.2, 13.2), 30 * 16, 300 * 16)
        p.drawLine(QPointF(9.0, 16.8), QPointF(9.0, 18.0))
        p.drawLine(QPointF(9.0, 9.8), QPointF(12.6, 6.6))
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 9.8), 1.1, 1.1)
    elif name == "mode":
        p.drawRoundedRect(QRectF(2.2, 3.8, 13.6, 10.4), 1.8, 1.8)
        p.drawLine(QPointF(2.4, 6.5), QPointF(15.6, 6.5))
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(5.0, 8.8), 0.8, 0.8)
        p.drawEllipse(QPointF(7.3, 8.8), 0.8, 0.8)
    elif name == "check_circle":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 9.0), 7.0, 7.0)
        p.setPen(_pen("#FFFFFF", 1.9))
        p.drawPolyline(QPolygonF([
            QPointF(5.4, 9.2), QPointF(8.0, 11.8), QPointF(12.8, 6.2),
        ]))
    elif name == "wind":
        for y, x0 in ((5.5, 2.5), (9.0, 4.0), (12.5, 2.8)):
            p.drawLine(QPointF(x0, y), QPointF(15.0, y))
    elif name == "thermometer":
        p.drawLine(QPointF(8.0, 3.0), QPointF(8.0, 11.0))
        p.drawLine(QPointF(10.2, 3.0), QPointF(10.2, 11.0))
        p.drawArc(QRectF(8.0, 2.0, 2.2, 2.2), 0, 180 * 16)
        p.drawEllipse(QPointF(9.1, 13.0), 2.1, 2.1)
        p.drawLine(QPointF(12.5, 5.0), QPointF(14.6, 5.0))
        p.drawLine(QPointF(12.5, 7.4), QPointF(14.6, 7.4))
        p.drawLine(QPointF(12.5, 9.8), QPointF(14.6, 9.8))
    elif name == "clock":
        p.drawEllipse(QPointF(9.0, 9.0), 6.4, 6.4)
        p.drawLine(QPointF(9.0, 5.4), QPointF(9.0, 9.2))
        p.drawLine(QPointF(9.0, 9.2), QPointF(11.6, 10.8))
    else:
        p.drawEllipse(QPointF(9, 9), 6.0, 6.0)


def _rounded_folder(x: float, y: float, w: float, h: float) -> "QPainterPath":
    path = QPainterPath()
    path.moveTo(x, y + 2.4)
    path.lineTo(x + 4.6, y + 2.4)
    path.lineTo(x + 6.0, y + 4.2)
    path.lineTo(x + w, y + 4.2)
    path.lineTo(x + w, y + h)
    path.lineTo(x, y + h)
    path.closeSubpath()
    return path


@lru_cache(maxsize=256)
def icon(name: str, color: str = "#475467", size: int = 18) -> QIcon:
    """A cached QIcon for (name, colour, size).

    Repainting the pixmap is not free: the card refresh path asked for the
    same handful of glyphs on every poll, which showed up as 51 ms of icon
    painting per 300 snapshot cycles.  QIcon is implicitly shared, so the
    cached object is safe to hand out."""
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    _paint(name, painter, color, float(size * scale))
    painter.end()
    pix.setDevicePixelRatio(scale)
    return QIcon(pix)


@lru_cache(maxsize=32)
def role_icon(role: str, color: str, size: int = 18) -> QIcon:
    name = {"fuel": "fuel", "diluent": "diluent",
            "coflow": "coflow"}.get((role or "").lower(), "unknown")
    return icon(name, color, size)


@lru_cache(maxsize=4)
def _alicat_mark_source() -> QPixmap:
    """Decode the bundled mark once.

    alicat_mark_icon() asks for nine sizes, and scaling from a freshly
    decoded PNG each time meant nine file reads and nine image decodes on
    every startup; the profile showed 57 ms in this pair of helpers alone.
    """
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(Path(getattr(sys, "_MEIPASS", exe_dir)))
        candidates.append(exe_dir / "_internal")
        candidates.append(exe_dir)
    else:
        candidates.append(Path(__file__).resolve().parents[2])
    for base in candidates:
        pix = QPixmap(str(base / "assets" / "alicat_mark.png"))
        if not pix.isNull():
            return pix
    # Last resort: the icon embedded in the exe itself, so a missing asset
    # never leaves the window/taskbar with the generic frame icon.
    if getattr(sys, "frozen", False):
        embedded = QIcon(sys.executable)
        if not embedded.isNull():
            return embedded.pixmap(256, 256)
    return QPixmap()


@lru_cache(maxsize=32)
def alicat_mark_pixmap(size: int = 26) -> QPixmap:
    """Official Alicat mark, bundled as a small transparent PNG."""
    source = _alicat_mark_source()
    if not source.isNull():
        return source.scaled(size, size, Qt.KeepAspectRatio,
                             Qt.SmoothTransformation)
    return icon("fuel", "#E31B23", size).pixmap(size, size)


@lru_cache(maxsize=32)
def alicat_mark_icon(size: int = 32) -> QIcon:
    """One icon with every size Windows/taskbar asks for.

    A single-pixmap QIcon left the small (16/32 px) slots empty; Windows then
    fell back to the generic window-class icon on the taskbar even though the
    big icon was the Alicat mark.
    """
    icon = QIcon()
    for edge in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        pix = alicat_mark_pixmap(edge)
        if not pix.isNull():
            icon.addPixmap(pix)
    if icon.isNull():
        icon = QIcon(alicat_mark_pixmap(size))
    return icon
