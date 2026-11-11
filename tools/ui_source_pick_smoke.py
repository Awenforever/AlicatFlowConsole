"""Card icon -> click any table header to choose that device's source."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-source-pick-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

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
        card.source_btn.activated.emit()
        result["pick"] = win._source_pick_device_id
        result["spotlight"] = bool(
            hasattr(win, "_spotlight") and win._spotlight.isVisible()
        )
        result["letters"] = list(win._header_source_letters)
        win.grab().save(str(ROOT / "artifacts" / "ui_source_pick.png"))
        QApplication.processEvents()
        header = win.table.horizontalHeader()
        try:
            index = win._header_source_letters.index("I")
            if header.sectionViewportPosition(index) + header.sectionSize(index) // 2 > header.viewport().width():
                index = -1
        except ValueError:
            index = -1
        if index < 0:
            # Fall back to a section that is fully inside the viewport.
            visible = [
                i for i, letter in enumerate(win._header_source_letters)
                if letter and 0 <= header.sectionViewportPosition(i)
                and header.sectionViewportPosition(i) + header.sectionSize(i)
                <= header.viewport().width()
            ]
            if not visible:
                result["mapping"] = None
                return
            index = visible[len(visible) // 2]
        # A column belongs to one device only, so pick a free one: clicking a
        # column that another device already owns is refused by design.
        owned = {
            m.column for m in win.cfg.excel.mappings
            if m.enabled and m.device_id != "ch4_main"
        }
        free = [
            i for i, letter in enumerate(win._header_source_letters)
            if letter and letter not in owned
            and 0 <= header.sectionViewportPosition(i)
            and header.sectionViewportPosition(i) + header.sectionSize(i)
            <= header.viewport().width()
        ]
        if free:
            index = free[0]
        result["clicked_letter"] = win._header_source_letters[index]
        # Scroll the target column into view first: the click has to land on
        # the real header section, not outside the viewport.
        x = header.sectionViewportPosition(index) + header.sectionSize(index) // 2
        for _ in range(8):
            if 0 <= x <= header.viewport().width() and header.logicalIndexAt(x) == index:
                break
            bar = win.table.horizontalScrollBar()
            bar.setValue(bar.value() + (x - header.viewport().width() // 2))
            QApplication.processEvents()
            x = header.sectionViewportPosition(index) + header.sectionSize(index) // 2
        if header.logicalIndexAt(x) != index:
            result["mapping"] = "column-not-visible"
            return
        # Qt routes synthetic clicks to whichever widget holds the mouse grab
        # (the pick spotlight), so the smoke drives the header's own signal;
        # hit-testing itself belongs to Qt and is covered by real use.
        header.sectionClicked.emit(index)
        QApplication.processEvents()
        result["expect_column"] = win._header_source_letters[index]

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
        and result.get("mapping") == result.get("clicked_letter")
        and result.get("mapping") is not None
        and result.get("letters", [])[-1] is None
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
