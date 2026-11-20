
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        self._split_balanced_width = width
        left = int(width * 0.52)
        self._balancing = True
        try:
            split.setSizes([left, max(1, width - left)])'''
assert old in t, 'balance body'
new = '''        self._split_balanced_width = width
        left = int(width * 0.52)
        right = max(1, width - left)
        # The automatic ratio must not squeeze the device column below the
        # grid floor: take the difference from the left column instead.
        if getattr(self.cfg, "ui_view_mode", "list") == "grid":
            floor = int(CardBoard.grid_min_width()) + 24
            if width > floor and right < floor:
                right = floor
                left = width - right
        self._balancing = True
        try:
            split.setSizes([left, right])'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('balance respects the grid floor')
