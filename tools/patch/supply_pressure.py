
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "supply.py"
text = p.read_text(encoding="utf-8")

text = text.replace('''"""Detect a likely empty gas cylinder / lost supply.

An MFC holds its setpoint but cannot deliver flow if the inlet pressure
collapses. The symptom is a sustained, self-generated decay of actual flow
while the setpoint is unchanged. This monitor is deliberately conservative:
it waits for the loop to settle and only warns after a sustained drop.
"""''', '''"""Detect a likely empty gas cylinder / lost supply.

An MFC holds its setpoint but cannot deliver flow if the inlet pressure
collapses.  Flow shortfall alone is ambiguous: a blocked downstream path looks
identical.  When the meter also reports absolute pressure, the two causes
separate cleanly - a starved inlet sees the pressure sag while the controller
opens up, whereas a blockage holds or raises it.  This monitor is deliberately
conservative: it waits for the loop to settle and only warns after a sustained
drop.
"""''', 1)

text = text.replace("""@dataclass
class _State:
    setpoint: float = 0.0
    since: float = 0.0
    baseline: float | None = None
    below_since: float | None = None
    warning: SupplyWarning | None = None""",
"""@dataclass
class _State:
    setpoint: float = 0.0
    since: float = 0.0
    baseline: float | None = None
    below_since: float | None = None
    warning: SupplyWarning | None = None
    # Highest absolute pressure seen while this setpoint was flowing.  A
    # collapsing supply shows up as a drop from this peak, not as an absolute
    # number: the working pressure differs per rig.
    pressure_peak: float | None = None""", 1)

text = text.replace("""    def update(self, device_id: str, full_scale: float, setpoint: float | None,
               actual: float | None, now: float) -> SupplyWarning | None:""",
"""    def update(self, device_id: str, full_scale: float, setpoint: float | None,
               actual: float | None, now: float,
               pressure: float | None = None) -> SupplyWarning | None:""", 1)

text = text.replace("""        if now - st.since < self.settle_s:
            st.baseline = max(st.baseline or actual, actual)
            return None

        st.baseline = max(st.baseline or actual, actual)""",
"""        if pressure is not None:
            st.pressure_peak = max(st.pressure_peak or pressure, pressure)

        if now - st.since < self.settle_s:
            st.baseline = max(st.baseline or actual, actual)
            return None

        st.baseline = max(st.baseline or actual, actual)""", 1)

text = text.replace("""            if now - st.below_since >= self.hold_s:
                severity = "critical" if ratio < 0.35 else "warning"
                text = (
                    f"实际仅 {ratio * 100:.0f}% 设定值"
                    if ratio >= 0.05 else "实际流量接近 0"
                )
                st.warning = SupplyWarning(severity, text + "；检查气瓶/供气压力")
                return st.warning""",
"""            if now - st.below_since >= self.hold_s:
                severity = "critical" if ratio < 0.35 else "warning"
                text = (
                    f"实际仅 {ratio * 100:.0f}% 设定值"
                    if ratio >= 0.05 else "实际流量接近 0"
                )
                st.warning = SupplyWarning(
                    severity, text + self._cause(st, pressure))
                return st.warning""", 1)

text = text.rstrip("\n") + """

    @staticmethod
    def _cause(st: "_State", pressure: float | None) -> str:
        \"\"\"Say which of the two look-alike faults the pressure points to.

        A starved inlet drops away from its own peak; a blocked downstream path
        leaves the pressure where it was (or pushes it up), because the
        controller is pressing against a restriction rather than losing supply.
        \"\"\"
        peak = st.pressure_peak
        if pressure is None or peak is None or peak <= 0:
            return "；检查气瓶/供气压力"
        drop = peak - pressure
        threshold = max(0.5, 0.03 * peak)
        if drop >= threshold:
            return (f"；供气压力较峰值降 {drop:.1f} PSI"
                    "（疑似供气不足，检查气瓶/减压阀）")
        return "；供气压力未降（疑似下游阻塞或阀门问题）"
"""
p.write_text(text, encoding="utf-8")
print("supply monitor uses absolute pressure")
