
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-popup"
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
combo = dlg.role_combo
combo.showPopup()
for _ in range(6):
    app.processEvents()
popup = combo.view().window()
print("popup class", type(popup).__name__, popup.size().width(), popup.size().height())
pix = popup.grab()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\popup.png"
pix.save(out)
print("saved", out)
combo.hidePopup()
