
"""Real clicks: open -> close -> open -> close, plus first-frame corner capture."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r75"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"

combo = FlatCombo(); combo.addItems(["CH4", "C2H4", "C3H8", "N2", "Air"])
combo.resize(200, 32); combo.move(300, 300); combo.show()
for _ in range(8): app.processEvents()

def state():
    for _ in range(4): app.processEvents()
    return combo.view().isVisible()

QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
print("click1:", state())
QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
print("click2:", state())
QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
print("click3:", state())
QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
print("click4:", state())

# first frames of a fresh open: capture the screen immediately and after a delay
QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(20, 16))
popup = combo.view().window()
screen = app.primaryScreen()
def corner_alpha_after(delay_ms):
    if delay_ms:
        time.sleep(delay_ms / 1000.0)
    for _ in range(2): app.processEvents()
    shot = screen.grabWindow(0)
    g = popup.geometry()
    if shot.width() <= g.x() or shot.height() <= g.y():
        return None
    crop = shot.copy(g.adjusted(-6, -6, 6, 6))
    name = base + rf"\popup-frame-{delay_ms}.png"
    crop.save(name)
    img = crop.toImage()
    w, h = img.width(), img.height()
    return [img.pixelColor(6, 6).name(), img.pixelColor(w - 7, 6).name(),
            img.pixelColor(6, h - 7).name(), img.pixelColor(w - 7, h - 7).name()]
print("corners @0ms:", corner_alpha_after(0))
print("corners @120ms:", corner_alpha_after(120))
print("corners @400ms:", corner_alpha_after(280))
