"""Compare the baseline card against the current one at scale 1.0."""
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
print("sizes", a.width(), a.height(), "|", b.width(), b.height())
if a.size() != b.size():
    print("SIZE MISMATCH")
    raise SystemExit(1)
total = 0
worst = 0
diff_pixels = 0
count = 0
for y in range(a.height()):
    for x in range(a.width()):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        total += d
        worst = max(worst, d)
        count += 1
        if d > 8:
            diff_pixels += 1
print("mean", round(total / count, 3), "worst", round(worst, 1),
      "pixels>8:", diff_pixels, "of", count)
