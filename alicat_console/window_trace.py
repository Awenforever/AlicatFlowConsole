"""WinEvent hook that records every top-level window show/hide of this process.

Polling can miss a window that is mapped and unmapped between two ticks; the
EVENT_OBJECT_SHOW callback is delivered when the window is shown, so a
transient tiny frame is recorded even if it lives for less than one frame.
Development only: enabled by ALICAT_TRACE_WINDOWS=<dir>.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import json
import os
import threading

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

EVENT_OBJECT_CREATE = 0x8000
EVENT_OBJECT_DESTROY = 0x8001
EVENT_OBJECT_SHOW = 0x8002
EVENT_OBJECT_HIDE = 0x8003
WINEVENT_OUTOFCONTEXT = 0x0000
OBJID_WINDOW = 0
WS_CAPTION = 0x00C00000

WINEVENTPROC = ctypes.WINFUNCTYPE(
    None, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p,
    ctypes.c_long, ctypes.c_long, ctypes.c_uint, ctypes.c_uint)

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16),
                ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32),
                ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32),
                ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]


def _save_bmp(hwnd, width, height, path):
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
    old = gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)
    header = BITMAPINFOHEADER()
    header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    header.biWidth = width
    header.biHeight = -height
    header.biPlanes = 1
    header.biBitCount = 32
    header.biCompression = 0
    size = width * height * 4
    buf = ctypes.create_string_buffer(size)
    gdi32.GetDIBits(mem, bmp, 0, height, buf, ctypes.byref(header), 0)
    with open(path, "wb") as fh:
        fh.write(b"BM" + (54 + size).to_bytes(4, "little") + b"\0" * 4)
        fh.write((54).to_bytes(4, "little"))
        fh.write((40).to_bytes(4, "little"))
        fh.write(width.to_bytes(4, "little", signed=True))
        fh.write(height.to_bytes(4, "little", signed=True))
        fh.write((1).to_bytes(2, "little") + (32).to_bytes(2, "little"))
        fh.write((0).to_bytes(4, "little") + size.to_bytes(4, "little"))
        fh.write(b"\0" * 16)
        fh.write(buf.raw)
    gdi32.SelectObject(mem, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)


class WindowTrace:
    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.pid = os.getpid()
        self.index = 0
        self._hook = None
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._poll_stop = threading.Event()
        self._poll_seen = set()
        threading.Thread(target=self._poll, daemon=True).start()

    def _poll(self):
        """Belt and braces: 0.2 ms polling for a captioned tiny window."""
        import time as _time
        while not getattr(self, "_poll_stop", None).is_set():
            try:
                for hwnd, width, height, style in self._windows():
                    if 0 < width < 400 and 0 < height < 300 and (style & WS_CAPTION):
                        if hwnd in self._poll_seen:
                            continue
                        self._poll_seen.add(hwnd)
                        path = os.path.join(self.outdir,
                                            f"poll-{len(self._poll_seen):03d}.bmp")
                        try:
                            _save_bmp(hwnd, width, height, path)
                        except Exception:
                            path = ""
                        with open(os.path.join(self.outdir, "poll.jsonl"),
                                  "a", encoding="utf-8") as fh:
                            fh.write(json.dumps({"hwnd": hwnd, "w": width,
                                                 "h": height,
                                                 "style": hex(style),
                                                 "image": path}) + chr(10))
            except Exception:
                pass
            _time.sleep(0.0002)

    def _run(self):
        proc = WINEVENTPROC(self._callback)
        self._proc = proc
        self._hook = user32.SetWinEventHook(
            EVENT_OBJECT_CREATE, EVENT_OBJECT_HIDE, None, proc, 0, 0,
            WINEVENT_OUTOFCONTEXT)
        msg = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _callback(self, hook, event, hwnd, obj, child, thread, when):
        if not hwnd:
            return
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        entry_pid = pid.value
        rect = ctypes.create_string_buffer(16)
        user32.GetWindowRect(hwnd, rect)
        left, top, right, bottom = ctypes.c_int.from_buffer(rect, 0).value, ctypes.c_int.from_buffer(rect, 4).value, ctypes.c_int.from_buffer(rect, 8).value, ctypes.c_int.from_buffer(rect, 12).value
        width, height = right - left, bottom - top
        style = user32.GetWindowLongW(hwnd, -16)
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        cls = buf.value
        buf2 = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf2, 256)
        parent = user32.GetParent(hwnd)
        entry = {"event": int(event), "hwnd": int(hwnd), "class": cls,
                 "pid": entry_pid, "obj": int(obj), "child": int(child),
                 "parent": int(parent or 0),
                 "title": buf2.value, "w": width, "h": height,
                 "style": hex(style & 0xFFFFFFFF)}
        # Record our own windows plus every small foreign window: a crash
        # reporter or shell dialog also carries our exe icon and a native frame.
        if pid.value != self.pid and not (0 < width < 600 and 0 < height < 500):
            return
        if event in (EVENT_OBJECT_CREATE, EVENT_OBJECT_SHOW) and 0 < width < 600 and 0 < height < 500:
            path = os.path.join(self.outdir, f"tiny-{self.index:03d}.bmp")
            try:
                _save_bmp(hwnd, width, height, path)
                entry["image"] = path
                self.index += 1
            except Exception as exc:  # noqa: BLE001
                entry["error"] = repr(exc)
        with open(os.path.join(self.outdir, "events.jsonl"), "a",
                  encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def start_window_trace(outdir):
    trace = WindowTrace(outdir)
    trace.start()
    return trace
