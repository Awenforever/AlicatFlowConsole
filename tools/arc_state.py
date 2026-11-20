"""Why does the arc differ: gauge state in the board vs standalone."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-arc")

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


def snapshot():
    return DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)


def gauge_state(card, label):
    g = card.gauge
    print(f"{label:12} window={g.window} setpoint={g.setpoint} actual={g.actual}"
          f" full_scale={g.full_scale} tone={g.alert_tone} scale={g.scale}")


alone = DeviceCard(device, 0, view_mode="grid")
alone.update_snapshot(snapshot(), 400.0)
alone.setFixedSize(300, 222)
alone.show()
for _ in range(5):
    app.processEvents()
gauge_state(alone, "standalone")

board = CardBoard(mode="grid")
card = DeviceCard(device, 0, view_mode="grid")
board.add_card(card)
card.update_snapshot(snapshot(), 400.0)
board.setFixedWidth(608)
board.resize(608, 500)
board.show()
for _ in range(8):
    app.processEvents()
board._apply_order()
for _ in range(6):
    app.processEvents()
gauge_state(card, "in board")
print("card size in board:", card.width(), card.height())
