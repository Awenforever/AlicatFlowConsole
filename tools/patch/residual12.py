
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# R2: the unit label must be readable, never an ellipsis
sub('''        if self.is_grid:
            self.identity.setSizePolicy(QSizePolicy.Preferred,
                                        QSizePolicy.Preferred)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)''',
    '''        if self.is_grid:
            self.identity.setSizePolicy(QSizePolicy.Preferred,
                                        QSizePolicy.Preferred)
            # A tile has room for "Unit X": give the label that width instead
            # of letting the layout squeeze it into an ellipsis, which read as
            # "the name is missing".
            unit_text = f"Unit {self.device.unit_id or ''}".strip()
            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)''')

# R1: the unknown badge gets a real colour and the same optical weight
sub('''        mark_color = self.color if role == "unknown" else dim_color(self.color, 0.18)
        mark_size = 14 if role == "unknown" else 16''',
    '''        # "unknown" used to inherit the card accent, which is grey for that
        # role, so it read as a bigger grey box.  Give it an explicit colour
        # and a smaller canvas than the role glyphs.
        mark_color = ("#B54708" if role == "unknown"
                      else dim_color(self.color, 0.18))
        mark_size = 12 if role == "unknown" else 16''')
p.write_text(t, encoding='utf-8')
print('R1 and R2 applied')
