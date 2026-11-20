
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        self.gauge.dial_offset = -3
        # The dial sits 3 px higher in its box; at a larger tile a fixed -3
        # leaves a white strip above the arc, so the offset follows the zoom.
        self._scaled(lambda s: setattr(
            self.gauge, "dial_offset", -int(round(3 * s))))'''
assert old in t, 'dial offset block'
t = t.replace(old, '        self.gauge.dial_offset = -3', 1)

old2 = '''        if self.gauge is not None:
            self.gauge.set_scale(s)'''
assert old2 in t, 'gauge scale anchor'
new2 = '''        if self.gauge is not None:
            self.gauge.set_scale(s)
            # The dial sits 3 px higher in its box; a fixed -3 leaves a white
            # strip above the arc once the tile grows, so it follows the zoom.
            self.gauge.dial_offset = -int(round(3 * s))'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('dial offset moves into set_ui_scale')
