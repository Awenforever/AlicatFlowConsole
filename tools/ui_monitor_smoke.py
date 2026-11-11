"""Per-card trend smoke: histories accumulate and charts get fed."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-monitor-smoke"))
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
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    result = {}

    def do_next() -> None:
        if not win.connected or not win.conditions:
            QTimer.singleShot(150, do_next)
            return
        win.next_condition()

    def capture() -> None:
        histories = {d.id: len(win._trend_history.get(d.id, ()))
                     for d in win._devices}
        cards = list(win.cards.values())
        result["devices"] = len(win._devices)
        result["histories"] = histories
        result["cards"] = len(cards)
        result["charts"] = sum(1 for c in cards if getattr(c, "trend", None))
        result["applied"] = win.applied_index
        result["hold"] = win.status_strip.hold_label.text()
        win.grab().save(str(ROOT / "artifacts" / "ui_monitor.png"))
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, do_next)
    QTimer.singleShot(4200, capture)
    app.exec()
    print("MONITOR", result)
    return 0 if (
        result.get("devices") == 4
        and all(n >= 2 for n in result.get("histories", {}).values())
        and result.get("cards") == 4
        and result.get("charts") == 4
        and result.get("applied") == 0
        and result.get("hold", "").startswith("当前工况")
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
