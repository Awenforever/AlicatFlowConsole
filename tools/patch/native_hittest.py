
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''from .titlebar import (GRIP_EDGE, TITLE_BAR_HEIGHT, ResizeGrip, TitleBar,
                       rects_for_grips, title_bar_enabled)''',
    '''from .titlebar import (GRIP_EDGE, TITLE_BAR_HEIGHT, ResizeGrip, TitleBar,
                       edge_at, rects_for_grips, title_bar_enabled)''')

sub('''    def _create_grips(self) -> None:''',
    '''    _HIT_TEST = {
        "top": 12, "bottom": 15, "left": 10, "right": 11,
        "topleft": 13, "topright": 14, "bottomleft": 16, "bottomright": 17,
    }

    def nativeEvent(self, event_type, message):  # noqa: N802 - Qt API
        """Let Windows resize a frameless window at its edges.

        Handing out HTLEFT/HTRIGHT/... gives the standard resize cursor and a
        real OS drag; a transparent child widget cannot do that reliably.
        """
        try:
            if (getattr(self, "_title_bar", None) is not None
                    and not self.isMaximized() and not self.isFullScreen()):
                import ctypes
                from ctypes import wintypes

                msg = ctypes.cast(
                    int(message),
                    ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == 0x0084:  # WM_NCHITTEST
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    local = self.mapFromGlobal(QPoint(x, y))
                    edges = edge_at(local.x(), local.y(),
                                    self.width(), self.height())
                    if edges is not None:
                        key = ""
                        if edges & Qt.TopEdge:
                            key += "top"
                        if edges & Qt.BottomEdge:
                            key += "bottom"
                        if edges & Qt.LeftEdge:
                            key += "left"
                        if edges & Qt.RightEdge:
                            key += "right"
                        code = self._HIT_TEST.get(key)
                        if code:
                            return True, code
        except Exception:
            pass
        return super().nativeEvent(event_type, message)

    def _create_grips(self) -> None:''')
p.write_text(t, encoding='utf-8')
print('native edge hit-test added')
