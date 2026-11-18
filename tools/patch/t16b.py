from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = """        self.actual.setText(_fmt(state.actual) if state.actual is not None else "—")"""
new = """        negative = state.actual is not None and state.actual < 0
        shown = abs(state.actual) if negative else state.actual
        self.actual.setText(_fmt(shown) if shown is not None else "—")
        self.actual_sign.setText("-" if negative else "")
        self.actual.setStyleSheet(
            f"font-size:22px; font-weight:600; color:{'#C0322F' if negative else self.color};"
            " font-family:'Cascadia Mono','Consolas',monospace;")"""
assert old in t, "actual set anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("list negative rendering applied")