
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
p = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\footer-real.png"
img = QImage(p)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
crop = img.copy(2150, 0, 370, img.height()).scaled(1110, img.height() * 3,
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
crop.save(base + r"\footer-memory-3x.png")
print("ok")
