
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''    def _sync_grid_heights(self, cols: int) -> None:
        """Let grid cards grow with the panel instead of only widening."""
        gap = self.GRID_GAP'''
assert old in t, 'sync head'
new = '''    def _sync_grid_heights(self, cols: int) -> None:
        """Keep every tile at the design aspect ratio, whatever the panel does."""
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

old2 = '''        for card in self.cards.values():
            if card.height() != height:
                card.set_grid_height(height)'''
assert old2 in t, 'loop anchor'
new2 = '''        for card in self.cards.values():
            # Width and height come from the same cell number, so the tile is
            # always the same rectangle, only bigger or smaller.
            if card.width() != int(round(cell)):
                card.setFixedWidth(int(round(cell)))
            if card.height() != height:
                card.set_grid_height(height)'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('ratio lock applied to the clean tree')
