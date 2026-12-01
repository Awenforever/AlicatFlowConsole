"""Make the taskbar use the exe icon, not Qt's generic class icon."""
from __future__ import annotations

import ctypes
import os
import sys


def force_taskbar_icon(window) -> None:
    if os.name != "nt":
        return
    log_path = None

    def note(message: str) -> None:
        if log_path is None:
            return
        try:
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(message + chr(10))
        except OSError:
            pass

    try:
        from .config import app_data_dir

        log_path = app_data_dir() / "logs" / "taskbar-icon.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
    except Exception as exc:  # noqa: BLE001 - diagnostic only
        note(f"error={exc!r}")

    try:
        hwnd = int(window.winId())
        exe = sys.executable
        note(f"hwnd={hwnd} exe={exe}")
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.SendMessageW.restype = ctypes.c_void_p
        user32.SetClassLongPtrW.restype = ctypes.c_void_p
        user32.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                            ctypes.c_void_p]
        ctypes.windll.shell32.ExtractIconExW.restype = ctypes.c_uint
        ctypes.windll.shell32.ExtractIconExW.argtypes = [
            ctypes.c_wchar_p, ctypes.c_int,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint]
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x10
        LR_DEFAULTSIZE = 0x40
        WM_SETICON = 0x0080
        GCLP_HICON = -14
        GCLP_HICONSM = -34
        # LoadImage cannot read icons out of an exe; ExtractIconEx is the
        # Shell API that actually returns the executable's icon handles.
        big = ctypes.c_void_p()
        small = ctypes.c_void_p()
        extracted = ctypes.windll.shell32.ExtractIconExW(
            ctypes.c_wchar_p(exe), 0, ctypes.byref(big), ctypes.byref(small), 1)
        note(f"extracted={extracted} big={big.value} small={small.value}")
        for size, which, index, handle in ((32, 1, GCLP_HICON, big.value),
                                           (16, 0, GCLP_HICONSM, small.value)):
            note(f"size={size} which={which} load={handle}")
            if handle:
                sent = user32.SendMessageW(hwnd, WM_SETICON, which,
                                           ctypes.c_void_p(handle))
                old = user32.SetClassLongPtrW(hwnd, index,
                                              ctypes.c_void_p(handle))
                note(f"seticon_old={sent} class_old={old}")
        note(f"big_now={user32.SendMessageW(hwnd, 0x007F, 1, 0)} "
             f"small_now={user32.SendMessageW(hwnd, 0x007F, 0, 0)}")
    except Exception:
        pass
