
"""The header suggestion must ask before rewriting a device."""
import os, sys, types
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r31"
from unittest import mock
from PySide6.QtWidgets import QApplication, QMessageBox
from alicat_console.models import DeviceConfig, MappingConfig
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
device = DeviceConfig(id="dev", label="D", gas="CH4", port_id="p", unit_id="A",
                      unit="SCCM", role="unknown", full_scale=500.0, max_setpoint=500.0)
mapping = MappingConfig(device_id="dev", column="E", header="CH4 (SCCM)")
host = types.SimpleNamespace(_mappings={"dev": mapping}, conditions=[],
                             _pending_units={}, read_only=False, connected=False,
                             worker=None, _last_snapshots={})
seen = []
def fake_question(parent, title, text, *args, **kwargs):
    seen.append(text)
    return QMessageBox.StandardButton.No
with mock.patch.object(QMessageBox, "question", side_effect=fake_question):
    notes = MainWindow._declared_from_header(host, device, "C2H4 (SLPM)", column="E")
print("dialog shown:", bool(seen))
print("gas kept after No:", device.gas, "| notes:", notes)
with mock.patch.object(QMessageBox, "question",
                       return_value=QMessageBox.StandardButton.Yes):
    notes = MainWindow._declared_from_header(host, device, "C2H4 (SLPM)", column="E")
print("gas after Yes:", device.gas, "| pending unit:", host._pending_units)
