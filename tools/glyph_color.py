"""What colour is the fuel glyph actually painted?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "icon-" + time.strftime("%H%M%S"))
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
for device in cfg.devices:
    card = DeviceCard(device, 0, view_mode="grid")
    card.setFixedSize(300, 222)
    card.show()
    for _ in range(4):
        app.processEvents()
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=0.0, mass_flow=0.0, pressure=14.8, temperature=17.0,
                          gas=device.gas)
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    img = card.grab().toImage()
    best = None
    for y in range(8, 34):
        for x in range(6, 30):
            c = img.pixelColor(x, y)
            if c.alpha() and (c.red() + c.green() + c.blue()) < 700:
                if best is None or (c.red() + c.green() + c.blue()) < (best.red() + best.green() + best.blue()):
                    best = c
    print(f"{device.unit_id} role={device.role:8} glyph={best.name() if best else 'none'}")
    card.deleteLater()
