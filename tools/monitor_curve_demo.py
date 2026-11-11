"""Render realistic synthetic monitor curves (no hardware access).

These images show how the independent SCCM lanes behave with small process
noise, valve hunting and a slow supply decay.  They are explicitly marked as
synthetic and are not measurements from a real instrument.
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-curve-demo"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.monitor import FlowMonitor, MonitorDevice
from alicat_console.ui.theme import GLASS_STYLE, device_color


SP = {
    "ch4_main": 196.69983,
    "c2h4_500": 65.566609,
    "n2_250": 0.0,
    "ch4_coflow": 164.25654,
}


def signal(t: float, rng: random.Random, scenario: str) -> dict[str, float]:
    ch4 = SP["ch4_main"] + 0.62 * math.sin(2 * math.pi * t / 53.0)
    ch4 += 0.19 * math.sin(2 * math.pi * t / 8.5) + rng.gauss(0, 0.12)
    # Small, brief increase; still inside the 2% band.
    if 150 <= t <= 154:
        ch4 += 1.25

    c2h4 = SP["c2h4_500"] + 0.31 * math.sin(2 * math.pi * t / 47.0)
    c2h4 += 0.12 * math.sin(2 * math.pi * t / 10.5) + rng.gauss(0, 0.07)

    n2 = 0.22 + 0.11 * math.sin(2 * math.pi * t / 37.0) + rng.gauss(0, 0.035)

    coflow = SP["ch4_coflow"] - 6.2 * (t / 300.0)
    coflow += 0.38 * math.sin(2 * math.pi * t / 39.0)
    coflow += 0.10 * math.sin(2 * math.pi * t / 6.8) + rng.gauss(0, 0.13)
    if scenario == "supply":
        # One realistic-ish supply failure: the co-flow channel sags to ~87%.
        if t > 135:
            coflow -= min(20.0, (t - 135) * 0.115)
    return {
        "ch4_main": ch4,
        "c2h4_500": c2h4,
        "n2_250": n2,
        "ch4_coflow": coflow,
    }


def render(scenario: str, title: str, path: Path) -> None:
    rng = random.Random(20261103 if scenario == "wave" else 20261104)
    devices = [
        MonitorDevice("ch4_main", "CH4 主流量", "CH4", "A", "SCCM", device_color(0), 500),
        MonitorDevice("c2h4_500", "C2H4 500", "C2H4", "B", "SCCM", device_color(1), 500),
        MonitorDevice("n2_250", "N2 250", "N2", "C", "SCCM", device_color(2), 250),
        MonitorDevice("ch4_coflow", "co-flow", "CH4", "D", "SCCM", device_color(3), 2000),
    ]

    panel = QFrame()
    panel.setObjectName("glassPanel")
    panel.resize(1240, 260)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(12, 9, 12, 9)
    layout.setSpacing(2)
    head = QHBoxLayout()
    name = QLabel(title)
    name.setStyleSheet("font-size:12px; font-weight:600; color:#344054;")
    hint = QLabel("模拟数据 · 非真实仪表读数   |   每道独立 SCCM 范围")
    hint.setStyleSheet("font-size:10px; color:#98A2B3;")
    head.addWidget(name)
    head.addStretch(1)
    head.addWidget(hint)
    layout.addLayout(head)

    monitor = FlowMonitor()
    monitor.setMinimumHeight(205)
    monitor.setMaximumHeight(215)
    monitor.set_devices(devices)
    monitor.set_tolerance(2.0)
    monitor.begin_condition(
        "模拟工况 #1 · 101.325 kPa · N2 3:1",
        when=0.0,
    )
    layout.addWidget(monitor, 1)

    panel.show()
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("QApplication must exist")
    app.processEvents()

    for t in range(0, 301):
        values = signal(float(t), rng, scenario)
        snaps = [
            SimpleNamespace(
                device_id=device.device_id,
                online=True,
                mass_flow=values[device.device_id],
                setpoint=SP[device.device_id],
            )
            for device in devices
        ]
        monitor.add_snapshots(snaps, now=float(t))
    QTest.qWait(120)
    path.parent.mkdir(parents=True, exist_ok=True)
    panel.grab().save(str(path))
    panel.close()

    print(f"--- {path.name} ---")
    for device in devices:
        avg = monitor._avg(device)
        points = monitor.history[device.device_id]
        actual = points[-1][1] if points else None
        band = monitor._band(device)
        print(
            f"{device.device_id:11s} last={actual:8.3f}  avg={avg:8.3f}  "
            f"band={band[0]:8.2f}..{band[1]:8.2f}  "
            f"lane={monitor._lane_range(device, 0.0, 300.0)}"
        )


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    app.setStyleSheet(GLASS_STYLE)
    out = ROOT / "artifacts"
    render("wave", "实时流量 · 微小波动 / 阀门抖动（模拟）", out / "ui_monitor_realistic.png")
    render("supply", "实时流量 · co-flow 供气衰减（模拟）", out / "ui_monitor_realistic_alarm.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
