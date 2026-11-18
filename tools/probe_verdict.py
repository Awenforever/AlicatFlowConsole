import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from PySide6.QtCore import Qt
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
device = next(d for d in cfg.devices if d.id == "ch4_fuel")
device.pipe_diameter_mm = 3.18
table = {
    "abs press": {"unit": "PSIA"}, "volu flow": {"unit": "CCM"},
    "mass flow": {"unit": "SCCM"}, "mass flow setpt": {"unit": "SCCM"},
    "mass total": {"unit": "Scm3"},
}

def snap(vol):
    return DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=500.0, mass_flow=500.0, volumetric_flow=vol,
                          pressure=14.81, temperature=18.2, gas='CH4',
                          unit_label='SCCM', data_table=table, decimals=2)

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(8, 8, 8, 8)
box.setSpacing(10)

cases = [
    ('一致（本机实测与推算相符）', 472.5),
    ('不一致（设备若以 25 °C 为标况）', 516.0),
]
cards = []
for title, vol in cases:
    tag = QLabel(title)
    tag.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(tag)
    card = DeviceCard(device, 0, view_mode='list')
    card.resize(560, 0)
    card.update_snapshot(snap(vol), 500.0)
    box.addWidget(card)
    cards.append(card)
holder.show()
app.processEvents()
for card in cards:
    anim = getattr(card, '_alert_anim', None)
    if anim is not None and anim.state() == anim.State.Running:
        anim.setCurrentTime(anim.duration())
app.processEvents()
out = Path("docs/screens/card-standard-verdict.png")
ok = holder.grab().save(str(out))
print('saved=', ok)
for card in cards:
    print('  ', card.alert.fullText(), '| amber' if '#FEF3E2' in card.alert.styleSheet() else '| blue')