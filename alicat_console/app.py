"""Application entry point and headless self-test."""
from __future__ import annotations

import argparse
import json
import logging

logger = logging.getLogger("alicat_console.app")
import faulthandler
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from .config import (APP_TITLE, ConfigError, app_data_dir, config_path,
                     load_config)
from .engine import Engine
from .ui.theme import TOOLTIP_QSS
from .excel_loader import load_workbook_data
from .models import Condition
from .simulator import SimulatorBus


APP_STYLE = """
QTableView::item:selected, QTableWidget::item:selected,
QTableView::item:selected:active, QTableWidget::item:selected:active,
QTableView::item:selected:!active, QTableWidget::item:selected:!active {
 background: transparent; color: #101828; }

    QMainWindow, QWidget { background: #f5f7fa; color: #101828; }
    QToolBar { background: #ffffff; border-bottom: 1px solid #e4e7ec; spacing: 6px; padding: 4px; }
    QToolButton { padding: 5px 9px; border-radius: 5px; }
    QToolButton:hover { background: #eef2f6; }
    QTableWidget {
        background: #ffffff; alternate-background-color: #f8fafc;
        border: 1px solid #e4e7ec; border-radius: 6px;
        selection-background-color: #d1e9ff; selection-color: #101828;
        gridline-color: #eaecf0;
    }
    QHeaderView::section {
        background: #f2f4f7; color: #475467; padding: 5px;
        border: none; border-bottom: 1px solid #e4e7ec;
    }
    QTextEdit#logView {
        background: rgba(255,255,255,0.62); color: #344054; border-radius: 12px;
        font-family: "SF Mono", "Cascadia Mono", Consolas, monospace; font-size: 10.5px;
    }
    QPushButton {
        background: #ffffff; border: 1px solid #d0d5dd; border-radius: 6px;
        padding: 6px 12px;
    }
    QPushButton:hover { background: #f2f4f7; }
    QPushButton:disabled { color: #98a2b3; background: #f9fafb; }
    QLabel { background: transparent; }
""" + TOOLTIP_QSS


def _setup_logging() -> Path:
    log_dir = app_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "app.log"
    from logging.handlers import RotatingFileHandler

    handlers: list[logging.Handler] = [
        RotatingFileHandler(path, maxBytes=20 * 1024 * 1024, backupCount=5,
                            encoding="utf-8-sig")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )
    return path


def _synthetic_condition(cfg) -> Condition:
    targets = {}
    for d in cfg.devices:
        if not d.enabled:
            continue
        targets[d.id] = min(100.0, d.full_scale, d.max_setpoint)
    return Condition(
        index=0, condition_id="SELFTEST", sheet="selftest",
        pressure_kpa=101.325, mixture="self-test", sequence="1",
        source_row=1, block_index=1, raw=dict(targets), targets=targets,
    )


def self_test(config_file: str | None, excel_path: str | None,
              output: str | None = None) -> int:
    _setup_logging()
    cfg = load_config(config_file)
    result: dict = {
        "app": "AlicatFlowConsole",
        "time": datetime.now().isoformat(timespec="seconds"),
        "config": str(config_file or config_path()),
        "excel": excel_path or cfg.excel.path,
    }
    try:
        if result["excel"] and Path(result["excel"]).exists():
            data = load_workbook_data(cfg.excel, result["excel"], cfg.devices)
            result["excel_conditions"] = len(data.conditions)
            result["excel_sheets"] = len(data.sheets)
            result["excel_errors"] = sum(1 for c in data.conditions if c.errors)
        else:
            result["excel_conditions"] = 0
            result["excel_note"] = "no Excel supplied; using synthetic condition"

        bus = SimulatorBus(cfg.devices, latency_s=0.0)
        engine = Engine(cfg, bus)
        conn = engine.connect()
        result["connect"] = conn.message
        result["online"] = sum(1 for s in engine.snapshot_list() if s.online)
        if not conn.connected or result["online"] != sum(1 for d in cfg.devices if d.enabled):
            result["ok"] = False
            result["error"] = "simulator did not connect all devices"
        else:
            cond = _synthetic_condition(cfg)
            applied = engine.apply_condition(cond)
            result["apply_ok"] = applied.success
            result["apply_message"] = applied.message
            result["apply_skew_ms"] = applied.skew_ms
            result["setpoints"] = [
                {"device": e.device_id, "target": e.target, "readback": e.readback}
                for e in applied.entries
            ]
            shut = engine.shut_all()
            result["shut_ok"] = shut.success
            result["shut_message"] = shut.message
            result["ok"] = bool(applied.success and shut.success)
    except Exception as exc:
        logging.exception("self-test failed")
        result["ok"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"

    out = Path(output) if output else (app_data_dir() / "logs" / "selftest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


def probe_hardware(config_file: str | None = None, output: str | None = None,
                   samples: int = 10, interval_ms: int = 250) -> int:
    """Read-only probe of the REAL bus: connect, poll, report, never write.

    The GUI needs a desktop session; a bench engineer over SSH does not have
    one.  This mode exercises the same Engine/AlicatBus code the window uses,
    with ``read_only=True`` so the transport refuses every write command, and
    writes a JSON report with per-device latency, frames and errors.
    """
    import time
    from datetime import datetime

    from .bus import AlicatBus
    from .config import config_path
    from .engine import Engine

    _setup_logging()
    cfg = load_config(config_file)
    log_lines: list[str] = []
    bus = AlicatBus(cfg, read_only=True)
    engine = Engine(cfg, bus,
                    log_cb=lambda level, message: log_lines.append(
                        f"{level} {message}"))
    started = time.monotonic()
    result: dict = {
        "app": "AlicatFlowConsole",
        "mode": "probe-hardware",
        "read_only": True,
        "time": datetime.now().isoformat(timespec="seconds"),
        "config": str(config_file or config_path()),
        "samples_requested": samples,
        "interval_ms": interval_ms,
    }
    try:
        connect_started = time.monotonic()
        conn = engine.connect()
        result["connect_ms"] = round((time.monotonic() - connect_started) * 1000.0, 1)
        result["connect_ok"] = bool(conn.connected)
        result["connect_message"] = conn.message
        result["port_names"] = dict(getattr(bus, "port_names", {}))
        result["port_errors"] = dict(getattr(bus, "port_errors", {}))

        stats: dict[str, dict] = {
            d.id: {"device": d.id, "label": d.label, "unit_id": d.unit_id,
                   "port_id": d.port_id, "online": 0, "error": 0,
                   "latencies": [], "frames": [], "last": None}
            for d in cfg.devices if d.enabled
        }
        round_ms: list[float] = []
        for index in range(max(1, samples)):
            round_started = time.monotonic()
            for snap in engine.poll_all():
                row = stats.get(snap.device_id)
                if row is None:
                    continue
                if snap.online:
                    row["online"] += 1
                    if snap.latency_ms is not None:
                        row["latencies"].append(float(snap.latency_ms))
                    if snap.raw:
                        row["frames"].append(snap.raw)
                    row["last"] = {
                        "gas": snap.gas, "setpoint": snap.setpoint,
                        "mass_flow": snap.mass_flow,
                        "volumetric_flow": snap.volumetric_flow,
                        "pressure": snap.pressure,
                        "temperature": snap.temperature,
                        "total": snap.total,
                        "gauge_zero": snap.gauge_zero,
                        "unit_label": snap.unit_label,
                        "status": list(snap.status),
                    }
                else:
                    row["error"] += 1
                    if snap.error:
                        row["last_error"] = snap.error
            round_ms.append((time.monotonic() - round_started) * 1000.0)
            if index + 1 < samples:
                time.sleep(max(0.0, interval_ms / 1000.0))

        devices_out = []
        all_online = True
        for row in stats.values():
            lat = sorted(row["latencies"])
            p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else None
            online_all = row["online"] >= max(1, samples)
            all_online = all_online and online_all
            distinct = []
            for frame in row["frames"]:
                if frame not in distinct:
                    distinct.append(frame)
            devices_out.append({
                "device": row["device"],
                "label": row["label"],
                "unit_id": row["unit_id"],
                "port_id": row["port_id"],
                "online_samples": row["online"],
                "error_samples": row["error"],
                "all_online": online_all,
                "latency_ms_min": round(min(lat), 1) if lat else None,
                "latency_ms_avg": round(sum(lat) / len(lat), 1) if lat else None,
                "latency_ms_max": round(max(lat), 1) if lat else None,
                "latency_ms_p95": round(p95, 1) if p95 is not None else None,
                "distinct_frames": len(distinct),
                "sample_frames": distinct[:3],
                "last": row["last"],
                "last_error": row.get("last_error", ""),
            })
        for entry in devices_out:
            snap = engine.snapshots.get(entry["device"])
            entry["data_table_keys"] = sorted(
                getattr(snap, "data_table", {}) or {})
            entry["unit_label_snapshot"] = getattr(snap, "unit_label", "")
            dt = getattr(snap, "data_table", {}) or {}
            entry["mass_unit"] = (dt.get("mass flow") or dt.get("mass") or {}).get(
                "unit", "")
            entry["pressure_unit"] = (dt.get("pressure") or dt.get("abs press")
                                      or {}).get("unit", "")
            entry["data_table"] = {
                name: {"unit": value.get("unit", ""),
                       "min": value.get("min", ""),
                       "max": value.get("max", "")}
                for name, value in dt.items()
            }
            entry["table_rows_count"] = len(getattr(snap, "table_rows", []) or [])
            entry["table_rows_head"] = list(
                getattr(snap, "table_rows", []) or [])[:8]
        if round_ms:
            ordered = sorted(round_ms)
            steady = ordered[1:] if len(ordered) > 1 else ordered
            result["round_ms_avg"] = round(sum(steady) / len(steady), 1)
            result["round_ms_max"] = round(ordered[-1], 1)
            result["rounds_per_second"] = round(1000.0 / (sum(steady) / len(steady)),
                                               2) if steady else None
        result["devices"] = devices_out
        result["connection_warnings"] = list(
            getattr(engine, "connection_warnings", []) or [])
        result["online_devices"] = sum(1 for d in devices_out if d["all_online"])
        result["enabled_devices"] = len(devices_out)
        result["duration_s"] = round(time.monotonic() - started, 2)
        result["ok"] = bool(conn.connected and all_online)
        if not result["ok"]:
            result["error"] = "not every enabled device answered in every sample"
    except Exception as exc:
        logging.exception("hardware probe failed")
        result["ok"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            bus.disconnect()
        except Exception:
            pass

    result["log"] = log_lines[-60:]
    out = Path(output) if output else (app_data_dir() / "logs" / "hardware-probe.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1

def port_report_mode(config_file, as_json: bool = False) -> int:
    """Answer "is the port there, is it held, is it the right device"."""
    import json as _json

    from .portinfo import render, report

    cfg = load_config(config_file)
    payload = report(cfg.ports)
    if as_json:
        print(_json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(payload))
    return 0



def link_check_live(config_file, output=None) -> int:
    """Self test through the transports this process just opened."""
    import json

    from .bus import AlicatBus
    from .config import load_config
    from .linkcheck import link_check

    cfg = load_config(config_file)
    bus = AlicatBus(cfg, read_only=True)
    payload = {}
    try:
        bus.connect()
        payload = link_check(cfg, live=bus.transports)
    except Exception as exc:
        payload = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "ports": []}
    finally:
        try:
            bus.disconnect()
        except Exception:
            pass
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(text, encoding="utf-8")
    print(text)
    return 0 if payload.get("ok") else 1


def hover_verify_mode(config_file, out_dir) -> int:
    """Hover every hint with a real mouse event and photograph the screen."""
    import json
    import os as _os

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget

    from .config import load_config
    from .ui.fonts import install_chinese_font
    from .ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    install_chinese_font()
    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=False)
    window.show()
    window.showMaximized()
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    state = {"i": 0, "targets": [], "done": False}

    def flush() -> None:
        (target_dir / "index.json").write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")

    def collect() -> None:
        for child in window.findChildren(QWidget):
            text = child.toolTip()
            if text and child.isVisible() and child.width() > 6:
                state["targets"].append((child, text))
        QTimer.singleShot(200, next_one)

    def next_one() -> None:
        if state["i"] >= len(state["targets"]):
            state["done"] = True
            flush()
            app.quit()
            return
        child, text = state["targets"][state["i"]]
        QCursor.setPos(2, 2)
        QTest.qWait(120)
        QTest.mouseMove(child, child.rect().center())
        QTimer.singleShot(1400, capture)

    def capture() -> None:
        child, text = state["targets"][state["i"]]
        state["i"] += 1
        controller = getattr(app, "_flat_tooltip_controller", None)
        popup = getattr(controller, "popup", None)
        visible = bool(popup is not None and popup.isVisible())
        geom = None
        if visible:
            point = popup.mapToGlobal(popup.rect().topLeft())
            geom = [point.x(), point.y(), popup.width(), popup.height()]
        tips = [type(w).__name__ for w in QApplication.topLevelWidgets()
                if "Tip" in type(w).__name__ and w.isVisible()]
        screen = app.primaryScreen()
        path = target_dir / f"{state["i"]:02d}.png"
        if screen is not None:
            screen.grabWindow(0).save(str(path), "PNG")
        entries.append({"index": state["i"], "widget": type(child).__name__,
                        "text": text, "popup_visible": visible,
                        "popup_geom": geom, "native_tips": tips,
                        "file": path.name})
        flush()
        QTimer.singleShot(120, next_one)

    QTimer.singleShot(4000, collect)
    QTimer.singleShot(240000, app.quit)
    app.exec()
    _os._exit(0)


def screenshot_mode(config_file, path, delay_ms, demo=False, size=None):
    """Render the real window in-process and save it."""
    import os as _os

    _os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .config import load_config
    from .ui.fonts import install_chinese_font
    from .ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    install_chinese_font()
    app.setStyleSheet(APP_STYLE)
    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=demo)
    if size:
        window.showNormal()
        window.resize(*size)
    else:
        window.show()
        window.showMaximized()
    state = {"code": 1}

    def grab():
        pixmap = window.grab()
        state["code"] = 0 if pixmap.save(path, "PNG") else 1
        app.quit()

    QTimer.singleShot(max(500, delay_ms), grab)
    app.exec()
    return int(state["code"])


def gas_catalogue_mode(output: str | None = None) -> int:
    """Read-only: report which gas table the console would use."""
    import json

    from .gases import gas_catalogue_source, gas_entries

    rows = gas_entries()
    payload = {
        "app": "AlicatFlowConsole",
        "mode": "gas-catalogue",
        "source": gas_catalogue_source(),
        "count": len(rows),
        "first": [row["short"] for row in rows[:6]],
        "last": [row["short"] for row in rows[-3:]],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(text, encoding="utf-8")
    print(text)
    return 0

def link_check_mode(config_file: str | None = None,
                    output: str | None = None) -> int:
    """Answer "why is nothing answering" with bytes, not guesses."""
    import json

    from .config import config_path
    from .linkcheck import link_check

    _setup_logging()
    cfg = load_config(config_file)
    payload = link_check(cfg)
    payload["config"] = str(config_file or config_path())
    out = Path(output) if output else (app_data_dir() / "logs" / "link-check.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload.get("ok") else 1


CRASH_LOG_NAME = "crash.log"


def _logical_desktop_width() -> float:
    try:
        import ctypes

        user32 = ctypes.windll.user32
        width = float(user32.GetSystemMetrics(0))
        dpi = 96.0
        try:
            dpi = float(user32.GetDpiForSystem())
        except Exception:
            pass
        return width * 96.0 / max(96.0, dpi)
    except Exception:
        return 1920.0


def resolve_ui_scale(cfg) -> float:
    mode = str(getattr(cfg, "ui_scale_mode", "auto") or "auto")
    if mode == "manual":
        value = float(getattr(cfg, "ui_scale", 1.0) or 1.0)
    else:
        value = _logical_desktop_width() / 1920.0
    # Only ratios the rasteriser lands on cleanly: 1.33 blurred text and
    # hairlines.  Auto may pick 1.25 or 1.5; the edges stay reachable.
    allowed = (0.9, 1.0, 1.25, 1.5, 1.6)
    return min(allowed, key=lambda step: abs(step - value))


def _apply_configured_scale(config_path) -> None:
    """Set QT_SCALE_FACTOR before the QApplication is built.

    The whole UI is laid out in logical pixels, so a 3840 px desktop at 100 %
    scaling shows 12 px text on a huge canvas.  Auto follows the logical
    desktop width; manual is the operator's own multiplier.
    """
    try:
        cfg = load_config(config_path)
    except Exception:
        return
    scale = resolve_ui_scale(cfg)
    if abs(scale - 1.0) >= 0.01:
        os.environ["QT_SCALE_FACTOR"] = f"{scale:.2f}"
HEARTBEAT_NAME = "heartbeat"
HEARTBEAT_MS = 200


def _install_crash_handlers() -> None:
    """Leave a file behind when the process dies.

    A windowed build has no console, so a native crash used to vanish without
    a trace.  faulthandler writes the Python stack for hard faults; the
    excepthook covers ordinary uncaught exceptions.
    """
    from .config import app_data_dir

    try:
        path = app_data_dir() / CRASH_LOG_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "a", encoding="utf-8", buffering=1)
        faulthandler.enable(file=handle, all_threads=True)
        import atexit

        atexit.register(handle.close)
    except Exception:
        pass

    def _hook(exc_type, exc, tb):
        import traceback

        try:
            with open(app_data_dir() / CRASH_LOG_NAME, "a",
                      encoding="utf-8") as fh:
                fh.write("\n--- uncaught exception ---\n")
                traceback.print_exception(exc_type, exc, tb, file=fh)
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook


def _flash_probe(window, folder) -> None:
    """Diagnostic: capture the desktop right after 扫描设备 is triggered.

    Enabled only by ALICAT_FLASH_DIR.  The click and the frames must happen in
    the same Windows session as the window, which is why this lives in the
    app rather than in a shell probe.
    """
    import time as _time
    from pathlib import Path as _Path

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QGuiApplication

    out = _Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "probe.log"

    def note(text: str) -> None:
        with log.open("a", encoding="utf-8") as fh:
            fh.write(text + chr(10))

    delays = [0, 1, 5, 10, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750, 1000]
    screen = QGuiApplication.primaryScreen()
    start = {"t": 0.0}

    def shoot(delay_ms: int) -> None:
        screen.grabWindow(0).save(str(out / f"shot-{delay_ms:04d}ms.png"), "PNG")
        tops = sorted(type(w).__name__ for w in QGuiApplication.topLevelWidgets()
                      if w.isVisible())
        note(f"{delay_ms}ms elapsed={(_time.monotonic() - start['t']) * 1000:.0f}ms "
             f"tops={tops}")

    def begin() -> None:
        start["t"] = _time.monotonic()
        window.action_scan.trigger()
        for delay in delays:
            QTimer.singleShot(delay, lambda d=delay: shoot(d))
        def finish() -> None:
            window._force_close = True
            window.close()
        QTimer.singleShot(2600, finish)
        QTimer.singleShot(3400, lambda: QApplication.instance().quit())

    QTimer.singleShot(1800, begin)


def _ui_scale_frames(window, folder) -> None:
    """Diagnostic: widen the device panel step by step and grab each frame.

    Enabled by ALICAT_UI_FRAMES.  Runs inside the packaged exe so the evidence
    comes from the shipped binary, not from the source tree.
    """
    import time as _time
    from pathlib import Path as _Path

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    out = _Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "frames.log"
    log.write_text("", encoding="utf-8")

    def note(text: str) -> None:
        with log.open("a", encoding="utf-8") as fh:
            fh.write(text + chr(10))

    def run() -> None:
        split = window.main_split
        total = split.width()
        board = window.card_board
        for index, width in enumerate(range(420, 1501, 60)):
            split.setSizes([max(200, total - width), width])
            for _ in range(6):
                QApplication.processEvents()
            card = next(iter(board.cards.values()), None)
            if card is None:
                break
            board.grab().save(str(out / f"frame-{index:02d}-{width}.png"), "PNG")
            metrics = card._metrics
            note(f"width={width} card={card.width()} "
                 f"scale={card._applied_scale:.3f} "
                 f"gas={metrics.gas_font:.2f} actual={metrics.actual_font:.2f} "
                 f"meta={metrics.meta_font:.2f}")
        try:
            card = next(iter(board.cards.values()))
            note(f"header settings={card.settings_btn.height()} "
                 f"source={card.source_btn.height()} "
                 f"drag={card.drag_handle.height()}")
        except Exception:
            pass
        try:
            window.setMinimumSize(900, 300)
            window.resize(1500, 380)
            # The panel re-checks its view on a short timer; pumping events
            # without letting time pass never fires it.
            for _ in range(40):
                QApplication.processEvents()
                _time.sleep(0.02)
            note(f"short-window view={window.cfg.ui_view_mode} "
                 f"panel={window.right_panel.width()}x{window.right_panel.height()}")
            window.grab().save(str(out / "short-window.png"), "PNG")
        except Exception as exc:
            note(f"short-window check failed: {exc}")
        try:
            from .ui.file_dialog import MacFileDialog

            dialog = MacFileDialog(window, "导出诊断报告", save=True)
            dialog.setNameFilters(["文本文件 (*.txt)"])
            dialog.resize(980, 640)
            dialog.show()
            QTimer.singleShot(300, lambda: (
                dialog.grab().save(str(out / "file-dialog.png"), "PNG"),
                dialog.reject()))
        except Exception:
            pass
        QTimer.singleShot(1200, lambda: QApplication.instance().quit())

    QTimer.singleShot(1800, run)


def _install_heartbeat(app) -> None:
    """Touch a file while the UI thread is alive.

    The supervisor watches this file; a frozen UI stops touching it even
    though the process still exists, which is exactly the case a plain
    process check cannot see.
    """
    from PySide6.QtCore import QTimer

    from .config import app_data_dir

    try:
        path = app_data_dir() / HEARTBEAT_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(int(__import__("time").time())), encoding="utf-8")
    except Exception:
        return

    def _beat() -> None:
        try:
            path.write_text(str(int(__import__("time").time())),
                            encoding="utf-8")
        except Exception:
            pass

    timer = QTimer(app)
    timer.setInterval(HEARTBEAT_MS)
    timer.timeout.connect(_beat)
    timer.start()
    app._heartbeat_timer = timer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Alicat multi-gas condition console")
    parser.add_argument("--demo", action="store_true", help="use simulated devices")
    parser.add_argument("--daemon", action="store_true",
                        help="run the I/O daemon instead of the window")
    parser.add_argument("--daemon-port", type=int, default=0,
                        help="daemon main port (RPC is main+1); 0 uses default")
    parser.add_argument("--snapshot", default=None,
                        help="development: save one window render and exit")
    parser.add_argument("--auto-scan", action="store_true",
                        help="development: open the scan dialog shortly after start")
    parser.add_argument("--click-scan", action="store_true",
                        help="development: click the scan toolbar button after start")
    parser.add_argument("--show-scan", action="store_true",
                        help="development: open DeviceScanDialog directly after start")
    parser.add_argument("--stream-probe", nargs="?", const="",
                        default=None, metavar="UNIT",
                        help="try streaming mode on one unit (or all) and restore it")
    parser.add_argument("--read-only", action="store_true",
                        help="safety mode: poll/query only, never write setpoints")
    parser.add_argument("--control-port", type=int, default=0,
                        help="loopback command port (127.0.0.1 only); writes go "
                             "through the app's own serial link")
    parser.add_argument("--config", help="config JSON path")
    parser.add_argument("--excel", help="condition workbook path")
    parser.add_argument("--self-test", action="store_true", help="run headless simulator test")
    parser.add_argument("--scan", action="store_true",
                        help="sweep all present COM ports for Alicat units")
    parser.add_argument("--probe-hardware", action="store_true",
                        help="read-only probe of the real serial bus, then exit")
    parser.add_argument("--screenshot", help="grab the real window to this PNG and exit")
    parser.add_argument("--port-report", action="store_true", help="检查每个配置串口是否存在、是否被占用")
    parser.add_argument("--port-report-json", action="store_true", help="与 --port-report 一起用，输出 JSON")
    parser.add_argument("--link-check-live", action="store_true")
    parser.add_argument("--hover-verify", help="hover each hint with real mouse events, capture the screen")
    parser.add_argument("--screenshot-delay", type=int, default=6000)
    parser.add_argument("--screenshot-size", help="WxH for --screenshot; default maximised")
    parser.add_argument("--gas-catalogue", action="store_true", help="read the gas catalogue (read-only)")
    parser.add_argument("--residual-check", action="store_true",
                        help="bench: H1/H2/H4 tare, zero and gas checks")
    parser.add_argument("--gas-device", default="",
                        help="device id for the H2 gas-write check")
    parser.add_argument("--gas-name", default="",
                        help="gas name written by the H2 check")
    parser.add_argument("--link-watch", action="store_true",
                        help="bench: keep one bus session and log online edges")
    parser.add_argument("--watch-seconds", type=int, default=180,
                        help="link-watch duration")
    parser.add_argument("--modbus-tare-check", action="store_true",
                        help="bench: Modbus tare (command 4 arg 1)")
    parser.add_argument("--modbus-hold-check", action="store_true",
                        help="bench: Hold Valve closed then cancel, via Modbus")
    parser.add_argument("--modbus-setpoint-check", action="store_true",
                        help="bench: write the current Modbus setpoint back and verify")
    parser.add_argument("--modbus-probe", action="store_true",
                        help="bench: read-only Modbus RTU probe of the real bus")
    parser.add_argument("--setpoint-check", action="store_true",
                        help="bench: write the current setpoint back, verify, then reconnect")
    parser.add_argument("--link-check", action="store_true",
                        help="serial link self test: adapter, open, listen, poll")
    parser.add_argument("--samples", type=int, default=10,
                        help="probe-hardware: how many poll rounds")
    parser.add_argument("--interval-ms", type=int, default=250,
                        help="probe-hardware: delay between poll rounds")
    parser.add_argument("--output", help="self-test JSON output path")
    parser.add_argument("--ui-smoke", action="store_true", help="run automated GUI smoke test")
    parser.add_argument("--ui-smoke-output", help="GUI smoke JSON path")
    args = parser.parse_args(argv)

    _setup_logging()
    if args.self_test:
        return self_test(args.config, args.excel, args.output)
    if args.residual_check:
        from .bench_check import residual_check
        return residual_check(args.config, args.output, args.gas_device, args.gas_name)
    if args.link_watch:
        from .bench_check import link_watch
        return link_watch(args.config, args.watch_seconds, args.output)
    if args.modbus_tare_check:
        from .bench_check import modbus_tare_check
        return modbus_tare_check(args.config, args.output)
    if args.modbus_hold_check:
        from .bench_check import modbus_hold_check
        return modbus_hold_check(args.config, args.output)
    if args.modbus_setpoint_check:
        from .bench_check import modbus_setpoint_check
        return modbus_setpoint_check(args.config, args.output)
    if args.modbus_probe:
        from .bench_check import modbus_probe
        return modbus_probe(args.config, args.output)
    if args.setpoint_check:
        from .bench_check import setpoint_check
        return setpoint_check(args.config, args.output)
    if args.scan:
        from .bench_check import scan_hardware
        return scan_hardware(args.config, args.output)
    if args.probe_hardware:
        return probe_hardware(args.config, args.output, args.samples,
                              args.interval_ms)
    if args.link_check:
        return link_check_mode(args.config, args.output)
    if args.gas_catalogue:
        return gas_catalogue_mode(args.output)
    if args.screenshot:
        size = None
        if args.screenshot_size:
            try:
                width, height = args.screenshot_size.lower().split("x")
                size = (int(width), int(height))
            except ValueError:
                size = None
        return screenshot_mode(args.config, args.screenshot,
                               args.screenshot_delay, demo=args.demo, size=size)
    if args.hover_verify:
        return hover_verify_mode(args.config, args.hover_verify)
    if args.port_report:
        return port_report_mode(args.config, as_json=args.port_report_json)

    if args.daemon:
        from .daemon import main as daemon_main

        argv: list[str] = []
        if args.config:
            argv.extend(["--config", args.config])
        if args.read_only:
            argv.append("--read-only")
        if args.daemon_port:
            argv.extend(["--port", str(args.daemon_port)])
        return daemon_main(argv)

    if args.stream_probe is not None:
        from .stream_probe import run as run_stream_probe

        return run_stream_probe(args.config, args.stream_probe)

    if args.link_check_live:
        return link_check_live(args.config, args.output)

    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    _apply_configured_scale(args.config)
    from PySide6.QtWidgets import QApplication
    from .ui.fonts import install_chinese_font
    from .ui.main_window import MainWindow

    os.environ.setdefault("QT_ACCESSIBILITY", "1")
    try:
        import ctypes as _ctypes

        _shell32 = _ctypes.windll.shell32
        _shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [
            _ctypes.c_wchar_p]
        _shell32.SetCurrentProcessExplicitAppUserModelID(
            "Alicat.Manifold.Vision")
    except Exception:
        pass
    app = QApplication(sys.argv[:1])
    try:
        from .ui.icons import alicat_mark_icon
        app.setWindowIcon(alicat_mark_icon(64))
    except Exception:
        pass
    app.setApplicationName("AlicatFlowConsole")
    _install_crash_handlers()
    app.setApplicationDisplayName(APP_TITLE)
    app.setOrganizationName("Lab")
    app.setStyle("Fusion")
    install_chinese_font()
    app.setStyleSheet(APP_STYLE)
    from .ui.theme import install_popup_rounding

    install_popup_rounding(app)
    # Tooltips are ours from the first window on: the platform tooltip is
    # a black box under a dark system theme and must never appear.
    from .ui.components import NativeToolTipBlocker

    app._tooltip_blocker = NativeToolTipBlocker(app)

    splash = None
    try:
        from .ui.startup_splash import StartupSplash

        splash = StartupSplash()
        splash.set_progress(6, "读取配置")
        splash.show()
        app.processEvents()
    except Exception:
        splash = None

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        # A windowed build has no console: without this the operator only saw
        # PyInstaller's raw "Unhandled exception" dialog.
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.critical(None, "Alicat 控制台 — 配置无法读取", str(exc))
        return 2
    if splash is not None:
        splash.set_progress(24, "配置已读取")
    # One console per machine: two instances double the polling load and both
    # accumulate the same buffers, which is how the 2026-11-08 OOM started.
    lock = None
    if not (args.demo or args.ui_smoke):
        from PySide6.QtCore import QLockFile
        from .config import app_data_dir

        lock = QLockFile(str(app_data_dir() / "alicat-console.lock"))
        # A force-killed window must not block the next launch forever;
        # after a few seconds the lock is allowed to be stolen.
        lock.setStaleLockTime(5000)
        if not lock.tryLock(100):
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(
                None, "Alicat 控制台",
                "已经有一个 Alicat 控制台在运行。\n"
                "同一时间只允许一个实例，请先关闭已打开的窗口。",
            )
            return 2
        app._alicat_lock = lock
    if (getattr(cfg, "io_daemon", False)
            and not (args.demo or args.ui_smoke)
            and app.platformName() not in ("offscreen", "minimal")):
        from .daemon_boot import ensure_daemon
        if not ensure_daemon(cfg, log=lambda message: print(message, flush=True)):
            cfg.io_daemon = False
    if splash is not None:
        splash.set_progress(42, "运行环境就绪")
    window = MainWindow(
        cfg, demo=(args.demo or args.ui_smoke), excel_path=args.excel,
        read_only=args.read_only,
    )
    if splash is not None:
        splash.set_progress(70, "界面已加载")
    try:
        from .taskbar_icon import force_taskbar_icon

        force_taskbar_icon(window)
    except Exception:
        pass
    if splash is not None:
        # Pay the first native show/layout/polish cost behind the splash.
        try:
            from PySide6.QtCore import Qt as _WarmQt

            window.setAttribute(_WarmQt.WA_DontShowOnScreen, True)
            window.show()
            app.processEvents()
            window.hide()
            window.setAttribute(_WarmQt.WA_DontShowOnScreen, False)
        except Exception:
            pass
    try:
        from .win_anim import disable_transitions

        disable_transitions(window)
    except Exception:
        pass
    import os as _os
    if _os.environ.get("ALICAT_PRESTART_CAPTURE") == "1":
        try:
            from .config import app_data_dir as _ad
            from .scan_capture import start_scan_capture as _sc

            _sc(str(_ad() / "logs" / "prestart-frames"), 20.0)
        except Exception:
            pass
    if getattr(args, "click_scan", False):
        from PySide6.QtCore import QTimer as _ClickTimer, Qt as _Qt

        def _click_scan() -> None:
            from PySide6.QtTest import QTest

            button = window.toolbar.widgetForAction(window.action_scan)
            if button is not None:
                QTest.mouseClick(button, _Qt.LeftButton)
            window.action_scan.trigger()

        _ClickTimer.singleShot(2000, _click_scan)
    if getattr(args, "auto_scan", False):
        from PySide6.QtCore import QTimer as _ScanTimer

        def _auto_scan_cli() -> None:
            marker = os.environ.get("ALICAT_AUTO_SCAN_MARK")
            if marker:
                with open(marker, "a", encoding="utf-8") as fh:
                    fh.write("fired " + str(time.time()) + chr(10))
            window.scan_devices()
            if marker:
                with open(marker, "a", encoding="utf-8") as fh:
                    fh.write("returned " + str(time.time()) + chr(10))

        _ScanTimer.singleShot(8000, _auto_scan_cli)
    if getattr(args, "show_scan", False):
        from PySide6.QtCore import QTimer as _ShowTimer

        def _show_scan() -> None:
            from .ui.dialogs import DeviceScanDialog

            dialog = DeviceScanDialog(window.cfg, demo=window.demo,
                                      parent=None)
            window._dev_scan_dialog = dialog
            dialog.exec()

        _ShowTimer.singleShot(2000, _show_scan)
    _trace_dir = os.environ.get("ALICAT_TRACE_WINDOWS")
    if not _trace_dir:
        try:
            from .config import app_data_dir

            _trace_dir = str(app_data_dir() / "logs" / "window-trace")
        except Exception:
            _trace_dir = ""
    if _trace_dir:
        try:
            from .window_trace import start_window_trace

            window._window_trace = start_window_trace(_trace_dir)
        except Exception:
            pass
    try:
        import os as _hos
        if _hos.environ.get("ALICAT_DISABLE_PREFRAME_HIDER") != "1":
            from .frame_hider import start_frame_hider

            start_frame_hider(3600.0, "")
    except Exception:
        pass
    _snapshot_path = args.snapshot or os.environ.get("ALICAT_SNAPSHOT")
    if _snapshot_path:
        from PySide6.QtCore import QTimer as _SnapTimer

        def _snap() -> None:
            try:
                ok = window.grab().save(_snapshot_path)
                with open(_snapshot_path + ".ok", "w", encoding="utf-8") as fh:
                    fh.write(str(ok))
            except Exception as exc:  # noqa: BLE001
                with open(_snapshot_path + ".err", "w", encoding="utf-8") as fh:
                    fh.write(repr(exc))
            finally:
                app.quit()

        _SnapTimer.singleShot(3000, _snap)
    window._instance_lock = lock
    _flash_dir = os.environ.get("ALICAT_FLASH_DIR")
    if _flash_dir:
        _flash_probe(window, _flash_dir)
    _frames_dir = os.environ.get("ALICAT_UI_FRAMES")
    if _frames_dir:
        _ui_scale_frames(window, _frames_dir)
    _install_heartbeat(app)
    # Automated screen-recording hook: the app itself opens the scan dialog so
    # external click automation cannot miss the button.  Used only by the
    # development capture script; it changes nothing in normal runs.
    if os.environ.get("ALICAT_AUTO_SCAN"):
        from PySide6.QtCore import QTimer as _QT
        from PySide6.QtWidgets import QApplication as _QA

        def _auto_scan() -> None:
            try:
                cap_dir = os.environ.get("ALICAT_AUTO_CAPTURE_DIR") or ""
                if cap_dir:
                    os.makedirs(cap_dir, exist_ok=True)
                    with open(os.path.join(cap_dir, "hook.txt"), "w",
                              encoding="utf-8") as fh:
                        fh.write("auto_scan fired\n")
            except Exception:
                pass
            # The development recorder must see the app: put it on top of any
            # other window first, then open the dialog the same way a click does.
            from PySide6.QtCore import Qt as _Qt
            capture_dir = os.environ.get("ALICAT_AUTO_CAPTURE_DIR") or ""
            watcher = None
            if capture_dir:
                try:
                    from .dev_watch import WindowWatcher
                    watcher = WindowWatcher(capture_dir)
                    watcher.start()
                except Exception as exc:  # noqa: BLE001 - diagnostic only
                    import traceback
                    with open(os.path.join(capture_dir, "watcher-error.txt"),
                              "w", encoding="utf-8") as fh:
                        fh.write(repr(exc) + chr(10))
                        fh.write(traceback.format_exc())
            window.setWindowFlag(_Qt.WindowStaysOnTopHint, True)
            window.show()
            window.raise_()
            window.activateWindow()
            window._dev_watcher = watcher
            _QT.singleShot(0, lambda: [
                w.reject() for w in _QA.topLevelWidgets()
                if w.__class__.__name__ == "DeviceScanDialog"])
            window.scan_devices()

        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000,
                       _auto_scan)
        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000 + 5000, lambda: [
            w.reject() for w in _QA.topLevelWidgets()
            if w.__class__.__name__ == "DeviceScanDialog"])
        def _finish():
            watcher = getattr(window, "_dev_watcher", None)
            if watcher is not None:
                watcher.stop()
            app.quit()
        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000 + 5600,
                       _finish)
    from .config import app_data_dir as _data_dir

    _marker = _data_dir() / "session.running"
    _recovered = _marker.exists()
    try:
        _marker.write_text("running", encoding="utf-8")
    except OSError:
        _recovered = False
    if _recovered:
        window._recovered_run = True
    # The console is a full-desk tool: on a laptop panel the design width can
    # exceed the screen, and a window hanging off the edge looks broken.  Open
    # maximised so the window always matches what the screen actually offers.
    if splash is not None:
        splash.set_progress(80, "预热设置窗口")
        try:
            window._prebuild_settings_dialog(force=True)
        except Exception:
            pass
        splash.set_progress(90, "预热设备设置")
        try:
            window._prebuild_device_dialog(force=True)
        except Exception:
            pass
        splash.set_progress(96, "即将就绪")
        splash.finish()
        app.processEvents()
    window.show()
    window.showMaximized()
    window.raise_()
    window.activateWindow()
    from PySide6.QtCore import QTimer as _ForegroundTimer
    _ForegroundTimer.singleShot(0, lambda: (window.raise_(), window.activateWindow()))
    if args.control_port:
        # Loopback only, and the writes go through this very window's link.
        # A failure here must never take the window down with it.
        try:
            from .control_port import ControlServer

            window._control_server = ControlServer(
                window, int(args.control_port))
            logger.info("控制口已监听 127.0.0.1:%s", args.control_port)
        except Exception as exc:  # noqa: BLE001 - report, do not die
            logger.error("控制口启动失败：%s", exc)
            window._append_log("ERROR", f"控制口启动失败：{exc}")
    if args.ui_smoke:
        return _run_ui_smoke(app, window, args.ui_smoke_output)
    # A support bundle without the config and the version cannot be
    # reasoned about; session.json is what makes the folder self-describing.
    _write_session_meta(window, cfg)
    code = app.exec()
    window.session.close()
    return int(code)


def _write_session_meta(window, cfg) -> None:
    """Record what a later reader needs to interpret this session."""
    import platform

    session = getattr(window, "session", None)
    if session is None:
        return
    from . import __version__

    meta = {
        "app": "AlicatFlowConsole",
        "version": __version__,
        "started": datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "windows": platform.platform(),
        "config_path": str(config_path()),
        "read_only": bool(getattr(window, "read_only", False)),
        "demo": bool(getattr(window, "demo", False)),
        "ports": [
            {"id": p.id, "port": p.port, "baud": p.baud,
             "vid": p.vid, "pid": p.pid, "serial": p.serial_number}
            for p in cfg.ports
        ],
        "devices": [
            {"id": d.id, "label": d.label, "unit_id": d.unit_id,
             "port_id": d.port_id, "gas": d.gas, "unit": d.unit,
             "full_scale": d.full_scale,
             "pipe_diameter_mm": d.pipe_diameter_mm}
            for d in cfg.devices
        ],
        "poll_interval_ms": cfg.safety.poll_interval_ms,
    }
    try:
        session.write_session_meta(meta)
    except Exception:
        pass

def _run_ui_smoke(app, window, output: str | None = None) -> int:
    import time

    from PySide6.QtCore import QTimer
    result = {"rows": 0, "applied": None, "state": "", "log": ""}
    started_at = time.monotonic()
    started = False
    finished = False

    def capture() -> None:
        result["applied"] = window.applied_index
        result["state"] = window.state
        result["apply_enabled"] = window.apply_btn.isEnabled()
        result["shut_enabled"] = window.shut_btn.isEnabled()
        try:
            window.grab().save(str(app_data_dir() / "ui-smoke.png"))
        except Exception as exc:
            result["screenshot_error"] = str(exc)

    def do_shut() -> None:
        window.shut_all()

    def finish() -> None:
        nonlocal finished
        if finished:
            return
        finished = True
        result["final_state"] = window.state
        result["final_applied"] = window.applied_index
        result["log"] = window.log_view.toPlainText()[-3000:]
        window.stop_worker()
        window.session.close()
        out = Path(output) if output else (app_data_dir() / "ui-smoke.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        app.quit()

    def kick() -> None:
        nonlocal started
        if finished:
            return
        if time.monotonic() - started_at > 15.0:
            result["timeout"] = True
            capture()
            finish()
            return
        if started or not window.conditions or not window.connected:
            QTimer.singleShot(100, kick)
            return
        started = True
        result["rows"] = len(window.conditions)
        window.next_condition()
        QTimer.singleShot(900, capture)
        if not window.read_only:
            QTimer.singleShot(1700, do_shut)
        QTimer.singleShot(2700, finish)

    QTimer.singleShot(0, kick)
    app.exec()
    # Structural gate: the smoke run must see the workbook it opened, not the
    # row count of one particular bundled file.
    rows = result.get("rows") or 0
    expected = len(window.conditions) if getattr(window, "conditions", None) else None
    rows_ok = rows > 0 and (expected is None or rows == expected)
    if window.read_only:
        ok = (rows_ok
              and result.get("applied") is None
              and result.get("apply_enabled") is False
              and result.get("shut_enabled") is False)
    else:
        ok = (result.get("applied") == 0
              and rows_ok
              and not result.get("timeout"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
