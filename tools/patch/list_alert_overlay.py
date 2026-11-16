
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# 1) list mode: alert band becomes an overlay, not a layout row
old = """        body.addWidget(self.trend, 1)
        root.addLayout(body)
        root.addWidget(self.alert_band)
        self.telemetry.setVisible(False)"""
new = """        body.addWidget(self.trend, 1)
        root.addLayout(body)
        # The alert is an overlay in the blank band under the trend.  It used
        # to be a layout row, so an alarm made the card taller and pushed the
        # whole list around.
        self.alert_band.setParent(self)
        self.alert_band.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.telemetry.setVisible(False)"""
assert old in text, "list alert anchor"
text = text.replace(old, new, 1)

# 2) list mode: never grow the card
old2 = """        band = int(round(slot * self._alert_extent))
        self.alert_band.setMaximumHeight(band)
        self.alert_band.setVisible(band > 0)
        if self._base_height:
            self.setFixedHeight(self._base_height + band)"""
new2 = """        showing = self._alert_extent > 0.5
        self.alert_band.setVisible(showing)
        self.alert.setVisible(showing)
        # Height stays at the base: the overlay lives in the reserve.
        if self._base_height:
            self.setFixedHeight(self._base_height)
        self._place_alert_overlay()"""
assert old2 in text, "extent anchor"
text = text.replace(old2, new2, 1)

# 3) overlay placement handles both views
block = (root / "tools" / "patch" / "alert_overlay_block.py").read_text(encoding="utf-8")
start = text.index("    def _place_alert_overlay(self) -> None:")
end = text.index("    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API")
text = text[:start] + block + "\n" + text[end:]
p.write_text(text, encoding="utf-8")
print("list alert overlay patched")
