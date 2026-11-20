
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if checked and self.demo:
            # Read-only wins over demo: leave the simulated rig first.
            self.set_demo_mode(False)
        if self.worker:
            self.stop_worker()
        self.read_only = bool(checked)'''
assert old in t, 'readonly anchor'
new = '''        if checked and self.demo:
            # Read-only wins over demo: leave the simulated rig first.
            self.set_demo_mode(False)
        # A permission flag is not a link change.  Restarting the worker here
        # dropped every serial port, which is exactly what must never happen.
        self.read_only = bool(checked)
        if self.worker:
            self.worker.set_read_only(self.read_only)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('read-only toggle keeps the link')
