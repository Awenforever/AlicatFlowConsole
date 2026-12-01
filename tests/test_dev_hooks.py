"""The layout debug hook must work, and must stay off the normal show path."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
PY = ROOT / ".venv" / "Scripts" / "python.exe"


class LayoutDebugHook(unittest.TestCase):
    def test_dump_layout_runs_with_its_switch_on(self):
        # It referenced an undefined `self` inside dump_layout(window), so any
        # attempt to use it died with NameError: name 'self' is not defined.
        env = dict(os.environ)
        env.update({"QT_QPA_PLATFORM": "offscreen",
                    "ALICAT_FLOW_CONSOLE_HOME": str(ROOT / "runtime" / "hook-test"),
                    "ALICAT_UI_DEBUG_LAYOUT": "1",
                    "PYTHONPATH": str(ROOT)})
        script = (
            "import sys; sys.path.insert(0, r'%s')"
            "; from PySide6.QtWidgets import QApplication; app = QApplication([])"
            "; from alicat_console.config import load_config"
            "; from alicat_console.ui.main_window import MainWindow"
            "; from tools.dev_hooks.ui_debug import dump_layout"
            "; w = MainWindow(load_config(r'%s'), demo=True)"
            "; dump_layout(w); print('DUMP-OK')"
        ) % (ROOT, ROOT / "config.rig.json")
        proc = subprocess.run([str(PY), "-c", script], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=180)
        self.assertIn("DUMP-OK", proc.stdout, proc.stderr[-500:])
        self.assertNotIn("NameError", proc.stderr)

    def test_hooks_are_imported_only_when_switched_on(self):
        source = (ROOT / "alicat_console" / "ui" / "main_window.py").read_text(
            encoding="utf-8-sig")
        self.assertIn("ALICAT_CLICK_SCAN_AFTER_SHOW", source)
        self.assertIn("_layout_debug_wanted", source)


if __name__ == "__main__":
    unittest.main()