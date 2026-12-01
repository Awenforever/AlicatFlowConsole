"""Win32 BitBlt high-speed region capture (no comtypes/dxcam)."""
from __future__ import annotations

import ctypes
import json
import os
import threading
import time

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0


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


def start_scan_capture(outdir: str, seconds: float = 2.5,
                       region=(850, 380, 600, 450)) -> None:
    os.makedirs(outdir, exist_ok=True)
    meta = open(os.path.join(outdir, "frames.jsonl"), "w", encoding="utf-8")

    def run() -> None:
        import traceback
        meta.write(json.dumps({"stage": "thread-start"}) + chr(10)); meta.flush()
        try:
            _run()
        except Exception:
            meta.write(json.dumps({"stage": "crash", "error": traceback.format_exc()}) + chr(10)); meta.flush()
            meta.close()

    def _run() -> None:
        x, y, w, h = region
        meta.write(json.dumps({"stage": "getdc"}) + chr(10)); meta.flush()
        screen_dc = user32.GetDC(0)
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        bmp = gdi32.CreateCompatibleBitmap(screen_dc, w, h)
        gdi32.SelectObject(mem_dc, bmp)
        header = BITMAPINFOHEADER()
        header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        header.biWidth = w
        header.biHeight = -h
        header.biPlanes = 1
        header.biBitCount = 32
        header.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        meta.write(json.dumps({"stage": "bitmap"}) + chr(10)); meta.flush()
        end = time.monotonic() + seconds
        n = 0
        saved = 0
        try:
            meta.write(json.dumps({"stage": "loop"}) + chr(10)); meta.flush()
            while time.monotonic() < end:
                t0 = time.monotonic()
                gdi32.BitBlt(mem_dc, 0, 0, w, h, screen_dc, x, y, SRCCOPY)
                gdi32.GetDIBits(mem_dc, bmp, 0, h, buf,
                                ctypes.byref(header), DIB_RGB_COLORS)
                n += 1
                saved += 1
                name = f"f-{saved:05d}.raw"
                try:
                    with open(os.path.join(outdir, name), "wb") as fh:
                        fh.write(buf.raw[:w * h * 4])
                except OSError:
                    break
                meta.write(json.dumps({"n": n, "saved": saved,
                                       "w": w, "h": h,
                                       "t": round(t0, 6),
                                       "ms": round((time.monotonic() - t0) * 1000, 2),
                                       "file": name}) + chr(10))
        finally:
            meta.close()
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(0, screen_dc)

    threading.Thread(target=run, daemon=True).start()


def default_outdir() -> str:
    try:
        from .config import app_data_dir

        return str(app_data_dir() / "logs" / "scan-frames-fast")
    except Exception:
        return ""
