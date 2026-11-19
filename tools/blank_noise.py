"""Whitespace share with repeats: how much of the drift is measurement noise?"""
import os
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-blank2")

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
    # Freeze every animation: a moving needle changes the ink by ~1 pp, which
    # is the same size as the effect being measured.
    from PySide6.QtCore import QTimer
    for timer in card.findChildren(QTimer):
        timer.stop()
    for child in card.findChildren(object):
        phase = getattr(child, "_phase", None)
        if isinstance(phase, float):
            child._phase = 0.0
    card.update()
    for _ in range(3):
        app.processEvents()
    pix = card.grab()
    card.close()
    page = QImage(pix.width() + 24, pix.height() + 24, QImage.Format_ARGB32)
    page.fill(PAGE)
    p = QPainter(page)
    p.drawPixmap(12, 12, pix)
    p.end()
    return page


def blank_share(width_px: float) -> float:
    img = tile(width_px)
    left, top, right, bottom = img.width(), img.height(), -1, -1
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - PAGE.red()) + abs(c.green() - PAGE.green())
                    + abs(c.blue() - PAGE.blue())) > 6:
                left = min(left, x); right = max(right, x)
                top = min(top, y); bottom = max(bottom, y)
    empty = 0
    total = (right - left + 1) * (bottom - top + 1)
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            c = img.pixelColor(x, y)
            if c.red() >= 250 and c.green() >= 250 and c.blue() >= 250:
                empty += 1
    return empty / total


for width in (300, 460):
    runs = [blank_share(width) for _ in range(3)]
    print(f"tile {width}: {[round(100 * r, 2) for r in runs]}"
          f"  median {100 * median(runs):.2f}%")
