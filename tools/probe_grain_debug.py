
import math, os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from alicat_console.ui.main_window import FlowGauge
app = QApplication([])
g = FlowGauge(); g.actual, g.setpoint, g.full_scale, g.perfect = 300.0, 300.0, 500.0, True
g._timer.stop()
for _ in range(5):
    g._advance_particles()
print("af", g.af, "particles", [(p["seed"], round(p["age"],2), p.get("head"), p.get("band")) for p in g._particles])
