"""Headless Qt smoke test and screenshot for CI/local verification."""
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
    cfg = load_config()
    win = MainWindow(cfg, demo=True, excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)

    result = {"rows": 0, "applied": None, "state": "", "log": ""}

    def do_next() -> None:
        if not win.connected or not win.conditions:
            QTimer.singleShot(200, do_next)
            return
        result["rows"] = len(win.conditions)
        win.next_condition()

    def capture() -> None:
        result["applied"] = win.applied_index
        result["state"] = win.state
        win.grab().save(str(artifacts / "ui_demo.png"))
        result["log"] = win.log_view.toPlainText()[-3000:]

    def do_shut() -> None:
        win.shut_all()

    def finish() -> None:
        result["final_state"] = win.state
        result["final_applied"] = win.applied_index
        result["log"] = win.log_view.toPlainText()[-3000:]
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, do_next)
    QTimer.singleShot(2200, capture)
    QTimer.singleShot(3000, do_shut)
    QTimer.singleShot(3800, finish)
    app.exec()
    print("SMOKE", result)
    ok = (result.get("rows") == 318 and result.get("applied") == 0
          and result.get("final_state") in ("shut", "ready"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
