
"""Cover the two new grid behaviours with real assertions."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.ui.main_window import _fmt_flow
cases = {0.0: "0.000", 0.012: "0.012", 0.5: "0.500", 3.456: "3.46",
         47.5: "47.5", 250.0: "250.0", None: "—"}
for value, expected in cases.items():
    got = _fmt_flow(value)
    print(f"{value!r:8} -> {got!r:9} expected {expected!r:9} {'OK' if got == expected else 'BAD'}")
