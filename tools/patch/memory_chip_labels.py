class MemoryBar(QWidget):
    """The little usage bar; painted, never a child of a layout font."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 6)
        self.ratio = 0.0
        self.colour = "#12B76A"

    def set_stats(self, used_mb: float, level: str) -> None:
        self.ratio = max(0.0, min(1.0, float(used_mb or 0.0) / 3000.0))
        self.colour = {"ok": "#12B76A", "warn": "#F79009",
                       "shed": "#EF6820", "exit": "#F04438"}.get(level, "#12B76A")
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#E7ECF3"))
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 3, 3)
        if self.ratio > 0:
            painter.setBrush(QColor(self.colour))
            painter.drawRoundedRect(
                QRectF(0, 0, max(3.0, self.width() * self.ratio), self.height()),
                3, 3)
        painter.end()


class MemoryChip(QWidget):
    """Compact memory indicator for the status bar.

    Built from real QLabels so its text is styled by the very same stylesheet
    as every other footer item; hand-painted text kept coming out a pixel or
    two smaller than its neighbours.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("memoryChip")
        self.setFixedHeight(24)
        self._used = 0.0
        self._level = "ok"
        self._font_source = None
        self.setToolTip("内存占用")
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        self.caption = QLabel("内存")
        self.caption.setObjectName("statusText")
        self.bar = MemoryBar(self)
        self.value = QLabel("0 MB")
        self.value.setObjectName("statusValue")
        line.addWidget(self.caption, 0, Qt.AlignVCenter)
        line.addWidget(self.bar, 0, Qt.AlignVCenter)
        line.addWidget(self.value, 0, Qt.AlignVCenter)

    def set_text_font(self, source) -> None:
        """Kept for callers; the stylesheet now owns the font."""
        self._font_source = source

    def _font(self):
        return self.value.font()

    def set_stats(self, used_mb: float, level: str, details: str = "") -> None:
        self._used = float(used_mb or 0.0)
        self._level = level or "ok"
        self.value.setText("{:.0f} MB".format(self._used))
        self.bar.set_stats(self._used, self._level)
        if details:
            self.setToolTip(details)
