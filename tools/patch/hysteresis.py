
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


# 1. room helper + hysteresis constants
sub('alicat_console/ui/main_window.py',
    '''    def _grid_cannot_fit_two_rows(self) -> bool:
        """True when the panel is too short for a second row of tiles."""
        board = getattr(self, "card_board", None)
        if board is None or len(board.cards) <= 2:
            return False
        scroll = board.parentWidget()
        while scroll is not None and not isinstance(scroll, QScrollArea):
            scroll = scroll.parentWidget()
        if scroll is None:
            return False
        budget = max(1, board._budget_width())
        cell = min((budget - board.GRID_GAP) / 2.0, board.MAX_CELL_W)
        tile = cell * board.DESIGN_H / board.DESIGN_W
        return 2 * tile + board.GRID_GAP > scroll.viewport().height()''',
    '''    HEIGHT_HYSTERESIS = 28

    def _grid_height_room(self) -> float:
        """Pixels left over when two rows are laid out (negative = too tall)."""
        board = getattr(self, "card_board", None)
        if board is None or len(board.cards) <= 2:
            return 10_000.0
        scroll = board.parentWidget()
        while scroll is not None and not isinstance(scroll, QScrollArea):
            scroll = scroll.parentWidget()
        if scroll is None:
            return 10_000.0
        budget = max(1, board._budget_width())
        cell = min((budget - board.GRID_GAP) / 2.0, board.MAX_CELL_W)
        tile = cell * board.DESIGN_H / board.DESIGN_W
        return scroll.viewport().height() - (2 * tile + board.GRID_GAP)

    def _grid_cannot_fit_two_rows(self) -> bool:
        return self._grid_height_room() < 0

    def _grid_fits_with_margin(self) -> bool:
        return self._grid_height_room() > self.HEIGHT_HYSTERESIS''')

# 2. symmetric switch with hysteresis
sub('alicat_console/ui/main_window.py',
    '''        # Falling back to the list when the height cannot hold two rows is not
        # a preference: it applies even to a manually chosen grid.
        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):
            self._set_view_mode("list", adjust_width=False)
            return''',
    '''        # Falling back to the list when the height cannot hold two rows is not
        # a preference.  The return trip needs a dead band, otherwise a window
        # sitting exactly on the threshold flips back and forth on every pixel.
        if (self.cfg.ui_view_mode == "list"
                and getattr(self, "_auto_list_for_height", False)
                and self._grid_fits_with_margin()):
            self._auto_list_for_height = False
            self._set_view_mode("grid", adjust_width=False, auto=True)
            return
        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):
            self._auto_list_for_height = True
            self._set_view_mode("list", adjust_width=False, auto=True)
            return''')

# 3. _set_view_mode remembers whether the change was automatic
sub('alicat_console/ui/main_window.py',
    '''    def _set_view_mode(self, mode: str, adjust_width: bool = False,
                       persist: bool = True) -> None:''',
    '''    def _set_view_mode(self, mode: str, adjust_width: bool = False,
                       persist: bool = True, auto: bool = False) -> None:''')

sub('alicat_console/ui/main_window.py',
    '''        mode = "grid" if mode == "grid" else "list"
        changed = mode != self.cfg.ui_view_mode''',
    '''        mode = "grid" if mode == "grid" else "list"
        if not auto:
            # A deliberate choice clears the automatic-fallback state.
            self._auto_list_for_height = False
        changed = mode != self.cfg.ui_view_mode''')
print('height hysteresis wired')
