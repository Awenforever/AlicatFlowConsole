class MemoryChip(QWidget):
    """Compact memory indicator for the status bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("memoryChip")
        self.setFixedHeight(24)
        self._used = 0.0
        self._level = "ok"
        self._font_source = None
        self.setToolTip("内存占用")

    def set_text_font(self, source) -> None:
        """Draw with the font of a neighbouring footer label.

        The font is read at paint time, not copied at construction: a
        stylesheet applied later would otherwise leave this chip on the
        9 pt system default while every label next to it renders at 11 px.
        """
        self._font_source = source
        self.updateGeometry()
        self.update()

    def _font(self):
        source = self._font_source
        if source is None:
            return self.font()
        try:
            return source.font()
        except RuntimeError:
            return self.font()

    def _metrics(self):
        font = self._font()
        fm = QFontMetricsF(font)
        label_w = fm.horizontalAdvance("内存")
        value_w = fm.horizontalAdvance(self._value_text())
        gap = 6.0
        bar_w = 40.0
        total = label_w + gap + bar_w + gap + value_w
        return fm, label_w, value_w, gap, bar_w, total

    def _value_text(self) -> str:
        return "{:.0f} MB".format(self._used)

    def sizeHint(self) -> QSize:
        _fm, _lw, _vw, _g, _b, total = self._metrics()
        return QSize(int(total + 2), 24)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def set_stats(self, used_mb: float, level: str, details: str = "") -> None:
        self._used = float(used_mb or 0.0)
        self._level = level or "ok"
        if details:
            self.setToolTip(details)
        self.updateGeometry()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        colour = {"ok": "#12B76A", "warn": "#F79009",
                  "shed": "#EF6820", "exit": "#F04438"}.get(self._level, "#12B76A")
        fm, label_w, value_w, gap, bar_w, total = self._metrics()
        # Right-aligned: whatever slack the widget ends up with is absorbed on
        # the left, so the value always sits against the bar's right edge.
        slack = max(0.0, self.width() - total - 2)
        painter.setPen(QColor("#667085"))
        painter.setFont(self._font())
        painter.drawText(QRectF(slack, 0, label_w, self.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, "内存")
        bar = QRectF(slack + label_w + gap, self.height() / 2 - 3, bar_w, 6)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#E7ECF3"))
        painter.drawRoundedRect(bar, 3, 3)
        ratio = max(0.0, min(1.0, self._used / 3000.0))
        if ratio > 0:
            painter.setBrush(QColor(colour))
            painter.drawRoundedRect(
                QRectF(bar.x(), bar.y(), max(3.0, bar.width() * ratio), bar.height()),
                3, 3)
        painter.setPen(QColor("#344054"))
        painter.drawText(
            QRectF(slack + label_w + gap + bar_w + gap, 0, value_w, self.height()),
            Qt.AlignLeft | Qt.AlignVCenter, self._value_text())
        painter.end()
