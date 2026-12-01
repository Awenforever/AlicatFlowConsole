"""Deferred calls that cannot outlive their owner."""
from __future__ import annotations

from PySide6.QtCore import QTimer


def _later(ms: int, fn) -> None:
    """QTimer.singleShot that survives its owner being destroyed or closed.

    PySide6 keeps a strong reference to a bound method and does not
    disconnect it when the QObject C++ side dies, so a deferred tick that
    fires after a window closed raised "Internal C++ object already
    deleted" inside the event loop and crashed the process.

    A closed-but-alive window is the other half: its pending ticks used to
    run against a window nobody owns any more (that is how a worker was
    started 250 ms after close).  Owners expose ``_closing`` for that.
    """
    owner = getattr(fn, "__self__", None)
    if owner is not None and getattr(owner, "_closing", False):
        return

    def _call() -> None:
        if owner is not None and getattr(owner, "_closing", False):
            return
        try:
            fn()
        except RuntimeError:
            return
    QTimer.singleShot(ms, _call)


later = _later
