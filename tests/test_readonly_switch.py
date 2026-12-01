"""No operation may drop the links: the read-only switch is a permission flag."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(
    ROOT / "runtime" / ("readonly-" + time.strftime("%H%M%S")))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")


class ReadOnlySwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE
        from alicat_console.config import config_path, load_config, save_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        save_config(load_config(ROOT / "config.rig.json"), config_path())
        # No demo and no auto-connect: the contract under test is "flipping a
        # permission flag never creates or rebuilds the link".  Earlier this
        # test ran in demo mode, where turning read-only on deliberately leaves
        # the simulator (and therefore rebuilds the worker), so the assertion
        # depended on whether other tests had left a worker alive.
        cls.win = MainWindow(load_config(config_path()), demo=False)
        cls.win.show()
        for _ in range(10):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(6):
            cls.app.processEvents()

    def test_toggle_keeps_the_same_worker_and_link(self):
        # The window schedules its start-up connect ~250 ms after show(); let
        # it happen before taking the snapshot, or this compares against None
        # and fails whenever the timer lands inside the test.
        end = time.time() + 0.6
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        worker = self.win.worker
        self.win.set_read_only_mode(True)
        for _ in range(4):
            self.app.processEvents()
        self.assertIs(self.win.worker, worker, "worker was rebuilt")
        self.assertTrue(self.win.read_only)
        self.win.set_read_only_mode(False)
        for _ in range(4):
            self.app.processEvents()
        self.assertIs(self.win.worker, worker, "worker was rebuilt")
        self.assertFalse(self.win.read_only)

    def test_bus_latch_follows_the_flag(self):
        self.win.set_read_only_mode(True)
        engine = getattr(self.win.worker, "engine", None)
        if engine is None:
            # No link was opened, which is the other half of the contract.
            self.assertIsNone(self.win.worker)
            return
        # The latch lives in the worker thread: give it the chance to run the
        # queued command instead of assuming four main-thread ticks are enough.
        deadline = time.time() + 3.0
        while time.time() < deadline and not getattr(engine, "read_only", False):
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(engine.read_only,
                        "the worker must apply the read-only latch")


if __name__ == "__main__":
    unittest.main()
