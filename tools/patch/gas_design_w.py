from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        text = self.gas_button.text() or "气体"
        from PySide6.QtGui import QFont, QFontMetrics

        probe = QFont("Microsoft YaHei UI")
        probe.setPixelSize(17)
        # Not bold: the baseline measured the plain metrics and the weight was
        # applied by the stylesheet at paint time, so a bold probe added 5 px.
        probe.setBold(False)
        design_w = max(54, QFontMetrics(probe).horizontalAdvance(text) + 22)
        s = getattr(self, "_ui_scale", 1.0)
        self.gas_button.setFixedWidth(int(round(design_w * s)))
        self.gas_button.setFixedHeight(int(round(25 * s)))'''
assert old in t, 'gas width body'
new = '''        text = self.gas_button.text() or "气体"
        # Measure exactly the way the frozen baseline did (the widget's own
        # metrics before the stylesheet font is applied), then freeze that as
        # the design width and scale it.  Measuring with the styled font made
        # the header 5 px wider than the baseline at scale 1.0.
        if not hasattr(self, "_gas_w_design"):
            self._gas_w_design = max(
                46, self.gas_button.fontMetrics().horizontalAdvance(text) + 22)
        s = getattr(self, "_ui_scale", 1.0)
        self.gas_button.setFixedWidth(int(round(self._gas_w_design * s)))
        self.gas_button.setFixedHeight(int(round(25 * s)))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gas width freezes the baseline measurement')