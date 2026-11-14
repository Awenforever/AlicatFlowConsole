
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r15shots"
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
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
dlg.grab().save(base + r"\dlg-device2.png")
for name, combo in (("role", dlg.role_combo), ("gas", dlg.gas_combo)):
    combo.showPopup()
    for _ in range(5):
        app.processEvents()
    combo.view().window().grab().save(base + rf"\popup-{name}.png")
    combo.hidePopup()
    app.processEvents()
print("ok")
