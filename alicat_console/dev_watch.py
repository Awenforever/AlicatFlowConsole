"""Development-only window watcher used to prove sub-frame UI flashes."""
from __future__ import annotations

import ctypes
import json
import os
import struct
import time

from PySide6.QtCore import QObject, QTimer

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


class WindowWatcher(QObject):
    def __init__(self, outdir: str, interval_ms: int = 1, parent=None):
        super().__init__(parent)
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.frames = []
        self._pid = os.getpid()
        self._captured = 0
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.sample)

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()
        with open(os.path.join(self.outdir, "windows.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(self.frames, fh, ensure_ascii=False, indent=2)
        return self.frames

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
            found.append((int(hwnd), right - left, bottom - top))
            return True
        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return found

    def sample(self):
        for hwnd, width, height in self._windows():
            if width <= 0 or height <= 0:
                continue
            if width < 800 or height < 500:
                entry = {"t": round(time.monotonic(), 4), "hwnd": hwnd,
                         "w": width, "h": height}
                screen = None
                try:
                    from PySide6.QtGui import QGuiApplication
                    screen = QGuiApplication.primaryScreen()
                    pix = screen.grabWindow(hwnd)
                    name = os.path.join(self.outdir,
                                       f"tiny-{self._captured:03d}.png")
                    pix.save(name)
                    entry["image"] = name
                    self._captured += 1
                except Exception as exc:  # noqa: BLE001
                    entry["error"] = str(exc)
                self.frames.append(entry)
