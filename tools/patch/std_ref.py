
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")

old = """R_UNIVERSAL = 8.314462618  # J/(mol*K)
STANDARD_PRESSURE_PA = 101325.0
STANDARD_TEMPERATURE_K = 273.15"""
new = """R_UNIVERSAL = 8.314462618  # J/(mol*K)
STANDARD_PRESSURE_PA = 101325.0
# Reference temperature behind "SCCM/SLPM".  Alicat's GP-series handbooks state
# 0 C, which is what this constant encodes, but the same reading converts to
# about 1.031 instead of 0.945 if a unit is referenced to 25 C.  That is not a
# rounding detail - it is a 9 % difference - and it has NOT been confirmed on
# the 100.97.69.64 meters yet.  The way to settle it is empirical: run a real
# flow and compare the meter's own CCM against SCCM (see STANDARD_CHECK_S).
STANDARD_TEMPERATURE_C = 0.0
STANDARD_TEMPERATURE_K = STANDARD_TEMPERATURE_C + 273.15
# What the same P/T would give under a 25 C reference, for the comparison above.
STANDARD_TEMPERATURE_25C_K = 298.15"""
assert old in text
text = text.replace(old, new, 1)

old2 = """    return (pressure_pa / STANDARD_PRESSURE_PA) * (STANDARD_TEMPERATURE_K / temperature_k)"""
new2 = """    return ((pressure_pa / STANDARD_PRESSURE_PA)
            * (STANDARD_TEMPERATURE_K / temperature_k))


def standard_ratio_25c(pressure_psia: float | None,
                       temperature_c: float | None) -> float | None:
    \"\"\"The same ratio under a 25 C reference, to show how much it matters.\"\"\"
    if pressure_psia is None or temperature_c is None:
        return None
    pressure_pa = pressure_psia * PSI_TO_PA
    temperature_k = temperature_c + 273.15
    if pressure_pa <= 0 or temperature_k <= 0:
        return None
    return ((pressure_pa / STANDARD_PRESSURE_PA)
            * (STANDARD_TEMPERATURE_25C_K / temperature_k))"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("standard reference is now explicit and documented")
