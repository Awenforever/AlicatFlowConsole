"""Settings mapping table must not clip source-column selectors."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-settings-smoke"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QTabWidget

from alicat_console.config import load_config
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.fonts import install_chinese_font


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    cfg = load_config()
    columns = [(m.column, m.header or m.column) for m in cfg.excel.mappings]
    dialog = SettingsDialog(cfg, columns)
    dialog.show()
    tabs = dialog.findChild(QTabWidget)
    tabs.setCurrentIndex(2)
    app.processEvents()
    table = dialog.mapping_table
    widths = [table.columnWidth(i) for i in range(table.columnCount())]
    combos = [table.cellWidget(r, 2) for r in range(table.rowCount())]
    assoc = [table.item(r, 1) for r in range(table.rowCount())]
    result = {
        "rows": table.rowCount(),
        "columns": table.columnCount(),
        "widths": widths,
        "combo_widths": [c.width() for c in combos if c is not None],
        "assoc_count": sum(1 for item in assoc if item is not None),
        "checked": sum(
            1 for item in assoc
            if item is not None and item.checkState() == Qt.Checked
        ),
        "layout": dialog.layout_combo.currentData(),
    }
    dialog.grab().save(str(ROOT / "artifacts" / "ui_settings_style.png"))
    print("SETTINGS", result)
    dialog.close()
    return 0 if (
        result["rows"] == 4
        and result["columns"] == 7
        and min(widths[2], widths[3]) >= 200
        and all(w >= 200 for w in result["combo_widths"])
        and result["assoc_count"] == 4
        and result["layout"] in ("blocked", "flat")
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
