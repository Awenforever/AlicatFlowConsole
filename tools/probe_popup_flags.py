
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r73"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([])
combo = FlatCombo()
combo.addItems(["A", "B"])
popup = combo.view().window()
flags = popup.windowFlags()
print("flags:", hex(int(flags)))
print("NoDropShadow set:", bool(flags & Qt.NoDropShadowWindowHint))
print("translucent:", popup.testAttribute(Qt.WA_TranslucentBackground))
combo.resize(160, 30); combo.show(); app.processEvents()
combo.showPopup()
for _ in range(8): app.processEvents()
print("visible after showPopup:", combo.view().isVisible())
print("mask empty:", popup.mask().isEmpty())
combo.hidePopup()
