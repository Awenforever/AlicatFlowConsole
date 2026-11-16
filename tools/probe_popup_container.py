
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r72"
from PySide6.QtWidgets import QApplication
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([])
combo = FlatCombo()
combo.addItems(["A", "B"])
view = combo.view()
win = view.window()
print("platform:", app.platformName())
print("view:", type(view).__name__, "| window:", type(win).__name__,
      "| same:", win is view)
print("win flags:", hex(int(win.windowFlags())))
print("isWindow:", win.isWindow())
