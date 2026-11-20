"""Real-window card vs baseline card, with the selection ring excluded."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")
a = QImage(str(ROOT / "real-card.png"))
b = QImage(str(ROOT / "card-baseline.png"))
W, H = a.width(), a.height()
RING = 3

regions = {
    "header": (RING, 35, RING, W - RING),
    "setpoint": (35, 60, RING, W - RING),
    "dial": (60, 200, RING, W - RING),
    "meta": (200, H - RING, RING, W - RING),
}
for name, (y0, y1, x0, x1) in regions.items():
    bad = 0
    worst = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            p, q = a.pixelColor(x, y), b.pixelColor(x, y)
            d = (abs(p.red() - q.red()) + abs(p.green() - q.green())
                 + abs(p.blue() - q.blue())) / 3
            worst = max(worst, d)
            if d > 8:
                bad += 1
    print(f"  {name:9} pixels>8 {bad:5}  worst {worst:.0f}"
          f"  area {(y1 - y0) * (x1 - x0)}")
