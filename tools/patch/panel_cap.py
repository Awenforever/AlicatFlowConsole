
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        right_panel.setMinimumWidth(480)'''
assert old in t, 'panel anchor'
new = '''        right_panel.setMinimumWidth(480)
        # Cap the device panel: past ~620 px a grid tile is better served by a
        # second column than by stretching, and a full-screen window must not
        # turn one card into a poster.
        right_panel.setMaximumWidth(640)
        self.right_panel = right_panel'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('device panel width capped')
