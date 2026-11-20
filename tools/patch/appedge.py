
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''        self.setMenuWidget(bar)
        self._title_bar = bar''',
    '''        self.setMenuWidget(bar)
        self._title_bar = bar
        # A window-level filter catches an edge press even when the widget
        # under the pointer is a card or the table.
        QApplication.instance().installEventFilter(self)''')

sub('''    def moveEvent(self, event) -> None:  # noqa: N802 - Qt naming''',
    '''    def eventFilter(self, obj, event):  # noqa: N802 - Qt API
        if getattr(self, "_title_bar", None) is None:
            return super().eventFilter(obj, event)
        try:
            if not isinstance(obj, QWidget) or obj.window() is not self:
                return super().eventFilter(obj, event)
            if self.isMaximized() or self.isFullScreen():
                return super().eventFilter(obj, event)
            kind = event.type()
            if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress):
                return super().eventFilter(obj, event)
            pos = obj.mapTo(self, event.position().toPoint())
            edges = edge_at(pos.x(), pos.y(), self.width(), self.height())
            if edges is None:
                return super().eventFilter(obj, event)
            if kind == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    handle = self.windowHandle()
                    if handle is not None and hasattr(handle,
                                                      "startSystemResize"):
                        handle.startSystemResize(edges)
                        return True
                return super().eventFilter(obj, event)
            self.setCursor(self._edge_cursor(edges))
            return False
        except Exception:
            return super().eventFilter(obj, event)

    @staticmethod
    def _edge_cursor(edges):
        horizontal = bool(edges & Qt.LeftEdge) or bool(edges & Qt.RightEdge)
        vertical = bool(edges & Qt.TopEdge) or bool(edges & Qt.BottomEdge)
        if horizontal and vertical:
            same_side = bool(edges & Qt.TopEdge) == bool(edges & Qt.LeftEdge)
            return Qt.SizeFDiagCursor if same_side else Qt.SizeBDiagCursor
        return Qt.SizeHorCursor if horizontal else Qt.SizeVerCursor

    def moveEvent(self, event) -> None:  # noqa: N802 - Qt naming''')
p.write_text(t, encoding='utf-8')
print('application-level edge filter added')
