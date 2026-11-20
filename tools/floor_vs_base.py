"""The card at the panel floor vs the frozen baseline card."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")

board = QImage(str(ROOT / "board-floor.png"))
base = QImage(str(ROOT / "card-baseline.png"))
card = board.copy(0, 0, 300, 222)
card.save(str(ROOT / "floor-card.png"))

worst, over, total = 0, 0, 0
for y in range(222):
    for x in range(300):
        a, b = card.pixelColor(x, y), base.pixelColor(x, y)
        d = (abs(a.red() - b.red()) + abs(a.green() - b.green())
             + abs(a.blue() - b.blue())) / 3
        total += d
        worst = max(worst, d)
        if d > 8:
            over += 1
print(f"mean {total / (300 * 222):.2f}  worst {worst:.0f}  pixels>8: {over}")

regions = {"header": (0, 35), "setpoint": (35, 60), "dial": (60, 200), "meta": (200, 222)}
for name, (y0, y1) in regions.items():
    bad = 0
    for y in range(y0, y1):
        for x in range(300):
            a, b = card.pixelColor(x, y), base.pixelColor(x, y)
            d = (abs(a.red() - b.red()) + abs(a.green() - b.green())
                 + abs(a.blue() - b.blue())) / 3
            if d > 8:
                bad += 1
    print(f"  {name:9} pixels>8 {bad}")
