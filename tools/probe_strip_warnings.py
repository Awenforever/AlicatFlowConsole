import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.trend import TrendPoint
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import CardBoard, DeviceCard
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(8)

def tag(text):
    label = QLabel(text)
    label.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(label)

CASES = [
    ('正常工况（无提示，只剩标况判定）', 250.0, (250.0,) * 20, 3.18),
    ('工作点偏低 2%FS', 10.0, (10.0,) * 20, 3.18),
    ('读数波动 ±1.5%FS', 250.0, tuple(250.0 + (12 if i % 2 else -12) for i in range(20)), 3.18),
    ('未填管径', 250.0, (250.0,) * 20, 0.0),
]

cards = []
for title, mass, series, bore in CASES:
    tag(title)
    device = cfg.devices[0]
    device.pipe_diameter_mm = bore
    card = DeviceCard(device, 0, view_mode='list')
    history = [TrendPoint(float(i), value, mass, 18.2, True)
               for i, value in enumerate(series)]
    card.set_trend(history)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                          online=True, setpoint=mass, mass_flow=mass,
                          volumetric_flow=mass * 0.944, pressure=14.81,
                          temperature=18.2, gas=device.gas)
    card.update_snapshot(snap, mass)
    box.addWidget(card)
    cards.append(card)

holder.setFixedWidth(580)
holder.show()
app.processEvents()
for card in cards:
    card.setFixedWidth(560)
app.processEvents()
for card in cards:
    anim = getattr(card, '_alert_anim', None)
    if anim is not None and anim.state() == anim.State.Running:
        anim.setCurrentTime(anim.duration())
app.processEvents()
for card in cards:
    print(' strip:', repr(card.alert.fullText()))
out = Path("docs/screens/strip-warnings.png")
print('saved=', holder.grab().save(str(out)))