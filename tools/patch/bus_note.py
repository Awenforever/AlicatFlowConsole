
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''        self._device_by_id = {d.id: d for d in cfg.devices}'''
assert old in t, 'init anchor'
new = '''        self._device_by_id = {d.id: d for d in cfg.devices}
        # Set when a write reply was damaged but read-back confirmed the value.
        self.last_write_note = ""'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('bus note field added')
