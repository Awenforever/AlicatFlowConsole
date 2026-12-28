//! AlicatFlowConsole entry point (Rust rewrite).
//!
//! P1 wires the read-only diagnostic CLI modes (gas catalogue, port report, scan).
//! P2/P5 wire the bench/diagnostic modes; P3 the daemon; P4 the real egui UI.

// Release builds are windowed applications: launching the GUI must not open a black console
// window next to it (true-desktop finding on ustc-mw, 2026-12-21). CLI modes still write to
// stdout when it is redirected (pipes / --output), which is how scripts and tests capture them.
// Debug builds keep the console subsystem so `cargo run` / tests see output directly.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod ui;

use alicat_core::config::{config_path, load_config, APP_NAME};
use alicat_core::{bus::AlicatBus, gases, portinfo, protocol};
use alicat_core::config::app_data_dir;
use alicat_core::engine::Engine;
use alicat_core::model::{AppConfig, Condition, DeviceConfig, DeviceSnapshot, Frame, PortConfig};
use alicat_core::simulator::SimulatorBus;
use clap::Parser;
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Instant;

/// Alicat Manifold Vision — multi-gas flow workbench.
#[derive(Debug, Parser)]
#[command(name = "AlicatFlowConsole", version = alicat_core::APP_VERSION, about)]
struct Args {
    /// Use simulated devices.
    #[arg(long)] demo: bool,
    /// Run the I/O daemon instead of the window.
    #[arg(long)] daemon: bool,
    /// Daemon main port (RPC is main+1); 0 uses the default.
    #[arg(long, default_value_t = 0)] daemon_port: i64,
    /// Development: save one window render and exit.
    #[arg(long)] snapshot: Option<String>,
    /// Development: open the scan dialog shortly after start.
    #[arg(long)] auto_scan: bool,
    /// Development: click the scan toolbar button after start.
    #[arg(long)] click_scan: bool,
    /// Development: open the scan dialog directly after start.
    #[arg(long)] show_scan: bool,
    /// Try streaming mode on one unit (or all) and restore it.
    #[arg(long, num_args = 0..=1, default_missing_value = "")] stream_probe: Option<String>,
    /// Safety mode: poll/query only, never write setpoints.
    #[arg(long)] read_only: bool,
    /// Loopback command port (127.0.0.1 only).
    #[arg(long, default_value_t = 0)] control_port: i64,
    /// Config JSON path.
    #[arg(long)] config: Option<String>,
    /// Condition workbook path.
    #[arg(long)] excel: Option<String>,
    /// Run headless simulator test.
    #[arg(long)] self_test: bool,
    /// Sweep all present COM ports for Alicat units.
    #[arg(long)] scan: bool,
    /// Read-only probe of the real serial bus, then exit.
    #[arg(long)] probe_hardware: bool,
    /// Grab the real window to this PNG and exit.
    #[arg(long)] screenshot: Option<String>,
    /// Check every configured serial port (exists? in use?).
    #[arg(long)] port_report: bool,
    /// With --port-report: output JSON.
    #[arg(long)] port_report_json: bool,
    #[arg(long)] link_check_live: bool,
    #[arg(long)] hover_verify: Option<String>,
    #[arg(long, default_value_t = 6000)] screenshot_delay: i64,
    #[arg(long)] screenshot_size: Option<String>,
    /// Read the gas catalogue (read-only).
    #[arg(long)] gas_catalogue: bool,
    /// Bench: H1/H2/H4 tare, zero and gas checks.
    #[arg(long)] residual_check: bool,
    #[arg(long, default_value = "")] gas_device: String,
    #[arg(long, default_value = "")] gas_name: String,
    /// Bench: keep one bus session and log online edges.
    #[arg(long)] link_watch: bool,
    #[arg(long, default_value_t = 180)] watch_seconds: i64,
    #[arg(long)] modbus_tare_check: bool,
    #[arg(long)] modbus_hold_check: bool,
    #[arg(long)] modbus_setpoint_check: bool,
    #[arg(long)] modbus_probe: bool,
    /// Bench: write the current setpoint back, verify, then reconnect.
    #[arg(long)] setpoint_check: bool,
    /// Serial link self test: adapter, open, listen, poll.
    #[arg(long)] link_check: bool,
    #[arg(long, default_value_t = 10)] samples: i64,
    #[arg(long, default_value_t = 250)] interval_ms: i64,
    /// Output JSON path.
    #[arg(long)] output: Option<String>,
    #[arg(long)] ui_smoke: bool,
    /// UI zoom factor override for high-DPI displays (e.g. 1.25 or 1.5). Omitted → the saved
    /// config's ui_scale_mode / ui_scale is resolved like Python app.resolve_ui_scale.
    #[arg(long)] ui_scale: Option<f32>,
    #[arg(long)] ui_smoke_output: Option<String>,
}

fn write_output(text: &str, output: Option<&str>, atomic: bool) {
    let Some(path) = output else { return; };
    let target = Path::new(path);
    if let Some(parent) = target.parent() {
        if !parent.as_os_str().is_empty() { let _ = std::fs::create_dir_all(parent); }
    }
    if atomic {
        let mut tmp_os = target.as_os_str().to_os_string();
        tmp_os.push(".tmp");
        let tmp = std::path::PathBuf::from(tmp_os);
        if std::fs::write(&tmp, text.as_bytes()).is_ok() {
            let _ = std::fs::rename(&tmp, target);
        }
    } else {
        let _ = std::fs::write(target, text.as_bytes());
    }
}

/// --gas-catalogue: which gas table the console would use.
fn gas_catalogue_mode(output: Option<&str>) -> i32 {
    let rows = gases::gas_entries();
    let first: Vec<&str> = rows.iter().take(6).map(|r| r.short.as_str()).collect();
    let last: Vec<&str> = if rows.len() >= 3 { rows[rows.len() - 3..].iter().map(|r| r.short.as_str()).collect() } else { rows.iter().map(|r| r.short.as_str()).collect() };
    let payload = json!({
        "app": "AlicatFlowConsole",
        "mode": "gas-catalogue",
        "source": gases::gas_catalogue_source(),
        "count": rows.len(),
        "first": first,
        "last": last,
    });
    let text = serde_json::to_string_pretty(&payload).unwrap_or_else(|_| "{}".into());
    write_output(&text, output, false);
    println!("{text}");
    0
}

/// --port-report: is the port there, is it held, is it the right device.
fn port_report_mode(config_file: Option<&str>, as_json: bool) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) {
        Ok(c) => c,
        Err(e) => { eprintln!("{e}"); return 1; }
    };
    let payload = portinfo::report(&cfg.ports);
    if as_json { println!("{}", serde_json::to_string_pretty(&payload).unwrap_or_default()); }
    else { println!("{}", portinfo::render(&payload)); }
    0
}

/// --scan: sweep every present COM port for responding Alicat units (read-only).
fn scan_hardware(config_file: Option<&str>, output: Option<&str>) -> i32 {
    let ports = portinfo::present_ports();
    let config_label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("mode".into(), json!("scan"));
    result.insert("time".into(), json!(chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string()));
    result.insert("config".into(), json!(config_label));
    let port_names: Vec<String> = ports.keys().cloned().collect();
    result.insert("ports".into(), json!(port_names));
    let mut scan_ports: Vec<PortConfig> = Vec::new();
    let mut scan_devices: Vec<DeviceConfig> = Vec::new();
    for (index, port) in port_names.iter().enumerate() {
        let port_id = format!("scan{index}");
        scan_ports.push(PortConfig { id: port_id.clone(), port: port.clone(), ..PortConfig::default() });
        scan_devices.push(DeviceConfig { id: format!("probe_{port_id}"), label: "probe".into(), gas: String::new(), port_id, unit_id: "A".into(), ..DeviceConfig::default() });
    }
    let cfg = AppConfig { profile_name: "scan".into(), ports: scan_ports, devices: scan_devices, ..AppConfig::default() };
    let mut bus = AlicatBus::new(cfg, None, false);
    if let Err(exc) = bus.connect() { result.insert("connect_error".into(), json!(exc.to_string())); }
    let port_errors: BTreeMap<String, String> = bus.port_errors.clone();
    result.insert("port_errors".into(), serde_json::to_value(&port_errors).unwrap_or(Value::Null));
    let rows = bus.scan();
    let mut found: Vec<Value> = Vec::new();
    for row in rows {
        let raw = row.raw.trim().to_string();
        let mut item = Map::new();
        item.insert("port".into(), json!(if row.port.is_empty() { row.port_id.clone() } else { row.port.clone() }));
        item.insert("unit".into(), json!(row.unit_id));
        item.insert("raw".into(), json!(raw));
        match protocol::parse_frame(&raw, Some(&row.unit_id), 4) {
            Ok(frame) => {
                item.insert("gas".into(), json!(frame.gas));
                item.insert("numeric".into(), json!(frame.numeric));
                item.insert("status".into(), json!(frame.status));
            }
            Err(exc) => { item.insert("parse_error".into(), json!(exc.to_string())); }
        }
        found.push(Value::Object(item));
    }
    result.insert("found".into(), Value::Array(found.clone()));
    bus.disconnect();
    let value = Value::Object(result);
    let text = serde_json::to_string_pretty(&value).unwrap_or_else(|_| "{}".into());
    println!("{text}");
    write_output(&text, output, true);
    if found.is_empty() { 2 } else { 0 }
}

/// Synthetic condition used by --self-test when no workbook is supplied.
fn synthetic_condition(cfg: &AppConfig) -> Condition {
    let mut targets = BTreeMap::new();
    for d in &cfg.devices {
        if !d.enabled { continue; }
        let mut v = 100.0f64;
        if d.full_scale > 0.0 { v = v.min(d.full_scale); }
        if d.max_setpoint > 0.0 { v = v.min(d.max_setpoint); }
        targets.insert(d.id.clone(), v);
    }
    let raw = targets.iter().map(|(k, v)| (k.clone(), Some(*v))).collect();
    Condition {
        index: 0, condition_id: "SELFTEST".into(), sheet: "selftest".into(),
        pressure_kpa: Some(101.325), mixture: "self-test".into(), sequence: "1".into(),
        source_row: 1, block_index: 1, raw, targets, ..Condition::default()
    }
}

fn print_and_save(result: &Value, path: PathBuf) -> i32 {
    let text = serde_json::to_string_pretty(result).unwrap_or_else(|_| "{}".into());
    if let Some(parent) = path.parent() { let _ = std::fs::create_dir_all(parent); }
    let _ = std::fs::write(&path, text.as_bytes());
    println!("{text}");
    if result.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) { 0 } else { 1 }
}

/// --self-test: headless simulator test of connect -> apply -> shut.
fn self_test_mode(config_file: Option<&str>, excel_path: Option<&str>, output: Option<&str>) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) {
        Ok(c) => c,
        Err(e) => { eprintln!("{e}"); return 1; }
    };
    let config_label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let excel = excel_path.map(|s| s.to_string()).unwrap_or_else(|| cfg.excel.path.clone());
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("time".into(), json!(chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string()));
    result.insert("config".into(), json!(config_label));
    result.insert("excel".into(), json!(excel));
    if !excel.is_empty() && Path::new(&excel).exists() {
        match alicat_core::excel::load_workbook_data(&cfg.excel, Some(&excel), &cfg.devices) {
            Ok(data) => {
                result.insert("excel_conditions".into(), json!(data.conditions.len()));
                result.insert("excel_sheets".into(), json!(data.sheets.len()));
                result.insert("excel_errors".into(), json!(data.conditions.iter().filter(|c| !c.errors.is_empty()).count()));
            }
            Err(e) => {
                result.insert("ok".into(), json!(false));
                result.insert("error".into(), json!(format!("ExcelLoadError: {e}")));
                let path = output.map(PathBuf::from).unwrap_or_else(|| app_data_dir().join("logs").join("selftest.json"));
                return print_and_save(&Value::Object(result), path);
            }
        }
    } else {
        result.insert("excel_conditions".into(), json!(0));
        result.insert("excel_note".into(), json!("no Excel supplied; using synthetic condition"));
    }
    let bus = match SimulatorBus::new(&cfg.devices, 0.0, false, 0.0) {
        Ok(b) => b,
        Err(e) => {
            result.insert("ok".into(), json!(false));
            result.insert("error".into(), json!(e.to_string()));
            let path = output.map(PathBuf::from).unwrap_or_else(|| app_data_dir().join("logs").join("selftest.json"));
            return print_and_save(&Value::Object(result), path);
        }
    };
    let mut engine = Engine::new(cfg.clone(), Box::new(bus));
    let conn = engine.connect();
    result.insert("connect".into(), json!(conn.message));
    let online = engine.snapshot_list().iter().filter(|s| s.online).count();
    result.insert("online".into(), json!(online));
    let enabled = cfg.devices.iter().filter(|d| d.enabled).count();
    if !conn.connected || online != enabled {
        result.insert("ok".into(), json!(false));
        result.insert("error".into(), json!("simulator did not connect all devices"));
    } else {
        let cond = synthetic_condition(&cfg);
        let applied = engine.apply_condition(&cond);
        result.insert("apply_ok".into(), json!(applied.success));
        result.insert("apply_message".into(), json!(applied.message));
        result.insert("apply_skew_ms".into(), json!(applied.skew_ms));
        let setpoints: Vec<Value> = applied.entries.iter().map(|e| json!({
            "device": e.device_id, "target": e.target, "readback": e.readback
        })).collect();
        result.insert("setpoints".into(), Value::Array(setpoints));
        let shut = engine.shut_all();
        result.insert("shut_ok".into(), json!(shut.success));
        result.insert("shut_message".into(), json!(shut.message));
        result.insert("ok".into(), json!(applied.success && shut.success));
    }
    let path = output.map(PathBuf::from).unwrap_or_else(|| app_data_dir().join("logs").join("selftest.json"));
    print_and_save(&Value::Object(result), path)
}

/// --probe-hardware: read-only probe of the real serial bus, then exit.
fn probe_hardware_mode(config_file: Option<&str>, output: Option<&str>, samples: i64, interval_ms: i64, excel: Option<&str>, demo: bool) -> i32 {
    let _ = excel;
    let cfg = match load_config(config_file.map(Path::new)) {
        Ok(c) => c,
        Err(e) => { eprintln!("{e}"); return 1; }
    };
    let config_label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let log_lines: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let sink = log_lines.clone();
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("mode".into(), json!("probe-hardware"));
    result.insert("read_only".into(), json!(true));
    result.insert("time".into(), json!(chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string()));
    result.insert("config".into(), json!(config_label));
    result.insert("samples_requested".into(), json!(samples));
    result.insert("interval_ms".into(), json!(interval_ms));
    let started = Instant::now();
    let mut engine = if demo {
        match SimulatorBus::new(&cfg.devices, 0.0, true, 0.0) {
            Ok(b) => Engine::with_log(cfg.clone(), Box::new(b), Some(Box::new(move |level, message| {
                if let Ok(mut g) = sink.lock() { g.push(format!("{level} {message}")); }
            }))),
            Err(e) => { eprintln!("{e}"); return 1; }
        }
    } else {
        Engine::with_log(cfg.clone(), Box::new(AlicatBus::new(cfg.clone(), None, true)), Some(Box::new(move |level, message| {
            if let Ok(mut g) = sink.lock() { g.push(format!("{level} {message}")); }
        })))
    };
    let connect_started = Instant::now();
    let conn = engine.connect();
    result.insert("connect_ms".into(), json!((connect_started.elapsed().as_secs_f64() * 10000.0).round() / 10.0));
    result.insert("connect_ok".into(), json!(conn.connected));
    result.insert("connect_message".into(), json!(conn.message));
    let port_names = engine.bus.port_names();
    let port_errors = engine.bus.port_errors();
    result.insert("port_names".into(), serde_json::to_value(&port_names).unwrap_or(Value::Null));
    result.insert("port_errors".into(), serde_json::to_value(&port_errors).unwrap_or(Value::Null));
    struct Row {
        device: String, label: String, unit_id: String, port_id: String,
        online: i64, error: i64, latencies: Vec<f64>, frames: Vec<String>,
        last: Option<Value>, last_error: String,
    }
    let mut stats: Vec<Row> = cfg.devices.iter().filter(|d| d.enabled).map(|d| Row {
        device: d.id.clone(), label: d.label.clone(), unit_id: d.unit_id.clone(), port_id: d.port_id.clone(),
        online: 0, error: 0, latencies: Vec::new(), frames: Vec::new(), last: None, last_error: String::new(),
    }).collect();
    let mut round_ms: Vec<f64> = Vec::new();
    let n = samples.max(1);
    for index in 0..n {
        let round_started = Instant::now();
        for snap in engine.poll_all() {
            let Some(row) = stats.iter_mut().find(|r| r.device == snap.device_id) else { continue; };
            if snap.online {
                row.online += 1;
                if let Some(lat) = snap.latency_ms { row.latencies.push(lat); }
                if !snap.raw.is_empty() { row.frames.push(snap.raw.clone()); }
                row.last = Some(json!({
                    "gas": snap.gas, "setpoint": snap.setpoint, "mass_flow": snap.mass_flow,
                    "volumetric_flow": snap.volumetric_flow, "pressure": snap.pressure,
                    "temperature": snap.temperature, "total": snap.total, "gauge_zero": snap.gauge_zero,
                    "unit_label": snap.unit_label, "status": snap.status,
                }));
            } else {
                row.error += 1;
                if !snap.error.is_empty() { row.last_error = snap.error.clone(); }
            }
        }
        round_ms.push(round_started.elapsed().as_secs_f64() * 1000.0);
        if index + 1 < n { std::thread::sleep(std::time::Duration::from_millis(interval_ms.max(0) as u64)); }
    }
    let mut devices_out: Vec<Value> = Vec::new();
    let mut all_online = true;
    for row in &stats {
        let mut lat = row.latencies.clone();
        lat.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let p95 = if lat.is_empty() { None } else {
            let idx = (((lat.len() as f64) * 0.95) as usize).min(lat.len() - 1);
            Some(lat[idx])
        };
        let online_all = row.online >= n.max(1);
        all_online = all_online && online_all;
        let mut distinct: Vec<String> = Vec::new();
        for f in &row.frames { if !distinct.contains(f) { distinct.push(f.clone()); } }
        let round1 = |v: f64| (v * 10.0).round() / 10.0;
        let snap = engine.snapshots.get(&row.device);
        let data_table = snap.map(|s| s.data_table.clone()).unwrap_or_default();
        let mut table_keys: Vec<String> = data_table.keys().cloned().collect();
        table_keys.sort();
        let mass_unit = data_table.get("mass flow").or_else(|| data_table.get("mass")).map(|r| r.unit.clone()).unwrap_or_default();
        let pressure_unit = data_table.get("pressure").or_else(|| data_table.get("abs press")).map(|r| r.unit.clone()).unwrap_or_default();
        let table_json: Map<String, Value> = data_table.iter().map(|(name, v)| (name.clone(), json!({"unit": v.unit, "min": v.min, "max": v.max}))).collect();
        let table_rows: Vec<String> = snap.map(|s| s.table_rows.clone()).unwrap_or_default();
        let mut entry = Map::new();
        entry.insert("device".into(), json!(row.device));
        entry.insert("label".into(), json!(row.label));
        entry.insert("unit_id".into(), json!(row.unit_id));
        entry.insert("port_id".into(), json!(row.port_id));
        entry.insert("online_samples".into(), json!(row.online));
        entry.insert("error_samples".into(), json!(row.error));
        entry.insert("all_online".into(), json!(online_all));
        entry.insert("latency_ms_min".into(), lat.first().map(|v| json!(round1(*v))).unwrap_or(Value::Null));
        entry.insert("latency_ms_avg".into(), if lat.is_empty() { Value::Null } else { json!(round1(lat.iter().sum::<f64>() / lat.len() as f64)) });
        entry.insert("latency_ms_max".into(), lat.last().map(|v| json!(round1(*v))).unwrap_or(Value::Null));
        entry.insert("latency_ms_p95".into(), p95.map(|v| json!(round1(v))).unwrap_or(Value::Null));
        entry.insert("distinct_frames".into(), json!(distinct.len()));
        entry.insert("sample_frames".into(), json!(distinct.iter().take(3).cloned().collect::<Vec<_>>()));
        entry.insert("last".into(), row.last.clone().unwrap_or(Value::Null));
        entry.insert("last_error".into(), json!(row.last_error));
        entry.insert("data_table_keys".into(), json!(table_keys));
        entry.insert("unit_label_snapshot".into(), json!(snap.map(|s| s.unit_label.clone()).unwrap_or_default()));
        entry.insert("mass_unit".into(), json!(mass_unit));
        entry.insert("pressure_unit".into(), json!(pressure_unit));
        entry.insert("data_table".into(), Value::Object(table_json));
        entry.insert("table_rows_count".into(), json!(table_rows.len()));
        entry.insert("table_rows_head".into(), json!(table_rows.iter().take(8).cloned().collect::<Vec<_>>()));
        devices_out.push(Value::Object(entry));
    }
    if !round_ms.is_empty() {
        let mut ordered = round_ms.clone();
        ordered.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let steady: Vec<f64> = if ordered.len() > 1 { ordered[1..].to_vec() } else { ordered.clone() };
        let average = steady.iter().sum::<f64>() / steady.len() as f64;
        let r1 = |v: f64| (v * 10.0).round() / 10.0;
        result.insert("round_ms_avg".into(), json!(r1(average)));
        result.insert("round_ms_max".into(), json!(r1(*ordered.last().unwrap())));
        result.insert("rounds_per_second".into(), if average > 0.0 { json!(((1000.0 / average) * 100.0).round() / 100.0) } else { Value::Null });
    } else {
        result.insert("round_ms_avg".into(), Value::Null);
        result.insert("round_ms_max".into(), Value::Null);
        result.insert("rounds_per_second".into(), Value::Null);
    }
    result.insert("devices".into(), Value::Array(devices_out.clone()));
    result.insert("connection_warnings".into(), json!(engine.connection_warnings));
    let online_devices = devices_out.iter().filter(|d| d.get("all_online").and_then(|v| v.as_bool()).unwrap_or(false)).count();
    result.insert("online_devices".into(), json!(online_devices));
    result.insert("enabled_devices".into(), json!(devices_out.len()));
    result.insert("duration_s".into(), json!((started.elapsed().as_secs_f64() * 100.0).round() / 100.0));
    let ok = conn.connected && all_online;
    result.insert("ok".into(), json!(ok));
    if !ok { result.insert("error".into(), json!("not every enabled device answered in every sample")); }
    engine.bus.disconnect();
    let logs = log_lines.lock().map(|g| g.clone()).unwrap_or_default();
    let tail_start = logs.len().saturating_sub(60);
    result.insert("log".into(), json!(logs[tail_start..].to_vec()));
    let path = output.map(PathBuf::from).unwrap_or_else(|| app_data_dir().join("logs").join("hardware-probe.json"));
    print_and_save(&Value::Object(result), path)
}

fn iso_now() -> String { chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string() }

fn emit_json(value: &Value, output: Option<&str>, default_name: &str, atomic: bool) -> i32 {
    let text = serde_json::to_string_pretty(value).unwrap_or_else(|_| "{}".into());
    let path = match output { Some(o) => PathBuf::from(o), None => app_data_dir().join("logs").join(default_name) };
    if let Some(parent) = path.parent() { let _ = std::fs::create_dir_all(parent); }
    if atomic {
        let mut tmp_os = path.as_os_str().to_os_string();
        tmp_os.push(".tmp");
        let tmp = PathBuf::from(tmp_os);
        if std::fs::write(&tmp, text.as_bytes()).is_ok() { let _ = std::fs::rename(&tmp, &path); }
    } else {
        let _ = std::fs::write(&path, text.as_bytes());
    }
    println!("{text}");
    if value.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) { 0 } else { 1 }
}

fn link_check_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let mut payload = alicat_core::linkcheck::link_check(&cfg, None);
    let label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    payload["config"] = json!(label);
    emit_json(&payload, output, "link-check.json", false)
}

fn link_check_live_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let mut bus = AlicatBus::new(cfg.clone(), None, true);
    let mut payload = match bus.connect() {
        Ok(()) => alicat_core::linkcheck::link_check(&cfg, Some(&mut bus.transports)),
        Err(e) => json!({"ok": false, "error": e.to_string(), "ports": []}),
    };
    bus.disconnect();
    let text = serde_json::to_string_pretty(&payload).unwrap_or_else(|_| "{}".into());
    if let Some(out) = output { if let Some(parent) = Path::new(out).parent() { let _ = std::fs::create_dir_all(parent); } let _ = std::fs::write(out, text.as_bytes()); }
    println!("{text}");
    let ok = payload.as_object_mut().and_then(|m| m.get("ok")).and_then(|v| v.as_bool()).unwrap_or(false);
    if ok { 0 } else { 1 }
}

fn link_watch_persist(result: &mut Map<String, Value>, output: Option<&str>) {
    let events: Vec<Value> = result.get("events").and_then(|v| v.as_array()).cloned().unwrap_or_default();
    let verdict = alicat_core::linkwatch::link_verdict(&events);
    if let Some(obj) = verdict.as_object() { for (k, v) in obj { result.insert(k.clone(), v.clone()); } }
    let value = Value::Object(result.clone());
    let text = serde_json::to_string_pretty(&value).unwrap_or_else(|_| "{}".into());
    let path = match output { Some(o) => PathBuf::from(o), None => app_data_dir().join("logs").join("link-watch.json") };
    if let Some(parent) = path.parent() { let _ = std::fs::create_dir_all(parent); }
    let mut tmp_os = path.as_os_str().to_os_string();
    tmp_os.push(".tmp");
    let tmp = PathBuf::from(tmp_os);
    if std::fs::write(&tmp, text.as_bytes()).is_ok() { let _ = std::fs::rename(&tmp, &path); }
    println!("{text}");
}

fn link_watch_mode(config_file: Option<&str>, seconds: i64, output: Option<&str>) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("mode".into(), json!("link-watch"));
    result.insert("time".into(), json!(iso_now()));
    result.insert("config".into(), json!(label));
    result.insert("seconds".into(), json!(seconds));
    result.insert("events".into(), json!([]));
    result.insert("reopens".into(), json!([]));
    result.insert("finished".into(), json!(false));
    let mut bus = AlicatBus::new(cfg.clone(), None, false);
    let ascii_ports: std::collections::BTreeSet<String> = cfg.ports.iter().filter(|p| p.protocol.to_lowercase() == "ascii").map(|p| p.id.clone()).collect();
    let devices: Vec<DeviceConfig> = cfg.devices.iter().filter(|d| d.enabled && ascii_ports.contains(&d.port_id)).cloned().collect();
    match bus.connect() {
        Ok(()) => { result.insert("connected".into(), json!(true)); }
        Err(e) => { result.insert("connected".into(), json!(false)); result.insert("connect_error".into(), json!(e.to_string())); }
    }
    link_watch_persist(&mut result, output);
    let mut state: BTreeMap<String, bool> = BTreeMap::new();
    let started = Instant::now();
    let mut failures = 0i64;
    let mut reopens_done = 0i64;
    while started.elapsed().as_secs_f64() < seconds as f64 {
        let mut any_ok = false;
        let mut changed = false;
        for device in &devices {
            let (ok, error) = match bus.poll_device(device) {
                Ok(_) => { any_ok = true; (true, String::new()) }
                Err(e) => (false, e.to_string().chars().take(200).collect::<String>()),
            };
            if state.get(&device.id).copied() != Some(ok) {
                state.insert(device.id.clone(), ok);
                let event = json!({
                    "t": ((started.elapsed().as_secs_f64() * 10.0).round() / 10.0),
                    "at": iso_now(), "device": device.id, "online": ok, "error": error,
                });
                if let Some(arr) = result.get_mut("events").and_then(|v| v.as_array_mut()) { arr.push(event); }
                changed = true;
            }
        }
        if !any_ok && !devices.is_empty() {
            failures += 1;
            if failures == 2 && reopens_done < 3 {
                reopens_done += 1;
                bus.disconnect();
                let t = (started.elapsed().as_secs_f64() * 10.0).round() / 10.0;
                let entry = match bus.connect() {
                    Ok(()) => json!({"t": t, "at": iso_now(), "ok": true}),
                    Err(e) => json!({"t": t, "at": iso_now(), "ok": false, "error": e.to_string().chars().take(200).collect::<String>()}),
                };
                if let Some(arr) = result.get_mut("reopens").and_then(|v| v.as_array_mut()) { arr.push(entry); }
                failures = 0;
                changed = true;
            }
        } else {
            failures = 0;
        }
        if changed { link_watch_persist(&mut result, output); }
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
    bus.disconnect();
    result.insert("finished".into(), json!(true));
    result.insert("ended".into(), json!(iso_now()));
    link_watch_persist(&mut result, output);
    if result.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) { 0 } else { 2 }
}

fn setpoint_check_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let logs: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let sink = logs.clone();
    let bus = AlicatBus::new(cfg.clone(), None, false);
    let mut engine = Engine::with_log(cfg.clone(), Box::new(bus), Some(Box::new(move |level, msg| {
        if let Ok(mut g) = sink.lock() { g.push(format!("{level} {msg}")); }
    })));
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("mode".into(), json!("setpoint-check"));
    result.insert("time".into(), json!(iso_now()));
    result.insert("config".into(), json!(label));
    result.insert("devices".into(), json!([]));
    result.insert("reconnect".into(), json!({}));
    let connected = engine.connect();
    result.insert("connect_ok".into(), json!(connected.connected));
    result.insert("connect_message".into(), json!(connected.message));
    result.insert("port_errors".into(), serde_json::to_value(engine.bus.port_errors()).unwrap_or(Value::Null));
    if !connected.connected {
        result.insert("logs".into(), json!(logs.lock().map(|g| g.clone()).unwrap_or_default()));
        emit_json(&Value::Object(result), output, "setpoint-check.json", true);
        return 1;
    }
    let snaps: BTreeMap<String, DeviceSnapshot> = engine.poll_all().into_iter().map(|s| (s.device_id.clone(), s)).collect();
    for device in &cfg.devices {
        let mut row = Map::new();
        row.insert("device".into(), json!(device.id));
        match snaps.get(&device.id) {
            Some(snap) if snap.online => {
                let before = snap.setpoint.unwrap_or(0.0);
                let (ok, message) = engine.manual_setpoint(&device.id, before);
                std::thread::sleep(std::time::Duration::from_millis(350));
                let after = engine.poll_all().into_iter().find(|s| s.device_id == device.id);
                let readback = after.and_then(|s| s.setpoint);
                row.insert("unit_id".into(), json!(device.unit_id));
                row.insert("online".into(), json!(true));
                row.insert("before".into(), json!(before));
                row.insert("write_ok".into(), json!(ok));
                row.insert("write_message".into(), json!(message));
                row.insert("readback".into(), json!(readback));
                row.insert("verified".into(), json!(readback.map(|r| (r - before).abs() < 0.05).unwrap_or(false)));
            }
            other => {
                row.insert("online".into(), json!(false));
                row.insert("error".into(), json!(other.map(|s| s.error.clone()).unwrap_or_default()));
            }
        }
        if let Some(arr) = result.get_mut("devices").and_then(|v| v.as_array_mut()) { arr.push(Value::Object(row)); }
    }
    engine.disconnect();
    std::thread::sleep(std::time::Duration::from_millis(1200));
    let second = engine.connect();
    let mut reconnect = Map::new();
    reconnect.insert("connect_ok".into(), json!(second.connected));
    reconnect.insert("message".into(), json!(second.message));
    let mut rounds: Vec<Value> = Vec::new();
    for _ in 0..3 {
        let round: Vec<Value> = engine.poll_all().into_iter().map(|s| json!({"device": s.device_id, "online": s.online, "setpoint": s.setpoint})).collect();
        rounds.push(Value::Array(round));
        std::thread::sleep(std::time::Duration::from_millis(250));
    }
    reconnect.insert("rounds".into(), Value::Array(rounds));
    result.insert("reconnect".into(), Value::Object(reconnect));
    engine.disconnect();
    result.insert("logs".into(), json!(logs.lock().map(|g| g.clone()).unwrap_or_default()));
    let any_online = result.get("devices").and_then(|v| v.as_array()).map(|a| a.iter().any(|d| d.get("online").and_then(|v| v.as_bool()).unwrap_or(false))).unwrap_or(false);
    emit_json(&Value::Object(result), output, "setpoint-check.json", true);
    if any_online { 0 } else { 2 }
}

fn round4_list(frame: &Frame) -> Vec<serde_json::Number> {
    frame.numeric.iter().filter_map(|v| serde_json::Number::from_f64((v * 10000.0).round() / 10000.0)).collect()
}

fn residual_check_mode(config_file: Option<&str>, output: Option<&str>, gas_device: &str, gas_name: &str) -> i32 {
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let label = match config_file { Some(c) => c.to_string(), None => config_path().to_string_lossy().to_string() };
    let mut result = Map::new();
    result.insert("app".into(), json!("AlicatFlowConsole"));
    result.insert("mode".into(), json!("residual-check"));
    result.insert("time".into(), json!(iso_now()));
    result.insert("config".into(), json!(label));
    result.insert("devices".into(), json!([]));
    let mut bus = AlicatBus::new(cfg.clone(), None, false);
    let ascii_ports: std::collections::BTreeSet<String> = cfg.ports.iter().filter(|p| p.protocol.to_lowercase() == "ascii").map(|p| p.id.clone()).collect();
    if let Err(e) = bus.connect() { result.insert("connect_error".into(), json!(e.to_string())); }
    let does_gas = !gas_device.is_empty() && !gas_name.is_empty();
    for device in cfg.devices.iter().filter(|d| d.enabled && ascii_ports.contains(&d.port_id)) {
        let mut row = Map::new();
        row.insert("device".into(), json!(device.id));
        row.insert("unit".into(), json!(device.unit_id));
        let mut dev = device.clone();
        let mut fail: Option<String> = None;
        let mut dialect = String::new();
        match bus.detect_setpoint_dialect(&dev) { d => { dialect = d; } }
        dev.setpoint_mode = dialect.clone();
        row.insert("dialect".into(), json!(dialect));
        let run: Result<(), String> = (|| {
            let before = bus.poll_device(&dev).map_err(|e| e.to_string())?;
            row.insert("before".into(), json!(round4_list(&before)));
            bus.set_setpoint(&dev, 0.0).map_err(|e| e.to_string())?;
            let zeroed = bus.poll_device(&dev).map_err(|e| e.to_string())?;
            row.insert("zeroed".into(), json!(round4_list(&zeroed)));
            if !does_gas {
                let flow_reply = bus.tare_device(&dev).map_err(|e| e.to_string())?;
                let after_flow = bus.poll_device(&dev).map_err(|e| e.to_string())?;
                let total_unchanged = match (after_flow.numeric.last(), before.numeric.last()) { (Some(a), Some(b)) => (a - b).abs() < 1e-9, _ => false };
                row.insert("flow_tare".into(), json!({"reply": flow_reply, "numeric": round4_list(&after_flow), "total_unchanged": total_unchanged}));
            }
            if does_gas && dev.id == gas_device {
                let old = dev.gas.clone();
                bus.set_gas(&dev, gas_name).map_err(|e| e.to_string())?;
                let written = bus.poll_device(&dev).map_err(|e| e.to_string())?;
                row.insert("gas_write".into(), json!({"target": gas_name, "frame_gas": written.gas}));
                bus.set_gas(&dev, &old).map_err(|e| e.to_string())?;
                let restored = bus.poll_device(&dev).map_err(|e| e.to_string())?;
                row.insert("gas_restore".into(), json!({"target": old, "frame_gas": restored.gas}));
            }
            Ok(())
        })();
        if let Err(e) = run { fail = Some(e); }
        match fail { Some(e) => { row.insert("error".into(), json!(e)); } None => { row.insert("ok".into(), json!(true)); } }
        if let Some(arr) = result.get_mut("devices").and_then(|v| v.as_array_mut()) { arr.push(Value::Object(row)); }
    }
    bus.disconnect();
    let any_ok = result.get("devices").and_then(|v| v.as_array()).map(|a| a.iter().any(|d| d.get("ok").and_then(|v| v.as_bool()).unwrap_or(false))).unwrap_or(false);
    let value = Value::Object(result);
    let text = serde_json::to_string_pretty(&value).unwrap_or_else(|_| "{}".into());
    let path = match output { Some(o) => PathBuf::from(o), None => app_data_dir().join("logs").join("residual-check.json") };
    if let Some(parent) = path.parent() { let _ = std::fs::create_dir_all(parent); }
    let mut tmp_os = path.as_os_str().to_os_string(); tmp_os.push(".tmp");
    let tmp = PathBuf::from(tmp_os);
    if std::fs::write(&tmp, text.as_bytes()).is_ok() { let _ = std::fs::rename(&tmp, &path); }
    println!("{text}");
    if any_ok { 0 } else { 2 }
}

fn not_yet(mode: &str, phase: &str) -> i32 {
    eprintln!("{mode} 尚未在 Rust 版实现（计划在 {phase}）；参见 docs/RUST-REWRITE-PLAN.md。");
    2
}

/// Offscreen render (same paint code as the window) for --snapshot / --screenshot / --ui-smoke.
fn snapshot_mode(args: &Args, output: &str) -> i32 {
    let mut state = match ui::UiState::from_config_file(args.config.as_deref(), args.demo, args.read_only) {
        Ok(state) => state,
        Err(e) => { eprintln!("{e}"); return 2; }
    };
    if args.demo {
        state = ui::UiState::demo_from_config(state.cfg.clone(), state.config_label.clone(), args.read_only, true);
    }
    if let Some(path) = args.excel.as_deref() { state.load_workbook(path); }
    state.poll_now();
    let mut view = ui::MainView::new(state);
    // snapshot/--ui-smoke stay deterministic at 1.0 unless the caller explicitly passes --ui-scale
    // (the saved config scale is applied by the GUI entry point, not by the offscreen snapshot tool).
    let scale = match args.ui_scale { Some(s) if s.is_finite() && s > 0.0 => s, _ => 1.0 };
    view.ui_scale = scale;
    match ui::render_offscreen(view, 1400.0 * scale, 860.0 * scale) {
        Ok(image) => {
            let path = Path::new(output);
            if let Some(parent) = path.parent() { if !parent.as_os_str().is_empty() { let _ = std::fs::create_dir_all(parent); } }
            match image.save(path) {
                Ok(()) => { println!("已保存离屏快照：{output}"); 0 }
                Err(e) => { eprintln!("保存快照失败：{e}"); 1 }
            }
        }
        Err(e) => { eprintln!("离屏渲染失败：{e}"); 1 }
    }
}

/// The window/taskbar icon: the largest PNG frame inside assets/alicat.ico (7 PNG frames, 16..256).
fn app_icon() -> Option<egui::IconData> {
    const ICO: &[u8] = include_bytes!("../../../../assets/alicat.ico");
    let png = ico_largest_png(ICO)?;
    let img = image::load_from_memory_with_format(png, image::ImageFormat::Png).ok()?.to_rgba8();
    let (width, height) = img.dimensions();
    Some(egui::IconData { rgba: img.into_raw(), width, height })
}

/// Directory of the ICO file: pick the PNG-encoded frame with the largest width.
fn ico_largest_png(ico: &[u8]) -> Option<&[u8]> {
    if ico.len() < 6 { return None; }
    let count = u16::from_le_bytes([ico[4], ico[5]]) as usize;
    let mut best: Option<(u32, &[u8])> = None;
    for i in 0..count {
        let e = 6 + i * 16;
        if e + 16 > ico.len() { break; }
        let w = if ico[e] == 0 { 256 } else { ico[e] as u32 };
        let len = u32::from_le_bytes([ico[e + 8], ico[e + 9], ico[e + 10], ico[e + 11]]) as usize;
        let off = u32::from_le_bytes([ico[e + 12], ico[e + 13], ico[e + 14], ico[e + 15]]) as usize;
        let in_bounds = off.checked_add(len).map(|end| end <= ico.len()).unwrap_or(false);
        if in_bounds && &ico[off..off + 8] == b"\x89PNG\r\n\x1a\n" {
            if best.map(|(bw, _)| w > bw).unwrap_or(true) { best = Some((w, &ico[off..off + len])); }
        }
    }
    best.map(|(_, png)| png)
}

/// shell32!SetCurrentProcessExplicitAppUserModelID("Alicat.ManifoldVision"): lets the Windows
/// taskbar group this process under the app's own identity instead of the host used to launch it.
#[cfg(windows)]
fn set_app_user_model_id() {
    #[link(name = "shell32")]
    unsafe extern "system" { fn SetCurrentProcessExplicitAppUserModelID(app_id: *const u16) -> i32; }
    let id: Vec<u16> = "Alicat.ManifoldVision".encode_utf16().chain(std::iter::once(0)).collect();
    unsafe { SetCurrentProcessExplicitAppUserModelID(id.as_ptr()); }
}
#[cfg(not(windows))]
fn set_app_user_model_id() {}

/// Python app._logical_desktop_width: GetSystemMetrics(0) * 96 / max(96, GetDpiForSystem());
/// falls back to 1920 on non-Windows or an invalid metric (which resolves auto to 1.0).
#[cfg(windows)]
fn logical_desktop_width() -> f64 {
    #[link(name = "user32")]
    unsafe extern "system" { fn GetSystemMetrics(nindex: i32) -> i32; fn GetDpiForSystem() -> u32; }
    let width = unsafe { GetSystemMetrics(0) } as f64;
    let dpi = unsafe { GetDpiForSystem() } as f64;
    if width > 0.0 && dpi.is_finite() && dpi > 0.0 { width * 96.0 / dpi.max(96.0) } else { 1920.0 }
}
#[cfg(not(windows))]
fn logical_desktop_width() -> f64 { 1920.0 }

/// Python main_window._init_window_geometry reads QGuiApplication.primaryScreen().availableGeometry(): on
/// Windows the work area (desktop minus taskbar and app bars). SystemParametersInfoW(SPI_GETWORKAREA) returns
/// physical pixels; they become logical points with the same 96 / max(96, GetDpiForSystem()) factor as
/// logical_desktop_width. If the call fails the full logical desktop is used; non-Windows has a nominal
/// 1920×1080 logical area (the GUI is a Windows deliverable).
#[cfg(windows)]
fn logical_work_area() -> (f64, f64, f64, f64) {
    #[repr(C)]
    struct Rect { left: i32, top: i32, right: i32, bottom: i32 }
    #[link(name = "user32")]
    unsafe extern "system" {
        fn SystemParametersInfoW(action: u32, param: u32, pv: *mut Rect, win_ini: u32) -> i32;
        fn GetSystemMetrics(nindex: i32) -> i32;
        fn GetDpiForSystem() -> u32;
    }
    let mut r = Rect { left: 0, top: 0, right: 0, bottom: 0 };
    let ok = unsafe { SystemParametersInfoW(0x0030, 0, &mut r as *mut Rect, 0) };
    let dpi = unsafe { GetDpiForSystem() } as f64;
    let k = if dpi.is_finite() && dpi > 0.0 { 96.0 / dpi.max(96.0) } else { 1.0 };
    if ok != 0 && r.right > r.left && r.bottom > r.top {
        return (r.left as f64 * k, r.top as f64 * k, (r.right - r.left) as f64 * k, (r.bottom - r.top) as f64 * k);
    }
    let width = unsafe { GetSystemMetrics(0) } as f64;
    let height = unsafe { GetSystemMetrics(1) } as f64;
    if width > 0.0 && height > 0.0 { (0.0, 0.0, width * k, height * k) } else { (0.0, 0.0, 1920.0, 1080.0) }
}
#[cfg(not(windows))]
fn logical_work_area() -> (f64, f64, f64, f64) { (0.0, 0.0, logical_desktop_width(), 1080.0) }

fn run_gui(demo: bool, read_only: bool, config: Option<&str>, excel: Option<&str>, control_port: i64, ui_scale: Option<f32>) -> Result<i32, Box<dyn std::error::Error>> {
    let data_dir = alicat_core::config::app_data_dir();
    let state = ui::UiState::from_config_file(config, demo, read_only).map_err(|e| -> Box<dyn std::error::Error> { e.into() })?;
    // One console per machine (demo mode is exempt, like the reference).
    let _lock = if demo { None } else {
        match alicat_core::startup::acquire_instance_lock(&data_dir, 5.0) {
            Ok(lock) => Some(lock),
            Err(message) => { eprintln!("{message}"); return Ok(2); }
        }
    };
    // Start the I/O daemon before the window exists (non-demo only); failure falls back to direct serial.
    if !demo && state.cfg.io_daemon {
        let cfg_path = config.map(PathBuf::from).or_else(|| { let p = PathBuf::from(&state.config_label); if p.extension().map(|e| e == "json").unwrap_or(false) { Some(p) } else { None } });
        let _ = alicat_core::daemon_boot::prepare_daemon_for_connect(&state.cfg, cfg_path.as_deref(), None, &mut |m| eprintln!("{m}"));
    }
    let (running_guard, recovered) = alicat_core::startup::mark_session_running(&data_dir);
    let mut state = if demo {
        ui::UiState::demo_from_config(state.cfg.clone(), state.config_label.clone(), read_only, true)
    } else { state };
    if let Some(path) = excel { state.load_workbook(path); }
    // Loopback control port (opt-in; 127.0.0.1 only). The server thread talks to the UI via the bridge.
    let mut control_server: Option<alicat_core::control_port::ControlServer> = None;
    if control_port > 0 {
        let port = if control_port > 65535 { 65535 } else { control_port as u16 };
        let bridge = std::sync::Arc::new(std::sync::Mutex::new(ui::state::ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
        state.attach_bridge(bridge.clone());
        let host: std::sync::Arc<std::sync::Mutex<dyn alicat_core::control_port::ControlHost>> = bridge;
        match alicat_core::control_port::ControlServer::start(host, port) {
            Ok(server) => control_server = Some(server),
            Err(e) => { eprintln!("{e}"); state.push_log("ERROR", format!("控制口启动失败：{e}")); }
        }
    }
    let mut view = ui::MainView::new(state);
    // Python relaunch.restart_application re-runs the same command line (sys.argv[1:], cwd) after unlocking: the
    // 「需要重启」 message box's 重启 button sets this flag; run_gui spawns the new process after eframe returns.
    let relaunch_flag = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
    view.relaunch_signal = Some(relaunch_flag.clone());
    // app.py 530–537: the previous run's session.running marker was found → window._recovered_run = True; the first
    // visible paint then schedules main_window._announce_recovery (_later(1200) from showEvent, 800–809): WARN +
    // 8 s warn toast 「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」, once.
    view.recovered_run = recovered;
    // main_window.__init__: `if demo or (cfg.ui_scan_confirmed and cfg.devices): _later(250, self.connect_clicked)`
    // — a real profile confirmed by a scan reconnects by itself shortly after launch; demo already connected in
    // demo_from_config(autoconnect = true) above. The timer is fired by MainView::paint (tick_startup_connect).
    if !demo && ui::state::startup_connect_wanted(&view.state.cfg) {
        view.startup_connect_at = Some(std::time::Instant::now() + std::time::Duration::from_millis(ui::state::STARTUP_CONNECT_DELAY_MS));
    }
    // session.json: the session folder describes itself for a later reader (app.py _write_session_meta)
    view.state.write_session_meta();
    // Python app._apply_configured_scale runs before QApplication: manual → cfg.ui_scale, auto →
    // logical desktop width / 1920, snapped to UI_SCALE_CHOICES. Rust-only --ui-scale still overrides.
    // (egui applies the factor once in MainView::ensure_boot; the window size follows the layout rules below.)
    let startup_scale = ui::effective_ui_scale(ui_scale, &view.state.cfg, logical_desktop_width());
    view.ui_scale = startup_scale;
    // main_window._restore_layout 5484–5510: without saved window geometry the first launch opens at the minimum
    // size and defaults to the grid view unless the operator saved a manual choice (persist=False: the config
    // file is not rewritten, only cfg.ui_view_mode in memory follows like Python's _set_view_mode).
    // cfg.ui_window_geometry is either a Rust record "rust:WxH@X,Y" (written on exit by save_layout_on_exit) or
    // a Qt saveGeometry() base64 blob from the Python build: any non-empty value counts as "saved" for the view
    // default; only the Rust record restores the rectangle (window_layout_with_saved). A Qt blob opens at the
    // clamped design size, centred (see ui::layout_rules).
    let raw_geometry = view.state.cfg.ui_window_geometry.trim().to_string();
    let has_saved_geometry = !raw_geometry.is_empty();
    ui::layout_rules::apply_restore_default_view(&mut view.state, has_saved_geometry);
    // main_window._init_window_geometry 688–710: design 1380×900 clamped to the primary screen's available
    // geometry (the Windows work area), minimum 1120×700 clamped the same way, window centred on that area;
    // R288 (#1 user review): first launch keeps the clamped design size (1380×900) instead of shrinking to the 1120×700 minimum;
    // a Rust-recorded rectangle is restored inside the work area instead.
    let (wx, wy, ww, wh) = logical_work_area();
    let saved_window = ui::layout_rules::parse_window_geometry(&raw_geometry);
    let wl = ui::layout_rules::window_layout_with_saved(has_saved_geometry, saved_window, wx as f32, wy as f32, ww as f32, wh as f32);
    // main_window._restore_layout also restores the QSplitter state. A Rust record "rust:<px>" is the right
    // device column width and counts as a hand-set splitter width (Python sets _splitter_dragged = True); it is
    // clamped every frame by right_panel_width. A Qt blob / empty value keeps the legacy fraction layout.
    view.split_right_width = ui::layout_rules::parse_splitter_width(&view.state.cfg.ui_splitter_state);
    // brief startup splash before the main window content (see ui/startup_splash.py)
    view.splash_until = Some(std::time::Instant::now() + std::time::Duration::from_millis(view.splash_total_ms));
    // Windows identifies the process by an explicit AppUserModelID so the taskbar button belongs to
    // the app itself (its icon is the window icon below; Explorer/start-menu entries get theirs
    // from the icon resource embedded by build.rs).
    set_app_user_model_id();
    let mut viewport = egui::ViewportBuilder::default()
        .with_title(APP_NAME)
        .with_inner_size([wl.width, wl.height])
        .with_min_inner_size([wl.min_width, wl.min_height])
        .with_position([wl.x, wl.y])
        .with_decorations(false);
    // The window icons are installed by MainView::ui -> ui::taskbar_icon::force_taskbar_icon (the
    // Python reference's taskbar_icon.py: ExtractIconExW + WM_SETICON + SetClassLongPtrW). An empty
    // viewport icon keeps eframe's AppTitleIconSetter inert (it otherwise rebuilds ICON_BIG/SMALL
    // from this RGBA data every frame once the window is active and overwrote the app's icons —
    // ustc-mw 2026-12-21, REAL-ACCEPTANCE §7.11).
    viewport = viewport.with_icon(egui::IconData::default());
    let _ = app_icon();
    let options = eframe::NativeOptions { viewport, ..Default::default() };
    eframe::run_native(
        "Alicat Manifold Vision",
        options,
        Box::new(move |_cc| Ok(Box::new(view))),
    )?;
    if let Some(mut server) = control_server.take() { server.stop(); }
    drop(running_guard);
    let relaunch = relaunch_flag.load(std::sync::atomic::Ordering::SeqCst);
    // relaunch.restart_application unlocks the single-instance lock before QProcess.startDetached: release ours
    // first so the new process's acquire_instance_lock does not have to wait for this one to exit.
    drop(_lock);
    if relaunch {
        match spawn_relaunch() {
            Ok(_) => {}
            Err(e) => eprintln!("重启失败：{e}"),
        }
    }
    Ok(0)
}

/// relaunch.restart_application (relaunch.py): unlock, QProcess.startDetached(sys.executable, sys.argv[1:],
/// os.getcwd()), quit 150 ms later. Rust spawns the current executable again with the same arguments and working
/// directory, detached (DETACHED_PROCESS on Windows: no console of its own, independent of this process's exit),
/// then run_gui returns 0 and the process ends. Used only by the interactive GUI entry point.
fn spawn_relaunch() -> std::io::Result<std::process::Child> {
    let exe = std::env::current_exe()?;
    let args = ui::relaunch_args_from(std::env::args_os());
    let mut cmd = std::process::Command::new(exe);
    cmd.args(args);
    if let Ok(cwd) = std::env::current_dir() { cmd.current_dir(cwd); }
    cmd.stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0000_0008);
    }
    cmd.spawn()
}

// ============================================================ Modbus bench checks (P5)

fn modbus_config_label(config_file: Option<&str>) -> String {
    config_file.map(|s| s.to_string()).unwrap_or_else(|| config_path().to_string_lossy().to_string())
}

/// Read-only Modbus RTU verification on the real bus (port of tools/bench_check.py modbus_probe).
fn modbus_probe_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    use alicat_core::modbus::FloatPair;
    use alicat_core::modbus_bus::{ModbusBus, READING_COUNT, READING_INFO_STRIDE, REG_FW_MAJOR, REG_READINGS, REG_READING_INFO, REG_SETPOINT, REG_STATUS};
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let mut ports: Vec<Value> = Vec::new();
    for port_cfg in &cfg.ports {
        if !port_cfg.protocol.eq_ignore_ascii_case("modbus") {
            ports.push(json!({"port_id": port_cfg.id, "port": port_cfg.port, "skipped": "protocol is ascii"}));
            continue;
        }
        let mut bus = ModbusBus::new(cfg.clone(), false);
        let mut slaves: Vec<Value> = Vec::new();
        for index in 1..=26u8 {
            let probe = DeviceConfig { id: "probe".into(), label: "probe".into(), gas: String::new(), port_id: port_cfg.id.clone(), unit_id: ((b'A' + index - 1) as char).to_string(), ..DeviceConfig::default() };
            let fw = match bus.read_registers(&probe, REG_FW_MAJOR, 4) { Ok(v) => v, Err(_) => continue };
            let mut row = serde_json::Map::new();
            row.insert("slave".into(), json!(index));
            row.insert("unit".into(), json!(probe.unit_id));
            row.insert("firmware".into(), json!(format!("{}v{:02}", fw[0], fw[1])));
            match bus.read_registers(&probe, REG_READINGS, (READING_COUNT * 2) as u16) {
                Ok(regs) => { let vals: Vec<f32> = (0..READING_COUNT).map(|i| FloatPair { high: regs[i * 2], low: regs[i * 2 + 1] }.value()).collect(); row.insert("readings".into(), json!(vals)); }
                Err(e) => { row.insert("readings_error".into(), json!(e.to_string())); }
            }
            let types: Result<Vec<u16>, alicat_core::error::CoreError> = (0..READING_COUNT).map(|i| bus.read_registers(&probe, REG_READING_INFO + (READING_INFO_STRIDE * i) as u16, 1).map(|r| r[0])).collect();
            match types { Ok(t) => { row.insert("types".into(), json!(t)); } Err(e) => { row.insert("types_error".into(), json!(e.to_string())); } }
            let pair: Result<(Vec<u16>, Vec<u16>), alicat_core::error::CoreError> = (|| { let sp = bus.read_registers(&probe, REG_SETPOINT, 2)?; let st = bus.read_registers(&probe, REG_STATUS, 2)?; Ok((sp, st)) })();
            match pair { Ok((sp, st)) => { row.insert("setpoint_regs".into(), json!(sp)); row.insert("status_regs".into(), json!(st)); } Err(e) => { row.insert("status_error".into(), json!(e.to_string())); } }
            slaves.push(Value::Object(row));
        }
        bus.disconnect();
        ports.push(json!({"port_id": port_cfg.id, "port": port_cfg.port, "slaves": slaves}));
    }
    let result = json!({"app": "AlicatFlowConsole", "mode": "modbus-probe", "time": iso_now(), "config": modbus_config_label(config_file), "ports": ports});
    let _ = emit_json(&result, output, "modbus-probe.json", false);
    0
}

/// Write the current Modbus setpoint back (same value), verify readback.
fn modbus_setpoint_check_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    use alicat_core::modbus_bus::ModbusBus;
    use std::collections::BTreeSet;
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let modbus_ports: BTreeSet<String> = cfg.ports.iter().filter(|p| p.protocol.eq_ignore_ascii_case("modbus")).map(|p| p.id.clone()).collect();
    let mut bus = ModbusBus::new(cfg.clone(), false);
    let mut devices: Vec<Value> = Vec::new();
    let mut any_verified = false;
    for device in &cfg.devices {
        if !device.enabled || !modbus_ports.contains(&device.port_id) { continue; }
        let mut row = serde_json::Map::new();
        row.insert("device".into(), json!(device.id)); row.insert("unit_id".into(), json!(device.unit_id));
        let attempt: Result<(f64, f64, bool), alicat_core::error::CoreError> = (|| {
            let before = bus.poll_device(device)?.numeric[4];
            bus.set_setpoint(device, before)?;
            let after = bus.poll_device(device)?.numeric[4];
            Ok((before, after, (after - before).abs() < 0.05))
        })();
        match attempt {
            Ok((before, after, verified)) => { row.insert("before".into(), json!(before)); row.insert("readback".into(), json!(after)); row.insert("verified".into(), json!(verified)); any_verified |= verified; }
            Err(e) => { row.insert("error".into(), json!(e.to_string())); }
        }
        devices.push(Value::Object(row));
    }
    bus.disconnect();
    let result = json!({"app": "AlicatFlowConsole", "mode": "modbus-setpoint-check", "time": iso_now(), "config": modbus_config_label(config_file), "devices": devices});
    let _ = emit_json(&result, output, "modbus-setpoint-check.json", false);
    if any_verified { 0 } else { 2 }
}

/// Exercise the Modbus Hold Valve command (close, then cancel).
fn modbus_hold_check_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    use alicat_core::modbus_bus::ModbusBus;
    use std::collections::BTreeSet;
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let modbus_ports: BTreeSet<String> = cfg.ports.iter().filter(|p| p.protocol.eq_ignore_ascii_case("modbus")).map(|p| p.id.clone()).collect();
    let mut bus = ModbusBus::new(cfg.clone(), false);
    let mut devices: Vec<Value> = Vec::new();
    let mut any_ok = false;
    for device in &cfg.devices {
        if !device.enabled || !modbus_ports.contains(&device.port_id) { continue; }
        let mut row = serde_json::Map::new();
        row.insert("device".into(), json!(device.id)); row.insert("unit_id".into(), json!(device.unit_id));
        let attempt: Result<Value, alicat_core::error::CoreError> = (|| {
            let before = bus.poll_device(device)?;
            let snap = |f: &alicat_core::model::Frame| json!({"flow": f.numeric[3], "setpoint": f.numeric[4], "status": f.status.clone()});
            let before_v = snap(&before);
            bus.hold_closed(device)?;
            let held = bus.poll_device(device)?;
            let held_v = snap(&held);
            bus.cancel_hold(device)?;
            let after = bus.poll_device(device)?;
            let after_v = snap(&after);
            Ok(json!({"before": before_v, "held": held_v, "after": after_v, "ok": true}))
        })();
        match attempt {
            Ok(Value::Object(map)) => { for (k, v) in map { row.insert(k, v); } any_ok = true; }
            Ok(_) => {}
            Err(e) => { row.insert("error".into(), json!(e.to_string())); }
        }
        devices.push(Value::Object(row));
    }
    bus.disconnect();
    let result = json!({"app": "AlicatFlowConsole", "mode": "modbus-hold-check", "time": iso_now(), "config": modbus_config_label(config_file), "devices": devices});
    let _ = emit_json(&result, output, "modbus-hold-check.json", false);
    if any_ok { 0 } else { 2 }
}

/// H5: Modbus tare (command 4, arg 1) with a before/after read-back.
fn modbus_tare_check_mode(config_file: Option<&str>, output: Option<&str>) -> i32 {
    use alicat_core::modbus_bus::ModbusBus;
    use std::collections::BTreeSet;
    let cfg = match load_config(config_file.map(Path::new)) { Ok(c) => c, Err(e) => { eprintln!("{e}"); return 1; } };
    let modbus_ports: BTreeSet<String> = cfg.ports.iter().filter(|p| p.protocol.eq_ignore_ascii_case("modbus")).map(|p| p.id.clone()).collect();
    let mut bus = ModbusBus::new(cfg.clone(), false);
    let mut devices: Vec<Value> = Vec::new();
    let mut any_ok = false;
    for device in &cfg.devices {
        if !device.enabled || !modbus_ports.contains(&device.port_id) { continue; }
        let mut row = serde_json::Map::new();
        row.insert("device".into(), json!(device.id)); row.insert("unit".into(), json!(device.unit_id));
        let attempt: Result<(Vec<f64>, Vec<f64>), alicat_core::error::CoreError> = (|| {
            let before = bus.poll_device(device)?;
            let before_v: Vec<f64> = before.numeric.iter().map(|v| (v * 10000.0).round() / 10000.0).collect();
            bus.tare_device(device)?;
            std::thread::sleep(std::time::Duration::from_secs(2));
            let after = bus.poll_device(device)?;
            let after_v: Vec<f64> = after.numeric.iter().map(|v| (v * 10000.0).round() / 10000.0).collect();
            Ok((before_v, after_v))
        })();
        match attempt { Ok((b, a)) => { row.insert("before".into(), json!(b)); row.insert("after".into(), json!(a)); row.insert("ok".into(), json!(true)); any_ok = true; } Err(e) => { row.insert("error".into(), json!(e.to_string())); } }
        devices.push(Value::Object(row));
    }
    bus.disconnect();
    let result = json!({"app": "AlicatFlowConsole", "mode": "modbus-tare-check", "time": iso_now(), "config": modbus_config_label(config_file), "devices": devices});
    let _ = emit_json(&result, output, "modbus-tare-check.json", false);
    if any_ok { 0 } else { 2 }
}

fn main() {
    let args = Args::parse();
    let code = if args.gas_catalogue {
        gas_catalogue_mode(args.output.as_deref())
    } else if args.port_report {
        port_report_mode(args.config.as_deref(), args.port_report_json)
    } else if args.scan {
        scan_hardware(args.config.as_deref(), args.output.as_deref())
    } else if args.daemon {
        let port = if args.daemon_port > 0 { args.daemon_port as u16 } else { alicat_core::daemon::DEFAULT_PORT };
        alicat_core::daemon::main_loop(args.config.as_deref().map(Path::new), args.demo, args.read_only, port, 200)
    } else if args.self_test {
        self_test_mode(args.config.as_deref(), args.excel.as_deref(), args.output.as_deref())
    } else if args.probe_hardware {
        probe_hardware_mode(args.config.as_deref(), args.output.as_deref(), args.samples, args.interval_ms, args.excel.as_deref(), args.demo)
    } else if args.residual_check {
        residual_check_mode(args.config.as_deref(), args.output.as_deref(), &args.gas_device, &args.gas_name)
    } else if args.setpoint_check {
        setpoint_check_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.link_check {
        link_check_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.link_check_live {
        link_check_live_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.link_watch {
        link_watch_mode(args.config.as_deref(), args.watch_seconds, args.output.as_deref())
    } else if args.stream_probe.is_some() {
        alicat_core::stream_probe::run_stream_probe(args.config.as_deref().map(Path::new), args.stream_probe.as_deref().unwrap_or(""))
    } else if args.modbus_probe {
        modbus_probe_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.modbus_tare_check {
        modbus_tare_check_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.modbus_hold_check {
        modbus_hold_check_mode(args.config.as_deref(), args.output.as_deref())
    } else if args.modbus_setpoint_check {
        modbus_setpoint_check_mode(args.config.as_deref(), args.output.as_deref())
    } else if let Some(path) = args.snapshot.as_deref().or(args.screenshot.as_deref()) {
        snapshot_mode(&args, path)
    } else if args.ui_smoke {
        match args.ui_smoke_output.clone() {
            Some(path) => snapshot_mode(&args, &path),
            None => {
                let path = std::env::temp_dir().join(format!("alicat-ui-smoke-{}.png", std::process::id()));
                let code = snapshot_mode(&args, &path.to_string_lossy());
                let _ = std::fs::remove_file(&path);
                code
            }
        }
    } else if args.hover_verify.is_some() {
        not_yet("--hover-verify", "P4d/P5")
    } else {
        match run_gui(args.demo, args.read_only, args.config.as_deref(), args.excel.as_deref(), args.control_port, args.ui_scale) {
            Ok(code) => code,
            Err(e) => { eprintln!("GUI 启动失败：{e}"); 1 }
        }
    };
    std::process::exit(code);
}
