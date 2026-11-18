
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        # Absolute pressure is read in PSIA and shown in kPa; the conversion
        # lives here, the instrument is never reconfigured.
        self.pressure_label.setText(format_pressure(state.pressure, "kPa"))"""
new = """        # The row carries gauge pressure: absolute minus the zero captured at
        # start-up.  The absolute reading stays one hover away.
        self.pressure_label.setText(state.gauge_text or "—")
        self.pressure_label.setToolTip(
            f"绝压 {state.absolute_text}\\n"
            f"表压 {state.gauge_text or '—'}（零点为启动时的敞口读数）")"""
assert text.count(old) == 2, text.count(old)
text = text.replace(old, new)
p.write_text(text, encoding="utf-8")
print("cards show gauge, tooltip keeps absolute")
