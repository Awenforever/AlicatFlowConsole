
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

start = t.index('    def _place_grid_right(self) -> None:')
end = t.index('    def _place_alert_overlay(self) -> None:')
new = '''    def _mini_painted_bottom(self) -> int:
        """Lowest painted row of the mini dial, in its own pixels.

        The dial's visible bottom is the needle at 0 %, not the arc: the
        needle points into the lower-left corner and reaches further than the
        track.  Measuring the rendered widget once per size keeps the label
        exactly on that visible edge instead of on a formula that guessed it.
        """
        mini = self.mini
        key = (mini.width(), mini.height())
        cached = getattr(self, "_mini_bottom_cache", None)
        if cached and cached[0] == key:
            return cached[1]
        offset = int(round(0.98 * mini.height()))
        try:
            pix = mini.grab()
            image = pix.toImage()
            dpr = max(1.0, pix.devicePixelRatio())
            lowest = -1
            for y in range(image.height() - 1, -1, -1):
                for x in range(0, image.width(), 2):
                    color = image.pixelColor(x, y)
                    if color.red() + color.green() + color.blue() < 735:
                        lowest = y
                        break
                if lowest >= 0:
                    break
            if lowest > 0:
                offset = int(round(lowest / dpr))
        except Exception:
            pass
        self._mini_bottom_cache = (key, offset)
        return offset

    def _place_grid_right(self) -> None:
        """Place the dial, then hang the label on its visible lower edge."""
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
        width = max(1, rect.width())
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)),
                                            bottom - rect.y() - range_h - 2))
        top = bottom - range_h - mini_h
        self.mini.setGeometry(rect.x(), top, width, mini_h)
        painted = self._mini_painted_bottom()
        text_top = top + painted + 1
        if text_top + range_h > bottom:
            shift = text_top + range_h - bottom
            top = max(rect.y(), top - shift)
            self.mini.setGeometry(rect.x(), top, width, mini_h)
            text_top = top + painted + 1
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.grid_range.setGeometry(rect.x(), text_top, width, range_h)
        self.mini.raise_()
        self.grid_range.raise_()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('label hangs on the measured painted edge')
