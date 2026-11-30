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


def set_system_animation(enabled: bool) -> bool:
    """Temporarily turn Windows animation effects on/off (reversible)."""
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        old = ctypes.c_int()
        user32.SystemParametersInfoW(0x0048, 0, ctypes.byref(old), 0)
        value = ctypes.c_int(1 if enabled else 0)
        ok = user32.SystemParametersInfoW(
            0x0049, 0, ctypes.byref(value), 0x0002)
        return bool(ok)
    except Exception:
        return False
