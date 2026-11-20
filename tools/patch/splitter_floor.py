
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        width = self._panel_width()
        if width <= 0:
            return
        self._update_panel_controls(width)'''
assert old in t, 'panel check anchor'
new = '''        width = self._panel_width()
        if width <= 0:
            return
        # A grid tile may not be squeezed below its design width: when the
        # splitter would leave the panel narrower than the floor, take the
        # space from the left column instead of clipping the tiles.
        if self.cfg.ui_view_mode == "grid":
            floor = int(CardBoard.grid_min_width()) + 24
            if width < floor:
                sizes = self.main_split.sizes()
                total = sum(sizes)
                if total > floor:
                    self.main_split.setSizes([total - floor, floor])
                    self._panel_view_timer.start()
                    return
        self._update_panel_controls(width)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('splitter honours the grid floor')
