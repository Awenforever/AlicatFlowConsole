"""Assert an OFFLINE tile header never overlaps, at real tile widths."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "ovl2-" + time.strftime("%H%M%S"))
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
bad = []
for width in (240, 250, 260, 270, 280, 300, 330, 380, 460):
    for device in cfg.devices:
        card = DeviceCard(device, 0, view_mode="grid")
        card.setFixedSize(width, 190)
        card.show()
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=False, gas=device.gas, setpoint=0.0,
                              mass_flow=0.0)
        card.update_snapshot(snap, 0.0)
        for _ in range(3):
            app.processEvents()
        gas, ident, badge = (card.gas_button.geometry(), card.identity.geometry(),
                             card.status_badge.geometry())
        print(f"w={width} {device.unit_id} gas={gas.left()}..{gas.right()} "
              f"id={ident.left()}..{ident.right()} badge={badge.left()}..{badge.right()} "
              f"ident_w={ident.width()} text={card.identity.text()!r}")
        if ident.right() >= badge.left() or gas.right() >= ident.left() or ident.left() < gas.right():
            bad.append((width, device.unit_id))
        card.deleteLater()
print("offline overlaps:", len(bad), bad[:6])
