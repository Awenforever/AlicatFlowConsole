"""macOS-style chrome for every dialog: frameless, traffic lights, rounded."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
                               QSizeGrip, QVBoxLayout, QWidget)

LIGHTS = (("#FF5F57", "close"), ("#FEBC2E", "min"), ("#28C840", "zoom"))


class _Lights(QWidget):
    def __init__(self, dialog: QDialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self.setFixedSize(58, 16)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        for index, (color, _name) in enumerate(LIGHTS):
            painter.setBrush(QColor(color))
            painter.drawEllipse(index * 20 + 2, 3, 11, 11)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() != Qt.LeftButton:
            return
        index = event.position().x() // 20
        if index == 0:
            self._dialog.reject()
        elif index == 1:
            self._dialog.showMinimized()


class MacTitleBar(QWidget):
    def __init__(self, title: str, dialog: QDialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._drag = None
        self.setFixedHeight(38)
        self.setObjectName("macTitleBar")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(10)
        row.addWidget(_Lights(dialog, self))
        self.title = QLabel(title)
        self.title.setObjectName("macTitle")
        row.addWidget(self.title)
        row.addStretch(1)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self._dialog.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self._dialog.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802 - Qt API
        self._drag = None

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802 - Qt API
        if self._dialog.isMaximized():
            self._dialog.showNormal()
        else:
            self._dialog.showMaximized()


MAC_STYLE = """
QFrame#macWindow {
    background: #F7F8FA;
    border: 1px solid #D6DCE6;
    border-radius: 12px;
}
QWidget#macBody { background: transparent; }
QLabel#macTitle { color: #344054; font-size: 13px; font-weight: 600; }
QWidget#macTitleBar { background: transparent; }
"""


class MacDialog(QDialog):
    """Dialog whose native frame never exists: created frameless up front."""

    MAC_TITLE = ""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._mac_ready = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not getattr(self, "_mac_ready", False):
            self._mac_ready = True
            attach_mac_chrome(self, self.windowTitle() or self.MAC_TITLE)
        super().showEvent(event)


def attach_mac_chrome(dialog: QDialog, title: str) -> None:
    """Turn a native-framed dialog into a frameless macOS-looking one."""
    dialog.setWindowTitle(title)
    dialog.setWindowFlag(Qt.FramelessWindowHint, True)
    dialog.setAttribute(Qt.WA_TranslucentBackground, True)
    dialog.setStyleSheet(dialog.styleSheet() + MAC_STYLE)

    old = dialog.layout()
    body = QWidget(dialog)
    body.setObjectName("macBody")
    if old is not None:
        holder = QWidget()
        holder.setLayout(old)   # detach from the dialog
        body.setLayout(old)     # re-parent into the body

    wrapper = QFrame(dialog)
    wrapper.setObjectName("macWindow")
    inner = QVBoxLayout(wrapper)
    inner.setContentsMargins(0, 0, 0, 0)
    inner.setSpacing(0)
    inner.addWidget(MacTitleBar(title, dialog, wrapper))
    inner.addWidget(body, 1)
    grip = QSizeGrip(wrapper)
    grip.setStyleSheet("background: transparent;")
    grip.setFixedSize(14, 14)

    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(10, 10, 10, 10)
    outer.addWidget(wrapper)
    dialog._mac_wrapper = wrapper
    dialog._mac_body = body
    dialog._mac_grip = grip

    def place_grip(_event=None) -> None:
        grip.move(wrapper.width() - 14, wrapper.height() - 14)
        grip.raise_()

    wrapper.resizeEvent = place_grip  # type: ignore[assignment]
    place_grip()
