
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        for card in self.cards.values():
            if card.height() != height:
                card.set_grid_height(height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(scale)'''
assert old in t, 'sync body'
new = '''        for card in self.cards.values():
            # The aspect ratio is locked: width and height always come from the
            # same number, whatever the panel does.  A card that is allowed to
            # shrink in one axis only is what made tiles look crushed.
            if card.width() != int(round(cell)):
                card.setFixedWidth(int(round(cell)))
            if card.height() != height:
                card.set_grid_height(height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(scale)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card width locked to the same cell number')
