
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from alicat_console.ui.icons import icon
app = QApplication([])
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for size in (13, 18, 96):
    icon("range", "#475467", size).pixmap(size, size).save(base + rf"\icon-range-{size}.png")
print("ok")
