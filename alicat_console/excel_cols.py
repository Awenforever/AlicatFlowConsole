"""openpyxl-backed column helpers, defined once.

openpyxl is imported lazily inside these helpers: importing it costs about
420 ms and must never sit in the startup path.  The Excel loader, the main
window and the dialogs previously carried private copies of the same helpers.
"""
from __future__ import annotations


def openpyxl_module():
    """The openpyxl package, imported on first use."""
    import openpyxl

    return openpyxl


def column_index(letter: str) -> int:
    """'A' -> 1, 'AB' -> 28."""
    from openpyxl.utils import column_index_from_string

    return column_index_from_string(letter)


def column_letter(index: int) -> str:
    """1 -> 'A', 28 -> 'AB'."""
    from openpyxl.utils import get_column_letter

    return get_column_letter(index)
