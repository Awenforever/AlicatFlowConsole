
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)"""
new = """        self.resize(1380, 900)
        self.setMinimumSize(1120, 700)
        # A laptop panel is often smaller than 1380x900.  Ask for the design
        # size, then clamp to what this screen actually offers, otherwise the
        # right column and the status bar sit outside the visible area and the
        # window looks broken rather than merely large.
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(1380, available.width())
            height = min(900, available.height())
            self.setMinimumSize(min(1120, width), min(700, height))
            self.resize(width, height)
            self.move(available.x() + max(0, (available.width() - width) // 2),
                      available.y() + max(0, (available.height() - height) // 2))"""
assert old in text, "resize anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("window clamps to the screen")
