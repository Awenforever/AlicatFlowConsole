"""Configuration and diagnostics dialogs."""
from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QPointF, QRect, QRectF, QSize, QStandardPaths, QStorageInfo, Qt, QTimer,
    QUrl, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,
    QProgressBar,
    QApplication, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QTableWidget,
    QTableWidgetItem,
    QTabBar, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget, QComboBox, QSpinBox,
    QDoubleSpinBox, QLineEdit, QListWidget, QListWidgetItem,
)
from .mac_chrome import MacDialog, attach_mac_chrome

from .. import __version__
from ..config import APP_TITLE, config_as_json, save_config, validate_config
from ..discovery import DiscoveredDevice, DiscoveryResult, DiscoveryWorker
from openpyxl.utils import get_column_letter

from ..models import AppConfig, DeviceConfig, MappingConfig, PortConfig, WorkbookData
from ..protocol import gas_matches
from ..units import format_gauge, format_pressure
from ..transport import list_serial_port_info
from .components import ShiftWheelFilter, use_rounded_scrollbars
from .icons import icon
from .theme import POPUP_STYLE, device_color, draw_flat_check, tint
from .device_dialog import DeviceConfigDialog, FlatCombo  # noqa: E402


def _item(text: Any, editable: bool = True) -> QTableWidgetItem:
    item = QTableWidgetItem("" if text is None else str(text))
    if not editable:
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    return item


class ExitConfirmDialog(MacDialog):
    """Close confirmation with explicit 取消 / 确认退出 / 自动归零并退出 order."""

    def __init__(self, parent, zero_state: str, can_zero: bool,
                 can_zero_reason: str = ""):
        super().__init__(parent)
        self.setWindowTitle("退出确认")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.choice = "cancel"
        self.zero_btn = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(10)
        title = QLabel("确认退出？")
        title.setStyleSheet("font-size:16px; font-weight:700; color:#101828;")
        layout.addWidget(title)
        if zero_state == "unzeroed":
            note_text = "检测到设备仍有未归零的设定值。"
            if not can_zero and can_zero_reason:
                note_text += can_zero_reason
        elif zero_state == "zero":
            note_text = "所有在线设备当前设定值为 0。"
        else:
            note_text = "设备状态未知（未连接或无在线设备），无法确认是否已归零。"
        note = QLabel(note_text)
        self.note_label = note
        note.setWordWrap(True)
        note.setStyleSheet("font-size:11px; color:#667085;")
        layout.addWidget(note)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        cancel = QPushButton("取消")
        self.cancel_btn = cancel
        cancel.setStyleSheet(
            "QPushButton { background:#FFFFFF; border:1px solid #D0D5DD;"
            " border-radius:6px; padding:6px 18px; color:#344054;"
            " font-weight:600; }"
        )
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        confirm = QPushButton("确认退出")
        self.confirm_btn = confirm
        confirm.setStyleSheet(
            "QPushButton { background:#316CF4; border:none; border-radius:6px;"
            " padding:6px 18px; color:#FFFFFF; font-weight:600; }"
        )
        confirm.clicked.connect(self._confirm)
        row.addWidget(confirm)
        if zero_state == "unzeroed" and can_zero:
            zero = QPushButton("自动归零并退出")
            self.zero_btn = zero
            zero.setStyleSheet(
                "QPushButton { background:#D92D20; border:none;"
                " border-radius:6px; padding:6px 18px; color:#FFFFFF;"
                " font-weight:600; }"
            )
            zero.clicked.connect(self._zero)
            row.addWidget(zero)
        layout.addLayout(row)

    def _confirm(self) -> None:
        self.choice = "exit"
        self.accept()

    def _zero(self) -> None:
        self.choice = "zero"
        self.accept()


class ExcelFileDialog(MacDialog):
    """Fully Chinese Excel picker with an Explorer-style quick access list."""

    QUICK_ICON = "#E8A33D"
    DRIVE_ICON = "#8FA3BF"

    def __init__(self, parent=None, start_dir: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("打开实验工况 Excel")
        self.setModal(True)
        self.resize(880, 580)
        self.setStyleSheet(
            "QDialog { background:#FFFFFF; }"
            "QLabel { color:#344054; font-size:12px; }"
            "QLineEdit { background:#FFFFFF; border:1px solid #D0D5DD;"
            " border-radius:7px; padding:5px 9px; font-size:12px;"
            " color:#101828; }"
            "QLineEdit:focus { border-color:#9DBBFF; }"
            "QComboBox { background:#FFFFFF; border:1px solid #D0D5DD;"
            " border-radius:7px; padding:4px 8px; font-size:12px;"
            " color:#101828; min-height:22px; }"
            "QListWidget { background:#FFFFFF; border:1px solid #E4E7EC;"
            " border-radius:8px; font-size:12px; color:#101828;"
            " outline:none; padding:4px; }"
            "QListWidget::item { padding:5px 6px; border-radius:6px; }"
            "QListWidget::item:selected { background:#EFF4FF; color:#1D4ED8; }"
            "QListWidget::item:hover { background:#F8FAFC; }"
            "QPushButton { background:#FFFFFF; border:1px solid #D0D5DD;"
            " border-radius:7px; padding:6px 16px; color:#344054;"
            " font-weight:600; font-size:12px; }"
            "QPushButton:hover { background:#F2F4F7; }"
        )
        self.selected_path = ""
        self._current_dir = Path.home() / "Desktop"
        if start_dir:
            candidate = Path(start_dir).expanduser()
            if candidate.is_dir():
                self._current_dir = candidate
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("位置"))
        self.path_edit = QLineEdit(str(self._current_dir))
        self.path_edit.returnPressed.connect(self._go_typed)
        top.addWidget(self.path_edit, 1)
        up = QToolButton()
        up.setIcon(icon("chevron_up", "#475467", 16))
        up.setToolTip("上一级")
        up.setAutoRaise(True)
        up.setFixedSize(30, 30)
        up.clicked.connect(self._go_up)
        top.addWidget(up)
        layout.addLayout(top)
        body = QHBoxLayout()
        body.setSpacing(10)
        self.quick = QListWidget()
        self.quick.setFixedWidth(176)
        use_rounded_scrollbars(self.quick)
        self.quick.itemClicked.connect(self._quick_clicked)
        body.addWidget(self.quick)
        self.files = QListWidget()
        use_rounded_scrollbars(self.files)
        self.files.itemActivated.connect(self._activate)
        self.files.itemDoubleClicked.connect(self._activate)
        self.files.currentItemChanged.connect(self._sync_name)
        body.addWidget(self.files, 1)
        layout.addLayout(body, 1)
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addWidget(QLabel("文件名"))
        self.name_edit = QLineEdit()
        self.name_edit.returnPressed.connect(self._accept_if_possible)
        bottom.addWidget(self.name_edit, 1)
        bottom.addWidget(QLabel("文件类型"))
        self.type_combo = FlatCombo()
        self.type_combo.addItems(["Excel 文件 (*.xlsx *.xlsm)", "所有文件 (*)"])
        self.type_combo.setFixedWidth(190)
        self.type_combo.currentIndexChanged.connect(lambda _: self._populate())
        bottom.addWidget(self.type_combo)
        layout.addLayout(bottom)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.open_btn = QPushButton("打开")
        self.open_btn.setDefault(True)
        self.open_btn.setStyleSheet(
            "QPushButton { background:#316CF4; border:none; border-radius:7px;"
            " padding:6px 20px; color:#FFFFFF; font-weight:600;"
            " font-size:12px; }"
        )
        self.open_btn.clicked.connect(self._accept_if_possible)
        buttons.addWidget(self.open_btn)
        layout.addLayout(buttons)
        self._fill_quick()
        self.navigate(self._current_dir)

    def _fill_quick(self) -> None:
        """Mirror Explorer: 常用位置 folders first, then 此电脑 volumes."""
        home = Path.home()
        places = [
            ("桌面", QStandardPaths.writableLocation(
                QStandardPaths.DesktopLocation)),
            ("下载", QStandardPaths.writableLocation(
                QStandardPaths.DownloadLocation)),
            ("文档", QStandardPaths.writableLocation(
                QStandardPaths.DocumentsLocation)),
            ("图片", QStandardPaths.writableLocation(
                QStandardPaths.PicturesLocation)),
            ("音乐", QStandardPaths.writableLocation(
                QStandardPaths.MusicLocation)),
            ("视频", QStandardPaths.writableLocation(
                QStandardPaths.MoviesLocation)),
            (home.name or "用户", str(home)),
        ]
        seen: set[str] = set()
        for label, raw in places:
            if not raw or raw in seen:
                continue
            path = Path(raw)
            if not path.is_dir():
                continue
            seen.add(raw)
            item = QListWidgetItem(icon("folder_mac", self.QUICK_ICON, 18), label)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            self.quick.addItem(item)
        header = QListWidgetItem("此电脑")
        header.setFlags(Qt.NoItemFlags)
        header.setForeground(QColor("#98A2B3"))
        self.quick.addItem(header)
        for volume in QStorageInfo.mountedVolumes():
            if not volume.isValid() or not volume.isReady():
                continue
            root = volume.rootPath()
            if not root:
                continue
            name = str(volume.displayName() or "").strip().rstrip("/\\")
            drive = root.rstrip("/\\")
            if not name or name.casefold() == drive.casefold():
                label = drive
            elif drive.endswith(":"):
                label = f"{name} ({drive})"
            else:
                label = name
            item = QListWidgetItem(icon("drive_mac", self.DRIVE_ICON, 18), label)
            item.setData(Qt.UserRole, root)
            item.setToolTip(f"{label} · {volume.bytesAvailable() // (1024 ** 3)} GB 可用")
            self.quick.addItem(item)

    def _quick_clicked(self, item: QListWidgetItem) -> None:
        target = item.data(Qt.UserRole)
        if target:
            self.navigate(target)

    def _go_typed(self) -> None:
        self.navigate(self.path_edit.text().strip())

    def _go_up(self) -> None:
        parent = self._current_dir.parent
        if parent != self._current_dir:
            self.navigate(parent)

    def navigate(self, path: str) -> None:
        target = Path(path).expanduser()
        if target.is_file():
            target = target.parent
        if not target.exists() or not target.is_dir():
            return
        self._current_dir = target
        self.path_edit.setText(str(target))
        self._populate()

    def _populate(self) -> None:
        self.files.clear()
        try:
            entries = sorted(
                self._current_dir.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.casefold()),
            )
        except OSError:
            return
        every = self.type_combo.currentIndex() == 1
        for entry in entries:
            try:
                is_dir = entry.is_dir()
            except OSError:
                continue
            suffix = entry.suffix.lower()
            if not is_dir:
                if not every and suffix not in (".xlsx", ".xlsm"):
                    continue
            if is_dir:
                glyph, color, size = "folder_mac", self.QUICK_ICON, 18
            elif suffix in (".xlsx", ".xlsm"):
                glyph, color, size = "excel", "#12B76A", 18
            else:
                glyph, color, size = "file_mac", "#98A2B3", 18
            item = QListWidgetItem(icon(glyph, color, size), entry.name)
            item.setData(Qt.UserRole, str(entry))
            item.setData(Qt.UserRole + 1, is_dir)
            self.files.addItem(item)

    def _sync_name(self, current: QListWidgetItem | None, _previous=None) -> None:
        if current is None or current.data(Qt.UserRole + 1):
            return
        self.name_edit.setText(str(current.data(Qt.UserRole)))

    def _activate(self, item: QListWidgetItem) -> None:
        path = Path(item.data(Qt.UserRole))
        if item.data(Qt.UserRole + 1):
            self.navigate(str(path))
        else:
            self.name_edit.setText(str(path))
            self._accept_if_possible()

    def _accept_if_possible(self) -> None:
        raw = self.name_edit.text().strip()
        if not raw:
            return
        path = Path(raw)
        if not path.is_absolute():
            path = self._current_dir / path
        if path.is_file():
            self.selected_path = str(path)
            self.accept()


def duplicate_column_owner(mappings, device_id: str, column: str):
    """Return the id of another device already bound to this column."""
    for m in mappings:
        if (m.enabled and m.column == column
                and m.device_id != device_id):
            return m.device_id
    return None

def fit_table_height(table: QTableWidget, max_rows: int = 3) -> None:
    """Show exactly as many rows as the table holds, up to `max_rows`.

    A table that keeps a fixed tall height shows a big empty block under two
    rows; a table that grows with its content needs no scrollbar until the
    data does not fit, and then scrolls.
    """
    header = table.horizontalHeader()
    header_h = header.sizeHint().height() if header is not None else 0
    rows = table.rowCount()
    visible = max(1, min(rows, max_rows)) if rows else 1
    # Actual row height, not the text size hint: the view adds its own padding.
    body = sum(table.rowHeight(r) for r in range(visible))
    if body <= 0:
        body = table.verticalHeader().defaultSectionSize() * visible
    height = header_h + body + table.frameWidth() * 2 + 2
    table.setMinimumHeight(0)
    table.setMaximumHeight(height)
    table.setFixedHeight(height)


# Per-column widths so a 7-digit totalizer still fits in its cell.
DASH_COLUMN_WIDTHS = (52, 78, 74, 66, 84, 88, 96, 74, 50, 54, 58)


class SettingsDialog(MacDialog):
    reset_buffers_requested = Signal()

    def __init__(self, cfg: AppConfig,
                 available_columns: list[tuple[str, str]] | None = None,
                 parent=None, stats_provider=None, snapshot_for=None):
        super().__init__(parent)
        self._stats_provider = stats_provider
        # Called with a device id → that device's latest snapshot (or None).
        self._snapshot_for = snapshot_for
        self.setWindowTitle("全局设置")
        self.resize(1080, 740)
        self.cfg = copy.deepcopy(cfg)
        # An empty list means "no workbook is open" and must stay empty: the
        # old `or [...]` fallback resurrected columns from the saved config and
        # looked like the dialog had detected columns that do not exist.
        if available_columns is None:
            self.available_columns = [
                (m.column, m.header or m.column) for m in self.cfg.excel.mappings
            ]
        else:
            self.available_columns = list(available_columns)
        self.updated = False

        # Same tab language as the per-device dialog: flat labels with a blue
        # underline on the active one, white surfaces underneath.
        self.tabs = QTabBar(self)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.stack = QStackedWidget(self)
        for builder, title in (
            (self._build_ports, "串口"),
            (self._build_excel, "Excel"),
            (self._build_safety, "安全"),
            (self._build_display, "显示"),
            (self._build_runtime, "运行"),
        ):
            self.stack.addWidget(builder())
            self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)

        # The device list is a permanent dashboard above the tabs, not a page:
        # it is context, not something you switch to.
        self._devices_page = self._build_devices()
        self._devices_page.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(8)
        layout.addWidget(self._build_dashboard())
        layout.addWidget(self.tabs)
        rule = QFrame()
        rule.setObjectName("chipRule")
        rule.setFixedHeight(1)
        layout.addWidget(rule)
        layout.addWidget(self.stack, 1)

        # Same footer order as the device dialog: 取消 · 应用 · 保存.
        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.clicked.connect(self.apply_changes)
        footer.addWidget(self.apply_btn)
        save = QPushButton("保存")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        footer.addWidget(save)
        layout.addLayout(footer)

        self.setStyleSheet(self._style())
        from PySide6.QtWidgets import QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidget

        for cls in (QLineEdit, QSpinBox, QDoubleSpinBox):
            for widget in self.findChildren(cls):
                widget.setFixedHeight(33)
                widget.setStyleSheet(widget.styleSheet() + " font-size:13px;")
        for table in (getattr(self, "port_table", None),
                      getattr(self, "mapping_table", None)):
            if table is not None:
                table.verticalHeader().setDefaultSectionSize(33)
                table.verticalHeader().setMinimumSectionSize(33)
        for combo in self.findChildren(QComboBox):
            combo.setFixedHeight(33)
            combo.view().setStyleSheet(POPUP_STYLE)

        def _open_table_combo(table, column, row, _col):
            if _col != column:
                return
            combo = table.cellWidget(row, column)
            if combo is None:
                return
            import time as _time
            if _time.monotonic() - getattr(combo, "_last_click_toggle", 0.0) < 0.25:
                return
            if getattr(combo, "_opened", False):
                combo.hidePopup()
            else:
                combo.showPopup()

        for table, column in ((getattr(self, "mapping_table", None), 2),
                              (getattr(self, "port_table", None), 6)):
            if table is not None:
                table.cellClicked.connect(
                    lambda row, col, tb=table, c=column:
                    _open_table_combo(tb, c, row, col))
        self._refresh_dashboard()


    @staticmethod
    def _style() -> str:
        """Flat dialog style shared with the per-device dialog."""
        return """
            QDialog { background: #F6F8FB; }
            QLabel#dlgTitle { font-size: 17px; font-weight: 700; color: #101828; }
            QFrame#settingsCard {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px;
            }
            QLabel#cardTitle { font-size: 12.5px; font-weight: 700; color: #101828; }
            QLabel#cardHint { font-size: 11px; color: #98A2B3; }
            QLabel#fieldLabel { font-size: 11.5px; color: #475467; }
            QLabel#readbackValue {
                font-family: 'SF Mono', 'Cascadia Mono', 'Consolas', monospace;
                font-size: 12.5px; font-weight: 600; color: #1D2939;
            }
            QFrame#dashboardStrip {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px;
            }
            QLabel#dashColumn { font-size: 10.5px; color: #98A2B3; }
            QLabel#dashName { font-size: 12px; color: #101828; font-weight: 600; }
            QLabel#dashValue { font-size: 11.5px; color: #475467; }
            QLabel#dashWarn { font-size: 11.5px; color: #B54708; font-weight: 600; }
            QFrame#dashRow { background: transparent; border: none;
                             border-bottom: 1px solid #F2F4F7; }
            QPushButton#dashAction {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 2px 8px; font-size: 11px;
                color: #344054;
            }
            QPushButton#dashAction:hover { background: #F2F4F7; }
            QPushButton#deviceChipCard {
                text-align: left; padding: 5px 12px; font-size: 11.5px;
                color: #475467; background: #F8FAFC;
                border: 1px solid #EAECF0; border-radius: 8px;
            }
            QPushButton#deviceChipCard:checked {
                background: #EFF4FF; color: #1D4ED8; border-color: #C7DBFF;
                font-weight: 600;
            }
            QTabBar { background: transparent; }
            QTabBar::tab {
                background: transparent; color: #667085; border: none;
                border-bottom: 2px solid transparent;
                padding: 8px 18px 7px 18px; font-size: 12px;
            }
            QTabBar::tab:hover { color: #344054; background: #EEF2F7; }
            QTabBar::tab:selected {
                color: #101828; font-weight: 600; background: #FFFFFF;
                border-bottom: 2px solid #316CF4;
                border-top-left-radius: 8px; border-top-right-radius: 8px;
            }
            QFrame#chipRule { background: #EAECF0; border: none; }
            QStackedWidget { background: transparent; }
            QTableWidget {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px; gridline-color: transparent;
                selection-background-color: #EAF2FF; selection-color: #101828;
            }
            QTableWidget::item { border: none; }
            QTableWidget QHeaderView::section {
                background: #FFFFFF; color: #475467; border: none;
                border-bottom: 1px solid #EEF2F6; padding: 5px 7px;
            }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 0px 8px; min-height: 0px;
                font-size: 13px; color: #101828;
            }
            QLineEdit, QSpinBox, QDoubleSpinBox { min-height: 31px; }
            QSpinBox::up-button, QSpinBox::down-button,
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 0px; height: 0px; border: none;
            }
            QTextEdit, QPlainTextEdit, QListWidget {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px; padding: 8px; font-size: 11px;
                color: #475467;
            }
            QLabel { color: #344054; font-size: 12px; }
            QCheckBox { font-size: 12px; color: #344054; spacing: 7px; }
            QPushButton {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 6px 14px; font-size: 12px;
                color: #344054;
            }
            QPushButton:hover { background: #F2F4F7; }
            QPushButton:default {
                background: #316CF4; border-color: #316CF4; color: #FFFFFF;
                font-weight: 600;
            }
        """



    def _card(self, title: str, hint: str = "") -> tuple:
        """A white card with a title line, for the per-page layouts."""
        card = QFrame()
        card.setObjectName("settingsCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 10, 14, 12)
        box.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(8)
        name = QLabel(title)
        name.setObjectName("cardTitle")
        head.addWidget(name)
        if hint:
            note = QLabel(hint)
            note.setObjectName("cardHint")
            head.addWidget(note)
        head.addStretch(1)
        box.addLayout(head)
        return card, box

    # ------------------------------------------------------------------
    def _build_runtime(self) -> QWidget:
        """Live memory and buffer state, plus the operator's reset switch."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        stats = (self._stats_provider or (lambda: {}))()
        level_text = {"ok": "正常", "warn": "偏高（已降频）",
                      "shed": "过高（已停止曲线采集）",
                      "exit": "超限"}.get(stats.get("level"), "正常")
        card, box = self._card("运行状态")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        rows = [
            ("当前内存", "{:.0f} MB".format(stats.get("memory_mb", 0)),
             "本次峰值", "{:.0f} MB".format(stats.get("peak_mb", 0))),
            ("工作集", "{:.0f} MB".format(stats.get("working_set_mb", 0)),
             "轮询周期", "{} ms".format(stats.get("poll_ms", 0))),
            ("曲线点数", str(stats.get("trend_points", 0)),
             "日志条数", str(stats.get("log_rows", 0))),
            ("内存状态", level_text, "", ""),
        ]
        for row, (k1, v1, k2, v2) in enumerate(rows):
            for column, (key, value) in enumerate(((k1, v1), (k2, v2))):
                if not key:
                    continue
                tag = QLabel(key)
                tag.setObjectName("fieldLabel")
                val = QLabel(str(value))
                val.setObjectName("readbackValue")
                grid.addWidget(tag, row, column * 2, Qt.AlignLeft | Qt.AlignVCenter)
                grid.addWidget(val, row, column * 2 + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        box.addLayout(grid)

        # A bar makes the memory level readable at a glance; the numbers are
        # still there for the exact value.
        used = float(stats.get("memory_mb", 0) or 0)
        bar = QProgressBar()
        bar.setRange(0, 3000)
        bar.setValue(int(min(used, 3000)))
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        colour = {"ok": "#12B76A", "warn": "#F79009",
                  "shed": "#EF6820", "exit": "#F04438"}.get(
            stats.get("level"), "#12B76A")
        bar.setStyleSheet(
            "QProgressBar { background:#EEF2F6; border:none; border-radius:4px; }"
            "QProgressBar::chunk { background:%s; border-radius:4px; }" % colour)
        box.addWidget(bar)
        scale = QLabel("0 GB · 当前 {:.2f} GB · 告警 1.5 GB · 停止采集 2.5 GB".format(used / 1024.0))
        scale.setObjectName("cardHint")
        box.addWidget(scale)
        box.addWidget(QLabel(
            "内存偏高时会自动降频轮询，再高则停止曲线采集。"))

        reset = QPushButton("重置缓冲")
        reset.setToolTip("清空曲线历史与日志视图，内存状态回到正常")
        reset.clicked.connect(self.reset_buffers_requested.emit)
        # In the card header, not as the last row: a page that is a little short
        # used to cut the button off at the bottom.
        head_layout = box.itemAt(0).layout()
        if head_layout is not None:
            head_layout.addWidget(reset)
        else:
            row_box = QHBoxLayout()
            row_box.addWidget(reset)
            row_box.addStretch(1)
            box.addLayout(row_box)
        layout.addWidget(card)
        layout.addStretch(1)
        return w

    def _build_dashboard(self) -> QFrame:
        """Permanent configuration summary for the devices, above the tabs.

        In a settings window the operator needs three facts per channel: which
        device it is, whether it is online, and whether it is bound to an Excel
        column.  Live flow values belong to the main window, not here.
        """
        card = QFrame()
        card.setObjectName("dashboardStrip")
        row = QVBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("设备与数据源")
        title.setObjectName("cardTitle")
        head.addWidget(title)
        head.addStretch(1)
        add = QPushButton("添加设备")
        remove = QPushButton("删除设备")
        remove.setEnabled(False)
        head.addWidget(add)
        head.addWidget(remove)
        row.addLayout(head)

        # The seven quantities the real meters expose (T1) are the point of this
        # dashboard; the static 满量程 and the Excel 来源列 duplicated the device
        # editor and the mapping tab, so they gave up their columns.
        columns = ("设备", "Unit", "串口", "表压", "温度", "体积流量",
                   "质量流量", "累计", "工作点", "气体", "状态", "延迟", "")
        # The header lives in a holder with the same margins as a device row,
        # otherwise its first (stretched) column is wider and every following
        # heading sits a few pixels off the values underneath it.
        header_holder = QWidget()
        header_holder.setObjectName("dashHeader")
        header = QHBoxLayout(header_holder)
        header.setContentsMargins(8, 0, 8, 0)
        header.setSpacing(10)
        for index, name in enumerate(columns):
            label = QLabel(name)
            label.setObjectName("dashColumn")
            if index == 7:
                # U4: the totalizer column only exists when a device
                # actually exposes that quantity.
                self._dash_total_header = label
                label.setVisible(False)
            if index == 0:
                header.addWidget(label, 1)
            elif index == len(columns) - 1:
                label.setFixedWidth(56)
                header.addWidget(label)
            else:
                label.setFixedWidth(DASH_COLUMN_WIDTHS[index - 1])
                label.setAlignment(Qt.AlignCenter)
                header.addWidget(label)
        row.addWidget(header_holder)

        self._dash_rows_layout = QVBoxLayout()
        self._dash_rows_layout.setContentsMargins(0, 0, 0, 0)
        self._dash_rows_layout.setSpacing(0)
        row.addLayout(self._dash_rows_layout)
        self._dash_rows: list[QWidget] = []

        def add_device() -> None:
            fn = getattr(self, "_add_device_fn", None)
            if fn is not None:
                fn()
                self._refresh_dashboard()

        def remove_device() -> None:
            fn = getattr(self, "_remove_device_fn", None)
            if fn is not None:
                fn()
                self._refresh_dashboard()

        add.clicked.connect(add_device)
        remove.clicked.connect(remove_device)
        self._dash_remove_btn = remove
        return card

    def refresh_live(self) -> None:
        # Called by the main window on every snapshot batch: the dashboard is
        # a view of the same data the cards show, so it must not run a clock
        # of its own.
        if self.isVisible():
            self._refresh_dashboard()

    def _refresh_dashboard(self) -> None:
        """Update the dashboard without ever emptying it on a bad row.

        Rows are built first and swapped in only when the whole batch is
        ready; a failure keeps the previous rows instead of leaving a blank
        table until the next poll (the operator saw it blink in and out).
        """
        table = getattr(self, "device_table", None)
        if table is None:
            return
        try:
            show_total = self._dashboard_show_total()
            header = getattr(self, "_dash_total_header", None)
            if header is not None:
                header.setVisible(show_total)
                header.setFixedWidth(DASH_COLUMN_WIDTHS[6] if show_total else 0)
            ids = []
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                ids.append(item.text() if item else "")
            # Rows exist already and the device order is unchanged: update the
            # texts in place.  Rebuilding every poll was what could be caught
            # mid-swap as a blank dashboard, and it also threw away focus.
            if (len(self._dash_rows) == len(ids)
                    and all(getattr(h, "_device_id", None) == device_id
                            for h, device_id in zip(self._dash_rows, ids))):
                mappings = {m.device_id: m for m in self.cfg.excel.mappings}
                for row, (holder, device_id) in enumerate(
                        zip(self._dash_rows, ids)):
                    def text(col: int, _row=row) -> str:
                        item = table.item(_row, col)
                        return item.text() if item else ""
                    snap = None
                    if self._snapshot_for is not None:
                        try:
                            snap = self._snapshot_for(device_id)
                        except Exception:
                            snap = None
                    self._update_dashboard_row(
                        holder, row, device_id, text, snap,
                        bool(getattr(snap, "online", False)), show_total)
                self._dash_remove_btn.setEnabled(table.rowCount() > 1)
                return
            pending = self._build_dashboard_rows(table, show_total)
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                "dashboard refresh failed; keeping the previous rows")
            return
        host = self._dash_rows_layout.parentWidget()
        if host is not None:
            host.setUpdatesEnabled(False)
        try:
            while self._dash_rows_layout.count():
                item = self._dash_rows_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self._dash_rows = []
            for widget in pending:
                self._dash_rows_layout.addWidget(widget)
                self._dash_rows.append(widget)
            self._dash_rows_layout.activate()
        finally:
            if host is not None:
                host.setUpdatesEnabled(True)
                host.update()
        self._dash_remove_btn.setEnabled(table.rowCount() > 1)

    def _dashboard_show_total(self) -> bool:
        if self._snapshot_for is None:
            return False
        for device in self.cfg.devices:
            try:
                snap = self._snapshot_for(device.id)
            except Exception:
                continue
            if snap is not None and getattr(snap, "total", None) is not None:
                return True
        return False

    def _build_dashboard_rows(self, table, show_total: bool) -> list:
        mappings = {m.device_id: m for m in self.cfg.excel.mappings}
        rows = []
        for row in range(table.rowCount()):
            def text(col: int) -> str:
                item = table.item(row, col)
                return item.text() if item else ""
            device_id = text(0)
            mapping = mappings.get(device_id)
            is_bound = bool(mapping and mapping.column)
            snap = None
            if self._snapshot_for is not None:
                try:
                    snap = self._snapshot_for(device_id)
                except Exception:
                    snap = None
            is_online = bool(getattr(snap, "online", False))
            try:
                row_widget = self._dashboard_row(
                    row, device_id, text, mapping, is_bound, is_online, snap,
                    show_total=show_total)
            except Exception:
                import logging
                logging.getLogger(__name__).exception(
                    "dashboard row %s failed; placeholder kept", device_id)
                row_widget = self._dashboard_placeholder_row(device_id)
            rows.append(row_widget)
        return rows

    def _dashboard_placeholder_row(self, device_id: str) -> QWidget:
        holder = QFrame()
        holder.setObjectName("dashRow")
        line = QHBoxLayout(holder)
        line.setContentsMargins(8, 6, 8, 6)
        label = QLabel(f"{device_id}: 数据异常，暂不能显示")
        label.setObjectName("dashValue")
        line.addWidget(label, 1)
        return holder

    # Work point and latency are the two extra facts worth a dashboard column:
    # one says whether the sensor is being used in its trustworthy range, the
    # other says whether the serial link is healthy.
    def _fmt_workpoint(self, snap) -> str:
        device = next((d for d in self.cfg.devices
                       if d.id == getattr(snap, "device_id", "")), None)
        full_scale = getattr(device, "full_scale", 0.0) if device else 0.0
        if not full_scale or getattr(snap, "mass_flow", None) is None:
            return "—"
        return f"{abs(snap.mass_flow) / full_scale * 100:.0f}%"

    @staticmethod
    def _fmt_latency(snap) -> str:
        value = getattr(snap, "latency_ms", None)
        return f"{value:.0f} ms" if value else "—"

    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:
        """Engineering units read from the device's own ??D* table."""
        table = getattr(snap, "data_table", None) or {}
        def pick(*names: str) -> str:
            for name in names:
                entry = table.get(name)
                if entry:
                    unit = (entry.get("unit") or "").strip()
                    if unit and unit != "_":
                        return unit
            return ""
        return {
            "pressure": pick("pressure", "abs press"),
            "volumetric": pick("volumetric", "volu flow"),
            "mass": pick("mass", "mass flow"),
            "setpoint": (pick("setpoint", "mass flow setpt")
                         or pick("mass", "mass flow")),
            "total": pick("mass total", "total"),
        }

    @staticmethod
    def _fmt_reading(value, places, unit: str,
                     require_unit: bool = False) -> str:
        """One dashboard cell; a device that cannot report it shows an em dash.

        require_unit is for the physical quantities: a bare "0.0" in the 累计
        column says nothing, so an unknown unit is shown as an em dash instead
        of a number the reader has to guess at.
        """
        if value is None:
            return "—"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "—"
        if require_unit and not unit:
            return "—"
        if places is None:
            magnitude = abs(number)
            places = 3 if magnitude < 1 else (2 if magnitude < 10 else 1)
        text = f"{number:.{places}f}"
        return f"{text} {unit}".strip() if unit else text

    def _dashboard_texts(self, device_id: str, text, snap, is_online: bool,
                         show_total: bool):
        """Return (full name, cell strings) for one dashboard row."""
        units = self._dashboard_units(snap)
        full_name = text(1) or device_id
        cells = (
            (text(4) or "?"),
            (text(3) or "—"),
            format_gauge(getattr(snap, "pressure", None),
                         getattr(snap, "gauge_zero", None)),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", ""), require_unit=True),
            self._fmt_workpoint(snap),
            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
            self._fmt_latency(snap),
        )
        return full_name, cells

    def _update_dashboard_row(self, holder, row: int, device_id: str, text,
                              snap, is_online: bool, show_total: bool) -> None:
        full_name, cells = self._dashboard_texts(
            device_id, text, snap, is_online, show_total)
        shown_name = full_name.split("·")[0].strip() or full_name
        holder._name.setText(shown_name)
        holder._name.setToolTip(full_name)
        for index, (label, value) in enumerate(zip(holder._cells, cells)):
            label.setText(str(value))
            if index == 6:
                label.setFixedWidth(DASH_COLUMN_WIDTHS[6] if show_total else 0)
                label.setVisible(show_total)

    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool, snap=None,
                       show_total: bool = True) -> QWidget:
        holder = QFrame()
        holder.setObjectName("dashRow")
        line = QHBoxLayout(holder)
        line.setContentsMargins(8, 6, 8, 6)
        line.setSpacing(10)
        full_name, cells = self._dashboard_texts(
            device_id, text, snap, is_online, show_total)
        # "S/N 565229 · <model>": the column shows the identifying serial and
        # the tooltip keeps the whole nameplate.
        shown_name = full_name.split("·")[0].strip() or full_name
        name = QLabel(shown_name)
        name.setObjectName("dashName")
        # A full nameplate ("MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA · S/N 565229") is
        # longer than the column: let it be clipped instead of widening the
        # whole settings window, and keep the full text in the tooltip.
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name.setToolTip(full_name)
        # Only the name is left-aligned; the rest line up with their centred
        # headers.
        line.addWidget(name, 1)
        labels = []
        for index, value in enumerate(cells):
            label = QLabel(str(value))
            label.setObjectName("dashValue")
            label.setFixedWidth(DASH_COLUMN_WIDTHS[index] if (
                index != 6 or show_total) else 0)
            label.setAlignment(Qt.AlignCenter)
            if index == 6 and not show_total:
                label.setVisible(False)
            line.addWidget(label)
            labels.append(label)
        edit = QPushButton("设置")
        edit.setObjectName("dashAction")
        edit.setFixedWidth(56)
        edit.setCursor(Qt.PointingHandCursor)
        edit.clicked.connect(lambda _checked=False, dev=device_id: self._edit_device(dev))
        line.addWidget(edit)
        holder.mousePressEvent = lambda _event, r=row: self._select_dashboard_row(r)
        holder._device_id = device_id
        holder._name = name
        holder._cells = labels
        return holder
    def _edit_device(self, device_id: str) -> None:
        """Open the per-device dialog for one card and apply its result."""
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        mapping = next(
            (m for m in self.cfg.excel.mappings if m.device_id == device_id), None)
        snap = None
        if self._snapshot_for is not None:
            try:
                snap = self._snapshot_for(device_id)
            except Exception:
                snap = None
        dialog = DeviceConfigDialog(
            self.cfg, device, mapping, self.available_columns, snap, self,
            snapshot_for=self._snapshot_for)
        if not dialog.exec():
            return
        if dialog.result_device is None or dialog.result_mapping is None:
            return
        for index, item in enumerate(self.cfg.devices):
            if item.id == device_id:
                self.cfg.devices[index] = dialog.result_device
                break
        new_mapping = dialog.result_mapping
        for index, item in enumerate(self.cfg.excel.mappings):
            if item.device_id == device_id:
                self.cfg.excel.mappings[index] = new_mapping
                break
        else:
            self.cfg.excel.mappings.append(new_mapping)
        self._reload_device_rows()

    def _reload_device_rows(self) -> None:
        """Rebuild the hidden device table and the mapping table from cfg."""
        table = getattr(self, "device_table", None)
        if table is None:
            return
        table.setRowCount(0)
        for device in self.cfg.devices:
            self._append_device_row(device)
        mapping_table = getattr(self, "mapping_table", None)
        if mapping_table is not None:
            mapping_table.setRowCount(0)
            for mapping in self.cfg.excel.mappings:
                self._append_mapping_row(mapping.device_id, mapping)
        self._refresh_dashboard()

    def _select_dashboard_row(self, row: int) -> None:
        table = getattr(self, "device_table", None)
        if table is None or not (0 <= row < table.rowCount()):
            return
        table.selectRow(row)
        for index, widget in enumerate(getattr(self, "_dash_rows", [])):
            widget.setStyleSheet(
                "QFrame { background: #EFF4FF; border: none;"
                " border-bottom: 1px solid #F2F4F7; }" if index == row else "")

    # ------------------------------------------------------------------
    def _build_devices(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        card, box = self._card(
            "设备总览", "只做总览与增删；单台参数请到卡片右上角齿轮")
        top = QHBoxLayout()
        add = QPushButton("添加设备")
        remove = QPushButton("删除设备")
        top.addWidget(add)
        top.addWidget(remove)
        top.addStretch(1)
        box.addLayout(top)

        self.device_table = QTableWidget(0, 11)
        self.device_table.setShowGrid(False)
        use_rounded_scrollbars(self.device_table)
        self.device_table.setHorizontalHeaderLabels([
            "内部键", "显示名称", "气体", "端口", "Unit ID", "单位",
            "满量程", "最大设定", "管径 mm", "校验气体", "角色",
        ])
        self.device_table.verticalHeader().setVisible(False)
        self.device_table.setMinimumHeight(
            min(300, 48 + 30 * max(1, len(self.cfg.devices))))
        # A selected row used to paint a blue band behind the cell widgets;
        # the operator wants no cell tint at all.
        self.device_table.setStyleSheet(
            "QTableWidget::item:selected { background: transparent;"
            " color: #101828; }")
        # Read-only overview: one device's authoritative editor is the gear on
        # its card.  Two editable copies of the same fields is how a config
        # ends up disagreeing with itself.
        self.device_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.device_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for d in self.cfg.devices:
            self._append_device_row(d)
        self.device_table.setColumnHidden(0, True)
        self.device_table.setColumnWidth(1, 240)
        self.device_table.setColumnWidth(2, 72)
        self.device_table.setColumnWidth(3, 70)
        self.device_table.setColumnWidth(4, 72)
        self.device_table.setColumnWidth(5, 70)
        self.device_table.setColumnWidth(6, 88)
        self.device_table.setColumnWidth(7, 88)
        self.device_table.setColumnWidth(8, 74)
        self.device_table.setColumnWidth(9, 78)
        self.device_table.setColumnWidth(10, 62)
        header = self.device_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for column in (2, 3, 4, 5, 6, 7, 8, 9, 10):
            header.setSectionResizeMode(column, QHeaderView.Fixed)
        box.addWidget(self.device_table)

        def add_device() -> None:
            new = self._new_device()
            self._append_device_row(new)
            if hasattr(self, "mapping_table"):
                self._append_mapping_row(new.id)
            self.device_table.selectRow(self.device_table.rowCount() - 1)

        def remove_device() -> None:
            row = self.device_table.currentRow()
            if row < 0:
                selected = self.device_table.selectionModel().selectedRows()
                row = selected[0].row() if selected else -1
            if row < 0:
                return
            if self.device_table.rowCount() <= 1:
                QMessageBox.information(self, "删除设备", "至少保留一台设备。")
                return
            device_id = self.device_table.item(row, 0).text()
            if hasattr(self, "mapping_table"):
                for mrow in range(self.mapping_table.rowCount()):
                    item = self.mapping_table.item(mrow, 0)
                    if item and item.data(Qt.UserRole) == device_id:
                        self.mapping_table.removeRow(mrow)
                        break
            self.device_table.removeRow(row)

        add.clicked.connect(add_device)
        remove.clicked.connect(remove_device)
        self._add_device_fn = add_device
        self._remove_device_fn = remove_device
        info = QLabel(
            "这里只做总览与增删：单台设备的名称/气体/单位/量程/来源列，请在设备卡片"
            "右上角的齿轮里改。新增/删除只改软件配置，不会改设备。"
        )
        info.setWordWrap(True)
        info.setObjectName("cardHint")
        box.addWidget(info)
        layout.addWidget(card, 1)
        return w

    def _append_device_row(self, d: DeviceConfig) -> None:
        row = self.device_table.rowCount()
        self.device_table.insertRow(row)
        self.device_table.setItem(row, 0, _item(d.id, False))
        self.device_table.setItem(row, 1, _item(d.label))
        self.device_table.setItem(row, 2, _item(d.gas))
        self.device_table.setItem(row, 3, _item(d.port_id))
        self.device_table.setItem(row, 4, _item(d.unit_id))
        self.device_table.setItem(row, 5, _item(d.unit))
        self.device_table.setItem(row, 6, _item(d.full_scale))
        self.device_table.setItem(row, 7, _item(d.max_setpoint))
        self.device_table.setItem(row, 8, _item(d.pipe_diameter_mm))
        self.device_table.setItem(row, 9, _item("是" if d.gas_check else "否"))
        role_names = {"fuel": "燃料", "diluent": "稀释气",
                      "coflow": "伴流气体", "unknown": "未分类"}
        role_item = _item(role_names.get((d.role or "unknown").lower(), "未分类"))
        role_item.setToolTip("角色（只读）")
        self.device_table.setItem(row, 10, role_item)

    def _new_device(self) -> DeviceConfig:
        used_ids = {
            self.device_table.item(r, 0).text()
            for r in range(self.device_table.rowCount())
            if self.device_table.item(r, 0)
        }
        used_units = {
            self.device_table.item(r, 4).text().upper()
            for r in range(self.device_table.rowCount())
            if self.device_table.item(r, 4)
        }
        device_id = next(
            f"dev{n}" for n in range(1, 100) if f"dev{n}" not in used_ids
        )
        unit_id = next(
            (chr(ord("A") + n) for n in range(26)
             if chr(ord("A") + n) not in used_units),
            "A",
        )
        port_id = self.cfg.ports[0].id if self.cfg.ports else "bus1"
        return DeviceConfig(
            id=device_id,
            label="新设备",
            gas="N2",
            port_id=port_id,
            unit_id=unit_id,
            unit="SCCM",
            full_scale=100.0,
            max_setpoint=100.0,
            gas_check=True,
        )

    def _build_ports(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        add = QPushButton("添加串口组")
        remove = QPushButton("删除选中")
        refresh = QPushButton("刷新系统串口")

        self.port_table = QTableWidget(len(self.cfg.ports), 7)
        self.port_table.setHorizontalHeaderLabels([
            "ID", "COM 口", "波特率", "VID", "PID", "USB 序列号", "协议",
        ])
        self.port_table.verticalHeader().setVisible(False)
        self.port_table.setStyleSheet(
            "QTableWidget { selection-background-color: transparent; }"
            "QTableWidget::item:selected, QTableWidget::item:selected:active,"
            "QTableWidget::item:selected:!active {"
            " background: transparent; color: #101828; }")
        for row, p in enumerate(self.cfg.ports):
            for column, value in enumerate((p.id, p.port, p.baud, p.vid,
                                           p.pid, p.serial_number)):
                item = _item(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.port_table.setItem(row, column, item)
            combo = FlatCombo()
            combo.addItems(["ASCII", "Modbus"])
            combo.setCurrentText("Modbus"
                                 if getattr(p, "protocol", "ascii").lower() == "modbus"
                                 else "ASCII")
            combo.view().setStyleSheet(POPUP_STYLE)
            self.port_table.setRowHeight(row, 33)
            self.port_table.setCellWidget(row, 6, combo)
        self.port_table.resizeColumnsToContents()
        # Stretch the last section so the header does not end in a grey strip.
        port_header = self.port_table.horizontalHeader()
        port_header.setStretchLastSection(True)
        self.port_table.setShowGrid(False)
        fit_table_height(self.port_table, 3)

        configured_card, configured_box = self._card(
            "已配置串口")
        ports_bar = QHBoxLayout()
        ports_bar.addWidget(add)
        ports_bar.addWidget(remove)
        ports_bar.addStretch(1)
        configured_box.addWidget(self.port_table)
        configured_box.addLayout(ports_bar)

        layout.addWidget(configured_card)

        # The system list is a table, not a text dump: one row per port reads
        # far better than a wall of hardware IDs.
        self.port_candidates = QTableWidget(0, 4)
        use_rounded_scrollbars(self.port_candidates)
        self.port_candidates.setHorizontalHeaderLabels(
            ["端口", "描述", "VID:PID", "序列号"])
        self.port_candidates.verticalHeader().setVisible(False)
        self.port_candidates.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.port_candidates.setSelectionBehavior(QAbstractItemView.SelectRows)
        candidate_header = self.port_candidates.horizontalHeader()
        self.port_candidates.setShowGrid(False)
        candidate_header.setStretchLastSection(True)
        candidate_header.setSectionResizeMode(1, QHeaderView.Stretch)
        for column in (0, 2, 3):
            candidate_header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        fit_table_height(self.port_candidates, 3)

        detected_card, detected_box = self._card("系统检测到的串口")
        use_btn = QPushButton("用作选中串口的 COM")
        detected_bar = QHBoxLayout()
        detected_bar.addWidget(refresh)
        detected_bar.addWidget(use_btn)
        detected_bar.addStretch(1)
        detected_box.addWidget(self.port_candidates)
        detected_box.addLayout(detected_bar)
        layout.addWidget(detected_card)
        layout.addStretch(1)

        def use_detected() -> None:
            source_row = self.port_candidates.currentRow()
            target_row = self.port_table.currentRow()
            if source_row < 0 or target_row < 0:
                QMessageBox.information(
                    self, "填入串口", "先在上表选中要改的串口组，再在下表选中实际端口。")
                return
            device = self.port_candidates.item(source_row, 0)
            if device is not None and device.text():
                self.port_table.setItem(target_row, 1, _item(device.text()))

        use_btn.clicked.connect(use_detected)

        def refresh_ports() -> None:
            infos = list_serial_port_info()
            self.port_candidates.setRowCount(0)
            self.port_candidates.setRowCount(len(infos))
            for row, info in enumerate(infos):
                values = (info["device"], info["description"],
                          f"{info['vid']}:{info['pid']}", info["serial_number"])
                for column, value in enumerate(values):
                    item = _item(value, editable=False)
                    item.setTextAlignment(Qt.AlignCenter)
                    self.port_candidates.setItem(row, column, item)
            if not infos:
                self.port_candidates.setRowCount(1)
                self.port_candidates.setItem(0, 0, _item("没有找到串口", editable=False))
            fit_table_height(self.port_candidates, 3)
        refresh.clicked.connect(refresh_ports)
        refresh_ports()

        def add_port() -> None:
            self.port_table.insertRow(self.port_table.rowCount())
            n = self.port_table.rowCount()
            self.port_table.setItem(n - 1, 0, _item(f"port{n}"))
            self.port_table.setItem(n - 1, 1, _item(""))
            self.port_table.setItem(n - 1, 2, _item("19200"))
            fit_table_height(self.port_table, 3)

        def remove_port() -> None:
            row = self.port_table.currentRow()
            if row >= 0:
                self.port_table.removeRow(row)
                fit_table_height(self.port_table, 3)

        add.clicked.connect(add_port)
        remove.clicked.connect(remove_port)
        return w

    def _build_excel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        parse_card, parse_box = self._card(
            "数据文件")
        path = QLabel(self.cfg.excel.path or "尚未打开 Excel 文件")
        path.setObjectName("cardHint")
        path.setWordWrap(True)
        parse_box.addWidget(path)
        parse_box.addWidget(QLabel(
            "要换文件，请用主窗口工具栏的「打开 Excel」。"))
        layout.addWidget(parse_card)

        self.mapping_table = QTableWidget(0, 7)
        self.mapping_table.setHorizontalHeaderLabels([
            "设备", "关联", "来源列", "表头文字", "倍率", "偏移", "空值策略",
        ])
        # Picking a source column IS the association; the checkbox column
        # stays only as a hidden mirror for older config files.
        self.mapping_table.setColumnHidden(1, True)
        self.mapping_table.verticalHeader().setVisible(False)
        self.mapping_table.setWordWrap(False)
        # Rows only; the header keeps its underline.
        self.mapping_table.setShowGrid(False)
        self.mapping_table.setAlternatingRowColors(False)
        self.mapping_table.setStyleSheet(
            "QTableWidget { background:#FFFFFF; alternate-background-color:#FFFFFF; }"
            "QTableWidget::item { background:#FFFFFF; }"
            "QTableWidget::item:hover { background:#FFFFFF; }"
            "QTableWidget::item:selected { background:transparent; }")
        self.mapping_table.setMinimumHeight(210)
        for m in self.cfg.excel.mappings:
            self._append_mapping_row(m.device_id, m)
        header = self.mapping_table.horizontalHeader()
        header.setMinimumSectionSize(70)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        for column in (4, 5, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        map_card, map_box = self._card(
            "列映射")
        map_box.addWidget(self.mapping_table)
        map_card.setMinimumHeight(300)
        map_box.addWidget(QLabel(
            "列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。"))
        layout.addWidget(map_card, 1)
        return w

    def _append_mapping_row(self, device_id: str,
                            mapping: MappingConfig | None = None) -> None:
        row = self.mapping_table.rowCount()
        self.mapping_table.insertRow(row)
        self.mapping_table.setRowHeight(row, 33)
        m = mapping or MappingConfig(
            device_id=device_id,
            column=self._default_mapping_column(),
            header="",
            scale=1.0,
            offset=0.0,
            blank="error",
        )
        device_index = next(
            (i for i, d in enumerate(self.cfg.devices) if d.id == device_id),
            -1,
        )
        label = ""
        if device_index >= 0:
            label = self.cfg.devices[device_index].label
        else:
            for i in range(self.device_table.rowCount()):
                item = self.device_table.item(i, 0)
                if item and item.text() == device_id:
                    device_index = i
                    name_item = self.device_table.item(i, 1)
                    label = name_item.text() if name_item else ""
                    break
        id_item = _item(label or device_id, False)
        id_item.setData(Qt.UserRole, device_id)
        id_item.setToolTip("内部键（只读）")
        id_item.setBackground(tint(device_color(max(0, device_index)), 0.82))
        self.mapping_table.setItem(row, 0, id_item)
        assoc_item = QTableWidgetItem("")
        assoc_item.setFlags(
            Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable
        )
        assoc_item.setCheckState(Qt.Checked if m.column else Qt.Unchecked)
        assoc_item.setToolTip("勾选后才参与应用")
        self.mapping_table.setItem(row, 1, assoc_item)
        combo = FlatCombo()
        if not self.available_columns:
            # No workbook open: do not present a remembered column as if it
            # had been detected.  Keep its value so saving does not lose it.
            combo.addItem("尚未加载 Excel", "")
            combo.setEnabled(False)
        else:
            combo.addItem("未关联（不喂数据）", "")
            choices = list(self.available_columns)
            if m.column and m.column not in [c[0] for c in choices]:
                choices.append((m.column, m.header or m.column))
            for letter, header in choices:
                label = f"{letter} — {header}"
                combo.addItem(label, letter)
            # A remembered column is not a binding: only select it when the
            # mapping is actually associated.
            index = 0
            if m.column:
                index = max(0, combo.findData(m.column))
            combo.setCurrentIndex(index)
        if self.available_columns:
            combo.setToolTip(dict(self.available_columns).get(m.column, m.header))
        else:
            combo.setToolTip("")
        combo.setMinimumWidth(220)
        self.mapping_table.setCellWidget(row, 2, combo)
        # Same rule for the read-only header cell: without a workbook there is
        # no detected header to show, only a remembered one.
        header_item = _item(m.header if self.available_columns else "—", False)
        header_item.setTextAlignment(Qt.AlignCenter)
        self.mapping_table.setItem(row, 3, header_item)
        for column, value in ((4, m.scale), (5, m.offset), (6, m.blank)):
            item = _item(value)
            item.setTextAlignment(Qt.AlignCenter)
            self.mapping_table.setItem(row, column, item)

        def sync_header(_idx: int, r: int = row, cb: QComboBox = combo) -> None:
            letter = cb.currentData()
            header = dict(self.available_columns).get(letter, "")
            item = self.mapping_table.item(r, 3)
            if item:
                item.setText(header)
            cb.setToolTip(header)
        combo.currentIndexChanged.connect(sync_header)

    def _default_mapping_column(self) -> str:
        used = set()
        for row in range(self.mapping_table.rowCount()):
            combo = self.mapping_table.cellWidget(row, 2)
            if isinstance(combo, QComboBox) and combo.currentData():
                used.add(str(combo.currentData()).upper())
        for letter, _header in self.available_columns:
            if letter.upper() not in used:
                return letter.upper()
        return "A"

    def _build_display(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        card, box = self._card("视图")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 110)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        def field(row: int, column: int, label: str, widget: QWidget) -> None:
            tag = QLabel(label)
            tag.setObjectName("fieldLabel")
            grid.addWidget(tag, row, column, Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(widget, row, column + 1)

        self.gauge_tolerance = QDoubleSpinBox()
        self.gauge_tolerance.setRange(0.1, 50.0)
        self.gauge_tolerance.setDecimals(1)
        self.gauge_tolerance.setSuffix(" %")
        self.gauge_tolerance.setValue(self.cfg.ui_gauge_tolerance_pct)

        self.trend_window = QSpinBox()
        self.trend_window.setRange(20, 300)
        self.trend_window.setSuffix(" s")
        self.trend_window.setValue(int(self.cfg.ui_trend_window_s))

        self.scale_mode = FlatCombo()
        self.scale_mode.addItem("自动（按桌面宽度）", "auto")
        self.scale_mode.addItem("手动", "manual")
        idx_mode = self.scale_mode.findData(
            getattr(self.cfg, "ui_scale_mode", "auto"))
        self.scale_mode.setCurrentIndex(max(0, idx_mode))
        self.scale_value = QDoubleSpinBox()
        self.scale_value.setRange(0.9, 2.0)
        self.scale_value.setSingleStep(0.25)
        self.scale_value.setDecimals(2)
        self.scale_value.setSuffix(" x")
        self.scale_value.setValue(float(getattr(self.cfg, "ui_scale", 1.0)))
        self.scale_value.setEnabled(self.scale_mode.currentData() == "manual")
        self.scale_mode.currentIndexChanged.connect(
            lambda _i: self.scale_value.setEnabled(
                self.scale_mode.currentData() == "manual"))

        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)
        field(1, 0, "界面缩放", self.scale_mode)
        field(1, 2, "缩放倍数", self.scale_value)
        box.addLayout(grid)
        box.addWidget(QLabel("界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数（1.25 / 1.5 最清晰）。"))
        box.addWidget(QLabel("超出容差视为未到位。"))
        layout.addWidget(card)
        layout.addStretch(1)
        return w

    def _build_safety(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        card, box = self._card("保护策略")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 110)
        grid.setColumnMinimumWidth(2, 110)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        def field(row: int, column: int, label: str, widget: QWidget) -> None:
            tag = QLabel(label)
            tag.setObjectName("fieldLabel")
            grid.addWidget(tag, row, column, Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(widget, row, column + 1)

        self.failure_combo = FlatCombo()
        self.failure_combo.addItem("全部关断（安全）", "shut_all")
        self.failure_combo.addItem("保持当前设定", "hold")
        idx = self.failure_combo.findData(self.cfg.safety.on_failure)
        self.failure_combo.setCurrentIndex(max(0, idx))

        self.crash_combo = FlatCombo()
        self.crash_combo.addItem("保证实际流量归零（关阀并归零）", "zero")
        self.crash_combo.addItem("保持实际流量不变（不关阀、不设零）", "keep")
        idx_crash = self.crash_combo.findData(getattr(self.cfg, "crash_policy", "zero"))
        self.crash_combo.setCurrentIndex(max(0, idx_crash))

        self.poll_ms = QSpinBox()
        self.poll_ms.setRange(100, 10000)
        self.poll_ms.setSingleStep(50)
        self.poll_ms.setSuffix(" ms")
        self.poll_ms.setValue(self.cfg.safety.poll_interval_ms)

        self.ramp = QDoubleSpinBox()
        self.ramp.setRange(0, 60)
        self.ramp.setDecimals(1)
        self.ramp.setSuffix(" s")
        self.ramp.setValue(self.cfg.safety.ramp_seconds)

        self.tolerance = QDoubleSpinBox()
        self.tolerance.setRange(0, 100)
        self.tolerance.setDecimals(3)
        self.tolerance.setSpecialValueText("自动")
        self.tolerance.setValue(self.cfg.safety.verify_tolerance)

        field(0, 0, "写入失败时", self.failure_combo)
        field(1, 0, "窗口崩溃/失联时", self.crash_combo)
        field(0, 2, "轮询间隔", self.poll_ms)
        field(2, 0, "设定值渐变时间", self.ramp)
        field(2, 2, "回读容差", self.tolerance)
        box.addLayout(grid)
        hint = QLabel(
            "全部归零 = 设定值归零 + 关闭设备内部阀门（HC 保持）；串口保持连接，"
            "设备仍在线可读，不会断开设备或断电。再次应用任何设定会自动解除关阀。"
            "“斜坡时间”是设定值从当前值渐变到目标值所用的时间，0 表示立即跳变；"
            "回读容差选“自动”时按量程的 0.1% 计算。")
        hint.setWordWrap(True)
        hint.setObjectName("statusText")
        box.addWidget(hint)
        layout.addWidget(card)
        layout.addStretch(1)
        return w

    # ------------------------------------------------------------------
    def _save(self) -> bool:
        try:
            new = self._collect()
        except Exception as exc:
            QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}")
            return False
        errors, _ = validate_config(new)
        if errors:
            QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10]))
            return False
        old_mode = getattr(self.cfg, "ui_scale_mode", "auto")
        old_scale = float(getattr(self.cfg, "ui_scale", 1.0))
        self.cfg = new
        save_config(self.cfg)
        self.updated = True
        new_mode = getattr(new, "ui_scale_mode", "auto")
        new_scale = float(getattr(new, "ui_scale", 1.0))
        if (new_mode, round(new_scale, 4)) != (old_mode, round(old_scale, 4)):
            from PySide6.QtWidgets import QMessageBox
            from ..relaunch import restart_application

            box = QMessageBox(self)
            box.setWindowTitle("需要重启")
            box.setText("界面缩放已修改，需要重启软件后生效。")
            box.setInformativeText("现在重启，还是稍后手动重启？")
            restart = box.addButton("重启", QMessageBox.AcceptRole)
            box.addButton("稍后", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is restart:
                restart_application()
        return True

    def apply_changes(self) -> None:
        """Save and stay open, so switching tabs no longer loses edits."""
        if not self._save():
            return
        button = getattr(self, "apply_btn", None)
        if button is None:
            return
        button.setText("已应用")
        QTimer.singleShot(1200, lambda: button.setText("应用"))

    def accept(self) -> None:
        if self._save():
            super().accept()

    def _collect(self) -> AppConfig:
        ports: list[PortConfig] = []
        for row in range(self.port_table.rowCount()):
            def text(col: int) -> str:
                item = self.port_table.item(row, col)
                return item.text().strip() if item else ""
            pid = text(0) or f"port{row + 1}"
            combo = self.port_table.cellWidget(row, 6)
            protocol = "modbus" if (combo is not None
                                    and combo.currentText().lower() == "modbus") else "ascii"
            ports.append(PortConfig(
                id=pid,
                port=text(1),
                baud=int(float(text(2) or "19200")),
                vid=text(3), pid=text(4), serial_number=text(5),
                protocol=protocol,
            ))
        devices: list[DeviceConfig] = []
        for row in range(self.device_table.rowCount()):
            def text(col: int) -> str:
                item = self.device_table.item(row, col)
                return item.text().strip() if item else ""
            row_id = text(0)
            old = next((d for d in self.cfg.devices if d.id == row_id), None)
            if old is not None:
                # This table is a read-only overview; rebuilding a device from
                # its cells silently reset Unit ID, decimals and pipe diameter
                # (and broke the live link) the moment an unrelated setting was
                # saved.  Keep the device as it is.
                devices.append(copy.deepcopy(old))
                continue
            devices.append(DeviceConfig(
                id=row_id or f"dev{row + 1}",
                label=text(1),
                gas=text(2),
                port_id=text(3),
                unit_id=text(4).upper()[:1],
                unit=text(5).upper(),
                full_scale=float(text(6) or "0"),
                max_setpoint=float(text(7) or "0"),
                pipe_diameter_mm=float(text(8) or "0"),
                gas_check=text(9).lower() in ("是", "yes", "true", "1"),
            ))
        mappings: list[MappingConfig] = []
        for row in range(self.mapping_table.rowCount()):
            def text(col: int) -> str:
                item = self.mapping_table.item(row, col)
                return item.text().strip() if item else ""
            combo = self.mapping_table.cellWidget(row, 2)
            column = combo.currentData() if isinstance(combo, QComboBox) else None
            column = str(column or "").upper()
            header = dict(self.available_columns).get(column, text(3))
            id_item = self.mapping_table.item(row, 0)
            assoc_item = self.mapping_table.item(row, 1)
            device_id = (
                id_item.data(Qt.UserRole) if id_item and id_item.data(Qt.UserRole)
                else text(0)
            )
            associated = bool(column)
            mappings.append(MappingConfig(
                device_id=device_id,
                column=column,
                header=header,
                scale=float(text(4) or "1"),
                offset=float(text(5) or "0"),
                blank=text(6) or "error",
            ))
        new = copy.deepcopy(self.cfg)
        new.ports = ports
        new.devices = devices
        new.excel.mappings = mappings
        new.safety.on_failure = str(self.failure_combo.currentData() or "shut_all")
        new.crash_policy = str(self.crash_combo.currentData() or "zero")
        new.ui_scale_mode = str(self.scale_mode.currentData() or "auto")
        new.ui_scale = float(self.scale_value.value())
        new.safety.poll_interval_ms = self.poll_ms.value()
        new.safety.ramp_seconds = self.ramp.value()
        new.safety.verify_tolerance = self.tolerance.value()
        new.safety.hard_shut = True
        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()
        new.ui_trend_window_s = float(self.trend_window.value())
        return new



class AboutDialog(MacDialog):
    """What this console is, where its data lives, and what it is not."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..config import app_data_dir

        self.setWindowTitle("关于")
        self.setModal(True)
        self.setMinimumWidth(580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 16)
        layout.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        mark = QLabel()
        mark.setPixmap(icon("about", "#316CF4", 34).pixmap(34, 34))
        head.addWidget(mark, 0, Qt.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel(APP_TITLE)
        name.setStyleSheet(
            "font-size:17px; font-weight:700; color:#101828;")
        titles.addWidget(name)
        version = QLabel("版本 " + __version__)
        version.setStyleSheet("font-size:12px; color:#667085;")
        titles.addWidget(version)
        head.addLayout(titles, 1)
        layout.addLayout(head)

        purpose = QLabel(
            "按 Excel 工况表逐个下发设定值到多台质量流量控制器，"
            "并在每次下发后回读确认。")
        purpose.setWordWrap(True)
        purpose.setStyleSheet("font-size:12.5px; color:#344054;")
        layout.addWidget(purpose)

        data_dir = app_data_dir()
        info = QFrame()
        info.setStyleSheet(
            "QFrame { background:#F8FAFC; border:1px solid #EAECF0;"
            " border-radius:9px; }")
        info_box = QVBoxLayout(info)
        info_box.setContentsMargins(14, 11, 14, 11)
        info_box.setSpacing(5)
        for label, value in (
            ("配置与日志", str(data_dir)),
            ("Excel 备份", str(data_dir / "excel-backups")),
        ):
            line = QHBoxLayout()
            line.setSpacing(8)
            tag = QLabel(label)
            tag.setStyleSheet("font-size:11.5px; color:#667085; border:none;")
            tag.setFixedWidth(76)
            line.addWidget(tag)
            path = QLabel(value)
            path.setStyleSheet(
                "font-size:11.5px; color:#1D2939; border:none;")
            path.setTextInteractionFlags(Qt.TextSelectableByMouse)
            path.setWordWrap(True)
            # A wrapped label reports a height for its narrowest width, which
            # made the whole card 200 px tall.  Pin a usable width instead.
            path.setMinimumWidth(420)
            path.setToolTip(value)
            line.addWidget(path, 1)
            info_box.addLayout(line)
        open_btn = QPushButton("打开文件夹")
        open_btn.setFixedHeight(28)
        open_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir))))
        row = QHBoxLayout()
        row.addWidget(open_btn)
        row.addStretch(1)
        info_box.addLayout(row)
        layout.addWidget(info)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("关闭")
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class FlatMessageDialog(MacDialog):
    """Small, flat message dialog without native warning icons."""

    def __init__(self, parent, title: str, message: str,
                 tone: str = "error"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        accent = QFrame()
        accent.setFixedHeight(3)
        accent.setStyleSheet(
            f"background:{'#D92D20' if tone == 'error' else '#DC6803'};"
            "border-radius:1px;"
        )
        layout.addWidget(accent)
        heading = QLabel(title)
        heading.setStyleSheet(
            "font-size:17px; font-weight:700; color:#101828;"
        )
        layout.addWidget(heading)
        body = QLabel(message)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body.setStyleSheet(
            "font-size:12px; color:#475467; line-height:1.5;"
        )
        layout.addWidget(body)
        footer = QHBoxLayout()
        footer.addStretch(1)
        ok = QPushButton("知道了")
        ok.setObjectName("primary")
        ok.setMinimumWidth(92)
        ok.clicked.connect(self.accept)
        footer.addWidget(ok)
        layout.addLayout(footer)
        self.setStyleSheet("""
            QDialog { background:#FFFFFF; }
            QPushButton#primary {
                background:#316CF4; color:#FFFFFF; border:1px solid #316CF4;
                border-radius:7px; padding:7px 16px; font-weight:600;
            }
            QPushButton#primary:hover { background:#245FD8; }
        """)

    @classmethod
    def show_message(cls, parent, title: str, message: str,
                     tone: str = "error") -> None:
        cls(parent, title, message, tone).exec()


class PreviewHeader(QHeaderView):
    """Excel-like preview header: click a column header to import it."""

    selectionChanged = Signal(int, bool)

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self._selected: set[int] = set()
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setFixedHeight(36)

    def set_selected(self, selected: set[int]) -> None:
        self._selected = set(selected)
        self.viewport().update()

    def selected(self) -> set[int]:
        return set(self._selected)

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        selected = logical_index in self._selected
        painter.save()
        painter.fillRect(rect, QColor("#EAF2FF") if selected else QColor("#FFFFFF"))
        painter.setPen(QColor("#EEF2F6"))
        painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())
        size = 14
        box = QRectF(rect.left() + 8, rect.center().y() - size / 2,
                     size, size)
        draw_flat_check(painter, box, Qt.Checked if selected else Qt.Unchecked)
        text = self.model().headerData(
            logical_index, Qt.Horizontal, Qt.DisplayRole
        ) if self.model() else ""
        painter.setPen(QColor("#1D4ED8") if selected else QColor("#667085"))
        font = self.font()
        font.setBold(selected)
        painter.setFont(font)
        text_rect = rect.adjusted(30, 0, -6, 0)
        elided = painter.fontMetrics().elidedText(
            str(text or ""), Qt.ElideRight, max(10, text_rect.width())
        )
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            index = self.logicalIndexAt(event.position().toPoint())
            if index >= 0:
                checked = index not in self._selected
                if checked:
                    self._selected.add(index)
                else:
                    self._selected.discard(index)
                self.viewport().update()
                self.selectionChanged.emit(index, checked)
                event.accept()
                return
        super().mousePressEvent(event)


class ExcelImportDialog(MacDialog):
    """Flat Excel preview: inspect actual rows and click headers to import."""

    PREVIEW_ROWS = 80

    def __init__(self, data: WorkbookData, initial: dict[str, set[str]] | None = None,
                 parent=None):
        super().__init__(parent)
        self.data = data
        self.selected_columns: dict[str, set[str]] = {}
        self._headers: dict[str, PreviewHeader] = {}
        self._tables: dict[str, QTableWidget] = {}
        self._inherit = False
        self._overridden: set[str] = set()
        self.setWindowTitle("导入 Excel — 预览与选择列")
        self.resize(1120, 700)
        self.setStyleSheet(self._style())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(7)
        path_row = QHBoxLayout()
        path_label = QLabel(data.path)
        path_label.setObjectName("importPath")
        path_label.setWordWrap(True)
        path_row.addWidget(path_label, 1)
        note = QLabel(f"预览前 {self.PREVIEW_ROWS} 行")
        note.setObjectName("importNote")
        path_row.addWidget(note, 0, Qt.AlignBottom)
        layout.addLayout(path_row)

        self.stack = QStackedWidget()
        self.sheet_tabs = QTabBar()
        self.sheet_tabs.setExpanding(False)
        self.sheet_tabs.setUsesScrollButtons(True)
        self.sheet_tabs.setDrawBase(False)
        for sheet in data.sheets:
            page, header, table = self._build_sheet(sheet, initial)
            self._headers[sheet] = header
            self._tables[sheet] = table
            self.stack.addWidget(page)
            self.sheet_tabs.addTab(sheet)
        self.sheet_tabs.currentChanged.connect(self.stack.setCurrentIndex)
        tab_row = QHBoxLayout()
        tab_row.setContentsMargins(0, 0, 0, 0)
        tab_row.setSpacing(6)
        tab_row.addWidget(self.sheet_tabs)
        self.inherit_btn = QToolButton()
        self.inherit_btn.setText("")
        self.inherit_btn.setObjectName("inheritButton")
        self.inherit_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.inherit_btn.setIcon(icon("inherit", "#667085", 16))
        self.inherit_btn.setIconSize(QSize(16, 16))
        self.inherit_btn.setFixedSize(26, 26)
        self.inherit_btn.setAutoRaise(True)
        self.inherit_btn.setCheckable(True)
        self.inherit_btn.setToolTip(
            "自动继承列：勾选后，为设备选择来源列时自动读取该列表头声明的"
            "气体与单位"
        )
        self.inherit_btn.toggled.connect(self._on_inherit_toggled)
        tab_row.addWidget(self.inherit_btn)
        tab_row.addStretch(1)
        layout.addLayout(tab_row)
        layout.addWidget(self.stack, 1)
        layout.addSpacing(10)

        actions = QHBoxLayout()
        self.sheet_all = QPushButton("当前表全选")
        self.sheet_none = QPushButton("当前表清空")
        self.all_all = QPushButton("全部全选")
        self.all_none = QPushButton("全部清空")
        self.sheet_all.clicked.connect(lambda: self._set_current(True))
        self.sheet_none.clicked.connect(lambda: self._set_current(False))
        self.all_all.clicked.connect(lambda: self._set_all(True))
        self.all_none.clicked.connect(lambda: self._set_all(False))
        for button in (self.sheet_all, self.sheet_none, self.all_all, self.all_none):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self._apply)
        footer.addWidget(cancel)
        footer.addWidget(self.apply_btn)
        layout.addLayout(footer)
        self._update_apply_state()

    @staticmethod
    def _style() -> str:
        return """
            QDialog { background: #F6F8FB; }
            QLabel#importPath { font-size: 11px; color: #98A2B3; }
            QLabel#importNote { font-size: 10.5px; color: #B0B8C4; }
            QTableWidget#importPreview {
                background: #FFFFFF; border: none;
                gridline-color: #EEF2F6;
                selection-background-color: #EAF2FF; selection-color: #101828;
            }
            QTableWidget#importPreview QHeaderView::section {
                background: #FFFFFF; color: #475467; border: none;
                border-bottom: 1px solid #EEF2F6; padding: 4px 6px;
            }
            QTabBar { background: transparent; }
            QTabBar::tab {
                background: #F2F4F7; color: #667085; padding: 8px 16px;
                border: none; border-bottom: 2px solid transparent;
                border-radius: 0; font-size: 12px; margin-right: 2px;
            }
            QTabBar::tab:hover { background: #EAF0F7; color: #344054; }
            QTabBar::tab:selected {
                color: #101828; font-weight: 600;
                background: #FFFFFF;
                border-bottom: 2px solid #316CF4;
                margin-bottom: -1px;
            }
            QToolButton#inheritButton {
                border: none; background: transparent; padding: 0;
                margin: 0;
            }
            QToolButton#inheritButton:hover {
                background: #F2F4F7; border-radius: 4px;
            }
            QScrollArea#importColumnScroll {
                border: none; background: #FFFFFF;
            }
            QPushButton#primary {
                background: #316CF4; color: #FFFFFF; border: 1px solid #316CF4;
            }
            QPushButton#primary:hover { background: #245FD8; }
            QPushButton#primary:disabled { background: #D0D5DD; border-color: #D0D5DD; }
        """

    def _build_sheet(self, sheet: str, initial: dict[str, set[str]] | None):
        headers = list(self.data.headers.get(sheet, []) or [])
        if not headers:
            headers = [""]
        selected_letters = initial.get(sheet, set()) if initial is not None else set()
        selected_indexes = {
            index for index in range(len(headers))
            if get_column_letter(index + 1).upper() in {
                str(letter).upper() for letter in selected_letters
            }
        }
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(0)
        table = QTableWidget()
        table.setObjectName("importPreview")
        use_rounded_scrollbars(table)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setShowGrid(True)
        table.setAlternatingRowColors(False)
        table.setWordWrap(False)
        table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        table._shift_wheel = ShiftWheelFilter(table)
        table.viewport().installEventFilter(table._shift_wheel)
        table.setColumnCount(len(headers))
        header = PreviewHeader(table)
        table.setHorizontalHeader(header)
        table.setHorizontalHeaderLabels([
            f"{get_column_letter(index + 1)}  {header.strip() or '（空表头）'}"
            for index, header in enumerate(headers)
        ])
        conditions = [c for c in self.data.conditions if c.sheet == sheet]
        preview_rows = conditions[:self.PREVIEW_ROWS]
        table.setRowCount(len(preview_rows))
        table.setVerticalHeaderLabels([
            str(c.source_row) for c in preview_rows
        ])
        for r, cond in enumerate(preview_rows):
            for c in range(len(headers)):
                letter = get_column_letter(c + 1)
                value = cond.source_values.get(letter)
                text = "" if value is None else " ".join(str(value).split())
                table.setItem(r, c, QTableWidgetItem(text))
        table.verticalHeader().setDefaultSectionSize(24)
        table.horizontalHeader().setFixedHeight(36)
        table.setCurrentCell(-1, -1)
        table.clearSelection()
        table.setFocusPolicy(Qt.NoFocus)
        for c, source_header in enumerate(headers):
            width = max(92, min(190, 8 * max(4, len(source_header)) + 76))
            table.setColumnWidth(c, width)
        header.set_selected(selected_indexes)
        header.selectionChanged.connect(
            lambda index, checked, table=table, header=header, sheet=sheet:
            self._on_column_toggled(sheet, table, header, index, checked)
        )
        for c in range(len(headers)):
            self._tint_column(table, c, c in selected_indexes)
        pv.addWidget(table, 1)
        return page, header, table

    @staticmethod
    def _tint_column(table: QTableWidget, column: int, selected: bool) -> None:
        for row in range(table.rowCount()):
            item = table.item(row, column)
            if item is None:
                continue
            item.setForeground(QColor("#344054" if selected else "#98A2B3"))
            item.setBackground(QColor("#FFFFFF" if selected else "#F8FAFC"))

    def _on_column_toggled(self, sheet: str, table: QTableWidget,
                           header: PreviewHeader, index: int, checked: bool) -> None:
        self._tint_column(table, index, checked)
        self._update_apply_state()
        if self._inherit:
            first = self.data.sheets[0]
            if sheet != first:
                self._overridden.add(sheet)
            else:
                self._propagate_inherit()
            self._update_inherit_state()

    def _set_sheet_selection(self, sheet: str, selected: set[int]) -> None:
        header = self._headers[sheet]
        table = self._tables[sheet]
        header.set_selected(set(selected))
        for col in range(table.columnCount()):
            self._tint_column(table, col, col in selected)
        self._update_apply_state()

    def _propagate_inherit(self) -> None:
        if not self._inherit or not self.data.sheets:
            return
        first = self.data.sheets[0]
        base = set(self._headers[first].selected())
        for sheet in self.data.sheets[1:]:
            if sheet in self._overridden:
                continue
            self._set_sheet_selection(sheet, base)

    def _on_inherit_toggled(self, enabled: bool) -> None:
        self._inherit = bool(enabled)
        overridden = set(self._overridden)
        self._overridden.clear()
        if self._inherit:
            self._propagate_inherit()
        else:
            for sheet in self.data.sheets[1:]:
                if sheet in overridden:
                    continue
                self._set_sheet_selection(sheet, set())
        self._update_inherit_state()

    def _update_inherit_state(self) -> None:
        if not hasattr(self, "inherit_btn"):
            return
        button = self.inherit_btn
        button.blockSignals(True)
        if self._inherit and self._overridden:
            button.setChecked(True)
            button.setIcon(icon("inherit", "#B54708", 16))
            button.setToolTip("部分继承")
        elif self._inherit:
            button.setChecked(True)
            button.setIcon(icon("inherit", "#175CD3", 16))
            button.setToolTip("自动继承已开启")
        else:
            button.setChecked(False)
            button.setIcon(icon("inherit", "#667085", 16))
            button.setToolTip("自动继承已关闭")
        button.blockSignals(False)

    def _set_current(self, checked: bool) -> None:
        index = self.sheet_tabs.currentIndex()
        if index < 0 or index >= len(self.data.sheets):
            return
        sheet = self.data.sheets[index]
        header = self._headers[sheet]
        table = self._tables[sheet]
        selected = set(range(table.columnCount())) if checked else set()
        self._set_sheet_selection(sheet, selected)
        if self._inherit:
            if sheet != self.data.sheets[0]:
                self._overridden.add(sheet)
            else:
                self._propagate_inherit()
            self._update_inherit_state()

    def _set_all(self, checked: bool) -> None:
        for sheet in self._headers:
            table = self._tables[sheet]
            selected = set(range(table.columnCount())) if checked else set()
            self._set_sheet_selection(sheet, selected)
        if self._inherit and self.data.sheets:
            self._overridden = set(self.data.sheets[1:])
            self._update_inherit_state()

    def _update_apply_state(self) -> None:
        has = any(header.selected() for header in self._headers.values())
        self.apply_btn.setEnabled(has)

    def _apply(self) -> None:
        self.selected_columns = {
            sheet: {
                get_column_letter(index + 1)
                for index in header.selected()
            }
            for sheet, header in self._headers.items()
        }
        self.accept()




from .theme import draw_flat_check  # noqa: E402  (shared flat checkbox visual)


class HeaderCheckBox(QWidget):
    """Small flat checkbox used in the scan table header (no label)."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = Qt.Unchecked
        self.setFixedSize(16, 16)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("全选 / 全不选")

    def set_state(self, state: Qt.CheckState) -> None:
        if state != self._state:
            self._state = state
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        draw_flat_check(painter, QRectF(0.5, 0.5, 15, 15), self._state)
        painter.end()


class DeviceScanDialog(MacDialog):
    """Discover read-only Alicat devices before opening a control session."""

    HEADERS = ["连接", "串口", "描述", "Unit", "气体", "压力", "温度", "流量", "设定", "精度", "固件", "控制", "型号/序列", "状态"]

    def __init__(self, cfg: AppConfig, demo: bool = False, parent=None,
                 known_devices: list[DiscoveredDevice] | None = None,
                 connected_ports: set[str] | None = None,
                 embedded: bool = False,
                 tool: bool = False):
        super().__init__(parent, embedded=embedded, tool=tool)
        self.cfg = cfg
        self.demo = demo
        self.worker: DiscoveryWorker | None = None
        self.result = DiscoveryResult()
        self.selected_devices: list = []
        self._known_devices = list(known_devices or [])
        self._connected_ports = set(connected_ports or set())
        self._closing = False
        self._row_checks: list[HeaderCheckBox] = []
        self.setWindowTitle("扫描设备 — 串口 / Alicat 流量计")
        self.resize(1120, 620)
        self.setMinimumSize(1120, 620)
        self.setModal(True)
        # The platform briefly maps a default native frame before the final
        # one.  Keep this dialog fully transparent until exec() has shown the
        # final window, so that pre-frame cannot paint anything.
        # Keep the native window off-screen until exec() has applied the final
        # size and cleared this attribute; otherwise Windows maps a default
        # tiny titled frame for one frame on the scan click.

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.progress = QLabel("准备扫描…")
        self.progress.setStyleSheet(
            "font-size:13px; font-weight:600; color:#175CD3;")
        top.addWidget(self.progress, 1)
        self.title = QLabel("可直接扫描，不需要先连接设备")
        # The macOS chrome already shows the window title; a second big
        # heading inside the body would repeat it.
        self.title.setVisible(False)
        self.title.setStyleSheet("font-size:14px; font-weight:600; color:#101828;")
        top.addWidget(self.title)
        top.addStretch(1)
        # Only demo needs a badge here; "只读扫描" described the protocol, not a
        # mode the operator can act on, and it read like a second button.
        self.demo_label = QLabel("演示模式", self)
        self.demo_label.setStyleSheet(
            "font-size:10.5px; color:#175CD3; background:#EFF8FF;"
            "border-radius:7px; padding:3px 8px;"
        )
        top.addWidget(self.demo_label)
        # Set visibility only after the label has a parent/layout owner: a
        # parentless QLabel made visible first would briefly map as its own
        # top-level 65x21 window on the scan click.
        self.demo_label.setVisible(bool(demo))
        self.scan_action_btn = QPushButton("重新扫描")
        self.scan_action_btn.setMinimumWidth(116)
        self.scan_action_btn.clicked.connect(self._toggle_scan)
        top.addWidget(self.scan_action_btn)
        layout.addLayout(top)

        help_label = QLabel(
            '<span style="color:#475467;">扫描所有串口的 Unit A–Z，读取气体、'
            'P/T、流量、固件与控制变量。<br></span>'
            '<span style="color:#475467;">勾选需要<b>连接</b>的设备，取消勾选需要'
            '<b>断开</b>的设备；</span>'
            '<span style="color:#1D4ED8; font-weight:600;">点击“应用连接”</span>'
            '<span style="color:#475467;">会自动连接已勾选的、断开未勾选的。</span>'
        )
        help_label.setTextFormat(Qt.RichText)
        help_label.setWordWrap(True)
        help_label.setStyleSheet("font-size:10.5px; color:#475467;")
        help_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 0)
        self.scan_bar.setTextVisible(False)
        self.scan_bar.setFixedHeight(6)
        self.scan_bar.setVisible(False)
        layout.addWidget(self.scan_bar)
        self._scan_progress = ""
        self._scan_pulse = 0
        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(420)
        self._scan_timer.timeout.connect(self._pulse_scan_status)

        self.table = QTableWidget(0, len(self.HEADERS))
        # The operator's rule for this table: rows only, no vertical rules.
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 54)
        self.header_check = HeaderCheckBox(header)
        self.header_check.clicked.connect(self._toggle_all_from_header)
        header.geometriesChanged.connect(self._position_header_check)
        header.sectionResized.connect(lambda *_: self._position_header_check())
        self._update_header_check()
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        for col in (5, 6, 7, 8, 9, 10, 11):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(12, QHeaderView.Interactive)
        self.table.setColumnWidth(12, 150)
        header.setSectionResizeMode(13, QHeaderView.Stretch)
        self.table.setMinimumHeight(300)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(help_label, 1)
        self.connect_btn = QPushButton("应用连接")
        self.connect_btn.setObjectName("primary")
        self.connect_btn.setEnabled(False)
        self.connect_btn.clicked.connect(self.accept)
        bottom.addWidget(self.connect_btn)
        layout.addLayout(bottom)

        QTimer.singleShot(0, self._position_header_check)
        # Same first-show path as Settings / Diagnostics: do not attach the
        # chrome in the constructor and do not recreate or resize the native
        # window in exec().  This dialog was the only one doing both, which is
        # why only this window could surface a 200x110 pre-frame.

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not getattr(self, '_scan_started', False):
            self._scan_started = True
            QTimer.singleShot(180, self, self.rescan)

    def _toggle_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.reject()
        else:
            self.rescan()

    def rescan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self._closing = False
        self._scan_progress = "正在扫描串口与 Unit A–Z"
        self._scan_pulse = 0
        self._scan_timer.start()
        self.title.setText("正在扫描设备…")
        self.progress.setStyleSheet(
            "font-size:13px; font-weight:600; color:#175CD3;"
        )
        self.scan_bar.setVisible(True)
        self.scan_bar.setRange(0, 0)
        self.scan_action_btn.setText("取消扫描")
        self.scan_action_btn.setEnabled(True)
        self.table.setRowCount(0)
        self._row_checks = []
        self.result = DiscoveryResult()
        self.selected_devices = []
        self.connect_btn.setEnabled(False)
        self.progress.setText("正在扫描串口与 Unit A–Z…")
        self.worker = DiscoveryWorker(
            self.cfg, demo=self.demo, parent=self,
            skip_ports=self._connected_ports,
        )
        self.worker.progress.connect(self._on_scan_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.failed.connect(self.worker.deleteLater)
        self.worker.start()

    def _on_scan_progress(self, message: str) -> None:
        self._scan_progress = message.rstrip("….")
        self._scan_pulse = 0
        self._pulse_scan_status()

    def _pulse_scan_status(self) -> None:
        if not self.scan_bar.isVisible():
            return
        dots = "." * ((self._scan_pulse % 3) + 1)
        self.progress.setText(f"{self._scan_progress}{dots}")
        self._scan_pulse += 1

    def _stop_scan_ui(self) -> None:
        self._scan_timer.stop()
        self.scan_bar.setVisible(False)
        self.title.setText("扫描设备 — 串口 / Alicat 流量计")
        self.scan_action_btn.setText("重新扫描")
        self.scan_action_btn.setEnabled(True)

    def _on_failed(self, message: str) -> None:
        if self._closing:
            return
        self.worker = None
        self._stop_scan_ui()
        self.progress.setText(f"扫描失败：{message}")
        self.progress.setStyleSheet(
            "font-size:12px; font-weight:600; color:#C0322F;"
        )

    def _on_finished(self, result) -> None:
        if self._closing:
            return
        self.worker = None
        self._stop_scan_ui()
        self._merge_known(result)
        self.result = result
        self.table.setRowCount(0)
        self._row_checks = []
        for device in result.devices:
            row = self.table.rowCount()
            self.table.insertRow(row)
            check = QTableWidgetItem("")
            check.setFlags(check.flags() & ~Qt.ItemIsUserCheckable)
            self.table.setItem(row, 0, check)
            state = "已连接" if device.connected else "未连接"
            if device.status:
                state += " · " + ", ".join(device.status)
            values = [
                device.port, device.description, device.unit_id, device.gas,
                self._num(device.pressure), self._num(device.temperature),
                self._num(device.mass_flow), self._num(device.setpoint),
                f"{device.decimals} 位",
                device.firmware, device.control, device.manufacturer,
                state,
            ]
            for col, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                if col == 12:
                    item.setToolTip(device.manufacturer or device.raw or "")
                if col == 13:
                    item.setToolTip(device.raw or "")
                self.table.setItem(row, col, item)
            self._add_row_check(row, device.selected)
            self.table.setRowHeight(row, 28)
        self._update_header_check()
        self._position_header_check()
        self.table.setColumnWidth(0, 54)
        self.connect_btn.setEnabled(bool(result.devices))
        cancelled = any("取消" in issue for issue in result.issues)
        self.progress.setText(
            ("扫描已取消。" if cancelled else
             f"扫描完成：{len(result.ports)} 个串口，发现 {len(result.devices)} 台 Alicat")
            + (f"；{len(result.issues)} 个串口无法打开"
               if result.issues and not cancelled else "")
        )
        self.progress.setStyleSheet(
            "font-size:12px; font-weight:600; color:#475467;"
        )
        if not result.devices:
            self.progress.setToolTip("\n".join(result.issues))

    @staticmethod
    def _num(value) -> str:
        return "—" if value is None else f"{value:.3g}"

    def _merge_known(self, result: DiscoveryResult) -> None:
        by_key = {
            (str(device.port).strip().upper(), str(device.unit_id).strip().upper()): device
            for device in result.devices
        }
        for known in self._known_devices:
            key = (known.port.strip().upper(), known.unit_id.strip().upper())
            current = by_key.get(key)
            if current is None:
                result.devices.append(known)
                by_key[key] = known
                continue
            current.connected = known.connected
            if known.connected:
                current.selected = True
            if known.gas:
                current.gas = known.gas
            for attr in ("pressure", "temperature", "mass_flow", "setpoint",
                         "firmware", "control", "manufacturer", "decimals"):
                value = getattr(known, attr)
                if value not in (None, "", 4):
                    setattr(current, attr, value)
            if known.raw and not current.raw:
                current.raw = known.raw

    def _position_header_check(self) -> None:
        if not hasattr(self, "header_check"):
            return
        header = self.table.horizontalHeader()
        x = header.sectionViewportPosition(0)
        if x < 0:
            self.header_check.hide()
            return
        width = 16
        height = 16
        left = x + max(0, (header.sectionSize(0) - width) // 2)
        # The row checkbox sits in a centred layout cell; the header must use
        # the same centre or it reads one or two pixels to the right.
        top = max(0, (header.height() - height) // 2)
        self.header_check.setGeometry(left, top, width, height)
        self.header_check.show()
        self.header_check.raise_()

    def _toggle_all_from_header(self) -> None:
        self._set_all(not self._all_checked())

    def _add_row_check(self, row: int, checked: bool) -> None:
        cell = QWidget(self.table)
        cell.setStyleSheet("background:transparent;")
        lay = QHBoxLayout(cell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(Qt.AlignCenter)
        box = HeaderCheckBox(cell)
        box.setToolTip("勾选此设备")
        box.set_state(Qt.Checked if checked else Qt.Unchecked)
        box.clicked.connect(lambda row=row: self._toggle_row(row))
        lay.addWidget(box)
        self.table.setCellWidget(row, 0, cell)
        self._row_checks.append(box)

    def _toggle_row(self, row: int) -> None:
        if not 0 <= row < len(self._row_checks):
            return
        box = self._row_checks[row]
        box.set_state(
            Qt.Unchecked if box._state == Qt.Checked else Qt.Checked
        )
        self._update_header_check()

    def _all_checked(self) -> bool:
        return bool(self._row_checks) and all(
            box._state == Qt.Checked for box in self._row_checks
        )

    def _update_header_check(self) -> None:
        rows = len(self._row_checks)
        checked = sum(1 for box in self._row_checks if box._state == Qt.Checked)
        if rows == 0 or checked == 0:
            state = Qt.Unchecked
        elif checked == rows:
            state = Qt.Checked
        else:
            state = Qt.PartiallyChecked
        item = self.table.horizontalHeaderItem(0)
        if item is not None:
            item.setText("")
            item.setToolTip("点击表头全选 / 全不选")
        if hasattr(self, "header_check"):
            self.header_check.set_state(state)

    def _set_all(self, checked: bool) -> None:
        for box in self._row_checks:
            box.set_state(Qt.Checked if checked else Qt.Unchecked)
        self._update_header_check()

    def choose_selected(self) -> None:
        self.selected_devices = []
        for row, device in enumerate(self.result.devices):
            if row < len(self._row_checks) and self._row_checks[row]._state == Qt.Checked:
                self.selected_devices.append(device)

    def accept(self) -> None:
        # Ticking means connect, leaving a device unticked means disconnect.
        # Ticking nothing is therefore a real request: disconnect everything
        # and give the serial ports back, which is what an operator needs when
        # another program has to take them.
        self.choose_selected()
        self.disconnect_all = not self.selected_devices
        super().accept()

    def _cancel_running_scan(self) -> bool:
        worker = self.worker
        if worker is None or not worker.isRunning():
            return True
        self._closing = True
        self.scan_action_btn.setEnabled(False)
        self.progress.setText("正在取消扫描…")
        self.progress.setStyleSheet(
            "font-size:13px; font-weight:600; color:#B54708;"
        )
        worker.cancel()
        # Never make closing depend on a serial driver returning.  If the
        # worker is still inside a bounded serial read, detach it from the
        # dialog and let it finish in the background; the dialog itself can
        # close immediately and deterministically.
        worker.wait(180)
        if worker.isRunning():
            app = QApplication.instance()
            try:
                worker.progress.disconnect()
                worker.finished.disconnect()
                worker.failed.disconnect()
            except (RuntimeError, TypeError):
                pass
            if app is not None:
                worker.setParent(app)
            worker.finished.connect(worker.deleteLater)
            worker.failed.connect(worker.deleteLater)
        self.worker = None
        self._scan_timer.stop()
        self.scan_bar.setVisible(False)
        return True

    def reject(self) -> None:
        if not self._cancel_running_scan():
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if not self._cancel_running_scan():
            event.ignore()
            return
        super().closeEvent(event)


from .diagnostics_dialog import DiagnosticsDialog  # noqa: E402
