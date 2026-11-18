from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")

# --- T19: engine samples the vented pressure for a window and averages it ---
p = root / "alicat_console" / "engine.py"
t = p.read_text(encoding="utf-8")
old = """        # Absolute pressure seen right after connecting, while the rig is still
        # vented.  Gauge readings are measured against it.
        self._zero_pressure: dict[str, float] = {}
        self._zero_samples: dict[str, int] = {}"""
new = """        # Absolute pressure seen right after connecting, while the rig is still
        # vented.  Gauge readings are measured against the mean of a short
        # window: one sample carries the sensor noise straight into every
        # gauge value that follows.
        self._zero_pressure: dict[str, float] = {}
        self._zero_window: dict[str, list[float]] = {}
        self._zero_started: dict[str, float] = {}"""
assert old in t, "zero state anchor"
t = t.replace(old, new, 1)

start = t.index("    def _capture_zero(")
end = t.index("    def _schedule_retry(", start)
block = '''    ZERO_WINDOW_S = 8.0

    def _capture_zero(self, device_id: str,
                      pressure: float | None) -> float | None:
        """Average the vented pressure over the first seconds after connect.

        The rig is open to the burner side when the console starts, so this is
        the local ambient.  Eight seconds of samples (roughly 40 readings) keep
        the sensor noise out of every gauge value that follows; a single sample
        would bake one random instant into the whole session.  Until the window
        closes the running mean is used, so the card does not show a blank.
        """
        import time

        if device_id in self._zero_pressure:
            return self._zero_pressure[device_id]
        if pressure is None:
            return None
        now = time.monotonic()
        window = self._zero_window.setdefault(device_id, [])
        if not window:
            self._zero_started[device_id] = now
        window.append(float(pressure))
        mean = sum(window) / len(window)
        started = self._zero_started.get(device_id, now)
        if now - started >= self.ZERO_WINDOW_S or len(window) >= 60:
            self._zero_pressure[device_id] = mean
            spread = max(window) - min(window)
            self._log(
                "INFO",
                f"{device_id}: 表压零点取启动后 {len(window)} 次读数的平均 "
                f"{mean:.3f} PSIA（{mean * 6.894757:.1f} kPa，极差 "
                f"{spread:.3f} PSI），后续表压相对它计算。",
            )
            return mean
        return mean

'''
t = t[:start] + block + t[end:]
p.write_text(t, encoding="utf-8")
print("T19 applied")