
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def _place_grid_right(self) -> None:')
end = t.index('    def _place_alert_overlay(self) -> None:')
new = '''    def _place_grid_right(self) -> None:
        """Dial on top of the slot, its label hung directly under the widget.

        The label is anchored to the dial's own bottom edge, not to the slot
        bottom: an earlier version placed both against separate references and
        left a gap that grew with the card.
        """
        slot = getattr(self, "_right_slot", None)
        gauge = getattr(self, "gauge", None)
        if slot is None or gauge is None or not self.is_grid:
            return
        rect = slot.geometry()
        if rect.width() <= 0 or gauge.height() <= 0:
            return
        s = getattr(self, "_ui_scale", 1.0)
        range_h = max(12, int(round(16 * s)))
        width = max(1, rect.width())
        bottom = gauge.y() + gauge.height()
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)),
                                            bottom - rect.y() - range_h - 2))
        top = bottom - range_h - mini_h - 1
        self.mini.setGeometry(rect.x(), top, width, mini_h)
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.grid_range.setGeometry(rect.x(), top + mini_h + 1, width, range_h)
        self.mini.raise_()
        self.grid_range.raise_()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('label anchored to the dial widget')
