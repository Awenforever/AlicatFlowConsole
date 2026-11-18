
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)"""
new = """        # Display only: the instrument keeps reporting PSIA over the wire.
        self.pressure_unit = FlatCombo()
        self.pressure_unit.addItem("PSIA（绝对压力）", "PSIA")
        self.pressure_unit.addItem("kPa（绝对压力）", "kPa")
        idx = self.pressure_unit.findData(
            getattr(self.cfg, "ui_pressure_unit", "PSIA"))
        self.pressure_unit.setCurrentIndex(max(0, idx))

        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)
        field(1, 0, "压力单位", self.pressure_unit)"""
assert old in text, "display fields anchor"
text = text.replace(old, new, 1)

old2 = """        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()"""
new2 = """        new.ui_gauge_tolerance_pct = self.gauge_tolerance.value()
        new.ui_pressure_unit = self.pressure_unit.currentData()"""
assert old2 in text, "collect anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("display tab offers the pressure unit")
