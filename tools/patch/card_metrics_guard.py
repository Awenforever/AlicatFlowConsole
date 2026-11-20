
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
start = t.index('    def _apply_metrics(self, s: float) -> None:')
end = t.index('    def set_ui_scale(self, scale: float) -> None:')
body = '''    def _apply_metrics(self, s: float) -> None:
        """Apply one scale factor to every fixed size the card owns.

        Widgets exist per view mode (a tile paints its reading in the gauge,
        a row uses a label), so every block checks what this card actually
        built before touching it.
        """
        m = CardMetrics.base().scaled(s)
        self._metrics = m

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
            box.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                f" font-size:{m.font(m.setpoint_font, 1.0)}px;"
                " font-weight:600;"
                " font-family:'Cascadia Mono','Consolas',monospace;"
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
        unit_button = get("setpoint_unit")
        if unit_button is not None:
            unit_button.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{m.font(9.5, 1.0)}px; color:#98A2B3;"
                " padding:0 1px; }"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                "QToolButton#unitButton::menu-indicator { width:7px; }")

        actual = get("actual")
        if actual is not None:
            actual.setStyleSheet(
                f"font-size:{m.font(m.actual_font, 1.0)}px; font-weight:600;"
                f" color:{getattr(self, '_actual_color', self.color)};"
                " font-family:'Cascadia Mono','Consolas',monospace;")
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
            icon = get(name)
            if icon is not None:
                icon.setFixedSize(m.meta_icon, m.meta_icon)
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
                mini.setMinimumSize(m.mini_w, m.mini_h)
            gauge = get("gauge")
            if gauge is not None:
                gauge.set_scale(s)
                gauge.dial_offset = -int(round(3 * s))

        self.updateGeometry()
        QTimer.singleShot(0, self._place_grid_right)
        QTimer.singleShot(0, self._place_status_badge)

'''
t = t[:start] + body + t[end:]
p.write_text(t, encoding='utf-8')
print('metrics applier made view-aware')
