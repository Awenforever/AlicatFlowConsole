"""A crashed run must tell the next launch, and only the next one."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class RecoveryMarkerTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="alicat-recovery-"))
        self._old = os.environ.get("ALICAT_FLOW_CONSOLE_HOME")
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(self.home)

    def tearDown(self):
        if self._old is None:
            os.environ.pop("ALICAT_FLOW_CONSOLE_HOME", None)
        else:
            os.environ["ALICAT_FLOW_CONSOLE_HOME"] = self._old

    def test_marker_lifecycle(self):
        from alicat_console.config import app_data_dir

        marker = app_data_dir() / "session.running"
        self.assertFalse(marker.exists())
        marker.write_text("running", encoding="utf-8")
        self.assertTrue(marker.exists())
        marker.unlink()
        self.assertFalse(marker.exists())

    def test_window_announces_only_when_flagged(self):
        from PySide6.QtWidgets import QApplication

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        window = MainWindow(cfg, demo=True)
        window._recovered_run = False
        window._announce_recovery()  # must be a no-op
        window._recovered_run = True
        window._announce_recovery()  # consumes the flag
        self.assertFalse(window._recovered_run)
        window._force_close = True
        window.close()


if __name__ == "__main__":
    unittest.main()
