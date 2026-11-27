"""Development-only window watcher used to prove sub-frame UI flashes."""
from __future__ import annotations

import ctypes
import json
import os
import struct
import threading
import time

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
GWL_STYLE = -16
WS_CAPTION = 0x00C00000


class WindowWatcher:
    """Sample this process's visible top-level windows from a plain thread.

    A QTimer only runs while the Qt event loop is alive; the scan dialog's
    modal exec and the packaged startup made it unreliable.  A thread with
    ctypes has no such dependency and writes samples.jsonl as it goes.
    """

    def __init__(self, outdir: str, interval_s: float = 0.001):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.interval_s = interval_s
        self._pid = os.getpid()
        self._stop = threading.Event()
        self._thread = None
        self.samples = 0

    def _windows(self):
        found = []
        def cb(hwnd, _):
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != self._pid or not user32.IsWindowVisible(hwnd):
                return True
            rect = ctypes.create_string_buffer(16)
            user32.GetWindowRect(hwnd, rect)
            left, top, right, bottom = struct.unpack("iiii", rect.raw)
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            found.append([int(hwnd), right - left, bottom - top, hex(style)])
            return True
        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return found

    def _run(self):
        path = os.path.join(self.outdir, "samples.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            while not self._stop.is_set():
                try:
                    windows = self._windows()
                    fh.write(json.dumps(windows) + chr(10))
                    fh.flush()
                    self.samples += 1
                except Exception as exc:  # noqa: BLE001
                    fh.write(json.dumps({"error": repr(exc)}) + chr(10))
                    fh.flush()
                time.sleep(self.interval_s)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        with open(os.path.join(self.outdir, "windows.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"samples": self.samples}, fh)
