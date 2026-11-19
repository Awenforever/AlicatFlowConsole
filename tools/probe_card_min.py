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
device = cfg.devices[0]
card = DeviceCard(device, 0, view_mode='list')
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=0.0, mass_flow=-0.02, volumetric_flow=-0.019,
                      pressure=14.86, temperature=16.4, gas='CH4', gauge_zero=14.86)
card.update_snapshot(snap, 0.0)
card.show()
app.processEvents()
print('card min width =', card.minimumSizeHint().width())
for name in ('gauge', 'mini', 'trend', 'actual', 'identity', 'telemetry'):
    child = getattr(card, name, None)
    if child is None:
        continue
    try:
        print(f'  {name:10} minW={child.minimumWidth():>4} hint={child.minimumSizeHint().width():>4}')
    except Exception as exc:
        print(f'  {name}: {exc}')