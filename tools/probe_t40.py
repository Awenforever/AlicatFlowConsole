import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PySide6.QtGui import QImage
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import DeviceCard, FlowGauge
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
device = cfg.devices[0]

def digits_center(image, background):
    """Horizontal centre of the dark glyph run in the reading row."""
    w, h = image.width(), image.height()
    ys = range(int(h * 0.42), int(h * 0.86))
    xs = []
    for x in range(w):
        for y in ys:
            c = image.pixelColor(x, y)
            if c.alpha() > 40 and (c.red() + c.green() + c.blue()) < background - 40:
                xs.append(x)
                break
    if not xs:
        return None
    return (min(xs) + max(xs)) / 2.0

results = []
for label, value in (('positive', 398.7), ('negative', -398.7)):
    device2 = cfg.devices[0]
    card = DeviceCard(device2, 0, view_mode='grid')
    card.setFixedSize(300, 210)
    card.show()
    app.processEvents()
    snap = DeviceSnapshot(device_id=device2.id, unit_id='B', online=True,
                          setpoint=400.0, mass_flow=value, volumetric_flow=value,
                          pressure=14.85, temperature=17.0, gas='CH4', gauge_zero=14.85)
    for _ in range(3):
        card.update_snapshot(snap, 400.0)
        app.processEvents()
    gauge = card.gauge
    image = gauge.grab().toImage()
    centre = digits_center(image, 255)
    results.append((label, gauge.width(), centre))
    image.save(str(root / 'runtime' / f'grid-{label}.png'))
    card.close()
for label, width, centre in results:
    print(f'{label:9} gauge_w={width} glyph_centre={centre} half={width/2:.1f}')