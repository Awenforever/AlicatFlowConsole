"""Live monitor smoke: four histories, bands, averages, axis handles."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-monitor-smoke"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    result = {}

    def do_next() -> None:
        win.next_condition()

    def capture() -> None:
        mon = win.monitor
        result["devices"] = len(mon.devices)
        result["histories"] = [len(mon.history.get(d.device_id, ())) for d in mon.devices]
        result["condition_started"] = mon.condition_start is not None
        result["span"] = mon.x_span
        result["bands"] = [mon._band(d) for d in mon.devices]
        result["plot"] = [round(mon._plot.width()), round(mon._plot.height())]
        win.grab().save(str(ROOT / "artifacts" / "ui_monitor.png"))
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, do_next)
    QTimer.singleShot(3200, capture)
    app.exec()
    print("MONITOR", result)
    return 0 if (
        result.get("devices") == 4
        and all(n >= 2 for n in result.get("histories", []))
        and result.get("condition_started")
        and result.get("span") == 300.0
        and result.get("plot") and result["plot"][0] > 500
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
