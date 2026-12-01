"""Read gas and unit out of an Excel header, without trusting exact wording.

The workbook is maintained by hand, so a column may say any of
"CH4 (SCCM)", "ch4_sccm", "甲烷流量 SCCM", "C2H4 - sccm" ...  The header is
the operator's declaration of what that column means, so it outranks the gas
read back from the instrument: a device cannot tell you which gas the sheet
wants, and the readback never changes on its own.
"""
from __future__ import annotations

import re

from .units import FLOW_UNITS as _ALL_FLOW_UNITS

# Chemical formulas and the Chinese names a lab sheet is likely to use.
GAS_TOKENS: tuple[tuple[str, str], ...] = (
    ("CH4", ("CH4", "CH₄", "METHANE", "甲烷")),
    ("C2H4", ("C2H4", "C₂H₄", "ETHYLENE", "乙烯")),
    ("C2H2", ("C2H2", "C₂H₂", "ACETYLENE", "乙炔")),
    ("C2H6", ("C2H6", "乙烷")),
    ("C3H8", ("C3H8", "PROPANE", "丙烷")),
    ("CO2", ("CO2", "CO₂", "CARBONDIOXIDE", "二氧化碳")),
    ("CO", ("CO", "CARBONMONOXIDE", "一氧化碳")),
    ("N2", ("N2", "N₂", "NITROGEN", "氮气", "氮")),
    ("H2", ("H2", "H₂", "HYDROGEN", "氢气", "氢")),
    ("O2", ("O2", "O₂", "OXYGEN", "氧气", "氧")),
    ("AIR", ("AIR", "空气")),
    ("HE", ("HE", "HELIUM", "氦气", "氦")),
    ("AR", ("AR", "ARGON", "氩气", "氩")),
)

# One list of flow units for the whole app: units.py owns it.
FLOW_UNITS: tuple[str, ...] = tuple(u for u in _ALL_FLOW_UNITS if u != "SLM")

_SPLIT = re.compile(r"[^0-9A-Z\u4e00-\u9fff\u2080-\u2089]+")


# "co-flow" is a flow descriptor, not carbon monoxide.  Normalise it away
# before tokenising, otherwise every co-flow column declares CO.
_FLOW_WORDS = {"COFLOW", "CFLOW", "FLOW"}


def _tokens(text: str) -> list[str]:
    cleaned = (text or "").strip().upper()
    cleaned = re.sub(r"CO[\s_-]*FLOW", "COFLOW", cleaned)
    return [part for part in _SPLIT.split(cleaned)
            if part and part not in _FLOW_WORDS]


def detect_gas(header: str) -> str | None:
    """Gas declared by the header, or None when the header is ambiguous.

    Matching is token-based so "CH4_COFLOW_SCCM" yields CH4 while a header
    like "流量 SCCM" (no species) yields None rather than a wrong guess.
    Longest tokens are tried first so C2H4 never matches as CH4.
    """
    tokens = _tokens(header)
    if not tokens:
        return None
    # Exact token only.  Substring matching turned "PARAMETER" into AR,
    # "H2S" into H2, "Heater power" into HE — a suggestion the operator had
    # to undo.  A species must stand on its own in the header.
    for canonical, aliases in GAS_TOKENS:
        for alias in aliases:
            token = alias.upper().replace(" ", "")
            if token in tokens:
                return canonical
    # Chinese names are unambiguous even when glued to another word
    # ("甲烷流量"), while a Latin substring is not ("AR" in "PARAMETER").
    for canonical, aliases in GAS_TOKENS:
        for alias in aliases:
            if not any("\u4e00" <= ch <= "\u9fff" for ch in alias):
                continue
            if any(alias in part for part in tokens):
                return canonical
    return None


def detect_unit(header: str) -> str | None:
    """Flow unit declared by the header, or None."""
    tokens = _tokens(header)
    # Exact token only, same rule as the gas: "slm" is not "SLPM", and a
    # guessed unit would silently rescale the channel.
    for unit in FLOW_UNITS:
        if unit in tokens:
            return unit
    return None


def describe(header: str) -> tuple[str | None, str | None]:
    return detect_gas(header), detect_unit(header)
