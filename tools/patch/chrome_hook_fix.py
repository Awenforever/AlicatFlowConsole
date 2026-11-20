
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, count)


# remove the shadowed duplicate I added
sub('''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming''',
    '''    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming''')

# hook the chrome into the real resize handler
sub('''        if getattr(self, "_panel_view_timer", None) is not None and self.isVisible():
            self._schedule_panel_view_check()

    def _end_panel_resize(self) -> None:''',
    '''        if getattr(self, "_panel_view_timer", None) is not None and self.isVisible():
            self._schedule_panel_view_check()
        if getattr(self, "_title_bar", None) is not None:
            self._sync_window_chrome()

    def _end_panel_resize(self) -> None:''')
p.write_text(t, encoding='utf-8')
print('chrome hooked into the real handlers')
