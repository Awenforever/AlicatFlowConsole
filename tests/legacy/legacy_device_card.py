"""Deprecated DeviceCard retained for test comparison and env fallback."""
from PySide6.QtCore import *  # noqa
from PySide6.QtGui import *  # noqa
from PySide6.QtWidgets import *  # noqa
from alicat_console.ui.main_window import *  # noqa: F401,F403
from alicat_console.ui.main_window import _fmt, _fmt_flow, _nameplate_detail  # noqa: F401
from tests.legacy.widgets import (CardBorder, FlowBar, FlowGauge, MiniGauge,
                                 RoleEmoji, SetpointEditor, SourceButton, UnitButton)


class DeviceCard(QFrame):
    # Height a list card sets aside for its alert strip.  It is part of the
    # card from the start, so an alarm never makes the list jump.  One line of
    # 9.5 px text needs 17; 18 rounds it and costs the list almost nothing.
    ALERT_RESERVE = 18
    """Instrument channel card; list and grid share one data state."""

    configure_requested = Signal(str)
    gas_change_requested = Signal(str, str)
    source_change_requested = Signal(str, str, str)
    source_pick_requested = Signal(str)
    unbind_requested = Signal(str)
    source_drag_started = Signal(str)
    source_drag_moved = Signal(str, QPoint)
    source_drag_finished = Signal(str, QPoint)
    unit_change_requested = Signal(str, str)
    manual_setpoint_requested = Signal(str, str)
    manual_editing_changed = Signal(str, bool)

    def __init__(self, device: DeviceConfig, index: int,
                 port_label: str = "",
                 source_columns: list[tuple[str, str]] | None = None,
                 view_mode: str = "list",
                 tolerance_pct: float = 2.0,
                 trend_window_s: float = 60.0,
                 parent=None):
        super().__init__(parent)
        self.device = device
        self.color = device_color(index)
        self.port_label = port_label or device.port_id or "未配置串口"
        self.source_columns = list(source_columns or [])
        self.view_mode = view_mode if view_mode in ("list", "grid") else "list"
        self.tolerance_pct = tolerance_pct
        self.trend_window_s = trend_window_s
        self.is_grid = self.view_mode == "grid"
        self._settle = SettleTracker()
        self.mapping: MappingConfig | None = None
        self._accent = self.color
        self._editing = False
        self._recent_actuals: list[float | None] = []
        self._state = None
        self.setObjectName("deviceCard")
        self.setStyleSheet(card_style(self.color))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        # Hover/edit ring lives on an overlay: no stylesheet churn per event.
        self._border = CardBorder(self, self.color)
        self._border.setGeometry(self.rect())
        self._hover_anim = QPropertyAnimation(self._border, b"progress", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._link_mode = "offline"
        self._pulse = QPropertyAnimation(self._border, b"pulse", self)
        self._pulse.setDuration(900)
        self._pulse.setStartValue(0.0)
        self._pulse.setEndValue(1.0)
        self._pulse.setEasingCurve(QEasingCurve.InOutSine)
        self._pulse.setLoopCount(-1)

        self.drag_handle = DragHandle(self)
        self.source_btn = SourceButton(self)
        self.source_btn.setCheckable(True)
        self.source_btn.setAutoRaise(True)
        self.source_btn.setFixedSize(20, 20)
        self.source_btn.setIconSize(QSize(15, 15))
        self.source_btn.setFocusPolicy(Qt.NoFocus)
        self.source_btn.setCursor(Qt.PointingHandCursor)
        self.source_btn.setToolTip("选择来源列（可拖到表格列上直接关联）")
        self.source_btn.setStyleSheet(
            "QToolButton#sourceButton { border:none; background:transparent;"
            " border-radius:5px; padding:0; }"
            "QToolButton#sourceButton:hover { background:#EFF4FF; }"
            "QToolButton#sourceButton:pressed { background:#E0EAFF; }"
            "QToolButton#sourceButton:checked { background:#EFF4FF; }"
        )
        self.source_btn.setObjectName("sourceButton")
        self._set_source_icon()
        self.source_btn.activated.connect(
            lambda: self.source_pick_requested.emit(self.device.id)
        )
        self.source_btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.source_btn.customContextMenuRequested.connect(self._source_menu)
        self.source_btn.drag_started.connect(
            lambda: self.source_drag_started.emit(self.device.id)
        )
        self.source_btn.drag_moved.connect(
            lambda pos: self.source_drag_moved.emit(self.device.id, pos)
        )
        self.source_btn.drag_finished.connect(
            lambda pos: self.source_drag_finished.emit(self.device.id, pos)
        )
        self.source_btn.setVisible(True)

        self.role_mark = QLabel()
        self.role_mark.setFixedSize(18, 18)
        self.role_mark.setAlignment(Qt.AlignCenter)
        self.role_text = QLabel(ROLE_LABELS.get(
            (device.role or "unknown").lower(), ROLE_LABELS["unknown"]
        ))
        self.role_text.setStyleSheet(
            "background:#F2F4F7; color:#667085; border-radius:5px;"
            " padding:1px 5px; font-size:9px; font-weight:600;"
        )
        self.role_mark.setVisible(False)
        self.role_text.setVisible(False)
        self._refresh_role()

        self.gas_button = QToolButton(self)
        self.gas_button.setObjectName("gasButton")
        self.gas_button.setPopupMode(QToolButton.InstantPopup)
        self.gas_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.gas_button.setCursor(Qt.PointingHandCursor)
        self.gas_button.setAutoRaise(True)
        self.gas_button.setText(device.gas or "气体")
        self.gas_button.setToolTip("选择气体")
        self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            " font-weight:700; font-size:17px; color:#182235; padding:0 1px; }"
            "QToolButton#gasButton:hover { color:#316CF4; }"
            "QToolButton#gasButton::menu-indicator { width:9px; }"
        )
        self._build_gas_menu(device)
        self._sync_gas_width()

        detail = self.port_label
        nameplate = _nameplate_detail(device)
        if nameplate:
            detail = nameplate
        # The list row has room for the nameplate, so it keeps it.  A grid
        # tile shows the Unit id alone: the serial would crowd the tile.
        self._identity_list = f"Unit {device.unit_id} · {detail}"
        self._identity_grid = f"Unit {device.unit_id}"
        self._identity_text = (self._identity_grid if self.is_grid
                               else self._identity_list)
        self.identity = ElidedLabel(self._identity_text)
        self.identity.setStyleSheet("font-size:11px; color:#98A2B3;")
        self.identity.setTextInteractionFlags(Qt.NoTextInteraction)
        # Never let a long nameplate widen the card: the tooltip carries the
        # full identity.
        self.identity.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.identity.setToolTip(
            f"{device.label} · Unit {device.unit_id} · {self.port_label}"
            f" · 满量程 {device.full_scale:g} {device.unit}"
        )
        self.state = QLabel()
        self.state.setFixedSize(10, 10)
        self.state.setToolTip("离线")
        self.state.setStyleSheet("background:#98A2B3; border-radius:5px;")
        # Parented from birth: a layout-less label with no parent turns into a
        # floating top-level window on the desktop (seen in demo mode).
        self.status_badge = QLabel("离线", self)
        self.status_badge.setVisible(False)
        self.status_badge.setStyleSheet(
            "background:#F2F4F7; color:#475467; border-radius:8px;"
            " padding:2px 8px; font-size:9.5px; font-weight:600;"
        )
        self.settings_btn = QToolButton(self)
        self.settings_btn.setObjectName("cardAction")
        self.settings_btn.setIcon(icon("settings", "#667085", 15))
        self.settings_btn.setIconSize(QSize(15, 15))
        self.settings_btn.setFixedSize(20, 20)
        self.settings_btn.setAutoRaise(True)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setToolTip("设备设置（这台流量计）")
        self.settings_btn.setStyleSheet(
            "QToolButton#cardAction { border:none; background:transparent;"
            " border-radius:5px; padding:0; }"
            "QToolButton#cardAction:hover { background:#F2F4F7; }"
            "QToolButton#cardAction:pressed { background:#E9EEF5; }"
        )
        self.settings_btn.clicked.connect(
            lambda: self.configure_requested.emit(self.device.id)
        )

        self.setpoint_box = SetpointEditor(
            device.unit, device.decimals, compact=self.is_grid, parent=self
        )
        self.setpoint_box.submitted.connect(
            lambda text: self.manual_setpoint_requested.emit(self.device.id, text)
        )
        self.setpoint_box.editing_changed.connect(self._on_manual_focus)
        self.setpoint_box.cancelled.connect(self._cancel_manual_edit)
        if not self.is_grid:
            self.setpoint_box.set_plain(True)
        else:
            self.setpoint_box.set_plain(True)
            self.setpoint_box.setVisible(True)

        self.actual: QLabel | None = None
        self.unit: QLabel | None = None
        self.telemetry = QLabel("P —  ·  Qv —")
        self.telemetry.setStyleSheet("font-size:9.5px; color:#98A2B3;")

        self.trend = FlowTrendChart(
            self.color, self, compact=self.is_grid, window_s=trend_window_s
        )
        self.flow_bar: FlowBar | None = None
        self.gauge: FlowGauge | None = None
        # The alert gets its own reserved band at the bottom of the card, so
        # it never pushes the readout around when one appears mid-run.  The
        # band keeps its height whether or not there is anything to say.
        self.alert = ElidedLabel("", self)
        self.alert.setWordWrap(False)
        self.alert.setVisible(False)
        self.alert.setStyleSheet(
            "background:#FEF3E2; color:#B54708; border-radius:6px;"
            " padding:1px 7px; font-size:9.5px;"
        )
        # The band exists but stays collapsed at zero height: the card only
        # grows while an alert is actually on screen, and the growth is
        # animated.  Reserving the space up front squeezed the readout.
        self._alert_extent = 0.0
        self._alert_target = 0.0
        self._base_height = 0
        self._alert_anim: QPropertyAnimation | None = None
        self.alert_band = QWidget(self)
        self.alert_band.setMaximumHeight(0)
        self.alert_band.setVisible(False)
        self.alert_band.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        band_row = QHBoxLayout(self.alert_band)
        band_row.setContentsMargins(0, 0, 0, 0)
        band_row.setSpacing(0)
        band_row.addWidget(self.alert)
        # Compatibility holders used by older diagnostics/tests.
        self.warning = QLabel("")
        self.warning.setVisible(False)
        self.notes = QLabel("")
        self.notes.setVisible(False)

        if self.is_grid:
            self._build_grid()
        else:
            self._build_list()
        self._refresh_role()
        self._sync_height()

    # ------------------------------------------------------------------
    def _source_menu(self, pos) -> None:
        """Right-click on the source icon: rebind, or drop the binding."""
        menu = QMenu(self)
        choose = menu.addAction("选择来源列…")
        choose.triggered.connect(
            lambda: self.source_pick_requested.emit(self.device.id)
        )
        bound = self.mapping is not None and bool(self.mapping.column)
        unbind = menu.addAction("解除来源列绑定")
        unbind.setEnabled(bound)
        unbind.triggered.connect(
            lambda: self.unbind_requested.emit(self.device.id)
        )
        menu.exec(self.source_btn.mapToGlobal(pos))

    def _copy_identity(self) -> None:
        QApplication.clipboard().setText(
            f"{self.device.gas or '—'} · Unit {self.device.unit_id}"
            f" · {self.port_label}"
        )

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._animate_border(1.0)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        if not self._editing:
            self._animate_border(0.0)

    def _place_status_badge(self) -> None:
        """Float the state text in the blank under the action buttons.

        It is deliberately outside every layout: the tile's geometry must not
        change when a device goes offline, and the free band between the top
        row and the setpoint line is exactly where this label belongs.
        """
        badge = getattr(self, "status_badge", None)
        if badge is None or not getattr(self, "is_grid", False):
            return
        anchor = getattr(self, "drag_handle", None) or getattr(
            self, "settings_btn", None)
        if anchor is None:
            return
        if anchor.width() <= 0:
            return          # the layout has not run yet
        badge.adjustSize()
        pos = anchor.mapTo(self, QPoint(0, 0))
        right = pos.x() + anchor.width()
        top = pos.y() + anchor.height() + 2
        badge.move(max(0, right - badge.width()), top)
        badge.raise_()

    def _sync_border_geometry(self) -> None:
        border = getattr(self, "_border", None)
        if border is not None:
            border.setGeometry(self.rect())
            border.raise_()

    def _animate_border(self, target: float) -> None:
        if self._editing:
            target = 1.0
        anim = getattr(self, "_hover_anim", None)
        if anim is None:
            return
        anim.stop()
        anim.setStartValue(self._border.progress)
        anim.setEndValue(target)
        anim.start()

    def _build_top(self, layout: QVBoxLayout) -> None:
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        # Role mark sits left of the gas name, like a category glyph.
        self.role_emoji = RoleEmoji()
        self.role_emoji.set_color(dim_color(self.color, 0.12))
        brand = QHBoxLayout()
        brand.setContentsMargins(0, 0, 0, 0)
        brand.setSpacing(2)
        brand.addWidget(self.role_emoji)
        brand.addWidget(self.gas_button)
        self._brand = brand
        top.addLayout(brand)
        # The status dot is gone; offline/alert states use the text badge.
        self.state.setVisible(False)
        self.status_badge.setVisible(False)
        self.status_badge.setFixedHeight(18)
        # Grid tiles show the unit beside the gas name as well: it is two
        # words of grey text, and without it a tile cannot be told from its
        # neighbour on another port.
        if self.is_grid:
            self.identity.setSizePolicy(QSizePolicy.Preferred,
                                        QSizePolicy.Preferred)
            # A tile has room for "Unit X": give the label that width instead
            # of letting the layout squeeze it into an ellipsis, which read as
            # "the name is missing".
            unit_text = f"Unit {self.device.unit_id or ''}".strip()
            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)
        else:
            top.addWidget(self.identity, 1)
        if not self.is_grid:
            top.addWidget(self.status_badge)
        else:
            # Outside every layout, so it must be parented explicitly or it
            # becomes a stray top-level window and never paints in the tile.
            self.status_badge.setParent(self)
            self.status_badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(2)
        actions.addWidget(self.settings_btn)
        actions.addWidget(self.source_btn)
        # Right-most: the grip is a permanent, quiet affordance (both views).
        actions.addWidget(self.drag_handle)
        self._actions = actions
        top.addLayout(actions)
        self._top_row = top
        layout.addLayout(top)

    def _make_meta_row(self, font_px: float, icon_px: int,
                       temp_color: str, press_color: str, wind_color: str,
                       sign_width: int, gap: int,
                       outer_stretch: bool) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        if outer_stretch:
            row.addStretch(1)
        temp_icon = QLabel()
        temp_icon.setPixmap(icon("thermometer", temp_color, icon_px).pixmap(icon_px, icon_px))
        temp_icon.setFixedSize(icon_px + 1, icon_px + 1)
        self.temp_icon = temp_icon
        self.temp_label = AdaptiveLabel("—")
        self.temp_label.setStyleSheet(f"font-size:{font_px}px; color:#667085;")
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", press_color, icon_px).pixmap(icon_px, icon_px))
        press_icon.setFixedSize(icon_px + 1, icon_px + 1)
        self.press_icon = press_icon
        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(sign_width)
        self.pressure_sign.setStyleSheet(f"font-size:{font_px}px; color:#667085;")
        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet(f"font-size:{font_px}px; color:#667085;")
        wind_icon = QLabel()
        wind_icon.setPixmap(icon("wind", wind_color, icon_px).pixmap(icon_px, icon_px))
        wind_icon.setFixedSize(icon_px + 1, icon_px + 1)
        self.wind_icon = wind_icon
        self.velocity_label = AdaptiveLabel("—")
        self.velocity_label.setStyleSheet(f"font-size:{font_px}px; color:#667085;")
        row.addWidget(temp_icon)
        row.addWidget(self.temp_label)
        row.addSpacing(gap)
        press_group = QHBoxLayout()
        press_group.setContentsMargins(0, 0, 0, 0)
        press_group.setSpacing(0)
        press_group.addWidget(press_icon)
        press_group.addWidget(self.pressure_sign)
        press_group.addWidget(self.pressure_label)
        row.addLayout(press_group)
        row.addSpacing(gap)
        row.addWidget(wind_icon)
        row.addWidget(self.velocity_label)
        if outer_stretch:
            row.addStretch(1)
        return row

    def _build_list(self) -> None:
        root = QVBoxLayout(self)
        # 4 px under the reserved strip: the blank below the content comes to
        # 24 px (18 px strip + 4 px air + rounding), which is the slight
        # increase over the original 19 px that was asked for.
        root.setContentsMargins(11, 16, 11, 4)
        root.setSpacing(1)
        self._root_layout = root
        self._build_top(root)

        # Temperature and velocity are secondary metadata: keep them in the
        # top-right so the trend chart can use the full lower body.
        top_meta = self._make_meta_row(
            11.8, 12, "#EF4444", "#7C3AED", "#3B82F6", 6, 10, False)
        # Temperature/velocity sit between the identity and the buttons.
        insert_at = self._top_row.indexOf(self.settings_btn)
        if insert_at < 0:
            insert_at = max(0, self._top_row.count() - 1)
        self._top_row.insertLayout(insert_at, top_meta)
        self._meta_row = top_meta

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)

        value_col = QVBoxLayout()
        value_col.setContentsMargins(0, 0, 0, 0)
        value_col.setSpacing(1)
        value_label = QLabel("实际流量")
        value_label.setObjectName("cardLabel")
        value_col.addStretch(1)
        value_col.addWidget(value_label)
        actual_row = QHBoxLayout()
        actual_row.setContentsMargins(0, 0, 0, 0)
        actual_row.setSpacing(4)
        self.actual = QLabel("—")
        self.actual.setStyleSheet(
            f"font-size:22px; font-weight:600; color:{self.color};"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
        )
        self.unit = QLabel(self.display_unit())
        self.unit.setStyleSheet("font-size:11.2px; color:#667085;")
        # A negative reading keeps its digits and puts the sign above the
        # unit, so the number never slides sideways when the sign appears.
        self.actual_sign = QLabel("")
        self.actual_sign.setFixedHeight(10)
        self.actual_sign.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        self.actual_sign.setStyleSheet(
            "font-size:12px; font-weight:700; color:#C0322F; padding:0;")
        unit_col = QVBoxLayout()
        unit_col.setContentsMargins(0, 0, 0, 0)
        unit_col.setSpacing(0)
        unit_col.addWidget(self.actual_sign)
        unit_col.addWidget(self.unit)
        actual_row.addWidget(self.actual)
        actual_row.addLayout(unit_col)
        actual_row.addStretch(0)
        actual_row.addStretch(1)
        value_col.addLayout(actual_row)
        value_col.setSizeConstraint(QLayout.SetMinimumSize)
        body.addLayout(value_col, 0)

        setpoint_col = QVBoxLayout()
        setpoint_col.setContentsMargins(0, 0, 0, 0)
        setpoint_col.setSpacing(1)
        self.setpoint_caption = QLabel("设定流量")
        self.setpoint_caption.setObjectName("cardLabel")
        setpoint_col.addStretch(1)
        setpoint_col.addWidget(self.setpoint_caption)
        setpoint_row = QHBoxLayout()
        self._setpoint_row = setpoint_row
        setpoint_row.setContentsMargins(0, 0, 0, 0)
        setpoint_row.setSpacing(4)
        setpoint_row.addWidget(self.setpoint_box, 0)
        self.setpoint_unit = UnitButton(self.device.unit)
        setpoint_row.addWidget(self.setpoint_unit, 0, Qt.AlignBottom)
        self._unit_labels = []
        setpoint_row.addStretch(1)
        setpoint_col.addLayout(setpoint_row)
        setpoint_col.setSizeConstraint(QLayout.SetMinimumSize)
        body.addLayout(setpoint_col, 0)

        self.trend.setMinimumWidth(150)
        self.trend.setMinimumHeight(44)
        self.trend.setMaximumHeight(16777215)
        self.trend.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # Breathing room so the axis labels never read as part of the
        # setpoint column.
        body.addSpacing(10)
        body.addWidget(self.trend, 1)
        root.addLayout(body)
        # The alert band is a real layout row of fixed height: the space is
        # reserved before anything is wrong, so an alarm fills it instead of
        # growing the card and pushing the rest of the list around.
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert_band.setVisible(True)
        root.addWidget(self.alert_band)
        self.telemetry.setVisible(False)

    def _build_grid(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(9, 6, 9, 5)
        root.setSpacing(0)
        self._root_layout = root
        self._build_top(root)
        self.trend.setVisible(False)
        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(6)
        self.grid_setpoint = QLabel("设定")
        self.grid_setpoint.setStyleSheet(
            "font-size:9px; color:#667085; padding-top:1px;"
        )
        self.grid_setpoint.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.grid_setpoint.setFixedHeight(16)
        self.grid_setpoint.setFixedWidth(26)
        self.grid_scale = QLabel("")
        self.grid_scale.setVisible(False)
        self.setpoint_box.setFixedHeight(24)
        self.setpoint_box.set_plain(True)
        self.setpoint_box.setVisible(True)
        self.setpoint_box.input.setCursor(Qt.IBeamCursor)
        self.setpoint_box.input.setStyleSheet(
            "QLineEdit#setpointInput {"
            " font-size:15.5px; font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            " color:#182235; background:transparent; border:none; padding:0; }"
            "QLineEdit#setpointInput:focus {"
            " background:transparent; border:none; padding:0;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled { color:#98A2B3;"
            " background:transparent; }"
        )
        # No fixed width: set_value() sizes the plain field to its own text,
        # which is what keeps the number and its unit close together.
        self.setpoint_box.input.setSizePolicy(QSizePolicy.Fixed,
                                              QSizePolicy.Fixed)
        self.grid_setpoint_unit = UnitButton(self.device.unit)
        self.grid_setpoint_unit.setStyleSheet(
            "QToolButton#unitButton { border:none; background:transparent;"
            " font-size:9.5px; color:#98A2B3; padding:0 1px; }"
            "QToolButton#unitButton:hover { color:#316CF4; }"
            "QToolButton#unitButton::menu-indicator { width:7px; }"
        )
        self._unit_labels = []
        scale_row.addWidget(self.grid_setpoint, 0)
        scale_row.addWidget(self.setpoint_box, 0)
        scale_row.addWidget(self.grid_setpoint_unit, 0)
        scale_row.addSpacing(14)
        scale_row.addStretch(1)
        self._scale_frame = QWidget(self)
        self._scale_frame.setLayout(scale_row)
        self._scale_frame.setFixedHeight(26)
        root.addWidget(self._scale_frame)
        # The alert is an overlay in the empty band under the setpoint: it is
        # never a layout row, so showing one cannot take height from the dial.
        self.alert_band.setParent(self)
        self.alert_band.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        # Left: the magnified window. Right column: the full-scale manometer
        # with its full-scale value tucked underneath it.
        self.gauge = FlowGauge(self)
        self.gauge.show_setpoint_text = False
        # The tile reserves a strip above the arc for its alert; 3 px of it
        # are given back by drawing the dial a little higher in its own box.
        self.gauge.dial_offset = -3
        gauge_row = QHBoxLayout()
        gauge_row.setContentsMargins(0, 0, 0, 0)
        gauge_row.setSpacing(4)
        gauge_row.addWidget(self.gauge, 1)
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)
        self.grid_range = QLabel(
            f"{self.device.full_scale:g} {self.device.unit}"
            if self.device.full_scale > 0 else "",
            self,
        )
        self.grid_range.setStyleSheet(
            "font-size:9.5px; color:#B0BAC9; padding:0;"
        )
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.mini = MiniGauge(self)
        # A reserved strip beside the dial; the mini dial and the full-scale
        # value are placed inside it by _place_grid_right(), which aligns the
        # value with the reading's unit line and stacks the dial right above.
        self._right_slot = QWidget(self)
        self._right_slot.setFixedWidth(60)
        # The slot is resized by the layout after the card's own resizeEvent,
        # so watching it is the only way to place the dial and its label with
        # final numbers instead of last frame's.
        self._right_slot.installEventFilter(self)
        self._right_slot.setAttribute(Qt.WA_NoSystemBackground, True)
        self._right_slot.setStyleSheet("background: transparent;")
        gauge_row.addWidget(self._right_slot, 0)
        root.addLayout(gauge_row, 1)
        meta_row = self._make_meta_row(
            9.5, 10, "#98A2B3", "#98A2B3", "#98A2B3", 5, 6, True)
        root.addLayout(meta_row)
        self.telemetry.setVisible(False)

    def _alert_band_height(self) -> int:
        return 17 if self.is_grid else 19

    def _set_alert_extent(self, value: float) -> None:
        self._alert_extent = max(0.0, min(1.0, float(value)))
        slot = self._alert_band_height()
        if self.is_grid:
            # A grid tile keeps one height: the alert strip lives in the gap
            # that already exists between the setpoint and the dial, and only
            # its label appears.  Nothing on the card is pushed around.
            showing = self._alert_extent > 0.5
            self.alert_band.setVisible(showing)
            # Geometry first: the overlay decides its own height from the
            # requested extent, not from isVisible(), which is still False on
            # a card that has not been shown yet — that deadlock is why a
            # grid tile could never display an alarm the list view showed.
            self._place_alert_overlay()
            self.alert.setVisible(showing)
            self.alert_band.raise_()
            return
        showing = self._alert_extent > 0.5
        # The band keeps its reserved row at all times; only the text appears.
        self.alert_band.setVisible(True)
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert.setVisible(showing)
        # Height stays at the base, so an alarm never moves the list.
        if self._base_height:
            self.setFixedHeight(self._base_height)

    alert_extent = Property(
        float, lambda self: self._alert_extent, _set_alert_extent
    )

    def _animate_alert(self, show: bool) -> None:
        target = 1.0 if show else 0.0
        if abs(target - self._alert_target) < 0.001:
            return
        self._alert_target = target
        if self._alert_anim is None:
            self._alert_anim = QPropertyAnimation(self, b"alert_extent", self)
            self._alert_anim.setDuration(190)
            self._alert_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._alert_anim.stop()
        self._alert_anim.setStartValue(self._alert_extent)
        self._alert_anim.setEndValue(target)
        self._alert_anim.start()
    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if (obj is getattr(self, "_right_slot", None)
                and event.type() == QEvent.Resize):
            self._place_grid_right()
        return super().eventFilter(obj, event)

    def _mini_painted_bottom(self) -> int:
        """Lowest painted row of the mini dial, in its own pixels.

        The dial's visible bottom is the needle at 0 %, not the arc: the
        needle points into the lower-left corner and reaches further than the
        track.  Measuring the rendered widget once per size keeps the label
        exactly on that visible edge instead of on a formula that guessed it.
        """
        mini = self.mini
        key = (mini.width(), mini.height())
        cached = getattr(self, "_mini_bottom_cache", None)
        if cached and cached[0] == key:
            return cached[1]
        offset = int(round(0.98 * mini.height()))
        try:
            pix = mini.grab()
            image = pix.toImage()
            dpr = max(1.0, pix.devicePixelRatio())
            lowest = -1
            for y in range(image.height() - 1, -1, -1):
                for x in range(0, image.width(), 2):
                    color = image.pixelColor(x, y)
                    if color.red() + color.green() + color.blue() < 735:
                        lowest = y
                        break
                if lowest >= 0:
                    break
            if lowest > 0:
                offset = int(round(lowest / dpr))
        except Exception:
            pass
        self._mini_bottom_cache = (key, offset)
        return offset

    def _place_grid_right(self) -> None:
        """Dial on top of the slot, its label hung directly under the widget.

        The label is anchored to the dial's own bottom edge, not to the slot
        bottom: an earlier version placed both against separate references and
        left a gap that grew with the card.
        """
        slot = getattr(self, "_right_slot", None)
        gauge = getattr(self, "gauge", None)
        if slot is None or gauge is None or not self.is_grid:
            return
        rect = slot.geometry()
        if rect.width() <= 0 or gauge.height() <= 0:
            return
        s = getattr(self, "_ui_scale", 1.0)
        range_h = max(12, int(round(16 * s)))
        width = max(1, rect.width())
        bottom = gauge.y() + gauge.height()
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)),
                                            bottom - rect.y() - range_h - 2))
        top = bottom - range_h - mini_h - 1
        self.mini.setGeometry(rect.x(), top, width, mini_h)
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        # The dial only paints to ~0.83 of its widget height (measured on the
        # rendered pixels), so hanging the label off the widget bottom left a
        # visible gap of about ten pixels.
        painted = int(round(0.83 * mini_h))
        self.grid_range.setGeometry(rect.x(), top + painted + 1, width, range_h)
        self.mini.raise_()
        self.grid_range.raise_()

    def _gauge_painted_top(self) -> int:
        """Topmost painted row of the big gauge, in card coordinates."""
        gauge = getattr(self, "gauge", None)
        if gauge is None or gauge.height() <= 0:
            return 0
        key = (gauge.width(), gauge.height())
        cache = getattr(self, "_gauge_top_cache", None)
        if cache is not None and cache[0] == key:
            return cache[1]
        offset = 0
        try:
            pix = gauge.grab()
            image = pix.toImage()
            dpr = max(1.0, pix.devicePixelRatio())
            for y in range(image.height()):
                for x in range(0, image.width(), 2):
                    color = image.pixelColor(x, y)
                    if (color.alpha() > 32
                            and color.red() + color.green() + color.blue() < 735):
                        offset = int(y / dpr)
                        break
                if offset:
                    break
        except Exception:
            offset = 0
        self._gauge_top_cache = (key, offset)
        return offset

    def _place_alert_overlay(self) -> None:
        """Put the grid alert strip in blank space, never over the dial."""
        if not self.is_grid:
            return
        frame = getattr(self, "_scale_frame", None)
        gauge = getattr(self, "gauge", None)
        if frame is None or gauge is None:
            return
        showing = self._alert_extent > 0.5
        height = self._alert_band_height() if showing else 0
        self.alert_band.setMaximumHeight(16777215)
        self.alert_band.setFixedHeight(height)
        if not showing:
            self.alert_band.setGeometry(9, frame.geometry().bottom() + 1,
                                        max(0, self.width() - 18), 0)
            return
        gap_top = frame.geometry().bottom() + 1
        dial_top = gauge.y() + self._gauge_painted_top()
        gap = dial_top - gap_top
        if gap >= height:
            top = gap_top + (gap - height) // 2
            left = 9
            width = max(0, self.width() - 18)
        else:
            # No vertical room: use the scale row's empty right side, which
            # sits above the dial and never takes height from the card.
            top = frame.y() + max(0, (frame.height() - height) // 2)
            unit = getattr(self, "grid_setpoint_unit", None)
            left = 9
            if unit is not None:
                right = unit.geometry().bottomRight().x() + 8
                if 0 < right < self.width() - 120:
                    left = right
            width = max(0, self.width() - left - 9)
        self.alert_band.setGeometry(left, top, width, height)
        self.alert_band.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        # Exactly one resizeEvent may exist in this class: a second definition
        # shadows the first, and the border sync that lives here was the thing
        # that silently stopped running (the ring froze at its old size).
        if getattr(self, "is_grid", False) and self.width() > 0:
            if not getattr(self, "_resizing_metrics", False):
                wanted = max(0.85, min(2.6, self.width() / 300.0))
                if abs(wanted - getattr(self, "_ui_scale", 1.0)) > 0.02:
                    self._resizing_metrics = True
                    try:
                        self._apply_metrics(wanted)
                    finally:
                        self._resizing_metrics = False
        self._sync_border_geometry()
        self._place_status_badge()
        self._place_grid_right()
        self._place_alert_overlay()

        if not getattr(self, "_shown_once", False):
            self._shown_once = True
            self._height_key = None
            self._sync_height()

    def _sync_height(self) -> None:
        """Size from the layout hint; memoised so polling stays cheap."""
        key = (self.is_grid, bool(getattr(self, "_grid_height", 0)))
        if getattr(self, "_height_key", None) == key:
            return
        self._height_key = key
        layout = self.layout()
        # All cards in a board share the same layout height.  Qt's
        # QBoxLayout.sizeHint() walked the full label/style tree for every
        # card (~0.2 s each at 150% scaling); cache the first one.
        hint_key = (self.is_grid, self._fs(1, 1), bool(getattr(self, "_grid_height", 0)))
        cache = getattr(type(self), "_HINT_CACHE", None)
        if cache is None:
            cache = {}
            type(self)._HINT_CACHE = cache
        if hint_key in cache:
            hint = cache[hint_key]
        else:
            hint = layout.sizeHint().height() if layout is not None else 0
            cache[hint_key] = hint
        if self.is_grid:
            self.setMinimumWidth(206)
            # No upper bound: the grid is two fixed columns, so a wide panel
            # must widen the tiles.  Capping them at 460 was why a 1492 px
            # board showed two 460 px cards and 570 px of nothing.
            self.setMaximumWidth(16777215)
            self._base_height = getattr(self, "_grid_height", 0) or max(160, hint)
            self.setFixedHeight(self._base_height)
            self._set_alert_extent(self._alert_extent)
            return
        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        # The reserve already sits inside the hint, so the card keeps its old
        # budget and only grows by what the strip genuinely needs.
        self._base_height = max(116, hint)
        self._set_alert_extent(self._alert_extent)

    def _refresh_role(self) -> None:
        role = (self.device.role or "unknown").strip().lower()
        label = ROLE_LABELS.get(role, ROLE_LABELS["unknown"])
        # "unknown" was drawn as a wide grey box, which read as a bigger
        # icon than the flame/droplet marks.  Same tint as the others, one
        # step smaller.
        # "unknown" used to inherit the card accent, which is grey for that
        # role, so it read as a bigger grey box.  Give it an explicit colour
        # and a smaller canvas than the role glyphs.
        # Fixed semantic colours: the card accent already encodes the device,
        # so the role glyph must encode the role.  Fuel is red, dilution is
        # blue, co-flow violet, and an unclassified channel amber.
        role_color = {
            "fuel": "#D92D20",
            "diluent": "#175CD3",
            "coflow": "#6941C6",
            "unknown": "#B54708",
        }.get(role, "#B54708")
        mark_color = role_color
        mark_size = 13 if role == "unknown" else 16
        self.role_mark.setPixmap(role_icon(role, mark_color, mark_size)
                                 .pixmap(mark_size, mark_size))

        if hasattr(self, "role_text"):
            self.role_text.setText(label)
        if hasattr(self, "role_emoji"):
            self.role_emoji.set_role(role)
            self.role_emoji.set_color(dim_color(self.color, 0.12))

    def set_trend(self, history) -> None:
        # The chart only needs the newest sample's timestamp to know whether
        # anything changed; 300-point copies five times a second are waste.
        last = history[-1] if history else None
        stamp = None if last is None else getattr(last, "t", None)
        if stamp == getattr(self, "_trend_stamp", "__unset__"):
            return
        self._trend_stamp = stamp
        if history and isinstance(history[0], TrendPoint):
            self._history = list(history)
            self.trend.set_history(history)
            return
        points = []
        for entry in history:
            if isinstance(entry, TrendPoint):
                points.append(entry)
            elif len(entry) >= 3:
                t, actual, temp = entry[0], entry[1], entry[2]
                points.append(TrendPoint(float(t), actual, None, temp,
                                         actual is not None))
            elif len(entry) >= 2:
                points.append(TrendPoint(float(entry[0]), entry[1], None))
        self._history = points
        self.trend.set_history(points)

    def _set_source_icon(self, active: bool = False) -> None:
        pix = QPixmap(16, 16)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.color if active else "#667085")
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for i in range(3):
            painter.drawRoundedRect(QRectF(2 + i * 5, 2, 3, 12), 1.2, 1.2)
        painter.end()
        self.source_btn.setIcon(QIcon(pix))

    def _on_manual_focus(self, active: bool) -> None:
        self._set_manual_editing(active)
        self.manual_editing_changed.emit(self.device.id, active)

    def _cancel_manual_edit(self) -> None:
        self._set_manual_editing(False)
        self.manual_editing_changed.emit(self.device.id, False)

    def _set_manual_editing(self, active: bool) -> None:
        if active == self._editing:
            return
        self._editing = active
        self._border.set_editing(active)
        self._animate_border(1.0 if active or self.underMouse() else 0.0)
        if active:
            # Focus may arrive before the caret is placed; select on the next
            # turn so the whole number is highlighted.
            self.setpoint_box.input.selectAll()
            QTimer.singleShot(0, self.setpoint_box.input.selectAll)

    def set_manual_enabled(self, enabled: bool) -> None:
        self.setpoint_box.set_enabled(enabled)
        if not enabled:
            self._set_manual_editing(False)

    def set_source_pick(self, active: bool) -> None:
        self.source_btn.setChecked(active)
        self._set_source_icon(active)
        self.source_btn.setToolTip(
            "点击表头选择来源；Esc 取消" if active else "选择来源列"
        )

    def _sync_gas_width(self) -> None:
        """Keep the gas name from being clipped by the card edge."""
        text = self.gas_button.text() or "气体"
        metrics = self.gas_button.fontMetrics()
        self.gas_button.setMinimumWidth(
            max(46, metrics.horizontalAdvance(text) + 22)
        )

    def _build_gas_menu(self, device: DeviceConfig) -> None:
        menu = QMenu(self.gas_button)
        menu.setStyleSheet(POPUP_STYLE)
        palette = menu.palette()
        palette.setColor(QPalette.Window, QColor("#FFFFFF"))
        palette.setColor(QPalette.Base, QColor("#FFFFFF"))
        palette.setColor(QPalette.Text, QColor("#1D2939"))
        palette.setColor(QPalette.WindowText, QColor("#1D2939"))
        palette.setColor(QPalette.ButtonText, QColor("#1D2939"))
        palette.setColor(QPalette.Highlight, QColor("#EFF4FF"))
        palette.setColor(QPalette.HighlightedText, QColor("#1D4ED8"))
        menu.setPalette(palette)
        self._gas_menu = menu
        self._gas_menu_sig = None
        menu.aboutToShow.connect(self._ensure_gas_menu)
        menu.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self.gas_button.setMenu(menu)

    def _ensure_gas_menu(self) -> None:
        """Populate the ~127 gas actions only when the menu is opened."""
        signature = self.device.gas or "气体"
        if signature == self._gas_menu_sig:
            return
        menu = self._gas_menu
        menu.clear()
        from alicat_console.gases import gas_names

        gases = gas_names()
        if signature and signature not in gases:
            gases.insert(0, signature)
        for gas in gases:
            action = menu.addAction(gas)
            action.setCheckable(True)
            action.setChecked(gas == signature)
            action.triggered.connect(
                lambda _checked=False, g=gas: QTimer.singleShot(
                    0,
                    lambda: self.gas_change_requested.emit(self.device.id, g),
                )
            )
        self._gas_menu_sig = signature

    def _set_accent(self, accent: str) -> None:
        if accent == self._accent:
            return
        self._accent = accent
        self.setStyleSheet(card_style(accent, editing=self._editing))

    def set_mapping(self, mapping: MappingConfig | None) -> None:
        # Rebuilding the gas menu is expensive; only do it when the mapping
        # actually changed (this is called on every poll otherwise).
        signature = None if mapping is None else (
            mapping.column, mapping.header, bool(mapping.column),
        )
        if signature == getattr(self, "_mapping_sig", "__unset__"):
            self.mapping = mapping
            return
        self._mapping_sig = signature
        self.mapping = mapping
        if mapping:
            source = mapping.header or f"列 {mapping.column}"
            self.identity.setToolTip(
                f"Unit {self.device.unit_id} · 来源 {mapping.column}"
                f" · {self.device.full_scale:g} {self.device.unit}"
            )
        else:
            self.identity.setToolTip(
                f"Unit {self.device.unit_id} · 未关联来源"
            )
        self._gas_menu_sig = None

    def _base_height(self) -> int:
        return 160 if self.is_grid else 98

    def set_tone_ink(self, tone: str) -> None:
        """Colour the card's side rail with the same ink as the reading.

        A green identity rail beside a red alarm reads as two different
        opinions about the device, so the rail follows the state and only
        falls back to the device colour when the state is healthy.
        """
        ink = {"error": "#C0322F", "warn": "#B54708"}.get(tone, self._accent)
        if getattr(self, "_rail_ink", None) == ink:
            return
        self._rail_ink = ink
        if getattr(self, "_border", None) is not None:
            self._border._color = QColor(ink)
            self._border.update()

    def _set_state_dot(self, color: str, tooltip: str) -> None:
        self.state.setStyleSheet(f"background:{color}; border-radius:5px;")
        self.state.setToolTip(tooltip)

    def set_grid_height(self, height: int) -> None:
        self._grid_height = max(120, int(height))
        self._height_key = None
        self.setFixedHeight(self._grid_height)

    @staticmethod
    def _fs(design: float, s: float) -> str:
        """Stylesheet font size: the baseline literal at 1.0, integer above."""
        if abs(s - 1.0) < 0.001:
            return f"{design:g}"
        return str(max(1, int(round(design * s))))

    def _apply_metrics(self, s: float) -> None:
        """Apply one scale factor to every fixed size the card owns.

        Widgets exist per view mode (a tile paints its reading in the gauge,
        a row uses a label), so every block checks what this card actually
        built before touching it.
        """
        m = CardMetrics.base().scaled(s)
        self._metrics = m
        self._ui_scale = float(s)

        def get(name):
            return getattr(self, name, None)

        root = get("_root_layout")
        if root is not None:
            if self.is_grid:
                root.setContentsMargins(m.grid_margin_left, m.grid_margin_top,
                                        m.grid_margin_right,
                                        m.grid_margin_bottom)
            else:
                root.setContentsMargins(m.list_margin_left, m.list_margin_top,
                                        m.list_margin_right,
                                        m.list_margin_bottom)
        for name, spacing in (("_top_row", m.header_spacing),
                              ("_brand", m.brand_spacing),
                              ("_actions", m.action_spacing),
                              ("_meta_row", m.meta_spacing),
                              ("_setpoint_row", m.setpoint_row_spacing)):
            layout = get(name)
            if layout is not None:
                layout.setSpacing(spacing)

        role = get("role_emoji")
        if role is not None:
            role.setFixedSize(m.role_mark_w, m.role_mark_h)
        gas = get("gas_button")
        if gas is not None:
            gas.setStyleSheet(
                "QToolButton#gasButton { border:none; background:transparent;"
                f" font-size:{m.font(m.gas_font, 1.0)}px; font-weight:700;"
                " color:#182235; padding:0 1px; }"
                "QToolButton#gasButton:hover { color:#316CF4; }"
                "QToolButton#gasButton::menu-indicator { width:9px; }")
            QTimer.singleShot(0, self._sync_gas_width)
        identity = get("identity")
        if identity is not None:
            identity.setStyleSheet(
                f"font-size:{m.font(m.unit_font, 1.0)}px; color:#98A2B3;")
        badge = get("status_badge")
        if badge is not None:
            badge.setFixedHeight(m.badge_height)
            badge.setStyleSheet(
                f"background:#F2F4F7; color:#475467;"
                f" border-radius:{max(6, m.badge_height // 2)}px;"
                f" padding:{m.badge_pad_v}px {m.badge_pad_h}px;"
                f" font-size:{m.font(m.badge_font, 1.0)}px; font-weight:600;")
        drag = get("drag_handle")
        if drag is not None:
            # Same box as the settings/source buttons: the grip used its own
            # 18 px base and read as four pixels shorter at large scales.
            drag.set_scale(m.action_btn / 18.0)
        for name in ("settings_btn", "source_btn"):
            button = get(name)
            if button is not None:
                button.setFixedSize(m.action_btn, m.action_btn)
                button.setIconSize(QSize(m.action_icon, m.action_icon))

        caption = get("setpoint_caption")
        if caption is not None:
            caption.setStyleSheet(
                f"font-size:{m.font(m.setpoint_caption_font, 1.0)}px;"
                " color:#98A2B3;")
        box = get("setpoint_box")
        if box is not None:
            box.setFixedHeight(m.setpoint_box_h)
            box.input.setFixedHeight(m.setpoint_input_h)
            box.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                f" font-size:{m.font(m.setpoint_font, 1.0)}px;"
                " font-weight:600;"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
                " color:#182235; background:transparent; border:none;"
                " padding:0; }"
                "QLineEdit#setpointInput:focus { background:transparent;"
                " border:none; padding:0;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
                "QLineEdit#setpointInput:disabled { color:#98A2B3;"
                " background:transparent; }")
            width = max(m.setpoint_width,
                        box.input.fontMetrics().horizontalAdvance(
                            box.input.text() or "0.000") + 4)
            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        for name in ("setpoint_unit", "grid_setpoint_unit"):
            unit_button = get(name)
            if unit_button is None:
                continue
            unit_button.setFixedHeight(m.unit_btn_h)
            unit_button.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(m.unit_btn_font, 1.0)}px; color:#98A2B3;"
                f" padding:0 {max(1, int(round(2 * s)))}px; }}"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                f"QToolButton#unitButton::menu-indicator {{ width:{m.font(7.0, s):.0f}px; }}")

        actual = get("actual")
        if actual is not None:
            actual.setStyleSheet(
                f"font-size:{m.font(m.actual_font, 1.0)}px; font-weight:600;"
                f" color:{getattr(self, '_actual_color', self.color)};"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;")
        unit = get("unit")
        if unit is not None:
            unit.setStyleSheet(
                f"font-size:{m.font(m.unit_caption_font, 1.0)}px;"
                " color:#667085;")
        sign = get("actual_sign")
        if sign is not None:
            sign.setFixedHeight(m.sign_h)
            sign.setStyleSheet(
                f"font-size:{m.font(m.sign_font, 1.0)}px; font-weight:700;"
                " color:#C0322F; padding:0;")
        for name in ("temp_label", "pressure_label", "velocity_label"):
            label = get(name)
            if label is not None:
                label.setStyleSheet(
                    f"font-size:{m.font(m.meta_font, 1.0)}px;"
                    " color:#667085;")
        pressure_sign = get("pressure_sign")
        if pressure_sign is not None:
            pressure_sign.setFixedWidth(max(2, int(round(6 * s))))
            pressure_sign.setStyleSheet(
                f"font-size:{m.font(m.meta_font, 1.0)}px; color:#667085;")
        for name in ("temp_icon", "press_icon", "wind_icon"):
            label = get(name)
            if label is None:
                continue
            glyph, tint = {"temp_icon": ("thermometer", "#EF4444"),
                           "press_icon": ("pressure", "#7C3AED"),
                           "wind_icon": ("wind", "#3B82F6")}[name]
            size = int(m.meta_icon)
            label.setPixmap(icon(glyph, tint, size).pixmap(size, size))
            label.setFixedSize(size, size)
        telemetry = get("telemetry")
        if telemetry is not None:
            telemetry.setStyleSheet(
                f"font-size:{m.font(m.telemetry_font, 1.0)}px;"
                " color:#98A2B3;")
        alert_band = get("alert_band")
        if alert_band is not None:
            alert_band.setFixedHeight(m.alert_reserve)
        alert = get("alert")
        if alert is not None:
            alert.setStyleSheet(f"font-size:{m.font(m.alert_font, 1.0)}px;")

        if self.is_grid:
            grid_setpoint = get("grid_setpoint")
            if grid_setpoint is not None:
                grid_setpoint.setStyleSheet(
                    f"font-size:{m.font(m.grid_setpoint_font, 1.0)}px;"
                    " color:#667085; padding-top:1px;")
                grid_setpoint.setFixedWidth(m.grid_setpoint_w)
                grid_setpoint.setFixedHeight(m.grid_setpoint_h)
            frame = get("_scale_frame")
            if frame is not None:
                frame.setFixedHeight(m.grid_scale_frame_h)
            grid_range = get("grid_range")
            if grid_range is not None:
                grid_range.setStyleSheet(
                    f"font-size:{m.font(m.grid_range_font, 1.0)}px;"
                    " color:#B0BAC9; padding:0;")
            slot = get("_right_slot")
            if slot is not None:
                slot.setFixedWidth(m.right_slot_w)
            mini = get("mini")
            if mini is not None:
                # Placement owns the size; a minimum here silently clamped the
                # dial and pushed it over the full-scale label.
                mini.setMinimumSize(max(16, int(round(16 * s))),
                                    max(16, int(round(16 * s))))
            gauge = get("gauge")
            if gauge is not None:
                gauge.set_scale(s)
                gauge.dial_offset = -int(round(3 * s))

        self.updateGeometry()
        QTimer.singleShot(0, self._place_grid_right)
        QTimer.singleShot(0, self._place_status_badge)

    def set_ui_scale(self, scale: float) -> None:
        """Grow the whole card interior with the card.

        Every fixed size lives in CardMetrics; this is the one entry point
        that applies them, so a larger tile cannot leave half its contents at
        the 300 px design size.
        """
        self._apply_metrics(float(scale))

    def set_drag_active(self, active: bool) -> None:
        """Visual lift while the card is being reordered in place."""
        if getattr(self, "_drag_active", False) == active:
            return
        self._drag_active = active
        self._border.set_editing(active)
        self._animate_border(1.0 if active else (1.0 if self.underMouse() else 0.0))
        self.setCursor(Qt.ClosedHandCursor if active else Qt.ArrowCursor)

    def declared_unit(self) -> str:
        return getattr(self, "_declared_unit", "") or ""

    def _display_factor(self) -> float:
        """Declared unit / device unit, so every number on the card agrees."""
        from alicat_console.units import conversion_factor, normalize_unit

        declared = self.declared_unit()
        device_unit = normalize_unit(self.device.unit or "")
        if not declared or not device_unit or declared == device_unit:
            return 1.0
        factor = conversion_factor(device_unit, declared)
        return float(factor) if factor else 1.0

    def _to_display(self, value):
        if value is None:
            return None
        return float(value) * self._display_factor()

    def display_unit(self) -> str:
        """The unit the instrument reports; configuration is only a fallback.

        The operator asked for WYSIWYG: whatever the frame says is what the
        card shows.  Conversions for Excel mappings happen elsewhere and
        never change the unit printed next to a live reading.
        """
        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")
        if readback:
            return readback.lower()
        return normalize_unit(self.device.unit or "").lower()

    def _refresh_range_label(self) -> None:
        """Full-scale caption uses the same unit (and case) as the dial."""
        label = getattr(self, "grid_range", None)
        if label is None:
            return
        if self.device.full_scale <= 0:
            label.setText("")
            return
        # One unit per card: the caption speaks whatever the dial and the list
        # row speak, so "0.026 slpm" can never sit above "0.25 sccm".
        unit = self.display_unit() or normalize_unit(self.device.unit or "")
        label.setText(f"{self.device.full_scale:g} {str(unit).lower()}")

    def set_unit(self, unit: str) -> None:
        """Re-label every readout after a unit change."""
        self.device.unit = unit
        self._requested_unit = normalize_unit(unit or "")
        text = (unit or "").lower()
        for name in ("setpoint_unit", "grid_setpoint_unit"):
            button = getattr(self, name, None)
            if isinstance(button, UnitButton) and button.text() != text:
                button.setText(text)
        if hasattr(self, "unit") and isinstance(self.unit, QLabel):
            self.unit.setText(text)
        for label in getattr(self, "_unit_labels", []):
            label.setText(text)
        self._refresh_range_label()
        # In grid view the big reading is painted by the gauge itself, so the
        # dial needs the new unit too; otherwise the card shows mlpm in the
        # setpoint and sccm under the reading until the next full repaint.
        for name in ("gauge", "mini"):
            dial = getattr(self, name, None)
            if dial is not None and hasattr(dial, "unit"):
                dial.unit = text
                dial.update()
        self._sync_gas_width()

    def set_link_state(self, mode: str) -> None:
        """Drive the coloured side bar: online / offline / connecting."""
        if mode == self._link_mode:
            return
        self._link_mode = mode
        self._border.set_link(mode)
        if mode == "connecting":
            self._border.set_pulse(0.0)
            self._pulse.start()
        else:
            self._pulse.stop()
            self._border.set_pulse(1.0)

    def set_connecting(self) -> None:
        self.set_link_state("connecting")
        self._set_state_dot("#316CF4", "正在连接")
        # The badge is the only visible place the reason appears; hiding it
        # here left "● 连接中" written but invisible.
        self.status_badge.setText("正在连接")
        self.status_badge.setVisible(True)
        if self.is_grid:
            # Geometry is only final after the event loop has laid the row out.
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)
        self.status_badge.setStyleSheet(
            "background:#EFF4FF; color:#1D4ED8; border-radius:7px;"
            " padding:2px 6px; font-size:9.5px; font-weight:600;"
        )

    def update_snapshot(self, snap: DeviceSnapshot | None,
                        target: float | None,
                        supply_warning=None) -> None:
        phase = self._settle.update(
            time.monotonic(),
            snap.setpoint if snap is not None else None,
            deviation_pct(self.device, snap) if snap is not None else None,
            self.tolerance_pct,
        )
        history = getattr(self, "_history", None) or ()
        recent = [getattr(point, "actual", None) for point in history
                  if getattr(point, "online", True)][-40:]
        recent = [value for value in recent if value is not None]
        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase, recent=recent,
        )
        # The instrument's own nameplate rides along in the tooltip, so the
        # card can stay short without hiding what the device really is.
        if snap is not None and (snap.model or snap.serial):
            parts = [self.device.label or self.device.id]
            if snap.model:
                parts.append(f"型号 {snap.model}")
            if snap.serial:
                parts.append(f"序列号 {snap.serial}")
            if snap.firmware:
                parts.append(f"固件 {snap.firmware}")
            self.setToolTip("\n".join(parts))
        self._state = state
        self._last_snap = snap
        self._recent_actuals.append(
            state.actual if state.online and state.actual is not None else None
        )
        if len(self._recent_actuals) > 60:
            del self._recent_actuals[:20]
        if self.gas_button.text() != (self.device.gas or "气体"):
            self.gas_button.setText(self.device.gas or "气体")
            self._sync_gas_width()
        # A gas that has not been written yet is information, not a fault: the
        # setpoint is an expectation, the frame reports what the meter is set
        # to, and preflight refuses to apply until they agree.
        self.gas_button.setToolTip(state.gas_note or "选择气体")
        if state.online:
            self.setpoint_box.set_value(state.setpoint, 3)
        else:
            self.setpoint_box.set_value(None, 3)
        self.setpoint_box.setToolTip(
            f"设定值（{self.device.unit}）· Enter 确认"
        )

        tone_colors = {
            "ok": "#12B76A", "warn": "#B54708", "error": "#F04438",
            "connecting": "#316CF4", "muted": "#98A2B3",
        }
        self.set_tone_ink(state.status_tone if state.online else "")
        dot = tone_colors.get(state.status_tone, "#98A2B3")
        self._set_state_dot(dot, state.status_text + ("\n" + "\n".join(state.alarms)
                                                     if state.alarms else ""))
        if not state.online:
            self.set_link_state("offline")
        elif state.status_tone == "connecting":
            self.set_link_state("connecting")
        else:
            self.set_link_state("online")
        badge_tone = {"ok": "ok", "warn": "warn", "error": "error",
                      "connecting": "info", "muted": "muted"}.get(state.status_tone)
        if badge_tone:
            bg, fg = {
                "ok": ("#ECFDF3", "#067647"),
                "warn": ("#FEF3E2", "#B54708"),      # 异常: amber
                "error": ("#FEECEC", "#C0322F"),     # 告警: red
                "info": ("#EFF4FF", "#1D4ED8"),
                "muted": ("#F2F4F7", "#475467"),
            }[badge_tone]
            badge_text = (
                "● 告警" if state.warning_text else
                ("● 告警" if state.status_tone == "error"
                 else f"● {state.status_text}")
            )
            self.status_badge.setText(badge_text)
            self.status_badge.setStyleSheet(
                f"background:{bg}; color:{fg}; border-radius:7px;"
                " padding:2px 6px; font-size:9.5px; font-weight:600;"
            )
        # The dot already encodes "online and healthy"; only states that an
        # operator must notice get a text badge.
        show_badge = state.status_tone in ("warn", "error", "muted",
                                           "connecting")
        if badge_tone == "info":
            # Reconnecting: the badge is the only place the reason is visible.
            self.status_badge.setText(state.status_text or "重连中")
            show_badge = True
        elif badge_tone == "muted":
            self.status_badge.setText(state.status_text or "离线")
            show_badge = True
        elif badge_tone == "warn":
            # A settling note used to be floated under the action buttons in
            # the grid; it reads like a stray label there.  Keep the marker
            # and let the normal warn badge carry only real anomalies.
            note = getattr(state, "status_text", "") or ""
            if note.startswith("调整中"):
                show_badge = False
            else:
                self.status_badge.setText("异常")
        elif badge_tone == "error":
            # 告警 = the severe state, red.
            self.status_badge.setText("告警")

        # The text is final here, so the badge can be shown and, in a tile,
        # floated into the free band under the action buttons.
        self.status_badge.setVisible(show_badge)
        if self.is_grid and show_badge:
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)

        if self.is_grid:
            self._update_grid(state, snap)
        else:
            self._update_list(state, snap)
        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)
        # The list card reserves a strip for alerts.  When there is no alarm it
        # is not left empty: the derived physics of the running point (velocity,
        # Reynolds, actual/standard ratio) goes there.  An alarm always wins.
        hint_text = (""
                     if has_alert or self.is_grid
                     else getattr(state, "physics_hint", ""))
        original_alert_lines = list(alert_lines)
        grid_tooltip = "\n".join(original_alert_lines)
        if self.is_grid:
            # A tile has room for one short line: the deviation with its
            # tolerance.  The supply hint is a sentence and never fits, so it
            # stays in the tooltip and the log.
            deviation = [t for t in alert_lines if t.startswith("流量偏差")]
            others = [t for t in alert_lines if not t.startswith("流量偏差")
                      and not t.startswith("疑似供气异常")]
            # No supply fallback: that sentence is a paragraph and a tile can
            # never hold it.  With nothing short to say the tile stays quiet;
            # the full text is still in the tooltip.
            alert_lines = (deviation or others)[:1]
            has_alert = bool(alert_lines)
            grid_tooltip = "\n".join(original_alert_lines)
        # Text and tone first, animation second: animating an empty amber bar
        # that is then recoloured is what looked like a leftover strip.
        self.alert.setText(hint_text or " · ".join(alert_lines))
        if hint_text and not has_alert:
            # Say where the number comes from: it is arithmetic on the pressure
            # and temperature, not something the meter reports, and the
            # reference temperature behind SCCM is still unconfirmed here.
            self.alert.setToolTip(
                hint_text + "\n\n"
                "「实测」= 设备同一帧报的 体积流量 ÷ 质量流量，没有额外假设。\n"
                "「推算」= 由绝压与温度按理想气体算出（参考 0 °C、1 atm）；"
                "两者相差超过 3% 时才一并显示。\n"
                "Re 与比值都是无量纲量。"
            )
        else:
            self.alert.setToolTip(
                grid_tooltip if self.is_grid else "\n".join(alert_lines))
        if has_alert or hint_text:
            self.alert.setVisible(True)
            self._animate_alert(True)
        elif self.is_grid:
            # A grid tile holds its slot with a spacer, so the label itself
            # must vanish at once; leaving an empty styled label paints a
            # coloured strip with no text in it.
            self._alert_target = 0.0
            self.alert.setVisible(False)
            self._set_alert_extent(0.0)
        else:
            self._animate_alert(False)
        severe = state.status_tone == "error"
        if hint_text and not has_alert:
            warning = bool(getattr(state, "physics_warning", False))
            self.alert.setStyleSheet(
                ("background:#FEF3E2; color:#B54708;" if warning
                 else "background:#EEF4FF; color:#316CF4;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        else:
            self.alert.setStyleSheet(
                ("background:#FEECEC; color:#C0322F;" if severe
                 else "background:#FEF3E2; color:#B54708;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        self.warning.setText(self.alert.text() if not self.is_grid else "")
        self.notes.setText(" · ".join(state.alarms))
        self._sync_height()

    def _update_grid(self, state, snap: DeviceSnapshot | None) -> None:
        # Grid tiles are narrow: a centred line reads as a status strip,
        # whereas a left-aligned one looks like it fell out of the layout.
        self.alert.setAlignment(Qt.AlignCenter)
        self.setpoint_box.set_tone(state.status_tone)
        if self.gauge is not None:
            window = self._observation_window(state)
            self.gauge.set_values(self._to_display(state.actual),
                                  self._to_display(state.setpoint),
                                  self._to_display(self.device.full_scale),
                                  self.tolerance_pct,
                                  self.display_unit(), self._accent,
                                  window=window)
            self.gauge.set_alert_tone(
                state.status_tone if state.status_tone in ("warn", "error") else ""
            )
            if self.mini is not None:
                self.mini.set_values(self._to_display(state.actual),
                                     self._to_display(state.setpoint),
                                     self._to_display(self.device.full_scale),
                                     self.display_unit(), self._accent,
                                     window)
            self._refresh_range_label()
        sp = "—" if state.setpoint is None else _fmt(state.setpoint, 1)
        self.grid_setpoint.setText("设定")

        self.temp_label.setText(
            f"{_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "—"
        )
        # The row carries gauge pressure: absolute minus the zero captured at
        # start-up.  The absolute reading stays one hover away.
        self.pressure_sign.setText(getattr(state, "gauge_sign", ""))
        self.pressure_label.setText(state.gauge_text or "—")
        self.pressure_label.setToolTip(
            f"绝压 {state.absolute_text}\n"
            f"表压 {state.gauge_text or '—'}")
        self.velocity_label.setText(
            f"{state.velocity:.2f} m/s"
            if state.velocity is not None else "—"
        )
        if snap:
            self.telemetry.setText(
                f"P {_fmt(state.pressure, 1)}  ·  Qv {_fmt(state.volumetric, 3)}"
            )

    def _observation_window(self, state) -> tuple[float, float]:
        """Magnified band centred on the setpoint.

        The setpoint is the middle graduation, so the band is symmetric about
        it: a 95 % setpoint on a 100 SCCM device shows roughly 90..100.  The
        band widens whenever the reading would otherwise leave the dial and
        closes again once the reading converges.
        """
        full = max(1e-9, self.device.full_scale)
        centre = state.setpoint
        if centre is None:
            centre = state.actual if state.actual is not None else 0.0
        half = getattr(self, "_window_half", None)
        if half is None:
            half = full * 0.02
        # Baseline magnification: +/-2 % FS, an 80:1 zoom on a full-scale dial.
        target = full * 0.02
        # Only the last 1.5 s shapes the band, so the ramp that just landed
        # cannot keep the dial zoomed out once the reading has settled.
        values = [
            value for value in getattr(self, "_recent_actuals", [])[-6:]
            if value is not None
        ]
        if len(values) >= 4:
            mean = sum(values) / len(values)
            spread = max(abs(v - mean) for v in values)
            target = max(target, spread * 2.0)
        # Hard rule: the reading never leaves the dial.  The zoom cap must
        # yield to that, otherwise a large deviation clamps the needle to the
        # end of the scale and the arc disappears entirely.
        need = (abs(state.actual - centre) * 1.35
                if state.actual is not None else 0.0)
        target = max(target, need)
        target = min(target, max(full * 0.30, need))
        # Opening is instant so the needle can never run off the end;
        # closing is eased so the dial does not twitch between samples.
        if target > half:
            half = target
        else:
            half += (target - half) * 0.25
        self._window_half = half
        return centre - half, centre + half

    def _clear_spike(self) -> None:
        self._spike_shown = False
        self.actual.setProperty("spike", False)
        self._actual_color = None            # force the next poll to repaint

    def _transient_spike(self, state) -> bool:
        """True while a single-poll bad value is still worth flagging.

        A switching transient shows up as one reading that is far from the
        median of the last few samples, while the underlying value is still
        moving slowly.  Comparing against that median catches it without
        waiting for the next sample.
        """
        history = [v for v in list(self._recent_actuals)[:-1][-6:] if v is not None]
        if state.actual is None or len(history) < 3:
            return False
        ordered = sorted(history)
        median = ordered[len(ordered) // 2]
        scale = max(abs(median), self.device.full_scale * 0.01, 1e-9)
        jump = abs(state.actual - median) / scale * 100.0
        if jump >= max(6.0, self.tolerance_pct * 2):
            self._spike_until = time.monotonic() + 1.4
        return time.monotonic() < getattr(self, "_spike_until", 0.0)

    def _update_list(self, state, snap: DeviceSnapshot | None) -> None:
        self.alert.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # The unit follows the same source the grid paints with.  It used to be
        # frozen at construction, so after a readback changed it the list said
        # sccm while the tile said slpm for the same device.
        unit = self.display_unit()
        if self.unit is not None and self.unit.text() != unit:
            self.unit.setText(unit)
        button = getattr(self, "setpoint_unit", None)
        if isinstance(button, UnitButton) and button.text() != unit:
            button.setText(unit)
        self.setpoint_box.set_tone(state.status_tone)
        # Remember the previous sign locally: the recovery checks below run
        # before and after the spike test, and both need the old value.
        was_negative = getattr(self, "_was_negative", False)
        negative = state.actual is not None and state.actual < 0
        self._was_negative = negative
        if was_negative and not negative:
            # The sign just cleared; the spike latch would otherwise hold the
            # number red for another 1.4 s and the two would visibly disagree.
            self._spike_until = 0.0
            if getattr(self, "_spike_shown", False):
                self._clear_spike()
        shown = abs(state.actual) if negative else state.actual
        self.actual.setText(_fmt(shown) if shown is not None else "—")
        self.actual_sign.setText("-" if negative else "")
        spike = state.online and self._transient_spike(state)
        if was_negative and not negative:
            # Coming back from a negative excursion is a recovery, not a
            # transient: the jump from -x to 0 must not re-latch the red that
            # the sign has just given up.
            self._spike_until = 0.0
            spike = False
        if spike and not getattr(self, "_spike_timer", None):
            # One timer, reused: it just clears the highlight after the spike
            # window closes, so the badge cannot stick.
            self._spike_timer = QTimer(self)
            self._spike_timer.setSingleShot(True)
            self._spike_timer.timeout.connect(self._clear_spike)
        if spike:
            self._spike_timer.start(1500)
        if spike != getattr(self, "_spike_shown", False):
            self._spike_shown = spike
            self.actual.setProperty("spike", spike)
        # One ink for the card: the reading follows the state tone, so a
        # green device under alarm no longer shows a green number next to a
        # red badge.
        tone_ink = {"error": "#C0322F", "warn": "#B54708"}.get(
            state.status_tone, "")
        # The colour is decided in the same statement that publishes the sign:
        # a negative reading is red on its own (it is not an alarm and writes
        # no log line), everything else follows the status tone.  The spike
        # latch deliberately plays no part, so the two can never disagree.
        actual_color = ("#C0322F" if negative else
                        (tone_ink or (self._accent if state.online
                                      else "#98A2B3")))
        # Re-parsing a stylesheet on every poll is expensive; only touch it
        # when the colour actually changes.
        if getattr(self, "_actual_color", None) != actual_color:
            self._actual_color = actual_color
            self.actual.setStyleSheet(
                f"font-size:22px; font-weight:600; color:{actual_color};"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            )
        self.temp_label.setText(
            f"{_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "—"
        )
        # The row carries gauge pressure: absolute minus the zero captured at
        # start-up.  The absolute reading stays one hover away.
        self.pressure_sign.setText(getattr(state, "gauge_sign", ""))
        self.pressure_label.setText(state.gauge_text or "—")
        self.pressure_label.setToolTip(
            f"绝压 {state.absolute_text}\n"
            f"表压 {state.gauge_text or '—'}")
        self.velocity_label.setText(
            f"{state.velocity:.2f} m/s"
            if state.velocity is not None else "—"
        )
        if snap:
            self.telemetry.setText(
                f"P {_fmt(state.pressure, 1)}    ·    Qv {_fmt(state.volumetric, 3)}"
            )

