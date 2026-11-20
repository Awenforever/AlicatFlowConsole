"""Construction state vs scaled-to-1.0 state: what actually changes?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-2st")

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


def build(applied: bool):
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    card.set_grid_height(222)
    if applied:
        card._ui_scale = -1.0
        card.set_ui_scale(1.0)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    card.setFixedSize(300, 222)
    card.show()
    for _ in range(6):
        app.processEvents()
    img = card.grab().toImage()
    facts = {
        "setpoint_box": (card.setpoint_box.width(), card.setpoint_box.height()),
        "input": (card.setpoint_box.input.width(), card.setpoint_box.input.height()),
        "gauge": (card.gauge.width(), card.gauge.height()),
        "range": (card.grid_range.width(), card.grid_range.height()),
        "temp": (card.temp_label.width(), card.temp_label.height()),
        "frame": card._scale_frame.height(),
        "right_slot": card._right_slot.width(),
        "mini": (card.mini.width(), card.mini.height()),
    }
    card.close()
    return img, facts


a, fa = build(False)
b, fb = build(True)
a.save(str(ROOT / "runtime" / "state-constructed.png"))
b.save(str(ROOT / "runtime" / "state-applied.png"))
print("constructed:", fa)
print("applied    :", fb)
for key in fa:
    if fa[key] != fb[key]:
        print("  DIFF", key, fa[key], "->", fb[key])
