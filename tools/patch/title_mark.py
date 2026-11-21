
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. the caption gets its mark back, left of the centred title
p = ROOT / 'alicat_console' / 'ui' / 'titlebar.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QWidget)''',
    '''from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QWidget)

from .icons import alicat_mark_pixmap''')

sub('''        centre_layout.addStretch(1)
        centre_layout.addWidget(self.title_label, 0, Qt.AlignVCenter)''',
    '''        centre_layout.addStretch(1)
        # A small mark rides with the title: macOS keeps the icon in the Dock,
        # but this app is used full-screen and the mark is how the operator
        # recognises the window in a screenshot.
        self.mark = QLabel(self)
        self.mark.setPixmap(alicat_mark_pixmap(18))
        self.mark.setFixedSize(18, 18)
        self.mark.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        centre_layout.addWidget(self.mark, 0, Qt.AlignVCenter)
        centre_layout.addWidget(self.title_label, 0, Qt.AlignVCenter)''')
p.write_text(t, encoding='utf-8')
print('caption mark added')
