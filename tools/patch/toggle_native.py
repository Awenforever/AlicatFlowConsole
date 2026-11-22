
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


sub('alicat_console/ui/main_window.py',
    '''    def _toggle_maximized(self) -> None:
        # Maximise to the *work area*, not to the raw screen: shell docks
        # (MyDockFinder and friends) publish a smaller available geometry and
        # every native window respects it.
        screen = self.screen() or QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        if getattr(self, "_custom_max", False):
            self._custom_max = False
            if getattr(self, "_pre_max_rect", None) is not None:
                self.setGeometry(self._pre_max_rect)
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(False)
            return
        if available is not None:
            self._pre_max_rect = self.geometry()
            self._custom_max = True
            self.setGeometry(available)
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(True)''',
    '''    def _toggle_maximized(self) -> None:
        # Native maximise: Windows keeps the window in the maximised state and
        # places it below the shell dock's top bar once the window has been
        # shown.  Custom geometry left the window "normal" (rounded corners,
        # and shell decorations reappeared).
        if self.isMaximized():
            self.showNormal()
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(False)
        else:
            self.showMaximized()
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(True)''')
print('toggle uses native maximise')
