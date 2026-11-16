
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
old = """        self.mode_icon = self._icon_label("mode", "#8B5CF6", 14)
        row.addWidget(self.mode_icon)
        self.mode_label = QLabel("模式: 实际设备")
        self.mode_label.setObjectName("statusModePill")
        row.addWidget(self.mode_label)
        self.safety_pill = QLabel("只读")"""
new = """        # The mode has its own toolbar control and a safety pill; repeating
        # "模式: …" in the footer only added noise between the separators.
        self.mode_icon = self._icon_label("mode", "#8B5CF6", 14)
        self.mode_label = QLabel("模式: 实际设备")
        self.mode_label.setObjectName("statusModePill")
        self.safety_pill = QLabel("只读")"""
assert old in text, "mode anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "main_window.py"
text2 = p2.read_text(encoding="utf-8")
old2 = """        if hasattr(self, "status_strip"):
            self.status_strip.mode_label.setText(f"模式: {mode_text}")
            self.status_strip.mode_label.setStyleSheet(
                f"background:transparent; color:{mode_fg};"
                " padding:0; font-weight:600;"
            )
            self.status_strip.set_safety(self.read_only)"""
new2 = """        if hasattr(self, "status_strip"):
            # Kept in sync but not shown: the footer no longer carries 模式.
            self.status_strip.mode_label.setText(f"模式: {mode_text}")
            self.status_strip.set_safety(self.read_only)"""
assert old2 in text2, "mode setter anchor"
text2 = text2.replace(old2, new2, 1)
p2.write_text(text2, encoding="utf-8")
print("mode entry removed from footer")
