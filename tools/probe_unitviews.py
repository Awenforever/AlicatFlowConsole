
"""Which unit-bearing widget does set_unit miss, per view mode?"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-unitviews"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.config import load_config
from alicat_console.ui.main_window import DeviceCard

app = QApplication([])
cfg = load_config(None)
dev = next(d for d in cfg.devices if d.id == "ch4_main")
dev.unit = "SCCM"
dev.full_scale = 500.0

for mode in ("list", "grid"):
    card = DeviceCard(dev, 0, view_mode=mode)
    card.resize(700, 140)
    card.show()
    app.processEvents()
    print("==", mode)
    card.set_unit("SLPM")
    app.processEvents()
    print("  device.unit:", card.device.unit)
    print("  list readout QLabel:", repr(getattr(card, "unit", None).text() if hasattr(card, "unit") else None))
    print("  setpoint_unit:", repr(card.setpoint_unit.text()))
    print("  grid_setpoint_unit:", repr(getattr(card, "grid_setpoint_unit", None).text() if hasattr(card, "grid_setpoint_unit") else None))
    print("  grid_range:", repr(getattr(card, "grid_range", None).text() if hasattr(card, "grid_range") else None))
    gauge = getattr(card, "gauge", None)
    print("  gauge.unit:", repr(gauge.unit if gauge else None))
    mini = getattr(card, "mini", None)
    print("  mini.unit:", repr(getattr(mini, "unit", None) if mini else None))
    # every QLabel that still shows the old unit
    stale = []
    for w in card.findChildren(QLabel):
        if "SCCM" in w.text() or "sccm" in w.text():
            stale.append(w.text())
    print("  labels still on sccm:", stale)
    card.close(); card.deleteLater(); app.processEvents()
