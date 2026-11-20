"""The badge must float in the gap without moving anything else."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "float-" + time.strftime("%H%M%S"))
os.makedirs(os.environ["ALICAT_FLOW_CONSOLE_HOME"], exist_ok=True)
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
cfg = load_config(os.path.join(ROOT, "config.rig.json"))


def build(online):
    card = DeviceCard(cfg.devices[0], 0, view_mode="grid")
    card.setFixedSize(300, 190)
    card.show()
    snap = DeviceSnapshot(device_id=cfg.devices[0].id, unit_id=cfg.devices[0].unit_id,
                          online=online, gas=cfg.devices[0].gas, setpoint=0.0,
                          mass_flow=0.0)
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    # A live card is refreshed 4x a second: the second poll is what a real
    # tile sees right after layout.
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    return card


def box(card):
    return {
        "gas": card.gas_button.geometry(),
        "identity": card.identity.geometry(),
        "settings": card.settings_btn.geometry(),
        "source": card.source_btn.geometry(),
        "grip": card.drag_handle.geometry(),
        "badge": card.status_badge.geometry(),
        "badge_visible": card.status_badge.isVisible(),
    }


on = build(True)
off = build(False)
a, b = box(on), box(off)
for key in ("gas", "identity", "settings", "source", "grip"):
    print(key, a[key], b[key], "SAME" if a[key] == b[key] else "MOVED")
print("badge online :", a["badge"], a["badge_visible"])
print("badge offline:", b["badge"], b["badge_visible"])
print("grip bottom  :", b["grip"].y() + b["grip"].height())
print("badge top    :", b["badge"].y())
