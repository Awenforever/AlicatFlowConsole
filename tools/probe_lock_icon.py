
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r103"
from PySide6.QtWidgets import QApplication
from alicat_console.ui.icons import icon
app = QApplication([])
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for size in (16, 32, 96):
    pix = icon("readonly", "#344054", size).pixmap(size, size)
    pix.save(base + rf"\icon-lock-{size}.png")
print("saved")
