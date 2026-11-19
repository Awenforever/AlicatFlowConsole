"""Print the effective font sizes of a card at two zooms."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-fonts")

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


def build(scale):
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    card.set_grid_height(round(222 * scale))
    card.set_ui_scale(scale)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    card.setFixedSize(round(300 * scale), round(222 * scale))
    card.show()
    for _ in range(5):
        app.processEvents()
    return card


for scale in (1.0, 1.45):
    card = build(scale)
    print(f"--- scale {scale} (card {card.width()}x{card.height()}) ---")
    for name, widget in (("gas", card.gas_button), ("setpoint", card.setpoint_box.input),
                         ("gauge", card.gauge), ("mini", card.mini),
                         ("right_slot", card._right_slot),
                         ("range", card.grid_range), ("temp", card.temp_label)):
        f = widget.font()
        geo = widget.geometry()
        print(f"  {name:10} {geo.width():4}x{geo.height():3} at {geo.x():3},{geo.y():3}"
              f" pixel={f.pixelSize()}")
    card.close()
