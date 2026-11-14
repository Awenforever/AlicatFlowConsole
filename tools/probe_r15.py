
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r15check"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog
from alicat_console.ui.theme import install_popup_rounding

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
install_popup_rounding(app)
cfg = load_config(None)
dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
dlg.show()
app.processEvents()

img = dlg.grab().toImage()
chip = next(b for b in dlg.device_buttons if b.isChecked())
g = chip.geometry()
# sample the middle of the active chip and the page just left of it
active = img.pixelColor(g.center().x(), g.y() + 8).name()
page = img.pixelColor(4, g.y() + 8).name()
print("active chip bg:", active, " page bg:", page, " white" if active.upper() == "#FFFFFF" else "NOT white")

# compare the two popups (identity vs measurement)
results = {}
for name, combo in (("role", dlg.role_combo), ("gas", dlg.gas_combo)):
    combo.showPopup()
    for _ in range(4):
        app.processEvents()
    popup = combo.view().window()
    results[name] = (popup.size().width(), popup.size().height(),
                     type(popup).__name__, combo.view().styleSheet()[:0])
    combo.hidePopup()
    app.processEvents()
print("popups:", results)
