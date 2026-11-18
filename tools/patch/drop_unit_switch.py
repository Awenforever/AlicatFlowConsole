
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# --- dialogs: drop the combo and the collected field ---
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
old = """        # Display only: the instrument keeps reporting PSIA over the wire.
        self.pressure_unit = FlatCombo()
        self.pressure_unit.addItem("PSIA（绝对压力）", "PSIA")
        self.pressure_unit.addItem("kPa（绝对压力）", "kPa")
        idx = self.pressure_unit.findData(
            getattr(self.cfg, "ui_pressure_unit", "PSIA"))
        self.pressure_unit.setCurrentIndex(max(0, idx))

        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)
        field(1, 0, "压力单位", self.pressure_unit)"""
new = """        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)"""
assert old in text, "combo anchor"
text = text.replace(old, new, 1)

old2 = """        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()
        new.ui_pressure_unit = self.pressure_unit.currentData()"""
new2 = """        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()"""
assert old2 in text, "collect anchor"
text = text.replace(old2, new2, 1)

old3 = """            format_pressure(getattr(snap, "pressure", None),
                            getattr(self.cfg, "ui_pressure_unit", "PSIA")),"""
new3 = """            format_pressure(getattr(snap, "pressure", None), "kPa"),"""
assert old3 in text, "dashboard anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")

# --- models: drop the field ---
p2 = root / "alicat_console" / "models.py"
t2 = p2.read_text(encoding="utf-8")
old4 = """    ui_gauge_tolerance_pct: float = 2.0
    # Absolute pressure is read in PSIA; the operator may prefer kPa on screen.
    ui_pressure_unit: str = "PSIA\""""
new4 = """    ui_gauge_tolerance_pct: float = 2.0"""
assert old4 in t2, "config field anchor"
t2 = t2.replace(old4, new4, 1)
p2.write_text(t2, encoding="utf-8")
print("pressure unit switch removed")
