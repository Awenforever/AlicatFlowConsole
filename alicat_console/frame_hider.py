"""Hide small captioned Qt frames during scan-dialog construction."""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import threading

user32 = ctypes.windll.user32
EVENT_OBJECT_CREATE = 0x8000
EVENT_OBJECT_SHOW = 0x8002
WINEVENT_OUTOFCONTEXT = 0x0000
_keep = []
WINEVENTPROC = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint,
                                  ctypes.c_void_p, ctypes.c_long,
                                  ctypes.c_long, ctypes.c_uint,
                                  ctypes.c_uint)


def start_frame_hider(seconds: float = 2.0, log_path: str = "") -> None:
    pid = os.getpid()

    def callback(hook, event, hwnd, obj, child, thread, when):
        if not hwnd or obj != 0:
            return
        wp = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wp))
        if wp.value != pid:
            return
        rect = ctypes.create_string_buffer(16)
        user32.GetWindowRect(hwnd, rect)
        w = (ctypes.c_int.from_buffer(rect, 8).value
             - ctypes.c_int.from_buffer(rect, 0).value)
        h = (ctypes.c_int.from_buffer(rect, 12).value
             - ctypes.c_int.from_buffer(rect, 4).value)
        style = user32.GetWindowLongW(hwnd, -16)
        if 0 < w < 400 and 0 < h < 300 and (style & 0x00C00000):
            user32.ShowWindow(hwnd, 0)
            if log_path:
                try:
                    with open(log_path, "a", encoding="utf-8") as fh:
                        fh.write(f"{int(hwnd)} {w}x{h} {hex(style & 0xFFFFFFFF)}"
                                 + chr(10))
                except OSError:
                    pass

    proc = WINEVENTPROC(callback)
    # Install synchronously so the very next native window creation is seen;
    # installing inside the thread raced with show() and missed the frame.
    hook = user32.SetWinEventHook(
        EVENT_OBJECT_CREATE, EVENT_OBJECT_SHOW, None, proc, 0, 0,
        WINEVENT_OUTOFCONTEXT)
    _keep.append((proc, hook))

    def run() -> None:
        msg = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    threading.Thread(target=run, daemon=True).start()
