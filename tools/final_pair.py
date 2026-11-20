"""Final evidence: current min and max tiles, native size, side by side."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-final")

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

device = CFG.devices[0]
card = DeviceCard(device, 0, view_mode="grid")
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                      pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
card.update_snapshot(snap, 400.0)
card.show()
app.processEvents()


def shot(width):
    scale = width / CardBoard.DESIGN_W
    height = round(CardBoard.DESIGN_H * scale)
    card.set_grid_height(height)
    card.setFixedSize(round(width), height)
    card._ui_scale = -1.0
    card.set_ui_scale(scale)
    for _ in range(4):
        app.processEvents()
    for timer in card.findChildren(QTimer):
        timer.stop()
    for child in card.findChildren(object):
        if isinstance(getattr(child, "_phase", None), float):
            child._phase = 0.0
    card.update()
    for _ in range(2):
        app.processEvents()
    return card.grab().toImage()


small = shot(300)
large = shot(460)
small.save(str(ROOT / "runtime" / "final-min.png"))
large.save(str(ROOT / "runtime" / "final-max.png"))
sheet = QImage(small.width() + large.width() + 16,
               max(small.height(), large.height()), QImage.Format_ARGB32)
sheet.fill(PAGE)
p = QPainter(sheet)
p.drawImage(0, 0, small)
p.drawImage(small.width() + 16, 0, large)
p.end()
print("saved", sheet.save(str(ROOT / "runtime" / "final-pair.png")))
