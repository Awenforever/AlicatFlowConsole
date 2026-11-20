
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\titlebar.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        self._drag_origin: QPoint | None = None''',
    '''        self._drag_origin: QPoint | None = None
        self._press_global: QPoint | None = None
        self._move_started = False''')

sub('''    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            window = self.window()
            handle = window.windowHandle()
            if handle is not None and hasattr(handle, "startSystemMove"):
                handle.startSystemMove()
                event.accept()
                return
            self._drag_origin = event.globalPosition().toPoint() - window.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPosition().toPoint()
                               - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)''',
    '''    def mousePressEvent(self, event) -> None:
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
        super().mouseReleaseEvent(event)''')
p.write_text(t, encoding='utf-8')
print('drag waits for movement; double-click survives')
