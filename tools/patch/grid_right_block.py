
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
        # The full-scale caption may be wider than the slot; it borrows the
        # few free pixels on its left (the dial ends well before it) instead
        # of being clipped by the card edge.
        pad = int(round(6 * s))
        self.grid_range.setGeometry(rect.x() - pad, bottom - range_h,
                                    rect.width() + pad, range_h)
        self.grid_range.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        mini_h = int(round(58 * s))
        top = max(rect.y(), bottom - range_h - mini_h + int(round(4 * s)))
        self.mini.setGeometry(rect.x(), top, rect.width(), mini_h)
        self.grid_range.raise_()
        self.mini.raise_()
