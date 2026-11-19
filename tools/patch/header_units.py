from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# the gas button measured at the design size, then multiplied by the zoom
sub('''    def _sync_gas_width(self) -> None:
        """Keep the gas name from being clipped by the card edge."""
        text = self.gas_button.text() or "气体"
        metrics = self.gas_button.fontMetrics()
        self.gas_button.setMinimumWidth(
            max(46, metrics.horizontalAdvance(text) + 22)
        )''',
    '''    def _sync_gas_width(self) -> None:
        """Width in design units, then scaled: the header must not reflow.

        Measuring the live button mixed a scaled font with unscaled padding
        and a menu indicator, so the same card was wider at the small zoom
        than at the large one and everything to its right drifted.
        """
        text = self.gas_button.text() or "气体"
        from PySide6.QtGui import QFont, QFontMetrics

        probe = QFont("Microsoft YaHei UI")
        probe.setPixelSize(17)
        probe.setBold(True)
        design_w = max(54, QFontMetrics(probe).horizontalAdvance(text) + 22)
        s = getattr(self, "_ui_scale", 1.0)
        self.gas_button.setFixedWidth(int(round(design_w * s)))
        self.gas_button.setFixedHeight(int(round(25 * s)))''')

# the grip keeps its design size
sub('        self.drag_handle = DragHandle(self)',
    '''        self.drag_handle = DragHandle(self)
        self._scaled(lambda s: self.drag_handle.setFixedSize(
            self._px(18, s), self._px(18, s)))''')

p.write_text(t, encoding='utf-8')
print('header metrics now derived from design units')