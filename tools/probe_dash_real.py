
import json, os, sys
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

root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
report = json.loads((root / "docs/screens/probe-real.json").read_text(encoding="utf-8"))

snaps = {}
for entry in report["devices"]:
    last = entry["last"] or {}
    unit = entry.get("mass_unit") or last.get("unit_label") or ""
    snaps[entry["device"]] = DeviceSnapshot(
        device_id=entry["device"],
        unit_id=entry["unit_id"],
        online=bool(entry["all_online"]),
        pressure=last.get("pressure"),
        temperature=last.get("temperature"),
        volumetric_flow=last.get("volumetric_flow"),
        mass_flow=last.get("mass_flow"),
        setpoint=last.get("setpoint"),
        total=last.get("total"),
        gas=last.get("gas") or "",
        unit_label=unit,
        data_table={
            "mass": {"unit": unit},
            "pressure": {"unit": entry.get("pressure_unit") or "PSIA"},
            "volumetric": {"unit": "CCM" if unit == "SCCM" else "LPM"},
            "setpoint": {"unit": unit},
        },
    )

dlg = SettingsDialog(cfg, snapshot_for=lambda d: snaps.get(d))
dlg.resize(1180, 300)
dlg.show()
app.processEvents()
dlg._refresh_dashboard()
app.processEvents()
out = root / "docs/screens/dash-t6-real.png"
ok = dlg.grab().save(str(out))
print("saved=", ok, out)
