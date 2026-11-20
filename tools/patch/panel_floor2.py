
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        mode = getattr(self.cfg, "ui_view_mode", "list")
        if mode == "grid":
            scroll.setMinimumWidth(int(CardBoard.grid_min_width()) + 24)
        else:
            scroll.setMinimumWidth(0)'''
assert old in t, 'floor body'
new = '''        mode = getattr(self.cfg, "ui_view_mode", "list")
        panel = getattr(self, "right_panel", None)
        if mode == "grid":
            floor = int(CardBoard.grid_min_width()) + 24
            scroll.setMinimumWidth(floor)
            if panel is not None:
                panel.setMinimumWidth(floor)
        else:
            scroll.setMinimumWidth(0)
            if panel is not None:
                panel.setMinimumWidth(480)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('panel itself now carries the floor')
