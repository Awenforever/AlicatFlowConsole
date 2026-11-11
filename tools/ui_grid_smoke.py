"""Offscreen grid-view smoke: two columns, half gauges, full-scale bars."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-grid-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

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
    cfg = load_config()
    cfg.ui_view_mode = "grid"
    cfg.ui_gauge_tolerance_pct = 2.0
    win = MainWindow(cfg, demo=True, excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    win._set_view_mode("grid", adjust_width=True)
    result = {}

    def do_next() -> None:
        win.next_condition()

    def capture() -> None:
        result["mode"] = win.card_board.mode
        result["cards"] = len(win.cards)
        result["sizes"] = [(c.width(), c.height()) for c in win.cards.values()]
        result["gauges"] = [
            (round(c.gauge.af, 3), round(c.gauge.sf, 3), c.gauge.color)
            for c in win.cards.values() if c.gauge is not None
        ]
        win.grab().save(str(ROOT / "artifacts" / "ui_grid.png"))
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, do_next)
    QTimer.singleShot(2300, capture)
    app.exec()
    print("GRID", result)
    return 0 if (
        result.get("mode") == "grid"
        and result.get("cards") == 4
        and all(w >= 150 and h >= 160 for w, h in result.get("sizes", []))
        and len({h for _, h in result.get("sizes", [])}) == 1
        and [c for _, _, c in result.get("gauges", [])]
        == ["#2F6FED", "#149A6A", "#E58A2B", "#8B5CF6"]
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
