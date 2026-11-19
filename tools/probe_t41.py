import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout
from PySide6.QtCore import Qt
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
holder = QWidget()
row = QHBoxLayout(holder)
snaps = [(0, 0.0), (1, -398.7)]
for index, value in snaps:
    device = cfg.devices[index]
    card = DeviceCard(device, index, view_mode='grid')
    card.setFixedSize(330, 230)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=0.0, mass_flow=value, volumetric_flow=value,
                          pressure=14.85, temperature=17.0, gas=device.gas, gauge_zero=14.85)
    card.update_snapshot(snap, 0.0)
    row.addWidget(card)
holder.show()
for _ in range(4):
    app.processEvents()
pix = holder.grab()
big = pix.scaled(pix.width() * 2, pix.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
out = root / "docs" / "screens" / "t41-grid-unit.png"
print('saved=', big.save(str(out)))