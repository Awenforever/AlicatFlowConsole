"""Compare geometry of the same card at min and max, in design units."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-geo2")

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import CardBoard, DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
CFG = load_config(ROOT / "config.rig.json")


def build(width_px: float):
    device = CFG.devices[0]
    card = DeviceCard(device, 0, view_mode="grid")
    scale = width_px / CardBoard.DESIGN_W
    card.set_grid_height(round(CardBoard.DESIGN_H * scale))
    card.set_ui_scale(scale)
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id, online=True,
                          setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
                          pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85)
    card.update_snapshot(snap, 400.0)
    card.setFixedSize(round(width_px), round(CardBoard.DESIGN_H * scale))
    card.show()
    for _ in range(6):
        app.processEvents()
    return card, scale


def report(label, width_px):
    card, scale = build(width_px)
    print(f"--- {label}: card {card.width()}x{card.height()} scale {scale:.3f}")
    for name in ("gas_button", "identity", "settings_btn", "source_btn",
                 "drag_handle", "setpoint_box", "gauge", "_right_slot",
                 "temp_label", "pressure_label", "velocity_label"):
        w = getattr(card, name, None)
        if w is None:
            continue
        g = w.geometry()
        print(f"  {name:14} x={g.x() / scale:6.1f} y={g.y() / scale:6.1f}"
              f" w={g.width() / scale:6.1f} h={g.height() / scale:6.1f}")
    card.close()


report("min 240", CardBoard.GRID_CARD_MIN)
report("max 460", CardBoard.GRID_CARD_MAX)
