"""Does the setpoint number really grow? Measure its ink in native renders."""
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
    for y in range(y0, min(y1, img.height())):
        for x in range(x0, min(x1, img.width())):
            c = img.pixelColor(x, y)
            if (c.red() + c.green() + c.blue()) / 3 < 100:
                rows.append(y)
                cols.append(x)
    if not rows:
        return None
    return {"h": max(rows) - min(rows) + 1, "w": max(cols) - min(cols) + 1,
            "y": min(rows)}


small = QImage(str(ROOT / "native-min.png"))
large = QImage(str(ROOT / "native-max.png"))
print("sizes", small.width(), small.height(), "|", large.width(), large.height())
# the setpoint digits row sits just under the header in both
print("setpoint ink  min:", ink(small, (20, 22, 130, 56)))
print("setpoint ink  max:", ink(large, (38, 42, 250, 108)))
