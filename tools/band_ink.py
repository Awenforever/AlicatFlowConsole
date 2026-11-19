"""Which band gains whitespace when the tile grows?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-bands")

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
DESIGN = (CardBoard.DESIGN_W, CardBoard.DESIGN_H)


def tile(width_px: float) -> QImage:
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
    from PySide6.QtCore import QTimer
    for timer in card.findChildren(QTimer):
        timer.stop()
    for child in card.findChildren(object):
        if isinstance(getattr(child, "_phase", None), float):
            child._phase = 0.0
    card.update()
    for _ in range(3):
        app.processEvents()
    pix = card.grab()
    card.close()
    return pix.toImage()


bands = {"header": (0, 35), "setpoint": (35, 60), "dial": (60, 200), "meta": (200, 222)}
for width in (300, 460):
    img = tile(width)
    scale = img.width() / DESIGN[0]
    print(f"tile {img.width()}x{img.height()} (scale {scale:.3f})")
    for name, (y0, y1) in bands.items():
        Y0, Y1 = round(y0 * scale), round(y1 * scale)
        ink = 0
        total = 0
        for y in range(Y0, min(Y1, img.height())):
            for x in range(img.width()):
                c = img.pixelColor(x, y)
                total += 1
                if not (c.red() >= 250 and c.green() >= 250 and c.blue() >= 250):
                    ink += 1
        print(f"   {name:9} ink {100 * ink / max(1, total):5.2f}%"
              f" of a band {img.width()}x{Y1 - Y0}")
