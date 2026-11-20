
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self.cfg.ports = new_ports or old_ports'''
assert old in t, 'ports anchor'
new = '''        # Keep every port, including the ones only the now-disabled devices
        # use: dropping them left those devices pointing at a port id that no
        # longer existed.
        for port in old_ports:
            if all(port.id != p.id for p in new_ports):
                new_ports.append(port)
        self.cfg.ports = new_ports'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('ports retained')
