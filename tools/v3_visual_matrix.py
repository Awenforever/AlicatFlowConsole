"""Deterministic v0.3 UI screenshots: list/grid, normal/alert/offline."""
from __future__ import annotations

import math
import os
import random
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-v3-visual"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.supply import SupplyWarning
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.trend import TrendPoint


TARGETS = {
    "ch4_main": 196.700,
    "c2h4_500": 65.567,
    "n2_250": 0.0,
    "ch4_coflow": 164.257,
}


def make_snapshots(win, mode: str):
    rng = random.Random(20261105)
    now = time.monotonic()
    snaps = {}
    histories = {}
    warnings = {}
    for device in win._devices:
        target = TARGETS.get(device.id, 50.0)
        points = []
        for i in range(61):
            t = now - 60 + i
            setpoint = 0.0 if i < 6 else target
            if setpoint <= 0:
                actual = 0.0
            else:
                drift = (0.35 if mode == "alert" and device.id == "n2_250" else 1.0)
                actual = setpoint * drift + math.sin(i / 5.0) * max(0.0005, target * 0.0015)
                actual += rng.gauss(0, max(0.0002, target * 0.0002))
            points.append(TrendPoint(t, actual, setpoint, 24.0 + math.sin(i / 9) * 0.1, True))
        if mode == "offline" and device.id in ("ch4_coflow", "n2_250"):
            # Show both connection sub-states in the showcase: Air is
            # reconnecting (blue), N2 is fully offline (grey).
            retry = 2 if device.id == "ch4_coflow" else 0
            snaps[device.id] = DeviceSnapshot(
                device_id=device.id, unit_id=device.unit_id, online=False,
                setpoint=None, mass_flow=None, volumetric_flow=None,
                pressure=None, temperature=None, gas=device.gas,
                error="模拟：未收到心跳", retry_count=retry,
                next_retry_s=3 if retry else None,
            )
            points = [TrendPoint(now - 60 + i, None, None, None, False) for i in range(61)]
        else:
            last = points[-1]
            # Alert showcase: one channel has a genuine warning and one has a
            # gas/identity mismatch, so both amber and red states are visible.
            readback_gas = "N2" if (mode == "alert" and device.id == "c2h4_500") else device.gas
            snaps[device.id] = DeviceSnapshot(
                device_id=device.id, unit_id=device.unit_id, online=True,
                setpoint=last.setpoint, mass_flow=last.actual,
                volumetric_flow=last.actual, pressure=101.3,
                temperature=last.temperature, gas=readback_gas,
                latency_ms=38.0, firmware="10v05",
                control_variable="mass_flow", unit_label=device.unit,
            )
            if mode == "alert" and device.id == "n2_250":
                warnings[device.id] = SupplyWarning(
                    "warning", "实际仅 35% 设定值；检查气瓶/供气压力"
                )
        histories[device.id] = deque(points, maxlen=3600)
    return snaps, histories, warnings


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    result = {}

    def render() -> None:
        if not win.connected:
            QTimer.singleShot(250, render)
            return
        win.worker.blockSignals(True)
        win._accept_worker_signals = False
        for mode in ("normal", "alert", "offline"):
            snaps, history, warnings = make_snapshots(win, mode)
            win.applied_index = 0
            win.applied_history = {0}
            win._status_detail = "最近应用 #1 · 47 ms · 首尾差 31 ms"
            for view in ("list", "grid"):
                # Manual view selection snaps the device panel to the
                # appropriate width, exactly like the UI toggle.
                win._set_view_mode(view, adjust_width=True)
                win._last_snapshots = snaps
                win._trend_history = history
                win._supply_warnings = dict(warnings)
                win._update_cards()
                win._update_connection_pill()
                win._update_header()
                win._refresh_row_states()
                win._update_actions()
                QTest.qWait(180)
                path = ROOT / "artifacts" / f"v3_{view}_{mode}.png"
                win.grab().save(str(path))
                result[f"{view}_{mode}"] = str(path)
        print("V3_VISUAL", result, flush=True)
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1800, render)
    app.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
