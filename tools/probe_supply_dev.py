
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r168"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import DeviceConfig
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard
from alicat_console.ui.view_state import build_device_view_state

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM", full_scale=500.0,
                      decimals=3, unit_id="A", port_id="COM9", role="fuel")

class Warn:
    text = "实际仅 67% 设定值；检查气源压力"

def snap(actual, setpoint=475.0):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True, gas="CH4",
                          setpoint=setpoint, mass_flow=actual, pressure=101.3,
                          temperature=24.0)

state = build_device_view_state(device, snap(300.0), target=475.0,
                                supply_warning=Warn(), tolerance_pct=2.0, settle="")
print("alarms:", state.alarms)

state2 = build_device_view_state(device, snap(470.0), target=475.0,
                                 supply_warning=Warn(), tolerance_pct=2.0, settle="settling")
print("settling alarms:", state2.alarms)

def render(mode):
    card = DeviceCard(device, 0, view_mode=mode)
    if mode == "grid":
        card.resize(340, 260); card.set_grid_height(260)
    else:
        card.resize(600, 0)
    card._settle = type("S", (), {"update": lambda *a, **k: "ok"})()
    card.update_snapshot(snap(300.0), 475.0, supply_warning=Warn())
    card.show()
    for _ in range(6): app.processEvents()
    if card._alert_anim:
        card._alert_anim.setCurrentTime(card._alert_anim.duration())
        app.processEvents()
    return card

born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
g = render("grid"); print("grid :", repr(g.alert.text())); g.grab().save(born + r"\grid-supply-dev.png")
l = render("list"); print("list :", repr(l.alert.text())); l.grab().save(born + r"\list-supply-dev.png")
