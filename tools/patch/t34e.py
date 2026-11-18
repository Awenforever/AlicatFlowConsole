from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
t = p.read_text(encoding="utf-8")
old = "        border-radius: 0; spacing: 3px; padding: 0px 18px;"
new = "        border-radius: 0; spacing: 3px; padding: 6px 18px;"
assert old in t, "toolbar padding anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("toolbar padding balanced")