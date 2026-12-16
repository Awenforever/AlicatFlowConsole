"""A small, self-contained macOS-style window for the installer.

The application's own chrome lives in alicat_console.ui.mac_chrome, but the
installer must not drag the whole application package into its bundle.  This
is the same look (frameless rounded card, one red dot, draggable header) in
~140 lines.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QVBoxLayout, QWidget)

RADIUS = 13


class MacFrame(QWidget):
    """Frameless rounded window with a draggable title bar (no title text)."""

    def __init__(self, title: str, width: int = 560, height: int = 460):
        super().__init__(None)
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(width, height)
        self._drag_offset: QPoint | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        self.card = QWidget(self)
        self.card.setObjectName("macCard")
        self.card.setStyleSheet(
            "QWidget#macCard { background:#FFFFFF; border-radius:%dpx; }" % RADIUS)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(16, 24, 40, 60))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

        inner = QVBoxLayout(self.card)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(40)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 0, 18, 0)
        header_layout.setSpacing(10)

        self.dot = QLabel()
        self.dot.setFixedSize(11, 11)
        self.dot.setStyleSheet("background:#FF5F57; border-radius:5px;")
        header_layout.addWidget(self.dot)
        header_layout.addStretch(1)
        inner.addWidget(header)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(32, 0, 32, 24)
        self.body_layout.setSpacing(0)
        inner.addWidget(self.body, 1)

    def set_title(self, text: str) -> None:
        self.setWindowTitle(text)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 0))
        painter.drawRoundedRect(self.rect(), RADIUS, RADIUS)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.LeftButton and event.position().y() < 56:
            self._drag_offset = (event.globalPosition().toPoint()
                                 - self.frameGeometry().topLeft())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class Page(QWidget):
    """One screen inside the wizard."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(0, 0, 0, 0)
        self.layout_box.setSpacing(0)


# @CHECK@ is replaced with a file URL to the bundled white tick.
BODY_QSS = """
QWidget { font-family: 'Segoe UI', 'Microsoft YaHei UI'; }
QLabel { color: #475467; font-size: 13px; background: transparent; }
QLabel#hero { color: #101828; font-size: 22px; font-weight: 700; }
QLabel#version { color: #98A2B3; font-size: 12px; font-weight: 500; }
QLabel#sub { color: #98A2B3; font-size: 12px; }
QLabel#section { color: #667085; font-size: 13px; font-weight: 500; }
QLabel#path { color: #344054; font-size: 13px; }
QLabel#hint { color: #98A2B3; font-size: 12px; }
QCheckBox { color: #344054; font-size: 13px; spacing: 8px;
            background: transparent; padding: 3px 0px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px;
                       border: 1px solid #C7CED9; background: #FFFFFF; }
QCheckBox::indicator:hover { border-color: #98A2B3; }
QCheckBox::indicator:checked { background: #316CF4; border-color: #316CF4;
                              image: url(@CHECK@); }
QPushButton { background: transparent; border: none; padding: 7px 16px;
              font-size: 13px; font-weight: 500; color: #316CF4; border-radius: 7px; }
QPushButton:hover { background: #F2F4F7; }
QPushButton#primary { background: #316CF4; color: #FFFFFF; font-weight: 600;
                      padding: 8px 26px; border-radius: 8px; }
QPushButton#primary:hover { background: #245FD8; }
QPushButton#primary:disabled { background: #C7D7FB; }
QPushButton#plain { color: #667085; font-weight: 400; }
QPushButton#plain:hover { background: #F2F4F7; }
QPushButton#link { color: #316CF4; font-weight: 500; padding: 2px 6px; }
QPushButton#link:hover { background: #F2F4F7; }
QFrame#card { background: #F8FAFC; border: 1px solid #EEF2F6;
              border-radius: 10px; }
QProgressBar { border: none; border-radius: 3px; background: #EEF2F6;
               max-height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #316CF4; border-radius: 3px; }
"""