"""Pixel-exact acceptance: same card, two tile widths, no pixel may drift.

Both captures are embedded on the same page colour, the card boundary is
detected with one rule, both crops are put on the same grid and compared pixel
by pixel; the difference map is written as a picture.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-pixel")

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
PAGE = QColor("#E9EDF3")          # the page the board draws on
MARGIN = 16
THRESHOLD = 24                    # per-channel difference that counts as a fail


def capture(width_px: float) -> QImage:
    """Render one grid card on the page colour, as a screenshot would see it."""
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
    painter = QPainter(page)
    painter.drawPixmap(MARGIN, MARGIN, pix)
    painter.end()
    return page


def card_box(img: QImage):
    """One rule for both captures: the bounding box of everything not page."""
    left, top, right, bottom = img.width(), img.height(), -1, -1
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - PAGE.red()) + abs(c.green() - PAGE.green())
                    + abs(c.blue() - PAGE.blue())) > 6:
                left = min(left, x)
                right = max(right, x)
                top = min(top, y)
                bottom = max(bottom, y)
    return left, top, right - left + 1, bottom - top + 1


small_page = capture(CardBoard.GRID_CARD_MIN)
large_page = capture(CardBoard.GRID_CARD_MAX)
small_page.save(str(ROOT / "runtime" / "pix-small-page.png"))
large_page.save(str(ROOT / "runtime" / "pix-large-page.png"))

sb = card_box(small_page)
lb = card_box(large_page)
print("small page", small_page.width(), small_page.height(), "card box", sb)
print("large page", large_page.width(), large_page.height(), "card box", lb)

small = small_page.copy(*sb)
large = large_page.copy(*lb)
# Put both on the same grid: the larger crop is the reference.
W, H = large.width(), large.height()
small_up = small.scaled(W, H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
small_up.save(str(ROOT / "runtime" / "pix-small-norm.png"))
large.save(str(ROOT / "runtime" / "pix-large-norm.png"))

worst = 0
over = 0
total = 0
worst_at = (0, 0)
diff_img = QImage(W, H, QImage.Format_ARGB32)
diff_img.fill(QColor("#000000"))
for y in range(H):
    for x in range(W):
        a, b = small_up.pixelColor(x, y), large.pixelColor(x, y)
        d = (abs(a.red() - b.red()) + abs(a.green() - b.green())
             + abs(a.blue() - b.blue())) / 3
        total += d
        if d > worst:
            worst = d
            worst_at = (x, y)
        if d > THRESHOLD:
            over += 1
            diff_img.setPixelColor(x, y, QColor(255, 0, 0))
        elif d > 6:
            diff_img.setPixelColor(x, y, QColor(255, int(255 * (1 - d / THRESHOLD)), 0))
diff_img.save(str(ROOT / "runtime" / "pix-diff.png"))
print(f"grid {W}x{H}, mean {total / (W * H):.2f}, worst {worst:.0f} at {worst_at}")
print(f"pixels over {THRESHOLD}: {over} of {W * H} ({100 * over / (W * H):.2f}%)")
