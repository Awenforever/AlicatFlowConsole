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
from alicat_console.ui.main_window import DeviceCard, CardBoard
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(8)
def tag(text):
    lab = QLabel(text)
    lab.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(lab)
golden = [('正值 398.700', 398.7), ('负值 -398.700', -398.7)]
cards = []
for title, value in golden:
    tag(title + ' · 列表')
    device = cfg.devices[0]
    card = DeviceCard(device, 0, view_mode='list')
    snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=400.0, mass_flow=value, volumetric_flow=value*0.944,
                          pressure=14.87, temperature=17.0, gas='CH4', gauge_zero=14.87)
    card.update_snapshot(snap, 400.0)
    box.addWidget(card)
    cards.append(card)
tag('网格：正值与负值并排（数字位置应一致）')
board = CardBoard('grid')
board.setFixedWidth(760)
for idx, value in enumerate((398.7, -398.7)):
    device = cfg.devices[0]
    tile = DeviceCard(device, idx, view_mode='grid')
    board.add_card(tile)
    snap = DeviceSnapshot(device_id=device.id + str(idx), unit_id='B', online=True,
                          setpoint=400.0, mass_flow=value, volumetric_flow=value*0.944,
                          pressure=14.87, temperature=17.0, gas='CH4', gauge_zero=14.87)
    tile.update_snapshot(snap, 400.0)
board._apply_order()
box.addWidget(board)
holder.setFixedWidth(790)
holder.show()
app.processEvents()
for card in cards:
    card.setFixedWidth(790)
app.processEvents()
for card in cards:
    print('list actual=', repr(card.actual.text()), 'sign=', repr(card.actual_sign.text()), 'h=', card.height())
out = Path("docs/screens/t16-negative.png")
print('saved=', holder.grab().save(str(out)))