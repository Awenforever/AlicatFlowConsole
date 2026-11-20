"""Text actually shown by the real card vs the reference card."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-text")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard, MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
CFG = load_config(ROOT / "config.rig.json")
device = CFG.devices[0]
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                      pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)


def texts(card, label):
    print(f"--- {label}")
    print("  device:", card.device.gas, card.device.unit_id, card.device.full_scale,
          card.device.unit, card.device.decimals)
    print("  gas_button:", repr(card.gas_button.text()))
    print("  identity:", repr(card.identity.text()))
    print("  setpoint:", repr(card.setpoint_box.input.text()))
    print("  range:", repr(card.grid_range.text()))
    print("  temp:", repr(card.temp_label.text()), "pressure:",
          repr(card.pressure_label.text()), "velocity:", repr(card.velocity_label.text()))


fresh = DeviceCard(device, 0, view_mode="grid")
fresh.update_snapshot(snap, 400.0)
texts(fresh, "fresh")

win = MainWindow(CFG, demo=True)
win.resize(1120, 700)
win.show()
for _ in range(10):
    app.processEvents()
for timer in win.findChildren(QTimer):
    timer.stop()
for _ in range(6):
    app.processEvents()
card = list(win.card_board.cards.values())[0]
card.update_snapshot(snap, 400.0)
texts(card, "real")
