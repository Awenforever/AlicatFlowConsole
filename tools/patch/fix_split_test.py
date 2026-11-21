from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
start = t.index('class SplitterTrackingTests')
end = t.index('if __name__ == "__main__":')
new = '''class SplitterTrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def test_tiles_follow_the_available_width(self):
        """The essence of #15: a wider panel must widen the tiles."""
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        win = MainWindow(cfg, demo=True)
        win.show()
        for _ in range(8):
            self.app.processEvents()
        board = win.card_board
        if board.mode != "grid":
            win._force_close = True
            win.close()
            self.skipTest("config is not in grid mode")
        board._budget_width = lambda: 600
        board._sync_grid_heights(board._columns())
        narrow = [c.width() for c in board.cards.values()]
        board._budget_width = lambda: 1200
        board._sync_grid_heights(board._columns())
        wide = [c.width() for c in board.cards.values()]
        self.assertGreater(min(wide), min(narrow) + 200,
                           f"tiles did not follow the width: {narrow} -> {wide}")
        win._force_close = True
        win.close()


'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('splitter test rewritten')