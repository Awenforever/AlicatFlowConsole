import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import QRect, Qt
app = QApplication.instance() or QApplication([])
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime')
for name, rect in (('diag', QRect(300, 0, 1000, 220)), ('gear', QRect(1100, 150, 800, 260))):
    img = QImage(str(root / f'p-{name}.png'))
    if img.isNull():
        print(name, 'missing')
        continue
    crop = img.copy(rect)
    big = crop.scaled(crop.width() * 2, crop.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    print(name, big.save(str(root / f'p-{name}-crop.png')))