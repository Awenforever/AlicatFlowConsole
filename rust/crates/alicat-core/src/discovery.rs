//! Independent, read-only Alicat discovery and connection planning.
//! Port of alicat_console/discovery.py (Qt worker removed: the UI spawns a thread).

use crate::model::{AppConfig, PortConfig};
use crate::protocol::*;
use crate::transport::{list_serial_port_info, PortInfo, SerialTransport};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::time::Duration;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct DiscoveredDevice {
    pub port: String,
    pub description: String,
    pub unit_id: String,
    pub gas: String,
    pub pressure: Option<f64>,
    pub temperature: Option<f64>,
    pub mass_flow: Option<f64>,
    pub setpoint: Option<f64>,
    pub status: Vec<String>,
    pub firmware: String,
    pub control: String,
    pub manufacturer: String,
    pub setpoint_raw: String,
    /// Never taken from LS: a scanned device arrives with no confirmed range.
    pub full_scale: Option<f64>,
    pub unit: String,
    pub decimals: i64,
    pub raw: String,
    pub selected: bool,
    pub connected: bool,
}
impl Default for DiscoveredDevice {
    fn default() -> Self {
        Self {
            port: String::new(), description: String::new(), unit_id: String::new(), gas: String::new(),
            pressure: None, temperature: None, mass_flow: None, setpoint: None, status: Vec::new(),
            firmware: String::new(), control: String::new(), manufacturer: String::new(),
            setpoint_raw: String::new(), full_scale: None, unit: String::new(), decimals: 4,
            raw: String::new(), selected: true, connected: false,
        }
    }
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct DiscoveryResult {
    pub devices: Vec<DiscoveredDevice>,
    pub ports: Vec<PortInfo>,
    pub issues: Vec<String>,
}

#[derive(Debug, Clone, Default)]
struct RawInfo { firmware: String, control: String, setpoint: String, manufacturer: String }

fn read_raw_info(transport: &mut SerialTransport, unit_id: &str) -> RawInfo {
    let mut info = RawInfo::default();
    let commands = [
        ("firmware", build_firmware(unit_id)),
        ("control", build_control_variable(unit_id)),
        ("setpoint", build_setpoint_query(unit_id)),
        ("manufacturer", build_manufacturer(unit_id)),
    ];
    for (key, command) in commands {
        let text = transport.transact(&command, Some(160), Some(0)).unwrap_or_default();
        match key {
            "firmware" => info.firmware = text,
            "control" => info.control = text,
            "setpoint" => info.setpoint = text,
            "manufacturer" => info.manufacturer = text,
            _ => {}
        }
    }
    info
}

/// (format code, unit text) from an LS answer, or (None, "").
/// The range is deliberately NOT taken from this field (it is a format code).
pub fn parse_ls_tail(raw: &str) -> (Option<f64>, String) {
    let tokens: Vec<&str> = raw.split_whitespace().collect();
    if tokens.len() < 4 { return (None, String::new()); }
    let unit = tokens[tokens.len() - 1].trim().to_string();
    let code = tokens[tokens.len() - 2].parse::<f64>().ok();
    (code, unit)
}

/// Baud rates to try for one port, most likely first.
pub fn candidate_bauds(cfg: &AppConfig, port: &str) -> Vec<i64> {
    let standard = [19200i64, 9600, 38400, 57600, 115200];
    let mut chosen: Vec<i64> = Vec::new();
    for port_cfg in &cfg.ports {
        let same_port = port_cfg.port.trim().to_uppercase() == port.trim().to_uppercase();
        if same_port && port_cfg.baud != 0 && !chosen.contains(&port_cfg.baud) { chosen.push(port_cfg.baud); }
    }
    for baud in standard {
        if !chosen.contains(&baud) { chosen.push(baud); }
    }
    chosen
}

/// Engineering unit from a device's ??D* table; "" when unavailable.
pub fn data_table_unit_from_device(transport: &mut SerialTransport, unit_id: &str) -> String {
    let command = build_data_frame_query(unit_id);
    let Ok(rows) = transport.transact_lines(&command, Some(1200), 44, 260) else { return String::new(); };
    let fallback = data_table_unit(&rows, "mass");
    if fallback.is_empty() || fallback == "_" { String::new() } else { fallback }
}

/// Probe Unit A-Z on one open transport; return how many responded.
pub fn probe_port(
    transport: &mut SerialTransport,
    port: &str,
    description: &str,
    result: &mut DiscoveryResult,
    stopped: &dyn Fn() -> bool,
    progress: &mut dyn FnMut(&str),
) -> usize {
    let mut found = 0usize;
    for letter in 'A'..='Z' {
        if stopped() { result.issues.push("扫描已取消。".into()); break; }
        let unit = letter.to_string();
        let line = match transport.probe(&unit, 150) {
            Ok(Some(l)) => l,
            Ok(None) => continue,
            Err(_) => continue,
        };
        let Ok(frame) = parse_frame(&line, Some(&unit), 4) else { continue; };
        if frame.numeric.is_empty() { continue; }
        let info = read_raw_info(transport, &unit);
        let (_format_code, mut unit_text) = parse_ls_tail(&info.setpoint);
        if unit_text.is_empty() { unit_text = data_table_unit_from_device(transport, &unit); }
        let decimals = infer_setpoint_decimals(&line, frame.setpoint_index as i64);
        result.devices.push(DiscoveredDevice {
            port: port.to_string(),
            description: description.to_string(),
            unit_id: unit.clone(),
            gas: frame.gas.clone(),
            pressure: frame.pressure(),
            temperature: frame.temperature(),
            mass_flow: frame.mass_flow(),
            setpoint: frame.setpoint(),
            status: frame.status.clone(),
            firmware: info.firmware,
            control: info.control,
            manufacturer: info.manufacturer,
            setpoint_raw: info.setpoint,
            full_scale: None,
            unit: unit_text,
            decimals,
            raw: line,
            selected: true,
            connected: false,
        });
        found += 1;
        progress(&format!("{} @ {}: 发现 Unit {} · {}", port, transport.cfg.baud, unit, frame.gas));
    }
    found
}

/// Probe all available serial ports A-Z without opening a control session.
pub fn scan_ports(cfg: &AppConfig, demo: bool) -> DiscoveryResult {
    scan_ports_inner(cfg, demo, &mut |_| {}, &|| false, None)
}

pub fn scan_ports_inner(
    cfg: &AppConfig,
    demo: bool,
    progress: &mut dyn FnMut(&str),
    cancelled: &dyn Fn() -> bool,
    skip_ports: Option<&BTreeSet<String>>,
) -> DiscoveryResult {
    let mut result = DiscoveryResult::default();
    let skipped: BTreeSet<String> = skip_ports.map(|s| s.iter().map(|p| p.trim().to_uppercase()).filter(|p| !p.is_empty()).collect()).unwrap_or_default();
    let stopped = || cancelled();
    if stopped() { result.issues.push("扫描已取消。".into()); return result; }
    if demo {
        for device in cfg.devices.iter().filter(|d| d.enabled) {
            if stopped() { result.issues.push("扫描已取消。".into()); return result; }
            result.devices.push(DiscoveredDevice {
                port: "DEMO".into(),
                description: "内置模拟器 · 无需串口".into(),
                unit_id: device.unit_id.clone(),
                gas: device.gas.clone(),
                pressure: Some(101.3), temperature: Some(24.0), mass_flow: Some(0.0), setpoint: Some(0.0),
                firmware: "10v05".into(), control: "mass_flow".into(),
                manufacturer: "Alicat Scientific (simulated)".into(),
                decimals: device.decimals,
                raw: format!("{} 101.3 24.0 0.000 0.000 0.000 {}", device.unit_id, device.gas),
                selected: true, connected: false,
                ..DiscoveredDevice::default()
            });
        }
        result.ports = vec![PortInfo { device: "DEMO".into(), description: "内置模拟器".into(), ..PortInfo::default() }];
        progress(&format!("模拟模式：发现 {} 台设备", result.devices.len()));
        return result;
    }
    let infos = list_serial_port_info();
    result.ports = infos.clone();
    if infos.is_empty() {
        result.issues.push("系统没有枚举到任何串口。请检查 USB/串口驱动。".into());
        return result;
    }
    let total = infos.len();
    for (port_index, info) in infos.iter().enumerate() {
        if stopped() { result.issues.push("扫描已取消。".into()); break; }
        let port = info.device.clone();
        if skipped.contains(&port.trim().to_uppercase()) { continue; }
        let bauds = candidate_bauds(cfg, &port);
        let description = [info.description.as_str(), info.manufacturer.as_str(), info.product.as_str()]
            .iter().filter(|s| !s.is_empty()).copied().collect::<Vec<_>>().join(" ").trim().to_string();
        progress(&format!("扫描 {}（{}/{}）…", port, port_index + 1, total));
        let mut baud_errors: Vec<String> = Vec::new();
        let mut found_any = false;
        for baud in &bauds {
            let port_cfg = PortConfig {
                id: format!("scan_{}", port_index + 1), port: port.clone(), baud: *baud,
                timeout_ms: 120, retries: 0, ..PortConfig::default()
            };
            let mut candidate = SerialTransport::new(port_cfg, None, true);
            if let Err(exc) = candidate.open() {
                baud_errors.push(format!("{baud} bps: {exc}"));
                continue;
            }
            if bauds.len() > 1 { progress(&format!("{port}: 以 {baud} bps 探测…")); }
            let found_here = probe_port(&mut candidate, &port, &description, &mut result, cancelled, progress);
            candidate.close();
            if found_here > 0 { found_any = true; break; }
            if stopped() { break; }
        }
        if !found_any && !stopped() {
            if !baud_errors.is_empty() && baud_errors.len() == bauds.len() {
                result.issues.push(format!("{}: {}", port, baud_errors.join("；")));
            } else {
                progress(&format!("{}: {} 个波特率均无响应", port, bauds.len()));
            }
        }
        if stopped() { result.issues.push("扫描已取消。".into()); break; }
        std::thread::sleep(Duration::from_millis(20));
    }
    result
}
