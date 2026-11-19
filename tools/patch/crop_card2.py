import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImage
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
src = r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\rig-diameter.png'
img = QImage(src)
crop = img.copy(QRect(1010, 175, 880, 155))
big = crop.scaled(1760, 310, Qt.KeepAspectRatio, Qt.SmoothTransformation)
out = r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\docs\screens\velocity-card.png'
print('saved=', big.save(out))