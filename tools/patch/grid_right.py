
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

start = t.index('    def _place_grid_right(self) -> None:')
end = t.index('    def _place_alert_overlay(self) -> None:')
new = '''    def _place_grid_right(self) -> None:
        """Stack the mini dial above the full-scale value, inside the slot.

        The two used to be placed against the same bottom line, so the needle
        swept through the "500 sccm" label once the card grew.  Now the dial
        owns the upper part of the slot and the label the lower part, with a
        scaled gap between them; neither can overlap the other.
        """
        slot = getattr(self, "_right_slot", None)
        gauge = getattr(self, "gauge", None)
        if slot is None or gauge is None or not self.is_grid:
            return
        rect = slot.geometry()
        if rect.width() <= 0 or gauge.height() <= 0:
            return
        s = getattr(self, "_ui_scale", 1.0)
        gap = max(2, int(round(3 * s)))
        range_h = max(12, int(round(15 * s)))
        bottom = gauge.y() + gauge.height()
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.grid_range.setGeometry(rect.x(), bottom - range_h,
                                    rect.width(), range_h)
        available = max(1, rect.height() - range_h - gap)
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)), available))
        self.mini.setGeometry(rect.x(), bottom - range_h - gap - mini_h,
                              rect.width(), mini_h)
        self.grid_range.raise_()
        self.mini.raise_()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('grid right column no longer overlaps')
