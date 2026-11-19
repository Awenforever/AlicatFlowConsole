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
                      setpoint=0.0, mass_flow=-0.02, volumetric_flow=-0.019,
                      pressure=14.85, temperature=17.4, gas='CH4', gauge_zero=14.85)
for width in (676, 660, 640, 620):
    card = DeviceCard(device, 0, view_mode='list')
    card.resize(width, 116)
    card.show()
    app.processEvents()
    for _ in range(3):
        card.update_snapshot(snap, 0.0)
        app.processEvents()
    print(f'w={width} temp={card.temp_label.text()!r} identity={card.identity.text()!r}')
    card.close()