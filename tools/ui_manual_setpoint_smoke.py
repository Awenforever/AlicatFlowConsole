"""Editable card setpoint: focus, Enter/check, precision rounding, focus cue."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-manual-setpoint-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.theme import card_style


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
        print("SKIP", "ui_manual_setpoint_smoke", "no active window in this platform session", flush=True)
        os._exit(0)
    result = {}

    def begin() -> None:
        card = win.cards["ch4_main"]
        editor = card.setpoint_box
        editor.input.setFocus()
        app.processEvents()
        result["focus"] = editor.input.hasFocus()
        # The edit ring is an overlay now, so no stylesheet is re-applied.
        result["card_border"] = bool(card._editing and card._border._editing)
        result["stylesheet_untouched"] = card.styleSheet() == card_style(card._accent)
        result["status"] = win.state_label.text()
        result["shortcuts_disabled"] = not any(
            s.isEnabled() for s in win._navigation_shortcuts
        )
        result["check_icon"] = not editor.check.icon().isNull()
        win.grab().save(str(ROOT / "artifacts" / "ui_manual_setpoint_focus.png"))
        editor.input.setText("123.456789")
        QTest.keyClick(editor.input, Qt.Key_Return)
        app.processEvents()

    def finish() -> None:
        card = win.cards["ch4_main"]
        snap = win._last_snapshots.get("ch4_main")
        result["setpoint"] = snap.setpoint if snap else None
        result["editor"] = card.setpoint_box.input.text()
        result["height"] = card.height()
        result["focus_after"] = card.setpoint_box.input.hasFocus()
        result["shortcuts_restored"] = all(
            s.isEnabled() for s in win._navigation_shortcuts
        )
        win.grab().save(str(ROOT / "artifacts" / "ui_manual_setpoint.png"))
        print("MANUAL_SETPOINT", result, flush=True)
        ok = (
            result.get("focus") is True
            and result.get("card_border") is True
            and result.get("stylesheet_untouched") is True
            and "手动设定" in result.get("status", "")
            and result.get("shortcuts_disabled") is True
            and result.get("check_icon") is True
            and result.get("setpoint") == 123.4568
            and abs(float(result.get("editor") or 0) - 123.4568) < 0.001
            and result.get("height", 0) >= 104
            and result.get("focus_after") is False
            and result.get("shortcuts_restored") is True
        )
        win.stop_worker()
        win.session.close()
        app.quit()
        raise SystemExit(0 if ok else 1)

    def attempt_begin(tries: int = 90) -> None:
        ready = (
            win.connected and len(win._last_snapshots) >= 4
            and win.state not in ("connecting", "applying", "shutting", "scanning")
        )
        if not ready and tries > 0:
            QTimer.singleShot(150, lambda: attempt_begin(tries - 1))
            return
        begin()
        QTimer.singleShot(1400, finish)

    QTimer.singleShot(1200, attempt_begin)
    app.exec()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
