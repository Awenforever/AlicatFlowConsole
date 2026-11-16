
"""Shadow over a coloured backdrop."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r79"
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QColor
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"

backdrop = QWidget()
backdrop.setStyleSheet("background: #CC2222;")
backdrop.setGeometry(200, 200, 700, 400)
backdrop.show()
for _ in range(8): app.processEvents()

combo = FlatCombo(); combo.addItems(["A", "B", "C"]); combo.resize(180, 30)
combo.setParent(backdrop); combo.move(40, 40); combo.show()
for _ in range(8): app.processEvents()
combo.showPopup()
end = time.monotonic() + 0.35
while time.monotonic() < end: app.processEvents()

popup = combo.view().window()
g = popup.geometry()
img = app.primaryScreen().grabWindow(0).toImage()
for label, (x, y) in {
    "left 3px": (g.x() - 3, g.y() + g.height() // 2),
    "right 3px": (g.right() + 3, g.y() + g.height() // 2),
    "above 3px": (g.x() + g.width() // 2, g.y() - 3),
    "below 3px": (g.x() + g.width() // 2, g.bottom() + 3),
    "far 14px": (g.x() - 14, g.y() - 14),
}.items():
    print(f"  {label:10} {img.pixelColor(x, y).name()}")
img.copy(g.adjusted(-14, -14, 14, 14)).save(base + r"\popup-shadow-check.png")
combo.hidePopup()
