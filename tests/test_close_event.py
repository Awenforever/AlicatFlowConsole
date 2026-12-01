
"""The main window must run its orderly shutdown when it is closed."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class CloseEventContract(unittest.TestCase):
    def test_close_stops_worker_and_session(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        QApplication.instance() or QApplication([])
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        window = MainWindow(load_config(None), demo=True)
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        window.resize(1000, 700)
        window.show()
        QApplication.processEvents()

        calls = []
        window.experiment_stats.close = lambda: calls.append("stats")
        window.stop_worker = lambda: calls.append("worker")
        window._shutdown_daemon = lambda: calls.append("daemon")
        window.session.close = lambda: calls.append("session")
        window._force_close = True
        window.close()
        QApplication.processEvents()

        self.assertEqual(calls, ["stats", "worker", "daemon", "session"],
                         "closing the window must shut everything down")

    def test_shutdown_daemon_has_no_close_logic(self):
        import inspect

        from alicat_console.ui.main_window import MainWindow

        source = inspect.getsource(MainWindow._shutdown_daemon)
        self.assertNotIn("event.accept()", source)
        self.assertNotIn("event.spontaneous()", source)

    def test_close_event_is_defined_on_the_window(self):
        from alicat_console.ui.main_window import MainWindow

        self.assertIn("closeEvent", MainWindow.__dict__)


if __name__ == "__main__":
    unittest.main()
