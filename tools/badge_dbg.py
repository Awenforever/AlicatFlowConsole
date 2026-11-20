import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "dbg-" + time.strftime("%H%M%S"))
os.makedirs(os.environ["ALICAT_FLOW_CONSOLE_HOME"], exist_ok=True)
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
cfg = load_config(os.path.join(ROOT, "config.rig.json"))
d = cfg.devices[0]
card = DeviceCard(d, 0, view_mode="grid")
card.setFixedSize(300, 190)
card.show()
snap = DeviceSnapshot(device_id=d.id, unit_id=d.unit_id, online=False, gas=d.gas,
                      setpoint=0.0, mass_flow=0.0)
for _ in range(2):
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
b = card.status_badge
print("visible", b.isVisible(), "rect", b.geometry(), "text", b.text())
print("parent is card:", b.parent() is card)
print("z-siblings above:", [w.__class__.__name__ for w in card.children() if hasattr(w, "raise_") and w is not b][-6:])
img = card.grab().toImage()
for xy in ((258, 36), (265, 40), (280, 44)):
    c = img.pixelColor(*xy)
    print(xy, c.name(), c.alpha())
