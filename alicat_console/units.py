"""Flow units: one table, one source of truth.

The unit selector, the sheet-column conversion and the preflight all need the
same list.  Keeping a hardcoded five-item menu in the widget is how SLPM went
missing from the dropdown while the sheet already used it.
"""

from __future__ import annotations

#: Canonical flow units, and how many SCCM one of them is worth.
FLOW_TO_SCCM = {
    "SCCM": 1.0,
    "NCCM": 1.0,
    "CCM": 1.0,
    "MLPM": 1.0,
    "SLPM": 1000.0,
    "NLPM": 1000.0,
    "LPM": 1000.0,
    "SLM": 1000.0,
    "SCMH": 60000.0,
    "CMM": 1000000.0,
}

#: Order shown in the unit menu: small to large.
FLOW_UNITS = (
    "SCCM", "NCCM", "CCM", "MLPM", "SLPM", "NLPM", "LPM", "SLM", "SCMH", "CMM",
)


def normalize_unit(unit):
    return (unit or "").strip().upper()


def conversion_factor(source, target):
    """How many target units one source unit is worth.

    Returns None when either side is not a flow unit we know: the caller must
    then refuse rather than guess a scale.
    """
    a = FLOW_TO_SCCM.get(normalize_unit(source))
    b = FLOW_TO_SCCM.get(normalize_unit(target))
    if not a or not b:
        return None
    return a / b


def same_unit(a, b):
    return bool(a) and bool(b) and normalize_unit(a) == normalize_unit(b)
