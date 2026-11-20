
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''        if self.mode == "grid":
            self._sync_grid_heights(self._columns())
            # Always re-run the layout once the resize settles: geometry left
            # over from the previous column count is what produced blank gaps
            # and clipped tiles when the window was maximised.
            self._grid_relayout.start()''',
    '''        if self.mode == "grid":
            self._sync_grid_heights(self._columns())
            if self._columns() != self._grid_cols:
                self._wire_pending_cols = self._columns()
                self._grid_relayout.start()''')

sub('''    def _apply_pending_columns(self) -> None:
        self._grid_cols = self._columns()
        self._apply_order()''',
    '''    def _apply_pending_columns(self) -> None:
        cols = self._columns()
        if cols == self._grid_cols:
            return
        self._grid_cols = cols
        self._apply_order()''')
p.write_text(t, encoding='utf-8')
print('relayout kept conditional (no timer loop)')
