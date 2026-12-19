//! AlicatFlowConsole entry point (Rust rewrite).
//!
//! P1 wires the read-only diagnostic CLI modes (gas catalogue, port report, scan).
//! P2/P5 wire the bench/diagnostic modes; P3 the daemon; P4 the real egui UI.

use alicat_core::config::{config_path, load_config, APP_NAME};
use alicat_core::{bus::AlicatBus, gases, portinfo, protocol};
use alicat_core::model::{AppConfig, DeviceConfig, PortConfig};
use clap::Parser;
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::path::Path;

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

fn not_yet(mode: &str, phase: &str) -> i32 {
    eprintln!("{mode} 尚未在 Rust 版实现（计划在 {phase}）；参见 docs/RUST-REWRITE-PLAN.md。");
    2
}

struct SkeletonApp { demo: bool }

impl eframe::App for SkeletonApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        egui::CentralPanel::default().show(ui, |ui| {
            ui.heading(alicat_core::APP_NAME);
            ui.label(format!(
                "Rust rewrite skeleton {} — UI parity work starts in P4{}",
                alicat_core::version_label(),
                if self.demo { " (demo)" } else { "" }
            ));
        });
    }
}

fn run_gui(demo: bool) -> Result<(), Box<dyn std::error::Error>> {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title(APP_NAME)
            .with_inner_size([1120.0, 700.0]),
        ..Default::default()
    };
    eframe::run_native(
        "Alicat Manifold Vision",
        options,
        Box::new(move |_cc| Ok(Box::new(SkeletonApp { demo }))),
    )?;
    Ok(())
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
        println!("alicatd skeleton {} (daemon loop lands in P3)", alicat_core::APP_VERSION);
        0
    } else if args.self_test {
        not_yet("--self-test", "P2")
    } else if args.probe_hardware {
        not_yet("--probe-hardware", "P2")
    } else if args.residual_check {
        not_yet("--residual-check", "P2")
    } else if args.setpoint_check {
        not_yet("--setpoint-check", "P2")
    } else if args.link_check || args.link_check_live {
        not_yet("--link-check", "P2")
    } else if args.link_watch {
        not_yet("--link-watch", "P2")
    } else if args.stream_probe.is_some() {
        not_yet("--stream-probe", "P2")
    } else if args.modbus_probe || args.modbus_tare_check || args.modbus_hold_check || args.modbus_setpoint_check {
        not_yet("--modbus-*", "P5")
    } else if args.screenshot.is_some() || args.snapshot.is_some() || args.ui_smoke || args.hover_verify.is_some() {
        not_yet("UI diagnostic flags", "P4")
    } else {
        match run_gui(args.demo) {
            Ok(()) => 0,
            Err(e) => { eprintln!("GUI 启动失败：{e}"); 1 }
        }
    };
    std::process::exit(code);
}
