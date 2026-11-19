from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# capture the baseline width before any scaling hook can touch the font
sub('''        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setToolTip("选择气体")''',
    '''        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setToolTip("选择气体")
        # Measured here, before any stylesheet or scale hook runs: this is
        # exactly the number the frozen baseline used for its header width.
        self._gas_w_design = max(
            46, self.gas_button.fontMetrics().horizontalAdvance(
                self.gas_button.text() or "气体") + 22)''')

sub('''        text = self.gas_button.text() or "气体"
        # Measure exactly the way the frozen baseline did (the widget's own
        # metrics before the stylesheet font is applied), then freeze that as
        # the design width and scale it.  Measuring with the styled font made
        # the header 5 px wider than the baseline at scale 1.0.
        if not hasattr(self, "_gas_w_design"):
            self._gas_w_design = max(
                46, self.gas_button.fontMetrics().horizontalAdvance(text) + 22)
        s = getattr(self, "_ui_scale", 1.0)''',
    '''        s = getattr(self, "_ui_scale", 1.0)''')

p.write_text(t, encoding='utf-8')
print('gas width captured before hooks')