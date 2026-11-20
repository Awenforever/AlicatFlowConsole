"""Grid card scaling metrics: ink share and element sizes.

Run headless:
    python tools/ui/metrics.py 300 380 460 540
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(
    ROOT / "runtime" / ("metrics-" + time.strftime("%H%M%S")))

DESIGN_W = 300.0
DESIGN_H = 222.0


def make_snapshot(device):
    from alicat_console.models import DeviceSnapshot

    return DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                          online=True, gas=device.gas, setpoint=12.5,
                          mass_flow=12.4, pressure=14.8, temperature=22.0)


def ink_ratio(image) -> float:
    """Fraction of pixels that are not the card background."""
    total = 0
    inked = 0
    for y in range(0, image.height(), 2):
        for x in range(0, image.width(), 2):
            colour = image.pixelColor(x, y)
            total += 1
            if colour.alpha() and (colour.red() < 244
                                   or colour.green() < 244
                                   or colour.blue() < 244):
                inked += 1
    return 100.0 * inked / max(1, total)


def element_report(card) -> dict:
    """Pixel sizes an operator would notice."""
    gauge = getattr(card, "gauge", None)
    return {
        "card": (card.width(), card.height()),
        "ui_scale": getattr(card, "_ui_scale", 1.0),
        "gas_font": card.gas_button.font().pixelSize(),
        "unit_font": card.identity.font().pixelSize(),
        "badge_font": card.status_badge.font().pixelSize(),
        "badge": (card.status_badge.width(), card.status_badge.height()),
        "action_btn": (card.settings_btn.width(), card.settings_btn.height()),
        "role_mark": (card.role_emoji.width(), card.role_emoji.height()),
        "gauge_scale": getattr(gauge, "scale", None),
        "setpoint_h": card.setpoint_box.height(),
        "setpoint_font": card.setpoint_box.input.font().pixelSize(),
        "mini": (getattr(card, "mini", None).width()
                 if getattr(card, "mini", None) else None,
                 getattr(card, "mini", None).height()
                 if getattr(card, "mini", None) else None),
    }


def render(width: int, device, app):
    from alicat_console.ui.main_window import DeviceCard

    card = DeviceCard(device, 0, view_mode="grid")
    height = int(round(width * DESIGN_H / DESIGN_W))
    card.setFixedSize(width, height)
    card.show()
    scale = max(0.85, min(2.0, width / DESIGN_W))
    card.set_ui_scale(scale)
    snapshot = make_snapshot(device)
    for _ in range(3):
        card.update_snapshot(snapshot, 12.5)
        app.processEvents()
    image = card.grab().toImage()
    report = element_report(card)
    report["ink"] = ink_ratio(image)
    report["image"] = image
    return card, report


def main(argv):
    widths = [int(value) for value in argv[1:]] or [300, 380, 460, 540]
    from PySide6.QtWidgets import QApplication
    from alicat_console.app import APP_STYLE
    from alicat_console.config import load_config

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)
    cfg = load_config(ROOT / "config.rig.json")
    device = cfg.devices[0]

    print(f"{'cell':>5} {'ink%':>6} {'scale':>6} {'gas':>4} {'unit':>4} "
          f"{'badge':>5} {'act':>4} {'role':>8} {'gauge':>6} {'sp_h':>4} "
          f"{'sp_f':>4} {'mini':>8}")
    for width in widths:
        card, report = render(width, device, app)
        mini = report["mini"]
        print(f"{width:5d} {report['ink']:6.1f} {report['ui_scale']:6.2f} "
              f"{report['gas_font']:4d} {report['unit_font']:4d} "
              f"{report['badge_font']:5d} {report['action_btn'][0]:4d} "
              f"{report['role_mark'][0]:4d}x{report['role_mark'][1]:<3d} "
              f"{report['gauge_scale']:6.2f} {report['setpoint_h']:4d} "
              f"{report['setpoint_font']:4d} "
              f"{str(mini[0]) + 'x' + str(mini[1]):>8}")
        card.deleteLater()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
