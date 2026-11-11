"""Headless Qt smoke test and screenshot for CI/local verification."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-ui-smoke"))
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
    cfg = load_config()
    win = MainWindow(cfg, demo=True, excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)

    result = {"rows": 0, "applied": None, "state": "", "log": ""}

    def do_next(tries: int = 90) -> None:
        ready = (
            win.connected and bool(win.conditions)
            and win.state not in ("connecting", "scanning")
        )
        if not ready and tries > 0:
            QTimer.singleShot(150, lambda: do_next(tries - 1))
            return
        result["rows"] = len(win.conditions)
        win.next_condition()
        wait_applied()

    def wait_applied(tries: int = 90) -> None:
        if win.applied_index is None and tries > 0:
            QTimer.singleShot(120, lambda: wait_applied(tries - 1))
            return
        capture()
        shut_and_wait()

    def capture() -> None:
        result["applied"] = win.applied_index
        result["state"] = win.state
        win.grab().save(str(artifacts / "ui_demo.png"))
        result["log"] = win.log_view.toPlainText()[-3000:]

    def shut_and_wait(tries: int = 90) -> None:
        if tries == 90:
            win.shut_all()
        if win.state not in ("shut", "ready") and tries > 0:
            QTimer.singleShot(120, lambda: shut_and_wait(tries - 1))
            return
        finish()

    def finish() -> None:
        result["final_state"] = win.state
        result["final_applied"] = win.applied_index
        result["log"] = win.log_view.toPlainText()[-3000:]
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(300, do_next)
    app.exec()
    print("SMOKE", result)
    ok = (result.get("rows") == 318 and result.get("applied") == 0
          and result.get("final_state") in ("shut", "ready"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
