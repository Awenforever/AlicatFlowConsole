"""Compare header widget geometry+fonts: baseline tree vs current tree."""
import os
import sys
from pathlib import Path

tree = Path(sys.argv[1])
sys.path.insert(0, str(tree))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-hdr")

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

CFG = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
device = CFG.devices[0]
card = DeviceCard(device, 0, view_mode="grid")
if hasattr(card, "set_ui_scale"):
    card.set_ui_scale(1.0)
snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                      setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                      pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
card.update_snapshot(snap, 400.0)
card.setFixedSize(300, 222)
card.show()
for _ in range(6):
    app.processEvents()

print("tree:", tree.name)
for name in ("gas_button", "identity", "role_emoji", "settings_btn"):
    w = getattr(card, name, None)
    if w is None:
        continue
    g = w.geometry()
    f = w.font()
    print(f"  {name:12} geo={g.x()},{g.y()} {g.width()}x{g.height()}"
          f" font_px={f.pixelSize()} font_pt={f.pointSizeF():.1f}"
          f" text={w.text() if hasattr(w, 'text') else ''}")
