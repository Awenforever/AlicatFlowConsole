"""A small, self-contained macOS-style window for the installer.

The application's own chrome lives in alicat_console.ui.mac_chrome, but the
installer must not drag the whole application package into its bundle: it
would add ~100 MB to a program whose only job is to unpack files.  This is the
same look (frameless rounded card, one red dot, draggable header) in ~120
lines.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QVBoxLayout, QWidget)

RADIUS = 12


class MacFrame(QWidget):
    """Frameless rounded window with a draggable title bar."""

    def __init__(self, title: str, width: int = 580, height: int = 430):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(width, height)
        self._drag_offset: QPoint | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        self.card = QWidget(self)
        self.card.setObjectName("macCard")
        self.card.setStyleSheet(
            "QWidget#macCard { background:#FFFFFF; border-radius:%dpx; }" % RADIUS)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(38)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(16, 24, 40, 70))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

        inner = QVBoxLayout(self.card)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(44)
        header.setStyleSheet("background: transparent;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 0, 18, 0)
        header_layout.setSpacing(10)

        self.dot = QLabel()
        self.dot.setFixedSize(12, 12)
        self.dot.setStyleSheet("background:#FF5F57; border-radius:6px;")
        header_layout.addWidget(self.dot)

        self.title_label = QLabel(title)
        title_font = QFont()
        title_font.setPixelSize(13)
        title_font.setWeight(QFont.DemiBold)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet("color:#101828;")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch(1)
        inner.addWidget(header)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(26, 4, 26, 20)
        self.body_layout.setSpacing(14)
        inner.addWidget(self.body, 1)

    def set_title(self, text: str) -> None:
        self.title_label.setText(text)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 0))
        painter.drawRoundedRect(self.rect(), RADIUS, RADIUS)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.LeftButton and event.position().y() < 60:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class Page(QWidget):
    """One screen inside a wizard: owns its widgets and its own layout."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(0, 0, 0, 0)
        self.layout_box.setSpacing(14)


BODY_QSS = """
QLabel { color: #344054; font-size: 13px; }
QLabel#h1 { color: #101828; font-size: 22px; font-weight: 700; }
QLabel#sub { color: #667085; font-size: 12px; }
QLabel#hint { color: #667085; font-size: 11.5px; }
QLabel#field { color: #1D2939; font-size: 12px; background:#F8FAFC;
               border: 1px solid #EAECF0; border-radius: 7px; padding: 6px 9px; }
QRadioButton, QCheckBox { color: #344054; font-size: 12.5px; spacing: 8px; }
QPushButton { background:#FFFFFF; border:1px solid #D0D5DD; border-radius:7px;
              padding:7px 18px; font-size:12.5px; color:#344054; }
QPushButton:hover { background:#F2F4F7; }
QPushButton#primary { background:#316CF4; border-color:#316CF4; color:#FFFFFF;
                      font-weight:600; }
QPushButton#primary:hover { background:#245FD8; border-color:#245FD8; }
QPushButton:disabled { color:#98A2B3; background:#F9FAFB; border-color:#E4E7EC; }
QProgressBar { border:1px solid #E4E7EC; border-radius:6px; background:#F2F4F7;
               height:8px; text-align:center; color:transparent; }
QProgressBar::chunk { background:#316CF4; border-radius:5px; }
"""