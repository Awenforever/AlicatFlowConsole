"""Render the device card across the whole visual matrix, from either tree.

Usage:  python tools/card_matrix.py --out DIR

The same script runs against the pre-refactor worktree and the current tree, so
the two sets of PNGs can be compared pixel by pixel.  It builds cards directly
instead of going through a window: window sizing, demo data and device order
would otherwise differ between the two trees and drown the real differences.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def load_card_class():
    try:
        from alicat_console.ui.device_card import DeviceCard

        return DeviceCard
    except Exception:
        from alicat_console.ui.main_window import DeviceCard

        return DeviceCard


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--style", default=None,
                        help="stylesheet file shared by both trees")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    app.setStyle("Fusion")
    # Both trees expose the product's single stylesheet as app.APP_STYLE; the
    # reference predates the split into assets/*.qss.
    if args.style:
        app.setStyleSheet(Path(args.style).read_text(encoding="utf-8"))
    else:
        from alicat_console.app import APP_STYLE

        app.setStyleSheet(APP_STYLE)
    try:
        from alicat_console.ui.fonts import install_chinese_font

        install_chinese_font()
    except Exception:
        pass

    from alicat_console.models import DeviceConfig, DeviceSnapshot

    DeviceCard = load_card_class()
    # One fixed device identity: the demo profile differs between the two
    # trees, and its nameplate text alone moves thousands of pixels.
    device = DeviceConfig(
        id="dev1", label="CH4 主流量", gas="CH4", port_id="bus1", unit_id="A",
        unit="SCCM", role="fuel", full_scale=500.0, max_setpoint=500.0,
        decimals=4,
    )

    def snapshot(value_ratio: float, online: bool = True) -> DeviceSnapshot:
        setpoint = 100.0
        actual = setpoint * value_ratio
        return DeviceSnapshot(
            device_id=device.id,
            unit_id=device.unit_id,
            online=online,
            setpoint=setpoint,
            mass_flow=actual,
            volumetric_flow=actual * 0.98,
            pressure=101.3,
            temperature=24.0,
            gas=device.gas or "CH4",
            latency_ms=16.0,
            firmware="A 10v05",
            control_variable="mass_flow",
            unit_label=device.unit or "SCCM",
            decimals=4,
        )

    states = {
        "normal": (snapshot(1.0), "online"),
        "alarm": (snapshot(1.08), "online"),
        "offline": (None, "offline"),
        "connecting": (None, "connecting"),
    }
    sizes = {
        "list": [(454, 116), (599, 116), (640, 140)],
        "grid": [(216, 165), (230, 165), (260, 200), (300, 230)],
    }

    manifest = []
    for mode, mode_sizes in sizes.items():
        for state, (snap, link) in states.items():
            for width, height in mode_sizes:
                for hover in (False, True):
                    card = DeviceCard(device, 0, "bus1", [], mode, 2.0, 60.0)
                    card.resize(width, height)
                    card.show()
                    app.processEvents()
                    try:
                        card.set_link_state(link)
                    except Exception:
                        pass
                    try:
                        card.update_snapshot(snap, None)
                    except TypeError:
                        card.update_snapshot(snap)
                    if hover:
                        try:
                            card._animate_border(1.0)
                        except Exception:
                            pass
                    # Settle every animation before grabbing: the border, the
                    # alert band and the gauge fill all animate, and a grab
                    # mid-flight compares animation phase instead of layout.
                    try:
                        from PySide6.QtCore import QAbstractAnimation

                        for anim in card.findChildren(QAbstractAnimation):
                            anim.setCurrentTime(anim.duration() or 1)
                    except Exception:
                        pass
                    for _ in range(4):
                        app.processEvents()
                    card.repaint()
                    app.processEvents()
                    name = "%s-%s-%dx%d-%s.png" % (mode, state, width, height, "hover" if hover else "idle")
                    card.grab().save(str(out / name))
                    manifest.append({
                        "image": name,
                        "mode": mode,
                        "state": state,
                        "width": card.width(),
                        "height": card.height(),
                        "hover": hover,
                    })
                    card.close()
                    card.deleteLater()
                    app.processEvents()

    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("rendered %d cards into %s" % (len(manifest), out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())