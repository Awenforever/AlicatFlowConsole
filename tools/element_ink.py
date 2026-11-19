"""Per-element growth: does each piece scale with the tile?

Geometry is taken from the live widgets, ink is measured inside each widget's
own rectangle on the rendered card, so a label that silently kept its font is
visible as a growth ratio well below the tile ratio.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-elem")

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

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

ELEMENTS = (
    ("gas", "gas_button"), ("unit_text", "identity"),
    ("setpoint_number", "setpoint_box"), ("setpoint_caption", "grid_setpoint"),
    ("reading_area", "gauge"), ("range_text", "grid_range"),
    ("mini_dial", "mini"), ("temp", "temp_label"),
    ("pressure", "pressure_label"), ("velocity", "velocity_label"),
    ("settings", "settings_btn"), ("grip", "drag_handle"),
)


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
    for timer in card.findChildren(QTimer):
        timer.stop()
    for child in card.findChildren(object):
        if isinstance(getattr(child, "_phase", None), float):
            child._phase = 0.0
    card.update()
    for _ in range(3):
        app.processEvents()
    print(f"    card {card.width()}x{card.height()} requested {width_px}"
          f" ui_scale={getattr(card, '_ui_scale', None)}"
          f" gauge_scale={getattr(getattr(card, 'gauge', None), 'scale', None)}")
    image = card.grab().toImage()
    return card, image


def ink_metrics(image: QImage, rect):
    """Ink content box inside a widget rectangle, in card pixels."""
    x0 = max(0, rect.x()); y0 = max(0, rect.y())
    x1 = min(image.width(), rect.x() + rect.width())
    y1 = min(image.height(), rect.y() + rect.height())
    rows, cols = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = image.pixelColor(x, y)
            # anything that is not the white card or the pale band behind rows
            if not (c.red() >= 244 and c.green() >= 246 and c.blue() >= 248):
                rows.append(y); cols.append(x)
    if not rows:
        return None
    return (max(cols) - min(cols) + 1, max(rows) - min(rows) + 1,
            len(rows))


def measure(width_px: float):
    card, image = build(width_px)
    out = {}
    for name, attr in ELEMENTS:
        widget = getattr(card, attr, None)
        if widget is None:
            continue
        geo = widget.geometry()
        out[name] = ink_metrics(image, geo)
    card.close()
    return out


small = measure(CardBoard.GRID_CARD_MIN)
large = measure(CardBoard.GRID_CARD_MAX)
tile_ratio = CardBoard.GRID_CARD_MAX / CardBoard.GRID_CARD_MIN
print(f"tile ratio {tile_ratio:.3f}")
print(f"{'element':18} {'min w x h':>12} {'max w x h':>12} {'w growth':>9} {'h growth':>9}")
for name, _ in ELEMENTS:
    a, b = small.get(name), large.get(name)
    if not a or not b:
        print(f"{name:18} {'-':>12} {'-':>12}")
        continue
    print(f"{name:18} {a[0]:5} x{a[1]:4} {b[0]:5} x{b[1]:4}"
          f" {b[0] / a[0]:9.2f} {b[1] / max(1, a[1]):9.2f}")
