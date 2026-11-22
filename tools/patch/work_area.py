
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = '''            # A restored ratio is the operator's own choice: keep the automatic
            # 52/48 balance from overwriting it on the next resize.
            self._splitter_dragged = True
            self._split_balanced_width = self.main_split.width()
            return'''
assert old in t
new = '''            # A restored ratio is the operator's own choice: keep the automatic
            # 52/48 balance from overwriting it on the next resize.
            self._splitter_dragged = True
            self._split_balanced_width = self.main_split.width()
            self._fit_to_work_area()
            return'''
t = t.replace(old, new, 1)

old2 = '''    def show_help(self) -> None:'''
assert old2 in t
helper = '''    def _fit_to_work_area(self) -> None:
        """Keep the window inside the desktop's available area.

        Shell docks (MyDockFinder on invictus) publish a top menu bar in the
        available geometry.  A restored full-screen rect ignores it, so the
        custom title bar ends up underneath the dock bar.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        full = screen.geometry()
        geometry = self.geometry()
        too_big = (geometry.width() >= full.width()
                   and geometry.height() >= full.height())
        outside = (geometry.top() < available.top()
                   or geometry.left() < available.left()
                   or geometry.right() > available.right()
                   or geometry.bottom() > available.bottom())
        if not (too_big or outside):
            return
        self._pre_max_rect = geometry
        self._custom_max = True
        self.setGeometry(available)
        if getattr(self, "_title_bar", None) is not None:
            self._title_bar.set_maximized(True)

    def show_help(self) -> None:'''
t = t.replace(old2, helper, 1)
p.write_text(t, encoding='utf-8')
print('work-area fitting added')
