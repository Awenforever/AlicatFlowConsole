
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


# 1. no more blur from an arbitrary fractional factor: snap to quarter steps
sub('alicat_console/app.py',
    '''    return max(0.9, min(1.6, value))''',
    '''    value = max(0.9, min(1.6, value))
    # Quarter steps keep the device-pixel ratio on a value the rasteriser can
    # land on; 1.33 blurred text and hairlines noticeably.
    return round(value * 4) / 4.0''')

sub('alicat_console/ui/dialogs.py',
    '''        self.scale_value.setSingleStep(0.05)''',
    '''        self.scale_value.setSingleStep(0.25)''')

sub('alicat_console/ui/dialogs.py',
    '''        box.addWidget(QLabel("界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度计算。"))''',
    '''        box.addWidget(QLabel("界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数（1.25 / 1.5 最清晰）。"))''')

# 2. the scan dialog is invisible until its final geometry is in place
sub('alicat_console/ui/dialogs.py',
    '''        self.resize(1120, 620)
        self.setMinimumSize(1120, 620)
        self.setModal(True)''',
    '''        self.resize(1120, 620)
        self.setMinimumSize(1120, 620)
        self.setModal(True)
        # Windows paints the native frame once at the platform default size
        # before Qt's resize lands; that frame is the tiny titled box seen on
        # the scan click.  Stay invisible until the final geometry exists.
        self.setWindowOpacity(0.0)''')

sub('alicat_console/ui/dialogs.py',
    '''    def exec(self) -> int:  # noqa: N802 - Qt API''',
    '''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, lambda: self.setWindowOpacity(1.0))

    def exec(self) -> int:  # noqa: N802 - Qt API''')

# 3. the grid follows the splitter without rebuilding on every mouse move
sub('alicat_console/ui/main_window.py',
    '''            if card.width() != width:
                card.setFixedWidth(width)''',
    '''            if card.width() != width:
                card.setFixedWidth(width)''')

sub('alicat_console/ui/main_window.py',
    '''            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(max(0.85, min(2.6, card.width()
                                             / self.DESIGN_W)))''',
    '''            if hasattr(card, "set_ui_scale"):
                new_scale = max(0.85, min(2.6, card.width() / self.DESIGN_W))
                # Re-applying the stylesheets on every splitter move was the
                # stutter: only a real change of scale is worth the work.
                if abs(getattr(card, "_applied_scale", 0.0) - new_scale) > 0.02:
                    card._applied_scale = new_scale
                    card.set_ui_scale(new_scale)''')

sub('alicat_console/ui/main_window.py',
    '''    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.mode == "grid":
            self._sync_grid_heights(self._columns())
            if self._columns() != self._grid_cols:
                self._wire_pending_cols = self._columns()
                self._grid_relayout.start()''',
    '''    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.mode == "grid":
            cols = self._columns()
            if getattr(self, "_splitter_dragging", False):
                # While the operator drags the divider only the cell size
                # changes; re-ordering tiles mid-drag is what made them blink.
                self._sync_grid_heights(cols)
                return
            self._sync_grid_heights(cols)
            if cols != self._grid_cols:
                self._wire_pending_cols = cols
                self._grid_relayout.start()''')
print('blur, flash, drag throttling patched')
