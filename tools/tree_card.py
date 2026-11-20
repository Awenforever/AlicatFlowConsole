"""Grab the first grid card from a real MainWindow of a given source tree."""
import os
import sys
from pathlib import Path

tree = Path(sys.argv[1])
out = Path(sys.argv[2])
sys.path.insert(0, str(tree))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-tree")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

CFG = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
win = MainWindow(CFG, demo=False)
win.resize(1120, 700)
win.show()
for _ in range(10):
    app.processEvents()

board = win.card_board
board.setFixedWidth(608)
win.resize(1120, 700)
for _ in range(6):
    app.processEvents()
win.card_board._apply_order()
for _ in range(6):
    app.processEvents()

for timer in win.findChildren(QTimer):
    timer.stop()
for _ in range(4):
    app.processEvents()

card = list(board.cards.values())[0]
device = card.device
card.update_snapshot(DeviceSnapshot(
    device_id=device.id, unit_id=device.unit_id, online=True, setpoint=400.0,
    mass_flow=398.7, volumetric_flow=398.7, pressure=14.85, temperature=17.0,
    gas="CH4", gauge_zero=14.85), 400.0)
card.update()
print("  gas_button:", card.gas_button.geometry(), "text", repr(card.gas_button.text()))
print("  identity  :", card.identity.geometry(), "text", repr(card.identity.text()),
      "visible", card.identity.isVisible())
print("  settings  :", card.settings_btn.geometry())
print("  source    :", card.source_btn.geometry())
print("  grip      :", card.drag_handle.geometry())
print("  frame     :", card._scale_frame.geometry())
print("  gauge     :", card.gauge.geometry())
print("  meta y    :", card.temp_label.mapTo(card, card.temp_label.rect().topLeft()))
card.grab().save(str(out))
print(f"tree={tree.name} card={card.width()}x{card.height()}"
      f" style={'GLASS' if 'GLASS_STYLE' in app.styleSheet() else 'APP'}")
print("saved", out)
