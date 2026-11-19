import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
app = QApplication.instance() or QApplication([])
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\tooltip-shots")
rows = []
for path in sorted(root.glob('*.png')):
    img = QImage(str(path))
    total = 0
    count = 0
    dark = 0
    for y in range(0, img.height(), 3):
        for x in range(0, img.width(), 3):
            c = img.pixelColor(x, y)
            lum = (c.red() + c.green() + c.blue()) / 3
            total += lum
            count += 1
            if lum < 70:
                dark += 1
    rows.append((round(total / max(1, count), 1), round(dark / max(1, count), 3), path.name, img.width(), img.height()))
rows.sort()
for row in rows:
    print(row)