"""Code-size and UI latency baseline for the refactor goal.

Read-only: constructs windows in demo mode, never writes configuration.
Run: python tools/bench_ui.py --json runtime/refactor-baseline.json
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _measure(fn, repeat=3):
    values = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        values.append((time.perf_counter() - t0) * 1000.0)
    return {"median_ms": round(statistics.median(values), 2),
            "min_ms": round(min(values), 2),
            "max_ms": round(max(values), 2)}


def main() -> int:
    from PySide6.QtWidgets import QApplication
    from alicat_console.config import load_config
    from alicat_console.ui.main_window import MainWindow

    app = QApplication([])
    cfg = load_config(None)

    state = {}
    def ctor():
        w = MainWindow(cfg, demo=True)
        state["window"] = w
    ctor_time = _measure(ctor, 1)
    window = state["window"]
    from PySide6.QtCore import Qt
    window.setAttribute(Qt.WA_DontShowOnScreen, True)
    window.show()
    app.processEvents()
    window.hide()
    window.setAttribute(Qt.WA_DontShowOnScreen, False)
    show_time = _measure(lambda: (window.show(), app.processEvents()), 1)

    # Prewarm once, then measure the path the operator actually takes.
    window._prebuild_settings_dialog(force=True)
    window._prebuild_device_dialog(force=True)

    def settings_show():
        d = window._prebuilt_settings
        d.show()
        app.processEvents()
        d.hide()
        app.processEvents()
    settings = _measure(settings_show, 3)

    def device_show():
        d = window._prebuilt_device
        d.show()
        app.processEvents()
        d.hide()
        app.processEvents()
    device = _measure(device_show, 3)

    def switch():
        if window.conditions:
            window.select_index((window.current_index + 1) % len(window.conditions))
            app.processEvents()
    switch_time = _measure(switch, 5)

    window.close()
    app.processEvents()
    print(json.dumps({
        "main_window_ctor": ctor_time,
        "main_window_show": show_time,
        "settings_show": settings,
        "device_show": device,
        "condition_switch": switch_time,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
