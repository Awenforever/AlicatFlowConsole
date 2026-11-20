"""Measure how much of a grid tile is empty as the cell grows."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "m-" + time.strftime("%H%M%S"))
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
device = cfg.devices[0]
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      gas=device.gas, setpoint=12.5, mass_flow=12.4,
                      pressure=14.8, temperature=22.0)
print("cell  scale  ink%   biggest-font  gauge-font")
for width in (300, 340, 380, 420, 460, 520, 600):
    card = DeviceCard(device, 0, view_mode="grid")
    height = int(round(width * 222 / 300))
    card.setFixedSize(width, height)
    card.show()
    scale = max(0.90, min(1.18, width / 300.0))
    card.set_ui_scale(scale)
    for _ in range(3):
        card.update_snapshot(snap, 12.5)
        app.processEvents()
    img = card.grab().toImage()
    total = img.width() * img.height()
    ink = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            if c.alpha() and (c.red() < 248 or c.green() < 248 or c.blue() < 248):
                ink += 1
    sampled = ((img.width() + 1) // 2) * ((img.height() + 1) // 2)
    pct = 100.0 * ink / max(1, sampled)
    gs = card.gauge._scale if hasattr(card.gauge, "_scale") else 0
    print(f"{width:4d}  {card._ui_scale:5.2f}  {pct:5.1f}   gas={card.gas_button.font().pixelSize()}px   gauge_scale={gs:.2f}")
    card.deleteLater()
