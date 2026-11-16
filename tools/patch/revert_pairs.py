from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
# Row spacing is the single gap between an icon and its text.
text = text.replace("        row.setSpacing(8)", "        row.setSpacing(6)", 1)
replacements = [
    ("row.addWidget(self._pair(self.health_icon, self.condition_title, 6))",
     "row.addWidget(self.health_icon)\n        row.addWidget(self.condition_title)", 1),
    ("row.addWidget(self._pair(self.pressure_icon, self.pressure_label))",
     "row.addWidget(self.pressure_icon)\n        row.addWidget(self.pressure_label)", 1),
    ("row.addWidget(self._pair(self.mode_icon, self.mode_label))",
     "row.addWidget(self.mode_icon)\n        row.addWidget(self.mode_label)", 1),
    ("row.addWidget(self._pair(self.device_icon, self.device_label))",
     "row.addWidget(self.device_icon)\n        row.addWidget(self.device_label)", 1),
    ("row.addWidget(self._pair(self.hold_icon, self.hold_label))",
     "row.addWidget(self.hold_icon)\n        row.addWidget(self.hold_label)", 1),
]
for old, new, _n in replacements:
    if old not in text:
        raise SystemExit("missing: " + old)
    text = text.replace(old, new, 1)
# drop the now-unused helper
start = text.index("    @staticmethod\n    def _pair(")
end = text.index("    @staticmethod\n    def _sep(")
text = text[:start] + text[end:]
p.write_text(text, encoding="utf-8")
print("pairs reverted to plain row spacing")