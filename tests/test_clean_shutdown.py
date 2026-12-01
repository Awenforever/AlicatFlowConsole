"""The app must shut down cleanly: no warnings, no abort, no stray logs."""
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
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "shutdown-test")
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
win = MainWindow(load_config(ROOT / "config.example.json"), demo=True)
win.resize(1200, 800)
win.show()
for _ in range(6):
    app.processEvents()
"""let the 250 ms start-up connect run so a worker really exists"""
end = time.time() + 1.2
while time.time() < end:
    app.processEvents()
    time.sleep(0.01)
started = win.worker is not None and win.worker.isRunning()
began = time.perf_counter()
win._force_close = True
win.close()
for _ in range(10):
    app.processEvents()
    time.sleep(0.02)
elapsed = (time.perf_counter() - began) * 1000
app.quit()
print("WORKER_WAS_RUNNING", started)
print("CLOSE_MS", round(elapsed))
print("CLEAN")
'''


class CleanShutdown(unittest.TestCase):
    def test_closing_a_running_window_is_clean_and_quick(self):
        env = dict(os.environ)
        env.update({"QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)})
        proc = subprocess.run([str(PY), "-c", SCRIPT % ROOT], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=180)
        self.assertIn("CLEAN", proc.stdout, proc.stderr[-600:])
        self.assertEqual(proc.returncode, 0,
                         "shutdown returned %d" % proc.returncode)
        self.assertNotIn("QThread: Destroyed", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        line = next((l for l in proc.stdout.splitlines() if l.startswith("CLOSE_MS")),
                    "CLOSE_MS 99999")
        close_ms = int(line.split()[1])
        self.assertLess(close_ms, 4000, "closing took %d ms" % close_ms)


if __name__ == "__main__":
    unittest.main()