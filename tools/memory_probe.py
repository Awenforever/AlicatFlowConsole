"""Soak probe: measure memory growth of the real app under live polling.

Writes artifacts/memprobe-<stamp>.csv every 10 s and tracemalloc dumps every
10 min.  Demo mode drives four fake Alicat devices at the configured poll
interval (200 ms), exactly like a live bench run.
"""
from __future__ import annotations

import ctypes
import csv
import ctypes.wintypes as wt
import gc
import os
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime-memprobe"))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from alicat_console.config import load_config  # noqa: E402
from alicat_console.ui.fonts import install_chinese_font  # noqa: E402
from alicat_console.ui.main_window import MainWindow  # noqa: E402

MINUTES = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
OUT = ROOT / "artifacts"
OUT.mkdir(exist_ok=True)
STAMP = time.strftime("%Y%m%d-%H%M%S")


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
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


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_psapi = ctypes.WinDLL("psapi", use_last_error=True)
_k32.GetCurrentProcess.restype = wt.HANDLE
_k32.GetProcessHandleCount.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
_user32.GetGuiResources.argtypes = [wt.HANDLE, wt.DWORD]
_user32.GetGuiResources.restype = wt.DWORD
_k32.K32GetProcessMemoryInfo.argtypes = [
    wt.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX), wt.DWORD,
]
_k32.K32GetProcessMemoryInfo.restype = wt.BOOL


def memory() -> tuple[int, int, int]:
    counters = PROCESS_MEMORY_COUNTERS_EX()
    counters.cb = ctypes.sizeof(counters)
    ok = _k32.K32GetProcessMemoryInfo(
        _k32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "GetProcessMemoryInfo failed")
    return (counters.WorkingSetSize, counters.PrivateUsage,
            counters.PagefileUsage)


def gui_objects() -> tuple[int, int]:
    handle = _k32.GetCurrentProcess()
    return (_user32.GetGuiResources(handle, 0),
            _user32.GetGuiResources(handle, 1))


def handles() -> int:
    return len(os.listdir("/proc/self/fd")) if os.name != "nt" else _handle_count()


def _handle_count() -> int:
    count = wt.DWORD()
    _k32.GetProcessHandleCount(_k32.GetCurrentProcess(), ctypes.byref(count))
    return count.value


WATCHED = (
    "QImage", "QPixmap", "QPainter", "QPen", "QBrush", "QFont", "QWidget",
    "QChart", "QLineSeries", "QValueAxis", "QGraphicsDropShadowEffect",
    "QGraphicsEffect", "QLabel", "QWidgetItem", "QBoxLayout",
    "QTextDocument", "QTextLayout", "QTextBlock", "QPaintDevice",
)


def object_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    gc.collect()
    for obj in gc.get_objects():
        name = type(obj).__name__
        if name in WATCHED:
            counts[name] = counts.get(name, 0) + 1
    counts["widgets"] = len(QApplication.allWidgets())
    return counts


def main() -> int:
    app = QApplication([])
    install_chinese_font()
    cfg = load_config()
    cfg.ui_view_mode = "list"          # charts visible: the monitor curve
    win = MainWindow(cfg, demo=True,
                     excel_path=str(ROOT / "data" / "实验工况表.xlsx"))
    win.show()
    app.processEvents()

    csv_path = OUT / f"memprobe-{STAMP}.csv"
    trace_path = OUT / f"memprobe-trace-{STAMP}.txt"
    columns = ["t_s", "clock", "working_set_mb", "private_mb", "pagefile_mb",
               "handles", "gdi", "user", "trend_points", "chart_points",
               "log_rows", "widgets", "snapshots"]
    stream = csv_path.open("w", newline="", encoding="utf-8")
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    tracemalloc.start(25)
    trace = trace_path.open("w", encoding="utf-8")

    state = {"start": time.monotonic(), "tick": 0, "snap": None,
             "applied": False, "rows": 0, "last_trace": 0.0}
    t0 = state["start"]

    def sample() -> None:
        state["tick"] += 1
        ws, private, pagefile = memory()
        gdi, user = gui_objects()
        trend_points = sum(len(h) for h in win._trend_history.values())
        chart_points = sum(
            len(card.trend.points)
            for card in win.card_board.cards.values()
            if getattr(card, "trend", None) is not None
        )
        row = {
            "t_s": int(time.monotonic() - t0),
            "clock": time.strftime("%H:%M:%S"),
            "working_set_mb": round(ws / 1048576, 1),
            "private_mb": round(private / 1048576, 1),
            "pagefile_mb": round(pagefile / 1048576, 1),
            "handles": _handle_count(),
            "gdi": gdi,
            "user": user,
            "trend_points": trend_points,
            "chart_points": chart_points,
            "log_rows": len(getattr(win.log_panel, "entries", [])),
            "widgets": len(QApplication.allWidgets()),
            "snapshots": len(win._last_snapshots),
        }
        if state["tick"] % 10 == 0:
            writer.writerow(row)
            stream.flush()
            state["rows"] += 1
            print("ROW", row, flush=True)
        # tracemalloc top-20 every 10 minutes
        now = time.monotonic()
        if now - state["last_trace"] >= 600:
            state["last_trace"] = now
            snap = tracemalloc.take_snapshot()
            trace.write(f"\n=== t={int(now - t0)}s "
                        f"ws={row['working_set_mb']}MB ===\n")
            if state["snap"] is not None:
                trace.write("--- growth since previous snapshot ---\n")
                for stat in snap.compare_to(state["snap"], "traceback")[:20]:
                    trace.write(f"{stat}\n")
                    for line in stat.traceback.format()[-4:]:
                        trace.write(f"    {line}\n")
            trace.write("--- biggest allocations now ---\n")
            for stat in snap.statistics("traceback")[:20]:
                trace.write(f"{stat}\n")
                for line in stat.traceback.format()[-4:]:
                    trace.write(f"    {line}\n")
            trace.flush()
            state["snap"] = snap
            counts = object_counts()
            trace.write(f"--- qt objects t={int(now-t0)}s {counts} ---\n")
            trace.flush()

    def maybe_apply() -> None:
        if state["applied"]:
            return
        if win.connected and win.conditions and win.state not in (
                "connecting", "scanning"):
            state["applied"] = True
            win.next_condition()

    def finish() -> None:
        ws, private, pagefile = memory()
        summary = {
            "csv": str(csv_path), "trace": str(trace_path),
            "rows": state["rows"], "minutes": round((time.monotonic() - t0) / 60, 1),
            "working_set_mb": round(ws / 1048576, 1),
            "private_mb": round(private / 1048576, 1),
            "trend_points": sum(len(h) for h in win._trend_history.values()),
            "log_rows": len(getattr(win.log_panel, "entries", [])),
        }
        print("SUMMARY", summary, flush=True)
        stream.close()
        trace.close()
        win.stop_worker()
        win.session.close()
        app.quit()
        # Qt can keep the offscreen event loop alive after quit(); the CSV and
        # trace are already flushed, so leave promptly and leak nothing.
        sys.stdout.flush()
        os._exit(0)

    QTimer.singleShot(1500, lambda: _apply_loop(maybe_apply))
    if os.environ.get("ALICAT_MEMPROBE_CHURN"):
        # Interactive workload: the quiet polling path was proven clean, so
        # exercise the paths a real operator hits all day.
        def _apply() -> None:
            if win.state not in ("connecting", "scanning", "applying"):
                win.next_condition()

        def _flip() -> None:
            mode = "grid" if win.cfg.ui_view_mode == "list" else "list"
            win._set_view_mode(mode)

        def _settings() -> None:
            from alicat_console.ui.dialogs import SettingsDialog
            dialog = SettingsDialog(win.cfg, win._available_columns, win,
                                    stats_provider=win._memory_summary)
            dialog.reset_buffers_requested.connect(win._reset_buffers)
            dialog.show()
            QTimer.singleShot(1500, dialog.close)
            QTimer.singleShot(1600, dialog.deleteLater)

        for delay, slot, period in ((5000, _apply, 30000),
                                    (12000, _flip, 45000),
                                    (20000, _settings, 90000)):
            timer = QTimer()
            timer.timeout.connect(slot)
            timer.start(period)
            QTimer.singleShot(delay, slot)
    if os.environ.get("ALICAT_MEMPROBE_PAINT"):
        # Offscreen windows barely repaint on their own; this exercises the
        # same painter paths a visible window would run.
        painter = QTimer()
        painter.timeout.connect(win.repaint)
        painter.start(500)
    timer = QTimer()
    timer.timeout.connect(sample)
    timer.start(1000)
    stopper = QTimer()
    stopper.setSingleShot(True)
    stopper.timeout.connect(finish)
    stopper.start(int(MINUTES * 60 * 1000))
    return app.exec()


def _apply_loop(callback, tries: int = 120) -> None:
    callback()
    if tries > 0:
        QTimer.singleShot(500, lambda: _apply_loop(callback, tries - 1))


if __name__ == "__main__":
    raise SystemExit(main())
