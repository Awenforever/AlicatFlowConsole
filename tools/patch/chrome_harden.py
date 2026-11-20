
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
start = t.index('    def _sync_window_chrome(self) -> None:')
end = t.index('    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming')
body = '''    def _create_grips(self) -> None:
        """Build the eight edge strips once; resize only moves them."""
        self._grips = []
        for _rect, edges in rects_for_grips(1, 1):
            grip = ResizeGrip(self, edges, self)
            grip.setGeometry(0, 0, 0, 0)
            self._grips.append(grip)

    def _sync_window_chrome(self) -> None:
        """Keep the caption state and the edge strips in step with the window.

        Guarded against re-entry: this runs from resize/show/state events, and
        creating widgets from inside those events can fire them again.
        """
        if getattr(self, "_syncing_chrome", False):
            return
        bar = getattr(self, "_title_bar", None)
        if bar is None:
            return
        self._syncing_chrome = True
        try:
            bar.set_maximized(self.isMaximized())
            if not getattr(self, "_grips", None):
                self._create_grips()
            if self.isMaximized() or self.isFullScreen():
                for grip in self._grips:
                    grip.hide()
                return
            for grip, (rect, _edges) in zip(
                    self._grips, rects_for_grips(self.width(), self.height())):
                grip.setGeometry(rect)
                grip.show()
                grip.raise_()
        finally:
            self._syncing_chrome = False

'''
t = t[:start] + body + t[end:]
p.write_text(t, encoding='utf-8')
print('chrome sync hardened')
