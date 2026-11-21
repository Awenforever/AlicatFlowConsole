
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# The only top-level window the app creates besides dialogs is the flat
# tooltip.  With no flag it is a normal window: if anything shows it before it
# is re-parented, Windows draws a tiny titled box for a frame - exactly the
# flash seen when clicking 扫描.  ToolTip flag removes the frame for good.
sub('alicat_console/ui/components.py',
    '''        super().__init__(None)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)''',
    '''        super().__init__(None)
        # Never let the platform decorate it: as a plain top-level window a
        # stray show() produced a tiny titled box for one frame.
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)''')
print('tooltip can no longer appear as a titled window')
