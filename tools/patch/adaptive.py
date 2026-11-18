
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) a label that keeps its natural width but may shrink away
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
anchor = "class Toast(QFrame):"
block = '''class AdaptiveLabel(ElidedLabel):
    """Keeps its natural width, but may shrink to nothing.

    ElidedLabel alone reports 0 as its preferred width, so a row of them
    collapses; a plain QLabel reports its text as a hard minimum, which pushes
    the whole panel wider than the window.  This is the middle ground: the row
    asks for what the text needs and gives it back first when space runs out.
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

    def minimumSizeHint(self):  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint


'''
assert anchor in text
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")

# 2) use it for the six meta labels
p2 = root / "alicat_console" / "ui" / "main_window.py"
t2 = p2.read_text(encoding="utf-8")
t2 = t2.replace("self.temp_label = ElidedLabel(\"—\")", "self.temp_label = AdaptiveLabel(\"—\")")
t2 = t2.replace("self.pressure_label = ElidedLabel(\"—\")", "self.pressure_label = AdaptiveLabel(\"—\")")
t2 = t2.replace("self.velocity_label = ElidedLabel(\"—\")", "self.velocity_label = AdaptiveLabel(\"—\")")
t2 = t2.replace("from .components import (\n    ContextStrip, ElidedLabel, SectionHeader, ShiftWheelFilter,",
                "from .components import (\n    AdaptiveLabel, ContextStrip, ElidedLabel, SectionHeader,\n    ShiftWheelFilter,", 1)
p2.write_text(t2, encoding="utf-8")
print("AdaptiveLabel wired")
