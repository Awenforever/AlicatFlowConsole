
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-dlg6"
from PySide6.QtWidgets import QApplication, QScrollArea
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
dev = cfg.devices[0]
mapping = next((m for m in cfg.excel.mappings if m.device_id == dev.id), None)
snap = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
snap.online = True
snap.gas, snap.unit_label = "CH4", "SCCM"
snap.setpoint, snap.mass_flow = 157.36, 158.1
snap.firmware, snap.control_variable = "9v00", "mass_flow"
dlg = DeviceConfigDialog(cfg, dev, mapping,
                         [("E", "CH4 (mol%)"), ("H", "CH4 MFC (sccm)")], snap)
dlg.show()
app.processEvents()
for area in dlg.findChildren(QScrollArea):
    bar = area.verticalScrollBar()
    bar.setValue(bar.maximum())
app.processEvents()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\dlg-readback.png"
dlg.grab().save(out)
print("saved", dlg.width(), dlg.height())
