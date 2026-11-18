import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontMetrics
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

def measure(mode, width, height):
    card = DeviceCard(device, 0, view_mode=mode)
    if mode == 'grid':
        card.resize(width, height)
        card.set_grid_height(height)
    else:
        card.resize(width, 0)
    card.update_snapshot(snap, 500.0)
    card.show()
    app.processEvents()
    fm = QFontMetrics(card.temp_label.font())
    temp_w = fm.horizontalAdvance(card.temp_label.text()) + 13 + 4
    vel_w = fm.horizontalAdvance(card.velocity_label.text()) + 13 + 4
    print(f'{mode} w={width}: meta temp={temp_w}px velocity={vel_w}px total={temp_w + vel_w}px')
    if mode == 'list':
        print('    identity width =', card.identity.width(), 'px; text =', card._identity_text)
    return card

measure('list', 560, 0)
measure('grid', 206, 260)
measure('grid', 300, 260)
measure('grid', 460, 260)