
"""Screen-capture the popup on the real Windows desktop."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r74"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)

combo = FlatCombo(); combo.addItems(["CH4", "C2H4", "C3H8", "N2", "Air"])
combo.resize(200, 32)
combo.move(300, 300)
combo.show()
for _ in range(6): app.processEvents()
combo.showPopup()
for _ in range(12): app.processEvents()
time.sleep(0.15)
for _ in range(6): app.processEvents()

popup = combo.view().window()
screen = app.primaryScreen()
shot = screen.grabWindow(0)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
shot.save(base + r"\screen-desktop.png")
geo = popup.geometry()
print("popup geo:", geo.x(), geo.y(), geo.width(), geo.height())
print("screen grab:", shot.width(), shot.height())
crop = shot.copy(geo.adjusted(-12, -12, 12, 12))
crop.save(base + r"\popup-desktop.png")
print("crop saved:", crop.width(), crop.height())
