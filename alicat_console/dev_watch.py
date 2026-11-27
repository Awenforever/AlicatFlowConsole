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
GWL_STYLE = -16
WS_CAPTION = 0x00C00000


class WindowWatcher(QObject):
    def __init__(self, outdir: str, interval_ms: int = 1, parent=None):
        super().__init__(parent)
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.frames = []
        self._pid = os.getpid()
        self._captured = set()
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
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            found.append((int(hwnd), right - left, bottom - top, style))
            return True
        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return found

    def sample(self):
        top = []
        for hwnd, width, height, style in self._windows():
            top.append((hwnd, width, height, hex(style)))
        try:
            with open(os.path.join(self.outdir, "samples.jsonl"), "a",
                      encoding="utf-8") as fh:
                import json as _json
                fh.write(_json.dumps(top) + "\n")
        except Exception:
            pass
        for hwnd, width, height, style in self._windows():
            if width <= 0 or height <= 0:
                continue
            captioned = bool(style & WS_CAPTION)
            if width < 800 or height < 500 or captioned:
                entry = {"t": round(time.monotonic(), 4), "hwnd": hwnd,
                         "w": width, "h": height, "style": hex(style),
                         "captioned": captioned}
                if hwnd not in self._captured:
                    try:
                        from PySide6.QtGui import QGuiApplication
                        screen = QGuiApplication.primaryScreen()
                        pix = screen.grabWindow(hwnd)
                        name = os.path.join(self.outdir,
                                           f"watch-{len(self._captured):03d}.png")
                        pix.save(name)
                        entry["image"] = name
                    except Exception as exc:  # noqa: BLE001
                        entry["error"] = str(exc)
                    self._captured.add(hwnd)
                self.frames.append(entry)
