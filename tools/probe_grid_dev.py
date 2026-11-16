
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r152"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.models import DeviceSnapshot
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1500, 950); win.show()
end = time.monotonic() + 1.0
while time.monotonic() < end: app.processEvents()
win.cfg.ui_view_mode_manual = True
win._set_view_mode("grid", adjust_width=False)
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()
card = next(iter(win.card_board.cards.values()))
device = card.device
card._settle = type("Settled", (), {"update": lambda *a, **k: "ok"})()
class FakeWarn:
    text = "CH4 供气压力低于 50 kPa"
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for value in (47.5, 0.012):
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          gas=device.gas, setpoint=40.0, mass_flow=value,
                          pressure=101.3, temperature=24.0)
    card.update_snapshot(snap, 40.0, supply_warning=FakeWarn())
    for _ in range(4): app.processEvents()
    print("actual", value, "-> alert:", repr(card.alert.text()))
    print("   tooltip:", repr(card.alert.toolTip()))
    card.alert.setText(card.alert.text())
    card.grab().save(born + rf"\grid-alert-{str(value).replace('.', '_')}.png")
