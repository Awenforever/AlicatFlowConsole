
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QRect
from PySide6.QtGui import QPixmap
app = QApplication([])
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
src = QPixmap(base + r"\sb-flat.png")
crop = src.copy(QRect(1000, 0, 680, src.height()))
crop.scaled(crop.width() * 2, crop.height() * 2).save(base + r"\sb-right-2x.png")
print("ok")
