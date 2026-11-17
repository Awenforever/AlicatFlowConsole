import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.fonts import install_chinese_font

app = QApplication(sys.argv[:1])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

cfg = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")

TABLE_A = {
    "pressure": {"unit": "PSIA"}, "temperature": {"unit": "C"},
    "volumetric": {"unit": "LPM"}, "mass": {"unit": "SLPM"},
    "setpoint": {"unit": "SLPM"},
}
TABLE_B = {
    "abs press": {"unit": "PSIA"}, "flow temp": {"unit": "C"},
    "volu flow": {"unit": "CCM"}, "mass flow": {"unit": "SCCM"},
    "mass flow setpt": {"unit": "SCCM"}, "mass total": {"unit": "Scm3"},
}
snaps = {
  "ch4_fuel": DeviceSnapshot(device_id="ch4_fuel", unit_id="B", online=True,
        pressure=14.79, temperature=18.36, volumetric_flow=0.0, mass_flow=0.0,
        setpoint=0.0, gas="CH4", unit_label="SCCM", total=1234567.8,
        data_table=TABLE_B, decimals=2),
  "he_diluent": DeviceSnapshot(device_id="he_diluent", unit_id="A", online=True,
        pressure=14.83, temperature=17.94, volumetric_flow=0.0, mass_flow=0.0,
        setpoint=0.0, gas="He", unit_label="SLPM", data_table=TABLE_A, decimals=3),
  "air_coflow": DeviceSnapshot(device_id="air_coflow", unit_id="E", online=False,
        data_table=TABLE_A, decimals=1),
}

dlg = SettingsDialog(cfg, snapshot_for=lambda d: snaps.get(d))
dlg.resize(1180, 620)
dlg.show()
app.processEvents()
dlg._refresh_dashboard()
app.processEvents()
out = "docs/screens/dash-t6.png"
Path(out).parent.mkdir(parents=True, exist_ok=True)
ok = dlg.grab().save(out)
print("saved=", ok, Path(out).resolve(), "rows:", len(dlg._dash_rows))