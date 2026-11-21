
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
    '''        self._right_slot = QWidget(self)
        self._right_slot.setFixedWidth(60)''',
    '''        self._right_slot = QWidget(self)
        self._right_slot.setFixedWidth(60)
        # The slot is resized by the layout after the card's own resizeEvent,
        # so watching it is the only way to place the dial and its label with
        # final numbers instead of last frame's.
        self._right_slot.installEventFilter(self)''')

sub('alicat_console/ui/main_window.py',
    '''    def _place_grid_right(self) -> None:''',
    '''    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if (obj is getattr(self, "_right_slot", None)
                and event.type() == QEvent.Resize):
            self._place_grid_right()
        return super().eventFilter(obj, event)

    def _place_grid_right(self) -> None:''')
print('right slot watches its own resize')
