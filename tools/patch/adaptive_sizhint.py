
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")

old = """    def minimumSizeHint(self):  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint"""
new = """    def sizeHint(self):  # noqa: N802 - Qt API
        # ElidedLabel shortens its own text to the current width, so the base
        # sizeHint describes whatever survived the last elide - at construction
        # that is the empty string.  Ask the metrics about the full text
        # instead, otherwise the row asks for zero width and the readings
        # vanish.
        metrics = self.fontMetrics()
        width = metrics.horizontalAdvance(self.fullText())
        return QSize(width, self.fontMetrics().height() + 2)

    def minimumSizeHint(self):  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint"""
assert old in text, "adaptive anchor"
text = text.replace(old, new, 1)
if "QSize" not in text.split("class ElidedLabel")[0]:
    text = text.replace("from PySide6.QtCore import ", "from PySide6.QtCore import QSize, ", 1)
p.write_text(text, encoding="utf-8")
print("AdaptiveLabel reports the full text width")
