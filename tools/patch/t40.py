from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '        metrics = painter.fontMetrics()',
    '        sign_w = metrics.horizontalAdvance("-") + 2',
    '        negative = self.actual is not None and self.actual < 0',
    '        magnitude = abs(self.actual) if self.actual is not None else None',
    '        actual_text = _fmt_flow(magnitude)',
    '        block_w = sign_w + metrics.horizontalAdvance(actual_text)',
    '        block_left = (w - block_w) / 2.0',
    '        unit_top = h - int(round(19 * self.scale))',
    '        if negative:',
    '            painter.setPen(QColor("#C0322F"))',
    '            painter.drawText(QRectF(block_left, unit_top - 30, sign_w, 30),',
    '                             Qt.AlignCenter, "-")',
    '            painter.setPen(QColor("#C0322F"))',
    '        painter.drawText(QRectF(block_left + sign_w, unit_top - 30,',
    '                                block_w - sign_w, 30),',
    '                         Qt.AlignCenter, actual_text)',
])
assert old in t, 'gauge draw anchor'
new = chr(10).join([
        '        metrics = painter.fontMetrics()',
        '        sign_w = metrics.horizontalAdvance("-") + 2',
        '        negative = self.actual is not None and self.actual < 0',
        '        magnitude = abs(self.actual) if self.actual is not None else None',
        '        actual_text = _fmt_flow(magnitude)',
        '        # The number keeps the centre it always had; the sign moves left',
        '        # into space beside it.  Centring sign+number together was what',
        '        # pushed every reading to the right once the slot existed.',
        '        digits_w = metrics.horizontalAdvance(actual_text)',
        '        digits_left = (w - digits_w) / 2.0',
        '        unit_top = h - int(round(19 * self.scale))',
        '        if negative:',
        '            painter.setPen(QColor("#C0322F"))',
        '            painter.drawText(QRectF(digits_left - sign_w, unit_top - 30,',
        '                                    sign_w, 30),',
        '                             Qt.AlignRight | Qt.AlignVCenter, "-")',
        '        painter.drawText(QRectF(digits_left, unit_top - 30,',
        '                                digits_w, 30),',
        '                         Qt.AlignCenter, actual_text)',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('grid reading centred, sign to the left')