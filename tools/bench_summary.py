"""Print the numbers the refactor is judged by, each in its own process."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"

HEAD = """
import os, sys, time
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "bench-home")
from PySide6.QtWidgets import QApplication
app = QApplication([]); app.setStyle("Fusion")
app.setStyleSheet((ROOT / "assets/theme.qss").read_text(encoding="utf-8"))
"""

CASES = {
    "window ctor": HEAD + """
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
cfg = load_config(ROOT / "config.rig.json")
t0 = time.perf_counter()
w = MainWindow(cfg, demo=True)
ms = (time.perf_counter() - t0) * 1000
w._force_close = True; w.close()
print("%.1f" % ms)
""",
    "first show": HEAD + """
from PySide6.QtCore import Qt
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
w = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
w.setAttribute(Qt.WA_DontShowOnScreen, True)
t0 = time.perf_counter()
w.resize(1400, 860); w.show()
for _ in range(4): app.processEvents()
ms = (time.perf_counter() - t0) * 1000
w._force_close = True; w.close()
print("%.1f" % ms)
""",
    "poll cycle": HEAD + """
from PySide6.QtCore import Qt
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.main_window import MainWindow
w = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
w.setAttribute(Qt.WA_DontShowOnScreen, True); w.resize(1400, 860); w.show()
for _ in range(5): app.processEvents()
w._accept_worker_signals = True; w.connected = True
devs = list(w._devices)[:3]
def snaps(k):
    return [DeviceSnapshot(device_id=d.id, unit_id=d.unit_id, gas="CH4",
                           pressure=21.5, temperature=22.3, mass_flow=100.0 + k * 0.01,
                           setpoint=100.0, volumetric_flow=10.0, online=True,
                           latency_ms=10.0, total=1.0) for d in devs]
for k in range(50): w.on_snapshots(snaps(k))
app.processEvents()
N = 300
t0 = time.perf_counter()
for k in range(N): w.on_snapshots(snaps(k))
ms = (time.perf_counter() - t0) / N * 1000
w._force_close = True; w.close()
print("%.3f" % ms)
""",
    "log append": HEAD + """
from alicat_console.ui.log_panel import LogPanel
panel = LogPanel(); panel.resize(760, 320); panel.show()
for _ in range(3): app.processEvents()
for i in range(1500): panel.append("INFO", "line %d body text" % i, "12:00:00")
app.processEvents()
N = 200
t0 = time.perf_counter()
for i in range(N): panel.append("INFO", "line %d body text" % i, "12:00:00")
ms = (time.perf_counter() - t0) / N * 1000
panel.close()
print("%.4f" % ms)
""",
    "log tail append (after 2k lines)": HEAD + """
from alicat_console.ui.log_panel import LogPanel
panel = LogPanel(); panel.resize(760, 320); panel.show()
for _ in range(3): app.processEvents()
for i in range(2000): panel.append("INFO", "line %d body text" % i, "12:00:00")
app.processEvents()
N = 200
t0 = time.perf_counter()
for i in range(N): panel.append("INFO", "line %d body text" % i, "12:00:00")
ms = (time.perf_counter() - t0) / N * 1000
panel.close()
print("%.4f" % ms)
""",
    "diagnostics refresh": HEAD + """
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.compact_diagnostics import DiagnosticsDialog
cfg = load_config(ROOT / "config.rig.json")
devs = [d for d in cfg.devices if d.enabled]
def snaps():
    return [DeviceSnapshot(device_id=d.device_id if False else d.id, unit_id=d.unit_id,
                           gas=d.gas, pressure=21.5, temperature=22.3, mass_flow=100.0,
                           setpoint=100.0, volumetric_flow=10.0, online=True,
                           latency_ms=10.0, total=1.0) for d in devs]
dlg = DiagnosticsDialog(cfg, snaps, None, None, read_only=True)
dlg.show()
for _ in range(4): app.processEvents()
dlg.refresh(); app.processEvents()
N = 20
t0 = time.perf_counter()
for _ in range(N):
    dlg.refresh(); app.processEvents()
ms = (time.perf_counter() - t0) / N * 1000
dlg.close()
print("%.2f" % ms)
""",
    "config save": HEAD + """
from alicat_console.config import config_path, load_config, save_config
cfg = load_config(ROOT / "config.rig.json")
save_config(cfg, config_path())
N = 20
t0 = time.perf_counter()
for _ in range(N): save_config(cfg, config_path())
print("%.2f" % ((time.perf_counter() - t0) / N * 1000))
""",
}


def run(name: str, code: str) -> str:
    proc = subprocess.run([str(PY), "-c", code], cwd=ROOT, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    out = (proc.stdout or "").strip().splitlines()
    return out[-1] if out else "FAILED"


if __name__ == "__main__":
    print("%-34s %s" % ("case", "result"))
    for name, code in CASES.items():
        print("%-34s %s" % (name, run(name, code)))
