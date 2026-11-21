
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


t = read('alicat_console/ui/main_window.py')

# Remove the WM_NCHITTEST override: Windows was drawing its own resize cursor
# from those hit-test codes, and a single wrong coordinate turned the whole
# window into an edge.  The grips and the edge filter already resize.
start = t.index('    def nativeEvent(self, event_type, message):')
end = t.index('    def _create_grips(self) -> None:', start)
t = t[:start] + t[end:]

# Reset the window cursor on leave as well as on a non-edge move.
old = '''            kind = event.type()
            if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress):
                return False'''
assert old in t, 'kind block'
new = '''            kind = event.type()
            if kind == QEvent.Leave:
                if getattr(self, "_edge_cursor_on", False):
                    self._edge_cursor_on = False
                    self.unsetCursor()
                return False
            if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress):
                return False'''
t = t.replace(old, new, 1)
write('alicat_console/ui/main_window.py', t)
print('native hit-test removed, leave resets cursor')
