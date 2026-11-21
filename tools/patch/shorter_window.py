
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# 1. a shorter default window: the operator asked for about a fifth less
sub('''        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)''',
    '''        self.resize(1380, 720)
        self.setMinimumSize(1120, 560)''')
sub('''            width = min(1380, available.width())
            height = min(900, available.height())
            self.setMinimumSize(min(1120, width), min(700, height))''',
    '''            width = min(1380, available.width())
            height = min(720, available.height())
            self.setMinimumSize(min(1120, width), min(560, height))''')

# 2. a restored window from an older build may be taller than the operator
#    now wants: keep its width but cap the height at four fifths of the screen
sub('''        if saved_geometry:
            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))''',
    '''        if saved_geometry:
            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))
            screen = self.screen()
            if screen is not None:
                cap = int(screen.availableGeometry().height() * 0.8)
                if self.height() > cap:
                    self.resize(self.width(), max(self.minimumHeight(), cap))''')
p.write_text(t, encoding='utf-8')
print('window height cut to about four fifths')
