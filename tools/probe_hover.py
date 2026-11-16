
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r81"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QEvent
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.config import default_config

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
dlg = DiagnosticsDialog(default_config(), lambda: [], None, None)
dlg.show()
end = time.monotonic() + 0.25
while time.monotonic() < end: app.processEvents()
button = dlg.repair_btn

def fill(tag):
    pix = button.grab(); pix.save(base + rf"\repair-btn-{tag}.png")
    c = pix.toImage().pixelColor(6, pix.height() // 2).name()
    print(f"  {tag:8} {c}")
    return c

normal = fill("normal")
app.sendEvent(button, QEvent(QEvent.Enter)); app.processEvents()
hover = fill("hover")
app.sendEvent(button, QEvent(QEvent.Leave)); app.processEvents()
back = fill("leave")
print("normal:", normal, "hover:", hover, "leave:", back)
