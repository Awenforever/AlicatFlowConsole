
"""Do the grains of a fresh burst stay visibly apart as they appear?"""
import math, os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from alicat_console.ui.main_window import FlowGauge

app = QApplication([])
g = FlowGauge()
g.actual, g.setpoint, g.full_scale, g.perfect = 300.0, 300.0, 500.0, True
g._timer.stop()
g.af = 0.6
RADIUS, STROKE = 100.0, 9

def pos(p):
    u = min(1.0, p["age"] / p["life"])
    head = p.get("head", 0.0)
    ease = 1.0 - (1.0 - u) ** 4.4
    travel = head + (1.0 - head) * ease
    ang = math.pi * (1.0 - g.af * travel)
    r = RADIUS + p.get("band", 0) * STROKE * 0.19
    return math.cos(ang) * r, -math.sin(ang) * r

worst_young = None
worst_any = None
for tick in range(250):
    g._advance_particles()
    g.af = 0.6
    grains = list(g._particles)
    for i in range(len(grains)):
        for j in range(i + 1, len(grains)):
            a, b = grains[i], grains[j]
            (ax, ay), (bx, by) = pos(a), pos(b)
            d = math.hypot(ax - bx, ay - by)
            if worst_any is None or d < worst_any[0]:
                worst_any = (d, tick)
            if a["age"] < 0.4 and b["age"] < 0.4:
                if worst_young is None or d < worst_young[0]:
                    worst_young = (d, tick, a["seed"], b["seed"])
print("closest pair while young (<0.4 s): %.2f px" % worst_young[0],
      "(tick %d, seeds %d/%d)" % (worst_young[1], worst_young[2], worst_young[3]))
print("closest pair overall: %.2f px at tick %d" % worst_any)
