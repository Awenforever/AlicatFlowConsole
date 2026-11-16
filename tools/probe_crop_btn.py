
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QRect
from PySide6.QtGui import QPixmap
app = QApplication([])
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
src = QPixmap(base + r"\gset-runtime-2x.png")
# 4x logical coordinates: button lives around x=31,y=479 (w=78,h=30)
crop = src.copy(QRect(40, 940, 260, 90))
crop.save(base + r"\reset-btn-native2x.png")
print("saved", crop.size())
