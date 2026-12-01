"""Development-only UI debug hooks moved out of the shipped window.

Both helpers are inert unless their switch is set, so a normal launch never
imports anything from here except to run one cheap check.
"""
from __future__ import annotations

import os


def dump_layout(window) -> None:
    """ALICAT_UI_DEBUG_LAYOUT=1 writes the grid's numbers to the log."""
    import os as _os

    from alicat_console.config import app_data_dir

    flag = app_data_dir() / "layout_debug.flag"
    if _os.environ.get("ALICAT_UI_DEBUG_LAYOUT") != "1" and not flag.exists():
        return
    board = getattr(self, "card_board", None)
    if board is None:
        return
    scroll = getattr(self, "card_scroll", None)
    info = {
        "window": (window.width(), window.height()),
        "panel": window._panel_width(),
        "viewport": scroll.viewport().width() if scroll else None,
        "board": (board.width(), board.height()),
        "stack": (window.card_stack.width(), window.card_stack.height()),
        "budget": board._budget_width() if hasattr(board, "_budget_width") else None,
        "cols": board._columns() if hasattr(board, "_columns") else None,
        "grid_cols": board._grid_cols,
        "grips": [(g.x(), g.y(), g.width(), g.height(), g.isVisible())
                  for g in getattr(self, "_grips", [])],
        "card_limits": {c.device.unit_id: (c.minimumWidth(),
                                           c.maximumWidth(),
                                           c.width(), c.height())
                        for c in board.cards.values()},
        "cards": {d.unit_id: (c.x(), c.y(), c.width(), c.height())
                  for d, c in ((card.device, card) for card in board.cards.values())},
    }
    window._append_log("INFO", "布局诊断: " + str(info))
    print("LAYOUT-DUMP", info, flush=True)
    try:
        from alicat_console.config import app_data_dir as _data_dir

        (_data_dir() / "layout_dump.txt").write_text(
            str(info), encoding="utf-8")
        window.grab().save(str(_data_dir() / "layout_grab.png"), "PNG")
    except OSError:
        pass


def maybe_click_scan(window) -> None:
    """ALICAT_CLICK_SCAN_AFTER_SHOW triggers 扫描设备 shortly after the window shows."""
    if not os.environ.get("ALICAT_CLICK_SCAN_AFTER_SHOW"):
        return
    from PySide6.QtCore import QTimer

    QTimer.singleShot(1500, window.action_scan.trigger)
