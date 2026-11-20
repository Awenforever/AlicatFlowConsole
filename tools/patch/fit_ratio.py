
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\fit_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    print(f"window {size[0]}x{size[1]}: splitter sizes={parts} mins={mins}"
          f" board={win.card_board.width()} floor={win.card_board.grid_min_width():.0f}")'''
assert old in t
new = '''    cards = list(win.card_board.cards.values())
    dims = f"{cards[0].width()}x{cards[0].height()}" if cards else "none"
    ratio = (cards[0].width() / cards[0].height()) if cards else 0
    print(f"window {size[0]}x{size[1]}: splitter={parts} panel_min={mins[-1] if mins else '-'}"
          f" board={win.card_board.width()} card={dims} ratio={ratio:.3f}"
          f" mode={win.cfg.ui_view_mode}")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe prints card ratio')
