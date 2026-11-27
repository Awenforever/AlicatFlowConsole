"""Make the taskbar use the exe icon, not Qt's generic class icon."""
from __future__ import annotations

import ctypes
import os
import sys


def force_taskbar_icon(window) -> None:
    if os.name != "nt":
        return
    try:
        hwnd = int(window.winId())
        exe = sys.executable
        user32 = ctypes.windll.user32
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x10
        LR_DEFAULTSIZE = 0x40
        WM_SETICON = 0x0080
        GCLP_HICON = -14
        GCLP_HICONSM = -34
        for size, which, index in ((32, 1, GCLP_HICON),
                                   (16, 0, GCLP_HICONSM)):
            handle = user32.LoadImageW(None, exe, IMAGE_ICON, size, size,
                                       LR_LOADFROMFILE)
            if not handle:
                handle = user32.LoadImageW(None, exe, IMAGE_ICON, 0, 0,
                                           LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if handle:
                user32.SendMessageW(hwnd, WM_SETICON, which, handle)
                user32.SetClassLongPtrW(hwnd, index, handle)
    except Exception:
        pass
