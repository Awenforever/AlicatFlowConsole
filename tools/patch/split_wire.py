
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.main_split = split'''
assert old in t
new = '''        self.main_split = split
        # One flag for the whole drag: while it is set the board only resizes
        # its cells instead of rebuilding the grid on every mouse move.
        self._split_release = QTimer(self)
        self._split_release.setSingleShot(True)
        self._split_release.setInterval(220)
        self._split_release.timeout.connect(self._finish_split_drag)
        split.splitterMoved.connect(self._on_splitter_moved)'''
t = t.replace(old, new, 1)

anchor = '''    def set_demo_mode(self, checked: bool) -> None:'''
assert anchor in t
helpers = '''    def _on_splitter_moved(self, _pos: int, _index: int) -> None:
        board = getattr(self, "card_board", None)
        if board is not None:
            board._splitter_dragging = True
        self._split_release.start()

    def _finish_split_drag(self) -> None:
        board = getattr(self, "card_board", None)
        if board is None:
            return
        board._splitter_dragging = False
        try:
            board._apply_pending_columns()
            board._enforce_grid_geometry()
            board.updateGeometry()
        except Exception:
            logging.exception("splitter release: grid reflow failed")

''' + anchor
t = t.replace(anchor, helpers, 1)
p.write_text(t, encoding='utf-8')
print('splitter drag wired')
