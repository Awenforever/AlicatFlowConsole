"""Offscreen check for read-only UI: navigate, never write."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-readonly-smoke"))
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
    win = MainWindow(cfg, demo=True, read_only=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    result = {}

    def navigate() -> None:
        win.next_condition()

    def capture() -> None:
        result.update({
            "read_only": win.read_only,
            "applied": win.applied_index,
            "current": win.current_index,
            "apply_enabled": win.apply_btn.isEnabled(),
            "shut_enabled": win.shut_btn.isEnabled(),
            "safety": win.safety_pill.text(),
        })
        win.grab().save(str(ROOT / "artifacts" / "ui_readonly.png"))

    def finish() -> None:
        result["device_setpoints"] = {
            k: v.setpoint for k, v in (win._last_snapshots or {}).items()
        }
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, navigate)
    QTimer.singleShot(2000, capture)
    QTimer.singleShot(2600, finish)
    app.exec()
    print("READONLY", result)
    ok = (result.get("read_only") and result.get("applied") is None
          and result.get("current") == 1
          and not result.get("apply_enabled")
          and not result.get("shut_enabled")
          and "只读" in result.get("safety", ""))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
