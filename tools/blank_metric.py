"""Whitespace share of a tile: the operator's metric (2026-11-20).

A tile that grows without its content growing shows more empty card per unit
of content; the share of blank pixels rises.  The rule: at any panel width the
blank share may not exceed the share at the minimum tile.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-blank")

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
MARGIN = 12


def tile(width_px: float) -> QImage:
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    scale = width_px / CardBoard.DESIGN_W
    card.set_grid_height(round(CardBoard.DESIGN_H * scale))
    card._ui_scale = -1.0   # bypass the delta guard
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
    page = QImage(pix.width() + 2 * MARGIN, pix.height() + 2 * MARGIN,
                  QImage.Format_ARGB32)
    page.fill(PAGE)
    p = QPainter(page)
    p.drawPixmap(MARGIN, MARGIN, pix)
    p.end()
    return page


def card_box(img: QImage):
    left, top, right, bottom = img.width(), img.height(), -1, -1
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - PAGE.red()) + abs(c.green() - PAGE.green())
                    + abs(c.blue() - PAGE.blue())) > 6:
                left = min(left, x); right = max(right, x)
                top = min(top, y); bottom = max(bottom, y)
    return left, top, right - left + 1, bottom - top + 1


def blank_share(crop: QImage):
    empty = 0
    total = crop.width() * crop.height()
    for y in range(crop.height()):
        for x in range(crop.width()):
            c = crop.pixelColor(x, y)
            # pure card white: the background of the tile itself
            if c.red() >= 250 and c.green() >= 250 and c.blue() >= 250:
                empty += 1
    return empty / total


base_share = None
print(f"{'tile':>6} {'blank':>7} {'vs min':>8}")
for width in (300, 330, 360, 390, 420, 460):
    img = tile(width)
    l, t, w, h = card_box(img)
    crop = img.copy(l, t, w, h)
    crop.save(str(ROOT / "runtime" / f"blank-{int(width)}.png"))
    share = blank_share(crop)
    if base_share is None:
        base_share = share
    print(f"{width:6.0f} {100 * share:6.2f}% {100 * (share - base_share):+7.2f}pp")
