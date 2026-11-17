
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

# --- 1. new column set ---
old_cols = '''        columns = ("设备", "Unit", "串口", "来源列", "满量程", "状态", "")'''
new_cols = '''        # The seven quantities the real meters expose (T1) are the point of this
        # dashboard; the static 满量程 and the Excel 来源列 duplicated the device
        # editor and the mapping tab, so they gave up their columns.
        columns = ("设备", "Unit", "串口", "绝压", "温度", "体积流量",
                   "质量流量", "设定值", "累计", "气体", "状态", "")'''
assert old_cols in text, "columns anchor"
text = text.replace(old_cols, new_cols, 1)

# --- 2. narrower value columns ---
old_w = """            else:
                label.setFixedWidth(84)
                label.setAlignment(Qt.AlignCenter)
                header.addWidget(label)"""
new_w = """            else:
                label.setFixedWidth(DASH_VALUE_WIDTH)
                label.setAlignment(Qt.AlignCenter)
                header.addWidget(label)"""
assert old_w in text, "header width anchor"
text = text.replace(old_w, new_w, 1)

# --- 3. row cells ---
old_cells = '''        cells = (
            (84, text(4) or "?"),
            (84, text(3) or "—"),
            (84, mapping.column if is_bound else "未绑定"),
            (84, "{} {}".format(text(6) or "—", text(5) or "").strip()),
            (84, "在线" if is_online else "离线"),
        )
        for width, value in cells:
            label = QLabel(str(value))
            label.setObjectName("dashValue" if not (width == 84 and value == "未绑定")
                                else "dashWarn")
            label.setFixedWidth(width)
            label.setAlignment(Qt.AlignCenter)
            line.addWidget(label)'''
new_cells = '''        units = self._dashboard_units(snap)
        cells = (
            (text(4) or "?"),
            (text(3) or "—"),
            self._fmt_reading(getattr(snap, "pressure", None), 2,
                              units.get("pressure", "PSIA")),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", "")),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", "")),
            self._fmt_reading(getattr(snap, "setpoint", None), None,
                              units.get("setpoint", "")),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", "")),
            (getattr(snap, "gas", "") or "—"),
            ("在线" if is_online else "离线"),
        )
        for value in cells:
            label = QLabel(str(value))
            label.setObjectName("dashValue")
            label.setFixedWidth(DASH_VALUE_WIDTH)
            label.setAlignment(Qt.AlignCenter)
            line.addWidget(label)'''
assert old_cells in text, "cells anchor"
text = text.replace(old_cells, new_cells, 1)

# --- 4. helpers ---
old_helper = '''    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool) -> QWidget:'''
new_helper = '''    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:
        """Engineering units read from the device's own ??D* table."""
        table = getattr(snap, "data_table", None) or {}
        def pick(*names: str) -> str:
            for name in names:
                entry = table.get(name)
                if entry:
                    unit = (entry.get("unit") or "").strip()
                    if unit and unit != "_":
                        return unit
            return ""
        return {
            "pressure": pick("pressure", "abs press"),
            "volumetric": pick("volumetric", "volu flow"),
            "mass": pick("mass", "mass flow"),
            "setpoint": (pick("setpoint", "mass flow setpt")
                         or pick("mass", "mass flow")),
            "total": pick("mass total", "total"),
        }

    @staticmethod
    def _fmt_reading(value, places, unit: str) -> str:
        """One dashboard cell; a device that cannot report it shows an em dash."""
        if value is None:
            return "—"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "—"
        if places is None:
            magnitude = abs(number)
            places = 3 if magnitude < 1 else (2 if magnitude < 10 else 1)
        text = f"{number:.{places}f}"
        return f"{text} {unit}".strip() if unit else text

    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool) -> QWidget:'''
assert old_helper in text, "helper anchor"
text = text.replace(old_helper, new_helper, 1)
p.write_text(text, encoding="utf-8")
print("dashboard columns updated")
