
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\fit_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    from PySide6.QtTest import QTest
    QTest.qWait(400)          # let the debounced panel timer run'''
assert old in t
new = '''    from PySide6.QtTest import QTest
    QTest.qWait(400)          # let the debounced panel timer run
    win._check_panel_view_mode()   # and run it directly, to tell wiring from logic
    for _ in range(4):
        app.processEvents()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe calls the check directly')
