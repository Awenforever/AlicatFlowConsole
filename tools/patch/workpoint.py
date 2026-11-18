
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")

addition = '''

def workpoint_pct(mass_flow: float | None, full_scale: float) -> float | None:
    """Where the reading sits in the sensor range, in percent of full scale.

    Thermal meters are least trustworthy at the extremes: below ~5 % FS the
    zero drift dominates, above ~95 % FS the curve flattens out.
    """
    if mass_flow is None or full_scale <= 0:
        return None
    return abs(mass_flow) / full_scale * 100.0


def noise_pct(values: list[float] | tuple[float, ...],
              full_scale: float) -> float | None:
    """Standard deviation of a reading series as a percentage of full scale."""
    clean = [float(v) for v in values if v is not None]
    if len(clean) < 5 or full_scale <= 0:
        return None
    mean = sum(clean) / len(clean)
    var = sum((v - mean) ** 2 for v in clean) / (len(clean) - 1)
    return (var ** 0.5) / full_scale * 100.0
'''
if "def workpoint_pct" not in text:
    text = text.rstrip("\n") + "\n" + addition
p.write_text(text, encoding="utf-8")
print("workpoint and noise helpers added")
