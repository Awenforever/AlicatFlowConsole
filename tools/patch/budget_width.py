
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def _columns(self) -> int:''',
    '''    def _budget_width(self) -> int:
        """Width the panel actually offers, not the width the tiles demand.

        Reading self.width() fed the layout's own result back in: cards forced
        a wide board, the wide board asked for more columns, and one tile grew
        without bound on a maximised window.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                return max(1, widget.viewport().width())
            widget = widget.parentWidget()
        return max(1, self.width())

    def _columns(self) -> int:''')

sub('''        width = self.width()
        if width <= 1:''',
    '''        width = self._budget_width()
        if width <= 1:''')

sub('''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)''',
    '''        gap = self.GRID_GAP
        budget = self._budget_width()
        cell = (budget - (cols - 1) * gap) / max(1, cols)''')
p.write_text(t, encoding='utf-8')
print('columns and cells now come from the viewport budget')
