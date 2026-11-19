from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
# the reading row must reserve the scaled height, or the layout squeezes the box
old = '''        self.setpoint_box.setFixedHeight(24)
        self.setpoint_box.set_plain(True)'''
assert old in t, 'setpoint build anchor'
new = '''        self.setpoint_box.setFixedHeight(24)
        self._scaled(lambda s: self.setpoint_box.setFixedHeight(
            self._px(24, s)))
        self.setpoint_box.set_plain(True)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('setpoint row height hooked')