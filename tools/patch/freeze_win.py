
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\real_window.py')
t = p.read_text(encoding='utf-8')
old = '''    for timer in card.findChildren(QTimer):
        timer.stop()'''
assert old in t
new = '''    # Freeze the whole window: the demo worker would otherwise push a new
    # snapshot between the forced one and the grab.
    for timer in win.findChildren(QTimer):
        timer.stop()
    for timer in card.findChildren(QTimer):
        timer.stop()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe freezes every timer in the window')
