
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_readonly_switch.py')
t = p.read_text(encoding='utf-8')
t = t.replace('cls.win = MainWindow(load_config(config_path()), demo=True)',
              'cls.win = MainWindow(load_config(config_path()), demo=False)', 1)
old = '''    def test_toggle_keeps_the_same_worker_and_link(self):
        worker = self.win.worker'''
assert old in t
new = '''    def test_toggle_keeps_the_same_worker_and_link(self):
        if self.win.worker is None:
            self.win.connect_clicked()
            for _ in range(6):
                self.app.processEvents()
        worker = self.win.worker'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('test no longer leaves demo first')
