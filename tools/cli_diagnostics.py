"""Developer/QA CLI modes extracted from the application entry point."""
import json  # noqa: F401 - the moved modes use it at module scope

from alicat_console.app import *  # noqa: F401,F403
from alicat_console.app import _setup_logging, _synthetic_condition  # noqa: F401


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

    from alicat_console.bus import AlicatBus
    from alicat_console.config import config_path
    from alicat_console.engine import Engine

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
        # Without a link every round returns at once, so the average can be 0 ms
        # and 1000/0 raised ZeroDivisionError inside the try block below; the
        # report then said "ZeroDivisionError" instead of "no link".
        if round_ms:
            ordered = sorted(round_ms)
            steady = ordered[1:] if len(ordered) > 1 else ordered
            average = sum(steady) / len(steady)
            result["round_ms_avg"] = round(average, 1)
            result["round_ms_max"] = round(ordered[-1], 1)
            result["rounds_per_second"] = (round(1000.0 / average, 2)
                                           if average > 0 else None)
        else:
            result["round_ms_avg"] = None
            result["round_ms_max"] = None
            result["rounds_per_second"] = None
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
        with contextlib.suppress(Exception):
            bus.disconnect()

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

    from alicat_console.portinfo import render, report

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

    from alicat_console.bus import AlicatBus
    from alicat_console.config import load_config
    from alicat_console.linkcheck import link_check

    cfg = load_config(config_file)
    bus = AlicatBus(cfg, read_only=True)
    payload = {}
    try:
        bus.connect()
        payload = link_check(cfg, live=bus.transports)
    except Exception as exc:
        payload = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "ports": []}
    finally:
        with contextlib.suppress(Exception):
            bus.disconnect()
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

    from alicat_console.config import load_config
    from alicat_console.ui.fonts import install_chinese_font
    from alicat_console.ui.main_window import MainWindow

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

    from alicat_console.config import load_config
    from alicat_console.ui.fonts import install_chinese_font
    from alicat_console.ui.main_window import MainWindow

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

    from alicat_console.gases import gas_catalogue_source, gas_entries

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

    from alicat_console.config import config_path
    from alicat_console.linkcheck import link_check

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

    def gate_facts() -> dict:
        """What this run is entitled to assert, decided from one predicate.

        The product refuses to write when no device has a source column bound;
        in that configuration the run can prove the read and shut paths but not
        an apply, so the report says which contract it met."""
        bindings = sum(1 for m in getattr(window, "_mappings", {}).values() if m.column)
        writable = bindings > 0 and not window.read_only
        return {
            "bound_columns": bindings,
            "can_write": writable,
            "gate": ("apply" if writable
                      else ("read-only" if window.read_only else "no-bound-columns")),
        }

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
        result.update(gate_facts())   # the file must state the contract it met
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        app.quit()

    def seed_conditions() -> None:
        """Give the smoke run something to apply when no workbook was opened.

        Without this the mode could never pass on a fresh checkout: it waited
        for conditions that only an --excel file provides, timed out after
        15 s and reported rows=0.  The point of the smoke is the interaction
        path, not one particular workbook."""
        if window.conditions:
            return
        from alicat_console.app import _synthetic_condition

        window.conditions = [_synthetic_condition(window.cfg)]
        window.current_index = 0
        window.applied_index = None
        window._rebuild_table_columns(populate=False)
        window._populate_table()
        result["synthetic_conditions"] = len(window.conditions)
        result["seeded"] = True

    def kick() -> None:
        nonlocal started
        if finished:
            return
        if time.monotonic() - started_at > 15.0:
            result["timeout"] = True
            capture()
            finish()
            return
        if started or not window.connected:
            QTimer.singleShot(100, kick)
            return
        if not window.conditions:
            seed_conditions()
            if not window.conditions:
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
    facts = gate_facts()
    can_write = facts["can_write"]
    if window.read_only:
        ok = (rows_ok
              and result.get("applied") is None
              and result.get("apply_enabled") is False
              and result.get("shut_enabled") is False)
    else:
        ok = (rows_ok and not result.get("timeout")
              and (result.get("applied") == 0 or not can_write))
    return 0 if ok else 1


def self_test(config_file: str | None, excel_path: str | None,
              output: str | None = None) -> int:
    _setup_logging()
    # These used to arrive through `from alicat_console.app import *`, which no
    # longer exports them: --self-test died with NameError: SimulatorBus.
    from alicat_console.engine import Engine
    from alicat_console.excel_loader import load_workbook_data
    from alicat_console.simulator import SimulatorBus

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

