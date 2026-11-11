"""Offscreen check: card count follows devices and drag order is persisted."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-dynamic-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    cfg = load_config()
    cfg.ui_view_mode = "list"
    cfg.devices = cfg.devices[:2]
    cfg.excel.mappings = cfg.excel.mappings[:2]
    cfg.ui_card_order = [d.id for d in cfg.devices]
    win = MainWindow(cfg, excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    app.processEvents()
    board = win.card_board
    assert len(board.cards) == 2, len(board.cards)
    heights = {c.height() for c in board.cards.values()}
    assert len(heights) == 1, heights
    assert heights.pop() >= 104, "list card must fit its own layout"
    first, second = list(board.cards.values())
    board._drop_at(first.device.id, 0, second.geometry().center().y() + 4)
    app.processEvents()
    result = {
        "cards": len(board.cards),
        "table_columns": win.table.columnCount(),
        "order": list(board._order),
        "saved_order": list(win.cfg.ui_card_order),
        "heights": [c.height() for c in board.cards.values()],
    }
    win.grab().save(str(ROOT / "artifacts" / "ui_dynamic_drag.png"))
    win.stop_worker()
    win.session.close()
    print("DYNAMIC", result)
    ok = (result["cards"] == 2 and result["order"][0] == "c2h4_500"
          and result["saved_order"] == result["order"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
