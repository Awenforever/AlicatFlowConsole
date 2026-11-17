
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.protocol import parse_frame

frames = [
    ("B", "B +014.78 +019.15 +000.00 +000.00 +000.00 +000000.0    CH4"),
    ("A", "A +014.80 +018.61 +00.000 +00.000 00.000     He"),
    ("E", "E +014.98 +018.34 +0000.0 +0000.0 0000.0     Air"),
]
for expected, line in frames:
    try:
        f = parse_frame(line, expected)
        print(f"{expected}: OK  numeric={f.numeric} sp_idx={f.setpoint_index} "
              f"gas={f.gas!r} status={f.status} sp={f.setpoint} mass={f.mass_flow} "
              f"P={f.pressure} T={f.temperature} Qv={f.volumetric_flow}")
    except Exception as exc:
        print(f"{expected}: FAIL {type(exc).__name__}: {exc}")
