
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if not self.is_grid:
            top.addWidget(self.status_badge)'''
assert old in t, 'badge parent anchor'
new = '''        if not self.is_grid:
            top.addWidget(self.status_badge)
        else:
            # Outside every layout, so it must be parented explicitly or it
            # becomes a stray top-level window and never paints in the tile.
            self.status_badge.setParent(self)
            self.status_badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('grid badge parented to the card')
