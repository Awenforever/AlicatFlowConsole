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
cases = [
    ('常温常压', 17.4, 14.85, 0.79, 14.85),
    ('负压+高速', 17.4, 6.0, 123.45, 14.85),
    ('极长', -123.4, 60.0, 999.99, 14.85),
]
for label, temp, press, vel, zero in cases:
    device = cfg.devices[0]
    device.pipe_diameter_mm = 3.18
    card = DeviceCard(device, 0, view_mode='list')
    card.resize(676, 116)
    card.show()
    app.processEvents()
    snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=vel * 3.6,
                          pressure=press, temperature=temp, gas='CH4', gauge_zero=zero)
    for _ in range(3):
        card.update_snapshot(snap, 400.0)
        app.processEvents()
    parts = []
    for name in ('temp_label', 'pressure_label', 'velocity_label'):
        lab = getattr(card, name)
        parts.append(f'{lab.text()!r} {lab.width()}/{lab.sizeHint().width()}')
    print(label, ' | '.join(parts))
    card.close()