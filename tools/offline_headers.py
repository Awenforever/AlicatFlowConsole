"""Render grid cards with the real system fonts, offline and online."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "hdr2-" + time.strftime("%H%M%S"))
os.makedirs(os.environ["ALICAT_FLOW_CONSOLE_HOME"], exist_ok=True)
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
cfg = load_config(os.path.join(ROOT, "config.rig.json"))
rows = []
WIDTH = int(sys.argv[1]) if len(sys.argv) > 1 else 300
for online in (False, True):
    for device in cfg.devices:
        card = DeviceCard(device, 0, view_mode="grid")
        card.setFixedSize(WIDTH, 190)
        card.show()
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=online, gas=device.gas, setpoint=0.0,
                              mass_flow=0.0)
        card.update_snapshot(snap, 0.0)
        for _ in range(4):
            app.processEvents()
        card.update_snapshot(snap, 0.0)
        for _ in range(4):
            app.processEvents()
        rows.append(card)

img = QImage((WIDTH + 10) * 2 + 10, 200 * 2 + 10, QImage.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
for index, card in enumerate(rows):
    p.drawPixmap(10 + (index % 2) * (WIDTH + 10), 10 + (index // 2) * 200, card.grab())
p.end()
out = os.path.join(ROOT, "runtime", "offline-headers-%d.png" % WIDTH)
print("saved:", img.save(out))
for index, card in enumerate(rows):
    print(index, card.device.unit_id, "badge", card.status_badge.geometry(),
          "identity", card.identity.geometry(), "gas", card.gas_button.geometry())
