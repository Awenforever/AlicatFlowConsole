
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''            if (getattr(self, "_title_bar", None) is not None
                    and not self.isMaximized() and not self.isFullScreen()):''',
    '''            if getattr(self, "_title_bar", None) is not None:''')

sub('''            if not isinstance(obj, QWidget) or obj.window() is not self:
                return False
            if self.isMaximized() or self.isFullScreen():
                return False''',
    '''            if not isinstance(obj, QWidget) or obj.window() is not self:
                return False''')
p.write_text(t, encoding='utf-8')
print('edge handling no longer trusts Qt window state')
