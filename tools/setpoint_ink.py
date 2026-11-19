"""Measure the setpoint digits height in normalised renders."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")


def ink(img, box):
    x0, y0, x1, y1 = box
    rows, cols = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = img.pixelColor(x, y)
            if (c.red() + c.green() + c.blue()) / 3 < 110:
                rows.append(y)
                cols.append(x)
    if not rows:
        return None
    return (min(cols), min(rows), max(cols), max(rows),
            max(rows) - min(rows) + 1, max(cols) - min(cols) + 1)


base = QImage(str(ROOT / "zoom-1.00.png"))
for name in ("1.45", "0.86"):
    other = QImage(str(ROOT / f"zoom-{name}.png"))
    # the "设定" label plus the 400.000 number sits in the second row
    for label, box in (("setpoint", (60, 62, 200, 108)),):
        print(f"{name} {label}: base={ink(base, box)} other={ink(other, box)}")
