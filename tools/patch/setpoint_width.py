from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        if getattr(self, "setpoint_box", None) is not None:
            box = self.setpoint_box
            width = max(int(round(48 * s)),
                        box.input.fontMetrics().horizontalAdvance(
                            box.input.text() or "0.000") + 4)'''
assert old in t, 'setpoint width anchor'
new = '''        if getattr(self, "setpoint_box", None) is not None:
            box = self.setpoint_box
            # Measure with the font this scale is about to use: the widget's
            # own metrics are still the pre-scale ones at this point, and the
            # box came out too narrow, clipping the digits.
            probe_font = box.input.font()
            probe_font.setPixelSize(max(1, int(round(15.5 * s))))
            from PySide6.QtGui import QFontMetrics

            measured = QFontMetrics(probe_font).horizontalAdvance(
                box.input.text() or "0.000")
            width = max(int(round(48 * s)), measured + 4)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('setpoint width measured with the scaled font')