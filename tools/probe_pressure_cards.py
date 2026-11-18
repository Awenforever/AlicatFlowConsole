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
device = next(d for d in cfg.devices if d.id == "ch4_fuel")
device.pipe_diameter_mm = 3.18
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=500.0, mass_flow=498.7, volumetric_flow=471.2,
                      pressure=14.81, temperature=18.2, gas='CH4')

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(8)

def tag(text):
    label = QLabel(text)
    label.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(label)

made = []
for title, mode, width, height, unit in (
    ('列表 760px / PSIA', 'list', 760, 0, 'PSIA'),
    ('列表 760px / kPa', 'list', 760, 0, 'kPa'),
    ('列表 560px / PSIA（窄）', 'list', 560, 0, 'PSIA'),
    ('网格 340px / PSIA', 'grid', 340, 260, 'PSIA'),
    ('网格 206px / PSIA（最小宽度）', 'grid', 206, 260, 'PSIA'),
):
    tag(title)
    card = DeviceCard(device, 0, view_mode=mode)
    card.setFixedWidth(width)
    if mode == 'grid':
        card.set_grid_height(height)
    else:
        card.setFixedHeight(card.sizeHint().height())
    card.set_pressure_unit(unit)
    card.update_snapshot(snap, 500.0)
    box.addWidget(card)
    made.append(card)

holder.setFixedWidth(800)
holder.show()
app.processEvents()
# the grid card re-applies its own min/max in showEvent, so pin the widths last
for card, width in zip(made, (760, 760, 560, 340, 206)):
    card.setFixedWidth(width)
app.processEvents()
for card in made:
    anim = getattr(card, '_alert_anim', None)
    if anim is not None and anim.state() == anim.State.Running:
        anim.setCurrentTime(anim.duration())
app.processEvents()
out = Path("docs/screens/pressure-in-cards.png")
print('saved=', holder.grab().save(str(out)))
for card in made:
    row = card._top_row
    print('  card', card.width(), 'top row', row.geometry().width(),
          'identity', card.identity.width(),
          'meta', row.itemAt(row.count() - 2).layout().geometry().width()
          if row.itemAt(row.count() - 2).layout() else 'n/a',
          'temp', card.temp_label.width(), 'press', card.pressure_label.width(),
          'vel', card.velocity_label.width())