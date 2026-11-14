
"""Readback must follow the selected tab, and the dialog has no inner title."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r17"
from PySide6.QtWidgets import QApplication, QLabel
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

def snap_for(dev_id):
    dev = next((d for d in cfg.devices if d.id == dev_id), None)
    if dev is None:
        return None
    s = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
    s.online = True
    s.gas = dev.gas or "?"
    s.unit_label = dev.unit
    s.setpoint = 111.0
    s.mass_flow = 222.0
    s.firmware = "FW-" + dev.unit_id
    return s

dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], snap_for(cfg.devices[0].id),
                         None, snapshot_for=snap_for)
dlg.show(); app.processEvents()
print("device:", dlg.devices[0].id, "->", dlg.readback_tiles["气体"].value.text(),
      dlg.readback_tiles["固件"].value.text())
dlg._select_device(dlg.devices[1].id)
app.processEvents()
print("after switch:", dlg.devices[1].id, "->", dlg.readback_tiles["气体"].value.text(),
      dlg.readback_tiles["固件"].value.text())
print("inner title labels:", [w.text() for w in dlg.findChildren(QLabel)
                              if w.objectName() == "dlgTitle"])
dlg.grab().save(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\dlg-device2.png")
print("saved")
