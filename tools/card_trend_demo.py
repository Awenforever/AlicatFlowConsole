"""Render integrated cards with realistic synthetic trend history.

The window is genuinely connected to the demo simulator; only the five-minute
history is synthetic.  The connected chrome (在线 / 断开 / enabled apply)
therefore cannot contradict the cards.
"""
from __future__ import annotations

import math
import os
import random
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-card-trend-demo"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow


SP = {
    "ch4_main": 196.69983,
    "c2h4_500": 65.566609,
    "n2_250": 0.0,
    "ch4_coflow": 164.25654,
}


def make_history(rng: random.Random):
    data = {}
    for device_id, sp in SP.items():
        points = []
        for t in range(300):
            ch4 = 0.62 * math.sin(2 * math.pi * t / 53.0)
            ch4 += 0.19 * math.sin(2 * math.pi * t / 8.5) + rng.gauss(0, 0.12)
            c2h4 = 0.31 * math.sin(2 * math.pi * t / 47.0)
            c2h4 += 0.12 * math.sin(2 * math.pi * t / 10.5) + rng.gauss(0, 0.07)
            n2 = 0.22 + 0.11 * math.sin(2 * math.pi * t / 37.0) + rng.gauss(0, 0.035)
            coflow = -6.2 * (t / 300.0)
            coflow += 0.38 * math.sin(2 * math.pi * t / 39.0)
            coflow += 0.10 * math.sin(2 * math.pi * t / 6.8) + rng.gauss(0, 0.13)
            flow = {
                "ch4_main": sp + ch4,
                "c2h4_500": sp + c2h4,
                "n2_250": n2,
                "ch4_coflow": sp + coflow,
            }[device_id]
            temperature = 24.0 + 0.18 * math.sin(2 * math.pi * t / 71.0) + rng.gauss(0, 0.04)
            points.append((float(t), flow, temperature))
        data[device_id] = points
    return data


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.resize(1380, 900)
    win.show()

    def render_all() -> None:
        if not win.connected:
            print("demo not connected:", win.state, win.conn_pill.text())
            win.stop_worker()
            win.session.close()
            app.quit()
            return
        history = make_history(random.Random(20261105))
        for mode, name in (("list", "ui_card_trends_realistic.png"),
                           ("grid", "ui_card_trends_realistic_grid.png")):
            win.cfg.ui_view_mode = mode
            if hasattr(win, "view_btn"):
                win.view_btn.set_mode(mode)
            win._create_card_board()
            win._rebuild_cards()
            snapshots = {}
            for device in win._devices:
                last_flow = history[device.id][-1][1]
                last_temp = history[device.id][-1][2]
                snapshots[device.id] = DeviceSnapshot(
                    device_id=device.id,
                    unit_id=device.unit_id,
                    online=True,
                    setpoint=SP[device.id],
                    mass_flow=last_flow,
                    volumetric_flow=last_flow,
                    pressure=101.3,
                    temperature=last_temp,
                    gas=device.gas,
                    latency_ms=42.0,
                    firmware="10v05",
                    control_variable="mass_flow",
                    unit_label=device.unit,
                )
            # Genuine demo connection; freeze its polling signals while the
            # synthetic five-minute history is injected for the image.
            win.worker.blockSignals(True)
            win._last_snapshots = snapshots
            win._trend_history = {
                device_id: deque(points, maxlen=300)
                for device_id, points in history.items()
            }
            win._status_detail = "模拟数据 · 在线"
            win._set_state("ready", "模拟数据 · 在线 4/4")
            win._update_cards()
            win._update_connection_pill()
            win._update_header()
            win._update_actions()
            app.processEvents()
            win.grab().save(str(ROOT / "artifacts" / name))
            print("saved", name, "coflow gas=", next(
                d.gas for d in win._devices if d.id == "ch4_coflow"
            ))
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(2400, render_all)
    app.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
