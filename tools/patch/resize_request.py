
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    @staticmethod
    def _edge_cursor(edges):''',
    '''    def _request_resize(self, edges) -> bool:
        """Ask the window manager to resize; split out so it can be tested."""
        handle = self.windowHandle()
        if handle is None or not hasattr(handle, "startSystemResize"):
            return False
        handle.startSystemResize(edges)
        return True

    @staticmethod
    def _edge_cursor(edges):''')

sub('''            if kind == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    handle = self.windowHandle()
                    if handle is not None and hasattr(handle,
                                                      "startSystemResize"):
                        handle.startSystemResize(edges)
                        return True
                return super().eventFilter(obj, event)''',
    '''            if kind == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    if self._request_resize(edges):
                        return True
                return super().eventFilter(obj, event)''')
p.write_text(t, encoding='utf-8')
print('resize request extracted')
