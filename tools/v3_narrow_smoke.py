"""Check the v0.3 shell at the minimum supported window size."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-v3-narrow"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.resize(1120, 700)
    win.show()
    out = {}

    def capture() -> None:
        # At 1120px the default panel is narrow enough to auto-grid.  Snap to
        # the list layout first so both responsive states are captured.
        win._set_view_mode("list", adjust_width=True)
        QTest.qWait(120)
        out["size"] = (win.width(), win.height())
        out["split"] = win.main_split.sizes()
        out["table"] = (win.table.width(), win.table.height())
        out["cards"] = [(c.width(), c.height()) for c in win.cards.values()]
        out["buttons"] = [(b.width(), b.text()) for b in
                          (win.previous_btn, win.next_btn, win.apply_btn, win.shut_btn)]
        win.grab().save(str(ROOT / "artifacts" / "v3_narrow_list.png"))
        win._set_view_mode("grid", adjust_width=True)
        QTest.qWait(250)
        out["grid_cards"] = [(c.width(), c.height()) for c in win.cards.values()]
        out["grid_cols"] = win.card_board._columns()
        win.grab().save(str(ROOT / "artifacts" / "v3_narrow_grid.png"))
        print("NARROW", out, flush=True)
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1600, capture)
    app.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
