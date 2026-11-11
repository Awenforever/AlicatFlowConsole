"""Responsive device-panel split: auto list/grid and manual snap widths."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-responsive-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow


def main() -> int:
    app = QApplication([])
    cfg = load_config()
    cfg.ui_view_mode = "list"
    win = MainWindow(cfg, demo=True, excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    out = {}

    def run() -> None:
        # Start in list, then drag the panel narrow enough to auto-grid.
        win._set_view_mode("list", adjust_width=False)
        total = win.main_split.width()
        win.main_split.setSizes([max(0, total - 500), 500])
        # Same signal QSplitter emits when the user releases the handle.
        win.main_split.splitterMoved.emit(total - 500, 1)
        QTest.qWait(320)
        out["narrow_mode"] = win.cfg.ui_view_mode
        out["narrow_width"] = win.right_panel.width()
        out["narrow_cards"] = [(c.width(), c.height()) for c in win.cards.values()]
        out["narrow_columns"] = [
            win.table.columnWidth(i) for i in range(win.table.columnCount())
        ]

        # Widen again: auto-list.
        win.main_split.setSizes([max(0, total - 660), 660])
        win.main_split.splitterMoved.emit(total - 660, 1)
        QTest.qWait(320)
        out["wide_mode"] = win.cfg.ui_view_mode
        out["wide_width"] = win.right_panel.width()
        out["wide_columns"] = [
            win.table.columnWidth(i) for i in range(win.table.columnCount())
        ]

        # Manual icon clicks must snap to suitable widths.
        win._on_view_toggle()
        QTest.qWait(220)
        out["manual_grid_mode"] = win.cfg.ui_view_mode
        out["manual_grid_width"] = win.right_panel.width()
        win._on_view_toggle()
        QTest.qWait(220)
        out["manual_list_mode"] = win.cfg.ui_view_mode
        out["manual_list_width"] = win.right_panel.width()

        print("RESPONSIVE", out, flush=True)
        ok = (
            out.get("narrow_mode") == "grid"
            and out.get("narrow_width", 9999) <= 520
            and out.get("wide_mode") == "list"
            and out.get("wide_width", 0) >= 610
            and out.get("manual_grid_mode") == "grid"
            and out.get("manual_grid_width", 9999) <= 520
            and out.get("manual_list_mode") == "list"
            and out.get("manual_list_width", 0) >= 610
        )
        win.stop_worker()
        win.session.close()
        app.quit()
        raise SystemExit(0 if ok else 1)

    QTimer.singleShot(1800, run)
    app.exec()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
