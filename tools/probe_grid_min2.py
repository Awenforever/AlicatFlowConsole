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
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
                      pressure=14.88, temperature=17.1, gas='CH4',
                      gauge_zero=14.87)
card = DeviceCard(device, 0, view_mode='grid')
card.set_grid_height(260)
card.update_snapshot(snap, 0.0)
card.show()
app.processEvents()
print('card minimumSizeHint =', card.minimumSizeHint().width())
print('temp  hint =', card.temp_label.sizeHint().width(), 'min =', card.temp_label.minimumSizeHint().width())
print('press hint =', card.pressure_label.sizeHint().width())
print('vel   hint =', card.velocity_label.sizeHint().width())
print('gauge min =', card.gauge.minimumSizeHint().width())
print('mini  min =', card.mini.minimumSizeHint().width() if card.mini else None)
print('setpoint row min =', card._scale_frame.minimumSizeHint().width() if hasattr(card, '_scale_frame') else 'n/a')