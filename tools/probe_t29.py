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
from alicat_console.ui.dialogs import SettingsDialog
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
TABLE = {'mass': {'unit': 'SCCM'}, 'pressure': {'unit': 'PSIA'},
         'volumetric': {'unit': 'CCM'}, 'total': {'unit': 'Scm3'}}
snaps = {
  'ch4_fuel': DeviceSnapshot(device_id='ch4_fuel', unit_id='B', online=True,
        setpoint=400.0, mass_flow=398.7, volumetric_flow=376.5, pressure=44.8,
        temperature=17.1, gas='CH4', total=12.5, latency_ms=42.0,
        gauge_zero=14.87, data_table=TABLE),
  'he_diluent': DeviceSnapshot(device_id='he_diluent', unit_id='A', online=True,
        setpoint=1.6, mass_flow=1.598, volumetric_flow=1.5, pressure=14.95,
        temperature=16.2, gas='He', latency_ms=34.0, gauge_zero=14.95,
        data_table=TABLE),
  'air_coflow': DeviceSnapshot(device_id='air_coflow', unit_id='E', online=False),
}
dlg = SettingsDialog(cfg, snapshot_for=lambda d: snaps.get(d))
dlg.resize(1180, 320)
dlg.show()
app.processEvents()
dlg._refresh_dashboard()
app.processEvents()
print('rows:', len(dlg._dash_rows))
out = Path("docs/screens/t29-dashboard.png")
print('saved=', dlg.grab().save(str(out)))