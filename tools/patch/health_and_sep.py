
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) health icon: glyph follows the state, not just the colour
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
old = """    def set_health(self, tone: str) -> None:
        color = {"ok": "#12B76A", "warn": "#B54708",
                 "error": "#F04438"}.get(tone, "#98A2B3")
        self.health_icon.setPixmap(icon("check_circle", color, 15).pixmap(15, 15))"""
new = """    def set_health(self, tone: str) -> None:
        # The glyph has to follow the state: a green-on-red check said "fine"
        # even while the console was reporting an error.
        color, glyph = {
            "ok": ("#12B76A", "check_circle"),
            "warn": ("#B54708", "warning"),
            "error": ("#F04438", "error"),
        }.get(tone, ("#98A2B3", "dot"))
        self.health_icon.setPixmap(icon(glyph, color, 15).pixmap(15, 15))"""
assert old in text, "health anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# 2) no gap of its own before the memory chip: the strip's separator does it
p2 = root / "alicat_console" / "ui" / "main_window.py"
text2 = p2.read_text(encoding="utf-8")
old2 = """        chip_layout = QHBoxLayout(chip_holder)
        chip_layout.setContentsMargins(6, 0, 14, 0)
        chip_layout.setSpacing(0)
        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)"""
new2 = """        # The separator belongs to the strip, so this holder keeps no extra
        # leading margin: the gap after 轮询 must match every other item.
        chip_layout = QHBoxLayout(chip_holder)
        chip_layout.setContentsMargins(0, 0, 14, 0)
        chip_layout.setSpacing(0)
        chip_layout.addWidget(self.status_strip.right_separator(), 0,
                              Qt.AlignVCenter)
        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)"""
assert old2 in text2, "chip anchor"
text2 = text2.replace(old2, new2, 1)
p2.write_text(text2, encoding="utf-8")
print("health glyph + memory separator patched")
