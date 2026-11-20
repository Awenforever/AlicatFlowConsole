
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# grid gauge: the digits take the same red as the sign, in the same frame
sub('''        font.setPointSizeF((21 if w < 250 else 23) * self.scale)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(self.tone_color()))
        # A negative reading keeps a reserved minus slot at the left of the
        # number, so the digits stay put when the sign appears.
        metrics = painter.fontMetrics()
        sign_w = metrics.horizontalAdvance("-") + 2
        negative = self.actual is not None and self.actual < 0''',
    '''        font.setPointSizeF((21 if w < 250 else 23) * self.scale)
        font.setBold(True)
        painter.setFont(font)
        # A negative reading keeps a reserved minus slot at the left of the
        # number, so the digits stay put when the sign appears.  Digits and
        # sign are decided here together: letting the tone latch colour one
        # of them and not the other is what made the number look late.
        metrics = painter.fontMetrics()
        sign_w = metrics.horizontalAdvance("-") + 2
        negative = self.actual is not None and self.actual < 0
        painter.setPen(QColor("#C0322F" if negative else self.tone_color()))''')

sub('''        if negative:
            painter.setPen(QColor("#C0322F"))
            painter.drawText(QRectF(digits_left - sign_w, unit_top - 30,''',
    '''        if negative:
            painter.drawText(QRectF(digits_left - sign_w, unit_top - 30,''')

# list: a finished negative excursion must not keep the number red
sub('''        negative = state.actual is not None and state.actual < 0
        shown = abs(state.actual) if negative else state.actual''',
    '''        negative = state.actual is not None and state.actual < 0
        if getattr(self, "_was_negative", False) and not negative:
            # The sign just cleared; the spike latch would otherwise hold the
            # number red for another 1.4 s and the two would visibly disagree.
            self._spike_until = 0.0
            if getattr(self, "_spike_shown", False):
                self._clear_spike()
        self._was_negative = negative
        shown = abs(state.actual) if negative else state.actual''')
p.write_text(t, encoding='utf-8')
print('sign and colour now switch together')
