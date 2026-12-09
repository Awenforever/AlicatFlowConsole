"""A small, self-contained macOS-style window for the installer.

The application's own chrome lives in alicat_console.ui.mac_chrome, but the
installer must not drag the whole application package into its bundle.  This
is the same look (frameless rounded card, one red dot, draggable header) in
~140 lines.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QVBoxLayout, QWidget)

RADIUS = 13


class MacFrame(QWidget):
    """Frameless rounded window with a draggable title bar."""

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

        self.title_label = QLabel(title)
        title_font = QFont()
        title_font.setPixelSize(12)
        title_font.setWeight(QFont.Medium)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet("color:#98A2B3;")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch(1)
        inner.addWidget(header)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(30, 2, 30, 22)
        self.body_layout.setSpacing(0)
        inner.addWidget(self.body, 1)

    def set_title(self, text: str) -> None:
        self.title_label.setText(text)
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
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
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


BODY_QSS = """
QWidget { font-family: 'Segoe UI', 'Microsoft YaHei UI'; }
QLabel { color: #475467; font-size: 12.5px; background: transparent; }
QLabel#hero { color: #101828; font-size: 21px; font-weight: 700; }
QLabel#sub { color: #98A2B3; font-size: 11.5px; }
QLabel#section { color: #98A2B3; font-size: 10.5px; font-weight: 600; }
QLabel#path { color: #344054; font-size: 12px; }
QLabel#hint { color: #98A2B3; font-size: 11px; }
QRadioButton, QCheckBox { color: #344054; font-size: 12.5px; spacing: 9px;
                          background: transparent; }
QRadioButton { padding: 3px 0px; }
QCheckBox { padding: 3px 0px; spacing: 7px; }
QCheckBox::indicator { width: 13px; height: 13px; border-radius: 3px;
                       border: 1px solid #C7CED9; background: #FFFFFF; }
QCheckBox::indicator:hover { border-color: #98A2B3; }
/* Styling the indicator replaces the Fusion tick, so the fill carries */
/* the checked state. */
QCheckBox::indicator:checked { background: #316CF4; border-color: #316CF4; }
QRadioButton::indicator { width: 13px; height: 13px; border-radius: 7px;
                          border: 1px solid #C7CED9; background: #FFFFFF; }
QRadioButton::indicator:hover { border-color: #98A2B3; }
QRadioButton::indicator:checked { border: 4px solid #316CF4;
                                background: #FFFFFF; }
QPushButton { background: transparent; border: none; padding: 6px 14px;
              font-size: 12.5px; color: #316CF4; border-radius: 6px; }
QPushButton:hover { background: #F2F4F7; }
QPushButton#primary { background: #316CF4; color: #FFFFFF; font-weight: 600;
                      padding: 7px 22px; border-radius: 7px; }
QPushButton#primary:hover { background: #245FD8; }
QPushButton#primary:disabled { background: #C7D7FB; }
QPushButton#plain { color: #667085; }
QPushButton#plain:hover { background: #F2F4F7; }
QFrame#card { background: #F8FAFC; border: 1px solid #EEF2F6;
              border-radius: 10px; }
QProgressBar { border: none; border-radius: 3px; background: #EEF2F6;
               max-height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #316CF4; border-radius: 3px; }
"""