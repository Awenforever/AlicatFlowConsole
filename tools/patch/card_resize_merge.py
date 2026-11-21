
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

# drop the shadowing resizeEvent I added and merge its body into the real one
start = t.index('''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if getattr(self, "is_grid", False) and self.width() > 0:''')
end = t.index('    def set_grid_height(self, height: int) -> None:', start)
t = t[:start] + t[end:]

old = '''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        # One handler only: a second resizeEvent definition used to shadow the
        # border sync, which left the hover/edit ring at the old size.
        self._sync_border_geometry()
        self._place_grid_right()
        self._place_alert_overlay()'''
assert old in t, 'resize anchor'
new = '''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        # Exactly one resizeEvent may exist in this class: a second definition
        # shadows the first, and the border sync that lives here was the thing
        # that silently stopped running (the ring froze at its old size).
        if getattr(self, "is_grid", False) and self.width() > 0:
            if not getattr(self, "_resizing_metrics", False):
                wanted = max(0.85, min(2.6, self.width() / 300.0))
                if abs(wanted - getattr(self, "_ui_scale", 1.0)) > 0.02:
                    self._resizing_metrics = True
                    try:
                        self._apply_metrics(wanted)
                    finally:
                        self._resizing_metrics = False
        self._sync_border_geometry()
        self._place_grid_right()
        self._place_alert_overlay()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card resize handlers merged')
