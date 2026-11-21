from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def test_cursor_returns_to_an_arrow_after_the_rim')
end = t.index('if __name__ == "__main__":')
new = '''    def test_no_window_wide_resize_cursor(self):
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

        for point in (QPoint(win.width() - 2, win.height() // 2),
                      QPoint(win.width() // 2, win.height() // 2)):
            move(point)
            self.assertEqual(win.cursor().shape(), Qt.ArrowCursor,
                             "the window itself must never hold a resize cursor")
        win._force_close = True
        win.close()


'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('cursor test updated')