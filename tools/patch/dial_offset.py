
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        self.gauge.dial_offset = -3'''
assert old in t, 'dial offset anchor'
new = '''        self.gauge.dial_offset = -3
        # The dial sits 3 px higher in its box; at a larger tile a fixed -3
        # leaves a white strip above the arc, so the offset follows the zoom.
        self._scaled(lambda s: setattr(
            self.gauge, "dial_offset", -int(round(3 * s))))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('dial offset follows the zoom')
