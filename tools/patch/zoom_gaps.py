from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


# identity gap: a real spacer item, so the layout spacing is not added twice
sub('''            self._identity_gap = QWidget(self)
            self._identity_gap.setFixedWidth(4)
            self._scaled(lambda s: self._identity_gap.setFixedWidth(
                self._px(4, s)))
            top.addWidget(self._identity_gap, 0)
            top.addWidget(self.identity, 0)''',
    '''            gap_index = top.count()
            top.addSpacing(4)
            gap_item = top.itemAt(gap_index)
            self._scaled(lambda s: gap_item.changeSize(
                self._px(4, s), 0, QSizePolicy.Fixed, QSizePolicy.Minimum))
            top.addWidget(self.identity, 0)''')

sub('''        self._meta_gap_a = QWidget(self)
        self._meta_gap_a.setFixedWidth(6)
        self._scaled(lambda s: self._meta_gap_a.setFixedWidth(self._px(6, s)))
        meta_row.addWidget(self._meta_gap_a)''',
    '''        gap_a_index = meta_row.count()
        meta_row.addSpacing(6)
        gap_a = meta_row.itemAt(gap_a_index)
        self._scaled(lambda s: gap_a.changeSize(
            self._px(6, s), 0, QSizePolicy.Fixed, QSizePolicy.Minimum))''')

sub('''        self._meta_gap_b = QWidget(self)
        self._meta_gap_b.setFixedWidth(6)
        self._scaled(lambda s: self._meta_gap_b.setFixedWidth(self._px(6, s)))
        meta_row.addWidget(self._meta_gap_b)''',
    '''        gap_b_index = meta_row.count()
        meta_row.addSpacing(6)
        gap_b = meta_row.itemAt(gap_b_index)
        self._scaled(lambda s: gap_b.changeSize(
            self._px(6, s), 0, QSizePolicy.Fixed, QSizePolicy.Minimum))''')

p.write_text(t, encoding='utf-8')
print('gaps are spacer items again')