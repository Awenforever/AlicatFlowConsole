
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

text = text.replace('self.velocity_label = QLabel("估算流速 —")',
                    'self.velocity_label = QLabel("流速 —")')
text = text.replace('self.velocity_label = QLabel("估算流速 —", self)',
                    'self.velocity_label = QLabel("流速 —", self)')

old = """            f"气体温度  {_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "气体温度  —"
        )
        self.velocity_label.setText(
            f"估算流速  {state.velocity:.2f} m/s"
            if state.velocity is not None else "估算流速  —"
        )"""
new = """            f"温度 {_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "温度 —"
        )
        self.pressure_label.setText(
            "绝压 " + format_pressure(state.pressure, self.pressure_unit))
        self.velocity_label.setText(
            f"流速 {state.velocity:.2f} m/s"
            if state.velocity is not None else "流速 —"
        )"""
count = text.count(old)
assert count == 2, f"text blocks found {count}"
text = text.replace(old, new)

old2 = "    ALERT_RESERVE = 18"
new2 = ("    ALERT_RESERVE = 18\n"
        "    # Display-only pressure unit; the instrument always reports PSIA.\n"
        '    pressure_unit = "PSIA"')
assert old2 in text
text = text.replace(old2, new2, 1)

old3 = "    def _alert_band_height(self) -> int:"
new3 = ('    def set_pressure_unit(self, unit: str) -> None:\n'
        "        # Display-only: the device always reports PSIA.\n"
        "        self.pressure_unit = normalize_pressure_unit(unit)\n"
        "\n"
        "    def _alert_band_height(self) -> int:")
assert old3 in text
text = text.replace(old3, new3, 1)

text = text.replace(
    "from ..units import FLOW_UNITS, conversion_factor, normalize_unit, same_unit",
    "from ..units import (FLOW_UNITS, conversion_factor, format_pressure,\n"
    "                    normalize_pressure_unit, normalize_unit, same_unit)", 1)
p.write_text(text, encoding="utf-8")
print("card labels and pressure unit wired")
