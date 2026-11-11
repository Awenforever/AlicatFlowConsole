"""v0.3 UI behavior checks: filters, status pills, logs and no-write actions."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-v3-behavior"))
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

    def run() -> None:
        if not win.connected:
            QTimer.singleShot(200, run)
            return
        calls = []
        for name in ("apply", "shut", "manual_setpoint"):
            setattr(win.worker, name,
                    lambda *a, _n=name, **k: calls.append(_n))
        win._on_view_toggle()
        win._apply_device_filters()
        result["switch_calls"] = list(calls)
        win.device_search.setText("N2")
        win._apply_device_filters()
        result["search_visible"] = sum(
            1 for card in win.cards.values() if card.isVisible()
        )
        win.device_search.clear()
        win.status_filter.setCurrentText("离线")
        win._apply_device_filters()
        result["offline_visible"] = sum(
            1 for card in win.cards.values() if card.isVisible()
        )
        win.status_filter.setCurrentText("全部状态")
        win.role_filter.setCurrentText("燃料")
        win._apply_device_filters()
        result["fuel_visible"] = sum(
            1 for card in win.cards.values() if card.isVisible()
        )
        win.role_filter.setCurrentText("全部角色")
        win._apply_device_filters()

        win._executing_index = 0
        win.applied_index = None
        win.applied_history.clear()
        win._refresh_row_states()
        delegate = win.table.itemDelegate()
        result["executing_label"] = delegate.statuses[0].label
        win._executing_index = None
        win.applied_index = 0
        win.applied_history.add(0)
        win._refresh_row_states()
        result["applied_label"] = delegate.statuses[0].label

        win.log_panel.set_filter("WARN")
        result["warn_log"] = win.log_panel.count_text()
        win.log_panel.set_filter("ALL")
        result["log_plain"] = win.log_panel.toPlainText()[-200:]
        result["view_mode"] = win.cfg.ui_view_mode
        result["filter_calls"] = list(calls)
        win.grab().save(str(ROOT / "artifacts" / "v3_behavior.png"))
        print("V3_BEHAVIOR", result, flush=True)
        ok = (
            result["switch_calls"] == []
            and result["search_visible"] == 1
            and result["offline_visible"] == 0
            and result["fuel_visible"] == 2
            and result["executing_label"] == "执行中"
            and result["applied_label"] == "已应用"
            and "INFO" in result["log_plain"]
            and result["filter_calls"] == []
        )
        win.stop_worker()
        win.session.close()
        app.quit()
        raise SystemExit(0 if ok else 1)

    QTimer.singleShot(1600, run)
    app.exec()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
