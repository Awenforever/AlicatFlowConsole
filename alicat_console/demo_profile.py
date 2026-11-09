"""Display names used while the console runs against the built-in simulator.

The labels follow the nameplates that belong to the lab rig (see the notes of
the matching devices in config.py):

* 21-1-02-0-500-500-DB9M-25-KM7100, serial 470593 -- 500 SCCM unit,
  hand-labelled 乙烯 (ethylene), so it is the C2H4 channel.
* 21-1-00-1-250-250-25-KM7100, serial 61953 -- 250 SCCM unit.
* MC-L-500 -- 500 SCCM methane unit.

Channels without a photographed nameplate keep a plain gas + range label so
the console never invents a serial number.
"""
from __future__ import annotations

DEMO_LABELS: dict[str, str] = {
    "ch4_main": "CH4 · MC-L-500 · 500 SCCM",
    "c2h4_500": "C2H4 · 21-1-02-0-500-500 · #470593",
    "n2_250": "N2 · 21-1-00-1-250-250 · #61953",
    "ch4_coflow": "Air · MFC 2 SLPM",
}


def apply_demo_labels(cfg) -> None:
    """Rewrite device labels in place (demo mode never persists this)."""
    for device in getattr(cfg, "devices", []):
        label = DEMO_LABELS.get(device.id)
        if label:
            device.label = label
