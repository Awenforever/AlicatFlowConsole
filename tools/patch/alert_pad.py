
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """            height = self._alert_band_height()
            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            y = self.height() - bottom_pad - height + 2
            self.alert_band.setMaximumHeight(16777215)
            self.alert_band.setFixedHeight(height if self._alert_extent > 0.5 else 0)
            self.alert_band.setGeometry(11, y, max(0, self.width() - 22), height)"""
new = """            margin = self.layout().contentsMargins() if self.layout() else None
            bottom_pad = margin.bottom() if margin is not None else 18
            # The reserved band is exactly the card's bottom padding: content
            # stops at height - bottom_pad, so the strip can use all of it
            # without covering a single pixel of the readout or the trend.
            height = max(14, bottom_pad - 2)
            y = self.height() - bottom_pad + 1
            self.alert_band.setMaximumHeight(16777215)
            self.alert_band.setFixedHeight(height if self._alert_extent > 0.5 else 0)
            self.alert_band.setGeometry(11, y, max(0, self.width() - 22), height)"""
assert old in text, "overlay anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("alert band fits the bottom padding")
