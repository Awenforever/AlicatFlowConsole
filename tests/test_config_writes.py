"""Preference writes are coalesced, and still land before the window closes."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "persist-test")


class ConfigWriteCoalescing(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication

        self.app = QApplication.instance() or QApplication([])
        self.app.setStyle("Fusion")

    def test_burst_writes_once_and_close_flushes(self):
        from alicat_console.config import config_path, load_config, save_config
        from alicat_console.ui import main_window as mwmod
        from alicat_console.ui.main_window import MainWindow

        save_config(load_config(ROOT / "config.rig.json"), config_path())
        writes = []
        # main_window bound save_config at import time, so patch it there.

        def counting(*args, **kwargs):
            writes.append(1)
            return original(*args, **kwargs)

        original = mwmod.save_config
        mwmod.save_config = counting
        window = None
        try:
            window = MainWindow(load_config(config_path()), demo=False)
            window.show()
            for _ in range(6):
                self.app.processEvents()
            writes.clear()
            for _ in range(4):
                window._persist_config()
            self.assertEqual(writes, [], "writes must wait for the debounce")
            deadline = time.time() + 0.8
            while time.time() < deadline:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertEqual(len(writes), 1, "a burst must write once")
            writes.clear()
            window._config_dirty = True
            window._force_close = True
            window.close()
            self.app.processEvents()
            self.assertEqual(len(writes), 1, "closing must flush the pending write")
        finally:
            mwmod.save_config = original
            if window is not None:
                try:
                    window._force_close = True
                    window.close()
                except RuntimeError:
                    pass   # already destroyed by the close above; that is the point


if __name__ == "__main__":
    unittest.main()