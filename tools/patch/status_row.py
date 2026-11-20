
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# the three buttons stay in the top row, exactly as before
sub('''        if self.is_grid:
            # Under the action buttons: the top line stays name + unit, and no
            # state text can ever land on top of them in a narrow tile.
            right_col = QVBoxLayout()
            right_col.setContentsMargins(0, 0, 0, 0)
            right_col.setSpacing(1)
            right_col.addLayout(actions)
            right_col.addWidget(self.status_badge, 0, Qt.AlignRight)
            top.addLayout(right_col)
        else:
            top.addLayout(actions)''',
    '''        top.addLayout(actions)''')

# a dedicated second line carries the state text, right aligned under them
sub('''        self._top_row = top
        layout.addLayout(top)''',
    '''        self._top_row = top
        layout.addLayout(top)
        if self.is_grid:
            # State text lives on its own line, right aligned beneath the
            # action buttons: it never touches the name, the unit or the icons.
            status_row = QHBoxLayout()
            status_row.setContentsMargins(0, 0, 0, 0)
            status_row.addStretch(1)
            status_row.addWidget(self.status_badge, 0, Qt.AlignRight)
            layout.addLayout(status_row)''')
p.write_text(t, encoding='utf-8')
print('state text on its own second line, buttons untouched')
