
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["QT_SCALE_FACTOR"] = "2"
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r55"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
d = SettingsDialog(default_config(), [])
d.show(); app.processEvents()
d.tabs.setCurrentIndex(4)
for _ in range(8): app.processEvents()
img = d.grab()
img.save(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\gset-runtime-2x.png")
print("2x grab:", img.width(), img.height(), "dpr", img.devicePixelRatio())
