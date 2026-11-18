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
device = next(d for d in cfg.devices if d.id == "ch4_fuel")
device.pipe_diameter_mm = 3.18
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=500.0, mass_flow=498.7, volumetric_flow=471.2,
                      pressure=14.81, temperature=18.2, gas='CH4')

def find(layout, widget):
    for i in range(layout.count()):
        sub = layout.itemAt(i).layout()
        if sub is None:
            continue
        if sub.indexOf(widget) >= 0:
            return sub
        hit = find(sub, widget)
        if hit is not None:
            return hit
    return None

card = DeviceCard(device, 0, view_mode='grid')
card.set_grid_height(260)
card.set_pressure_unit('PSIA')
card.update_snapshot(snap, 500.0)
card.resize(900, 260)
card.show()
app.processEvents()
meta = find(card.layout(), card.temp_label)
print('meta sizeHint   =', meta.sizeHint().width())
print('meta minimumSize=', meta.minimumSize().width())
row = card._top_row
print('top row sizeHint=', row.sizeHint().width())
print('card sizeHint   =', card.sizeHint().width())
print('card minimumSizeHint =', card.minimumSizeHint().width())