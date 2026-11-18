from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old_cols = """        columns = ("设备", "Unit", "串口", "绝压", "温度", "体积流量",
                   "质量流量", "设定值", "累计", "气体", "状态", "")"""
new_cols = """        columns = ("设备", "Unit", "串口", "表压", "温度", "体积流量",
                   "质量流量", "累计", "工作点", "气体", "状态", "延迟", "")"""
assert old_cols in t, "columns"
t = t.replace(old_cols, new_cols, 1)
old_w = "DASH_COLUMN_WIDTHS = (58, 84, 76, 68, 88, 92, 88, 104, 56, 58)"
new_w = "DASH_COLUMN_WIDTHS = (52, 78, 74, 66, 84, 88, 96, 74, 50, 54, 58)"
assert old_w in t, "widths"
t = t.replace(old_w, new_w, 1)
old_cells = """            format_pressure(getattr(snap, "pressure", None), "kPa"),"""
new_cells = """            format_gauge(getattr(snap, "pressure", None),
                         getattr(snap, "gauge_zero", None)),"""
assert old_cells in t, "gauge cell"
t = t.replace(old_cells, new_cells, 1)
old_set = """            self._fmt_reading(getattr(snap, "setpoint", None), None,
                              units.get("setpoint", ""), require_unit=True),
"""
assert old_set in t, "setpoint cell"
t = t.replace(old_set, "", 1)
old_tail = """            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
        )"""
new_tail = """            self._fmt_workpoint(snap),
            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
            self._fmt_latency(snap),
        )"""
assert old_tail in t, "tail"
t = t.replace(old_tail, new_tail, 1)
t = t.replace("from ..units import format_pressure",
              "from ..units import format_gauge, format_pressure", 1)
p.write_text(t, encoding="utf-8")
print("T29 columns and cells applied")