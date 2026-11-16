
import os, sys
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
p = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\footer-real.png"
img = QImage(p)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
right = img.copy(1450, 0, 1000, img.height()).scaled(2000, img.height() * 2,
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
right.save(base + r"\footer-right-2x.png")
print("ok", img.width(), img.height())
