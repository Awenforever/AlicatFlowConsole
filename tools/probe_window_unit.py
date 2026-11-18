import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.show()
app.processEvents()
print('cards:', list(win.cards))
device = cfg.devices[0]
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.8, volumetric_flow=376.5,
                      pressure=14.81, temperature=18.2, gas=device.gas)
win._last_snapshots = {device.id: snap}
win.apply_pressure_unit('PSIA')
app.processEvents()
print('PSIA ->', win.cards[device.id].pressure_label.text())
win.cfg.ui_pressure_unit = 'kPa'
win.apply_pressure_unit('kPa')
app.processEvents()
print('kPa  ->', win.cards[device.id].pressure_label.text())