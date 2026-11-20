
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''        badge.adjustSize()
        right = anchor.mapTo(self, QPoint(anchor.width(), 0)).x()
        top = anchor.mapTo(self, QPoint(0, anchor.height())).y() + 2
        badge.move(max(0, right - badge.width()), top)
        badge.raise_()''',
    '''        if anchor.width() <= 0:
            return          # the layout has not run yet
        badge.adjustSize()
        pos = anchor.mapTo(self, QPoint(0, 0))
        right = pos.x() + anchor.width()
        top = pos.y() + anchor.height() + 2
        badge.move(max(0, right - badge.width()), top)
        badge.raise_()''')

sub('''        self.status_badge.setVisible(True)
        if self.is_grid:
            self._place_status_badge()''',
    '''        self.status_badge.setVisible(True)
        if self.is_grid:
            # Geometry is only final after the event loop has laid the row out.
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)''')
p.write_text(t, encoding='utf-8')
print('badge placement waits for layout')
