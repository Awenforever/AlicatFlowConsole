from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = """        actual_text = _fmt_flow(self.actual)
        # The reading block is anchored to the bottom of the dial box, so the
        # unit line lines up with the full-scale label beside it.
        unit_top = h - int(round(19 * self.scale))
        painter.drawText(QRectF(0, unit_top - 30, w, 30),
                         Qt.AlignCenter, actual_text)"""
new = """        # A negative reading keeps a reserved minus slot at the left of the
        # number, so the digits stay put when the sign appears.
        metrics = painter.fontMetrics()
        sign_w = metrics.horizontalAdvance("-") + 2
        negative = self.actual is not None and self.actual < 0
        magnitude = abs(self.actual) if self.actual is not None else None
        actual_text = _fmt_flow(magnitude)
        block_w = sign_w + metrics.horizontalAdvance(actual_text)
        block_left = (w - block_w) / 2.0
        unit_top = h - int(round(19 * self.scale))
        if negative:
            painter.setPen(QColor("#C0322F"))
            painter.drawText(QRectF(block_left, unit_top - 30, sign_w, 30),
                             Qt.AlignCenter, "-")
            painter.setPen(QColor("#C0322F"))
        painter.drawText(QRectF(block_left + sign_w, unit_top - 30,
                                block_w - sign_w, 30),
                         Qt.AlignCenter, actual_text)"""
assert old in t, "gauge draw anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("grid negative slot applied")