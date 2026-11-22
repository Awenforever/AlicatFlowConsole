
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


# show first, then maximise: only then does Windows/KDE-style shells give the
# correct maximised rect (top 24, i.e. below the dock's menu bar)
t = read('alicat_console/app.py')
t = t.replace('''    window.showMaximized()''',
              '''    window.show()
    window.showMaximized()''')
write('alicat_console/app.py', t)

# drop the WM_GETMINMAXINFO override: it never applied and native maximise now
# handles the work area correctly once the window has been shown
start = read('alicat_console/ui/main_window.py')
marker_start = start.index('    def nativeEvent(self, event_type, message):  # noqa: N802 - Qt API')
marker_end = start.index('    def maximize_to_work_area(self) -> None:')
start = start[:marker_start] + start[marker_end:]
write('alicat_console/ui/main_window.py', start)
print('startup order fixed, handler removed')
