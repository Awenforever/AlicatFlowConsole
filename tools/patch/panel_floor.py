
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        scroll.setWidget(self.card_stack)''',
    '''        scroll.setWidget(self.card_stack)
        self.device_scroll = scroll
        # The panel itself must carry the grid floor: a board inside a scroll
        # area cannot push its minimum up, so the splitter squeezed it and the
        # card was drawn narrower than its design.
        self._apply_panel_floor()''')

sub('''    def _set_view_mode(self, mode: str''',
    '''    def _apply_panel_floor(self) -> None:
        """Keep the device panel at least as wide as two design tiles."""
        scroll = getattr(self, "device_scroll", None)
        if scroll is None:
            return
        mode = getattr(self.cfg, "ui_view_mode", "list")
        if mode == "grid":
            scroll.setMinimumWidth(int(CardBoard.grid_min_width()) + 24)
        else:
            scroll.setMinimumWidth(0)

    def _set_view_mode(self, mode: str''')

p.write_text(t, encoding='utf-8')
print('panel floor propagates from the board')
