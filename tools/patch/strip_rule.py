
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'components.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('        row.setContentsMargins(20, 0, 0, 0)',
    '        row.setContentsMargins(18, 0, 0, 0)')

# the pressure segment sits inside the left block; a rule between the title
# and a stretch is a rule between nothing and nothing
sub('''        row.addWidget(self.pressure_label)
        row.addWidget(self._sep())''',
    '''        row.addWidget(self.pressure_label)''')
p.write_text(t, encoding='utf-8')
print('left block has no stray rule')
