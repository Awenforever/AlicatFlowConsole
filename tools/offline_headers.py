"""Grid card headers: offline badge must not overlap the unit label."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "hdrs-" + time.strftime("%H%M%S"))
os.makedirs(os.environ["ALICAT_FLOW_CONSOLE_HOME"], exist_ok=True)
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
cfg = load_config(os.path.join(ROOT, "config.rig.json"))
cards = []
for device in cfg.devices:
    card = DeviceCard(device, 0, view_mode="grid")
    card.setFixedSize(300, 190)
    card.show()
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=False,
                          gas=device.gas, error="")
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    cards.append((device, card))

img = QImage(300 * 2 + 30, 190 * 2 + 30, QImage.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
for index, (device, card) in enumerate(cards):
    x = 10 + (index % 2) * 310
    y = 10 + (index // 2) * 200
    p.drawPixmap(x, y, card.grab())
p.end()
out = os.path.join(ROOT, "runtime", "offline-headers.png")
print("saved:", img.save(out))
