"""Prototype: one design-size card, scaled as a whole by a QGraphicsView."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-proto")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsScene, QGraphicsView)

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


def make_card() -> DeviceCard:
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    card.setFixedSize(int(CardBoard.DESIGN_W), int(CardBoard.DESIGN_H))
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    return card


def capture(width_px: int) -> QImage:
    card = make_card()
    scene = QGraphicsScene()
    proxy = scene.addWidget(card)
    proxy.setPos(0, 0)
    scene.setSceneRect(0, 0, CardBoard.DESIGN_W, CardBoard.DESIGN_H)
    view = QGraphicsView(scene)
    view.setFrameShape(QFrame.NoFrame)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    view.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                        | QPainter.SmoothPixmapTransform)
    height = round(width_px * CardBoard.DESIGN_H / CardBoard.DESIGN_W)
    view.setFixedSize(width_px, height)
    view.fitInView(QRectF(0, 0, CardBoard.DESIGN_W, CardBoard.DESIGN_H),
                   Qt.KeepAspectRatio)
    view.show()
    for _ in range(6):
        app.processEvents()
    pix = view.grab()
    page = QImage(pix.width() + 2 * MARGIN, pix.height() + 2 * MARGIN,
                  QImage.Format_ARGB32)
    page.fill(PAGE)
    p = QPainter(page)
    p.drawPixmap(MARGIN, MARGIN, pix)
    p.end()
    view.close()
    return page


from PySide6.QtCore import QRectF

for width in (240, 460):
    img = capture(width)
    img.save(str(ROOT / "runtime" / f"proto-{width}.png"))
    print(width, img.width(), img.height())
