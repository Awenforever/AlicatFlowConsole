
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# native maximize, but Windows is told the work area is the maximised rect
sub('alicat_console/ui/main_window.py',
    '''    def maximize_to_work_area(self) -> None:''',
    '''    def nativeEvent(self, event_type, message):  # noqa: N802 - Qt API
        """Pin a native maximise to the work area, not the raw screen.

        showMaximized() on a frameless window lands at (0,0) and puts the
        custom title bar underneath a shell dock's top bar.  WM_GETMINMAXINFO
        is the only place where the maximised rectangle can be corrected
        while the window stays in the native maximised state.
        """
        if event_type != b"windows_generic_MSG":
            return super().nativeEvent(event_type, message)
        import ctypes
        from ctypes import wintypes

        class MINMAXINFO(ctypes.Structure):
            _fields_ = [
                ("ptReserved", wintypes.POINT),
                ("ptMaxSize", wintypes.POINT),
                ("ptMaxPosition", wintypes.POINT),
                ("ptMinTrackSize", wintypes.POINT),
                ("ptMaxTrackSize", wintypes.POINT),
            ]

        msg = wintypes.MSG.from_address(int(message))
        if msg.message != 0x0024:  # WM_GETMINMAXINFO
            return super().nativeEvent(event_type, message)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return super().nativeEvent(event_type, message)
        available = screen.availableGeometry()
        full = screen.geometry()
        info = ctypes.cast(msg.lParam, ctypes.POINTER(MINMAXINFO)).contents
        info.ptMaxPosition.x = available.left() - full.left()
        info.ptMaxPosition.y = available.top() - full.top()
        info.ptMaxSize.x = available.width()
        info.ptMaxSize.y = available.height()
        return True, 0

    def maximize_to_work_area(self) -> None:''')

# the app opens natively maximised again; the handler fixes the rectangle
t = read('alicat_console/app.py')
t = t.replace('''    window.show()
    window.maximize_to_work_area()''', '''    window.showMaximized()''')
write('alicat_console/app.py', t)
print('native maximise pinned to the work area')
