"""Process memory accounting and the watchdog ladder (no Qt imports).

The console is a long-running observation tool, so it has to notice its own
footprint before Windows does.  Three levels are defined: warn (slow down),
shed (stop collecting and trim buffers), exit (write diagnostics and leave).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

WARN_MB = 1536
SHED_MB = 2560
EXIT_MB = 3072

LEVELS = ("ok", "warn", "shed", "exit")


class _Counters(ctypes.Structure):
    _fields_ = [
        ("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


_kernel32 = None
_get_memory = None


def _load() -> None:
    global _kernel32, _get_memory
    if _kernel32 is not None or os.name != "nt":
        return
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.GetCurrentProcess.restype = wt.HANDLE
    _kernel32.GetProcessHandleCount.argtypes = [wt.HANDLE,
                                                ctypes.POINTER(wt.DWORD)]
    _kernel32.GetProcessHandleCount.restype = wt.BOOL
    fn = getattr(_kernel32, "K32GetProcessMemoryInfo", None)
    if fn is not None:
        fn.argtypes = [wt.HANDLE, ctypes.POINTER(_Counters), wt.DWORD]
        fn.restype = wt.BOOL
        _get_memory = fn


@dataclass(frozen=True)
class MemorySample:
    working_set_mb: float
    private_mb: float
    pagefile_mb: float
    handles: int

    @property
    def level(self) -> str:
        return level_for(self.private_mb)

    def as_dict(self) -> dict[str, float]:
        return {
            "working_set_mb": self.working_set_mb,
            "private_mb": self.private_mb,
            "pagefile_mb": self.pagefile_mb,
            "handles": self.handles,
        }


def level_for(private_mb: float) -> str:
    if private_mb >= EXIT_MB:
        return "exit"
    if private_mb >= SHED_MB:
        return "shed"
    if private_mb >= WARN_MB:
        return "warn"
    return "ok"


def sample() -> MemorySample | None:
    """Current process footprint, or None where it cannot be measured."""
    _load()
    if _get_memory is None or _kernel32 is None:
        return None
    counters = _Counters()
    counters.cb = ctypes.sizeof(counters)
    ok = _get_memory(_kernel32.GetCurrentProcess(),
                     ctypes.byref(counters), counters.cb)
    if not ok:
        return None
    handles = wt.DWORD()
    if not _kernel32.GetProcessHandleCount(_kernel32.GetCurrentProcess(),
                                          ctypes.byref(handles)):
        handles.value = 0
    return MemorySample(
        working_set_mb=round(counters.WorkingSetSize / 1048576, 1),
        private_mb=round(counters.PrivateUsage / 1048576, 1),
        pagefile_mb=round(counters.PagefileUsage / 1048576, 1),
        handles=int(handles.value),
    )


def write_diagnostics(folder: Path, payload: dict) -> Path:
    """Leave a machine-readable record next to the run logs."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = folder / f"memory-diagnostics-{stamp}.json"
    payload = dict(payload)
    payload.setdefault("at", time.strftime("%Y-%m-%dT%H:%M:%S"))
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


class Watchdog:
    """Turns successive samples into at most one action per level step."""

    def __init__(self, warn_mb: float = WARN_MB, shed_mb: float = SHED_MB,
                 exit_mb: float = EXIT_MB):
        self.warn_mb = warn_mb
        self.shed_mb = shed_mb
        self.exit_mb = exit_mb
        self.level = "ok"
        self.peak_mb = 0.0

    def level_for(self, private_mb: float) -> str:
        if private_mb >= self.exit_mb:
            return "exit"
        if private_mb >= self.shed_mb:
            return "shed"
        if private_mb >= self.warn_mb:
            return "warn"
        return "ok"

    def update(self, value: MemorySample | None) -> str | None:
        """Return the new level when it rose, else None."""
        if value is None:
            return None
        self.peak_mb = max(self.peak_mb, value.private_mb)
        level = self.level_for(value.private_mb)
        if LEVELS.index(level) > LEVELS.index(self.level):
            self.level = level
            return level
        return None
