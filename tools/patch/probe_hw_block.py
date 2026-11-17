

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
        conn = engine.connect()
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
        for index in range(max(1, samples)):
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
                        "unit_label": snap.unit_label,
                        "status": list(snap.status),
                    }
                else:
                    row["error"] += 1
                    if snap.error:
                        row["last_error"] = snap.error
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
        result["devices"] = devices_out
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
