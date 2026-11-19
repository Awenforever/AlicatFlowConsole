"""Print the design-time geometry of one grid card at scale 1.0."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
CFG = load_config(ROOT / "config.rig.json")
device = CFG.devices[0]
card = DeviceCard(device, 0, view_mode="grid")
card.setFixedSize(300, 222)
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                      pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
card.update_snapshot(snap, 400.0)
card.show()
for _ in range(6):
    app.processEvents()

named = [
    ("card", card), ("gas_button", card.gas_button), ("identity", card.identity),
    ("role", card.role_emoji), ("settings", card.settings_btn),
    ("source", card.source_btn), ("drag", card.drag_handle),
    ("setpoint_box", card.setpoint_box), ("grid_setpoint", card.grid_setpoint),
    ("gauge", card.gauge), ("right_slot", card._right_slot),
    ("mini", card.mini), ("grid_range", card.grid_range),
    ("temp", card.temp_label), ("pressure", card.pressure_label),
    ("velocity", card.velocity_label),
]
print(f"{'widget':14} {'x':>4} {'y':>4} {'w':>4} {'h':>4}  font")
for name, widget in named:
    if widget is None:
        continue
    geo = widget.geometry()
    font = widget.font()
    print(f"{name:14} {geo.x():4} {geo.y():4} {geo.width():4} {geo.height():4}"
          f"  {font.pixelSize() if font.pixelSize() > 0 else font.pointSizeF()}")
