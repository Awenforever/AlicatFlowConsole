"""One isolated sample: construct a MainWindow, show it, report times, exit.

Run in a fresh process per sample (tools/bench_startup.py does that) so
Qt's global state cannot contaminate later numbers.
"""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from alicat_console.config import load_config
    app = QApplication([])
    from alicat_console.ui.main_window import MainWindow
    cfg = load_config(None)
    t0 = time.perf_counter()
    w = MainWindow(cfg, demo=True)
    ctor = (time.perf_counter() - t0) * 1000.0
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    t1 = time.perf_counter()
    w.show()
    app.processEvents()
    show = (time.perf_counter() - t1) * 1000.0
    print(json.dumps({"ctor_ms": round(ctor, 2), "show_ms": round(show, 2)}))
    w._force_close = True
    w.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
