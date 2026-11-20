"""Draft per device: switch chips, edits survive, saving writes the right device."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from alicat_console.config import load_config
from alicat_console.ui.device_dialog import DeviceConfigDialog

cfg = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
d = DeviceConfigDialog(cfg, cfg.devices[0], None)
print("loaded:", d.device.id, d.device.unit_id, d.full_scale.value(), d.pipe_diameter.value())

# edit the first device's pipe diameter, then switch chips
d.pipe_diameter.setValue(6.5)
d.device_buttons[1].click()
print("after switch to chip 2:", d.device.id, "pipe shows", d.pipe_diameter.value())
d.device_buttons[0].click()
print("back on chip 1:", d.device.id, "pipe shows", d.pipe_diameter.value())

d.apply_current()
print("feedback:", repr(d.feedback.text()))
d.accept()
print("result devices:", [(x.id, x.unit_id, x.decimals, x.pipe_diameter_mm) for x in d.result_devices])
