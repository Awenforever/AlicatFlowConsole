
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# remove the duplicate (dead) showEvent, keep only its timer
sub('''    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._sync_window_chrome()
        QTimer.singleShot(4000, self._dump_layout)

''', '')

# extend the real one
sub('''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not getattr(self, "_layout_restored", False):
            self._layout_restored = True
            self._restore_layout()
        QTimer.singleShot(0, self._balance_splitter)
        QTimer.singleShot(400, self._balance_splitter)
        QTimer.singleShot(900, self._balance_splitter)''',
    '''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not getattr(self, "_layout_restored", False):
            self._layout_restored = True
            self._restore_layout()
        self._sync_window_chrome()
        QTimer.singleShot(0, self._balance_splitter)
        QTimer.singleShot(400, self._balance_splitter)
        QTimer.singleShot(900, self._balance_splitter)
        QTimer.singleShot(4000, self._dump_layout)''')
p.write_text(t, encoding='utf-8')
print('chrome and dump now run from the real showEvent')
