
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


# C. the drag grip must be exactly as tall as the two buttons beside it
sub('alicat_console/ui/main_window.py',
    '''        drag = get("drag_handle")
        if drag is not None:
            drag.set_scale(m.drag_handle / 18.0)''',
    '''        drag = get("drag_handle")
        if drag is not None:
            # Same box as the settings/source buttons: the grip used its own
            # 18 px base and read as four pixels shorter at large scales.
            drag.set_scale(m.action_btn / 18.0)''')

sub('alicat_console/ui/main_window.py',
    '''        self.source_btn.setIconSize(QSize(15, 15))
        self.source_btn.setIconSize(QSize(15, 15))''',
    '''        self.source_btn.setIconSize(QSize(15, 15))''')

# B. list view when two grid rows no longer fit vertically
sub('alicat_console/ui/main_window.py',
    '''        if self.cfg.ui_view_mode == "list" and width < self.GRID_AUTO_WIDTH:''',
    '''        if (self.cfg.ui_view_mode == "grid"
                and not getattr(self.cfg, "ui_view_mode_manual", False)
                and self._grid_cannot_fit_two_rows()):
            self._set_view_mode("list", adjust_width=False)
            return
        if self.cfg.ui_view_mode == "list" and width < self.GRID_AUTO_WIDTH:''')

sub('alicat_console/ui/main_window.py',
    '''    def _update_panel_controls(self, width: int) -> None:''',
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
        return 2 * tile + board.GRID_GAP > scroll.viewport().height()

    def _update_panel_controls(self, width: int) -> None:''')
print('grip size and height-based list switch')
