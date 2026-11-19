"""Route B acceptance: widget tiles at min/max, normalised to the design grid.

Pass rule (operator, 2026-11-20): no pixel may differ by more than 64.
The difference map is written next to the numbers.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-acc64")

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
THRESHOLD = 64
DW, DH = int(CardBoard.DESIGN_W), int(CardBoard.DESIGN_H)


def capture(width_px: float) -> QImage:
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


small = capture(CardBoard.GRID_CARD_MIN)
large = capture(CardBoard.GRID_CARD_MAX)
sb, lb = card_box(small), card_box(large)
a = small.copy(*sb).scaled(DW, DH, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
b = large.copy(*lb).scaled(DW, DH, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
a.save(str(ROOT / "runtime" / "b-min.png"))
b.save(str(ROOT / "runtime" / "b-max.png"))

worst, over, total = 0, 0, 0
worst_at = (0, 0)
rows = [0] * DH
diff = QImage(DW, DH, QImage.Format_ARGB32)
diff.fill(QColor("#000000"))
for y in range(DH):
    for x in range(DW):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        total += d
        if d > worst:
            worst, worst_at = d, (x, y)
        if d > THRESHOLD:
            over += 1
            rows[y] += 1
            diff.setPixelColor(x, y, QColor(255, 0, 0))
        elif d > 16:
            diff.setPixelColor(x, y, QColor(255, 140, 0))
diff.save(str(ROOT / "runtime" / "b-diff.png"))
print(f"cards {small.width()}x{small.height()} / {large.width()}x{large.height()}"
      f" -> grid {DW}x{DH}")
print(f"mean {total / (DW * DH):.2f}  worst {worst:.0f} at {worst_at}")
print(f"over {THRESHOLD}: {over} of {DW * DH} ({100 * over / (DW * DH):.2f}%)")
hot = [(y, rows[y]) for y in range(DH) if rows[y] > 0]
print("rows with failures:", hot[:24], "..." if len(hot) > 24 else "")
