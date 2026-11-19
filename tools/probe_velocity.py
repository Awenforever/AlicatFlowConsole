import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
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
def check(width, diameter):
    device = cfg.devices[0]
    device.pipe_diameter_mm = diameter
    card = DeviceCard(device, 0, view_mode='list')
    card.resize(width, 116)
    card.show()
    app.processEvents()
    snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=376.5,
                          pressure=44.81, temperature=17.4, gas='CH4', gauge_zero=14.85)
    for _ in range(3):
        card.update_snapshot(snap, 400.0)
        app.processEvents()
    out = []
    for name in ('temp_label', 'pressure_label', 'velocity_label'):
        label = getattr(card, name)
        need = label.sizeHint().width()
        have = label.width()
        out.append(f'{name}={label.text()!r}({have}/{need})')
    print(f'w={width} d={diameter}: ' + ' '.join(out))
    card.close()
for width in (700, 676, 660, 640):
    check(width, 3.18)