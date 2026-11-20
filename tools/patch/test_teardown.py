
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_scan_apply.py')
t = p.read_text(encoding='utf-8')
old = '''    def test_new_port_device_is_added_and_old_ones_survive_disabled(self):'''
assert old in t
new = '''    @classmethod
    def tearDownClass(cls):
        # Leaving the engine thread alive makes the interpreter abort while
        # Qt tears down, which turns a green run into exit code 0xC0000409.
        cls.win._force_close = True
        cls.win.close()
        for _ in range(6):
            cls.app.processEvents()

    def test_new_port_device_is_added_and_old_ones_survive_disabled(self):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('teardown added')
