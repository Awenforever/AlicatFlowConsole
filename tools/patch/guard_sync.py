
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''    def _sync_grid_heights(self, cols: int) -> None:
        """Let grid cards grow with the panel instead of only widening."""
        gap = self.GRID_GAP'''
assert old in t, 'sync head'
new = '''    def _sync_grid_heights(self, cols: int) -> None:
        """Let grid cards grow with the panel instead of only widening."""
        # Setting a card's width re-enters this method through the layout's
        # resize event; without the guard the recursion ends in a stack
        # overflow (seen as exit code 0xC00000FD).
        if getattr(self, "_syncing_grid", False):
            return
        self._syncing_grid = True
        try:
            self._sync_grid_heights_inner(cols)
        finally:
            self._syncing_grid = False

    def _sync_grid_heights_inner(self, cols: int) -> None:
        gap = self.GRID_GAP'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('re-entrancy guard added')
