"""Offscreen check for automatic/manual reconnect in demo mode."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-reconnect-smoke"))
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

    def drop_one() -> None:
        eng = win.worker.engine
        eng.bus.devices["n2_250"].online = False

    def check_retry() -> None:
        snap = win._last_snapshots.get("n2_250")
        result["offline"] = bool(snap and not snap.online)
        result["retry_count"] = getattr(snap, "retry_count", 0)
        result["card_state"] = win.cards["n2_250"].state.toolTip()
        eng = win.worker.engine
        eng.bus.devices["n2_250"].online = True
        eng._retry_state["n2_250"]["next"] = 0
        # Do not call a manual reconnect: the worker's normal poll must recover.

    def finish() -> None:
        snaps = win._last_snapshots
        result["online_after"] = sum(1 for s in snaps.values() if s.online)
        result["conn_pill"] = win.conn_pill.text()
        win.grab().save(str(ROOT / "artifacts" / "ui_reconnect.png"))
        win.stop_worker()
        win.session.close()
        app.quit()

    def wait_ready(tries: int = 90) -> None:
        if win.connected and len(win._last_snapshots) >= 4:
            drop_one()
            QTimer.singleShot(1400, check_retry)
            QTimer.singleShot(3000, finish)
            return
        if tries <= 0:
            finish()
            return
        QTimer.singleShot(100, lambda: wait_ready(tries - 1))

    QTimer.singleShot(300, wait_ready)
    app.exec()
    print("RECONNECT", result)
    ok = (result.get("offline") and result.get("retry_count", 0) >= 1
          and result.get("online_after") == 4)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
