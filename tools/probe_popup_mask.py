
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r61"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)

combo = FlatCombo(); combo.addItems(["A", "B", "C"]); combo.resize(160, 30)
combo.show(); app.processEvents(); combo.showPopup()
for _ in range(10): app.processEvents()
popup = combo.view().window()
mask = popup.mask()
w, h = popup.width(), popup.height()
print("popup", w, h, "mask empty:", mask.isEmpty())
print("corner (0,0) inside:", mask.contains(QPoint(0, 0)))
print("corner (w-1,h-1) inside:", mask.contains(QPoint(w - 1, h - 1)))
print("top-centre inside:", mask.contains(QPoint(w // 2, 0)))
print("centre inside:", mask.contains(QPoint(w // 2, h // 2)))
