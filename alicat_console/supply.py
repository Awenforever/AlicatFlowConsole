"""Detect a likely empty gas cylinder / lost supply.

An MFC holds its setpoint but cannot deliver flow if the inlet pressure
collapses.  Flow shortfall alone is ambiguous: a blocked downstream path looks
identical.  When the meter also reports absolute pressure, the two causes
separate cleanly - a starved inlet sees the pressure sag while the controller
opens up, whereas a blockage holds or raises it.  This monitor is deliberately
conservative: it waits for the loop to settle and only warns after a sustained
drop.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SupplyWarning:
    severity: str  # "warning" | "critical"
    text: str


@dataclass
class _State:
    setpoint: float = 0.0
    since: float = 0.0
    baseline: float | None = None
    below_since: float | None = None
    warning: SupplyWarning | None = None
    # Highest absolute pressure seen while this setpoint was flowing.  A
    # collapsing supply shows up as a drop from this peak, not as an absolute
    # number: the working pressure differs per rig.
    pressure_peak: float | None = None


class SupplyMonitor:
    def __init__(self, settle_s: float = 4.0, hold_s: float = 3.0):
        self.settle_s = settle_s
        self.hold_s = hold_s
        self._states: dict[str, _State] = {}

    def reset(self, device_id: str | None = None) -> None:
        if device_id is None:
            self._states.clear()
        else:
            self._states.pop(device_id, None)

    def update(self, device_id: str, full_scale: float, setpoint: float | None,
               actual: float | None, now: float,
               pressure: float | None = None) -> SupplyWarning | None:
        if setpoint is None or actual is None:
            self.reset(device_id)
            return None
        low_floor = max(0.5, 0.01 * max(full_scale, 0.0))
        if setpoint <= low_floor:
            self.reset(device_id)
            return None

        st = self._states.get(device_id)
        tolerance = max(0.01, 0.001 * max(full_scale, 0.0))
        if st is None or abs(setpoint - st.setpoint) > tolerance:
            st = _State(setpoint=setpoint, since=now, baseline=actual)
            self._states[device_id] = st
            return None

        if pressure is not None:
            st.pressure_peak = max(st.pressure_peak or pressure, pressure)

        if now - st.since < self.settle_s:
            st.baseline = max(st.baseline or actual, actual)
            return None

        st.baseline = max(st.baseline or actual, actual)
        ratio = actual / setpoint if setpoint else 1.0
        drop = 0.0
        if st.baseline and st.baseline > 0:
            drop = 1.0 - actual / st.baseline

        warning_now = ratio < 0.82 and (drop > 0.15 or ratio < 0.68)
        if warning_now:
            if st.below_since is None:
                st.below_since = now
            if now - st.below_since >= self.hold_s:
                severity = "critical" if ratio < 0.35 else "warning"
                text = (
                    f"实际仅 {ratio * 100:.0f}% 设定值"
                    if ratio >= 0.05 else "实际流量接近 0"
                )
                st.warning = SupplyWarning(
                    severity, text + self._cause(st, pressure))
                return st.warning
            return st.warning
        st.below_since = None
        if ratio >= 0.90:
            st.warning = None
        return st.warning

    @staticmethod
    def _cause(st: "_State", pressure: float | None) -> str:
        """Say which of the two look-alike faults the pressure points to.

        A starved inlet drops away from its own peak; a blocked downstream path
        leaves the pressure where it was (or pushes it up), because the
        controller is pressing against a restriction rather than losing supply.
        """
        peak = st.pressure_peak
        if pressure is None or peak is None or peak <= 0:
            return "；检查气瓶/供气压力"
        drop = peak - pressure
        threshold = max(0.5, 0.03 * peak)
        if drop >= threshold:
            return (f"；供气压力较峰值降 {drop:.1f} PSI"
                    "（疑似供气不足，检查气瓶/减压阀）")
        return "；供气压力未降（疑似下游阻塞或阀门问题）"
