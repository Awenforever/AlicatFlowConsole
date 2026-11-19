"""Native-size evidence: does the type really grow with the tile?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-native")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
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


def render(width_px: float):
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
    pix = card.grab()
    fonts = {
        "gas": card.gas_button.font().pixelSize(),
        "unit": card.identity.font().pixelSize(),
        "setpoint": card.setpoint_box.input.font().pixelSize(),
        "temp": card.temp_label.font().pixelSize(),
        "pressure": card.pressure_label.font().pixelSize(),
        "velocity": card.velocity_label.font().pixelSize(),
        "gauge_read": getattr(card.gauge, "scale", 1.0),
    }
    card.close()
    return pix.toImage(), fonts


def ink_height(img, box):
    x0, y0, x1, y1 = box
    rows = [y for y in range(y0, min(y1, img.height()))
            if any((img.pixelColor(x, y).red() + img.pixelColor(x, y).green()
                    + img.pixelColor(x, y).blue()) / 3 < 110
                   for x in range(x0, min(x1, img.width())))]
    return (max(rows) - min(rows) + 1) if rows else 0


small, fonts_small = render(CardBoard.GRID_CARD_MIN)
large, fonts_large = render(CardBoard.GRID_CARD_MAX)
small.save(str(ROOT / "runtime" / "native-min.png"))
large.save(str(ROOT / "runtime" / "native-max.png"))

print(f"card {small.width()}x{small.height()} -> {large.width()}x{large.height()}"
      f" (x{large.width() / small.width():.2f})")
for key in fonts_small:
    a, b = fonts_small[key], fonts_large[key]
    ratio = (b / a) if isinstance(a, (int, float)) and a else 0
    print(f"  {key:10} {a} -> {b}  x{ratio:.2f}")
print("ink heights (gas row / meta row):")
print("  min ", ink_height(small, (30, 0, 200, 45)), ink_height(small, (60, small.height() - 40, 240, small.height())))
print("  max ", ink_height(large, (55, 0, 380, 80)), ink_height(large, (110, large.height() - 70, 450, large.height())))

sheet = QImage(small.width() + large.width() + 16,
               max(small.height(), large.height()), QImage.Format_ARGB32)
sheet.fill(QColor("#DDDDDD"))
p = QPainter(sheet)
p.drawImage(0, 0, small)
p.drawImage(small.width() + 16, 0, large)
p.end()
print("saved", sheet.save(str(ROOT / "runtime" / "native-side.png")))
