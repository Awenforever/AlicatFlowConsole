
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r25"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)

def snap_for(device_id):
    dev = next((d for d in cfg.devices if d.id == device_id), None)
    if dev is None:
        return None
    s = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
    s.online = device_id != "n2_250"
    s.gas = dev.gas
    s.unit_label = dev.unit
    s.mass_flow = 157.36 if dev.id == "ch4_main" else 52.45
    s.setpoint = 157.36 if dev.id == "ch4_main" else 52.45
    s.firmware = "A 10v05"
    return s

dlg = SettingsDialog(cfg, [], None,
                     stats_provider=lambda: {"memory_mb": 214, "peak_mb": 305,
                                             "working_set_mb": 262, "trend_points": 1240,
                                             "log_rows": 386, "poll_ms": 200, "level": "ok"},
                     snapshot_for=snap_for)
dlg.show()
for _ in range(4):
    app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
dlg.grab().save(base + r"\gset-dashboard.png")
print("cards:", [c.text().splitlines()[1] for c in dlg._dash_cards])
