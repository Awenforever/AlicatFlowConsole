
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# thresholds exactly as the baseline had them
sub('''    LIST_AUTO_WIDTH = int(CardBoard.switch_width())
    GRID_AUTO_WIDTH = 610''',
    '''    LIST_AUTO_WIDTH = 610
    GRID_AUTO_WIDTH = 510''')

# window floor back to the baseline
sub('''        # Two design tiles plus the gap are the device column's floor; with
        # the default split this window size guarantees they fit.
        self.setMinimumSize(1300, 720)''',
    '''        self.setMinimumSize(1120, 700)''')

# the tile: width from the cell, height = width * 0.74 -> the ratio the
# baseline already had.  No clamp, because clamping one axis only is what
# squeezed cards.
sub('''    def _sync_grid_heights(self, cols: int) -> None:
        """Keep every tile at the design aspect ratio, whatever the panel does."""
        if getattr(self, "_syncing_grid", False):
            return
        self._syncing_grid = True
        try:
            self._sync_grid_heights_inner(cols)
        finally:
            self._syncing_grid = False

    def _sync_grid_heights_inner(self, cols: int) -> None:
        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        cell = max(self.GRID_CARD_MIN, min(self.GRID_CARD_MAX, cell))   # noqa: E501
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        scale = cell / self.DESIGN_W
        for card in self.cards.values():
            # Width and height come from the same cell number, so the tile is
            # always the same rectangle, only bigger or smaller.
            if card.width() != int(round(cell)):
                card.setFixedWidth(int(round(cell)))
            if card.height() != height:
                card.set_grid_height(height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(scale)''',
    '''    def _sync_grid_heights(self, cols: int) -> None:
        """Size every tile from one cell width, so its ratio never changes."""
        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        width = int(round(cell))
        scale = max(0.90, min(1.18, cell / self.DESIGN_W))
        for card in self.cards.values():
            if card.width() != width:
                card.setFixedWidth(width)
            if card.height() != height:
                card.set_grid_height(height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(scale)''')

p.write_text(t, encoding='utf-8')
print('baseline sizing restored, ratio still locked by construction')
