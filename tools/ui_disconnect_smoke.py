"""No manual connect/disconnect button; losing the worker leaves gray dots."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-disconnect-smoke"))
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

    def stop() -> None:
        result["before_connected"] = win.connected
        result["has_connect_button"] = hasattr(win, "connect_btn")
        win.stop_worker()

    def capture() -> None:
        result["connected"] = win.connected
        result["pill"] = win.conn_pill.text()
        result["states"] = [c.state.toolTip() for c in win.cards.values()]
        result["snapshots"] = len(win._last_snapshots)
        result["apply_enabled"] = win.apply_btn.isEnabled()
        result["cards_visible"] = win.card_scroll.isVisible()
        win.grab().save(str(ROOT / "artifacts" / "ui_disconnect.png"))
        win.session.close()
        app.quit()

    def wait_ready(tries: int = 90) -> None:
        if win.connected and len(win._last_snapshots) >= 4:
            stop()
            QTimer.singleShot(400, capture)
            return
        if tries <= 0:
            stop()
            QTimer.singleShot(400, capture)
            return
        QTimer.singleShot(100, lambda: wait_ready(tries - 1))

    QTimer.singleShot(300, wait_ready)
    app.exec()
    print("NO_BUTTON", result)
    return 0 if (
        result.get("before_connected") is True
        and result.get("has_connect_button") is False
        and result.get("connected") is False
        and result.get("pill") == "●"
        and result.get("snapshots") == 0
        and result.get("cards_visible") is True
        and all("离线" in s for s in result.get("states", []))
        and result.get("apply_enabled") is False
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
