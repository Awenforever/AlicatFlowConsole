
"""Standalone list card: unit label follows the readback."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r159"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import DeviceConfig
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
device = DeviceConfig(id="d1", label="N2", gas="N2", unit="SCCM", full_scale=500.0,
                      decimals=3, unit_id="C", port_id="COM9", role="unknown")
card = DeviceCard(device, 0, view_mode="list")
card.resize(600, 0)
snap = DeviceSnapshot(device_id="d1", unit_id="C", online=True, gas="N2",
                      setpoint=0.026, mass_flow=0.018, pressure=101.3,
                      temperature=24.0, unit_label="SLPM")
card.update_snapshot(snap, 0.026)
for _ in range(4): app.processEvents()
print("device unit:", device.unit)
print("list label:", card.unit.text(), "| setpoint button:", card.setpoint_unit.text(),
      "| actual:", card.actual.text(), "| display_unit:", card.display_unit())
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
card.show()
for _ in range(3): app.processEvents()
card.grab().save(born + r"\list-unit-slpm.png")
grid = DeviceCard(device, 0, view_mode="grid")
grid.resize(340, 260); grid.set_grid_height(260)
grid.update_snapshot(snap, 0.026)
for _ in range(3): app.processEvents()
print("grid caption:", grid.grid_range.text(), "| grid dial unit:", grid.gauge.unit)
