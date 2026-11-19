"""Measure whether a card at any zoom is the baseline card, only bigger."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
CFG = load_config(ROOT / "config.rig.json")
DESIGN_W, DESIGN_H = 300.0, 222.0
NORM_W, NORM_H = 600, 444


def render(scale: float) -> QImage:
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    card.set_grid_height(round(DESIGN_H * scale))
    card.set_ui_scale(scale)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    # Last, so nothing in the card can clamp the design box away.
    card.setFixedSize(round(DESIGN_W * scale), round(DESIGN_H * scale))
    for _ in range(4):
        app.processEvents()
    print(f"  scale {scale:.2f}: card {card.width()}x{card.height()}")
    pix = card.grab()
    card.close()
    return pix.toImage().scaled(NORM_W, NORM_H, Qt.IgnoreAspectRatio,
                                Qt.SmoothTransformation)


def bands(a: QImage, b: QImage):
    out = []
    for lo, hi in ((0.0, 0.25), (0.25, 0.55), (0.55, 0.8), (0.8, 1.0)):
        y0, y1 = int(NORM_H * lo), int(NORM_H * hi)
        total = count = 0
        for y in range(y0, y1, 2):
            for x in range(0, NORM_W, 2):
                ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
                total += abs(ca.red() - cb.red()) + abs(ca.green() - cb.green()) + abs(ca.blue() - cb.blue())
                count += 1
        out.append(round(total / max(1, count * 3), 2))
    return out


def diff(a: QImage, b: QImage) -> float:
    total = 0
    count = 0
    for y in range(0, NORM_H, 2):
        for x in range(0, NORM_W, 2):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            total += abs(ca.red() - cb.red()) + abs(ca.green() - cb.green()) + abs(ca.blue() - cb.blue())
            count += 1
    return total / max(1, count * 3)


base = render(1.0)
base.save(str(ROOT / "runtime" / "zoom-base.png"))
print(f"{'scale':>6} {'mean_diff':>10}")
worst = 0.0
for scale in (0.86, 0.95, 1.0, 1.10, 1.25, 1.45):
    img = render(scale)
    img.save(str(ROOT / "runtime" / f"zoom-{scale:.2f}.png"))
    d = diff(base, img)
    print(f"     bands {bands(base, img)}")
    worst = max(worst, d)
    print(f"{scale:6.2f} {d:10.2f}")
print("worst", round(worst, 2))
