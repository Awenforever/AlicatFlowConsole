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
from alicat_console.ui.main_window import DeviceCard
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
device = cfg.devices[0]
card = DeviceCard(device, 0, view_mode='list')
print('before:', card.actual.styleSheet())
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=400.0, mass_flow=-398.7, volumetric_flow=-376.5,
                      pressure=14.87, temperature=17.0, gas='CH4', gauge_zero=14.87)
card.update_snapshot(snap, 400.0)
print('after :', card.actual.styleSheet())
print('palette :', card.actual.palette().color(card.actual.foregroundRole()).name())
print('sign    :', repr(card.actual_sign.text()))