"""Detect a likely empty gas cylinder / lost supply.

An MFC holds its setpoint but cannot deliver flow if the inlet pressure
collapses. The symptom is a sustained, self-generated decay of actual flow
while the setpoint is unchanged. This monitor is deliberately conservative:
it waits for the loop to settle and only warns after a sustained drop.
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
               actual: float | None, now: float) -> SupplyWarning | None:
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
                st.warning = SupplyWarning(severity, text + "；检查气瓶/供气压力")
                return st.warning
            return st.warning
        st.below_since = None
        if ratio >= 0.90:
            st.warning = None
        return st.warning
