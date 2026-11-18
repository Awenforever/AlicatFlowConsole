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
device.pipe_diameter_mm = 3.18
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=0.0, mass_flow=0.02, volumetric_flow=0.02,
                      pressure=14.88, temperature=16.9, gas='CH4',
                      gauge_zero=14.87)
for width in (590, 640, 700, 760):
    card = DeviceCard(device, 0, view_mode='list')
    card.update_snapshot(snap, 0.0)
    card.show()
    card.setFixedWidth(width)
    app.processEvents()
    row = card._top_row
    print(f'card={width} row={row.geometry().width()} needed={row.sizeHint().width()}'
          f' identity={card.identity.width()} temp={card.temp_label.width()}'
          f' press={card.pressure_label.width()} vel={card.velocity_label.width()}')
    card.deleteLater()