
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, count)


sub('''from .card_metrics import CardMetrics''',
    '''from .card_metrics import CardMetrics
from .titlebar import (GRIP_EDGE, TITLE_BAR_HEIGHT, ResizeGrip, TitleBar,
                       rects_for_grips, title_bar_enabled)''')

sub('''        self.setWindowTitle(f"  Alicat 多气体工况控制台 · v{__version__}")''',
    '''        self.setWindowTitle(f"  Alicat 多气体工况控制台 · v{__version__}")
        self._install_window_chrome()''')

# the chrome: custom caption, frameless flag and resize grips
sub('''    def _build_ui(self) -> None:''',
    '''    def _install_window_chrome(self) -> None:
        """Swap the native caption for the app's own macOS-style bar."""
        self._title_bar = None
        self._grips: list = []
        if not title_bar_enabled():
            return
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        bar = TitleBar(f"Alicat 多气体工况控制台", f"v{__version__}", self)
        bar.close_requested.connect(self.close)
        bar.minimize_requested.connect(self.showMinimized)
        bar.maximize_requested.connect(self._toggle_maximized)
        self.setMenuWidget(bar)
        self._title_bar = bar
        # Keep the in-app masthead hidden: the custom bar is the caption now.
        self._apply_title_styles()

    def _apply_title_styles(self) -> None:
        if getattr(self, "_title_bar", None) is None:
            return
        self._title_bar.setStyleSheet(
            "QWidget#titleBar { background:#F7F8FA;"
            " border-bottom:1px solid #E4E7EC; }"
            "QLabel#titleBarText { color:#344054; font-size:13px;"
            " font-weight:600; }"
            "QLabel#titleBarSubtitle { color:#98A2B3; font-size:11px; }")

    def _toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _sync_window_chrome(self) -> None:
        bar = getattr(self, "_title_bar", None)
        if bar is not None:
            bar.set_maximized(self.isMaximized())
            bar.setFixedHeight(TITLE_BAR_HEIGHT)
        if not getattr(self, "_grips", None):
            self._grips = []
            for _rect, edges in rects_for_grips(1, 1):
                grip = ResizeGrip(self, edges, self)
                grip.setGeometry(0, 0, 0, 0)
                self._grips.append(grip)
        if self.isMaximized() or self.isFullScreen():
            for grip in self._grips:
                grip.hide()
            return
        for grip, (rect, _edges) in zip(self._grips,
                                        rects_for_grips(self.width(),
                                                        self.height())):
            grip.setGeometry(rect)
            grip.show()
            grip.raise_()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._sync_window_chrome()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            self._sync_window_chrome()

    def _build_ui(self) -> None:''')
p.write_text(t, encoding='utf-8')
print('window chrome wired')
