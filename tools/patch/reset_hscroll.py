
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def _budget_width(self) -> int:''',
    '''    def _reset_horizontal_scroll(self) -> None:
        """A tile that was focused can leave the hidden h-scroll off-centre.

        The scroll bar is hidden (the grid is meant to fit the panel), so an
        offset is invisible in the UI but shows up as one tile at the far right
        with blank space to its left.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                widget.horizontalScrollBar().setValue(0)
                return
            widget = widget.parentWidget()

    def _budget_width(self) -> int:''')

sub('''        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()''',
    '''        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()
        if self.mode == "grid":
            self._reset_horizontal_scroll()
            QTimer.singleShot(0, self._reset_horizontal_scroll)''')
p.write_text(t, encoding='utf-8')
print('grid resets the hidden horizontal scroll')
