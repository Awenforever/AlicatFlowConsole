
"""Shadow test over a coloured backdrop + 一键修复 hover/pressed rendering."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r78"
from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import QPoint, Qt, QEvent
from PySide6.QtGui import QColor
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.config import default_config

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"

# red backdrop so a shadow would show as a darker halo
backdrop = QWidget()
backdrop.setStyleSheet("background: #CC2222;")
backdrop.setGeometry(200, 200, 700, 400)
backdrop.show()
for _ in range(6): app.processEvents()

combo = FlatCombo(); combo.addItems(["A", "B", "C"]); combo.resize(180, 30)
combo.setParent(backdrop); combo.move(40, 40); combo.show()
for _ in range(6): app.processEvents()
combo.showPopup()
end = time.monotonic() + 0.3
while time.monotonic() < end: app.processEvents()

popup = combo.view().window()
g = popup.geometry()
shot = app.primaryScreen().grabWindow(0)
img = shot.toImage()
samples = {
    "left of popup": (g.x() - 3, g.y() + g.height() // 2),
    "right of popup": (g.right() + 3, g.y() + g.height() // 2),
    "above popup": (g.x() + g.width() // 2, g.y() - 3),
    "below popup": (g.x() + g.width() // 2, g.bottom() + 3),
    "far corner": (g.x() - 12, g.y() - 12),
}
print("backdrop colour:", QColor("#CC2222").name())
for label, (x, y) in samples.items():
    print(f"  {label:15} ({x},{y}) = {img.pixelColor(x, y).name()}")
img.copy(g.adjusted(-14, -14, 14, 14)).save(base + r"\popup-shadow-check.png")
combo.hidePopup()

# hover / pressed rendering of the primary button
dlg = DiagnosticsDialog(default_config(), lambda: [], None, None)
dlg.show()
for _ in range(6): app.processEvents()
button = dlg.repair_btn
for state, event in (("normal", None), ("hover", QEvent.Enter), ("pressed", QEvent.MouseButtonPress)):
    if event is not None:
        app.sendEvent(button, QEvent(event))
        for _ in range(3): app.processEvents()
    pix = button.grab()
    pix.save(base + rf"\repair-btn-{state}.png")
    colour = pix.toImage().pixelColor(8, pix.height() // 2).name()
    print(f"  {state:8} fill={colour}")
