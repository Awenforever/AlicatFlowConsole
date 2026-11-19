from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        digits_w = metrics.horizontalAdvance(actual_text)
        digits_left = (w - digits_w) / 2.0
        unit_top = h - int(round(19 * self.scale))
        if negative:
            painter.setPen(QColor("#C0322F"))
            painter.drawText(QRectF(digits_left - sign_w, unit_top - 30,
                                    sign_w, 30),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - 30,
                                digits_w, 30),
                         Qt.AlignCenter, actual_text)'''
assert old in t, 'reading paint anchor'
new = '''        digits_w = metrics.horizontalAdvance(actual_text)
        digits_left = (w - digits_w) / 2.0
        unit_top = h - int(round(19 * self.scale))
        # The reading line box must scale with the type, otherwise the big
        # numbers of a large tile are clipped at both ends.
        line_h = 30.0 * self.scale
        if negative:
            painter.setPen(QColor("#C0322F"))
            painter.drawText(QRectF(digits_left - sign_w, unit_top - line_h,
                                    sign_w, line_h),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - line_h,
                                digits_w, line_h),
                         Qt.AlignCenter, actual_text)'''
t = t.replace(old, new, 1)
old2 = '        painter.drawText(QRectF(0, unit_top, w, 15), Qt.AlignCenter, self.unit)'
assert old2 in t
t = t.replace(old2, '        painter.drawText(QRectF(0, unit_top, w, 15 * self.scale),' + chr(10) + '                         Qt.AlignCenter, self.unit)', 1)
p.write_text(t, encoding='utf-8')
print('reading line box scales with the type')