
"""Detect transient top-level windows while the app runs.

A 30 fps recording can still miss a popup that lives 80 ms, so this probes the
window tree every few milliseconds instead of sampling pixels.  Every window
owned by the process is tracked with first/last sighting; anything that comes
and goes inside a few seconds is reported as transient.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import threading
import time
from pathlib import Path

user32 = ctypes.windll.user32

EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class PopupProbe(threading.Thread):
    def __init__(self, path: Path, pid: int, interval: float = 0.004):
        super().__init__(daemon=True)
        self.path = path
        self.pid = pid
        self.interval = interval
        self._stop = threading.Event()
        self._seen: dict[int, dict] = {}
        self._events: list[dict] = []

    def stop(self) -> None:
        self._stop.set()
        self.join(timeout=2.0)

    # -- window helpers -------------------------------------------------
    def _snapshot(self) -> dict[int, dict]:
        found: dict[int, dict] = {}

        def visit(hwnd, _lparam):
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != self.pid:
                return True
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 2)
            user32.GetWindowTextW(hwnd, buf, length + 2)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            found[int(hwnd)] = {
                "hwnd": int(hwnd),
                "title": buf.value,
                "cls": cls.value,
                "rect": [rect.left, rect.top, rect.right - rect.left,
                         rect.bottom - rect.top],
            }
            return True

        user32.EnumWindows(EnumWindowsProc(visit), 0)
        return found

    def run(self) -> None:
        started = time.monotonic()
        while not self._stop.is_set():
            now = time.monotonic()
            current = self._snapshot()
            for hwnd, info in current.items():
                record = self._seen.get(hwnd)
                if record is None:
                    self._seen[hwnd] = {
                        "first": now, "last": now, **info,
                    }
                    self._events.append({
                        "t": round(now - started, 3), "kind": "open", **info,
                    })
                else:
                    record["last"] = now
                    record.update(title=info["title"], rect=info["rect"])
            for hwnd in list(self._seen):
                if hwnd in current:
                    continue
                record = self._seen.pop(hwnd)
                life = record["last"] - record["first"]
                self._events.append({
                    "t": round(record["last"] - started, 3),
                    "kind": "close",
                    "hwnd": hwnd,
                    "title": record["title"],
                    "cls": record["cls"],
                    "rect": record["rect"],
                    "life_s": round(life, 3),
                    "transient": life < 3.0,
                })
            self._stop.wait(self.interval)
        # whatever is still open at the end
        for hwnd, record in self._seen.items():
            self._events.append({
                "t": round(record["last"] - started, 3),
                "kind": "still-open",
                "hwnd": hwnd,
                "title": record["title"],
                "cls": record["cls"],
                "rect": record["rect"],
            })
        self.path.write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in self._events),
            encoding="utf-8",
        )
