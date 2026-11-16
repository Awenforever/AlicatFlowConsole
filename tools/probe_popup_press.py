
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r77"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)

combo = FlatCombo(); combo.addItems(["CH4", "C2H4", "N2"]); combo.resize(200, 32)
combo.move(300, 300); combo.show()

def settle():
    end = time.monotonic() + 0.25
    while time.monotonic() < end:
        app.processEvents()
    return combo.view().isVisible()

for index in range(1, 6):
    QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
    print(f"click {index}: visible={settle()}")
