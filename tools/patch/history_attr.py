
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        recent = [point.actual for point in (self._trend or ())
                  if point.online and point.actual is not None][-40:]"""
new = """        history = getattr(self, "_history", None) or ()
        recent = [getattr(point, "actual", None) for point in history
                  if getattr(point, "online", True)][-40:]
        recent = [value for value in recent if value is not None]"""
assert old in text, "recent anchor"
text = text.replace(old, new, 1)

old2 = """        if history and isinstance(history[0], TrendPoint):
            self.trend.set_history(history)
            return"""
new2 = """        if history and isinstance(history[0], TrendPoint):
            self._history = list(history)
            self.trend.set_history(history)
            return"""
assert old2 in text, "set_trend anchor"
text = text.replace(old2, new2, 1)

old3 = """        self.trend.set_history(points)"""
new3 = """        self._history = points
        self.trend.set_history(points)"""
assert old3 in text, "final anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("card keeps the history it is given")
