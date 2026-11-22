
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


# 1. maximise to the work area (MyDockFinder reserves part of the screen)
sub('alicat_console/ui/main_window.py',
    '''    def _toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()''',
    '''    def _toggle_maximized(self) -> None:
        # Maximise to the *work area*, not to the raw screen: shell docks
        # (MyDockFinder and friends) publish a smaller available geometry and
        # every native window respects it.
        screen = self.screen() or QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        if getattr(self, "_custom_max", False):
            self._custom_max = False
            if getattr(self, "_pre_max_rect", None) is not None:
                self.setGeometry(self._pre_max_rect)
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(False)
            return
        if available is not None:
            self._pre_max_rect = self.geometry()
            self._custom_max = True
            self.setGeometry(available)
            if getattr(self, "_title_bar", None) is not None:
                self._title_bar.set_maximized(True)''')

# 2. cap the grid cell so a very wide panel cannot produce huge tiles
sub('alicat_console/ui/main_window.py',
    '''        cell = (budget - (cols - 1) * gap) / max(1, cols)''',
    '''        cell = (budget - (cols - 1) * gap) / max(1, cols)
        # A tile wider than this stops reading as a card; the panel switches
        # to the list view instead (see DevicePanel.LIST_AUTO_WIDTH).
        cell = min(cell, self.MAX_CELL_W)''')

sub('alicat_console/ui/main_window.py',
    '''    GRID_COLS = 2''',
    '''    GRID_COLS = 2
    MAX_CELL_W = 520''')

# 3. scale follows the target cell, and reacts to smaller steps
sub('alicat_console/ui/main_window.py',
    '''            if hasattr(card, "set_ui_scale"):
                new_scale = max(0.85, min(2.6, card.width() / self.DESIGN_W))
                # Re-applying the stylesheets on every splitter move was the
                # stutter: only a real change of scale is worth the work.
                if abs(getattr(card, "_applied_scale", 0.0) - new_scale) > 0.02:
                    card._applied_scale = new_scale
                    card.set_ui_scale(new_scale)''',
    '''            if hasattr(card, "set_ui_scale"):
                # From the target cell, not the card's current width: the old
                # order painted new-sized tiles with the previous scale, which
                # read as "the contents shrink, then grow".
                new_scale = scale
                if abs(getattr(card, "_applied_scale", 0.0) - new_scale) > 0.005:
                    card._applied_scale = new_scale
                    card.set_ui_scale(new_scale)''')

# 4. the scan table never had grid lines
sub('alicat_console/ui/dialogs.py',
    '''        self.device_table = QTableWidget(0, 11)''',
    '''        self.device_table = QTableWidget(0, 11)
        self.device_table.setShowGrid(False)''')

# 5. after a splitter drag, re-check the automatic view switch
sub('alicat_console/ui/main_window.py',
    '''        try:
            board._apply_pending_columns()
            board._enforce_grid_geometry()
            board.updateGeometry()''',
    '''        try:
            board._apply_pending_columns()
            board._enforce_grid_geometry()
            board.updateGeometry()
            self._update_panel_controls(self.device_panel.width())''')
print('maximise, cap, scale order, scan grid, auto view')
