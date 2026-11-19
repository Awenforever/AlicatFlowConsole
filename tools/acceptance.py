"""The operator's acceptance test: min tile and max tile, normalised, overlap."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-accept")

from PySide6.QtCore import Qt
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
NORM_W, NORM_H = 600, 444


def render_card(width_px: float) -> QImage:
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    scale = width_px / CardBoard.DESIGN_W
    card.set_grid_height(round(CardBoard.DESIGN_H * scale))
    card.set_ui_scale(scale)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    card.setFixedSize(round(width_px), round(CardBoard.DESIGN_H * scale))
    card.show()
    for _ in range(6):
        app.processEvents()
    pix = card.grab()
    card.close()
    return pix.toImage().scaled(NORM_W, NORM_H, Qt.IgnoreAspectRatio,
                                Qt.SmoothTransformation)


small = render_card(CardBoard.GRID_CARD_MIN)
large = render_card(CardBoard.GRID_CARD_MAX)
small.save(str(ROOT / "runtime" / "accept-min.png"))
large.save(str(ROOT / "runtime" / "accept-max.png"))

total = count = 0
for y in range(NORM_H):
    for x in range(NORM_W):
        a, b = small.pixelColor(x, y), large.pixelColor(x, y)
        total += (abs(a.red() - b.red()) + abs(a.green() - b.green())
                  + abs(a.blue() - b.blue())) / 3
        count += 1
print("min card", CardBoard.GRID_CARD_MIN, "max card", CardBoard.GRID_CARD_MAX)
print("normalised mean diff", round(total / count, 2))

sheet = QImage(NORM_W * 2 + 12, NORM_H, QImage.Format_ARGB32)
sheet.fill(QColor("#DDDDDD"))
p = QPainter(sheet)
p.drawImage(0, 0, small)
p.drawImage(NORM_W + 12, 0, large)
p.end()
print("saved", sheet.save(str(ROOT / "runtime" / "accept-side.png")))
