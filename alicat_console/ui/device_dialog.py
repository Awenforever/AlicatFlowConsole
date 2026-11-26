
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
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QGridLayout,
    QSpacerItem,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)
from .mac_chrome import MacDialog

from ..models import AppConfig, DeviceConfig, MappingConfig
from ..units import FLOW_UNITS
from .theme import POPUP_STYLE, draw_flat_check


class ReadbackTile(QFrame):
    """One quiet metric: a small caption above a single value."""

    def __init__(self, caption: str, parent=None):
        super().__init__(parent)
        self.setObjectName("readbackTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(0)
        self.caption = QLabel(caption)
        self.caption.setObjectName("tileCaption")
        self.value = QLabel("—")
        self.value.setObjectName("tileValue")
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.caption)
        layout.addWidget(self.value)

    def set_value(self, text: str) -> None:
        text = str(text)
        if self.value.text() != text:
            self.value.setText(text)


class FlatCheckBox(QCheckBox):
    """Checkbox drawn with the import dialog box: white, then blue + tick."""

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


class FlatCombo(QComboBox):
    """Combo that looks like the editable ones: one frame, chevron inside.

    A stock non-editable QComboBox draws its drop-down as a separate sub-
    control, which reads as a box inside the box next to editable fields.
    This paints the chevron itself and keeps the single rounded frame.
    """

    def __init__(self, parent=None, editable: bool = True):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self._arrow = QPixmap(_chevron_pixmap_path())
        self._opened = False
        # Every combo in the dialog runs the SAME code path: an editable
        # combo with the stock drop-down switched off.  A non-editable one
        # draws and pops a different container, which is what made the
        # identity/source pickers feel unlike the measurement ones.
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        line = self.lineEdit()
        if line is not None:
            line.setReadOnly(True)
            line.setFocusPolicy(Qt.NoFocus)
            line.setCursor(Qt.PointingHandCursor)
            # A click on the text must open the list, not put a caret in it.
            line.installEventFilter(self)
        self.setFocusPolicy(Qt.StrongFocus)
        # The app-wide QComboBox:focus rule paints a pale blue field.  In a
        # table cell the operator reads that as "the cell has a blue
        # background"; a combo is a field, never a highlight, so keep it white
        # in every state.
        self.setStyleSheet(
            "QComboBox { background:#FFFFFF; }"
            "QComboBox:focus { background:#FFFFFF; }"
            "QComboBox:on { background:#FFFFFF; }"
        )
        # Configure the popup window once, while it is still hidden: setting
        # NoDropShadowWindowHint later would hide the visible window and
        # swallow the click that opened it.
        from .theme import style_combo_popup
        style_combo_popup(self, configure_window=True)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if event.type() == QEvent.MouseButtonPress:
            self._toggle_popup(event)
            return True
        return super().eventFilter(obj, event)

    def _toggle_popup(self, event=None) -> None:
        # A single physical press can reach both the line-edit filter and
        # mousePressEvent; toggling twice would close what the first call
        # opened.  Dedupe by the press timestamp.
        stamp = getattr(event, "timestamp", lambda: None)() if event else None
        if stamp is not None:
            if stamp == getattr(self, "_last_toggle_stamp", None):
                return
            self._last_toggle_stamp = stamp
        if getattr(self, "_opened", False):
            self.hidePopup()
            return
        # Qt closes the popup on the same press that reaches us; that one press
        # must not re-open it.  The guard is cleared on the next event-loop turn,
        # so an ordinary second click still opens the list.
        if getattr(self, "_suppress_toggle", False):
            return
        self.showPopup()

    def _clear_suppress(self) -> None:
        self._suppress_toggle = False

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        # The click that closed the list ends here; the next press may open it
        # again immediately.
        self._suppress_toggle = False
        super().mouseReleaseEvent(event)

    def showPopup(self) -> None:  # noqa: N802 - Qt API
        self._opened = True
        self._opened_at = time.monotonic()
        # Force the list to lay its rows out first.  Without this the popup is
        # sized from a view that has not laid anything out yet, so the first
        # open showed a single row and only the second open showed the list.
        view = self.view()
        view.doItemsLayout()
        rows = max(1, min(self.count(), self.maxVisibleItems()))
        # Row height comes from the styled delegate (padding + min-height), not
        # from the raw style hint, which under-reports before the first paint.
        row_h = max(32, view.fontMetrics().height() + 18)
        view.setMinimumHeight(row_h * rows + 12)
        super().showPopup()
        # A short first-open used to show fewer rows than the list holds:
        # QComboBox sizes the container from the view's hint before our
        # minimum height is honoured.  Grow the visible window once, now.
        popup = view.window()
        target_h = row_h * rows + 12
        if popup is not None and popup is not self and popup.height() < target_h:
            popup.resize(popup.width(), target_h)
        # Style the popup window directly; relying on its Show event is fragile
        # because Qt delivers it to a private container widget.  The deferred
        # pass matters: the view is reparented into that container after the
        # first loop turn, so masking it immediately would clip the wrong
        # window.
        from .theme import style_combo_popup
        style_combo_popup(self)
        QTimer.singleShot(0, lambda: style_combo_popup(self))

    def hidePopup(self) -> None:  # noqa: N802 - Qt API
        # Suppress only the press that is closing the popup.  The old 400 ms
        # timer also suppressed the NEXT click (the list stayed shut unless
        # the user clicked twice), which was the "first click swallowed".
        # Clearing on the next event-loop turn covers Qt's same-press
        # close-then-deliver sequence without leaking into a later click.
        self._suppress_toggle = True
        self._opened = False
        QTimer.singleShot(0, self._clear_suppress)
        super().hidePopup()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        # Without the stock drop-down sub-control the chevron zone has no
        # widget of its own, so any click on the combo toggles the list.
        self._toggle_popup(event)
        event.accept()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        # Opaque base: a selected table cell painted blue behind the combo
        # must not show through the field.
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#FFFFFF"))
        painter.end()
        super().paintEvent(event)
        if self._arrow.isNull():
            return
        painter = QPainter(self)
        size = 12
        x = self.width() - size - 10
        y = (self.height() - size) // 2
        painter.drawPixmap(x, y, size, size, self._arrow)
        painter.end()


class DeviceConfigDialog(MacDialog):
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
                 snapshot=None, parent=None, snapshot_for=None):
        super().__init__(parent)
        self.cfg = cfg
        self.devices = [d for d in cfg.devices if d.enabled] or [device]
        self.device = copy.deepcopy(device)
        self.mapping = copy.deepcopy(mapping)
        self.all_mappings = list(cfg.excel.mappings)
        self.available_columns = available_columns or []
        self.snapshot = snapshot
        # Called with a device id; returns that device's latest snapshot.  The
        # dialog switches devices, so a single snapshot captured at open time
        # would keep showing the first device's numbers.
        self.snapshot_for = snapshot_for
        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None
        # One draft per device: switching chips must never lose what was typed
        # on the previous one, and saving must never write one device's form
        # into another.
        self._loading = True          # the form is not readable until built
        self._drafts: dict[str, DeviceConfig] = {}
        self._draft_mappings: dict[str, MappingConfig] = {}
        self._dirty: list[str] = []
        self.result_devices: list[DeviceConfig] = []
        self.result_mappings: list[MappingConfig] = []
        self.setWindowTitle("设备设置")
        self.resize(840, 572)
        self.setStyleSheet(self._style())

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 10)
        root.setSpacing(10)


        # Tabs follow the Excel import dialog: flat labels with a blue
        # underline on the active one, sitting on the same page as the
        # content instead of being a filled pill of their own.
        picker = QHBoxLayout()
        picker.setContentsMargins(0, 2, 0, 0)
        picker.setSpacing(2)
        self.device_buttons: list[QPushButton] = []
        for item in self.devices:
            chip = QPushButton(self._chip_text(item))
            chip.setCheckable(True)
            chip.setObjectName("deviceChip")
            # The active chip is bold, so its size hint (measured while plain)
            # is too narrow for the text and clipped it on the left and right.
            bold = QFont(chip.font())
            bold.setBold(True)
            chip.setMinimumWidth(
                QFontMetrics(bold).horizontalAdvance(chip.text()) + 40)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setToolTip(f"{item.label or item.id} · Unit {item.unit_id}")
            chip.clicked.connect(
                lambda _checked=False, dev_id=item.id: self._select_device(dev_id)
            )
            picker.addWidget(chip)
            self.device_buttons.append(chip)
        picker.addStretch(1)
        if len(self.devices) == 1:
            for chip in self.device_buttons:
                chip.setVisible(False)
        root.addLayout(picker)
        rule = QFrame()
        rule.setObjectName("chipRule")
        rule.setFixedHeight(1)
        root.addWidget(rule)

        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("settingsBody")
        # Read-back is a single strip across the top; the three editable
        # sections below share two columns so their heights line up.
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(8)
        body_layout.addWidget(self._build_readback())

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(10)
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(8)
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(8)
        columns.addLayout(left_col, 1)
        columns.addLayout(right_col, 1)
        body_layout.addLayout(columns, 1)

        self.label_edit, self.unit_id_edit, self.port_combo, self.role_combo = (
            self._build_identity(left_col))
        # The gap between 身份 and 数据来源 is sized at runtime to exactly the
        # difference between the two columns.  A flexible stretch swallowed
        # every spare pixel and showed up as a big hole whenever the window
        # was taller than the content.
        self._left_gap = QSpacerItem(0, 8, QSizePolicy.Minimum, QSizePolicy.Fixed)
        left_col.addItem(self._left_gap)
        (self.source_combo, self.scale, self.offset,
         self.blank_combo) = self._build_source(left_col)
        self._identity_card = self._card_of(self.label_edit)
        self._source_card = self._card_of(self.source_combo)
        (self.gas_combo, self.unit_combo, self.full_scale, self.max_setpoint,
         self.pipe_diameter, self.gas_check) = self._build_measurement(right_col)
        # Left column: compact cards, fixed 8 px spacing.  Right column: the
        # shorter side yields by growing 测量 — its extra height is spent on
        # row spacing, never on an empty band.
        right_col.setStretch(0, 1)
        right_col.addStretch(1)
        left_col.addStretch(1)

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
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.setToolTip("把当前这一页写进草稿，切换设备不会丢")
        self.apply_btn.clicked.connect(self.apply_current)
        footer.addWidget(self.apply_btn)
        self.save_btn = QPushButton("保存")
        self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.accept)
        footer.addWidget(self.save_btn)
        root.addLayout(footer)

        for combo in self.findChildren(QComboBox):
            combo.view().setStyleSheet(POPUP_STYLE)
            combo.view().setFrameShape(QFrame.NoFrame)
        self._select_device(device.id)
        self._loading = False


    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        QTimer.singleShot(0, self._apply_column_layout)

    @staticmethod
    def _card_of(widget):
        """Walk up to the settings card that contains a field."""
        parent = widget.parentWidget() if widget is not None else None
        while parent is not None:
            if parent.objectName() == "settingsCard":
                return parent
            parent = parent.parentWidget()
        return None

    def _sync_left_gap(self) -> None:
        """Compact on both sides; the shorter column yields by growing 测量."""
        ident = getattr(self, "_identity_card", None)
        source = getattr(self, "_source_card", None)
        measure = getattr(self, "_measure_card", None)
        gap_item = getattr(self, "_left_gap", None)
        if None in (ident, source, measure):
            return
        gap_item_h = 0
        if gap_item is not None and gap_item.sizeHint().height() != gap_item_h:
            gap_item.changeSize(0, gap_item_h, QSizePolicy.Minimum,
                                QSizePolicy.Fixed)
        target = ident.sizeHint().height() + 8 + source.sizeHint().height()
        if measure.minimumHeight() != target or measure.maximumHeight() != target:
            measure.setFixedHeight(target)

    def _apply_column_layout(self) -> None:
        """Once: equalise the columns, then spend the surplus on row spacing."""
        self._sync_left_gap()
        self._spread_measurement_rows()

    def _spread_measurement_rows(self) -> None:
        """Spend 测量's extra height on row spacing, not on an empty band."""
        if getattr(self, "_rows_spread", False):
            return
        self._rows_spread = True
        grid = getattr(self, "_measure_grid", None)
        card = getattr(self, "_measure_card", None)
        ident = getattr(self, "_identity_card", None)
        source = getattr(self, "_source_card", None)
        if grid is None or None in (card, ident, source):
            return
        target = ident.sizeHint().height() + 8 + source.sizeHint().height()
        extra = target - card.sizeHint().height()
        rows = max(1, grid.rowCount() - 1)
        if extra > 2:
            add = max(0, min(8, round(extra / rows)))
            if add:
                grid.setVerticalSpacing(grid.verticalSpacing() + add)

    # -- layout helpers -------------------------------------------------
    @staticmethod
    def _chip_text(device: DeviceConfig) -> str:
        gas = (device.gas or "—").strip() or "—"
        return f"{gas} · {device.unit_id}"

    def _card(self, parent_layout: QVBoxLayout, title: str, hint: str = ""):
        card = QFrame()
        card.setObjectName("settingsCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 10)
        lay.setSpacing(7)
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
        # Four grid columns: two label+field pairs per line, so a full-width
        # card no longer leaves its right half empty.
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 62)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        # Content stays at the top when the card is grown by its column; the
        # leftover space collects here instead of spreading between rows.
        lay.addStretch(1)
        parent_layout.addWidget(card)
        return grid

    @staticmethod
    def _row(grid: QGridLayout, row: int, label: str, widget: QWidget,
             hint: str = "", col: int = 0, span: bool = False) -> int:
        """One label+field line inside a section, with an optional hint."""
        name = QLabel(label)
        name.setObjectName("fieldLabel")
        grid.addWidget(name, row, 0, Qt.AlignRight | Qt.AlignVCenter)
        grid.addWidget(widget, row, 1)
        if hint:
            note = QLabel(hint)
            note.setObjectName("fieldHint")
            note.setWordWrap(True)
            grid.addWidget(note, row + 1, 1)
            return row + 2
        return row + 1

    # -- sections -------------------------------------------------------
    def _build_identity(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "身份", "本地名称与总线寻址")
        label_edit = QLineEdit()
        label_edit.setPlaceholderText("例如 CH4 主流量")
        row = self._row(grid, 0, "显示名称", label_edit)

        unit_id_edit = FlatCombo()
        unit_id_edit.setFixedWidth(74)
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            unit_id_edit.addItem(letter, letter)
        row = self._row(grid, row, "Unit ID", unit_id_edit)

        port_combo = FlatCombo()
        for port in self.cfg.ports:
            port_name = getattr(port, "port", "") or ""
            text = f"{port.id} · {port_name}" if port_name else port.id
            port_combo.addItem(text, port.id)
        row = self._row(grid, row, "串口组", port_combo)

        role_combo = FlatCombo()
        for role_label, role_value in self.DEVICE_ROLES:
            role_combo.addItem(role_label, role_value)
        self._row(grid, row, "实验角色", role_combo)
        return label_edit, unit_id_edit, port_combo, role_combo

    def _build_measurement(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "测量", "满量程同时是百分比基准与安全上限")
        gas_combo = FlatCombo(editable=True)
        gas_combo.setEditable(True)
        gas_combo.addItems(self.COMMON_GASES)
        row = self._row(grid, 0, "期望气体", gas_combo)

        unit_combo = FlatCombo(editable=True)
        unit_combo.setEditable(True)
        unit_combo.addItems(list(FLOW_UNITS))
        row = self._row(grid, row, "单位", unit_combo)

        full_scale = QDoubleSpinBox()
        full_scale.setRange(0, 1e9)
        full_scale.setDecimals(3)
        full_scale.setGroupSeparatorShown(True)
        row = self._row(grid, row, "满量程", full_scale)

        max_setpoint = QDoubleSpinBox()
        max_setpoint.setRange(0, 1e9)
        max_setpoint.setDecimals(3)
        max_setpoint.setGroupSeparatorShown(True)
        row = self._row(grid, row, "最大设定", max_setpoint)

        pipe = QDoubleSpinBox()
        pipe.setRange(0, 1000)
        pipe.setDecimals(2)
        pipe.setSuffix(" mm")
        row = self._row(grid, row, "管径", pipe, "用于估算流速；0 表示不计算")

        gas_check = FlatCheckBox("应用前校验仪表回读的气体")
        self._row(grid, row, "气体校验", gas_check)
        self._measure_grid = grid
        self._measure_card = grid.parentWidget()
        return gas_combo, unit_combo, full_scale, max_setpoint, pipe, gas_check

    def _build_source(self, parent_layout: QVBoxLayout):
        grid = self._card(parent_layout, "数据来源")
        # One line, and the transform reads as the formula it is:
        #     source × scale + offset
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        source_combo = FlatCombo()
        source_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Wide enough for the longest item text ("未加载 Excel", "未关联（不喂数据）")
        # without eliding it; the row still shrinks on a narrow dialog.
        source_combo.setMaximumWidth(230)
        source_combo.setMinimumWidth(150)
        line.addWidget(source_combo, 3)
        times = QLabel("×")
        times.setObjectName("formulaMark")
        line.addWidget(times)
        scale = QDoubleSpinBox()
        scale.setRange(-1e9, 1e9)
        scale.setDecimals(6)
        scale.setFixedWidth(98)
        line.addWidget(scale)
        plus = QLabel("+")
        plus.setObjectName("formulaMark")
        line.addWidget(plus)
        offset = QDoubleSpinBox()
        offset.setRange(-1e9, 1e9)
        offset.setDecimals(6)
        offset.setFixedWidth(98)
        line.addWidget(offset)
        self._row(grid, 0, "来源列", holder)

        blank_combo = FlatCombo()
        for blank_label, blank_value in self.BLANK_POLICIES:
            blank_combo.addItem(blank_label, blank_value)
        self._row(grid, 1, "空值策略", blank_combo)
        return source_combo, scale, offset, blank_combo

    def _build_readback(self):
        """One strip of eight metrics, spanning the whole dialog width."""
        card = QFrame()
        card.setObjectName("settingsCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 10)
        lay.setSpacing(7)
        head = QHBoxLayout()
        head.setSpacing(8)
        name = QLabel("仪表回读")
        name.setObjectName("cardTitle")
        head.addWidget(name)
        head.addStretch(1)
        lay.addLayout(head)

        strip = QHBoxLayout()
        strip.setContentsMargins(0, 0, 0, 0)
        strip.setSpacing(6)
        self.readback_tiles: dict[str, ReadbackTile] = {}
        captions = ("气体", "单位", "设定", "实际",
                    "固件", "控制变量", "状态", "错误")
        for caption in captions:
            tile = ReadbackTile(caption)
            strip.addWidget(tile, 1)
            self.readback_tiles[caption] = tile
        lay.addLayout(strip)
        self.info_label = QLabel()
        self.info_label.setVisible(False)
        self.info_label.setWordWrap(True)
        return card

    # -- device switching ----------------------------------------------
    def _read_form(self, device: DeviceConfig) -> tuple[DeviceConfig, MappingConfig]:
        """This page's values as config objects; the widget state stays put."""
        unit_id = str(self.unit_id_edit.currentText() or "").strip().upper()[:1]
        if not (unit_id and unit_id.isalpha()):
            unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        dev = copy.deepcopy(device)
        dev.label = self.label_edit.text().strip() or dev.label
        dev.gas = self.gas_combo.currentText().strip()
        dev.role = str(self.role_combo.currentData() or "unknown")
        dev.unit = self.unit_combo.currentText().strip() or dev.unit
        dev.port_id = str(self.port_combo.currentData() or dev.port_id)
        if unit_id and unit_id.isalpha():
            dev.unit_id = unit_id
        dev.full_scale = float(self.full_scale.value())
        dev.max_setpoint = float(self.max_setpoint.value())
        dev.pipe_diameter_mm = float(self.pipe_diameter.value())
        dev.gas_check = self.gas_check.isChecked()
        column = str(self.source_combo.currentData() or "")
        mapping = copy.deepcopy(self.mapping) if self.mapping else MappingConfig(
            device_id=dev.id, column=column)
        mapping.device_id = dev.id
        mapping.column = column
        mapping.header = dict(self.available_columns).get(column, mapping.header or column)
        from ..units import parse_declared_unit
        mapping.unit = parse_declared_unit(mapping.header) or mapping.unit
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = str(self.blank_combo.currentData() or "error")
        return dev, mapping

    def _stash_current(self) -> None:
        """Keep this page's edits so a chip switch does not throw them away."""
        if self.device is None or getattr(self, "_loading", False):
            return
        try:
            dev, mapping = self._read_form(self.device)
        except Exception:
            return
        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty:
            self._dirty.append(dev.id)

    def apply_current(self) -> None:
        """Write this page into its draft without closing the dialog."""
        self._stash_current()
        self.feedback.setStyleSheet("color:#027A48;")
        self.feedback.setText(
            f"{self.device.label}: 已应用草稿（切换设备不会丢失；点保存写入配置）。")

    def _select_device(self, device_id: str, initial: bool = False) -> None:
        device = next((d for d in self.devices if d.id == device_id), None)
        if device is None:
            return
        if not initial and self.device is not None:
            self._stash_current()
        device = self._drafts.get(device.id, device)
        self.device = copy.deepcopy(device)
        self.mapping = self._draft_mappings.get(device.id) or next(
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
        letter = (device.unit_id or "A").upper()[:1]
        # FlatCombo.setCurrentText only changes the painted text: the index and
        # the item data stay on the old value, which is how a saved device
        # silently turned into Unit A.
        index = self.unit_id_edit.findData(letter)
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
        if not initial:
            self.feedback.setText("")

    def _fill_sources(self) -> None:
        mapped = self.mapping is not None
        current = self.mapping.column if mapped else ""
        associated = bool(current)
        self.source_combo.clear()
        if not self.available_columns:
            # No workbook is open, so there is nothing to bind to.  Show that,
            # but keep the combo alive: a disabled combo ignores every click,
            # which is what made this one behave unlike the others.
            self.source_combo.addItem("未加载 Excel", current if associated else "")
            self.source_combo.setCurrentIndex(0)
            self.source_combo.setEnabled(True)
            self.source_combo.setToolTip(
                "先在主窗口打开 Excel 文件，再回来选择来源列")
            return
        self.source_combo.setEnabled(True)
        self.source_combo.addItem("未关联（不喂数据）", "")
        choices = list(self.available_columns)
        if current and current not in [letter for letter, _header in choices]:
            header = self.mapping.header if self.mapping else current
            choices.append((current, header or f"列 {current}"))
        for letter, header in choices:
            label = f"{letter} — {header}"
            self.source_combo.addItem(label, letter)
        # Only an association the operator (or demo mode, marked as such) made
        # counts; a remembered letter alone is not a binding.
        index = 0
        if current:
            index = max(0, self.source_combo.findData(current))
        self.source_combo.setCurrentIndex(index)
    def _refresh_readback(self) -> None:
        snap = self.snapshot
        if self.snapshot_for is not None:
            try:
                snap = self.snapshot_for(self.device.id)
            except Exception:  # a provider must never break the dialog
                snap = None
        if snap is None:
            for tile in self.readback_tiles.values():
                tile.set_value("—")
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
            "错误": getattr(snap, "error", "—") or "—",
        }
        for caption, value in values.items():
            tile = self.readback_tiles.get(caption)
            if tile is not None:
                tile.set_value(value)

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
        unit_id = str(self.unit_id_edit.currentText() or "").strip().upper()[:1]
        if not (unit_id and unit_id.isalpha()):
            unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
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
        from ..units import parse_declared_unit as _pdu
        mapping.unit = _pdu(mapping.header) or mapping.unit
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = str(self.blank_combo.currentData() or "error")
        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty:
            self._dirty.append(dev.id)
        devices_out: list[DeviceConfig] = []
        mappings_out: list[MappingConfig] = []
        for device_id in self._dirty:
            draft = self._drafts.get(device_id)
            draft_mapping = self._draft_mappings.get(device_id)
            if draft is None or draft_mapping is None:
                continue
            devices_out.append(draft)
            mappings_out.append(draft_mapping)
        self.result_devices = devices_out
        self.result_mappings = mappings_out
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
            QFrame#readbackTile {
                background: #F8FAFC; border: 1px solid #EFF2F6;
                border-radius: 8px;
            }
            QLabel#tileCaption { font-size: 11px; color: #98A2B3; }
            QLabel#tileValue {
                font-family: 'SF Mono', 'Cascadia Mono', 'Consolas', monospace;
                font-size: 15px; font-weight: 600; color: #1D2939;
            }
            QLabel#dlgError { font-size: 11.5px; color: #C0322F; }
            QFrame#settingsCard {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px;
            }
            QScrollArea#settingsScroll { background: transparent; border: none; }
            QWidget#settingsBody { background: transparent; }
            QFrame#chipRule { background: #EAECF0; border: none; }
            QPushButton#deviceChip {
                background: transparent; color: #667085;
                border: none; border-bottom: 2px solid transparent;
                border-radius: 0; padding: 7px 16px 6px 16px;
                font-size: 12px;
            }
            QPushButton#deviceChip:hover { color: #344054; background: #EEF2F7; }
            QPushButton#deviceChip:checked {
                color: #101828; font-weight: 600;
                background: #FFFFFF;
                border-bottom: 2px solid #316CF4;
                border-top-left-radius: 8px; border-top-right-radius: 8px;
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
            QComboBox { padding-right: 26px; }
            /* FlatCombo draws its own chevron, so the stock sub-control (the
               "box inside the box") is switched off for every combo. */
            QComboBox::drop-down { width: 0px; border: none; background: transparent; }
            QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
            QDoubleSpinBox { padding-right: 6px; }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 0; height: 0; border: none;
            }
            QLabel#formulaMark { color: #98A2B3; font-size: 12px; }
            QComboBox QAbstractItemView {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 8px; padding: 4px; outline: 0;
                selection-background-color: transparent;
                selection-color: #101828;
            }
            QComboBox QAbstractItemView::item {
                padding: 6px 9px; border: none; border-radius: 6px;
                min-height: 18px;
            }
            /* The chosen row is a plain filled pill, no outline box. */
            QComboBox QAbstractItemView::item:selected {
                background: #EFF4FF; color: #1D4ED8;
                border: none; outline: none;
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