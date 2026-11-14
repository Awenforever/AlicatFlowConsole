
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-dlg12"
from PySide6.QtWidgets import QApplication, QFrame
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
dlg.show()
app.processEvents(); app.processEvents()
for f in dlg.findChildren(QFrame):
    if f.objectName() == "settingsCard":
        g = f.geometry()
        print("card y=%d h=%d bottom=%d hint=%d" % (g.y(), g.height(), g.y() + g.height(),
                                                    f.sizeHint().height()))
print("dialog", dlg.width(), dlg.height())
