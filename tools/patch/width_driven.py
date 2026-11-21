
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# height follows the width the card actually got, not the board's guess
sub('''        for card in self.cards.values():
            if card.width() != width:
                card.setFixedWidth(width)
            if card.height() != height:
                card.set_grid_height(height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(scale)''',
    '''        for card in self.cards.values():
            if card.width() != width:
                card.setFixedWidth(width)
            # Height comes from the width the card really has: using the
            # board's guess here is what left a blank band under a tile when
            # the two disagreed.
            real_height = int(round(card.width() * self.DESIGN_H
                                    / self.DESIGN_W))
            if card.height() != real_height:
                card.set_grid_height(real_height)
            if hasattr(card, "set_ui_scale"):
                card.set_ui_scale(max(0.85, min(2.6, card.width()
                                             / self.DESIGN_W)))''')

# the card keeps its own interior in step with its width, whatever set it
sub('''    def set_grid_height(self, height: int) -> None:''',
    '''    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if getattr(self, "is_grid", False) and self.width() > 0:
            if getattr(self, "_resizing_metrics", False):
                return
            wanted = max(0.85, min(2.6, self.width() / 300.0))
            if abs(wanted - getattr(self, "_ui_scale", 1.0)) > 0.02:
                self._resizing_metrics = True
                try:
                    self._apply_metrics(wanted)
                finally:
                    self._resizing_metrics = False

    def set_grid_height(self, height: int) -> None:''')
p.write_text(t, encoding='utf-8')
print('height and interior follow the real width')
