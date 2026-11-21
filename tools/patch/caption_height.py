
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. revert the window-height change: the operator meant the caption bar
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''        self.resize(1380, 720)
        self.setMinimumSize(1120, 560)''',
    '''        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)''')
sub('''            width = min(1380, available.width())
            height = min(720, available.height())
            self.setMinimumSize(min(1120, width), min(560, height))''',
    '''            width = min(1380, available.width())
            height = min(900, available.height())
            self.setMinimumSize(min(1120, width), min(700, height))''')
sub('''            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))
            screen = self.screen()
            if screen is not None:
                cap = int(screen.availableGeometry().height() * 0.8)
                if self.height() > cap:
                    self.resize(self.width(), max(self.minimumHeight(), cap))''',
    '''            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))''')

# 2. the caption itself gets a fifth shorter
p2 = ROOT / 'alicat_console' / 'ui' / 'titlebar.py'
t2 = p2.read_text(encoding='utf-8')
old2 = 'TITLE_BAR_HEIGHT = 44'
assert old2 in t2, 'bar height'
t2 = t2.replace(old2, 'TITLE_BAR_HEIGHT = 35', 1)
p2.write_text(t2, encoding='utf-8')
p.write_text(t, encoding='utf-8')
print('window height reverted; caption bar 44 -> 35')
