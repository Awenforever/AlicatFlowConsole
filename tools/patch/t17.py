from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
old = """        metrics = self.label.fontMetrics()
        content_max = self.MAX_WIDTH - 44
        single = metrics.horizontalAdvance(text) + 2"""
new = """        metrics = self.label.fontMetrics()
        content_max = self.MAX_WIDTH - 44
        # Measure the widest LINE, not the whole string: horizontalAdvance on
        # multi-line text measures every character until the newline is
        # ignored ... which is how a two-line hint was sized to 380 px.
        lines = text.splitlines() or [text]
        single = max(metrics.horizontalAdvance(line) for line in lines) + 2"""
assert old in text, "measure anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "main_window.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """            f"表压 {state.gauge_text or '—'}（零点为启动时的敞口读数）")"""
new2 = """            f"表压 {state.gauge_text or '—'}")"""
assert t2.count(old2) == 2, t2.count(old2)
t2 = t2.replace(old2, new2)
p2.write_text(t2, encoding="utf-8")
print("tooltip width fixed and parenthetical removed")