"""Card icon -> click any table header to choose that device's source."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-source-pick-smoke"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication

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

    def begin() -> None:
        if win.workbook is None or not win.conditions or win.table.columnCount() == 0:
            QTimer.singleShot(200, begin)
            return
        card = win.cards["ch4_main"]
        card.source_btn.click()
        result["pick"] = win._source_pick_device_id
        result["spotlight"] = bool(
            hasattr(win, "_spotlight") and win._spotlight.isVisible()
        )
        result["letters"] = list(win._header_source_letters)
        win.grab().save(str(ROOT / "artifacts" / "ui_source_pick.png"))
        QApplication.processEvents()
        try:
            index = win._header_source_letters.index("I")
        except ValueError:
            result["mapping"] = None
            return
        header = win.table.horizontalHeader()
        # Scroll the target column into view first: the click has to land on
        # the real header section, not outside the viewport.
        win.table.scrollTo(
            win.table.model().index(0, index),
            QAbstractItemView.PositionAtCenter,
        )
        QApplication.processEvents()
        x = header.sectionViewportPosition(index) + header.sectionSize(index) // 2
        if x < 0 or x > header.viewport().width():
            result["mapping"] = "column-not-visible"
            return
        QTest.mouseClick(
            header.viewport(), Qt.LeftButton,
            pos=QPoint(x, header.height() // 2),
        )

    def finish() -> None:
        result["pick_after"] = win._source_pick_device_id
        result["mapping"] = next(
            (m.column for m in win.cfg.excel.mappings if m.device_id == "ch4_main"),
            None,
        )
        win.stop_worker()
        win.session.close()
        app.quit()

    QTimer.singleShot(1200, begin)
    QTimer.singleShot(2400, finish)
    app.exec()
    print("SOURCE_PICK", result)
    return 0 if (
        result.get("pick") == "ch4_main"
        and result.get("spotlight") is True
        and result.get("pick_after") is None
        and result.get("mapping") == "I"
        and "I" in result.get("letters", [])
        and result.get("letters", [])[-1] is None
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
