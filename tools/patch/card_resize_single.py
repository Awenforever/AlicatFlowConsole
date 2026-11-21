
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._place_status_badge()

'''
assert old in t, 'stale resize anchor'
t = t.replace(old, '', 1)

old2 = '''        self._sync_border_geometry()
        self._place_grid_right()
        self._place_alert_overlay()'''
assert old2 in t, 'sync anchor'
new2 = '''        self._sync_border_geometry()
        self._place_status_badge()
        self._place_grid_right()
        self._place_alert_overlay()'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('single card resizeEvent now owns badge, border and overlays')
