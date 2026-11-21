
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'components.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# left inset matches the panel border measured on the rig (x=20)
sub('        row.setContentsMargins(16, 0, 0, 0)',
    '        row.setContentsMargins(20, 0, 0, 0)')

# one rule after the pressure segment, and none hiding behind the invisible
# safety pill: two rules in a row is what the operator saw
sub('''        self.safety_pill.setMaximumWidth(0)
        self.safety_pill.setVisible(False)
        row.addWidget(self.safety_pill)
        row.addWidget(self._sep())''',
    '''        self.safety_pill.setMaximumWidth(0)
        self.safety_pill.setVisible(False)
        row.addWidget(self.safety_pill)''')

# the memory separator exists because the chip exists
sub('''        self.memory_sep = self._sep()
        self.memory_sep.setVisible(False)
        row.addWidget(self.memory_sep)''',
    '''        self.memory_sep = self._sep()
        row.addWidget(self.memory_sep)''')
p.write_text(t, encoding='utf-8')
print('separators and left inset fixed')
