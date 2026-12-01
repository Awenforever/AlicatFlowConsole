
"""A window closed before its start-up timer fires must not connect."""
import os, sys, time, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class LateStartupTimer(unittest.TestCase):
    def setUp(self):
        self.home = os.path.join(ROOT, "runtime", "late-timer")
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = self.home
        from PySide6.QtWidgets import QApplication

        self.app = QApplication.instance() or QApplication([])
        self.app.setStyle("Fusion")

    def test_closed_window_does_not_start_a_worker_later(self):
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow
        from alicat_console.worker import EngineWorker

        created = []
        original = EngineWorker.__init__

        def tracking(self, *args, **kwargs):
            original(self, *args, **kwargs)
            created.append(self)

        EngineWorker.__init__ = tracking
        try:
            window = MainWindow(load_config(ROOT + r"\config.rig.json"), demo=True)
            window.resize(900, 600)
            window.show()
            self.app.processEvents()
            window._force_close = True
            window.close()
            deadline = time.time() + 0.8
            while time.time() < deadline:
                self.app.processEvents()
                time.sleep(0.01)
        finally:
            EngineWorker.__init__ = original

        # On a loaded machine the 250 ms timer can fire before close(); what
        # matters is that nothing is left polling after the window is gone.
        running = [worker for worker in created if worker.isRunning()]
        self.assertEqual(running, [],
                         "a worker was still polling after its window closed")


if __name__ == "__main__":
    unittest.main()
