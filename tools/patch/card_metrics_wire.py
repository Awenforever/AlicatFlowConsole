
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, count)


# 1. keep the layout handles the metrics applier needs
sub('''        brand.addWidget(self.role_emoji)
        brand.addWidget(self.gas_button)
        top.addLayout(brand)''',
    '''        brand.addWidget(self.role_emoji)
        brand.addWidget(self.gas_button)
        self._brand = brand
        top.addLayout(brand)''')
sub('''        top.addLayout(actions)
        self._top_row = top''',
    '''        self._actions = actions
        top.addLayout(actions)
        self._top_row = top''')
sub('''        root = QVBoxLayout(self)
        # 4 px under the reserved strip: the blank below the content comes to
        # 24 px (18 px strip + 4 px air + rounding), which is the slight
        # increase over the original 19 px that was asked for.
        root.setContentsMargins(11, 16, 11, 4)
        root.setSpacing(1)
        self._build_top(root)''',
    '''        root = QVBoxLayout(self)
        # 4 px under the reserved strip: the blank below the content comes to
        # 24 px (18 px strip + 4 px air + rounding), which is the slight
        # increase over the original 19 px that was asked for.
        root.setContentsMargins(11, 16, 11, 4)
        root.setSpacing(1)
        self._root_layout = root
        self._build_top(root)''')
sub('''        top_meta = QHBoxLayout()
        top_meta.setContentsMargins(0, 0, 0, 0)''',
    '''        top_meta = QHBoxLayout()
        self._meta_row = top_meta
        top_meta.setContentsMargins(0, 0, 0, 0)''')
sub('''        setpoint_row = QHBoxLayout()
        setpoint_row.setContentsMargins(0, 0, 0, 0)
        setpoint_row.setSpacing(4)''',
    '''        setpoint_row = QHBoxLayout()
        self._setpoint_row = setpoint_row
        setpoint_row.setContentsMargins(0, 0, 0, 0)
        setpoint_row.setSpacing(4)''')
sub('''        root.setContentsMargins(9, 6, 9, 5)
        root.setSpacing(0)''',
    '''        root.setContentsMargins(9, 6, 9, 5)
        root.setSpacing(0)
        self._root_layout = root''')

# 2. the metrics applier
sub('''    def set_ui_scale(self, scale: float) -> None:''',
    '''    def _apply_metrics(self, s: float) -> None:
        """Apply one scale factor to every fixed size on the card.

        Everything the eye reads as "the card's proportions" lives in
        CardMetrics; this method is the only place that writes those numbers
        to widgets, so growing the tile cannot leave half the interior behind.
        """
        m = CardMetrics.base().scaled(s)
        self._metrics = m
        root = getattr(self, "_root_layout", None)
        if root is not None:
            if self.is_grid:
                root.setContentsMargins(m.grid_margin_left, m.grid_margin_top,
                                        m.grid_margin_right,
                                        m.grid_margin_bottom)
            else:
                root.setContentsMargins(m.list_margin_left, m.list_margin_top,
                                        m.list_margin_right,
                                        m.list_margin_bottom)
        top = getattr(self, "_top_row", None)
        if top is not None:
            top.setSpacing(m.header_spacing)
        brand = getattr(self, "_brand", None)
        if brand is not None:
            brand.setSpacing(m.brand_spacing)
        actions = getattr(self, "_actions", None)
        if actions is not None:
            actions.setSpacing(m.action_spacing)
        meta = getattr(self, "_meta_row", None)
        if meta is not None:
            meta.setSpacing(m.meta_spacing)
        row = getattr(self, "_setpoint_row", None)
        if row is not None:
            row.setSpacing(m.setpoint_row_spacing)

        self.role_emoji.setFixedSize(m.role_mark_w, m.role_mark_h)
        self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            f" font-size:{m.font(m.gas_font, 1.0)}px; font-weight:700;"
            " color:#182235; padding:0 1px; }"
            "QToolButton#gasButton:hover { color:#316CF4; }"
            "QToolButton#gasButton::menu-indicator { width:9px; }")
        self.identity.setStyleSheet(
            f"font-size:{m.font(m.unit_font, 1.0)}px; color:#98A2B3;")
        self.status_badge.setFixedHeight(m.badge_height)
        self.status_badge.setStyleSheet(
            f"background:#F2F4F7; color:#475467; border-radius:"
            f"{max(6, m.badge_height // 2)}px;"
            f" padding:{m.badge_pad_v}px {m.badge_pad_h}px;"
            f" font-size:{m.font(m.badge_font, 1.0)}px; font-weight:600;")
        for button in (self.settings_btn, self.source_btn):
            button.setFixedSize(m.action_btn, m.action_btn)
            button.setIconSize(QSize(m.action_icon, m.action_icon))

        self.setpoint_caption.setStyleSheet(
            f"font-size:{m.font(m.setpoint_caption_font, 1.0)}px;"
            " color:#98A2B3;")
        self.setpoint_box.setFixedHeight(m.setpoint_box_h)
        self.setpoint_box.input.setStyleSheet(
            "QLineEdit#setpointInput {"
            f" font-size:{m.font(m.setpoint_font, 1.0)}px; font-weight:600;"
            " font-family:'Cascadia Mono','Consolas',monospace;"
            " color:#182235; background:transparent; border:none; padding:0; }"
            "QLineEdit#setpointInput:focus { background:transparent;"
            " border:none; padding:0; selection-background-color:#2F6FED;"
            " selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled { color:#98A2B3;"
            " background:transparent; }")
        if hasattr(self, "_unit_labels"):
            self._unit_labels = []
        if getattr(self, "setpoint_unit", None) is not None:
            self.setpoint_unit.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(9.5, 1.0)}px; color:#98A2B3; padding:0 1px; }}"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                "QToolButton#unitButton::menu-indicator { width:7px; }")
        box = self.setpoint_box
        width = max(m.setpoint_width,
                    box.input.fontMetrics().horizontalAdvance(
                        box.input.text() or "0.000") + 4)
        box.input.setFixedWidth(width)
        box.setFixedWidth(width + 2)

        self.actual.setStyleSheet(
            f"font-size:{m.font(m.actual_font, 1.0)}px; font-weight:600;"
            f" color:{getattr(self, '_actual_color', self.color)};"
            " font-family:'Cascadia Mono','Consolas',monospace;")
        self.unit.setStyleSheet(
            f"font-size:{m.font(m.unit_caption_font, 1.0)}px; color:#667085;")
        self.actual_sign.setFixedHeight(m.sign_h)
        self.actual_sign.setStyleSheet(
            f"font-size:{m.font(m.sign_font, 1.0)}px; font-weight:700;"
            " color:#C0322F; padding:0;")
        for label in (getattr(self, "temp_label", None),
                      getattr(self, "pressure_label", None),
                      getattr(self, "velocity_label", None)):
            if label is not None:
                label.setStyleSheet(
                    f"font-size:{m.font(m.meta_font, 1.0)}px; color:#667085;")
        if getattr(self, "pressure_sign", None) is not None:
            self.pressure_sign.setFixedWidth(max(2, int(round(6 * s))))
            self.pressure_sign.setStyleSheet(
                f"font-size:{m.font(m.meta_font, 1.0)}px; color:#667085;")
        for name in ("temp_icon", "press_icon", "wind_icon"):
            icon = getattr(self, name, None)
            if icon is not None:
                icon.setFixedSize(m.meta_icon, m.meta_icon)
        if getattr(self, "telemetry", None) is not None:
            self.telemetry.setStyleSheet(
                f"font-size:{m.font(m.telemetry_font, 1.0)}px; color:#98A2B3;")
        if getattr(self, "alert_band", None) is not None:
            self.alert_band.setFixedHeight(m.alert_reserve)
        if getattr(self, "alert", None) is not None:
            self.alert.setStyleSheet(
                f"font-size:{m.font(m.alert_font, 1.0)}px;")
        if self.is_grid:
            if getattr(self, "grid_setpoint", None) is not None:
                self.grid_setpoint.setStyleSheet(
                    f"font-size:{m.font(m.grid_setpoint_font, 1.0)}px;"
                    " color:#667085; padding-top:1px;")
                self.grid_setpoint.setFixedWidth(m.grid_setpoint_w)
                self.grid_setpoint.setFixedHeight(m.grid_setpoint_h)
            if getattr(self, "_scale_frame", None) is not None:
                self._scale_frame.setFixedHeight(m.grid_scale_frame_h)
            if getattr(self, "grid_range", None) is not None:
                self.grid_range.setStyleSheet(
                    f"font-size:{m.font(m.grid_range_font, 1.0)}px;"
                    " color:#B0BAC9; padding:0;")
            if getattr(self, "_right_slot", None) is not None:
                self._right_slot.setFixedWidth(m.right_slot_w)
            if getattr(self, "mini", None) is not None:
                self.mini.setMinimumSize(m.mini_w, m.mini_h)
            if getattr(self, "gauge", None) is not None:
                self.gauge.set_scale(s)
                self.gauge.dial_offset = -int(round(3 * s))
        self.updateGeometry()
        QTimer.singleShot(0, self._place_grid_right)
        QTimer.singleShot(0, self._place_status_badge)

    def set_ui_scale(self, scale: float) -> None:''')

# 3. the old applier delegates to the new one
sub('''        scale = max(0.80, min(1.72, float(scale)))
        if scale > 1.05:''',
    '''        scale = max(0.85, min(2.0, float(scale)))
        if scale > 1.05:''')
p.write_text(t, encoding='utf-8')
print('metrics applier installed')
