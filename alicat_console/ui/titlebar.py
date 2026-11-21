"""A frameless window needs its own title bar.

macOS sets the vocabulary here: a light bar, three traffic lights at the far
left, a centred title, and nothing else competing for attention.  The window
manager is still responsible for moving, snapping and resizing, so those are
delegated to Qt instead of being re-implemented with mouse maths.
"""
import os

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QWidget)

from .icons import alicat_mark_pixmap

TITLE_BAR_HEIGHT = 35
LIGHT_SIZE = 12
LIGHT_GAP = 8
LIGHT_LEFT = 14
GRIP_EDGE = 6

CLOSE_COLOR = "#FF5F57"
MINIMIZE_COLOR = "#FEBC2E"
MAXIMIZE_COLOR = "#28C840"
IDLE_COLOR = "#D0D5DD"


def title_bar_enabled() -> bool:
    """Escape hatch: ALICAT_UI_FRAMELESS=0 keeps the native caption."""
    return os.environ.get("ALICAT_UI_FRAMELESS", "1") != "0"


class TrafficLight(QAbstractButton):
    """One macOS-style window button: a dot with a glyph on hover."""

    def __init__(self, colour: str, glyph: str, parent=None):
        super().__init__(parent)
        self._colour = QColor(colour)
        self._glyph = glyph
        self._hover = False
        self.setFixedSize(LIGHT_SIZE, LIGHT_SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)

    def set_glyph(self, glyph: str) -> None:
        if glyph != self._glyph:
            self._glyph = glyph
            self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(IDLE_COLOR))
            painter.drawEllipse(self.rect())
            painter.end()
            return
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._colour)
        painter.drawEllipse(self.rect())
        if self._hover:
            ink = QColor(0, 0, 0, 140)
            pen = painter.pen()
            pen.setColor(ink)
            pen.setWidthF(1.4)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            box = self.rect().adjusted(3, 3, -3, -3)
            if self._glyph == "close":
                painter.drawLine(box.topLeft(), box.bottomRight())
                painter.drawLine(box.topRight(), box.bottomLeft())
            elif self._glyph == "minimize":
                painter.drawLine(box.left(), box.center().y(),
                                 box.right(), box.center().y())
            elif self._glyph == "maximize":
                painter.drawRect(box.adjusted(0, 0, -1, -1))
            elif self._glyph == "restore":
                painter.drawRect(box.adjusted(2, 0, -1, -3))
                painter.drawRect(box.adjusted(0, 2, -3, -1))
        painter.end()


class TitleBar(QWidget):
    """The window's own caption: lights, centred title, drag and double-click."""

    close_requested = Signal()
    minimize_requested = Signal()
    maximize_requested = Signal()

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(TITLE_BAR_HEIGHT)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._drag_origin: QPoint | None = None
        self._press_global: QPoint | None = None
        self._move_started = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(LIGHT_LEFT, 0, LIGHT_LEFT, 0)
        layout.setSpacing(0)

        self.close_button = TrafficLight(CLOSE_COLOR, "close", self)
        self.minimize_button = TrafficLight(MINIMIZE_COLOR, "minimize", self)
        self.maximize_button = TrafficLight(MAXIMIZE_COLOR, "maximize", self)
        for light in (self.close_button, self.minimize_button,
                      self.maximize_button):
            brighten = light is not self.maximize_button
            light.setEnabled(True)
            light.clicked.connect(self._on_light)
            layout.addWidget(light)
            layout.addSpacing(LIGHT_GAP)
            if not brighten:
                pass
        layout.addSpacing(4)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("titleBarText")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.subtitle_label = QLabel(subtitle, self)
        self.subtitle_label.setObjectName("titleBarSubtitle")
        self.subtitle_label.setVisible(bool(subtitle))
        self.subtitle_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        centre = QWidget(self)
        centre_layout = QHBoxLayout(centre)
        centre_layout.setContentsMargins(0, 0, 0, 0)
        centre_layout.setSpacing(8)
        centre_layout.addStretch(1)
        # A small mark rides with the title: macOS keeps the icon in the Dock,
        # but this app is used full-screen and the mark is how the operator
        # recognises the window in a screenshot.
        self.mark = QLabel(self)
        self.mark.setPixmap(alicat_mark_pixmap(18))
        self.mark.setFixedSize(18, 18)
        self.mark.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        centre_layout.addWidget(self.mark, 0, Qt.AlignVCenter)
        centre_layout.addWidget(self.title_label, 0, Qt.AlignVCenter)
        centre_layout.addWidget(self.subtitle_label, 0, Qt.AlignVCenter)
        centre_layout.addStretch(1)
        layout.addWidget(centre, 1)

        # Mirror the lights on the right so the title stays optically centred.
        spacer = QWidget(self)
        spacer.setFixedWidth(3 * LIGHT_SIZE + 2 * LIGHT_GAP + 4)
        layout.addWidget(spacer)

    def _on_light(self) -> None:
        light = self.sender()
        if light is self.close_button:
            self.close_requested.emit()
        elif light is self.minimize_button:
            self.minimize_requested.emit()
        else:
            self.maximize_requested.emit()

    def set_maximized(self, maximized: bool) -> None:
        self.maximize_button.set_glyph("restore" if maximized else "maximize")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            # Do not start a native move on press: that swallows the second
            # click, and double-click-to-maximise is the behaviour that makes
            # a title bar feel like a title bar.  Wait for real movement.
            self._press_global = event.globalPosition().toPoint()
            self._move_started = False
            self._drag_origin = self._press_global - self.window().pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._press_global is None or not (event.buttons() & Qt.LeftButton):
            super().mouseMoveEvent(event)
            return
        moved = (event.globalPosition().toPoint() - self._press_global)
        if not self._move_started and moved.manhattanLength() >= 5:
            handle = self.window().windowHandle()
            self._move_started = True
            if handle is not None and hasattr(handle, "startSystemMove"):
                handle.startSystemMove()
                event.accept()
                return
        if self._move_started and self._drag_origin is not None:
            self.window().move(event.globalPosition().toPoint()
                               - self._drag_origin)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        self._press_global = None
        self._move_started = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.maximize_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class ResizeGrip(QWidget):
    """A transparent strip that turns an edge into a native resize drag."""

    def __init__(self, window: QWidget, edges: Qt.Edge, parent=None):
        super().__init__(parent or window)
        self._window = window
        self._edges = edges
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setCursor(self._cursor_for(edges))

    @staticmethod
    def _cursor_for(edges) -> Qt.CursorShape:
        horizontal = bool(edges & Qt.LeftEdge) or bool(edges & Qt.RightEdge)
        vertical = bool(edges & Qt.TopEdge) or bool(edges & Qt.BottomEdge)
        if horizontal and vertical:
            return (Qt.SizeFDiagCursor
                    if bool(edges & Qt.TopEdge) == bool(edges & Qt.LeftEdge)
                    else Qt.SizeBDiagCursor)
        if horizontal:
            return Qt.SizeHorCursor
        return Qt.SizeVerCursor

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._note_press()
            handle = self._window.windowHandle()
            if handle is not None and hasattr(handle, "startSystemResize"):
                handle.startSystemResize(self._edges)
                event.accept()
                return
        super().mousePressEvent(event)

    def _note_press(self) -> None:
        """Leave a trace when the debug flag is armed (acceptance runs)."""
        try:
            from ..config import app_data_dir

            flag = app_data_dir() / "layout_debug.flag"
            if not flag.exists():
                return
            with (app_data_dir() / "grip_press.log").open("a",
                                                           encoding="utf-8") as fh:
                fh.write(str(int(self._edges)))
                fh.write(chr(10))
        except OSError:
            pass


def rects_for_grips(width: int, height: int) -> list[tuple[QRect, Qt.Edge]]:
    """Edge strips for a window of this size (pure, so it can be tested)."""
    edge = GRIP_EDGE
    return [
        (QRect(edge, 0, max(0, width - 2 * edge), edge), Qt.TopEdge),
        (QRect(edge, height - edge, max(0, width - 2 * edge), edge),
         Qt.BottomEdge),
        (QRect(0, edge, edge, max(0, height - 2 * edge)), Qt.LeftEdge),
        (QRect(width - edge, edge, edge, max(0, height - 2 * edge)),
         Qt.RightEdge),
        (QRect(0, 0, edge, edge), Qt.TopEdge | Qt.LeftEdge),
        (QRect(width - edge, 0, edge, edge), Qt.TopEdge | Qt.RightEdge),
        (QRect(0, height - edge, edge, edge),
         Qt.BottomEdge | Qt.LeftEdge),
        (QRect(width - edge, height - edge, edge, edge),
         Qt.BottomEdge | Qt.RightEdge),
    ]


def edge_at(x: int, y: int, width: int, height: int) -> Qt.Edge | None:
    """Which window edge a point belongs to, if any."""
    for rect, edges in rects_for_grips(width, height):
        if rect.contains(x, y):
            return edges
    return None
