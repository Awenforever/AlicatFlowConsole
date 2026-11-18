import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontMetrics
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

card = DeviceCard(device, 0, view_mode='list')
fm = QFontMetrics(card.temp_label.font())
print('--- label width budget (9.5px / 11.8px meta font) ---')
for text in ('气体温度 18.2 °C', '绝压 14.81 PSIA', '估算流速 0.79 m/s',
             '18.2 °C', '14.81 PSIA', '0.79 m/s'):
    w = fm.horizontalAdvance(text)
    print(f'  {text!r:26} {w:4}px')

for width in (560, 760, 900, 1200):
    c = DeviceCard(device, 0, view_mode='list')
    c.resize(width, 0)
    c.update_snapshot(snap, 500.0)
    c.show()
    app.processEvents()
    print(f'list w={width}: identity={c.identity.width()}px  meta={c._meta_row.geometry().width()}px')
    c.deleteLater()

for width in (206, 300, 460):
    c = DeviceCard(device, 0, view_mode='grid')
    c.resize(width, 260)
    c.set_grid_height(260)
    c.update_snapshot(snap, 500.0)
    c.show()
    app.processEvents()
    print(f'grid w={width}: meta={c._meta_row.geometry().width()}px')
    c.deleteLater()