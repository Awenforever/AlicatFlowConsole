"""Closing the diagnostics dialog during a self-check must not abort."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
PY = ROOT / ".venv" / "Scripts" / "python.exe"

SCRIPT = r'''
import os, sys, time
from pathlib import Path
ROOT = Path(r"%s")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "link-close-test")
import alicat_console.linkcheck as linkcheck
def slow_check(cfg, live=None):
    time.sleep(1.5)
    return {"ok": True, "ports": []}
linkcheck.link_check = slow_check
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.compact_diagnostics import DiagnosticsDialog
app = QApplication([])
dlg = DiagnosticsDialog(load_config(ROOT / "config.example.json"), [])
dlg.show()
app.processEvents()
dlg._start_link_check()
app.processEvents()
running = dlg._link_thread is not None and dlg._link_thread.isRunning()
dlg.close()
for _ in range(8):
    app.processEvents()
    time.sleep(0.05)
print("THREAD_WAS_RUNNING", running)
print("DETACHED", dlg._link_thread is None)
del dlg
import gc; gc.collect()
for _ in range(6):
    app.processEvents()
    time.sleep(0.05)
print("SURVIVED")
'''


class DiagnosticsCloseDuringCheck(unittest.TestCase):
    def test_closing_the_dialog_mid_check_survives(self):
        env = dict(os.environ)
        env.update({"QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)})
        proc = subprocess.run([str(PY), "-c", SCRIPT % ROOT], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=180)
        self.assertIn("SURVIVED", proc.stdout, proc.stderr[-600:])
        self.assertIn("THREAD_WAS_RUNNING True", proc.stdout,
                      "the check must still be running when the dialog closes")
        self.assertNotIn("Destroyed while thread", proc.stderr)
        self.assertEqual(proc.returncode, 0,
                         "closing mid-check aborted the process")


if __name__ == "__main__":
    unittest.main()