"""Event filters must still react after being rewritten to int constants."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "filter-test")


class EventFilterContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.win = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
        cls.win.setAttribute(Qt.WA_DontShowOnScreen, True)
        cls.win.resize(1200, 800)
        cls.win.show()
        for _ in range(4):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_tooltip_resolves_and_hover_schedules(self):
        from PySide6.QtCore import QEvent

        controller = getattr(self.app, "_flat_tooltip_controller", None)
        self.assertIsNotNone(controller, "the tooltip controller must be installed")
        target = self.win.view_btn
        self.assertTrue(target.toolTip())
        resolved = controller._text_at(
            target.mapToGlobal(target.rect().center()), target)
        self.assertEqual(resolved, target.toolTip(),
                         "the controller must find the widget's tooltip text")
        scheduled = []
        original = controller._schedule
        controller._schedule = lambda pos: scheduled.append(pos)
        try:
            self.app.sendEvent(target, QEvent(QEvent.Type.Enter))
        finally:
            controller._schedule = original
        self.assertEqual(len(scheduled), 1,
                         "hovering must schedule exactly one tooltip")

    def test_resize_on_the_table_viewport_still_triggers_the_fit(self):
        from PySide6.QtCore import QEvent

        timer = getattr(self.win, "_fit_timer", None)
        self.assertIsNotNone(timer)
        timer.stop()
        self.win.eventFilter(self.win.table.viewport(), QEvent(QEvent.Type.Resize))
        self.assertTrue(timer.isActive(),
                        "a viewport resize must re-fit the table columns")
        timer.stop()


if __name__ == "__main__":
    unittest.main()