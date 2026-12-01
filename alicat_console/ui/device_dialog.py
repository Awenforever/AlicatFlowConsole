
"""Per-device settings dialog.

The old dialog was a tab bar plus one long form: the tabs said nothing about
what they meant, and the fields were ordered by how the config class happens
to be laid out rather than by what the operator is doing.  This version keeps
one device on screen and groups its settings into flat cards — identity,
measurement, data source, live readback — with the same visual language as the
Excel import dialog (white cards on a light page, no heavy borders).
"""
from __future__ import annotations









from .clean_combo import CleanCombo as _CleanCombo


class FlatCombo(_CleanCombo):
    """Backward-compatible name; all combos now use CleanCombo."""

    pass



