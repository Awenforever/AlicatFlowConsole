import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import DeviceCard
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
    ('敞口（表压 0）', 14.81, 14.81),
    ('加压 +30 psi（表压 +206.8 kPa）', 44.81, 14.81),
    ('抽到 20 kPa 绝压（表压 -81.3 kPa）', 20.0 / 6.894757293168361, 14.81),
]

cards = []
for title, pressure, zero in CASES:
    tag(title)
    device = cfg.devices[0]
    device.pipe_diameter_mm = 3.18
    card = DeviceCard(device, 0, view_mode='list')
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                          online=True, setpoint=0.0, mass_flow=0.0,
                          volumetric_flow=0.0, pressure=pressure,
                          temperature=18.2, gas=device.gas,
                          gauge_zero=zero)
    card.update_snapshot(snap, 0.0)
    box.addWidget(card)
    cards.append(card)

holder.setFixedWidth(760)
holder.show()
app.processEvents()
for card in cards:
    card.setFixedWidth(760)
app.processEvents()
for card in cards:
    print(' pressure label:', card.pressure_label.text())
    print('   tooltip:', card.pressure_label.toolTip().replace(chr(10), ' | '))
out = Path("docs/screens/gauge-pressure.png")
print('saved=', holder.grab().save(str(out)))