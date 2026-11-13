
"""Force a grid tile into alarm and see whether the strip is on-card."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-alert2"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.supply import SupplyWarning
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
cfg = load_config(None)
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
app.processEvents()
if getattr(w.view_btn, "mode", "list") != "grid":
    w._on_view_toggle()
app.processEvents()
card = next(iter(w.cards.values()))
print("is_grid:", card.is_grid, "card h:", card.height())
dev = card.device
snap = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
snap.online = True
snap.mass_flow = dev.full_scale * 0.15
snap.setpoint = dev.full_scale * 0.5
snap.gas = "N2" if (dev.gas or "").upper() != "N2" else "CH4"
snap.unit_label = dev.unit
warn = SupplyWarning("warning", "实际仅 30% 设定值；检查气瓶/供气压力")
card.update_snapshot(snap, dev.full_scale * 0.5, warn)
for _ in range(30):
    app.processEvents()
    import time; time.sleep(0.03)
print("alarms:", card._state.alarms)
print("alert text:", repr(card.alert.text()))
print("alert visible:", card.alert.isVisible())
print("band visible:", card.alert_band.isVisible())
g = card.alert.geometry(); b = card.alert_band.geometry()
print("alert geo:", g.x(), g.y(), g.width(), g.height())
print("band  geo:", b.x(), b.y(), b.width(), b.height())
print("card rect:", card.rect().x(), card.rect().y(), card.width(), card.height())
print("alert bottom inside card:", g.bottom() <= card.height())
