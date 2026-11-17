
"""Scan dialog: no 只读扫描 badge in normal mode; demo keeps its badge."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r185"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceScanDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for demo in (False, True):
    dlg = DeviceScanDialog(cfg, demo=demo)
    dlg.show()
    for _ in range(6): app.processEvents()
    texts = [w.text() for w in dlg.findChildren(type(dlg.title)) if w.isVisible()]
    print(f"demo={demo} visible texts contain 只读扫描:",
          any("只读扫描" in t for t in texts),
          "| badge visible:", dlg.demo_label.isVisible(), "| badge text:", dlg.demo_label.text())
    dlg.grab().save(born + rf"\scan-dialog-demo-{demo}.png")
    dlg.close()
