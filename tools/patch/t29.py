from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")

# columns
old_cols = """        columns = ("设备", "Unit", "串口", "绝压", "温度", "体积流量",
                   "质量流量", "设定值", "累计", "气体", "状态", "")"""
new_cols = """        columns = ("设备", "Unit", "串口", "表压", "温度", "体积流量",
                   "质量流量", "累计", "工作点", "气体", "状态", "延迟", "")"""
assert old_cols in t, "columns anchor"
t = t.replace(old_cols, new_cols, 1)

old_w = "DASH_COLUMN_WIDTHS = (58, 84, 76, 68, 88, 92, 88, 104, 56, 58)"
new_w = "DASH_COLUMN_WIDTHS = (52, 78, 74, 66, 84, 88, 96, 74, 50, 54, 58)"
assert old_w in t
t = t.replace(old_w, new_w, 1)

# cells
old_cells = """            format_pressure(getattr(snap, "pressure", None), "kPa"),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "setpoint", None), None,
                              units.get("setpoint", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", ""), require_unit=True),
            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
        )"""
new_cells = """            format_gauge(getattr(snap, "pressure", None),
                         getattr(snap, "gauge_zero", None)),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", ""), require_unit=True),
            self._fmt_workpoint(snap),
            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
            self._fmt_latency(snap),
        )"""
assert old_cells in t, "cells anchor"
t = t.replace(old_cells, new_cells, 1)

# helpers
old_helper = """    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:"""
new_helper = """    def _fmt_workpoint(self, snap) -> str:
        """Where the reading sits in the sensor range."""
        device = next((d for d in self.cfg.devices
                       if d.id == getattr(snap, "device_id", "")), None)
        full_scale = getattr(device, "full_scale", 0.0) if device else 0.0
        if not full_scale or getattr(snap, "mass_flow", None) is None:
            return "—"
        return f"{abs(snap.mass_flow) / full_scale * 100:.0f}%"

    @staticmethod
    def _fmt_latency(snap) -> str:
        value = getattr(snap, "latency_ms", None)
        return f"{value:.0f} ms" if value else "—"

    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:"""
assert old_helper in t, "helper anchor"
t = t.replace(old_helper, new_helper, 1)

t = t.replace("from ..units import format_pressure",
              "from ..units import format_gauge, format_pressure", 1)
p.write_text(t, encoding="utf-8")
print("T29 applied")