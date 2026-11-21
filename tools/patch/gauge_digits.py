
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        unit_top = h - int(round(19 * self.scale))
        if negative:
            painter.drawText(QRectF(digits_left - sign_w, unit_top - 30,
                                    sign_w, 30),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - 30,
                                digits_w, 30),
                         Qt.AlignCenter, actual_text)'''
assert old in t, 'digits anchor'
new = '''        unit_top = h - int(round(19 * self.scale))
        # The reading sits in a box that grows with the dial: a fixed 30 px
        # box clipped the glyphs once the font passed ~22 px, which is why a
        # large tile showed bracket-like fragments instead of digits.
        digits_h = int(round(30 * self.scale))
        if negative:
            painter.drawText(QRectF(digits_left - sign_w,
                                    unit_top - digits_h, sign_w, digits_h),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - digits_h,
                                digits_w, digits_h),
                         Qt.AlignCenter, actual_text)'''
t = t.replace(old, new, 1)

old2 = '''        painter.drawText(QRectF(0, unit_top, w, 15), Qt.AlignCenter, self.unit)'''
assert old2 in t, 'unit anchor'
new2 = '''        painter.drawText(QRectF(0, unit_top, w, int(round(15 * self.scale))),
                         Qt.AlignCenter, self.unit)'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gauge reading box scales with the dial')
