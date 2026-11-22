
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

start = t.index('    def _place_grid_right(self) -> None:')
end = t.index('    def _place_alert_overlay(self) -> None:')
new = '''    def _place_grid_right(self) -> None:
        """Place the mini dial by its painted edge, not by its widget box.

        A 240-degree dial paints down to about 0.98 of the widget height (the
        arc ends at sin(60) below the centre), so comparing the widget bottom
        with the label top measured a distance nobody can see.  This places
        the painted arc ends a fixed visual gap above the full-scale text.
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
        bottom = gauge.y() + gauge.height()
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.grid_range.setGeometry(rect.x(), bottom - range_h,
                                    rect.width(), range_h)
        metrics = self.grid_range.fontMetrics()
        text_top = bottom - range_h + (range_h - metrics.height()) // 2

        visual_gap = max(3, int(round(4 * s)))
        available = max(1, text_top - rect.y() - visual_gap)
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)), available))
        width = max(1, rect.width())
        short = min(width, mini_h)
        # centre y = 0.58h, arc end = centre + 0.46*min(w,h)*sin(60)
        painted_bottom = 0.58 * mini_h + 0.46 * short * 0.8660254
        top = int(round(text_top - visual_gap - painted_bottom))
        top = max(rect.y(), min(top, text_top - visual_gap - 8))
        self.mini.setGeometry(rect.x(), top, width, mini_h)
        # The label stays on top: if a future scale makes the two meet, the
        # text must win.
        self.mini.raise_()
        self.grid_range.raise_()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('dial placed by painted edge')
