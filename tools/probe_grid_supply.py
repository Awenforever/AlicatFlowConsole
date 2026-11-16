
"""Grid: supply-only warning must leave the tile quiet; list keeps it."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r161"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import DeviceConfig
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM", full_scale=500.0,
                      decimals=3, unit_id="A", port_id="COM9", role="fuel")

class Warn:
    text = "实际仅 67% 设定值；检查气源压力"

def make(mode, actual, setpoint):
    card = DeviceCard(device, 0, view_mode=mode)
    if mode == "grid":
        card.resize(340, 260); card.set_grid_height(260)
    else:
        card.resize(600, 0)
    card.show()
    snap = DeviceSnapshot(device_id="d1", unit_id="A", online=True, gas="CH4",
                          setpoint=setpoint, mass_flow=actual, pressure=101.3,
                          temperature=24.0)
    card.update_snapshot(snap, setpoint, supply_warning=Warn())
    for _ in range(6): app.processEvents()
    card._alert_anim and card._alert_anim.setCurrentTime(card._alert_anim.duration())
    for _ in range(2): app.processEvents()
    return card

born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
g = make("grid", 118.6, 177.03)          # supply only (deviation 33% is settling? force)
print("grid  text:", repr(g.alert.text()), "visible:", g.alert.isVisible())
print("grid  tip :", repr(g.alert.toolTip())[:70])
g.grab().save(born + r"\grid-supply-only.png")

l = make("list", 118.6, 177.03)
print("list  text:", repr(l.alert.text()), "visible:", l.alert.isVisible())
l.grab().save(born + r"\list-supply.png")
