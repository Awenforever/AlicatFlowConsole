
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# back to the normal bottom margin ...
old = """        root = QVBoxLayout(self)
        # 26 px at the bottom: the alert strip needs 18 of them and a few
        # pixels of air underneath keep it off the card edge.
        root.setContentsMargins(11, 16, 11, 26)"""
new = """        root = QVBoxLayout(self)
        root.setContentsMargins(11, 16, 11, 18)"""
assert old in text, "margins anchor"
text = text.replace(old, new, 1)

# ... and add the reserve to the card height instead, so the content keeps
# every pixel it had and the strip gets a band of its own.
old2 = """        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        self._base_height = max(116, hint)
        self._set_alert_extent(self._alert_extent)"""
new2 = """        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        # The alert reserve is added on top of the hint: the strip must have a
        # band of its own that the content paid nothing for.
        self._base_height = max(116, hint) + self.ALERT_RESERVE
        self._set_alert_extent(self._alert_extent)"""
assert old2 in text, "base height anchor"
text = text.replace(old2, new2, 1)

# the overlay uses that reserve
old3 = """            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            # The reserved band is exactly the card's bottom padding: content
            # stops at height - bottom_pad, so the strip can use all of it
            # without covering a single pixel of the readout or the trend.
            height = self._alert_band_height()
            y = self.height() - bottom_pad + 1"""
new3 = """            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            # Content stops at height - reserve; the strip lives in the band
            # below it, with a few pixels of air under the card edge.
            height = self._alert_band_height()
            reserve = self.ALERT_RESERVE
            y = self.height() - reserve + 2"""
assert old3 in text, "overlay anchor"
text = text.replace(old3, new3, 1)

# constant on the class
old4 = """class DeviceCard(QFrame):"""
new4 = """class DeviceCard(QFrame):
    # Height a list card sets aside for its alert strip.  It is part of the
    # card from the start, so an alarm never makes the list jump.
    ALERT_RESERVE = 24"""
assert old4 in text, "class anchor"
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("reserve added to list card height")
