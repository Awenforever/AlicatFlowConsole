"""The real window: what the grid card actually is at the panel floor."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-real")

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
win = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
win.resize(1300, 720)
win.show()
for _ in range(10):
    app.processEvents()

board = win.card_board
print("mode:", board.mode, "board width:", board.width(),
      "floor:", board.grid_min_width(), "cols:", board._columns())
cards = list(board.cards.values())
print("cards:", len(cards))
if cards:
    card = cards[0]
    print("first card:", card.width(), "x", card.height(),
          "ui_scale:", getattr(card, '_ui_scale', None))
    # Freeze the whole window: the demo worker would otherwise push a new
    # snapshot between the forced one and the grab.
    for timer in win.findChildren(QTimer):
        timer.stop()
    for timer in card.findChildren(QTimer):
        timer.stop()
    # Drain anything already queued, then inject the baseline values and grab
    # without letting another event through.
    for _ in range(6):
        app.processEvents()
    from alicat_console.models import DeviceSnapshot
    card.update_snapshot(DeviceSnapshot(
        device_id=card.device.id, unit_id=card.device.unit_id, online=True,
        setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
        pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85), 400.0)
    print("injected: gauge.window=", card.gauge.window,
          "setpoint=", card.gauge.setpoint)
    for child in card.findChildren(object):
        if isinstance(getattr(child, "_phase", None), float):
            child._phase = 0.0
    card.update()
    card.grab().save(str(ROOT / "runtime" / "real-card.png"))
    print("saved real-card.png")
win.grab().save(str(ROOT / "runtime" / "real-window.png"))
print("saved real-window.png")
