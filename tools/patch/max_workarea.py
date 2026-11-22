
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


# public maximise that honours the work area
sub('alicat_console/ui/main_window.py',
    '''    def _fit_to_work_area(self) -> None:''',
    '''    def maximize_to_work_area(self) -> None:
        """Maximise inside the available area, not the raw screen.

        Qt's showMaximized() fills the whole screen for a frameless window,
        which puts our title bar underneath a shell dock's top bar.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        self._pre_max_rect = self.geometry()
        self._custom_max = True
        self.setGeometry(screen.availableGeometry())
        if getattr(self, "_title_bar", None) is not None:
            self._title_bar.set_maximized(True)

    def _fit_to_work_area(self) -> None:''')

# the app opens with the work-area maximise instead of showMaximized()
t = read('alicat_console/app.py')
t = t.replace('''    window.showMaximized()''',
              '''    window.show()
    window.maximize_to_work_area()''')
write('alicat_console/app.py', t)
print('app maximises inside the work area')
