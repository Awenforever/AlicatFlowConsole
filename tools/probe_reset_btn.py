
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r54"
from PySide6.QtWidgets import QApplication, QPushButton
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
d = SettingsDialog(default_config(), [])
d.show(); app.processEvents()
d.tabs.setCurrentIndex(4)
for _ in range(6): app.processEvents()
for b in d.findChildren(QPushButton):
    if "重置" in b.text():
        fm = b.fontMetrics()
        print("text:", b.text(), "| font px:", b.font().pixelSize(),
              "| text width:", fm.horizontalAdvance(b.text()),
              "| button width:", b.width(),
              "| contentsRect width:", b.contentsRect().width())
