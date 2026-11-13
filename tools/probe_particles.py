
"""How many grains are alive at once, before/after the round-24 tuning."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from alicat_console.ui.main_window import FlowGauge
app = QApplication([])
g = FlowGauge()
g.actual = 100.0
g.setpoint = 100.0
g.full_scale = 500.0
g.perfect = True
g._timer.stop()
alive = []
bursts = []
prev = 0
for _ in range(400):          # 16 s of animation
    g._advance_particles()
    d = len(g._particles) - prev
    if d > 0:
        bursts.append(d)
    prev = len(g._particles)
    alive.append(len(g._particles))
print("burst sizes:", bursts[:14], "...")
print("burst every ~%.2fs" % (16.0 / max(1, len(bursts))))
print("alive: min=%d max=%d mean=%.1f" % (min(alive), max(alive), sum(alive)/len(alive)))
