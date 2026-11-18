from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
t = p.read_text(encoding="utf-8")
old = """    QToolButton {
        background: transparent; border: 1px solid transparent;
        border-radius: 9px; padding: 8px 12px; color: #344054;"""
new = """    QToolButton {
        background: transparent; border: 1px solid transparent;
        border-radius: 9px; padding: 5px 11px; color: #344054;"""
assert old in t, "button padding anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("toolbar buttons tightened")