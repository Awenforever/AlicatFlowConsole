"""List cards: zero, negative, and a deviation alarm, side by side."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "neg-" + time.strftime("%H%M%S"))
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
device = cfg.devices[0]
cases = [("zero", 0.0, 0.0), ("negative", -1.25, 0.0), ("alarm", 420.0, 500.0)]
cards = []
for name, actual, setpoint in cases:
    card = DeviceCard(device, 0, view_mode="list")
    card.setFixedSize(520, 150)
    card.show()
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          gas=device.gas, setpoint=setpoint, mass_flow=actual,
                          pressure=14.8, temperature=17.0)
    card.update_snapshot(snap, setpoint or None)
    for _ in range(4):
        app.processEvents()
    cards.append((name, card))
    print(f"{name:9} sign={card.actual_sign.text()!r:4} color={card._actual_color} "
          f"tone={card._state.status_tone} badge={card.status_badge.text()!r} "
          f"alert={card.alert.fullText()!r}")

img = QImage(540, 160 * len(cards), QImage.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
for index, (_, card) in enumerate(cards):
    p.drawPixmap(10, 10 + index * 160, card.grab())
p.end()
out = os.path.join(ROOT, "runtime", "negative-strip.png")
print("saved:", img.save(out))
