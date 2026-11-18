import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.icons import icon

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

def mock(card, compact):
    # preview only: rewrite the two meta labels and insert a pressure one
    if compact:
        card.temp_label.setText('18.2 °C')
        card.velocity_label.setText('0.79 m/s')
        pressure_text = '14.81 PSIA'
    else:
        card.temp_label.setText('气体温度 18.2 °C')
        card.velocity_label.setText('估算流速 0.79 m/s')
        pressure_text = '绝压 14.81 PSIA'
    icon_label = QLabel(card)
    icon_label.setPixmap(icon('pressure', '#7C3AED', 12).pixmap(12, 12))
    icon_label.setFixedSize(13, 13)
    value_label = QLabel(pressure_text, card)
    value_label.setStyleSheet('font-size:11.8px; color:#667085;')
    value_label.setSizePolicy(card.temp_label.sizePolicy())
    def find(layout):
        for i in range(layout.count()):
            item = layout.itemAt(i)
            sub = item.layout()
            if sub is None:
                continue
            if sub.indexOf(card.temp_label) >= 0:
                return sub
            found = find(sub)
            if found is not None:
                return found
        return None

    layout = find(card.layout())
    if layout is None:
        raise RuntimeError("meta row not found")
    idx = layout.indexOf(card.velocity_label)
    layout.insertWidget(idx, icon_label)
    layout.insertWidget(idx + 1, value_label)
    if compact:
        layout.insertSpacing(idx, 5)

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(8)

def tag(text):
    label = QLabel(text)
    label.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(label)

tag('列表卡片 560px — 现有写法加绝压（词+图标）')
c1 = DeviceCard(device, 0, view_mode='list')
c1.resize(560, 0)
c1.update_snapshot(snap, 500.0)
mock(c1, compact=False)
box.addWidget(c1)

tag('列表卡片 560px — 紧凑写法（只用图标）')
c2 = DeviceCard(device, 0, view_mode='list')
c2.resize(560, 0)
c2.update_snapshot(snap, 500.0)
mock(c2, compact=True)
box.addWidget(c2)

tag('网格卡片 340px — 紧凑写法（图标）')
c3 = DeviceCard(device, 0, view_mode='grid')
c3.resize(340, 260)
c3.set_grid_height(260)
c3.update_snapshot(snap, 500.0)
mock(c3, compact=True)
box.addWidget(c3)

tag('网格卡片 206px（最小宽度）— 紧凑写法')
c4 = DeviceCard(device, 0, view_mode='grid')
c4.resize(206, 260)
c4.set_grid_height(260)
c4.update_snapshot(snap, 500.0)
mock(c4, compact=True)
box.addWidget(c4)

holder.show()
app.processEvents()
for c in (c1, c2, c3):
    anim = getattr(c, '_alert_anim', None)
    if anim is not None and anim.state() == anim.State.Running:
        anim.setCurrentTime(anim.duration())
app.processEvents()
out = Path("docs/screens/pressure-placement-preview.png")
ok = holder.grab().save(str(out))
print('saved=', ok)
print('list-words meta =', c1._meta_row.geometry().width(), 'identity =', c1.identity.width())
print('list-icons meta =', c2._meta_row.geometry().width(), 'identity =', c2.identity.width())
print('grid-icons meta =', c3._meta_row.geometry().width())