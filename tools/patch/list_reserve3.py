
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# list card: the alert band is a permanent layout row of fixed height, so the
# space is reserved from the first paint and an alarm only fills it.
old = """        body.addWidget(self.trend, 1)
        root.addLayout(body)
        # The alert is an overlay in the blank band under the trend.  It used
        # to be a layout row, so an alarm made the card taller and pushed the
        # whole list around.
        self.alert_band.setParent(self)
        self.alert_band.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.telemetry.setVisible(False)"""
new = """        body.addWidget(self.trend, 1)
        root.addLayout(body)
        # The alert band is a real layout row with a fixed height: the space is
        # reserved before anything is wrong, so an alarm fills it instead of
        # growing the card and pushing the rest of the list around.
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert_band.setVisible(True)
        root.addWidget(self.alert_band)
        self.telemetry.setVisible(False)"""
assert old in text, "band layout anchor"
text = text.replace(old, new, 1)

old2 = """        showing = self._alert_extent > 0.5
        self.alert_band.setVisible(showing)
        self.alert.setVisible(showing)
        # Height stays at the base: the overlay lives in the reserve.
        if self._base_height:
            self.setFixedHeight(self._base_height)
        self._place_alert_overlay()"""
new2 = """        showing = self._alert_extent > 0.5
        # The band itself always occupies its row; only the text appears.
        self.alert_band.setVisible(True)
        self.alert_band.setFixedHeight(self.ALERT_RESERVE)
        self.alert.setVisible(showing)
        if self._base_height:
            self.setFixedHeight(self._base_height)"""
assert old2 in text, "extent anchor"
text = text.replace(old2, new2, 1)

# the list branch of the overlay placement is gone: the layout owns it now
old3 = """        if not self.is_grid:
            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            # Content stops at height - reserve; the strip lives in the band
            # below it, with a few pixels of air under the card edge.
            height = self._alert_band_height()
            reserve = self.ALERT_RESERVE
            y = self.height() - reserve + 2
            self.alert_band.setMaximumHeight(16777215)
            self.alert_band.setFixedHeight(height if self._alert_extent > 0.5 else 0)
            self.alert_band.setGeometry(11, y, max(0, self.width() - 22), height)
            self.alert_band.raise_()
            return
        frame = getattr(self, "_scale_frame", None)"""
new3 = """        if not self.is_grid:
            return
        frame = getattr(self, "_scale_frame", None)"""
assert old3 in text, "overlay list branch anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("reserved row restored")
