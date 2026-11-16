    def _place_alert_overlay(self) -> None:
        """Pin the alert strip into the space the card already reserves."""
        if not self.is_grid:
            # List cards keep one height too: the alert uses the blank band
            # under the trend, so an alarm never makes the card taller and
            # never shifts its neighbours.
            height = self._alert_band_height()
            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            y = self.height() - bottom_pad - height + 2
            self.alert_band.setMaximumHeight(16777215)
            self.alert_band.setFixedHeight(height if self._alert_extent > 0.5 else 0)
            self.alert_band.setGeometry(11, y, max(0, self.width() - 22), height)
            self.alert_band.raise_()
            return
        frame = getattr(self, "_scale_frame", None)
        if frame is None:
            return
        top = frame.geometry().bottom() + 1
        # The constructor clamps this widget to zero height; the overlay has to
        # clear that clamp before it can be given the strip's height.
        showing = self._alert_extent > 0.5
        height = self._alert_band_height() if showing else 0
        self.alert_band.setMaximumHeight(16777215)
        self.alert_band.setFixedHeight(height)
        self.alert_band.setGeometry(9, top, max(0, self.width() - 18), height)
        self.alert_band.raise_()
