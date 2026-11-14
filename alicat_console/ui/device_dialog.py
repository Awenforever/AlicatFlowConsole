
"""Per-device settings dialog.

The old dialog was a tab bar plus one long form: the tabs said nothing about
what they meant, and the fields were ordered by how the config class happens
to be laid out rather than by what the operator is doing.  This version keeps
one device on screen and groups its settings into flat cards — identity,
measurement, data source, live readback — with the same visual language as the
Excel import dialog (white cards on a light page, no heavy borders).
"""
from __future__ import annotations

import copy

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QTabBar,
    QVBoxLayout, QWidget,
)

from ..models import AppConfig, DeviceConfig, MappingConfig
from ..units import FLOW_UNITS
from .theme import POPUP_STYLE, draw_flat_check


class FlatCheckBox(QCheckBox):
    """A checkbox drawn with the same flat box as the import dialog."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(20)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(1.0, (self.height() - 15) / 2.0, 15.0, 15.0)
        state = (Qt.CheckState.Checked if self.isChecked()
                 else Qt.CheckState.Unchecked)
        draw_flat_check(painter, box, state)
        painter.setPen(QColor("#101828" if self.isEnabled() else "#98A2B3"))
        painter.setFont(self.font())
        painter.drawText(QRectF(23.0, 0.0, self.width() - 24.0, self.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.text())
        painter.end()


class DeviceConfigDialog(QDialog):
    """Edit one device without losing sight of which device it is."""

    DEVICE_ROLES = (("燃料", "fuel"), ("稀释气", "diluent"),
                    ("伴流气体", "coflow"), ("未分类", "unknown"))
    BLANK_POLICIES = (("报错并阻止应用", "error"),
                      ("按 0 处理", "zero"),
                      ("沿用上一工况", "hold"))
    COMMON_GASES = ("CH4", "C2H4", "C2H2", "C2H6", "C3H8", "N2", "Air",
                    "CO2", "CO", "H2", "O2", "Ar", "He")

    def __init__(self, cfg: AppConfig, device: DeviceConfig,
                 mapping: MappingConfig | None,
                 available_columns: list[tuple[str, str]] | None = None,
                 snapshot=None, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.devices = [d for d in cfg.devices if d.enabled] or [device]
        self.device = copy.deepcopy(device)
        self.mapping = copy.deepcopy(mapping)
        self.all_mappings = list(cfg.excel.mappings)
        self.available_columns = available_columns or []
        self.snapshot = snapshot
        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None
        self.setWindowTitle("设备设置")
        self.resize(920, 560)
        self.setStyleSheet(self._style())

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        title = QLabel("设备设置")
        title.setObjectName("dlgTitle")
        root.addWidget(title)
        hint = QLabel("只影响这一台设备。单位会写进仪表并回读确认；"
                      "气体目前只改软件期望值，仪表回读不一致时预检会拦下。")
        hint.setObjectName("dlgHint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        # Device switching stays a tab bar (as before): the tabs name the
        # devices, and the sections below are the part that gets split.
        self.device_tabs = QTabBar()
        self.device_tabs.setObjectName("deviceTabs")
        self.device_tabs.setExpanding(False)
        self.device_tabs.setDrawBase(False)
        for item in self.devices:
            self.device_tabs.addTab(item.label or item.id)
        self.device_tabs.setCurrentIndex(
            next((i for i, item in enumerate(self.devices)
                  if item.id == device.id), 0)
        )
        self.device_tabs.setVisible(len(self.devices) > 1)
        self.device_buttons: list[QPushButton] = []
        root.addWidget(self.device_tabs)

        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("settingsBody")
        # Two columns of sections: identity and measurement on the left,
        # data source and read-back on the right.  Each section keeps the
        # internal arrangement it already had.
        body_columns = QHBoxLayout(body)
        body_columns.setContentsMargins(0, 0, 0, 0)
        body_columns.setSpacing(10)
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(10)
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(10)
        body_columns.addLayout(left_col, 1)
        body_columns.addLayout(right_col, 1)

        self.label_edit, self.unit_id_edit, self.port_combo, self.role_combo = (
            self._build_identity(left_col))
        (self.gas_combo, self.unit_combo, self.full_scale, self.max_setpoint,
         self.pipe_diameter, self.gas_check) = self._build_measurement(left_col)
        (self.source_combo, self.scale, self.offset,
         self.blank_combo) = self._build_source(right_col)
        self._build_readback(right_col)
        left_col.addStretch(1)
        right_col.addStretch(1)

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.feedback = QLabel("")
        self.feedback.setObjectName("dlgError")
        self.feedback.setWordWrap(True)
        footer.addWidget(self.feedback, 1)
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.save_btn = QPushButton("保存")
        self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.accept)
        footer.addWidget(self.save_btn)
        root.addLayout(footer)

        for combo in self.findChildren(QComboBox):
            combo.view().setStyleSheet(POPUP_STYLE)
            combo.view().setFrameShape(QFrame.NoFrame)
        self.device_tabs.currentChanged.connect(self._select_device_index)
        self._select_device(device.id)

    # -- layout helpers -------------------------------------------------
    @staticmethod
    def _chip_text(device: DeviceConfig) -> str:
        gas = (device.gas or "—").strip() or "—"
        return f"{gas} · {device.unit_id}"

    def _card(self, parent_layout: QVBoxLayout, title: str, hint: str = ""):
        card = QFrame()
        card.setObjectName("settingsCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 11, 14, 12)
        lay.setSpacing(8)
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
        lay.addLayout(head)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnMinimumWidth(0, 60)
        grid.setColumnMinimumWidth(2, 60)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        lay.addLayout(grid)
        parent_layout.addWidget(card)
        return grid

    @staticmethod
    def _row(grid: QGridLayout, row: int, label: str, widget: QWidget,
             hint: str = "", col: int = 0, span: int = 0) -> int:
        """Place one label+field pair at col 0 (left) or 2 (right).

        The explanation travels as a tooltip: a hint line under every field
        doubled the height and forced the two columns wider than the dialog.
        """
        name = QLabel(label)
        name.setObjectName("fieldLabel")
        grid.addWidget(name, row, col, Qt.AlignRight | Qt.AlignVCenter)
        if span:
            grid.addWidget(widget, row, col + 1, 1, 4 - col - 1)
        else:
            grid.addWidget(widget, row, col + 1)
        if hint:
            widget.setToolTip(hint)
            name.setToolTip(hint)
        return row + 1

    # -- sections -------------------------------------------------------
    def _build_identity(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "身份", "本地名称与总线寻址")
        label_edit = QLineEdit()
        label_edit.setPlaceholderText("例如 CH4 主流量")
        row = self._row(grid, 0, "显示名称", label_edit, span=1)

        unit_id_edit = QLineEdit()
        unit_id_edit.setMaxLength(1)
        unit_id_edit.setFixedWidth(54)
        unit_id_edit.setAlignment(Qt.AlignCenter)
        unit_id_edit.setToolTip("单个字母 A–Z，同一串口内不能重复")
        port_combo = QComboBox()
        for port in self.cfg.ports:
            port_name = getattr(port, "port", "") or ""
            text = f"{port.id} · {port_name}" if port_name else port.id
            port_combo.addItem(text, port.id)
        self._row(grid, row, "Unit ID", unit_id_edit)
        self._row(grid, row, "串口组", port_combo, col=2)
        row += 1

        role_combo = QComboBox()
        for role_label, role_value in self.DEVICE_ROLES:
            role_combo.addItem(role_label, role_value)
        self._row(grid, row, "实验角色", role_combo)
        return label_edit, unit_id_edit, port_combo, role_combo

    def _build_measurement(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "测量", "满量程同时是百分比基准与安全上限")
        gas_combo = QComboBox()
        gas_combo.setEditable(True)
        gas_combo.addItems(self.COMMON_GASES)
        unit_combo = QComboBox()
        unit_combo.setEditable(True)
        unit_combo.addItems(list(FLOW_UNITS))
        self._row(grid, 0, "期望气体", gas_combo)
        self._row(grid, 0, "单位", unit_combo, col=2)

        full_scale = QDoubleSpinBox()
        full_scale.setRange(0, 1e9)
        full_scale.setDecimals(3)
        full_scale.setGroupSeparatorShown(True)
        max_setpoint = QDoubleSpinBox()
        max_setpoint.setRange(0, 1e9)
        max_setpoint.setDecimals(3)
        max_setpoint.setGroupSeparatorShown(True)
        self._row(grid, 1, "满量程", full_scale)
        self._row(grid, 1, "最大设定", max_setpoint, col=2)

        pipe = QDoubleSpinBox()
        pipe.setRange(0, 1000)
        pipe.setDecimals(2)
        pipe.setSuffix(" mm")
        gas_check = FlatCheckBox("应用前校验回读气体")
        self._row(grid, 2, "管径", pipe, hint="用于估算流速；0 表示不计算")
        self._row(grid, 2, "气体校验", gas_check, col=2)
        return gas_combo, unit_combo, full_scale, max_setpoint, pipe, gas_check

    def _build_source(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "数据来源", "Excel 里喂给这台设备的那一列")
        source_combo = QComboBox()
        self._row(grid, 0, "来源列", source_combo, span=1,
                  hint="一个来源列只能属于一台设备")
        scale = QDoubleSpinBox()
        scale.setRange(-1e9, 1e9)
        scale.setDecimals(6)
        offset = QDoubleSpinBox()
        offset.setRange(-1e9, 1e9)
        offset.setDecimals(6)
        # One field per line here: this card sits in the narrow column and two
        # pairs on a line pushed the last field past the dialog edge.
        self._row(grid, 1, "倍率", scale, span=1,
                  hint="列值 × 倍率 + 偏移 = 下发值")
        self._row(grid, 2, "偏移", offset, span=1)
        blank_combo = QComboBox()
        for blank_label, blank_value in self.BLANK_POLICIES:
            blank_combo.addItem(blank_label, blank_value)
        self._row(grid, 3, "空值策略", blank_combo, span=1)
        return source_combo, scale, offset, blank_combo

    def _build_readback(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "仪表回读", "每次应用前的核对依据")
        self.info_label = QLabel()
        self.info_label.setObjectName("readback")
        self.info_label.setWordWrap(True)
        self.info_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        grid.addWidget(self.info_label, 0, 0, 1, 2)

    # -- device switching ----------------------------------------------
    def _select_device_index(self, index: int) -> None:
        if index < 0 or index >= len(self.devices):
            return
        self._select_device(self.devices[index].id)

    def _select_device(self, device_id: str, initial: bool = False) -> None:
        device = next((d for d in self.devices if d.id == device_id), None)
        if device is None:
            return
        self.device = copy.deepcopy(device)
        self.mapping = next(
            (copy.deepcopy(m) for m in self.cfg.excel.mappings
             if m.device_id == device.id),
            None,
        )
        for chip, item in zip(self.device_buttons, self.devices):
            chip.setChecked(item.id == device_id)
        self.label_edit.setText(device.label)
        self.gas_combo.setCurrentText(device.gas or "")
        role_index = self.role_combo.findData((device.role or "unknown").lower())
        self.role_combo.setCurrentIndex(max(0, role_index))
        self.unit_combo.setCurrentText(device.unit or "SCCM")
        if self.port_combo.findData(device.port_id) < 0:
            self.port_combo.addItem(device.port_id, device.port_id)
        self.port_combo.setCurrentIndex(
            max(0, self.port_combo.findData(device.port_id)))
        self.unit_id_edit.setText(device.unit_id)
        self.full_scale.setValue(device.full_scale)
        self.max_setpoint.setValue(device.max_setpoint)
        self.pipe_diameter.setValue(device.pipe_diameter_mm)
        self.gas_check.setChecked(bool(device.gas_check))
        self._fill_sources()
        self.scale.setValue(self.mapping.scale if self.mapping else 1.0)
        self.offset.setValue(self.mapping.offset if self.mapping else 0.0)
        blank = self.mapping.blank if self.mapping else "error"
        index = self.blank_combo.findData("hold" if blank == "previous" else blank)
        self.blank_combo.setCurrentIndex(max(0, index))
        self._refresh_readback()
        if not initial:
            self.feedback.setText("")

    def _fill_sources(self) -> None:
        current = self.mapping.column if self.mapping else ""
        self.source_combo.clear()
        self.source_combo.addItem("未关联（不喂数据）", "")
        choices = list(self.available_columns)
        if current and current not in [letter for letter, _header in choices]:
            header = self.mapping.header if self.mapping else current
            choices.append((current, header or f"列 {current}"))
        if not choices:
            choices = [(chr(ord("A") + i), f"列 {chr(ord('A') + i)}")
                       for i in range(12)]
        for letter, header in choices:
            self.source_combo.addItem(f"{letter} — {header}", letter)
        index = self.source_combo.findData(current) if current else 0
        self.source_combo.setCurrentIndex(max(0, index))

    def _refresh_readback(self) -> None:
        snap = self.snapshot
        if snap is None:
            self.info_label.setText("尚未连接：连接后可在这里看到仪表实际回读。")
            return
        status = "、".join(getattr(snap, "status", []) or []) or "正常"
        self.info_label.setText(
            "气体 {gas}    单位 {unit}\n"
            "设定 {sp}    实际 {actual}\n"
            "固件 {fw}    控制变量 {cv}\n"
            "状态 {status}    错误 {err}".format(
                gas=getattr(snap, "gas", "—") or "—",
                unit=getattr(snap, "unit_label", "—") or "—",
                sp=self._num(getattr(snap, "setpoint", None)),
                actual=self._num(getattr(snap, "mass_flow", None)),
                fw=getattr(snap, "firmware", "—") or "—",
                cv=getattr(snap, "control_variable", "—") or "—",
                status=status,
                err=getattr(snap, "error", "—") or "—",
            )
        )

    @staticmethod
    def _num(value) -> str:
        if value is None:
            return "—"
        try:
            return f"{float(value):.4g}"
        except (TypeError, ValueError):
            return str(value)

    # -- accept ---------------------------------------------------------
    def _fail(self, message: str) -> None:
        self.feedback.setText(message)
        self.feedback.setVisible(True)

    def accept(self) -> None:  # noqa: D102 - Qt override
        self.feedback.setText("")
        unit_id = self.unit_id_edit.text().strip().upper()[:1]
        label = self.label_edit.text().strip()
        gas = self.gas_combo.currentText().strip()
        if not label:
            self._fail("显示名称不能为空。")
            return
        if not unit_id or not unit_id.isalpha():
            self._fail("Unit ID 必须是单个字母 A–Z。")
            return
        if self.full_scale.value() <= 0:
            self._fail("满量程必须大于 0。")
            return
        if self.max_setpoint.value() <= 0:
            self._fail("最大设定必须大于 0。")
            return
        if self.max_setpoint.value() > self.full_scale.value():
            self._fail("最大设定不能超过满量程。")
            return
        column = str(self.source_combo.currentData() or "")
        if column:
            owner = next(
                (m.device_id for m in self.all_mappings
                 if m.enabled and m.column == column
                 and m.device_id != self.device.id),
                None,
            )
            if owner is not None:
                other = next((d for d in self.cfg.devices if d.id == owner), None)
                self._fail(
                    f"列 {column} 已属于 {other.label if other else owner}；"
                    "一个来源列只能属于一台设备，请先在那里解除关联。"
                )
                return

        dev = copy.deepcopy(self.device)
        dev.label = label
        dev.gas = gas
        dev.role = str(self.role_combo.currentData() or "unknown")
        dev.unit = self.unit_combo.currentText().strip() or dev.unit
        dev.port_id = str(self.port_combo.currentData() or dev.port_id)
        dev.unit_id = unit_id
        dev.full_scale = float(self.full_scale.value())
        dev.max_setpoint = float(self.max_setpoint.value())
        dev.pipe_diameter_mm = float(self.pipe_diameter.value())
        dev.gas_check = self.gas_check.isChecked()

        mapping = copy.deepcopy(self.mapping) if self.mapping else MappingConfig(
            device_id=dev.id, column=column)
        mapping.device_id = dev.id
        mapping.column = column
        headers = dict(self.available_columns)
        mapping.header = headers.get(column, mapping.header or column)
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = str(self.blank_combo.currentData() or "error")
        mapping.associated = bool(column)
        self.result_device = dev
        self.result_mapping = mapping
        self.mapping = mapping
        super().accept()

    # -- style ----------------------------------------------------------
    @staticmethod
    def _style() -> str:
        return _style_dialog()

def _chevron_pixmap_path() -> str:
    """Write a tiny chevron PNG once and return its path for the style sheet.

    Qt style sheets cannot take a QIcon, and the platform arrow turns into a
    grey block once the combo box gets a custom border radius.  Drawing our own
    keeps the flat look identical everywhere.
    """
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

    path = Path(tempfile.gettempdir()) / "alicat-ui-chevron.png"
    if path.exists() and path.stat().st_size > 0:
        return str(path)
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor("#667085"), 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([QPointF(5, 7.5), QPointF(9, 11.5), QPointF(13, 7.5)])
    painter.end()
    pixmap.save(str(path), "PNG")
    return str(path)


def _style_dialog() -> str:
    chevron = _chevron_pixmap_path().replace("\\", "/")
    return """
            QDialog { background: #F6F8FB; }
            QLabel#dlgTitle { font-size: 17px; font-weight: 700; color: #101828; }
            QLabel#dlgHint { font-size: 11.5px; color: #667085; }
            QLabel#cardTitle { font-size: 12.5px; font-weight: 700; color: #101828; }
            QLabel#cardHint { font-size: 11px; color: #98A2B3; }
            QLabel#fieldLabel { font-size: 11.5px; color: #475467; }
            QLabel#fieldHint { font-size: 10.5px; color: #98A2B3; }
            QLabel#readback {
                font-family: 'Cascadia Mono', 'Consolas', monospace;
                font-size: 11.5px; color: #344054;
                background: #F8FAFC; border: 1px solid #EAECF0;
                border-radius: 8px; padding: 9px 11px;
            }
            QLabel#dlgError { font-size: 11.5px; color: #C0322F; }
            QFrame#settingsCard {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px;
            }
            QScrollArea#settingsScroll { background: transparent; border: none; }
            QWidget#settingsBody { background: transparent; }
            QPushButton#deviceChip {
                background: #F2F4F7; color: #475467; border: 1px solid transparent;
                border-radius: 13px; padding: 4px 12px; font-size: 11.5px;
            }
            QPushButton#deviceChip:hover { background: #EAF0F7; }
            QPushButton#deviceChip:checked {
                background: #EFF4FF; color: #1D4ED8; border-color: #C7DBFF;
                font-weight: 600;
            }
            QLineEdit, QComboBox, QDoubleSpinBox {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 5px 9px; min-height: 20px;
                font-size: 12px; color: #101828;
                selection-background-color: #D6E6FF; selection-color: #101828;
            }
            QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {
                border-color: #316CF4;
            }
            QComboBox { padding-right: 22px; }
            QComboBox::drop-down {
                subcontrol-origin: padding; subcontrol-position: center right;
                width: 20px; border: none; background: transparent;
            }
            QComboBox::down-arrow { image: url(CHEVRON_URL); width: 12px; height: 12px; }
            QDoubleSpinBox { padding-right: 6px; }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 0; height: 0; border: none;
            }
            QComboBox QAbstractItemView {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 8px; padding: 4px; outline: 0;
                selection-background-color: #EFF4FF;
                selection-color: #1D4ED8;
            }
            QCheckBox { font-size: 11.5px; color: #344054; spacing: 7px; }
            QPushButton {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 6px 16px; font-size: 12px;
                color: #344054;
            }
            QPushButton:hover { background: #F2F4F7; }
            QPushButton#primary {
                background: #316CF4; border-color: #316CF4; color: #FFFFFF;
                font-weight: 600;
            }
            QPushButton#primary:hover { background: #245FD8; }
            QPushButton#ghost { background: transparent; border-color: #D0D5DD; }
        """.replace("CHEVRON_URL", chevron)