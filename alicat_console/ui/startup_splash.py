"""Minimal startup surface with a soft shadow; main window waits for preload."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect,
                               QHBoxLayout, QLabel, QProgressBar,
                               QVBoxLayout, QWidget)

from .. import __version__


class StartupSplash(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(600, 400)
        self._status = "正在准备…"
        self._build()
        self._center()

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 32)
        card = QFrame()
        card.setObjectName("splashCard")
        card.setStyleSheet(
            "QFrame#splashCard { background:#FFFFFF;"
            " border:1px solid #E4E7EC; border-radius:18px; }")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(38)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(16, 24, 40, 55))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        root = QVBoxLayout(card)
        root.setContentsMargins(44, 34, 44, 26)
        root.setSpacing(0)
        root.addStretch(1)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        try:
            from .icons import alicat_mark_pixmap
            pix = alicat_mark_pixmap(84)
        except Exception:
            pix = QApplication.instance().windowIcon().pixmap(84, 84)
        if not pix.isNull():
            logo.setPixmap(pix)
        root.addWidget(logo, 0, Qt.AlignHCenter)
        root.addSpacing(18)

        title = QLabel("Alicat Manifold Vision")
        title.setAlignment(Qt.AlignCenter)
        f = QFont(QApplication.font())
        f.setPointSize(20)
        f.setWeight(QFont.DemiBold)
        title.setFont(f)
        title.setStyleSheet("color:#101828; background:transparent;")
        root.addWidget(title)
        root.addSpacing(36)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(5)
        self.bar.setFixedWidth(360)
        self.bar.setStyleSheet(
            "QProgressBar { background:#EEF2F7; border:none;"
            " border-radius:2px; }"
            "QProgressBar::chunk { background:#316CF4; border-radius:2px; }")
        root.addWidget(self.bar, 0, Qt.AlignHCenter)
        root.addSpacing(12)

        self.status = QLabel(self._status)
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setFixedSize(440, 18)
        self.status.setStyleSheet(
            "color:#667085; font-size:11px; background:transparent;")
        root.addWidget(self.status, 0, Qt.AlignHCenter)
        root.addStretch(1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        version = QLabel("v" + __version__)
        version.setStyleSheet(
            "color:#B0B8C4; font-size:10px; background:transparent;")
        bottom.addWidget(version)
        root.addLayout(bottom)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._center()
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, self._center)

    def _center(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.center().x() - self.width() // 2,
                  geo.center().y() - self.height() // 2)

    def set_progress(self, value: int, text: str) -> None:
        value = max(0, min(100, int(value)))
        if value == self.bar.value() and text == self._status:
            return          # nothing to show: a repaint here buys nothing
        self.bar.setValue(value)
        self._status = text
        self.status.setText(text)
        # update(), not repaint(): repaint() forces a synchronous paint of a
        # translucent window with a drop shadow, and the processEvents() below
        # then does it again.  Queuing the paint lets Qt coalesce the two.
        self.bar.update()
        self.status.update()
        # Paints on this window are expensive (translucent surface + shadow).
        # Pumping the event loop on every step painted it six times during
        # startup; throttling keeps the progress text live but lets Qt coalesce
        # the intermediate frames.
        import time as _time

        now = _time.perf_counter()
        if now - getattr(self, "_last_pump", 0.0) >= 0.05:
            self._last_pump = now
            QApplication.processEvents()

    def finish(self) -> None:
        # No set_progress(100) here: the window is hidden one statement later,
        # so pumping the event loop for that frame painted a translucent window
        # nobody ever saw (measured 300-600 ms on a software-composited host).
        self.bar.setValue(100)
        self.status.setText("就绪")
        self.hide()
        self.close()
        self.deleteLater()
