import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel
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
col = QVBoxLayout(holder)
caption = QLabel('列表视图')
caption.setStyleSheet('font-size:12px; color:#667085;')
col.addWidget(caption)
device = cfg.devices[0]
card = DeviceCard(device, 0, view_mode='list')
card.setFixedWidth(820)
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
                      pressure=14.85, temperature=17.0, gas=device.gas, gauge_zero=14.85)
card.update_snapshot(snap, 0.0)
col.addWidget(card)
caption2 = QLabel('网格视图')
caption2.setStyleSheet('font-size:12px; color:#667085;')
col.addWidget(caption2)
tile = DeviceCard(cfg.devices[1], 1, view_mode='grid')
tile.setFixedSize(330, 230)
snap2 = DeviceSnapshot(device_id=cfg.devices[1].id, unit_id=cfg.devices[1].unit_id,
                       online=True, setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
                       pressure=14.9, temperature=17.0, gas=cfg.devices[1].gas, gauge_zero=14.9)
tile.update_snapshot(snap2, 0.0)
col.addWidget(tile)
holder.show()
for _ in range(5):
    app.processEvents()
print('list identity =', repr(card.identity.text()))
print('grid identity =', repr(tile.identity.text()))
pix = holder.grab()
big = pix.scaled(pix.width() * 2, pix.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
out = root / "docs" / "screens" / "t41-grid-and-list.png"
print('saved=', big.save(str(out)))