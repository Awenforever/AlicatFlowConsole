import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import QRect, Qt
app = QApplication.instance() or QApplication([])
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
img = QImage(str(root / 'runtime' / 'tip-gauge.png'))
print('size', img.width(), img.height())
crop = img.copy(QRect(980, 360, 760, 300))
big = crop.scaled(crop.width() * 2, crop.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
print('saved=', big.save(str(root / 'runtime' / 'tip-gauge-crop.png')))