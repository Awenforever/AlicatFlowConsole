
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r56"
from PySide6.QtWidgets import QApplication, QPushButton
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
        s.online = i != 2; s.gas = d.gas
        s.mass_flow = 157.3 + i; s.setpoint = 157.3 + i
        s.latency_ms = 40 + i * 5; s.status = ["OK"]
        s.retry_count = 2 if i == 3 else 0
        out.append(s)
    return out

base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
d = DiagnosticsDialog(cfg, snaps, None)
d.resize(1180, 720); d.show()
for _ in range(4): app.processEvents()
for idx, name in enumerate(("issues", "devices", "ports", "frames", "config")):
    d.tabs.setCurrentIndex(idx)
    for _ in range(4): app.processEvents()
    d.grab().save(base + rf"\diag2-{name}.png")

# scroll retention on the config tab
d.tabs.setCurrentIndex(4)
for _ in range(4): app.processEvents()
bar = d.config_text.verticalScrollBar()
bar.setValue(30)
before = bar.value()
for _ in range(3):
    d.refresh()
    for _ in range(3): app.processEvents()
print("config scroll before:", before, "after 3 refreshes:", bar.value())

# how many open-settings buttons remain on the issues page
d.tabs.setCurrentIndex(0)
for _ in range(4): app.processEvents()
labels = [b.text() for b in d.issues_host.findChildren(QPushButton)]
print("issue buttons:", labels)
