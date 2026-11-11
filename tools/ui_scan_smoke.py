"""Scan-before-connect workflow: placeholder -> discovery -> connected cards."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-scan-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.discovery import scan_ports
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    win = MainWindow(load_config(), demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    result = {}

    def scan() -> None:
        win.stop_worker()
        win._identity_known = False
        win._update_identity_ui()
        win._update_actions()
        result["scan_enabled"] = win.action_scan.isEnabled()
        result["settings_before"] = win.action_settings.isEnabled()
        result["placeholder"] = win.device_placeholder.isVisible()
        report = scan_ports(load_config(), demo=True)
        result["discovered"] = len(report.devices)
        result["gases"] = [d.gas for d in report.devices]
        win._apply_discovered_devices(report.devices)

    started = {"at": 0.0}

    def wait_connected() -> None:
        # Scanning rewrites the device table and re-reads the workbook, so
        # poll for the end state instead of assuming a fixed delay.
        import time as _time
        if not started["at"]:
            started["at"] = _time.monotonic()
        if win.connected:
            # Connected flips before the busy state clears; sample the UI one
            # beat later so the action states are settled.
            QTimer.singleShot(300, finish)
            return
        if _time.monotonic() - started["at"] > 12.0:
            finish()
            return
        QTimer.singleShot(100, wait_connected)

    def finish() -> None:
        result["connected"] = win.connected
        result["settings_after"] = win.action_settings.isEnabled()
        result["cards"] = len(win.cards)
        result["online"] = sum(1 for s in win._last_snapshots.values() if s.online)
        win.grab().save(str(ROOT / "artifacts" / "ui_scan_connected.png"))
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, scan)
    QTimer.singleShot(1400, wait_connected)
    app.exec()
    print("SCAN_FLOW", result)
    ok = (
        result.get("scan_enabled") is True
        and result.get("settings_before") is False
        and result.get("placeholder") is True
        and result.get("discovered") == 4
        and result.get("connected") is True
        and result.get("settings_after") is True
        and result.get("cards") == 4
        and result.get("online") == 4
        and "Air" in result.get("gases", [])
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
