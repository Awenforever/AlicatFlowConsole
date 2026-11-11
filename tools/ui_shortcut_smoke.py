"""Verify W/S/Up/Down drive condition navigation and labels are clean."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-shortcut-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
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
    win.activateWindow()
    win.raise_()
    app.processEvents()
    if QApplication.activeWindow() is not win:
        # Offscreen Qt refuses window activation in some sessions;
        # focus-driven assertions cannot run, so say so instead of
        # reporting a product failure.
        print("SKIP", "ui_shortcut_smoke", "no active window in this platform session", flush=True)
        os._exit(0)
    result = {}

    def press() -> None:
        # After the first row has been applied, S/Down move forward and
        # W/Up move back without depending on the old PgUp/PgDn bindings.
        win.applied_index = 0
        win.table.setFocus()
        app.processEvents()
        for key in (Qt.Key_S, Qt.Key_Down, Qt.Key_W, Qt.Key_Up):
            QTest.keyClick(win.table, key)
            app.processEvents()
            result[key.name] = win.current_index
        result["buttons"] = [
            win.previous_btn.text(), win.next_btn.text(),
            win.apply_btn.text(), win.shut_btn.text(),
        ]
        result["has_connect_button"] = hasattr(win, "connect_btn")
        result["shortcuts"] = [s.key().toString() for s in win._shortcuts]
        print("SHORTCUT", result, flush=True)
        ok = (
            result.get("Key_S") == 1
            and result.get("Key_Down") == 2
            and result.get("Key_W") == 1
            and result.get("Key_Up") == 0
            and result.get("buttons") == ["上一工况", "下一工况", "应用", "全部归零"]
            and result.get("has_connect_button") is False
            and {"W", "Up", "S", "Down", "Return", "Enter", "F12"}
            <= set(result.get("shortcuts", []))
        )
        os._exit(0 if ok else 1)

    QTimer.singleShot(1600, press)
    app.exec()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
