
"""Verify the two views agree on the unit, and that grid keeps one full alarm."""
import os, sys, types
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r26check"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import DeviceCard

app = QApplication([])
cfg = load_config(None)
dev = next(d for d in cfg.devices if d.id == "ch4_main")
dev.unit = "SCCM"
dev.full_scale = 500.0

for mode in ("list", "grid"):
    dev.unit = "SCCM"
    card = DeviceCard(dev, 0, view_mode=mode)
    card.resize(700, 172)
    card.show()
    app.processEvents()
    # the instrument now reports SLPM; both views must follow
    card._last_snap = types.SimpleNamespace(unit_label="SLPM")
    card.set_unit("SLPM")
    card._set_alert_extent(0.0)
    app.processEvents()
    print("==", mode)
    print("   display_unit:", card.display_unit())
    print("   setpoint unit text:", card.setpoint_unit.text() if not card.is_grid else card.grid_setpoint_unit.text())
    print("   list readout label:", card.unit.text() if hasattr(card, "unit") else "-")
    print("   grid_range:", card.grid_range.text() if hasattr(card, "grid_range") else "-")
    print("   gauge.unit:", card.gauge.unit if hasattr(card, "gauge") else "-")
    card.close(); card.deleteLater(); app.processEvents()

# grid alarm: one sentence, complete
dev.unit = "SCCM"
card = DeviceCard(dev, 0, view_mode="grid")
card.show(); app.processEvents()
card.alert.setText("流量偏差 45.2%（超出 ±2%）")
print("grid alarm sample:", repr(card.alert.text()))
