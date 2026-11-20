"""Does the scan-apply path actually connect, or does it die silently?"""
import os
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HOME = ROOT / "runtime" / ("apply-home-" + time.strftime("%H%M%S"))
HOME.mkdir(parents=True, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(HOME)

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import config_path, load_config, save_config
from alicat_console.discovery import DiscoveredDevice
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

save_config(load_config(ROOT / "config.rig.json"), config_path())
win = MainWindow(load_config(config_path()), demo=False)
win.show()
for _ in range(8):
    app.processEvents()

item = DiscoveredDevice(
    port="COM11", description="Prolific PL2303GT", unit_id="F", gas="C2H4",
    pressure=14.82, temperature=17.3, mass_flow=0.0, setpoint=0.0,
    firmware="10v09.0-R24", control="mass_flow", manufacturer="Alicat",
    decimals=2, raw="F +014.82 +017.33 +0.00 +0.00 +0.00 C2H4",
    setpoint_raw="F +000.00 +000.00 12 SCCM", full_scale=12.0, unit="SCCM",
)
print("device before:", [d.id for d in win.cfg.devices])
try:
    win._apply_discovered_devices([item])
    print("apply returned normally")
except Exception:
    print("APPLY RAISED:")
    traceback.print_exc()
print("devices after:", [(d.id, d.unit_id, d.port_id, d.enabled, d.full_scale)
                         for d in win.cfg.devices])
print("ports after:", [(p.id, p.port) for p in win.cfg.ports])
print("worker:", bool(win.worker), "connected:", win.connected)
win._force_close = True
win.close()
