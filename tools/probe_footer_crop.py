
import os, sys
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
p = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\footer-real.png"
img = QImage(p)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
right = img.copy(1000, 0, 680, img.height()).scaled(1360, img.height() * 2,
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
right.save(base + r"\footer-right-2x.png")
left = img.copy(0, 0, 700, img.height()).scaled(1400, img.height() * 2,
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
left.save(base + r"\footer-left-2x.png")
print("ok", img.width(), img.height())
