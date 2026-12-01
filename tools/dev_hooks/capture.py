"""Development-only capture helpers for the launch hooks.

_flash_probe and _ui_scale_frames were ~117 lines of screenshot tooling inside
alicat_console/app.py; they only run when ALICAT_FLASH_DIR / ALICAT_UI_FRAMES
is set, so they belong with the other development hooks.
"""
from __future__ import annotations

import os
import time


def _flash_probe(*args, **kwargs):
    from tools.cli_diagnostics import _flash_probe as _impl
    return _impl(*args, **kwargs)


def _ui_scale_frames(window, folder) -> None:
    """Diagnostic: widen the device panel step by step and grab each frame.

    Enabled by ALICAT_UI_FRAMES.  Runs inside the packaged exe so the evidence
    comes from the shipped binary, not from the source tree.
    """
    import time as _time
    from pathlib import Path as _Path

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    out = _Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "frames.log"
    log.write_text("", encoding="utf-8")

    def note(text: str) -> None:
        with log.open("a", encoding="utf-8") as fh:
            fh.write(text + chr(10))

    def run() -> None:
        split = window.main_split
        total = split.width()
        board = window.card_board
        for index, width in enumerate(range(420, 1501, 60)):
            split.setSizes([max(200, total - width), width])
            for _ in range(6):
                QApplication.processEvents()
            card = next(iter(board.cards.values()), None)
            if card is None:
                break
            board.grab().save(str(out / f"frame-{index:02d}-{width}.png"), "PNG")
            metrics = card._metrics
            note(f"width={width} card={card.width()} "
                 f"scale={card._applied_scale:.3f} "
                 f"gas={metrics.gas_font:.2f} actual={metrics.actual_font:.2f} "
                 f"meta={metrics.meta_font:.2f}")
        try:
            card = next(iter(board.cards.values()))
            note(f"header settings={card.settings_btn.height()} "
                 f"source={card.source_btn.height()} "
                 f"drag={card.drag_handle.height()}")
        except Exception:
            pass
        try:
            window.setMinimumSize(900, 300)
            window.resize(1500, 380)
            # The panel re-checks its view on a short timer; pumping events
            # without letting time pass never fires it.
            for _ in range(40):
                QApplication.processEvents()
                _time.sleep(0.02)
            note(f"short-window view={window.cfg.ui_view_mode} "
                 f"panel={window.right_panel.width()}x{window.right_panel.height()}")
            window.grab().save(str(out / "short-window.png"), "PNG")
        except Exception as exc:
            note(f"short-window check failed: {exc}")
        try:
            from alicat_console.ui.file_dialog import MacFileDialog

            dialog = MacFileDialog(window, "导出诊断报告", save=True)
            dialog.setNameFilters(["文本文件 (*.txt)"])
            dialog.resize(980, 640)
            dialog.show()
            QTimer.singleShot(300, lambda: (
                dialog.grab().save(str(out / "file-dialog.png"), "PNG"),
                dialog.reject()))
        except Exception:
            pass
        QTimer.singleShot(1200, lambda: QApplication.instance().quit())

    QTimer.singleShot(1800, run)
