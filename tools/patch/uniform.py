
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


# one place computes the exact cell geometry for every tile
sub('alicat_console/ui/main_window.py',
    '''    def add_card(self, card: "DeviceCard") -> None:''',
    '''    def _enforce_grid_geometry(self) -> None:
        """Give every tile the same cell geometry, whatever just happened.

        The layout plus the drag animation could leave a tile at a different
        size or a few pixels lower than its neighbours (the operator saw two
        columns with different card sizes).  After any relayout this stamps
        the exact rectangle for every index, so a tile can never drift.
        """
        if self.mode != "grid":
            return
        cols = max(1, self._grid_cols or self._columns())
        gap = self.GRID_GAP
        budget = self._budget_width()
        cell = int(round((budget - (cols - 1) * gap) / max(1, cols)))
        if cell <= 0:
            return
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        for index, device_id in enumerate(self._order):
            card = self.cards.get(device_id)
            if card is None:
                continue
            row, col = divmod(index, cols)
            card.setGeometry(col * (cell + gap), row * (height + gap),
                             cell, height)

    def add_card(self, card: "DeviceCard") -> None:''')

sub('alicat_console/ui/main_window.py',
    '''        if self.mode == "grid":
            self._reset_horizontal_scroll()
            QTimer.singleShot(0, self._reset_horizontal_scroll)
        if animate and len(self.cards) > 1:''',
    '''        if self.mode == "grid":
            self._reset_horizontal_scroll()
            QTimer.singleShot(0, self._reset_horizontal_scroll)
            self._enforce_grid_geometry()
        if animate and len(self.cards) > 1:''')

sub('alicat_console/ui/main_window.py',
    '''    def _finish_animation(self) -> None:
        self._anim_group = None
        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()''',
    '''    def _finish_animation(self) -> None:
        self._anim_group = None
        self._layout.setEnabled(True)
        self._layout.activate()
        self._enforce_grid_geometry()
        self.updateGeometry()''')
print('uniform grid geometry enforced')
