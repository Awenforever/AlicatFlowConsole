import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from alicat_console.config import load_config
from alicat_console.ui.device_dialog import DeviceConfigDialog
cfg = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
dev = cfg.devices[0]
d = DeviceConfigDialog(cfg, dev, None)
print("dialog.devices:", [(x.id, x.unit_id, x.full_scale) for x in d.devices])
print("drafts:", list(d._drafts))
print("current chip:", [b.text() for b in d.device_buttons if b.isChecked()])
