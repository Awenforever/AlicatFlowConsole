from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
marker = 'if __name__ == "__main__":'
assert marker in t
block = '''class EdgeCursorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def test_cursor_returns_to_an_arrow_after_the_rim(self):
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        win = MainWindow(cfg, demo=True)
        win.show()
        for _ in range(8):
            self.app.processEvents()
        target = win.centralWidget()

        def move(point):
            event = QMouseEvent(QEvent.MouseMove, QPointF(point),
                                QPointF(target.mapToGlobal(point)),
                                Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            self.app.sendEvent(target, event)
            self.app.processEvents()

        move(QPoint(win.width() - 2, win.height() // 2))
        self.assertEqual(win.cursor().shape(), Qt.SizeHorCursor)
        move(QPoint(win.width() // 2, win.height() // 2))
        self.assertEqual(win.cursor().shape(), Qt.ArrowCursor,
                         "the resize cursor stayed on after leaving the rim")
        win._force_close = True
        win.close()


'''
t = t.replace(marker, block + marker, 1)
p.write_text(t, encoding='utf-8')
print('cursor test added')