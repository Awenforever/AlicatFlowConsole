"""Hide this process's own small captioned native frames while a dialog opens.

The scan dialog gets a 202x97 captioned HWND created before the final frameless
window is mapped.  We could not find which Qt call creates it, so this guard
acts at the OS event: as soon as such a window is shown, hide it.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import threading
import time

user32 = ctypes.windll.user32
EVENT_OBJECT_SHOW = 0x8002
WINEVENT_OUTOFCONTEXT = 0x0000
OBJID_WINDOW = 0
WS_CAPTION = 0x00C00000
ENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
WINEVENTPROC = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint,
                                  ctypes.c_void_p, ctypes.c_long,
                                  ctypes.c_long, ctypes.c_uint,
                                  ctypes.c_uint)


class NativeFrameGuard:
    def __init__(self, keep_hwnd: int = 0):
        self.pid = os.getpid()
        self.keep_hwnd = int(keep_hwnd or 0)
        self._thread = None
        self._proc = None
        self.hidden = []
        self._stopped = threading.Event()
        self._armed = threading.Event()
        self.log_path = os.environ.get("ALICAT_GUARD_LOG") or ""
        if not self.log_path:
            try:
                from ..config import app_data_dir

                self.log_path = str(app_data_dir() / "logs" / "guard.jsonl")
            except Exception:
                self.log_path = ""

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        threading.Thread(target=self._poll, daemon=True).start()

    def _poll(self):
        import time as _time
        while not self._stopped.is_set():
            try:
                if not self._armed.is_set():
                    time.sleep(0.002)
                    continue
                for hwnd in self._windows():
                    if hwnd == self.keep_hwnd:
                        continue
                    pid = ctypes.c_ulong()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value != self.pid:
                        continue
                    if not user32.IsWindowVisible(hwnd):
                        continue
                    rect = ctypes.create_string_buffer(16)
                    user32.GetWindowRect(hwnd, rect)
                    left, top, right, bottom = (ctypes.c_int.from_buffer(rect, i).value
                                                for i in (0, 4, 8, 12))
                    width, height = right - left, bottom - top
                    style = user32.GetWindowLongW(hwnd, -16)
                    title = ctypes.create_unicode_buffer(256)
                    user32.GetWindowTextW(hwnd, title, 256)
                    if ((style & WS_CAPTION) and "扫描设备" not in title.value
                            and width > 0 and height > 0):
                        user32.ShowWindow(hwnd, 0)
                        self.hidden.append((int(hwnd), width, height, hex(style)))
                        path = self.log_path
                        if path:
                            import json as _json
                            with open(path, "a", encoding="utf-8") as fh:
                                fh.write(_json.dumps({"hwnd": int(hwnd),
                                                      "w": width, "h": height,
                                                      "style": hex(style)}) + chr(10))
            except Exception:
                pass
            _time.sleep(0.0005)

    def _windows(self):
        found = []
        def collect(hwnd, _):
            found.append(int(hwnd))
            return True
        user32.EnumWindows(ENUMPROC(collect), 0)
        # also children of every top-level window
        def child_cb(hwnd, _):
            found.append(int(hwnd))
            return True
        proc = ENUMPROC(child_cb)
        for hwnd in list(found):
            user32.EnumChildWindows(hwnd, proc, 0)
        return found

    def _run(self):
        self._proc = WINEVENTPROC(self._callback)
        self._hook = user32.SetWinEventHook(
            EVENT_OBJECT_SHOW, EVENT_OBJECT_SHOW, None, self._proc, 0, 0,
            WINEVENT_OUTOFCONTEXT)
        msg = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def arm(self):
        self._armed.set()

    def disarm(self):
        self._armed.clear()

    def stop(self):
        self._stopped.set()

    def _callback(self, hook, event, hwnd, obj, child, thread, when):
        if self._stopped.is_set() or not self._armed.is_set():
            return
        if not hwnd or obj != OBJID_WINDOW or child != 0:
            return
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != self.pid or int(hwnd) == self.keep_hwnd:
            return
        rect = ctypes.create_string_buffer(16)
        user32.GetWindowRect(hwnd, rect)
        left, top, right, bottom = (ctypes.c_int.from_buffer(rect, i).value
                                    for i in (0, 4, 8, 12))
        width, height = right - left, bottom - top
        style = user32.GetWindowLongW(hwnd, -16)
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, 256)
        if ((style & WS_CAPTION) and "扫描设备" not in title.value
                and width > 0 and height > 0):
            user32.ShowWindow(ctypes.c_void_p(hwnd), 0)
            self.hidden.append((int(hwnd), width, height, hex(style)))


def guard_dialog(dialog) -> NativeFrameGuard:
    # Never call winId() here: that itself creates the native window before the
    # dialog has its final size, which is exactly the tiny captioned frame.
    guard = NativeFrameGuard(keep_hwnd=0)
    guard.start()
    return guard
