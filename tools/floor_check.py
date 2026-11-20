"""The app's real minimum: board at its floor, card geometry and pixels."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-floor")

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QImage, QPainter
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
PAGE = QColor("#E9EDF3")

board = CardBoard(mode="grid")
board.setFixedWidth(int(board.grid_min_width()))
cards = []
for index, device in enumerate(CFG.devices[:2]):
    card = DeviceCard(device, index, view_mode="grid")
    board.add_card(card)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas=device.gas, gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    cards.append(card)
board.resize(int(board.grid_min_width()), 500)
board.show()
for _ in range(8):
    app.processEvents()
board._apply_order()
for _ in range(8):
    app.processEvents()

first = cards[0]
print(f"board width {board.width()}  (floor {board.grid_min_width():.0f})")
print(f"card {first.width()}x{first.height()}  ui_scale={getattr(first, '_ui_scale', None)}")
pix = board.grab()
pix.save(str(ROOT / "runtime" / "board-floor.png"))
# The card on its own, animations frozen: no selection ring, no needle drift.
for timer in first.findChildren(QTimer):
    timer.stop()
for child in first.findChildren(object):
    if isinstance(getattr(child, "_phase", None), float):
        child._phase = 0.0
first.setSelected(False) if hasattr(first, "setSelected") else None
first.update()
for _ in range(3):
    app.processEvents()
first.grab().save(str(ROOT / "runtime" / "floor-card.png"))
print("saved board-floor.png and floor-card.png")
