
    def _place_grid_right(self) -> None:
        """Stack the mini dial above the full-scale value, on the unit line."""
        slot = getattr(self, "_right_slot", None)
        gauge = getattr(self, "gauge", None)
        if slot is None or gauge is None or not self.is_grid:
            return
        rect = slot.geometry()
        if rect.width() <= 0 or gauge.height() <= 0:
            return
        s = getattr(self, "_ui_scale", 1.0)
        range_h = int(round(15 * s))
        bottom = gauge.y() + gauge.height() - int(round(4 * s))
        # Mini dial and full-scale value stay on one centred axis, exactly as
        # at 1.0: the value is centred in the slot, never pushed right.
        self.grid_range.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.grid_range.setGeometry(rect.x(), bottom - range_h,
                                    rect.width(), range_h)
        mini_h = int(round(58 * s))
        top = max(rect.y(), bottom - range_h - mini_h + int(round(4 * s)))
        self.mini.setGeometry(rect.x(), top, rect.width(), mini_h)
        self.grid_range.raise_()
        self.mini.raise_()
