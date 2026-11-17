import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

from alicat_console.ui.main_window import DeviceCard

device = DeviceConfig(id='ch4', label='CH4 主路', gas='CH4', unit='SCCM',
                      full_scale=500.0, decimals=2, unit_id='B',
                      port_id='COM12', role='fuel', pipe_diameter_mm=3.18)
snap = DeviceSnapshot(device_id='ch4', unit_id='B', online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=376.6,
                      pressure=44.8, temperature=21.0, gas='CH4',
                      unit_label='SCCM', total=12.5)
card = DeviceCard(device, 0, view_mode='list')
card.resize(560, 0)
card.update_snapshot(snap, 400.0)
card.show()
app.processEvents()
anim = getattr(card, '_alert_anim', None)
if anim is not None and anim.state() == anim.State.Running:
    anim.setCurrentTime(anim.duration())
app.processEvents()
out = Path("docs/screens/card-hint-t14.png")
out.parent.mkdir(parents=True, exist_ok=True)
ok = card.grab().save(str(out))
print('saved=', ok, out.resolve())
print('hint=', card.alert.fullText())