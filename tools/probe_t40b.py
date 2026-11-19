import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout
from PySide6.QtGui import QPixmap, QPainter, QColor, QImage
from PySide6.QtCore import Qt, QRect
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
row.setContentsMargins(10, 10, 10, 10)
row.setSpacing(10)
for value in (398.7, -398.7):
    device = cfg.devices[0]
    card = DeviceCard(device, 0, view_mode='grid')
    card.setFixedSize(320, 220)
    snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=400.0, mass_flow=value, volumetric_flow=value,
                          pressure=14.85, temperature=17.0, gas='CH4', gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    row.addWidget(card)
holder.show()
app.processEvents()
for _ in range(3):
    app.processEvents()
pix = holder.grab()
big = pix.scaled(pix.width() * 2, pix.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
out = root / "docs" / "screens" / "t40-grid-sign.png"
print('saved=', big.save(str(out)))