"""Offscreen check of the empty-bottle / supply warning card."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime"))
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

    def decay() -> None:
        if not win.worker:
            QTimer.singleShot(500, decay)
            return
        win.worker.engine.bus.devices["ch4_main"].supply_factor = 0.45

    def capture() -> None:
        warning = win._supply_warnings.get("ch4_main")
        result["warning"] = warning.text if warning else None
        result["severity"] = warning.severity if warning else None
        result["card_warning_visible"] = "流量异常" in win.cards["ch4_main"].state.toolTip()
        result["card_height"] = win.cards["ch4_main"].height()
        result["log"] = win.log_view.toPlainText()[-400:]
        win.grab().save(str(ROOT / "artifacts" / "ui_supply_warning.png"))

    def finish() -> None:
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1400, win.next_condition)
    QTimer.singleShot(3000, decay)
    QTimer.singleShot(12500, capture)
    QTimer.singleShot(13300, finish)
    app.exec()
    print("SUPPLY", result)
    return 0 if (
        result.get("warning")
        and result.get("card_warning_visible")
        and result.get("card_height") == 122
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
