
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r51"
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
        s.online = True; s.gas = d.gas
        s.mass_flow = 100.0 + i; s.setpoint = 100.0 + i
        s.latency_ms = 40; s.status = ["OK"]
        if i == 0:
            s.error = "串口读取超时（已重试 3 次），请检查 USB 线缆"
        out.append(s)
    return out

base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for width, height in ((1180, 720), (900, 600)):
    d = DiagnosticsDialog(cfg, snaps, None)
    d.resize(width, height); d.show()
    for _ in range(4): app.processEvents()
    d.tabs.setCurrentIndex(1)
    for _ in range(6): app.processEvents()
    t = d.device_table
    print(f"{width}: row0 height {t.rowHeight(0)} col-width {t.columnWidth(8)}")
    d.grab().save(base + rf"\diag-longerr-{width}.png")
    d.close(); d.deleteLater()
