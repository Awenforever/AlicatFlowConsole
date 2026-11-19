"""Who resets the setpoint box height?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-sp")

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import CardBoard, DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
CFG = load_config(ROOT / "config.rig.json")
device = CFG.devices[0]
card = DeviceCard(device, 0, view_mode="grid")
box = card.setpoint_box
print("after build:", box.height(), box.minimumHeight(), box.maximumHeight())
card.set_grid_height(round(CardBoard.DESIGN_H * 1.31))
card.set_ui_scale(1.31)
print("after scale:", box.height(), box.minimumHeight(), box.maximumHeight())
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                      pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
card.update_snapshot(snap, 400.0)
print("after snapshot:", box.height(), box.minimumHeight(), box.maximumHeight())
card.setFixedSize(392, 290)
card.show()
for _ in range(5):
    app.processEvents()
print("after show:", box.height(), box.minimumHeight(), box.maximumHeight())
