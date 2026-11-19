"""Where do the remaining 1.0 differences sit?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")
a = QImage(str(ROOT / "card-baseline.png"))
b = QImage(str(ROOT / "card-current.png"))

regions = {
    "header (0-35)": (0, 35),
    "setpoint (35-60)": (35, 60),
    "dial (60-200)": (60, 200),
    "reading+meta (200-222)": (200, 222),
}
for name, (y0, y1) in regions.items():
    over = 0
    worst = 0
    for y in range(y0, min(y1, a.height())):
        for x in range(a.width()):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
                 + abs(ca.blue() - cb.blue())) / 3
            worst = max(worst, d)
            if d > 8:
                over += 1
    print(f"  {name:24} pixels>8: {over:4}  worst {worst:.0f}")
