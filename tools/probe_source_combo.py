
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r64"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import DeviceConfigDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = default_config()
d = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
d.show()
for _ in range(6): app.processEvents()
c = d.source_combo
fm = c.fontMetrics()
line = c.lineEdit()
print("combo width:", c.width(), "| enabled:", c.isEnabled())
print("item:", c.currentText(), "| text width:", fm.horizontalAdvance(c.currentText()))
print("lineEdit width:", line.width() if line else None,
      "| visible:", c.currentText() == (line.text() if line else ""))
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
d.grab().save(base + r"\devdlg-source-empty.png")
