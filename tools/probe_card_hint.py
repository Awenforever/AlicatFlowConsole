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
device = next(d for d in cfg.devices if d.id == "ch4_fuel")
device.pipe_diameter_mm = 3.18
table = {
    "abs press": {"unit": "PSIA"}, "flow temp": {"unit": "`C"},
    "volu flow": {"unit": "CCM"}, "mass flow": {"unit": "SCCM"},
    "mass flow setpt": {"unit": "SCCM"}, "mass total": {"unit": "Scm3"},
}
snap = DeviceSnapshot(device_id=device.id, unit_id='B', online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=376.6,
                      pressure=14.81, temperature=18.2, gas='CH4',
                      unit_label='SCCM', total=12.5, data_table=table,
                      model='MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA,GAS:Ch4,WP:145,DP:14.5,SW.25',
                      serial='565229', firmware='10v23.0-R24')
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
ok = card.grab().save(str(out))
print('saved=', ok)
print('hint=', card.alert.fullText())
print('tooltip=', card.toolTip().replace(chr(10), ' | '))