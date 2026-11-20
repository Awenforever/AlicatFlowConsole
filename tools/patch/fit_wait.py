
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\fit_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    win.resize(*size)
    for _ in range(6):
        app.processEvents()'''
assert old in t
new = '''    win.resize(*size)
    for _ in range(6):
        app.processEvents()
    from PySide6.QtTest import QTest
    QTest.qWait(400)          # let the debounced panel timer run
    for _ in range(6):
        app.processEvents()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe waits for the debounce timer')
