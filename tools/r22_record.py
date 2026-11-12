
"""30 fps full-screen recorder for flash/popup hunting.

StretchBlt is software-rendered and slow on this host (about 9 fps), so the
capture stays at native resolution with BitBlt and the downscale happens in
Pillow, which keeps the loop well above 30 fps.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys
import time
from pathlib import Path

from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
BI_RGB = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class Screen:
    def __init__(self) -> None:
        self.w = user32.GetSystemMetrics(0)
        self.h = user32.GetSystemMetrics(1)
        self.screen = user32.GetDC(None)
        self.mem = gdi32.CreateCompatibleDC(self.screen)
        self.bmp = gdi32.CreateCompatibleBitmap(self.screen, self.w, self.h)
        gdi32.SelectObject(self.mem, self.bmp)
        self.info = BITMAPINFO()
        self.info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self.info.bmiHeader.biWidth = self.w
        self.info.bmiHeader.biHeight = -self.h
        self.info.bmiHeader.biPlanes = 1
        self.info.bmiHeader.biBitCount = 32
        self.info.bmiHeader.biCompression = BI_RGB
        self.buf = ctypes.create_string_buffer(self.w * self.h * 4)

    def grab(self) -> Image.Image:
        gdi32.BitBlt(self.mem, 0, 0, self.w, self.h, self.screen, 0, 0, SRCCOPY)
        gdi32.GetDIBits(self.mem, self.bmp, 0, self.h, self.buf,
                        ctypes.byref(self.info), DIB_RGB_COLORS)
        return Image.frombuffer("RGB", (self.w, self.h), self.buf,
                                "raw", "BGRX", 0, 1)

    def close(self) -> None:
        gdi32.DeleteObject(self.bmp)
        gdi32.DeleteDC(self.mem)
        user32.ReleaseDC(None, self.screen)


def main() -> int:
    out = Path(sys.argv[1])
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    fps = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    dw = int(sys.argv[4]) if len(sys.argv) > 4 else 1280
    dh = int(sys.argv[5]) if len(sys.argv) > 5 else 720
    out.mkdir(parents=True, exist_ok=True)
    cap = Screen()
    interval = 1.0 / fps
    started = time.perf_counter()
    n = 0
    late = 0
    while time.perf_counter() - started < seconds:
        img = cap.grab().resize((dw, dh), Image.BILINEAR)
        img.save(out / f"f{n:04d}.jpg", quality=62)
        n += 1
        pause = (started + n * interval) - time.perf_counter()
        if pause > 0:
            time.sleep(pause)
        else:
            late += 1
    elapsed = time.perf_counter() - started
    cap.close()
    summary = (f"FRAMES={n} FPS={n/elapsed:.1f} LATE={late} "
               f"SRC={cap.w}x{cap.h} OUT={dw}x{dh}\n")
    (out / "summary.txt").write_text(summary, encoding="utf-8")
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
