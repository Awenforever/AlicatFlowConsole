import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QHBoxLayout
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
box.setSpacing(6)
def tag(text):
    lab = QLabel(text)
    lab.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(lab)
cases = [('敞口 0', 14.87), ('加压 +206.8', 44.81), ('抽压 -82.1', 20.0/6.894757293168361)]
cards = []
for title, p in cases:
    tag(title)
    device = cfg.devices[0]
    card = DeviceCard(device, 0, view_mode='list')
    snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
                          pressure=p, temperature=17.0, gas='CH4',
                          gauge_zero=14.87)
    card.update_snapshot(snap, 0.0)
    box.addWidget(card)
    cards.append(card)
holder.setFixedWidth(820)
holder.show()
app.processEvents()
for card in cards:
    card.setFixedWidth(820)
app.processEvents()
for card in cards:
    print('sign=', repr(card.pressure_sign.text()), 'value=', repr(card.pressure_label.text()),
          'card h =', card.height())
out = Path("docs/screens/t18-gauge-sign.png")
print('saved=', holder.grab().save(str(out)))