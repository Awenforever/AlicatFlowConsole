"""Bitmap canvas prototype: one design render, blitted at any tile size."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-bmp")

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
PAGE = QColor("#E9EDF3")
MARGIN = 16


def design_bitmap() -> QImage:
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    card.set_grid_height(int(CardBoard.DESIGN_H))
    card.set_ui_scale(1.0)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    card.setFixedSize(int(CardBoard.DESIGN_W), int(CardBoard.DESIGN_H))
    card.show()
    for _ in range(6):
        app.processEvents()
    pix = card.grab()
    card.close()
    return pix.toImage()


design = design_bitmap()
design.save(str(ROOT / "runtime" / "bitmap-design.png"))
print("design", design.width(), design.height())


def tile(width_px: int) -> QImage:
    height = round(width_px * CardBoard.DESIGN_H / CardBoard.DESIGN_W)
    scaled = design.scaled(width_px, height, Qt.IgnoreAspectRatio,
                           Qt.SmoothTransformation)
    page = QImage(width_px + 2 * MARGIN, height + 2 * MARGIN, QImage.Format_ARGB32)
    page.fill(PAGE)
    p = QPainter(page)
    p.drawImage(MARGIN, MARGIN, scaled)
    p.end()
    return page


for width in (240, 460):
    img = tile(width)
    img.save(str(ROOT / "runtime" / f"bm-{width}.png"))
    print(width, img.width(), img.height())
