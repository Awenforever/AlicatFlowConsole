
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

if 'self.setMinimumSize(1300, 720)' not in t:
    old = '        self.setMinimumSize(1120, 700)'
    assert old in t, 'window min anchor'
    t = t.replace(old, '''        # Two design tiles plus the gap are the device column's floor; with
        # the default split this window size guarantees they fit.
        self.setMinimumSize(1300, 720)''', 1)
    p.write_text(t, encoding='utf-8')
    print('window floor 1300x720')
else:
    print('window floor already 1300x720')
