
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r42"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()

def snaps():
    out = []
    for i, d in enumerate(cfg.devices):
        s = DeviceSnapshot(device_id=d.id, unit_id=d.unit_id)
        s.online = True
        s.gas = d.gas; s.unit_label = d.unit
        s.mass_flow = 157.3 + i; s.setpoint = 157.3 + i
        s.pressure = 101.3; s.temperature = 24.0
        s.volumetric_flow = 158.0
        s.latency_ms = 40 + i * 5
        s.firmware = "A 10v05"
        s.status = ["OK"]
        out.append(s)
    return out

d = DiagnosticsDialog(cfg, snaps, None)
d.show()
for _ in range(4): app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for idx, name in enumerate(("issues", "devices", "ports", "frames", "config")):
    d.tabs.setCurrentIndex(idx)
    for _ in range(3): app.processEvents()
    d.grab().save(base + rf"\diag-{name}.png")
print("saved; findings:", len(d._findings))
