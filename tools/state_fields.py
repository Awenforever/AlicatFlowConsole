"""What state does the real card carry that a fresh card does not?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-state2")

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


def face(card, label):
    g, m = card.gauge, card.mini
    print(f"{label:12} gauge.window={g.window} mini.window={m.window}"
          f" gauge.setpoint={g.setpoint} mini.setpoint={m.setpoint}"
          f" card.window={getattr(card, '_window', None)}")


fresh = DeviceCard(device, 0, view_mode="grid")
fresh.update_snapshot(DeviceSnapshot(
    device_id=device.id, unit_id=device.unit_id, online=True, setpoint=400.0,
    mass_flow=398.7, volumetric_flow=398.7, pressure=14.85, temperature=17.0,
    gas="CH4", gauge_zero=14.85), 400.0)
face(fresh, "fresh")

win = MainWindow(CFG, demo=True)
win.resize(1120, 700)
win.show()
for _ in range(10):
    app.processEvents()
for timer in win.findChildren(QTimer):
    timer.stop()
card = list(win.card_board.cards.values())[0]
print("real card size:", card.width(), card.height())
face(card, "real")
