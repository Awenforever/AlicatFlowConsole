from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "engine.py"
t = p.read_text(encoding="utf-8")
old = """        if now - started >= self.ZERO_WINDOW_S or len(window) >= 60:"""
new = """        # Two samples minimum: a zero-length window must not freeze on the
        # very first reading.
        if len(window) >= 2 and (now - started >= self.ZERO_WINDOW_S
                                 or len(window) >= 60):"""
assert old in t, "window anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("window needs two samples")