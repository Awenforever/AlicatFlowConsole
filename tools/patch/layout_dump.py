
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._sync_window_chrome()''',
    '''    def _dump_layout(self) -> None:
        """ALICAT_UI_DEBUG_LAYOUT=1 writes the grid's numbers to the log."""
        import os as _os

        if _os.environ.get("ALICAT_UI_DEBUG_LAYOUT") != "1":
            return
        board = getattr(self, "card_board", None)
        if board is None:
            return
        scroll = getattr(self, "card_scroll", None)
        info = {
            "window": (self.width(), self.height()),
            "panel": self._panel_width(),
            "viewport": scroll.viewport().width() if scroll else None,
            "board": (board.width(), board.height()),
            "stack": (self.card_stack.width(), self.card_stack.height()),
            "budget": board._budget_width() if hasattr(board, "_budget_width") else None,
            "cols": board._columns() if hasattr(board, "_columns") else None,
            "grid_cols": board._grid_cols,
            "cards": {d.unit_id: (c.x(), c.y(), c.width(), c.height())
                      for d, c in ((card.device, card) for card in board.cards.values())},
        }
        self._append_log("INFO", "布局诊断: " + str(info))

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._sync_window_chrome()
        QTimer.singleShot(4000, self._dump_layout)''')
p.write_text(t, encoding='utf-8')
print('layout dump added')
