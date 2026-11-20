
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# grips log their presses when the layout flag is armed
p = ROOT / 'alicat_console' / 'ui' / 'titlebar.py'
t = p.read_text(encoding='utf-8')
old = '''    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None and hasattr(handle, "startSystemResize"):
                handle.startSystemResize(self._edges)
                event.accept()
                return
        super().mousePressEvent(event)'''
assert old in t, 'grip anchor'
new = '''    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._note_press()
            handle = self._window.windowHandle()
            if handle is not None and hasattr(handle, "startSystemResize"):
                handle.startSystemResize(self._edges)
                event.accept()
                return
        super().mousePressEvent(event)

    def _note_press(self) -> None:
        """Leave a trace when the debug flag is armed (acceptance runs)."""
        try:
            from ..config import app_data_dir

            flag = app_data_dir() / "layout_debug.flag"
            if not flag.exists():
                return
            with (app_data_dir() / "grip_press.log").open("a",
                                                           encoding="utf-8") as fh:
                fh.write(f"{int(self._edges)}\n")
        except OSError:
            pass'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# keep the grips above the content after the window moves, too
p2 = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t2 = p2.read_text(encoding='utf-8')
old2 = '''    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming'''
assert old2 in t2, 'change anchor'
new2 = '''    def moveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().moveEvent(event)
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming'''
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding='utf-8')
print('grips trace presses and re-raise after moves')
