
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self._font_source = source
        self.updateGeometry()
        self.update()"""
new = """        self._font_source = source
        self._sync_width()
        self.update()"""
assert old in text, "font anchor"
text = text.replace(old, new, 1)
old2 = """        if details:
            self.setToolTip(details)
        self.updateGeometry()
        self.update()"""
new2 = """        if details:
            self.setToolTip(details)
        self._sync_width()
        self.update()"""
assert old2 in text, "stats anchor"
text = text.replace(old2, new2, 1)
old3 = """    def sizeHint(self) -> QSize:"""
new3 = """    def _sync_width(self) -> None:
        \"\"\"Pin the width to the drawn content.

        The status bar allocates this widget from its first size hint, taken
        before the stylesheet font is resolved; without a fixed width the
        value was clipped by the 13 px the larger font added.
        \"\"\"
        self.setFixedWidth(self.sizeHint().width())

    def sizeHint(self) -> QSize:"""
assert old3 in text
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("chip width pinned")
