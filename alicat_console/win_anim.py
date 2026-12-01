"""Disable the DWM open/close animation for a window (the tiny preview)."""
from __future__ import annotations

import ctypes
import os


def disable_transitions(widget) -> None:
    if os.name != "nt":
        return
    try:
        hwnd = int(widget.winId())
        value = ctypes.c_int(1)
        # DWMWA_TRANSITIONS_FORCEDISABLED = 3
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), 3, ctypes.byref(value), 4)
    except Exception:
        pass

