
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''            window.setMinimumSize(900, 300)
            window.resize(1500, 380)
            for _ in range(12):
                QApplication.processEvents()'''
assert old in t
new = '''            window.setMinimumSize(900, 300)
            window.resize(1500, 380)
            # The panel re-checks its view on a short timer; pumping events
            # without letting time pass never fires it.
            for _ in range(40):
                QApplication.processEvents()
                _time.sleep(0.02)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('short-window probe waits for the view timer')
