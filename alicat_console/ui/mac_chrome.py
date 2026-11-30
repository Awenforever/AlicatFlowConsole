"""macOS-style chrome for every dialog: frameless, traffic lights, rounded."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
                               QSizeGrip, QVBoxLayout, QWidget)

# Auxiliary windows on macOS carry a single close light; minimise and zoom
# belong to the main window and here they operated on the parent instead.
LIGHTS = (("#FF5F57", "close"),)


class _Lights(QWidget):
    def __init__(self, dialog: QDialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self.setFixedSize(18, 16)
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
        self._dialog.reject()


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

    def __init__(self, parent=None, embedded=False, tool=False):
        # Pass the flag to QDialog at construction.  Calling setWindowFlag()
        # afterwards can make Windows create (and briefly map) a default
        # captioned window first; that is the tiny titled box on scan.
        super().__init__(parent, Qt.Widget if embedded else (Qt.FramelessWindowHint | (Qt.Tool if tool else Qt.Window)))
        # Keep the native window from being created while the constructor and
        # chrome attach run; exec() clears this and shows at the final size.
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._mac_ready = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not getattr(self, "_mac_ready", False):
            self._mac_ready = True
            attach_mac_chrome(self, self.windowTitle() or self.MAC_TITLE)
        if not getattr(self, "_dialog_buttons_ready", False):
            from .theme import DIALOG_BUTTON_QSS

            self.setStyleSheet(self.styleSheet() + DIALOG_BUTTON_QSS)
            self._dialog_buttons_ready = True
        super().showEvent(event)


def attach_mac_chrome(dialog: QDialog, title: str) -> None:
    """Turn a native-framed dialog into a frameless macOS-looking one."""
    dialog.setWindowTitle(title)
    # Only change the native style when it is not already frameless.  Calling
    # setWindowFlag on an already-frameless dialog recreates the native window
    # and briefly maps a 200x100 captioned frame - the tiny box.
    if not (dialog.windowFlags() & Qt.FramelessWindowHint):
        dialog.setWindowFlag(Qt.FramelessWindowHint, True)
    if not dialog.testAttribute(Qt.WA_TranslucentBackground):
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
    # In the layout, not absolutely positioned: an instance-level resizeEvent
    # assignment is never called by Qt's virtual dispatch, so the grip used to
    # sit at (0,0) and resizing looked impossible.
    inner.addWidget(grip, 0, Qt.AlignRight | Qt.AlignBottom)

    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(10, 10, 10, 10)
    outer.addWidget(wrapper)
    dialog._mac_wrapper = wrapper
    dialog._mac_body = body
    dialog._mac_grip = grip
    dialog._fitted = False
    QTimer.singleShot(0, dialog, lambda: _fit_dialog_to_content(dialog))


def _fit_dialog_to_content(dialog) -> None:
    """Grow the dialog so its content is complete on first open."""
    if getattr(dialog, "_fitted", False):
        return
    dialog._fitted = True
    screen = dialog.screen() or QGuiApplication.primaryScreen()
    available = screen.availableGeometry() if screen else None
    hint = dialog.sizeHint()
    width = max(hint.width(), dialog.width())
    height = max(hint.height(), dialog.height())
    # Content inside a QScrollArea is not part of the dialog's sizeHint, so a
    # tall form still opened clipped with a scrollbar.  Ask the scroll content
    # how much room it needs and add the non-scrolling chrome around it.
    from PySide6.QtWidgets import QScrollArea

    for area in dialog.findChildren(QScrollArea):
        content = area.widget()
        if content is None:
            continue
        extra_h = dialog.height() - area.height() if area.height() else 0
        extra_w = dialog.width() - area.width() if area.width() else 0
        needed = max(content.sizeHint().height(),
                     content.minimumSizeHint().height())
        height = max(height, needed + extra_h + 2 * area.frameWidth())
        width = max(width, content.sizeHint().width() + extra_w
                    + 2 * area.frameWidth())
    if available is not None:
        width = min(width, int(available.width() * 0.94))
        height = min(height, int(available.height() * 0.94))
    dialog.resize(width, height)
    if available is not None:
        screen_rect = available
        dialog.move(
            screen_rect.left() + (screen_rect.width() - width) // 2,
            screen_rect.top() + (screen_rect.height() - height) // 2,
        )
    dialog.setMinimumSize(min(hint.width(), width),
                          min(hint.height(), height))


def fit_before_show(dialog) -> None:
    """Fit and center before the native window is mapped."""
    lay = dialog.layout()
    if lay is not None:
        lay.activate()
    dialog.ensurePolished()
    _fit_dialog_to_content(dialog)
