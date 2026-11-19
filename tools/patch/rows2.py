from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# setpoint row: design height 26, scaled
sub('''        self._scale_frame = QWidget(self)
        self._scale_frame.setLayout(scale_row)
        self._scale_frame.setFixedHeight(26)''',
    '''        self._scale_frame = QWidget(self)
        self._scale_frame.setLayout(scale_row)
        self._scaled(lambda s: self._scale_frame.setFixedHeight(
            self._px(26, s)))''')

# meta row: design height 14, in its own container
sub('''        root.addLayout(meta_row)''',
    '''        self._meta_frame = QWidget(self)
        self._meta_frame.setLayout(meta_row)
        self._scaled(lambda s: self._meta_frame.setFixedHeight(
            self._px(14, s)))
        root.addWidget(self._meta_frame)''')

p.write_text(t, encoding='utf-8')
print('rows have design heights')