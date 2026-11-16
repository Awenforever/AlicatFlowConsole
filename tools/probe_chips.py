
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r82"
from PySide6.QtWidgets import QApplication, QPushButton
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import DeviceConfigDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
d = DeviceConfigDialog(cfg, cfg.devices[0], None, [("H", "x")], None)
d.show()
for _ in range(8): app.processEvents()
print("dialog:", d.width(), d.height())
for chip in d.device_buttons:
    fm = chip.fontMetrics()
    need = fm.horizontalAdvance(chip.text()) + 32
    print(f"  {chip.text()!r:16} w={chip.width():3} text_needed={need:3} "
          f"checked={chip.isChecked()} visible={chip.isVisible()}")
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
d.grab().save(base + r"\devdlg-chips.png")
