from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# ---- header row becomes a container with a design height ----
sub('''        self._top_row = top
        layout.addLayout(top)''',
    '''        self._top_row = top
        # A container with a fixed design height: letting the layout size this
        # row made it 20 px at one zoom and 38 px at another, and every row
        # below drifted by the rounding difference.
        self._top_container = QWidget(self)
        self._top_container.setLayout(top)
        self._scaled(lambda s: self._top_container.setFixedHeight(
            self._px(26, s)))
        layout.addWidget(self._top_container)''')

# ---- setpoint row container ----
sub('''        self._scale_row = scale_row
        self._build_setpoint_row(scale_row)''',
    '''        self._scale_row = scale_row
        self._build_setpoint_row(scale_row)''')

p.write_text(t, encoding='utf-8')
print('header container added')