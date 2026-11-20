"""An edge press must ask the window manager to resize."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class ResizeRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def _window(self):
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "config.rig.json")
        window = MainWindow(cfg, demo=True)
        window.resize(1200, 800)
        window.show()
        for _ in range(6):
            self.app.processEvents()
        return window

    def test_edge_press_requests_a_resize(self):
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        window = self._window()
        seen = []
        window._request_resize = lambda edges: seen.append(edges) or True
        target = window.centralWidget()
        point = QPoint(window.centralWidget().width() - 2, window.centralWidget().height() // 2)
        event = QMouseEvent(QEvent.MouseButtonPress, QPointF(point),
                            QPointF(target.mapToGlobal(point)),
                            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        self.app.sendEvent(target, event)
        self.assertEqual(seen, [Qt.RightEdge])
        window._force_close = True
        window.close()

    def test_edge_cursor_matches_the_side(self):
        from PySide6.QtCore import Qt

        from alicat_console.ui.main_window import MainWindow

        self.assertEqual(MainWindow._edge_cursor(Qt.TopEdge),
                         Qt.SizeVerCursor)
        self.assertEqual(MainWindow._edge_cursor(Qt.RightEdge),
                         Qt.SizeHorCursor)
        self.assertEqual(MainWindow._edge_cursor(Qt.TopEdge | Qt.LeftEdge),
                         Qt.SizeFDiagCursor)
        self.assertEqual(MainWindow._edge_cursor(Qt.TopEdge | Qt.RightEdge),
                         Qt.SizeBDiagCursor)


if __name__ == "__main__":
    unittest.main()

