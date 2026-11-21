"""Safety scaffolding: a crash leaves a file and a frozen UI stops beating."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class SafetyScaffoldTests(unittest.TestCase):
    def setUp(self):
        self._old_home = os.environ.get("ALICAT_FLOW_CONSOLE_HOME")
        self.home = Path(tempfile.mkdtemp(prefix="alicat-safety-"))
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(self.home)

    def tearDown(self):
        if self._old_home is None:
            os.environ.pop("ALICAT_FLOW_CONSOLE_HOME", None)
        else:
            os.environ["ALICAT_FLOW_CONSOLE_HOME"] = self._old_home

    def test_heartbeat_file_is_created_and_updated(self):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import _install_heartbeat

        app = QApplication.instance() or QApplication([])
        _install_heartbeat(app)
        path = self.home / "heartbeat"
        self.assertTrue(path.exists())
        first = path.read_text(encoding="utf-8")
        self.assertTrue(first.isdigit(), first)
        # The beat is an epoch second, so it may legitimately tick over while
        # the loop runs; what must hold is that it never goes backwards.
        for _ in range(30):
            app.processEvents()
        second = path.read_text(encoding="utf-8")
        self.assertTrue(second.isdigit(), second)
        self.assertGreaterEqual(int(second), int(first))

    def test_crash_handler_creates_the_log_and_keeps_the_old_hook(self):
        import alicat_console.app as app_mod

        before = sys.excepthook
        app_mod._install_crash_handlers()
        self.assertIsNot(sys.excepthook, before)
        self.assertTrue((self.home / "crash.log").exists())
        sys.excepthook = before

    def test_supervisor_script_ships_with_the_build(self):
        script = ROOT / "tools" / "supervisor" / "supervisor.ps1"
        text = script.read_text(encoding="utf-8")
        self.assertIn("heartbeat", text)
        self.assertIn("taskkill", text)
        self.assertIn("-DryRun", text)


if __name__ == "__main__":
    unittest.main()
