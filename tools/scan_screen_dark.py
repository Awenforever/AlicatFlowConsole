import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import QRect, Qt
app = QApplication.instance() or QApplication([])
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\tt2')
for name in ('17', '19', '22', '24'):
    src = root / f'{name}-main-screen.png'
    img = QImage(str(src))
    if img.isNull():
        print(name, 'missing')
        continue
    # scan the middle band for a dark region (a black tooltip)
    dark_rows = 0
    for y in range(int(img.height() * 0.2), int(img.height() * 0.8), 4):
        row_dark = sum(1 for x in range(0, img.width(), 4)
                       if (img.pixelColor(x, y).red() + img.pixelColor(x, y).green() + img.pixelColor(x, y).blue()) < 150)
        if row_dark > img.width() / 8:
            dark_rows += 1
    print(name, img.width(), 'x', img.height(), 'dark_band_rows=', dark_rows)