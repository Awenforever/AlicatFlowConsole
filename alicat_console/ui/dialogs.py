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
    QApplication, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QProgressBar,
    QPushButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTabBar, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget, QComboBox, QSpinBox,
    QDoubleSpinBox, QLineEdit, QListWidget, QListWidgetItem,
)

from .. import __version__
from ..config import config_as_json, save_config, validate_config
from ..discovery import DiscoveredDevice, DiscoveryResult, DiscoveryWorker
from openpyxl.utils import get_column_letter

from ..models import AppConfig, DeviceConfig, MappingConfig, PortConfig, WorkbookData
from ..protocol import gas_matches
from ..transport import list_serial_port_info
from .components import ShiftWheelFilter, use_rounded_scrollbars
from .icons import icon
from .theme import POPUP_STYLE, device_color, tint


def _item(text: Any, editable: bool = True) -> QTableWidgetItem:
    item = QTableWidgetItem("" if text is None else str(text))
    if not editable:
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    return item


class ExitConfirmDialog(QDialog):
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


class ExcelFileDialog(QDialog):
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
        self.type_combo = QComboBox()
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
            item = QListWidgetItem(icon("folder", self.QUICK_ICON, 16), label)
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
            item = QListWidgetItem(icon("drive", self.DRIVE_ICON, 16), label)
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
                glyph, color = "folder", self.QUICK_ICON
            elif suffix in (".xlsx", ".xlsm"):
                glyph, color = "excel", "#12B76A"
            else:
                glyph, color = "file", "#98A2B3"
            item = QListWidgetItem(icon(glyph, color, 16), entry.name)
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
        if (m.enabled and m.associated and m.column == column
                and m.device_id != device_id):
            return m.device_id
    return None

class SettingsDialog(QDialog):
    reset_buffers_requested = Signal()

    def __init__(self, cfg: AppConfig,
                 available_columns: list[tuple[str, str]] | None = None,
                 parent=None, stats_provider=None):
        super().__init__(parent)
        self._stats_provider = stats_provider
        self.setWindowTitle("设置 — 设备、串口、Excel 映射")
        self.resize(1080, 740)
        self.cfg = copy.deepcopy(cfg)
        self.available_columns = available_columns or [
            (m.column, m.header or m.column) for m in self.cfg.excel.mappings
        ]
        self.updated = False

        tabs = QTabWidget(self)
        tabs.addTab(self._build_devices(), "设备")
        tabs.addTab(self._build_ports(), "串口")
        tabs.addTab(self._build_excel(), "Excel / 映射")
        tabs.addTab(self._build_safety(), "安全")
        tabs.addTab(self._build_display(), "显示")
        tabs.addTab(self._build_runtime(), "运行状态")

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        note = QLabel(
            "提示：Unit ID、COM、量程、单位必须与设备面板/FlowVision 一致。"
            "程序不会自动修改设备配置。"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#666;")
        layout.addWidget(note)
        layout.addWidget(buttons)
        for combo in self.findChildren(QComboBox):
            combo.view().setStyleSheet(POPUP_STYLE)

    # ------------------------------------------------------------------
    def _build_runtime(self) -> QWidget:
        """Live memory and buffer state, plus the operator's reset switch."""
        page = QWidget(self)
        column = QVBoxLayout(page)
        column.setContentsMargins(16, 16, 16, 16)
        column.setSpacing(10)
        stats = (self._stats_provider or (lambda: {}))()
        rows = [
            ("当前内存", f"{stats.get('memory_mb', 0):.0f} MB"
             f"（工作集 {stats.get('working_set_mb', 0):.0f} MB）"),
            ("本次峰值", f"{stats.get('peak_mb', 0):.0f} MB"),
            ("内存状态", {"ok": "正常", "warn": "偏高（已降频）",
                          "shed": "过高（已停止曲线采集）",
                          "exit": "超限"}.get(stats.get("level"), "正常")),
            ("曲线点数", f"{stats.get('trend_points', 0)} 点"),
            ("日志条数", f"{stats.get('log_rows', 0)} 行"),
            ("轮询周期", f"{stats.get('poll_ms', 0)} ms"),
        ]
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        for row, (label, value) in enumerate(rows):
            key = QLabel(label)
            key.setStyleSheet("color:#667085; font-size:11px;")
            val = QLabel(str(value))
            val.setStyleSheet(
                "color:#101828; font-size:12px;"
                " font-family:'Cascadia Mono','Consolas',monospace;"
            )
            grid.addWidget(key, row, 0)
            grid.addWidget(val, row, 1)
        grid.setColumnStretch(2, 1)
        column.addLayout(grid)
        hint = QLabel(
            "超过 1.5 GB 记一条告警并把轮询降到 1 Hz；超过 2.5 GB 停止曲线采集"
            "并裁剪缓存；超过 3 GB 写入诊断文件后退出。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#98A2B3; font-size:10.5px;")
        column.addWidget(hint)
        reset = QPushButton("重置缓冲", page)
        reset.setToolTip("清空曲线历史与日志视图，内存状态回到正常")
        reset.clicked.connect(self.reset_buffers_requested.emit)
        row_box = QHBoxLayout()
        row_box.addWidget(reset)
        row_box.addStretch(1)
        column.addLayout(row_box)
        column.addStretch(1)
        return page

    def _build_devices(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        top = QHBoxLayout()
        add = QPushButton("添加设备")
        remove = QPushButton("删除设备")
        top.addWidget(add)
        top.addWidget(remove)
        top.addStretch(1)
        layout.addLayout(top)

        self.device_table = QTableWidget(0, 11)
        use_rounded_scrollbars(self.device_table)
        self.device_table.setHorizontalHeaderLabels([
            "内部键", "显示名称", "气体", "端口", "Unit ID", "单位",
            "满量程", "最大设定", "管径 mm", "校验气体", "角色",
        ])
        self.device_table.verticalHeader().setVisible(False)
        self.device_table.setEditTriggers(
            QAbstractItemView.DoubleClicked
            | QAbstractItemView.EditKeyPressed
            | QAbstractItemView.AnyKeyPressed
        )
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
        layout.addWidget(self.device_table)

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
        info = QLabel(
            "设备数量按实际配置显示；新增/删除只改变软件配置，不会改设备。"
            "“内部键”由软件维护并已隐藏；对外请用显示名称和 Unit ID。"
            "每台设备在卡片上点列选择图标，再点左侧任意来源表头即可指定来源。"
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#666;")
        layout.addWidget(info)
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
        top = QHBoxLayout()
        add = QPushButton("添加串口")
        remove = QPushButton("删除选中")
        refresh = QPushButton("从系统刷新候选")
        top.addWidget(add)
        top.addWidget(remove)
        top.addWidget(refresh)
        top.addStretch(1)
        layout.addLayout(top)

        self.port_table = QTableWidget(len(self.cfg.ports), 6)
        self.port_table.setHorizontalHeaderLabels([
            "ID", "COM 口（留空=自动匹配）", "波特率", "VID", "PID", "USB 序列号",
        ])
        self.port_table.verticalHeader().setVisible(False)
        for row, p in enumerate(self.cfg.ports):
            self.port_table.setItem(row, 0, _item(p.id))
            self.port_table.setItem(row, 1, _item(p.port))
            self.port_table.setItem(row, 2, _item(p.baud))
            self.port_table.setItem(row, 3, _item(p.vid))
            self.port_table.setItem(row, 4, _item(p.pid))
            self.port_table.setItem(row, 5, _item(p.serial_number))
        self.port_table.resizeColumnsToContents()
        layout.addWidget(self.port_table)

        self.port_candidates = QTextEdit()
        use_rounded_scrollbars(self.port_candidates)
        self.port_candidates.setReadOnly(True)
        self.port_candidates.setMaximumHeight(170)
        self.port_candidates.setPlaceholderText("系统串口列表")
        layout.addWidget(self.port_candidates)

        def refresh_ports() -> None:
            infos = list_serial_port_info()
            lines = []
            for i in infos:
                lines.append(
                    f"{i['device']} | {i['description']} | "
                    f"VID:PID={i['vid']}:{i['pid']} | S/N={i['serial_number']} | {i['hwid']}"
                )
            self.port_candidates.setPlainText("\n".join(lines) or "没有找到串口")
        refresh.clicked.connect(refresh_ports)
        refresh_ports()

        def add_port() -> None:
            self.port_table.insertRow(self.port_table.rowCount())
            n = self.port_table.rowCount()
            self.port_table.setItem(n - 1, 0, _item(f"port{n}"))
            self.port_table.setItem(n - 1, 1, _item(""))
            self.port_table.setItem(n - 1, 2, _item("19200"))

        def remove_port() -> None:
            row = self.port_table.currentRow()
            if row >= 0:
                self.port_table.removeRow(row)

        add.clicked.connect(add_port)
        remove.clicked.connect(remove_port)
        return w

    def _build_excel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()
        self.layout_combo = QComboBox()
        self.layout_combo.addItem("自动识别（推荐）", "auto")
        self.layout_combo.addItem("分块表（blocked）", "blocked")
        self.layout_combo.addItem("扁平表（flat）", "flat")
        layout_index = self.layout_combo.findData(self.cfg.excel.layout)
        self.layout_combo.setCurrentIndex(max(0, layout_index))

        self.header_token = QLineEdit(self.cfg.excel.header_token)
        self.header_row = QSpinBox(); self.header_row.setRange(1, 10000); self.header_row.setValue(self.cfg.excel.header_row or 1)
        self.start_row = QSpinBox(); self.start_row.setRange(1, 100000); self.start_row.setValue(self.cfg.excel.data_start_row or 2)
        self.end_row = QSpinBox(); self.end_row.setRange(0, 200000); self.end_row.setValue(self.cfg.excel.data_end_row or 0)
        self.end_row.setSpecialValueText("自动")
        self.pressure_col = QLineEdit(self.cfg.excel.pressure_column)
        self.mixture_col = QLineEdit(self.cfg.excel.mixture_column)
        self.sequence_col = QLineEdit(self.cfg.excel.sequence_column)
        self.condition_col = QLineEdit(self.cfg.excel.condition_id_column)
        form.addRow("布局", self.layout_combo)
        form.addRow("表头标记", self.header_token)
        form.addRow("表头行（flat）", self.header_row)
        form.addRow("数据起始行（flat）", self.start_row)
        form.addRow("数据结束行（0=自动）", self.end_row)
        form.addRow("压力列", self.pressure_col)
        form.addRow("配比列", self.mixture_col)
        form.addRow("序号列", self.sequence_col)
        form.addRow("工况 ID 列（可选）", self.condition_col)
        layout.addLayout(form)

        self.mapping_table = QTableWidget(0, 7)
        self.mapping_table.setHorizontalHeaderLabels([
            "设备", "关联", "来源列", "表头文字", "倍率", "偏移", "空值策略",
        ])
        self.mapping_table.verticalHeader().setVisible(False)
        self.mapping_table.setWordWrap(False)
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
        layout.addWidget(QLabel(
            "列映射：只有勾选“关联”的设备才会读取该列并参与应用；"
            "未勾选的设备不会收到任何设定值。"
        ))
        layout.addWidget(self.mapping_table)
        note = QLabel(
            "J 列是 slpm；如果 N2 设备显示 SCCM，倍率填 1000。"
            "K 列若 A 表显示 SLPM，倍率填 0.001；若显示 SCCM，填 1。"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#666;")
        layout.addWidget(note)
        return w

    def _append_mapping_row(self, device_id: str,
                            mapping: MappingConfig | None = None) -> None:
        row = self.mapping_table.rowCount()
        self.mapping_table.insertRow(row)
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
        assoc_item.setCheckState(Qt.Checked if m.associated else Qt.Unchecked)
        assoc_item.setToolTip("勾选后才参与应用")
        self.mapping_table.setItem(row, 1, assoc_item)
        combo = QComboBox()
        choices = list(self.available_columns)
        if m.column not in [c[0] for c in choices]:
            choices.append((m.column, m.header or m.column))
        for letter, header in choices:
            combo.addItem(f"{letter} — {header}", letter)
        idx = combo.findData(m.column)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        combo.setToolTip(dict(self.available_columns).get(m.column, m.header))
        combo.setMinimumWidth(220)
        self.mapping_table.setCellWidget(row, 2, combo)
        self.mapping_table.setItem(row, 3, _item(m.header, False))
        self.mapping_table.setItem(row, 4, _item(m.scale))
        self.mapping_table.setItem(row, 5, _item(m.offset))
        self.mapping_table.setItem(row, 6, _item(m.blank))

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
        form = QFormLayout(w)
        self.gauge_tolerance = QDoubleSpinBox()
        self.gauge_tolerance.setRange(0.1, 50.0)
        self.gauge_tolerance.setDecimals(1)
        self.gauge_tolerance.setSuffix(" %")
        self.gauge_tolerance.setValue(self.cfg.ui_gauge_tolerance_pct)
        form.addRow("实际/设定容差", self.gauge_tolerance)
        self.trend_window = QSpinBox()
        self.trend_window.setRange(20, 300)
        self.trend_window.setSuffix(" 秒")
        self.trend_window.setValue(int(self.cfg.ui_trend_window_s))
        form.addRow("趋势时间窗口", self.trend_window)
        note = QLabel(
            "列表视图的满刻度是流量计满量程，不是设定值；设定值显示为游标。"
            "实际值在容差内使用设备身份色，容差外转为暗淡设备色，告警才用红色。"
            "网格视图的半圆仪表使用同一规则。"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#667085;")
        form.addRow(note)
        return w

    def _build_safety(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.failure_combo = QComboBox()
        self.failure_combo.addItems(["shut_all", "hold"])
        self.failure_combo.setCurrentText(self.cfg.safety.on_failure)
        self.poll_ms = QSpinBox(); self.poll_ms.setRange(100, 10000); self.poll_ms.setValue(self.cfg.safety.poll_interval_ms)
        self.ramp = QDoubleSpinBox(); self.ramp.setRange(0, 60); self.ramp.setDecimals(1); self.ramp.setValue(self.cfg.safety.ramp_seconds)
        self.tolerance = QDoubleSpinBox(); self.tolerance.setRange(0, 100); self.tolerance.setDecimals(3); self.tolerance.setValue(self.cfg.safety.verify_tolerance)
        self.hard_shut = QComboBox(); self.hard_shut.addItems(["否", "是"]); self.hard_shut.setCurrentText("是" if self.cfg.safety.hard_shut else "否")
        form.addRow("失败策略", self.failure_combo)
        form.addRow("轮询间隔 (ms)", self.poll_ms)
        form.addRow("斜坡时间 (s)", self.ramp)
        form.addRow("回读容差 (0=自动)", self.tolerance)
        form.addRow("Shut 时同时 HC 关阀", self.hard_shut)
        note = QLabel(
            "推荐：失败策略 shut_all；容差 0 表示自动取 max(0.01, 0.1% 量程)。"
            "HC 关阀后，下一次应用会自动发 C 取消 hold。"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#666;")
        form.addRow(note)
        return w

    # ------------------------------------------------------------------
    def accept(self) -> None:
        try:
            new = self._collect()
        except Exception as exc:
            QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}")
            return
        errors, _ = validate_config(new)
        if errors:
            QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10]))
            return
        self.cfg = new
        save_config(self.cfg)
        self.updated = True
        super().accept()

    def _collect(self) -> AppConfig:
        ports: list[PortConfig] = []
        for row in range(self.port_table.rowCount()):
            def text(col: int) -> str:
                item = self.port_table.item(row, col)
                return item.text().strip() if item else ""
            pid = text(0) or f"port{row + 1}"
            ports.append(PortConfig(
                id=pid,
                port=text(1),
                baud=int(float(text(2) or "19200")),
                vid=text(3), pid=text(4), serial_number=text(5),
            ))
        devices: list[DeviceConfig] = []
        for row in range(self.device_table.rowCount()):
            def text(col: int) -> str:
                item = self.device_table.item(row, col)
                return item.text().strip() if item else ""
            old = self.cfg.devices[row] if row < len(self.cfg.devices) else None
            devices.append(DeviceConfig(
                id=text(0) or (old.id if old else f"dev{row + 1}"),
                label=text(1),
                gas=text(2),
                port_id=text(3),
                unit_id=text(4).upper()[:1],
                unit=text(5).upper(),
                full_scale=float(text(6) or "0"),
                max_setpoint=float(text(7) or "0"),
                pipe_diameter_mm=float(text(8) or "0"),
                gas_check=text(9).lower() in ("是", "yes", "true", "1"),
                role=old.role if old else "unknown",
                notes=old.notes if old else "",
            ))
        mappings: list[MappingConfig] = []
        for row in range(self.mapping_table.rowCount()):
            def text(col: int) -> str:
                item = self.mapping_table.item(row, col)
                return item.text().strip() if item else ""
            combo = self.mapping_table.cellWidget(row, 2)
            column = combo.currentData() if isinstance(combo, QComboBox) else None
            column = str(column or text(2) or "A").upper()
            header = dict(self.available_columns).get(column, text(3))
            id_item = self.mapping_table.item(row, 0)
            assoc_item = self.mapping_table.item(row, 1)
            device_id = (
                id_item.data(Qt.UserRole) if id_item and id_item.data(Qt.UserRole)
                else text(0)
            )
            mappings.append(MappingConfig(
                device_id=device_id,
                column=column,
                header=header,
                scale=float(text(4) or "1"),
                offset=float(text(5) or "0"),
                blank=text(6) or "error",
                associated=bool(
                    assoc_item and assoc_item.checkState() == Qt.Checked
                ),
            ))
        new = copy.deepcopy(self.cfg)
        new.ports = ports
        new.devices = devices
        new.excel.layout = self.layout_combo.currentData() or "blocked"
        new.excel.header_token = self.header_token.text().strip() or "序号"
        new.excel.header_row = self.header_row.value()
        new.excel.data_start_row = self.start_row.value()
        new.excel.data_end_row = self.end_row.value() or None
        new.excel.pressure_column = self.pressure_col.text().strip().upper()
        new.excel.mixture_column = self.mixture_col.text().strip().upper()
        new.excel.sequence_column = self.sequence_col.text().strip().upper()
        new.excel.condition_id_column = self.condition_col.text().strip().upper()
        new.excel.mappings = mappings
        new.safety.on_failure = self.failure_combo.currentText()
        new.safety.poll_interval_ms = self.poll_ms.value()
        new.safety.ramp_seconds = self.ramp.value()
        new.safety.verify_tolerance = self.tolerance.value()
        new.safety.hard_shut = self.hard_shut.currentText() == "是"
        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()
        new.ui_trend_window_s = float(self.trend_window.value())
        return new


class DeviceConfigDialog(QDialog):
    """Direct per-device gas / unit / source-column settings (software only)."""

    def __init__(self, cfg: AppConfig, device: DeviceConfig,
                 mapping: MappingConfig | None,
                 available_columns: list[tuple[str, str]] | None = None,
                 snapshot=None, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.devices = [d for d in cfg.devices if d.enabled] or [device]
        self.device = copy.deepcopy(device)
        self.mapping = copy.deepcopy(mapping)
        # Every mapping, so the dialog can refuse a column another device owns.
        self.all_mappings = list(cfg.excel.mappings)
        self.available_columns = available_columns or []
        self.setWindowTitle(f"设备设置 — {device.label or device.id}")
        self.resize(620, 620)
        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)
        self.device_tabs = QTabBar()
        self.device_tabs.setObjectName("deviceTabs")
        self.device_tabs.setExpanding(False)
        for item in self.devices:
            self.device_tabs.addTab(item.label or item.id)
        self.device_tabs.setCurrentIndex(
            next((i for i, item in enumerate(self.devices)
                  if item.id == device.id), 0)
        )
        self.device_tabs.setVisible(len(self.devices) > 1)
        layout.addWidget(self.device_tabs)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(7)
        id_label = QLabel(device.id)
        id_label.setStyleSheet("color:#667085;")

        form.addRow("内部键（只读）", id_label)
        self.label_edit = QLineEdit(device.label)
        form.addRow("显示名称", self.label_edit)

        self.gas_combo = QComboBox()
        self.gas_combo.setEditable(True)
        gases = ["CH4", "C2H4", "N2", "Air", "CO2", "Ar", "H2", "O2", "He"]
        self.gas_combo.addItems(gases)
        self.gas_combo.setCurrentText(device.gas or "")
        form.addRow("软件期望气体", self.gas_combo)

        self.role_combo = QComboBox()
        for label, value in (("燃料", "fuel"), ("稀释气", "diluent"),
                             ("伴流气体", "coflow"), ("未分类", "unknown")):
            self.role_combo.addItem(label, value)
        idx = self.role_combo.findData((device.role or "unknown").lower())
        self.role_combo.setCurrentIndex(max(0, idx))
        self.role_combo.setToolTip("实验角色")
        form.addRow("实验角色", self.role_combo)

        self.unit_combo = QComboBox()
        self.unit_combo.setEditable(True)
        self.unit_combo.addItems(["SCCM", "SLPM", "SCCM", "SLPM", "LPM", "CCM"])
        self.unit_combo.setCurrentText(device.unit or "SCCM")
        form.addRow("单位", self.unit_combo)

        self.port_combo = QComboBox()
        for port in cfg.ports:
            self.port_combo.addItem(port.id, port.id)
        if device.port_id not in [cfg.ports[i].id for i in range(len(cfg.ports))]:
            self.port_combo.addItem(device.port_id, device.port_id)
        self.port_combo.setCurrentText(device.port_id)
        form.addRow("串口组", self.port_combo)

        self.unit_id_edit = QLineEdit(device.unit_id)
        self.unit_id_edit.setMaxLength(1)
        form.addRow("Unit ID", self.unit_id_edit)

        self.full_scale = QDoubleSpinBox()
        self.full_scale.setRange(0, 1e9)
        self.full_scale.setDecimals(3)
        self.full_scale.setValue(device.full_scale)
        form.addRow("满量程", self.full_scale)

        self.max_setpoint = QDoubleSpinBox()
        self.max_setpoint.setRange(0, 1e9)
        self.max_setpoint.setDecimals(3)
        self.max_setpoint.setValue(device.max_setpoint)
        form.addRow("最大设定", self.max_setpoint)

        self.pipe_diameter = QDoubleSpinBox()
        self.pipe_diameter.setRange(0, 1000)
        self.pipe_diameter.setDecimals(2)
        self.pipe_diameter.setSuffix(" mm")
        self.pipe_diameter.setValue(device.pipe_diameter_mm)
        self.pipe_diameter.setToolTip("0 表示不计算")
        form.addRow("管径", self.pipe_diameter)

        self.gas_check = QCheckBox()
        self.gas_check.setChecked(device.gas_check)
        self.gas_check.setCursor(Qt.PointingHandCursor)

        def sync_gas_check(checked: bool) -> None:
            self.gas_check.setText(
                ("✓  " if checked else "    ") + "应用前校验设备回读气体"
            )
            self.gas_check.setStyleSheet(
                "QCheckBox { border:none; background:transparent; padding:2px 0;"
                " font-size:11.5px; font-weight:%s; color:%s; }"
                "QCheckBox::indicator { width:0; height:0; margin:0; }"
                % ("900" if checked else "400",
                   "#175CD3" if checked else "#475467")
            )

        self.gas_check.toggled.connect(sync_gas_check)
        sync_gas_check(self.gas_check.isChecked())
        form.addRow("气体校验", self.gas_check)

        self.source_combo = QComboBox()
        choices = list(self.available_columns)
        if not choices:
            choices = [(chr(ord("A") + i), f"列 {chr(ord('A') + i)}")
                       for i in range(12)]
        current_col = mapping.column if mapping else ""
        if current_col and current_col not in [c[0] for c in choices]:
            choices.append((current_col, mapping.header if mapping else current_col))
        for letter, header in choices:
            self.source_combo.addItem(f"{letter} — {header}", letter)
        if current_col:
            idx = self.source_combo.findData(current_col)
            if idx >= 0:
                self.source_combo.setCurrentIndex(idx)
        self.source_combo.setToolTip("来源列")
        form.addRow("数据来源列", self.source_combo)

        self.scale = QDoubleSpinBox()
        self.scale.setRange(-1e9, 1e9)
        self.scale.setDecimals(6)
        self.scale.setValue(mapping.scale if mapping else 1.0)
        form.addRow("倍率", self.scale)
        self.offset = QDoubleSpinBox()
        self.offset.setRange(-1e9, 1e9)
        self.offset.setDecimals(6)
        self.offset.setValue(mapping.offset if mapping else 0.0)
        form.addRow("偏移", self.offset)

        self.blank_combo = QComboBox()
        # "previous" used to be offered here but the loader only understands
        # "hold"; the two now mean the same thing under one name.
        self.blank_combo.addItems(["error", "zero", "hold"])
        self.blank_combo.setItemText(2, "hold（沿用上一工况）")
        current = mapping.blank if mapping else "error"
        self.blank_combo.setCurrentText(
            "hold（沿用上一工况）" if current == "previous" else current
        )
        form.addRow("空值策略", self.blank_combo)
        layout.addLayout(form)

        info_lines = []
        if snapshot is not None:
            info_lines = [
                f"设备回读：气体 {snapshot.gas or '—'}，设定 {snapshot.setpoint} {device.unit}",
                f"实际 {snapshot.mass_flow}，体积 {snapshot.volumetric_flow}，"
                f"P {snapshot.pressure}，T {snapshot.temperature}",
                f"固件 {snapshot.firmware or '—'}，控制变量 {snapshot.control_variable or '—'}",
                f"状态 {', '.join(snapshot.status) if snapshot.status else '正常'}，"
                f"错误 {snapshot.error or '—'}",
            ]
        else:
            info_lines = ["尚未连接；连接后可在这里看到设备实际回读。"]
        self.info_label = QLabel("\n".join(info_lines))
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet(
            "color:#475467; background:#F8FAFC; border-radius:8px; padding:8px;"
        )
        layout.addWidget(self.info_label)

        note = QLabel(
            "这里只修改软件配置，不会写设备气体/单位/Unit ID。"
            "实际设备气体以回读为准；需要修改设备内部设置时，必须单独设计写命令并在真实设备上确认。"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#B54708; font-size:11px;")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for combo in self.findChildren(QComboBox):
            combo.view().setStyleSheet(POPUP_STYLE)
            combo.view().setFrameShape(QFrame.NoFrame)
        self.device_tabs.currentChanged.connect(self._switch_device)

    def _switch_device(self, index: int) -> None:
        if index < 0 or index >= len(self.devices):
            return
        device = copy.deepcopy(self.devices[index])
        mapping = next(
            (copy.deepcopy(m) for m in self.cfg.excel.mappings
             if m.device_id == device.id),
            None,
        )
        self.device = device
        self.mapping = mapping
        self.setWindowTitle(f"设备设置 — {device.label or device.id}")
        self.label_edit.setText(device.label)
        self.gas_combo.setCurrentText(device.gas or "")
        role_index = self.role_combo.findData((device.role or "unknown").lower())
        self.role_combo.setCurrentIndex(max(0, role_index))
        self.unit_combo.setCurrentText(device.unit or "SCCM")
        if self.port_combo.findData(device.port_id) < 0:
            self.port_combo.addItem(device.port_id, device.port_id)
        self.port_combo.setCurrentText(device.port_id)
        self.unit_id_edit.setText(device.unit_id)
        self.full_scale.setValue(device.full_scale)
        self.max_setpoint.setValue(device.max_setpoint)
        self.pipe_diameter.setValue(device.pipe_diameter_mm)
        self.gas_check.setChecked(bool(device.gas_check))
        self.source_combo.clear()
        choices = list(self.available_columns)
        current_col = mapping.column if mapping else ""
        if current_col and current_col not in [c[0] for c in choices]:
            choices.append((current_col, mapping.header if mapping else current_col))
        if not choices:
            choices = [(chr(ord("A") + i), f"列 {chr(ord('A') + i)}")
                       for i in range(12)]
        for letter, header in choices:
            self.source_combo.addItem(f"{letter} — {header}", letter)
        if current_col:
            idx = self.source_combo.findData(current_col)
            if idx >= 0:
                self.source_combo.setCurrentIndex(idx)
        self.scale.setValue(mapping.scale if mapping else 1.0)
        self.offset.setValue(mapping.offset if mapping else 0.0)
        blank = mapping.blank if mapping else "error"
        self.blank_combo.setCurrentText(
            "hold（沿用上一工况）" if blank == "previous" else blank
        )
        self.info_label.setText(
            "切换设备后已重新载入该设备的软件配置；保存只应用到当前设备。"
        )

    def accept(self) -> None:
        unit_id = self.unit_id_edit.text().strip().upper()[:1]
        gas = self.gas_combo.currentText().strip()
        label = self.label_edit.text().strip()
        if not label:
            QMessageBox.warning(self, "设置", "显示名称不能为空。")
            return
        if not unit_id or not unit_id.isalpha():
            QMessageBox.warning(self, "设置", "Unit ID 必须是单个字母 A-Z。")
            return
        if self.full_scale.value() <= 0 or self.max_setpoint.value() <= 0:
            QMessageBox.warning(self, "设置", "满量程和最大设定必须大于 0。")
            return
        column = self.source_combo.currentData()
        if not column:
            QMessageBox.warning(self, "设置", "必须选择数据来源列。")
            return
        dev = copy.deepcopy(self.device)
        dev.label = label
        dev.gas = gas
        dev.role = str(self.role_combo.currentData() or "unknown")
        dev.unit = self.unit_combo.currentText().strip() or dev.unit
        dev.port_id = self.port_combo.currentText().strip() or dev.port_id
        dev.unit_id = unit_id
        dev.full_scale = float(self.full_scale.value())
        dev.max_setpoint = float(self.max_setpoint.value())
        dev.pipe_diameter_mm = float(self.pipe_diameter.value())
        dev.gas_check = self.gas_check.isChecked()
        owner = duplicate_column_owner(self.all_mappings, dev.id, str(column))
        if owner is not None:
            QMessageBox.warning(
                self, "来源列已被占用",
                f"列 {column} 已绑定设备 {owner}。一个来源列只能属于一台设备：\n"
                "请先在原设备的卡片来源图标上右键 → 解除来源列绑定。",
            )
            return
        old_mapping = self.mapping
        mapping = copy.deepcopy(old_mapping) if old_mapping else MappingConfig(
            device_id=dev.id, column=str(column)
        )
        mapping.column = str(column)
        mapping.header = dict(self.available_columns).get(
            str(column), mapping.header or str(column)
        )
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = self.blank_combo.currentText().split("（")[0].strip()
        self.result_device = dev
        self.result_mapping = mapping
        self.mapping = mapping
        super().accept()


class DiagnosticsDialog(QDialog):
    """Live device/port/raw-frame inspection, not a static report."""

    HEADERS = ["设备", "Unit", "串口", "在线", "气体", "设定", "实际",
               "偏差 %", "Qv", "P", "T", "延迟 ms", "重试", "固件", "状态 / 错误"]

    def __init__(self, cfg: AppConfig,
                 snapshots: list[Any] | Any,
                 session=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("诊断 · 实时状态")
        self.resize(1240, 700)
        self.cfg = cfg
        self.session = session
        self._snapshots = snapshots
        self._last_refresh = ""

        layout = QVBoxLayout(self)
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color:#667085; font-size:11px;")
        layout.addWidget(self.info_label)

        self.tabs = QTabWidget()
        self.device_table = QTableWidget(0, len(self.HEADERS))
        use_rounded_scrollbars(self.device_table)
        self.device_table.setHorizontalHeaderLabels(self.HEADERS)
        self.device_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.device_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.device_table.verticalHeader().setVisible(False)
        widths = [115, 38, 55, 40, 70, 64, 64, 58, 66, 64, 50, 60, 38, 58, 220]
        for i, width in enumerate(widths):
            self.device_table.setColumnWidth(i, width)
        self.device_table.horizontalHeader().setStretchLastSection(True)
        self.tabs.addTab(self.device_table, "设备")
        self.health_text = QTextEdit()
        self.health_text.setReadOnly(True)
        use_rounded_scrollbars(self.health_text)
        self.tabs.addTab(self.health_text, "健康检查")

        self.serial_text = QTextEdit()
        self.serial_text.setReadOnly(True)
        use_rounded_scrollbars(self.serial_text)
        self.tabs.addTab(self.serial_text, "串口")
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        use_rounded_scrollbars(self.log_text)
        self.tabs.addTab(self.log_text, "通信原帧")
        self.config_text = QTextEdit()
        self.config_text.setReadOnly(True)
        use_rounded_scrollbars(self.config_text)
        self.tabs.addTab(self.config_text, "配置")

        layout.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        refresh = QPushButton("刷新")
        copy = QPushButton("复制报告")
        self.log_dir_btn = QPushButton("打开日志目录")
        close = QPushButton("关闭")
        row.addWidget(refresh)
        row.addWidget(copy)
        row.addWidget(self.log_dir_btn)
        row.addStretch(1)
        row.addWidget(close)
        layout.addLayout(row)
        refresh.clicked.connect(self.refresh)
        copy.clicked.connect(self._copy)
        self.log_dir_btn.clicked.connect(self._open_log_dir)
        close.clicked.connect(self.accept)
        self.log_dir_btn.setEnabled(session is not None)

        self._serial_report = self._build_serial_report()
        self._config_report = config_as_json(cfg)
        self.config_text.setPlainText(self._config_report)
        self.serial_text.setPlainText(self._serial_report)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.finished.connect(lambda _code: self.timer.stop())
        self.refresh()

    def _snap_list(self) -> list[Any]:
        value = self._snapshots
        if callable(value):
            try:
                return list(value())
            except Exception:
                return []
        return list(value or [])

    @staticmethod
    def _fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{float(value):.{digits}f}"

    def _build_serial_report(self) -> str:
        lines = ["== 系统串口 =="]
        try:
            ports = list_serial_port_info()
        except Exception as exc:
            return f"串口枚举失败：{exc}"
        if not ports:
            return "未发现系统串口。"
        for item in ports:
            lines.append(
                f"{item['device']} | {item['description']} | "
                f"VID:PID={item['vid']}:{item['pid']} | "
                f"S/N={item['serial_number']} | {item['hwid']}"
            )
        return "\n".join(lines)

    def _log_tail(self) -> str:
        if self.session is None:
            return "本次运行没有日志目录。"
        path = getattr(self.session, "raw_path", None)
        if path is None or not path.exists():
            return f"尚未产生通信原帧。\n{getattr(self.session, 'dir', '')}"
        size = path.stat().st_size
        with path.open("rb") as handle:
            handle.seek(max(0, size - 40000))
            data = handle.read().decode("utf-8", errors="replace")
        return f"{path}\n\n{data or '尚未产生通信原帧。'}"

    def _health_issues(self, snaps: list[Any]) -> list[str]:
        issues: list[str] = []
        devices = {d.id: d for d in self.cfg.devices if d.enabled}
        if not snaps:
            issues.append("尚未连接或还没有设备快照。")
        seen_units: dict[tuple[str, str], list[str]] = {}
        for d in devices.values():
            seen_units.setdefault((d.port_id, d.unit_id), []).append(d.id)
            if d.full_scale <= 0:
                issues.append(f"{d.id}: 满量程未配置。")
            if not any(m.device_id == d.id and m.enabled for m in self.cfg.excel.mappings):
                issues.append(f"{d.id}: 没有启用的 Excel 来源映射。")
        for (port_id, unit_id), ids in seen_units.items():
            if len(ids) > 1:
                issues.append(f"串口组 {port_id} 的 Unit {unit_id} 重复：{', '.join(ids)}")
        seen_ports: dict[str, list[str]] = {}
        for p in self.cfg.ports:
            if p.port.strip():
                seen_ports.setdefault(p.port.strip().upper(), []).append(p.id)
        for port, ids in seen_ports.items():
            if len(ids) > 1:
                issues.append(f"COM 口 {port} 被多个端口配置复用：{', '.join(ids)}")
        for snap in snaps:
            dev = devices.get(snap.device_id)
            if not snap.online:
                issues.append(f"{snap.device_id}: 离线或重连中。")
            if dev and snap.gas and dev.gas and not gas_matches(dev.gas, snap.gas):
                issues.append(
                    f"{snap.device_id}: 气体不一致（配置 {dev.gas} / 回读 {snap.gas}）。"
                )
            if snap.critical_status:
                issues.append(
                    f"{snap.device_id}: 故障状态 {', '.join(snap.critical_status)}。"
                )
            if snap.error:
                issues.append(f"{snap.device_id}: {snap.error}")
            if snap.retry_count:
                issues.append(f"{snap.device_id}: 重试计数 {snap.retry_count}。")
            if snap.latency_ms is not None and snap.latency_ms > 500:
                issues.append(f"{snap.device_id}: 轮询延迟 {snap.latency_ms:.0f} ms。")
        tail = self._log_tail()
        error_lines = [
            line for line in tail.splitlines()
            if any(key in line.lower() for key in ("error", "timeout", "busy", "exception"))
        ]
        if error_lines:
            issues.append(f"通信原帧中出现 {len(error_lines)} 条错误/超时/占用记录。")
        return issues

    def refresh(self) -> None:
        snaps = self._snap_list()
        devices = {d.id: d for d in self.cfg.devices if d.enabled}
        self.device_table.setRowCount(len(snaps))
        for row, snap in enumerate(snaps):
            dev = devices.get(snap.device_id)
            port = "—"
            if dev:
                port = next(
                    (p.port.strip() or p.id for p in self.cfg.ports if p.id == dev.port_id),
                    dev.port_id or "—",
                )
            mismatch = bool(
                dev and snap.gas and dev.gas and not gas_matches(dev.gas, snap.gas)
            )
            gas = snap.gas or (dev.gas if dev else "—")
            if mismatch:
                gas = f"{dev.gas} → {snap.gas}"
            dev_pct = "—"
            if snap.mass_flow is not None and snap.setpoint is not None:
                base = abs(snap.setpoint) if abs(snap.setpoint) > 1e-12 else 1.0
                dev_pct = f"{abs(snap.mass_flow - snap.setpoint) / base * 100:.2f}"
            status = ", ".join(snap.status) if snap.status else "—"
            if snap.error:
                status += f" / {snap.error}"
            values = [
                snap.device_id, snap.unit_id, port,
                "是" if snap.online else "否", gas,
                self._fmt(snap.setpoint), self._fmt(snap.mass_flow), dev_pct,
                self._fmt(snap.volumetric_flow),
                self._fmt(snap.pressure, 2), self._fmt(snap.temperature, 1),
                self._fmt(snap.latency_ms, 1),
                str(snap.retry_count), snap.firmware or "—", status,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col in (0, 14):
                    item.setToolTip(snap.raw or str(value))
                self.device_table.setItem(row, col, item)

        issues = self._health_issues(snaps)
        if issues:
            health = "健康检查：发现 %d 项需要关注\n\n" % len(issues)
            health += "\n".join(f"• {issue}" for issue in issues)
            health += "\n\n提示：串口占用/旧固件/定制帧格式仍需真机逐项确认。"
        else:
            health = "健康检查：未发现配置级异常。\n\n仍需在真实串口上验证占用、帧格式和固件兼容性。"
        self.health_text.setPlainText(health)
        self.log_text.setPlainText(self._log_tail())
        now = datetime.now().strftime("%H:%M:%S")
        self._last_refresh = now
        online = sum(1 for s in snaps if s.online)
        path = getattr(self.session, "dir", "") if self.session else ""
        self.info_label.setText(
            f"自动刷新 {now} · 在线 {online}/{len(snaps)} · "
            f"健康问题 {len(issues)} · v{__version__}"
            + (f" · 日志 {path}" if path else "")
        )

    def _copy(self) -> None:
        from PySide6.QtWidgets import QApplication
        parts = [self.info_label.text(), "", "== 设备 =="]
        for row in range(self.device_table.rowCount()):
            parts.append("\t".join(
                self.device_table.item(row, col).text()
                if self.device_table.item(row, col) else ""
                for col in range(self.device_table.columnCount())
            ))
        parts.extend(["", "== 健康检查 ==", self.health_text.toPlainText(),
                      "", self._serial_report, "", "== 配置 ==",
                      self._config_report, "", "== 通信原帧（尾部） ==",
                      self._log_tail()])
        QApplication.clipboard().setText("\n".join(parts))

    def _open_log_dir(self) -> None:
        if self.session is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.session.dir)))

    def closeEvent(self, event) -> None:
        self.timer.stop()
        super().closeEvent(event)

class FlatMessageDialog(QDialog):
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


class ExcelImportDialog(QDialog):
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




def draw_flat_check(painter: QPainter, box: QRectF, state: Qt.CheckState) -> None:
    """The single flat checkbox visual shared by header and table rows."""
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(QPen(QColor("#B8C4D3"), 1))
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(box, 3, 3)
    if state == Qt.Checked:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#316CF4"))
        painter.drawRoundedRect(box, 3, 3)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.8))
        painter.drawLine(QPointF(box.left() + 3, box.center().y()),
                         QPointF(box.left() + 6, box.bottom() - 3))
        painter.drawLine(QPointF(box.left() + 6, box.bottom() - 3),
                         QPointF(box.right() - 2, box.top() + 3))
    elif state == Qt.PartiallyChecked:
        painter.setPen(QPen(QColor("#316CF4"), 1.8))
        painter.drawLine(QPointF(box.left() + 3, box.center().y()),
                         QPointF(box.right() - 3, box.center().y()))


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


class DeviceScanDialog(QDialog):
    """Discover read-only Alicat devices before opening a control session."""

    HEADERS = ["连接", "串口", "描述", "Unit", "气体", "压力", "温度", "流量", "设定", "精度", "固件", "控制", "型号/序列", "状态"]

    def __init__(self, cfg: AppConfig, demo: bool = False, parent=None,
                 known_devices: list[DiscoveredDevice] | None = None,
                 connected_ports: set[str] | None = None):
        super().__init__(parent)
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
        self.setModal(True)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.title = QLabel("可直接扫描，不需要先连接设备")
        self.title.setStyleSheet("font-size:14px; font-weight:600; color:#101828;")
        top.addWidget(self.title)
        top.addStretch(1)
        self.demo_label = QLabel("演示模式" if demo else "只读扫描")
        self.demo_label.setStyleSheet(
            "font-size:10.5px; color:#175CD3; background:#EFF8FF;"
            "border-radius:7px; padding:3px 8px;"
        )
        top.addWidget(self.demo_label)
        self.scan_action_btn = QPushButton("重新扫描")
        self.scan_action_btn.setMinimumWidth(116)
        self.scan_action_btn.clicked.connect(self._toggle_scan)
        top.addWidget(self.scan_action_btn)
        layout.addLayout(top)

        help_label = QLabel(
            "扫描所有串口的 Unit A–Z，读取气体、P/T、流量、固件与控制变量。"
            "勾选需要使用的 Alicat，点击“连接选中”后再进入设备设置。"
        )
        help_label.setWordWrap(True)
        help_label.setStyleSheet("font-size:10.5px; color:#667085;")
        help_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.progress = QLabel("准备扫描…")
        self.progress.setStyleSheet("font-size:13px; font-weight:600; color:#175CD3;")
        layout.addWidget(self.progress)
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

        QTimer.singleShot(30, self.rescan)
        QTimer.singleShot(0, self._position_header_check)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._position_header_check)

    def _toggle_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.reject()
        else:
            self.rescan()

    def rescan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self._closing = False
        self._scan_progress = "正在只读扫描串口与 Unit A–Z"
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
        self.progress.setText("正在只读扫描串口与 Unit A–Z…")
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
        self.choose_selected()
        if not self.selected_devices:
            QMessageBox.information(self, "连接设备", "请至少勾选一台 Alicat 流量计。")
            return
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

