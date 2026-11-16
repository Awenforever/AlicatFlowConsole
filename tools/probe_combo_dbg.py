
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r67"
from PySide6.QtWidgets import QApplication, QComboBox
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import DeviceConfigDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
d = DeviceConfigDialog(cfg, cfg.devices[0], None, [("H", "x")], None)
d.show()
for _ in range(6): app.processEvents()
print("dialog visible:", d.isVisible())
all_combos = d.findChildren(QComboBox)
print("all combos:", len(all_combos))
for c in all_combos[:12]:
    print("  ", type(c).__name__, "visible:", c.isVisible(), "text:", c.currentText()[:12])
