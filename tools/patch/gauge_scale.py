from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# --- FlowGauge: scale stroke and type with the card ---------------------
old = "        self.setMinimumHeight(72)\n        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)"
new = ("        self.setMinimumHeight(72)\n"
       "        # Grid cards grow with the panel; the dial grows with them.\n"
       "        self.scale = 1.0\n"
       "        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)")
assert old in text
text = text.replace(old, new, 1)

old = "    def sizeHint(self) -> QSize:\n        return QSize(180, 92)"
new = ("    def set_scale(self, scale: float) -> None:\n"
       "        scale = max(0.8, min(1.6, float(scale)))\n"
       "        if abs(scale - self.scale) > 0.015:\n"
       "            self.scale = scale\n"
       "            self.update()\n"
       "\n"
       "    def sizeHint(self) -> QSize:\n"
       "        s = getattr(self, \"scale\", 1.0)\n"
       "        return QSize(int(180 * s), int(92 * s))")
assert old in text
text = text.replace(old, new, 1)

old = "        stroke = 9 if w < 250 else 10"
new = "        stroke = int(round((9 if w < 250 else 10) * self.scale))"
assert old in text
text = text.replace(old, new, 1)

p.write_text(text, encoding="utf-8")
print("gauge scale hooks added")