from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# drop the early stylesheet: one colour decision only
old = """        self.actual_sign.setText("-" if negative else "")
        self.actual.setStyleSheet(
            f"font-size:22px; font-weight:600; color:{'#C0322F' if negative else self.color};"
            " font-family:'Cascadia Mono','Consolas',monospace;")"""
new = """        self.actual_sign.setText("-" if negative else "")"""
assert old in t, "early style anchor"
t = t.replace(old, new, 1)

old2 = """        actual_color = "#C0322F" if spike else (
            tone_ink or (self._accent if state.online else "#98A2B3"))"""
new2 = """        # A negative reading is red in its own right: it means flow against the
        # arrow, which is a fault signal regardless of the tone.
        actual_color = "#C0322F" if (spike or negative) else (
            tone_ink or (self._accent if state.online else "#98A2B3"))"""
assert old2 in t, "colour anchor"
t = t.replace(old2, new2, 1)
p.write_text(t, encoding="utf-8")
print("negative folded into the colour decision")