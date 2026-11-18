from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")

old = '        columns = ("设备", "Unit", "串口", "绝压", "温度", "体积流量",',
assert old in t, "columns anchor"
start = t.index(old)
end = t.index("DASH_COLUMN_WIDTHS", start) if "DASH_COLUMN_WIDTHS" in t[start:] else -1
print("columns block preview:")
print(t[start:start+300])