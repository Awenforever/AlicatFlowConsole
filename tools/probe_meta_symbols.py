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
from alicat_console.ui.main_window import CardBoard, DeviceCard
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
SHARE = {'ch4_fuel': 400.0, 'he_diluent': 1.6, 'air_coflow': 200.0}

def snapshot(device):
    target = SHARE.get(device.id, 100.0)
    return DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                          online=True, setpoint=target,
                          mass_flow=target * 0.997,
                          volumetric_flow=target * 0.944,
                          pressure=14.81, temperature=18.2, gas=device.gas)

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(10)

def tag(text):
    label = QLabel(text)
    label.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(label)

tag('列表卡片 760px')
c1 = DeviceCard(cfg.devices[0], 0, view_mode='list')
c1.set_pressure_unit('PSIA')
c1.update_snapshot(snapshot(cfg.devices[0]), 400.0)
box.addWidget(c1)

tag('列表卡片 560px')
c2 = DeviceCard(cfg.devices[0], 0, view_mode='list')
c2.set_pressure_unit('PSIA')
c2.update_snapshot(snapshot(cfg.devices[0]), 400.0)
box.addWidget(c2)

tag('网格视图 · 面板 700px · 固定一行两个')
board = CardBoard('grid')
board.setFixedWidth(700)
for index, device in enumerate(cfg.devices):
    device.pipe_diameter_mm = 3.18
    card = DeviceCard(device, index, view_mode='grid')
    card.set_pressure_unit('PSIA')
    board.add_card(card)
    card.update_snapshot(snapshot(device), SHARE.get(device.id, 100.0))
board._apply_order()
box.addWidget(board)

holder.setFixedWidth(760)
holder.show()
app.processEvents()
c1.setFixedWidth(760)
c2.setFixedWidth(560)
app.processEvents()
for card in (c1, c2):
    anim = getattr(card, '_alert_anim', None)
    if anim is not None and anim.state() == anim.State.Running:
        anim.setCurrentTime(anim.duration())
app.processEvents()
print('columns on 700px board:', board._columns())
print('card widths:', [c.width() for c in board.cards.values()])
print('list temp/press/vel:', c1.temp_label.text(), '|', c1.pressure_label.text(), '|', c1.velocity_label.text())
out = Path("docs/screens/meta-symbols.png")
print('saved=', holder.grab().save(str(out)))