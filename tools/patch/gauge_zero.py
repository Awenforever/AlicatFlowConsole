
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# --- units: gauge formatting ---
p = root / "alicat_console" / "units.py"
text = p.read_text(encoding="utf-8")
addition = '''

def format_gauge(value_psia: float | None,
                 zero_psia: float | None) -> str:
    """Gauge pressure in kPa against a captured zero, signed.

    The zero is whatever the meter read while the rig was vented at start-up;
    when the chamber is pumped down the result is simply negative.  No attempt
    is made to guess the weather.
    """
    if value_psia is None or zero_psia is None:
        return "—"
    delta_kpa = (value_psia - zero_psia) * PSI_TO_KPA
    if abs(delta_kpa) < 0.05:
        return "0.0 kPa"
    return f"{delta_kpa:+.1f} kPa"
'''
if "def format_gauge" not in text:
    text = text.rstrip("\n") + "\n" + addition
p.write_text(text, encoding="utf-8")

# --- models: snapshot carries the captured zero ---
p2 = root / "alicat_console" / "models.py"
t2 = p2.read_text(encoding="utf-8")
old = """    # Identity the instrument reports about itself, never a label we invent.
    model: str = ""
    serial: str = \"\""""
new = """    # Absolute pressure the meter read while the rig was still vented; the
    # gauge reading is measured against it.
    gauge_zero: float | None = None
    # Identity the instrument reports about itself, never a label we invent.
    model: str = ""
    serial: str = \"\""""
assert old in t2, "snapshot anchor"
t2 = t2.replace(old, new, 1)
p2.write_text(t2, encoding="utf-8")

# --- engine: capture the zero from the first few samples ---
p3 = root / "alicat_console" / "engine.py"
t3 = p3.read_text(encoding="utf-8")
old2 = """        # Last successful tare per device; protects the EEPROM from a loop.
        self._tare_at: dict[str, float] = {}"""
new2 = """        # Last successful tare per device; protects the EEPROM from a loop.
        self._tare_at: dict[str, float] = {}
        # Absolute pressure seen right after connecting, while the rig is still
        # vented.  Gauge readings are measured against it.
        self._zero_pressure: dict[str, float] = {}
        self._zero_samples: dict[str, int] = {}"""
assert old2 in t3, "engine init anchor"
t3 = t3.replace(old2, new2, 1)

old3 = """            total=frame.total,
            data_table=dict(old.data_table) if old else {},"""
new3 = """            total=frame.total,
            gauge_zero=self._capture_zero(device.id, frame.pressure),
            data_table=dict(old.data_table) if old else {},"""
assert old3 in t3, "snap anchor"
t3 = t3.replace(old3, new3, 1)

anchor = "    def _schedule_retry(self, device: DeviceConfig) -> None:"
block = '''    def _capture_zero(self, device_id: str,
                      pressure: float | None) -> float | None:
        """Remember the vented pressure from the first samples after connect.

        The rig is vented when the console starts (the burner side is open), so
        the first readings are the local ambient.  Six samples are kept and the
        smallest is used: a stray high sample would bias every gauge reading
        that follows, a stray low one is simply the quietest moment.
        """
        if device_id in self._zero_pressure:
            return self._zero_pressure[device_id]
        if pressure is None:
            return None
        seen = self._zero_samples.get(device_id, 0) + 1
        self._zero_samples[device_id] = seen
        previous = self._zero_samples.get("min:" + device_id)
        if previous is None or pressure < previous:
            self._zero_samples["min:" + device_id] = pressure
        if seen >= 6:
            zero = self._zero_samples.get("min:" + device_id)
            if zero is not None:
                self._zero_pressure[device_id] = zero
                self._log("INFO",
                          f"{device_id}: 表压零点取启动读数 {zero:.2f} PSIA"
                          f"（{zero * 6.894757:.1f} kPa），后续表压相对它计算。")
            return self._zero_pressure.get(device_id)
        return None

'''
assert anchor in t3
t3 = t3.replace(anchor, block + anchor, 1)

old4 = """    def connect(self) -> ConnectionResult:"""
new4 = """    def connect(self) -> ConnectionResult:"""
t3 = t3.replace(old4, new4, 1)
p3.write_text(t3, encoding="utf-8")
print("gauge zero captured by the engine")
