    def set_ui_scale(self, scale: float) -> None:
        """Grow the card interior with the card.

        A grid card is a fixed design at 1.0; wider cells get thicker dials,
        larger numerals and slightly roomier spacing instead of the same small
        type floating in more white space.
        """
        scale = max(0.86, min(1.45, float(scale)))
        if abs(scale - getattr(self, "_ui_scale", 1.0)) < 0.01:
            return
        self._ui_scale = scale
        s = scale
        if self.gauge is not None:
            self.gauge.set_scale(s)
        if getattr(self, "mini", None) is not None:
            self.mini.setMinimumSize(int(round(44 * s)), int(round(54 * s)))
        if getattr(self, "_right_slot", None) is not None:
            self._right_slot.setFixedWidth(int(round(60 * s)))
        if getattr(self, "_scale_frame", None) is not None:
            self._scale_frame.setFixedHeight(int(round(26 * s)))
        if getattr(self, "grid_setpoint", None) is not None:
            self.grid_setpoint.setStyleSheet(
                f"font-size:{round(9 * s, 1)}px; color:#667085; padding-top:1px;")
            self.grid_setpoint.setFixedWidth(int(round(26 * s)))
            self.grid_setpoint.setFixedHeight(int(round(16 * s)))
        if getattr(self, "grid_range", None) is not None:
            self.grid_range.setStyleSheet(
                f"font-size:{round(9.5 * s, 1)}px; color:#B0BAC9; padding:0;")
        if getattr(self, "grid_setpoint_unit", None) is not None:
            self.grid_setpoint_unit.setStyleSheet(
                "QToolButton#unitButton { border:none; background:transparent;"
                f" font-size:{round(9.5 * s, 1)}px; color:#98A2B3; padding:0 1px; }}"
                "QToolButton#unitButton:hover { color:#316CF4; }"
                "QToolButton#unitButton::menu-indicator { width:7px; }")
        if getattr(self, "setpoint_box", None) is not None:
            self.setpoint_box.setFixedHeight(int(round(24 * s)))
            self.setpoint_box.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                f" font-size:{round(15.5 * s, 1)}px; font-weight:600;"
                " font-family:'Cascadia Mono','Consolas',monospace;"
                " color:#182235; background:transparent; border:none; padding:0; }"
                "QLineEdit#setpointInput:focus {"
                " background:transparent; border:none; padding:0;"
                " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
                "QLineEdit#setpointInput:disabled { color:#98A2B3;"
                " background:transparent; }")
        self.updateGeometry()
