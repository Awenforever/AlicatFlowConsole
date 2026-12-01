"""Compact, data-driven settings dialog for the Alicat console.
Drop-in replacement for alicat_console.ui.dialogs.SettingsDialog. It does not
import that module (a later re-export would create a cycle); MacDialog and
FlatCombo come from their canonical modules. The constructor, updated,
reset_buffers_requested, cfg, ui_scale, accept, apply_changes and refresh_live
are unchanged.
"""
from __future__ import annotations
import copy
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QProgressBar,
    QPushButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTabBar, QVBoxLayout, QWidget,
)
from ..config import save_config, validate_config
from ..models import AppConfig, DeviceConfig, MappingConfig, PortConfig
from ..transport import list_serial_port_info
from ..units import format_gauge
from .components import use_rounded_scrollbars
from .compact_device_dialog import DeviceConfigDialog
from .device_dialog import FlatCombo
from .mac_chrome import MacDialog
from .theme import POPUP_STYLE, device_color, tint
_DIALOG_QSS = (Path(__file__).resolve().parents[2] / "assets" / "dialogs.qss").read_text(
    encoding="utf-8")
DASH_COLUMNS = (
    "设备", "Unit", "串口", "表压", "温度", "体积流量", "质量流量",
    "累计", "工作点", "气体", "状态", "延迟", "",
)
DASH_WIDTHS = (52, 78, 74, 66, 84, 88, 96, 74, 50, 54, 58, 56)
PORT_HEADERS = ("ID", "COM 口", "波特率", "VID", "PID", "USB 序列号", "协议")
MAPPING_HEADERS = ("设备", "关联", "来源列", "表头文字", "倍率", "偏移", "空值策略")


def _item(text, editable: bool = True) -> QTableWidgetItem:
    item = QTableWidgetItem("" if text is None else str(text))
    if not editable:
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    return item


def fit_table_height(table: QTableWidget, max_rows: int = 3) -> None:
    """Show exactly as many rows as the table holds, up to max_rows."""
    header = table.horizontalHeader()
    header_h = header.sizeHint().height() if header is not None else 0
    rows = table.rowCount()
    visible = max(1, min(rows, max_rows)) if rows else 1
    body = sum(table.rowHeight(r) for r in range(visible))
    if body <= 0:
        body = table.verticalHeader().defaultSectionSize() * visible
    height = header_h + body + table.frameWidth() * 2 + 2
    table.setMinimumHeight(0); table.setMaximumHeight(height)
    table.setFixedHeight(height)


class SettingsDialog(MacDialog):
    """Settings for ports, Excel mapping, safety, display and runtime."""
    reset_buffers_requested = Signal()
    def __init__(self, cfg: AppConfig,
                 available_columns: list[tuple[str, str]] | None = None,
                 parent=None, stats_provider=None, snapshot_for=None):
        super().__init__(parent)
        self._stats_provider = stats_provider
        self._snapshot_for = snapshot_for
        self.setWindowTitle("全局设置"); self.resize(1080, 740)
        self.cfg = copy.deepcopy(cfg)
        if available_columns is None:
            self.available_columns = [
                (m.column, m.header or m.column) for m in self.cfg.excel.mappings]
        else:
            self.available_columns = list(available_columns)
        self.updated = False
        self.ui_scale = float(getattr(self.cfg, "ui_scale", 1.0))
        self.tabs = QTabBar(self); self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False); self.stack = QStackedWidget(self)
        for builder, title in ((self._build_ports, "串口"),
                               (self._build_excel, "Excel"),
                               (self._build_safety, "安全"),
                               (self._build_display, "显示"),
                               (self._build_runtime, "运行")):
            self.stack.addWidget(builder()); self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 10); layout.setSpacing(8)
        layout.addWidget(self._build_dashboard()); layout.addWidget(self.tabs)
        rule = QFrame(); rule.setObjectName("chipRule"); rule.setFixedHeight(1)
        layout.addWidget(rule); layout.addWidget(self.stack, 1)
        footer = QHBoxLayout(); footer.addStretch(1)
        cancel = QPushButton("取消"); cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject); footer.addWidget(cancel)
        self.apply_btn = QPushButton("应用"); self.apply_btn.setObjectName("ghost")
        self.apply_btn.clicked.connect(self.apply_changes)
        footer.addWidget(self.apply_btn)
        save = QPushButton("保存"); save.setObjectName("primary")
        save.setDefault(True); save.clicked.connect(self.accept)
        footer.addWidget(save); layout.addLayout(footer)
        self.setStyleSheet(self._style()); self._polish_widgets()
        self._refresh_dashboard()
    # -- shared helpers -------------------------------------------------
    @staticmethod
    def _style() -> str:
        return _DIALOG_QSS
    @staticmethod
    def _label(text: str, name: str = "") -> QLabel:
        label = QLabel(text)
        if name:
            label.setObjectName(name)
        return label
    @staticmethod
    def _table(headers, rows: int = 0) -> QTableWidget:
        table = QTableWidget(rows, len(headers))
        table.setHorizontalHeaderLabels(list(headers))
        table.verticalHeader().setVisible(False); table.setShowGrid(False)
        use_rounded_scrollbars(table)
        return table
    @staticmethod
    def _double(lo: float, hi: float, value, *, step=None, decimals=None,
                suffix: str = "") -> QDoubleSpinBox:
        widget = QDoubleSpinBox(); widget.setRange(lo, hi)
        if step is not None:
            widget.setSingleStep(step)
        if decimals is not None:
            widget.setDecimals(decimals)
        if suffix:
            widget.setSuffix(suffix)
        widget.setValue(float(value)); return widget
    @staticmethod
    def _combo(items, current) -> FlatCombo:
        combo = FlatCombo()
        for label, value in items:
            combo.addItem(label, value)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        return combo
    @staticmethod
    def _text(table: QTableWidget, row: int, col: int, strip: bool = False) -> str:
        item = table.item(row, col)
        if item is None:
            return ""
        return item.text().strip() if strip else item.text()
    def _polish_widgets(self) -> None:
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
            combo.setFixedHeight(33); combo.view().setStyleSheet(POPUP_STYLE)
        for table, column in ((getattr(self, "mapping_table", None), 2),
                              (getattr(self, "port_table", None), 6)):
            if table is not None:
                table.cellClicked.connect(
                    lambda row, col, tb=table, c=column:
                    self._toggle_table_combo(tb, c, row, col))
    @staticmethod
    def _toggle_table_combo(table, column: int, row: int, col: int) -> None:
        if col != column:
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
    def _card(self, title: str, hint: str = "") -> tuple:
        card = QFrame(); card.setObjectName("settingsCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 10, 14, 12); box.setSpacing(8)
        head = QHBoxLayout(); head.setSpacing(8)
        head.addWidget(self._label(title, "cardTitle"))
        if hint:
            head.addWidget(self._label(hint, "cardHint"))
        head.addStretch(1); box.addLayout(head)
        return card, box
    @staticmethod
    def _form_grid(min0: int = 110, min2: int = 0) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10); grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, min0)
        if min2:
            grid.setColumnMinimumWidth(2, min2)
        grid.setColumnStretch(1, 1); grid.setColumnStretch(3, 1)
        return grid
    @staticmethod
    def _field(grid: QGridLayout, row: int, column: int, text: str,
               widget: QWidget) -> None:
        tag = QLabel(text); tag.setObjectName("fieldLabel")
        grid.addWidget(tag, row, column, Qt.AlignRight | Qt.AlignVCenter)
        grid.addWidget(widget, row, column + 1)
    # -- runtime page ---------------------------------------------------
    def _build_runtime(self) -> QWidget:
        w = QWidget(); layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(10)
        stats = (self._stats_provider or (lambda: {}))()
        level_text = {"ok": "正常", "warn": "偏高（已降频）",
                      "shed": "过高（已停止曲线采集）",
                      "exit": "超限"}.get(stats.get("level"), "正常")
        card, box = self._card("运行状态")
        grid = QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(6)
        rows = (
            ("当前内存", "{:.0f} MB".format(stats.get("memory_mb", 0)), "本次峰值", "{:.0f} MB".format(stats.get("peak_mb", 0))),
            ("工作集", "{:.0f} MB".format(stats.get("working_set_mb", 0)), "轮询周期", "{} ms".format(stats.get("poll_ms", 0))),
            ("曲线点数", str(stats.get("trend_points", 0)), "日志条数", str(stats.get("log_rows", 0))),
            ("内存状态", level_text, "", ""))
        for row, (k1, v1, k2, v2) in enumerate(rows):
            for column, (key, value) in enumerate(((k1, v1), (k2, v2))):
                if not key:
                    continue
                grid.addWidget(self._label(key, "fieldLabel"), row, column * 2,
                               Qt.AlignLeft | Qt.AlignVCenter)
                grid.addWidget(self._label(str(value), "readbackValue"),
                               row, column * 2 + 1)
        grid.setColumnStretch(1, 1); grid.setColumnStretch(3, 1)
        box.addLayout(grid)
        used = float(stats.get("memory_mb", 0) or 0)
        bar = QProgressBar(); bar.setRange(0, 3000)
        bar.setValue(int(min(used, 3000))); bar.setTextVisible(False)
        bar.setFixedHeight(8)
        colour = {"ok": "#12B76A", "warn": "#F79009", "shed": "#EF6820",
                  "exit": "#F04438"}.get(stats.get("level"), "#12B76A")
        bar.setStyleSheet(
            "QProgressBar { background:#EEF2F6; border:none; border-radius:4px; }"
            "QProgressBar::chunk { background:%s; border-radius:4px; }" % colour)
        box.addWidget(bar)
        box.addWidget(self._label(
            "0 GB · 当前 {:.2f} GB · 告警 1.5 GB · 停止采集 2.5 GB".format(
                used / 1024.0), "cardHint"))
        box.addWidget(QLabel("内存偏高时会自动降频轮询，再高则停止曲线采集。"))
        reset = QPushButton("重置缓冲")
        reset.setToolTip("清空曲线历史与日志视图，内存状态回到正常")
        reset.clicked.connect(self.reset_buffers_requested.emit)
        head = box.itemAt(0).layout()
        if head is not None:
            head.addWidget(reset)
        else:
            row_box = QHBoxLayout(); row_box.addWidget(reset)
            row_box.addStretch(1); box.addLayout(row_box)
        layout.addWidget(card); layout.addStretch(1)
        return w
    # -- devices dashboard ----------------------------------------------
    def _build_dashboard(self) -> QFrame:
        card = QFrame(); card.setObjectName("dashboardStrip")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 10, 14, 10); box.setSpacing(6)
        head = QHBoxLayout(); head.setSpacing(8)
        head.addWidget(self._label("设备与数据源", "cardTitle"))
        head.addStretch(1)
        add = QPushButton("添加设备"); remove = QPushButton("删除设备")
        remove.setEnabled(False); head.addWidget(add); head.addWidget(remove)
        box.addLayout(head); add.clicked.connect(self._add_device)
        remove.clicked.connect(self._remove_device); self._dash_remove_btn = remove
        self.dash_table = self._table(DASH_COLUMNS)
        self.dash_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.dash_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.dash_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dash_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.dash_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.dash_table.setStyleSheet(
            "QTableWidget { border:none; background:transparent; }"
            "QTableWidget::item { border-bottom:1px solid #F2F4F7; }"
            "QTableWidget::item:selected { background:#EFF4FF; color:#101828; }")
        header = self.dash_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column, width in enumerate(DASH_WIDTHS, start=1):
            header.setSectionResizeMode(column, QHeaderView.Fixed)
            self.dash_table.setColumnWidth(column, width); self.dash_table.horizontalHeaderItem(column).setTextAlignment(Qt.AlignCenter)
        header.setFixedHeight(28); self.dash_table.setMinimumWidth(900); self.dash_table.setFixedHeight(60)
        box.addWidget(self.dash_table); self._dash_ids: list[str] = []
        return card
    def refresh_live(self) -> None:
        if self.isVisible():
            self._refresh_dashboard()
    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event); self._refresh_dashboard()
    def _snap(self, device_id: str):
        if self._snapshot_for is None:
            return None
        try:
            return self._snapshot_for(device_id)
        except Exception:
            return None
    def _fill_dash_row(self, row: int, device: DeviceConfig) -> None:
        self.dash_table.setRowHeight(row, 30)
        for column in range(13):
            self.dash_table.setItem(row, column, _item("", False))
        edit = QPushButton("设置"); edit.setObjectName("dashAction")
        edit.setCursor(Qt.PointingHandCursor); edit.setFixedWidth(56)
        edit.clicked.connect(
            lambda _checked=False, dev=device.id: self._edit_device(dev))
        self.dash_table.setCellWidget(row, 12, edit)
    def _refresh_dashboard(self) -> None:
        ids = [device.id for device in self.cfg.devices]
        if ids != self._dash_ids:
            self._dash_ids = ids
            self.dash_table.setRowCount(len(ids))
            for row, device in enumerate(self.cfg.devices):
                self._fill_dash_row(row, device)
        self.dash_table.setColumnHidden(7, not self._dashboard_show_total())
        for row, device in enumerate(self.cfg.devices):
            try:
                full_name, values = self._dash_values(device, self._snap(device.id))
            except Exception:
                import logging
                logging.getLogger(__name__).exception(
                    "dashboard row %s failed; em dashes kept", device.id)
                full_name, values = device.label or device.id, ("—",) * 11
            shown_name = full_name.split("·")[0].strip() or full_name
            name_item = self.dash_table.item(row, 0)
            name_item.setText(shown_name); name_item.setToolTip(full_name)
            for column, value in enumerate(values, start=1):
                item = self.dash_table.item(row, column)
                if item is None:
                    item = _item("", False)
                    self.dash_table.setItem(row, column, item)
                item.setText(str(value)); item.setTextAlignment(Qt.AlignCenter)
        self.dash_table.setFixedHeight(32 + 30 * max(1, len(ids)))
        self._dash_remove_btn.setEnabled(len(ids) > 1)
    def _dashboard_show_total(self) -> bool:
        if self._snapshot_for is None:
            return False
        return any(getattr(self._snap(d.id), "total", None) is not None
                   for d in self.cfg.devices)
    @staticmethod
    def _fmt_reading(value, places, unit: str, require_unit: bool = False) -> str:
        if value is None: return "—"
        try: number = float(value)
        except (TypeError, ValueError): return "—"
        if require_unit and not unit: return "—"
        if places is None:
            magnitude = abs(number)
            places = 3 if magnitude < 1 else (2 if magnitude < 10 else 1)
        text = f"{number:.{places}f}"
        return f"{text} {unit}".strip() if unit else text
    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:
        """Compatibility helper used by the capability-table tests."""
        table = getattr(snap, "data_table", None) or {}
        def pick(*names: str) -> str:
            for name in names:
                entry = table.get(name)
                unit = (entry.get("unit") or "").strip() if entry else ""
                if unit and unit != "_":
                    return unit
            return ""
        return {"mass": pick("mass flow", "mass"),
                "pressure": pick("pressure"),
                "setpoint": pick("setpoint", "mass flow", "mass")}

    @staticmethod
    def _dash_units(snap) -> dict[str, str]:
        table = getattr(snap, "data_table", None) or {}
        def pick(*names: str) -> str:
            for name in names:
                entry = table.get(name)
                unit = (entry.get("unit") or "").strip() if entry else ""
                if unit and unit != "_": return unit
            return ""
        return {"volumetric": pick("volumetric", "volu flow"),
                "mass": pick("mass", "mass flow"),
                "total": pick("mass total", "total")}
    def _dash_values(self, device: DeviceConfig, snap) -> tuple[str, tuple]:
        units = self._dash_units(snap)
        workpoint = "—"
        if device.full_scale and getattr(snap, "mass_flow", None) is not None:
            workpoint = f"{abs(snap.mass_flow) / device.full_scale * 100:.0f}%"
        latency = getattr(snap, "latency_ms", None)
        values = (
            device.unit_id or "?", device.port_id or "—",
            format_gauge(getattr(snap, "pressure", None),
                         getattr(snap, "gauge_zero", None)),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units["volumetric"], require_unit=True),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units["mass"], require_unit=True),
            self._fmt_reading(getattr(snap, "total", None), 1, units["total"],
                              require_unit=True),
            workpoint, getattr(snap, "gas", "") or "—",
            "在线" if getattr(snap, "online", False) else "离线",
            f"{latency:.0f} ms" if latency else "—")
        return device.label or device.id, values
    def _edit_device(self, device_id: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None: return
        mapping = next((m for m in self.cfg.excel.mappings if m.device_id == device_id), None)
        dialog = DeviceConfigDialog(
            self.cfg, device, mapping, self.available_columns,
            self._snap(device_id), self, snapshot_for=self._snapshot_for)
        if not dialog.exec() or dialog.result_device is None: return
        if dialog.result_mapping is None: return
        for index, item in enumerate(self.cfg.devices):
            if item.id == device_id:
                self.cfg.devices[index] = dialog.result_device
                break
        for index, item in enumerate(self.cfg.excel.mappings):
            if item.device_id == device_id:
                self.cfg.excel.mappings[index] = dialog.result_mapping
                break
        else:
            self.cfg.excel.mappings.append(dialog.result_mapping)
        self._reload_mapping_table(); self._refresh_dashboard()
    def _next_unit_id(self) -> str:
        used = {(d.unit_id or "").upper() for d in self.cfg.devices}
        return next((chr(ord("A") + n) for n in range(26)
                     if chr(ord("A") + n) not in used), "A")
    def _add_device(self) -> None:
        ids = {d.id for d in self.cfg.devices}
        device_id = next(f"dev{n}" for n in range(1, 100) if f"dev{n}" not in ids)
        self.cfg.devices.append(DeviceConfig(
            id=device_id, label="新设备", gas="N2",
            port_id=self.cfg.ports[0].id if self.cfg.ports else "bus1",
            unit_id=self._next_unit_id(), unit="SCCM", full_scale=100.0,
            max_setpoint=100.0, gas_check=True))
        self.cfg.excel.mappings.append(MappingConfig(
            device_id=device_id, column=self._default_mapping_column()))
        self._reload_mapping_table(); self._refresh_dashboard()
        self.dash_table.selectRow(len(self.cfg.devices) - 1)
    def _remove_device(self) -> None:
        row = self.dash_table.currentRow()
        if not 0 <= row < len(self.cfg.devices):
            return
        if len(self.cfg.devices) <= 1:
            QMessageBox.information(self, "删除设备", "至少保留一台设备。")
            return
        device_id = self.cfg.devices[row].id
        del self.cfg.devices[row]
        self.cfg.excel.mappings = [
            m for m in self.cfg.excel.mappings if m.device_id != device_id]
        self._reload_mapping_table(); self._refresh_dashboard()
    # -- ports page -----------------------------------------------------
    def _build_ports(self) -> QWidget:
        w = QWidget(); layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(10)
        add = QPushButton("添加串口组"); remove = QPushButton("删除选中")
        refresh = QPushButton("刷新系统串口")
        self.port_table = self._table(PORT_HEADERS, len(self.cfg.ports))
        self.port_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.port_table.setStyleSheet(
            "QTableWidget { selection-background-color: transparent; }"
            "QTableWidget::item:selected, QTableWidget::item:selected:active,"
            "QTableWidget::item:selected:!active {"
            " background: transparent; color: #101828; }")
        for row, port in enumerate(self.cfg.ports):
            self._append_port_row(row, port)
        self.port_table.resizeColumnsToContents()
        self.port_table.horizontalHeader().setStretchLastSection(True)
        fit_table_height(self.port_table, 3)
        configured_card, configured_box = self._card("已配置串口")
        configured_box.addWidget(self.port_table)
        ports_bar = QHBoxLayout(); ports_bar.addWidget(add)
        ports_bar.addWidget(remove); ports_bar.addStretch(1)
        configured_box.addLayout(ports_bar); layout.addWidget(configured_card)
        self.port_candidates = self._table(("端口", "描述", "VID:PID", "序列号"))
        self.port_candidates.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.port_candidates.setSelectionBehavior(QAbstractItemView.SelectRows)
        candidate_header = self.port_candidates.horizontalHeader()
        candidate_header.setStretchLastSection(True)
        candidate_header.setSectionResizeMode(1, QHeaderView.Stretch)
        for column in (0, 2, 3):
            candidate_header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        fit_table_height(self.port_candidates, 3)
        use_btn = QPushButton("用作选中串口的 COM")
        detected_card, detected_box = self._card("系统检测到的串口")
        detected_box.addWidget(self.port_candidates)
        detected_bar = QHBoxLayout(); detected_bar.addWidget(refresh)
        detected_bar.addWidget(use_btn); detected_bar.addStretch(1)
        detected_box.addLayout(detected_bar); layout.addWidget(detected_card)
        layout.addStretch(1)
        use_btn.clicked.connect(self._use_detected_port)
        refresh.clicked.connect(self._refresh_port_candidates)
        add.clicked.connect(self._add_port); remove.clicked.connect(self._remove_port)
        self._refresh_port_candidates()
        return w
    def _append_port_row(self, row: int, port: PortConfig) -> None:
        for column, value in enumerate((port.id, port.port, port.baud,
                                        port.vid, port.pid, port.serial_number)):
            item = _item(value); item.setTextAlignment(Qt.AlignCenter)
            self.port_table.setItem(row, column, item)
        combo = FlatCombo(); combo.addItems(["ASCII", "Modbus"])
        combo.setCurrentText(
            "Modbus" if getattr(port, "protocol", "ascii").lower() == "modbus"
            else "ASCII")
        combo.view().setStyleSheet(POPUP_STYLE)
        self.port_table.setRowHeight(row, 33)
        self.port_table.setCellWidget(row, 6, combo)
    def _refresh_port_candidates(self) -> None:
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
    def _use_detected_port(self) -> None:
        source_row = self.port_candidates.currentRow()
        target_row = self.port_table.currentRow()
        if source_row < 0 or target_row < 0:
            QMessageBox.information(
                self, "填入串口", "先在上表选中要改的串口组，再在下表选中实际端口。")
            return
        device = self.port_candidates.item(source_row, 0)
        if device is not None and device.text():
            self.port_table.setItem(target_row, 1, _item(device.text()))
    def _add_port(self) -> None:
        row = self.port_table.rowCount(); self.port_table.insertRow(row)
        self._append_port_row(row, PortConfig(id=f"port{row + 1}", baud=19200))
        fit_table_height(self.port_table, 3)
    def _remove_port(self) -> None:
        row = self.port_table.currentRow()
        if row >= 0:
            self.port_table.removeRow(row); fit_table_height(self.port_table, 3)
    # -- Excel page -----------------------------------------------------
    def _build_excel(self) -> QWidget:
        w = QWidget(); layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(10)
        parse_card, parse_box = self._card("数据文件")
        path = self._label(self.cfg.excel.path or "尚未打开 Excel 文件", "cardHint")
        path.setWordWrap(True); parse_box.addWidget(path)
        parse_box.addWidget(QLabel("要换文件，请用主窗口工具栏的「打开 Excel」。"))
        layout.addWidget(parse_card)
        self.mapping_table = self._table(MAPPING_HEADERS)
        self.mapping_table.setColumnHidden(1, True)
        self.mapping_table.setWordWrap(False); self.mapping_table.setMinimumHeight(210)
        self.mapping_table.setStyleSheet(
            "QTableWidget { background:#FFFFFF; alternate-background-color:#FFFFFF; }"
            "QTableWidget::item { background:#FFFFFF; }"
            "QTableWidget::item:hover { background:#FFFFFF; }"
            "QTableWidget::item:selected { background:transparent; }")
        for mapping in self.cfg.excel.mappings:
            self._append_mapping_row(mapping.device_id, mapping)
        header = self.mapping_table.horizontalHeader()
        header.setMinimumSectionSize(70)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        for column in (4, 5, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        map_card, map_box = self._card("列映射")
        map_box.addWidget(self.mapping_table); map_card.setMinimumHeight(300)
        map_box.addWidget(QLabel(
            "列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。"))
        layout.addWidget(map_card, 1)
        return w
    def _device_label(self, device_id: str) -> str:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        return device.label if device is not None else ""
    def _append_mapping_row(self, device_id: str,
                            mapping: MappingConfig | None = None) -> None:
        row = self.mapping_table.rowCount()
        self.mapping_table.insertRow(row); self.mapping_table.setRowHeight(row, 33)
        m = mapping or MappingConfig(
            device_id=device_id, column=self._default_mapping_column(),
            header="", scale=1.0, offset=0.0, blank="error")
        device_index = next(
            (i for i, device in enumerate(self.cfg.devices)
             if device.id == device_id), -1)
        id_item = _item(self._device_label(device_id) or device_id, False)
        id_item.setData(Qt.UserRole, device_id); id_item.setToolTip("内部键（只读）")
        id_item.setBackground(tint(device_color(max(0, device_index)), 0.82))
        self.mapping_table.setItem(row, 0, id_item)
        assoc_item = QTableWidgetItem("")
        assoc_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        assoc_item.setCheckState(Qt.Checked if m.column else Qt.Unchecked)
        assoc_item.setToolTip("勾选后才参与应用")
        self.mapping_table.setItem(row, 1, assoc_item)
        combo = FlatCombo()
        if not self.available_columns:
            combo.addItem("尚未加载 Excel", ""); combo.setEnabled(False)
        else:
            combo.addItem("未关联（不喂数据）", "")
            choices = list(self.available_columns)
            if m.column and m.column not in [choice[0] for choice in choices]:
                choices.append((m.column, m.header or m.column))
            for letter, header in choices:
                combo.addItem(f"{letter} — {header}", letter)
            combo.setCurrentIndex(
                max(0, combo.findData(m.column)) if m.column else 0)
        if self.available_columns:
            combo.setToolTip(dict(self.available_columns).get(m.column, m.header))
        combo.setMinimumWidth(220)
        self.mapping_table.setCellWidget(row, 2, combo)
        header_item = _item(m.header if self.available_columns else "—", False); header_item.setTextAlignment(Qt.AlignCenter)
        self.mapping_table.setItem(row, 3, header_item)
        for column, value in ((4, m.scale), (5, m.offset), (6, m.blank)):
            item = _item(value); item.setTextAlignment(Qt.AlignCenter)
            self.mapping_table.setItem(row, column, item)
        def sync_header(_idx: int, r: int = row, cb: QComboBox = combo) -> None:
            header = dict(self.available_columns).get(cb.currentData(), "")
            item = self.mapping_table.item(r, 3)
            if item: item.setText(header)
            cb.setToolTip(header)
        combo.currentIndexChanged.connect(sync_header)
    def _reload_mapping_table(self) -> None:
        table = getattr(self, "mapping_table", None)
        if table is None:
            return
        table.setRowCount(0)
        for mapping in self.cfg.excel.mappings:
            self._append_mapping_row(mapping.device_id, mapping)
    def _default_mapping_column(self) -> str:
        table = getattr(self, "mapping_table", None); used = set()
        if table is not None:
            for row in range(table.rowCount()):
                combo = table.cellWidget(row, 2)
                if isinstance(combo, QComboBox) and combo.currentData():
                    used.add(str(combo.currentData()).upper())
        return next((letter.upper() for letter, _header in self.available_columns
                     if letter.upper() not in used), "A")
    # -- display page ---------------------------------------------------
    def _build_display(self) -> QWidget:
        w = QWidget(); layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(10)
        card, box = self._card("视图"); grid = self._form_grid(110)
        self.gauge_tolerance = self._double(
            0.1, 50.0, self.cfg.ui_gauge_tolerance_pct, decimals=1, suffix=" %")
        self.trend_window = QSpinBox(); self.trend_window.setRange(20, 300)
        self.trend_window.setSuffix(" s"); self.trend_window.setValue(int(self.cfg.ui_trend_window_s))
        self.scale_mode = self._combo(
            (("自动（按桌面宽度）", "auto"), ("手动", "manual")),
            getattr(self.cfg, "ui_scale_mode", "auto"))
        self.scale_value = self._double(
            0.9, 2.0, getattr(self.cfg, "ui_scale", 1.0),
            step=0.25, decimals=2, suffix=" x")
        self.scale_value.setEnabled(self.scale_mode.currentData() == "manual")
        self.scale_mode.currentIndexChanged.connect(lambda _i: self.scale_value.setEnabled(self.scale_mode.currentData() == "manual"))
        for spec in ((0, 0, "实际/设定容差", self.gauge_tolerance),
                     (0, 2, "趋势时间窗口", self.trend_window),
                     (1, 0, "界面缩放", self.scale_mode),
                     (1, 2, "缩放倍数", self.scale_value)):
            self._field(grid, *spec)
        box.addLayout(grid)
        box.addWidget(QLabel(
            "界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数"
            "（1.25 / 1.5 最清晰）。"))
        box.addWidget(QLabel("超出容差视为未到位。"))
        layout.addWidget(card); layout.addStretch(1)
        return w
    # -- safety page ----------------------------------------------------
    def _build_safety(self) -> QWidget:
        w = QWidget(); layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(10)
        card, box = self._card("保护策略"); grid = self._form_grid(110, 110)
        self.failure_combo = self._combo(
            (("全部关断（安全）", "shut_all"), ("保持当前设定", "hold")),
            self.cfg.safety.on_failure)
        self.crash_combo = self._combo(
            (("保证实际流量归零（关阀并归零）", "zero"),
             ("保持实际流量不变（不关阀、不设零）", "keep")),
            getattr(self.cfg, "crash_policy", "zero"))
        self.poll_ms = QSpinBox(); self.poll_ms.setRange(100, 10000)
        self.poll_ms.setSingleStep(50); self.poll_ms.setSuffix(" ms"); self.poll_ms.setValue(self.cfg.safety.poll_interval_ms)
        self.ramp = self._double(
            0, 60, self.cfg.safety.ramp_seconds, decimals=1, suffix=" s")
        self.tolerance = self._double(
            0, 100, self.cfg.safety.verify_tolerance, decimals=3)
        self.tolerance.setSpecialValueText("自动")
        for spec in ((0, 0, "写入失败时", self.failure_combo),
                     (1, 0, "窗口崩溃/失联时", self.crash_combo),
                     (0, 2, "轮询间隔", self.poll_ms),
                     (2, 0, "设定值渐变时间", self.ramp),
                     (2, 2, "回读容差", self.tolerance)):
            self._field(grid, *spec)
        box.addLayout(grid)
        hint = QLabel(
            "全部归零 = 设定值归零 + 关闭设备内部阀门（HC 保持）；串口保持连接，"
            "设备仍在线可读，不会断开设备或断电。再次应用任何设定会自动解除关阀。"
            "“斜坡时间”是设定值从当前值渐变到目标值所用的时间，0 表示立即跳变；"
            "回读容差选“自动”时按量程的 0.1% 计算。")
        hint.setWordWrap(True); hint.setObjectName("statusText")
        box.addWidget(hint); layout.addWidget(card); layout.addStretch(1)
        return w
    # -- save / collect -------------------------------------------------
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
        self.cfg = new; save_config(self.cfg); self.updated = True
        self.ui_scale = float(getattr(new, "ui_scale", 1.0))
        new_mode = getattr(new, "ui_scale_mode", "auto")
        new_scale = float(getattr(new, "ui_scale", 1.0))
        if (new_mode, round(new_scale, 4)) != (old_mode, round(old_scale, 4)):
            from ..relaunch import restart_application
            box = QMessageBox(self); box.setWindowTitle("需要重启")
            box.setText("界面缩放已修改，需要重启软件后生效。")
            box.setInformativeText("现在重启，还是稍后手动重启？")
            restart = box.addButton("重启", QMessageBox.AcceptRole)
            box.addButton("稍后", QMessageBox.RejectRole); box.exec()
            if box.clickedButton() is restart:
                restart_application()
        return True
    def apply_changes(self) -> None:
        """Save and stay open, so switching tabs no longer loses edits."""
        if not self._save():
            return
        self.apply_btn.setText("已应用")
        QTimer.singleShot(1200, lambda: self.apply_btn.setText("应用"))
    def accept(self) -> None:
        if self._save():
            super().accept()
    def _collect(self) -> AppConfig:
        def cell(table: QTableWidget, row: int, column: int) -> str:
            return self._text(table, row, column, strip=True)
        ports = []
        for row in range(self.port_table.rowCount()):
            combo = self.port_table.cellWidget(row, 6)
            ports.append(PortConfig(
                id=cell(self.port_table, row, 0) or f"port{row + 1}",
                port=cell(self.port_table, row, 1),
                baud=int(float(cell(self.port_table, row, 2) or "19200")),
                vid=cell(self.port_table, row, 3),
                pid=cell(self.port_table, row, 4),
                serial_number=cell(self.port_table, row, 5),
                protocol="modbus" if combo is not None
                and combo.currentText().lower() == "modbus" else "ascii"))
        mappings = []
        for row in range(self.mapping_table.rowCount()):
            combo = self.mapping_table.cellWidget(row, 2)
            column = str((combo.currentData()
                          if isinstance(combo, QComboBox) else None) or "").upper()
            id_item = self.mapping_table.item(row, 0)
            mappings.append(MappingConfig(
                device_id=(id_item.data(Qt.UserRole)
                           if id_item and id_item.data(Qt.UserRole)
                           else cell(self.mapping_table, row, 0)),
                column=column,
                header=dict(self.available_columns).get(
                    column, cell(self.mapping_table, row, 3)),
                scale=float(cell(self.mapping_table, row, 4) or "1"),
                offset=float(cell(self.mapping_table, row, 5) or "0"),
                blank=cell(self.mapping_table, row, 6) or "error"))
        new = copy.deepcopy(self.cfg)
        new.ports = ports; new.devices = copy.deepcopy(self.cfg.devices)
        new.excel.mappings = mappings
        new.safety.on_failure = str(self.failure_combo.currentData() or "shut_all")
        new.crash_policy = str(self.crash_combo.currentData() or "zero")
        new.ui_scale_mode = str(self.scale_mode.currentData() or "auto"); new.ui_scale = float(self.scale_value.value())
        new.safety.poll_interval_ms = self.poll_ms.value(); new.safety.ramp_seconds = self.ramp.value()
        new.safety.verify_tolerance = self.tolerance.value(); new.safety.hard_shut = True
        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value(); new.ui_trend_window_s = float(self.trend_window.value())
        return new
