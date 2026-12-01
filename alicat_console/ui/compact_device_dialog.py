"""Compact per-device settings dialog; drop-in replacement for
DeviceConfigDialog in device_dialog.py. It does not import that module (a
re-export there would cycle): MacDialog and CleanCombo are canonical. The form
is built from the card specs below; constructor, per-device drafts, validation,
read-back, buttons and the collected DeviceConfig/MappingConfig are unchanged.
"""
from __future__ import annotations

import copy
import string
import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)

from ..models import AppConfig, DeviceConfig, MappingConfig
from .clean_combo import CleanCombo as _CleanCombo
from .mac_chrome import MacDialog
from .theme import POPUP_STYLE, draw_flat_check

__all__ = ["DeviceConfigDialog", "FlatCheckBox", "FlatCombo", "ReadbackTile"]


class ReadbackTile(QFrame):
    """One quiet metric: a small caption above a single value."""

    def __init__(self, caption, parent=None):
        super().__init__(parent)
        self.setObjectName("readbackTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4); layout.setSpacing(0)
        self.caption = QLabel(caption); self.caption.setObjectName("tileCaption")
        self.value = QLabel("—"); self.value.setObjectName("tileValue")
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.caption); layout.addWidget(self.value)

    def set_value(self, text):
        text = str(text)
        if self.value.text() != text: self.value.setText(text)


class FlatCheckBox(QCheckBox):
    """Checkbox drawn with the import dialog box: white, then blue + tick."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor); self.setMinimumHeight(20)

    def paintEvent(self, event):  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(1.0, (self.height() - 15) / 2.0, 15.0, 15.0)
        draw_flat_check(painter, box, Qt.CheckState.Checked if self.isChecked()
                        else Qt.CheckState.Unchecked)
        painter.setPen(QColor("#101828" if self.isEnabled() else "#98A2B3"))
        painter.setFont(self.font())
        painter.drawText(QRectF(23.0, 0.0, self.width() - 24.0, self.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, self.text())
        painter.end()


class FlatCombo(_CleanCombo):
    """Backward-compatible name; all combos now use CleanCombo."""


_DEVICE_ROLES = (("燃料", "fuel"), ("稀释气", "diluent"),
                 ("伴流气体", "coflow"), ("未分类", "unknown"))
_BLANK_POLICIES = (("报错并阻止应用", "error"), ("按 0 处理", "zero"),
                   ("沿用上一工况", "hold"))
_COMMON_GASES = ("CH4", "C2H4", "C2H2", "C2H6", "C3H8", "N2", "Air",
                 "CO2", "CO", "H2", "O2", "Ar", "He")
_READBACK = ("气体", "单位", "设定", "实际", "固件", "控制变量", "状态", "错误")

# One row is (attribute, kind, label, options); kinds: line / ro / combo /
# spin / check / formula.  Adding a field is adding a row, not a method.
_IDENTITY = ("身份", "本地名称与总线寻址", (
    ("label_edit", "line", "显示名称", {"placeholder": "例如 CH4 主流量"}),
    ("unit_id_edit", "combo", "Unit ID", {"items": "letters", "width": 74}),
    ("port_combo", "combo", "串口组", {"items": "ports"}),
    ("role_combo", "combo", "实验角色", {"items": "roles"})))
_MEASURE = ("测量", "满量程同时是百分比基准与安全上限", (
    ("gas_combo", "combo", "期望气体", {"items": "gases"}),
    ("unit_combo", "ro", "单位", {"placeholder": "—"}),
    ("full_scale", "spin", "满量程", {"range": (0, 1e9), "decimals": 3, "group": True}),
    ("max_setpoint", "spin", "最大设定", {"range": (0, 1e9), "decimals": 3, "group": True}),
    ("pipe_diameter", "spin", "管径", {"range": (0, 1000), "decimals": 2, "suffix": " mm",
                                      "hint": "用于估算流速；0 表示不计算"}),
    ("gas_check", "check", "气体校验", {"text": "应用前校验仪表回读的气体"})))
_SOURCE = ("数据来源", "", (
    (None, "formula", "来源列", {}),
    ("blank_combo", "combo", "空值策略", {"items": "blanks"})))

_DIALOG_QSS = """
QDialog { background: #F6F8FB; } QLabel#dlgTitle { font-size: 17px; font-weight: 700; color: #101828; } QLabel#dlgHint { font-size: 11.5px; color: #667085; }
QLabel#cardTitle { font-size: 12.5px; font-weight: 700; color: #101828; } QLabel#cardHint { font-size: 11px; color: #98A2B3; } QLabel#fieldLabel { font-size: 11.5px; color: #475467; }
QLabel#fieldHint { font-size: 10.5px; color: #98A2B3; } QLabel#dlgError { font-size: 11.5px; color: #C0322F; } QLabel#formulaMark { color: #98A2B3; font-size: 12px; }
QFrame#readbackTile { background: #F8FAFC; border: 1px solid #EFF2F6; border-radius: 8px; } QLabel#tileCaption { font-size: 11px; color: #98A2B3; }
QLabel#tileValue { font-family: 'SF Mono', 'Cascadia Mono', 'Consolas', monospace; font-size: 15px; font-weight: 600; color: #1D2939; }
QFrame#settingsCard { background: #FFFFFF; border: 1px solid #EAECF0; border-radius: 10px; } QScrollArea#settingsScroll { background: transparent; border: none; }
QWidget#settingsBody { background: transparent; } QFrame#chipRule { background: #EAECF0; border: none; }
QPushButton#deviceChip { background: transparent; color: #667085; border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 7px 16px 6px 16px; font-size: 12px; }
QPushButton#deviceChip:hover { color: #344054; background: #EEF2F7; } QPushButton#deviceChip:checked { color: #101828; font-weight: 600; background: #FFFFFF; border-bottom: 2px solid #316CF4; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QLineEdit, QComboBox, QDoubleSpinBox { background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 7px; padding: 5px 9px; min-height: 20px; font-size: 12px; color: #101828; selection-background-color: #D6E6FF; selection-color: #101828; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #316CF4; } QComboBox { padding-right: 26px; } QComboBox::drop-down { width: 0px; border: none; background: transparent; }
QComboBox::down-arrow { image: none; width: 0px; height: 0px; } QDoubleSpinBox { padding-right: 6px; } QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0; height: 0; border: none; }
QComboBox QAbstractItemView { background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 8px; padding: 4px; outline: 0; selection-background-color: transparent; selection-color: #101828; }
QComboBox QAbstractItemView::item { padding: 6px 9px; border: none; border-radius: 6px; min-height: 18px; } QComboBox QAbstractItemView::item:selected { background: #EFF4FF; color: #1D4ED8; border: none; outline: none; }
QCheckBox { font-size: 11.5px; color: #344054; spacing: 7px; } QPushButton { background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 7px; padding: 6px 16px; font-size: 12px; color: #344054; }
QPushButton:hover { background: #F2F4F7; } QPushButton#primary { background: #316CF4; border-color: #316CF4; color: #FFFFFF; font-weight: 600; } QPushButton#primary:hover { background: #245FD8; }
QPushButton#ghost { background: transparent; border-color: #D0D5DD; }
"""


class DeviceConfigDialog(MacDialog):
    """Edit one device without losing sight of which device it is."""

    DEVICE_ROLES = _DEVICE_ROLES
    BLANK_POLICIES = _BLANK_POLICIES
    COMMON_GASES = _COMMON_GASES

    def __init__(self, cfg: AppConfig, device: DeviceConfig,
                 mapping: MappingConfig | None,
                 available_columns: list[tuple[str, str]] | None = None,
                 snapshot=None, parent=None, snapshot_for=None):
        super().__init__(parent)
        self.cfg = cfg
        self.devices = [d for d in cfg.devices if d.enabled] or [device]
        self.device = copy.deepcopy(device)
        self.mapping = copy.deepcopy(mapping)
        self.all_mappings = list(cfg.excel.mappings)
        self.available_columns = available_columns or []
        self.snapshot = snapshot
        self.snapshot_for = snapshot_for
        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None
        # The form is not readable until built, and every device page keeps its
        # own draft so a chip switch never loses what was typed.
        self._loading = True
        self._drafts: dict[str, DeviceConfig] = {}
        self._draft_mappings: dict[str, MappingConfig] = {}
        self._dirty: list[str] = []
        self.result_devices: list[DeviceConfig] = []
        self.result_mappings: list[MappingConfig] = []
        self.setWindowTitle("设备设置")
        self.resize(840, 572)
        self.setStyleSheet(self._style())
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 10); root.setSpacing(10)
        root.addLayout(self._build_picker())
        rule = QFrame(); rule.setObjectName("chipRule"); rule.setFixedHeight(1)
        root.addWidget(rule)
        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll"); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(); body.setObjectName("settingsBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0); body_layout.setSpacing(8)
        body_layout.addWidget(self._build_readback())
        columns, left_col, right_col = QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0); columns.setSpacing(10)
        for col in (left_col, right_col):
            col.setContentsMargins(0, 0, 0, 0); col.setSpacing(8)
        columns.addLayout(left_col, 1); columns.addLayout(right_col, 1)
        body_layout.addLayout(columns, 1)
        self._build_card(left_col, _IDENTITY)
        # Sized at runtime so both columns end flush; a flexible stretch would
        # swallow every spare pixel into one hole.
        self._left_gap = QSpacerItem(0, 8, QSizePolicy.Minimum, QSizePolicy.Fixed)
        left_col.addItem(self._left_gap)
        self._build_card(left_col, _SOURCE)
        self._identity_card = self._card_of(self.label_edit)
        self._source_card = self._card_of(self.source_combo)
        grid = self._build_card(right_col, _MEASURE)
        self._measure_grid = grid; self._measure_card = grid.parentWidget()
        right_col.setStretch(0, 1); right_col.addStretch(1)
        left_col.addStretch(1)
        scroll.setWidget(body); root.addWidget(scroll, 1)
        root.addLayout(self._build_footer())
        for combo in self.findChildren(QComboBox):
            combo.view().setStyleSheet(POPUP_STYLE)
            combo.view().setFrameShape(QFrame.NoFrame)
        self._select_device(device.id)
        self._loading = False


    # -- construction ----------------------------------------------------
    def _build_picker(self):
        picker = QHBoxLayout()
        picker.setContentsMargins(0, 2, 0, 0); picker.setSpacing(2)
        self.device_buttons = []
        for item in self.devices:
            chip = QPushButton(self._chip_text(item)); chip.setCheckable(True)
            chip.setObjectName("deviceChip"); chip.setCursor(Qt.PointingHandCursor)
            # The active chip is bold, so its plain size hint is too narrow.
            bold = QFont(chip.font()); bold.setBold(True)
            chip.setMinimumWidth(
                QFontMetrics(bold).horizontalAdvance(chip.text()) + 40)
            chip.setToolTip(f"{item.label or item.id} · Unit {item.unit_id}")
            chip.clicked.connect(
                lambda _c=False, dev_id=item.id: self._select_device(dev_id))
            picker.addWidget(chip); self.device_buttons.append(chip)
        picker.addStretch(1)
        if len(self.devices) == 1:
            for chip in self.device_buttons: chip.setVisible(False)
        return picker

    def _build_footer(self):
        footer = QHBoxLayout(); footer.setSpacing(8)
        self.feedback = QLabel(""); self.feedback.setObjectName("dlgError")
        self.feedback.setWordWrap(True); footer.addWidget(self.feedback, 1)
        cancel = QPushButton("取消"); cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject); footer.addWidget(cancel)
        self.apply_btn = QPushButton("应用"); self.apply_btn.setObjectName("ghost")
        self.apply_btn.setToolTip("把当前这一页写进草稿，切换设备不会丢")
        self.apply_btn.clicked.connect(self.apply_current)
        footer.addWidget(self.apply_btn)
        self.save_btn = QPushButton("保存"); self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True); self.save_btn.clicked.connect(self.accept)
        footer.addWidget(self.save_btn)
        return footer

    def _build_readback(self):
        card = QFrame(); card.setObjectName("settingsCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 10); lay.setSpacing(7)
        head = QHBoxLayout(); head.setSpacing(8)
        name = QLabel("仪表回读"); name.setObjectName("cardTitle")
        head.addWidget(name); head.addStretch(1); lay.addLayout(head)
        strip = QHBoxLayout()
        strip.setContentsMargins(0, 0, 0, 0); strip.setSpacing(6)
        self.readback_tiles = {}
        for caption in _READBACK:
            tile = ReadbackTile(caption); strip.addWidget(tile, 1)
            self.readback_tiles[caption] = tile
        lay.addLayout(strip)
        self.info_label = QLabel(); self.info_label.setVisible(False)
        self.info_label.setWordWrap(True)
        return card

    def _build_card(self, parent_layout, spec):
        title, hint, rows = spec
        grid = self._card(parent_layout, title, hint)
        row = 0
        for attr, kind, label, opts in rows:
            row = self._row(grid, row, label, self._field(kind, attr, opts),
                            opts.get("hint", ""))
        return grid

    def _field(self, kind, attr, opts):
        """One form row's widget, driven by the kind and options in the spec."""
        if kind == "formula":
            widget = self._formula()
        elif kind == "combo":
            widget = FlatCombo()
            if opts.get("width"): widget.setFixedWidth(opts["width"])
            for item in self._items(opts.get("items")):
                if isinstance(item, tuple): widget.addItem(item[0], item[1])
                else: widget.addItem(item)
        elif kind == "spin":
            widget = self._spin(*opts["range"], opts["decimals"])
            if opts.get("group"): widget.setGroupSeparatorShown(True)
            if opts.get("suffix"): widget.setSuffix(opts["suffix"])
        elif kind == "check":
            widget = FlatCheckBox(opts.get("text", ""))
        elif kind == "ro":
            # Units are read-only by product decision: a value, not a dropdown.
            widget = QLineEdit(); widget.setReadOnly(True)
            widget.setFocusPolicy(Qt.NoFocus)
            widget.setPlaceholderText(opts.get("placeholder", "—"))
        else:
            widget = QLineEdit()
            if opts.get("placeholder"):
                widget.setPlaceholderText(opts["placeholder"])
        if attr is not None: setattr(self, attr, widget)
        return widget

    def _formula(self):
        """source x scale + offset, laid out as the formula it is."""
        holder = QWidget(); line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0); line.setSpacing(6)
        combo = FlatCombo()
        # Wide enough for the longest item text; the row still shrinks.
        combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        combo.setMaximumWidth(230); combo.setMinimumWidth(150)
        line.addWidget(combo, 3)
        times = QLabel("×"); times.setObjectName("formulaMark")
        line.addWidget(times)
        scale = self._spin(-1e9, 1e9, 6, 98); line.addWidget(scale)
        plus = QLabel("+"); plus.setObjectName("formulaMark"); line.addWidget(plus)
        offset = self._spin(-1e9, 1e9, 6, 98); line.addWidget(offset)
        self.source_combo, self.scale, self.offset = combo, scale, offset
        return holder

    def _items(self, key):
        if key == "letters": return [(ch, ch) for ch in string.ascii_uppercase]
        if key == "ports":
            return [(f"{p.id} · {p.port}" if getattr(p, "port", "") else p.id, p.id)
                    for p in self.cfg.ports]
        if key == "roles": return list(self.DEVICE_ROLES)
        if key == "blanks": return list(self.BLANK_POLICIES)
        return self._gases() if key == "gases" else []

    def _gases(self):
        try:
            from ..gases import gas_names
            gases = gas_names()
        except Exception:
            gases = list(self.COMMON_GASES)
        return gases or list(self.COMMON_GASES)

    @staticmethod
    def _spin(lo, hi, decimals, width=None):
        spin = QDoubleSpinBox(); spin.setRange(lo, hi); spin.setDecimals(decimals)
        if width: spin.setFixedWidth(width)
        return spin

    def _card(self, parent_layout, title, hint=""):
        card = QFrame(); card.setObjectName("settingsCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 10); lay.setSpacing(7)
        head = QHBoxLayout(); head.setSpacing(8)
        name = QLabel(title); name.setObjectName("cardTitle"); head.addWidget(name)
        if hint:
            note = QLabel(hint); note.setObjectName("cardHint")
            head.addWidget(note)
        head.addStretch(1); lay.addLayout(head)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12); grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 62); grid.setColumnStretch(1, 1)
        lay.addLayout(grid); lay.addStretch(1)
        parent_layout.addWidget(card)
        return grid

    @staticmethod
    def _row(grid, row, label, widget, hint=""):
        name = QLabel(label); name.setObjectName("fieldLabel")
        grid.addWidget(name, row, 0, Qt.AlignRight | Qt.AlignVCenter)
        grid.addWidget(widget, row, 1)
        if hint:
            note = QLabel(hint); note.setObjectName("fieldHint")
            note.setWordWrap(True); grid.addWidget(note, row + 1, 1)
            return row + 2
        return row + 1

    @staticmethod
    def _chip_text(device):
        return f"{(device.gas or '—').strip() or '—'} · {device.unit_id}"

    @staticmethod
    def _card_of(widget):
        parent = widget.parentWidget() if widget is not None else None
        while parent is not None:
            if parent.objectName() == "settingsCard": return parent
            parent = parent.parentWidget()
        return None


    # -- layout equalisation ---------------------------------------------
    def showEvent(self, event):  # noqa: N802 - Qt API
        super().showEvent(event)
        QTimer.singleShot(0, self._apply_column_layout)

    def _apply_column_layout(self):
        """Once: equalise the columns, then spend the surplus on row spacing."""
        ident = getattr(self, "_identity_card", None)
        source = getattr(self, "_source_card", None)
        measure = getattr(self, "_measure_card", None)
        gap = getattr(self, "_left_gap", None)
        if None not in (ident, source, measure):
            if gap is not None and gap.sizeHint().height() != 0:
                gap.changeSize(0, 0, QSizePolicy.Minimum, QSizePolicy.Fixed)
            target = ident.sizeHint().height() + 8 + source.sizeHint().height()
            if (measure.minimumHeight() != target
                    or measure.maximumHeight() != target):
                measure.setFixedHeight(target)
        if getattr(self, "_rows_spread", False): return
        self._rows_spread = True
        grid = getattr(self, "_measure_grid", None)
        if grid is None or None in (measure, ident, source): return
        target = ident.sizeHint().height() + 8 + source.sizeHint().height()
        extra = target - measure.sizeHint().height()
        if extra > 2:
            add = max(0, min(8, round(extra / max(1, grid.rowCount() - 1))))
            if add: grid.setVerticalSpacing(grid.verticalSpacing() + add)

    # -- device switching ------------------------------------------------
    def _unit_id(self):
        letter = str(self.unit_id_edit.currentText() or "").strip().upper()[:1]
        if not (letter and letter.isalpha()):
            letter = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        return letter

    def _collect(self, device=None):
        """This page's values as config objects; the widget state stays put."""
        dev = copy.deepcopy(self.device if device is None else device)
        dev.label = self.label_edit.text().strip() or dev.label
        dev.gas = self.gas_combo.currentText().strip()
        dev.role = str(self.role_combo.currentData() or "unknown")
        dev.unit = self.unit_combo.text().strip() or dev.unit
        dev.port_id = str(self.port_combo.currentData() or dev.port_id)
        unit_id = self._unit_id()
        if unit_id and unit_id.isalpha(): dev.unit_id = unit_id
        dev.full_scale = float(self.full_scale.value())
        dev.max_setpoint = float(self.max_setpoint.value())
        dev.pipe_diameter_mm = float(self.pipe_diameter.value())
        dev.gas_check = self.gas_check.isChecked()
        column = str(self.source_combo.currentData() or "")
        mapping = copy.deepcopy(self.mapping) if self.mapping else MappingConfig(
            device_id=dev.id, column=column)
        mapping.device_id = dev.id
        mapping.column = column
        mapping.header = dict(self.available_columns).get(
            column, mapping.header or column)
        from ..units import parse_declared_unit
        mapping.unit = parse_declared_unit(mapping.header) or mapping.unit
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = str(self.blank_combo.currentData() or "error")
        return dev, mapping

    _read_form = _collect

    def _stash_current(self):
        """Keep this page's edits so a chip switch does not throw them away."""
        if self.device is None or getattr(self, "_loading", False): return
        try:
            dev, mapping = self._collect(self.device)
        except Exception:
            return
        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty: self._dirty.append(dev.id)

    def apply_current(self):
        """Write this page into its draft without closing the dialog."""
        self._stash_current()
        self.feedback.setStyleSheet("color:#027A48;")
        self.feedback.setText(
            f"{self.device.label}: 已应用草稿（切换设备不会丢失；点保存写入配置）。")


    def _select_device(self, device_id, initial=False):
        device = next((d for d in self.devices if d.id == device_id), None)
        if device is None: return
        if not initial and self.device is not None: self._stash_current()
        device = self._drafts.get(device.id, device)
        self.device = copy.deepcopy(device)
        self.mapping = self._draft_mappings.get(device.id) or next(
            (copy.deepcopy(m) for m in self.cfg.excel.mappings
             if m.device_id == device.id), None)
        for chip, item in zip(self.device_buttons, self.devices):
            chip.setChecked(item.id == device_id)
        self.label_edit.setText(device.label)
        gas_value = device.gas or ""
        gas_idx = self.gas_combo.findText(gas_value)
        if gas_value and gas_idx < 0:
            self.gas_combo.addItem(gas_value)
            gas_idx = self.gas_combo.count() - 1
        self.gas_combo.setCurrentIndex(max(0, gas_idx))
        self.role_combo.setCurrentIndex(
            max(0, self.role_combo.findData((device.role or "unknown").lower())))
        self.unit_combo.setText(device.unit or "—")
        if self.port_combo.findData(device.port_id) < 0:
            self.port_combo.addItem(device.port_id, device.port_id)
        self.port_combo.setCurrentIndex(
            max(0, self.port_combo.findData(device.port_id)))
        # setCurrentText only repaints: the index and item data stay on the old
        # value, which is how a saved device silently turned into Unit A.
        index = self.unit_id_edit.findData((device.unit_id or "A").upper()[:1])
        self.unit_id_edit.setCurrentIndex(index if index >= 0 else 0)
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
        if not initial: self.feedback.setText("")

    def _fill_sources(self):
        current = (self.mapping.column if self.mapping is not None else "") or ""
        self.source_combo.clear()
        if not self.available_columns:
            # Nothing to bind to; keep the combo alive (a disabled combo ignores
            # every click, unlike the others).
            self.source_combo.addItem("未加载 Excel", current)
            self.source_combo.setCurrentIndex(0)
            self.source_combo.setEnabled(True)
            self.source_combo.setToolTip("先在主窗口打开 Excel 文件，再回来选择来源列")
            return
        self.source_combo.setEnabled(True)
        self.source_combo.addItem("未关联（不喂数据）", "")
        choices = list(self.available_columns)
        if current and current not in [letter for letter, _header in choices]:
            header = self.mapping.header if self.mapping else current
            choices.append((current, header or f"列 {current}"))
        for letter, header in choices:
            self.source_combo.addItem(f"{letter} — {header}", letter)
        # A remembered letter alone is not a binding; only data selects it.
        index = max(0, self.source_combo.findData(current)) if current else 0
        self.source_combo.setCurrentIndex(index)

    def _refresh_readback(self):
        snap = self.snapshot
        if self.snapshot_for is not None:
            try:
                snap = self.snapshot_for(self.device.id)
            except Exception:  # a provider must never break the dialog
                snap = None
        if snap is None:
            for tile in self.readback_tiles.values(): tile.set_value("—")
            return
        status = "、".join(getattr(snap, "status", []) or []) or "正常"
        values = {
            "气体": getattr(snap, "gas", "—") or "—",
            "单位": getattr(snap, "unit_label", "—") or "—",
            "设定": self._num(getattr(snap, "setpoint", None)),
            "实际": self._num(getattr(snap, "mass_flow", None)),
            "固件": getattr(snap, "firmware", "—") or "—",
            "控制变量": getattr(snap, "control_variable", "—") or "—",
            "状态": status,
            "错误": getattr(snap, "error", "—") or "—"}
        for caption, value in values.items():
            tile = self.readback_tiles.get(caption)
            if tile is not None: tile.set_value(value)

    @staticmethod
    def _num(value):
        if value is None: return "—"
        try:
            return f"{float(value):.4g}"
        except (TypeError, ValueError):
            return str(value)


    # -- accept ----------------------------------------------------------
    def _fail(self, message):
        self.feedback.setText(message)
        self.feedback.setVisible(True)

    def accept(self):  # noqa: D102 - Qt override
        self.feedback.setText("")
        unit_id = self._unit_id()
        checks = (
            (not self.label_edit.text().strip(), "显示名称不能为空。"),
            (not (unit_id and unit_id.isalpha()), "Unit ID 必须是单个字母 A–Z。"),
            (self.full_scale.value() <= 0, "满量程必须大于 0。"),
            (self.max_setpoint.value() <= 0, "最大设定必须大于 0。"),
            (self.max_setpoint.value() > self.full_scale.value(),
             "最大设定不能超过满量程。"))
        for failed, message in checks:
            if failed: return self._fail(message)
        column = str(self.source_combo.currentData() or "")
        if column:
            owner = next((m.device_id for m in self.all_mappings
                          if m.enabled and m.column == column
                          and m.device_id != self.device.id), None)
            if owner is not None:
                other = next((d for d in self.cfg.devices if d.id == owner), None)
                return self._fail(
                    f"列 {column} 已属于 {other.label if other else owner}；"
                    "一个来源列只能属于一台设备，请先在那里解除关联。")
        dev, mapping = self._collect(self.device)
        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty: self._dirty.append(dev.id)
        # Every page edited in the dialog is written, not only the last one.
        kept = [i for i in self._dirty
                if i in self._drafts and i in self._draft_mappings]
        self.result_devices = [self._drafts[i] for i in kept]
        self.result_mappings = [self._draft_mappings[i] for i in kept]
        self.result_device = dev
        self.result_mapping = mapping
        self.mapping = mapping
        super().accept()

    # -- style -----------------------------------------------------------
    @staticmethod
    def _style():
        return _style_dialog()


def _chevron_pixmap_path():
    """Write a tiny chevron PNG once and return its path for the style sheet."""
    path = Path(tempfile.gettempdir()) / "alicat-ui-chevron.png"
    if path.exists() and path.stat().st_size > 0: return str(path)
    pixmap = QPixmap(18, 18); pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap); painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor("#667085"), 1.6)
    pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([QPointF(5, 7.5), QPointF(9, 11.5), QPointF(13, 7.5)])
    painter.end(); pixmap.save(str(path), "PNG")
    return str(path)


def _style_dialog():
    return _DIALOG_QSS.replace(
        "CHEVRON_URL", _chevron_pixmap_path().replace("\\", "/"))
