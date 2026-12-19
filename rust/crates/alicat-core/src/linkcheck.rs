//! Link-level self test: what the serial path actually does, byte by byte.
//! Port of alicat_console/linkcheck.py (read-only: passive listen + polls only).

use crate::model::PortConfig;
use crate::protocol::build_poll;
use crate::transport::{list_serial_port_info, resolve_port_name, SerialTransport};
use serde_json::{json, Value};
use serialport::{ClearBuffer, SerialPort};
use std::collections::{BTreeMap, BTreeSet};
use std::time::{Duration, Instant};

pub fn hex_bytes(data: &[u8], limit: usize) -> String {
    if data.is_empty() { return String::new(); }
    let shown = &data[..data.len().min(limit)];
    let text = shown.iter().map(|b| format!("{b:02X}")).collect::<Vec<_>>().join(" ");
    if data.len() > limit { format!("{text} …") } else { text }
}

#[derive(Debug, Clone, Default)]
pub struct PortReport {
    pub port_id: String,
    pub configured: String,
    pub resolved: String,
    pub adapter: String,
    pub opened: bool,
    pub error: String,
    pub listen_bytes: usize,
    pub listen_hex: String,
    pub polls: Vec<Value>,
    pub reused: bool,
}

impl PortReport {
    pub fn answered(&self) -> usize {
        self.polls.iter().filter(|p| p.get("bytes").and_then(|v| v.as_u64()).unwrap_or(0) > 0).count()
    }
    pub fn responded(&self) -> bool { self.answered() > 0 }
    pub fn verdict_text(&self) -> String {
        if self.responded() { return "链路正常".into(); }
        if self.listen_bytes > 0 { return "有数据但不是轮询应答（设备在主动发送？）".into(); }
        "串口可用但设备无任何回应".into()
    }
    pub fn verdict(&self) -> String {
        if !self.opened { return "串口打不开".into(); }
        let prefix = if self.reused { "复用当前连接 · " } else { "" };
        format!("{prefix}{}", self.verdict_text())
    }
}

/// Describe the adapter behind a COM name (description, VID/PID, serial).
pub fn adapter_label(port_name: &str) -> String {
    let target = port_name.trim().to_uppercase();
    for info in list_serial_port_info() {
        if info.device.trim().to_uppercase() != target { continue; }
        let mut parts: Vec<String> = Vec::new();
        if !info.description.is_empty() { parts.push(info.description.clone()); }
        if let (Some(vid), Some(pid)) = (info.vid, info.pid) { parts.push(format!("VID_{vid:04X}&PID_{pid:04X}")); }
        if !info.serial_number.is_empty() { parts.push(info.serial_number.clone()); }
        return parts.into_iter().filter(|p| !p.is_empty()).collect::<Vec<_>>().join(" · ");
    }
    String::new()
}

fn open_raw(name: &str, baud: u32, timeout_s: f64) -> Result<Box<dyn SerialPort>, String> {
    let t = timeout_s.max(0.05);
    let mut port = serialport::new(name, baud)
        .timeout(Duration::from_secs_f64(t))
        .open()
        .map_err(|e| e.to_string())?;
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);
    Ok(port)
}

fn read_available(port: &mut Box<dyn SerialPort>, sink: &mut Vec<u8>) {
    let waiting = port.bytes_to_read().unwrap_or(0) as usize;
    if waiting > 0 {
        let mut buf = vec![0u8; waiting.min(4096)];
        if let Ok(n) = port.read(&mut buf) { sink.extend_from_slice(&buf[..n]); }
    }
}

/// Open each port, listen, then poll the given units. Live transports are reused.
pub fn check_link(
    port_cfgs: &[PortConfig], units: &[String], listen_s: f64, timeout_ms: i64,
    live: Option<&mut BTreeMap<String, SerialTransport>>,
    units_by_port: Option<&BTreeMap<String, BTreeSet<String>>>,
) -> Vec<PortReport> {
    let mut reports: Vec<PortReport> = Vec::new();
    let mut live_map = live;
    for cfg in port_cfgs {
        let mut report = PortReport { port_id: cfg.id.clone(), configured: cfg.port.clone(), ..PortReport::default() };
        let live_open = live_map.as_ref().map(|m| m.get(&cfg.id).map(|t| t.is_open()).unwrap_or(false)).unwrap_or(false);
        if live_open {
            let transport = live_map.as_mut().unwrap().get_mut(&cfg.id).unwrap();
            report.reused = true;
            report.opened = true;
            report.resolved = transport.resolved_port.clone();
            report.adapter = adapter_label(&report.resolved);
            let expected = units_by_port.and_then(|m| m.get(&cfg.id));
            for unit in units {
                let mut entry = json!({"unit": unit, "bytes": 0, "hex": "", "ms": null, "error": ""});
                if let Some(exp) = expected {
                    if !exp.contains(unit) {
                        entry["not_on_this_port"] = json!(true);
                        report.polls.push(entry);
                        continue;
                    }
                }
                let started = Instant::now();
                match transport.transact(unit, None, None) {
                    Ok(line) => {
                        let ms = ((started.elapsed().as_secs_f64() * 1000.0) * 10.0).round() / 10.0;
                        entry["ms"] = json!(ms);
                        entry["bytes"] = json!(line.len() + 1);
                        let bytes = format!("{line}\r").into_bytes();
                        entry["hex"] = json!(hex_bytes(&bytes, 96));
                    }
                    Err(exc) => { entry["error"] = json!(exc.to_string()); }
                }
                report.polls.push(entry);
            }
            reports.push(report);
            continue;
        }
        let name = match resolve_port_name(cfg) {
            Ok(n) => n,
            Err(exc) => {
                report.error = format!("端口定位失败：{exc}");
                reports.push(report);
                continue;
            }
        };
        report.resolved = name.clone();
        report.adapter = adapter_label(&name);
        let baud = if cfg.baud > 0 { cfg.baud as u32 } else { 19200 };
        let t = (timeout_ms as f64 / 1000.0).max(0.05);
        let mut handle = match open_raw(&name, baud, t) {
            Ok(h) => h,
            Err(exc) => {
                report.error = exc;
                reports.push(report);
                continue;
            }
        };
        report.opened = true;
        // 1. passive listen: does anything arrive without being asked?
        let _ = handle.clear(ClearBuffer::Input);
        let deadline = Instant::now() + Duration::from_secs_f64(listen_s.max(0.2));
        let mut heard: Vec<u8> = Vec::new();
        while Instant::now() < deadline {
            read_available(&mut handle, &mut heard);
            std::thread::sleep(Duration::from_millis(50));
        }
        report.listen_bytes = heard.len();
        report.listen_hex = hex_bytes(&heard, 96);
        // Wake the line up first, then give each unit two tries.
        if let Some(first) = units.first() {
            let payload = format!("{}\r", build_poll(first));
            let _ = handle.clear(ClearBuffer::Input);
            let _ = handle.write_all(payload.as_bytes());
            let _ = handle.flush();
            std::thread::sleep(Duration::from_millis(250));
            let _ = handle.clear(ClearBuffer::Input);
        }
        // 2. poll each unit and record exactly what comes back
        for unit in units {
            let mut entry = json!({"unit": unit, "bytes": 0, "hex": "", "ms": null, "error": "", "attempts": 0});
            let started = Instant::now();
            let mut got: Vec<u8> = Vec::new();
            let payload = format!("{}\r", build_poll(unit));
            for _attempt in 0..2 {
                let _ = handle.clear(ClearBuffer::Input);
                if handle.write_all(payload.as_bytes()).is_err() || handle.flush().is_err() { break; }
                let deadline = Instant::now() + Duration::from_secs_f64((timeout_ms as f64 / 1000.0).max(0.1));
                while Instant::now() < deadline {
                    let before = got.len();
                    read_available(&mut handle, &mut got);
                    let _ = before;
                    if got.ends_with(b"\r") || got.ends_with(b"\n") { break; }
                    if got.is_empty() { std::thread::sleep(Duration::from_millis(10)); }
                }
                if !got.is_empty() { break; }
            }
            entry["bytes"] = json!(got.len());
            entry["hex"] = json!(hex_bytes(&got, 96));
            if !got.is_empty() {
                let ms = ((started.elapsed().as_secs_f64() * 1000.0) * 10.0).round() / 10.0;
                entry["ms"] = json!(ms);
            }
            report.polls.push(entry);
        }
        reports.push(report);
    }
    reports
}

/// Configured ports only: the fast question is "why is nothing answering".
pub fn link_check(cfg: &crate::model::AppConfig, live: Option<&mut BTreeMap<String, SerialTransport>>) -> Value {
    let units: Vec<String> = cfg.devices.iter().filter(|d| d.enabled && !d.unit_id.is_empty())
        .map(|d| d.unit_id.clone()).collect::<BTreeSet<_>>().into_iter().collect();
    let mut units_by_port: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for device in cfg.devices.iter().filter(|d| d.enabled && !d.port_id.is_empty() && !d.unit_id.is_empty()) {
        units_by_port.entry(device.port_id.clone()).or_default().insert(device.unit_id.clone());
    }
    let poll_units: Vec<String> = if units.is_empty() { vec!["A".to_string()] } else { units.clone() };
    let reports = check_link(&cfg.ports, &poll_units, 2.0, 800, live, Some(&units_by_port));
    let ok = reports.iter().any(|r| r.responded());
    let ports: Vec<Value> = reports.iter().map(|item| json!({
        "port_id": item.port_id, "configured": item.configured, "resolved": item.resolved,
        "adapter": item.adapter, "opened": item.opened, "reused": item.reused, "error": item.error,
        "verdict": item.verdict(), "listen_bytes": item.listen_bytes, "listen_hex": item.listen_hex,
        "polls": item.polls,
    })).collect();
    json!({"app": "AlicatFlowConsole", "mode": "link-check", "units": units, "ports": ports, "ok": ok})
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hex_formatting() {
        assert_eq!(hex_bytes(&[], 96), "");
        assert_eq!(hex_bytes(&[0x41, 0x0D], 96), "41 0D");
        let many: Vec<u8> = (0..100).map(|i| i as u8).collect();
        let text = hex_bytes(&many, 96);
        assert!(text.ends_with(" …"), "{text}");
        assert_eq!(text.split(' ').count(), 97);
    }

    #[test]
    fn port_report_verdicts_match_python() {
        let mut r = PortReport::default();
        assert_eq!(r.verdict(), "串口打不开");
        r.opened = true;
        assert_eq!(r.verdict(), "串口可用但设备无任何回应");
        r.listen_bytes = 10;
        assert_eq!(r.verdict(), "有数据但不是轮询应答（设备在主动发送？）");
        r.polls.push(json!({"unit": "A", "bytes": 12}));
        assert_eq!(r.verdict(), "链路正常");
        r.reused = true;
        assert_eq!(r.verdict(), "复用当前连接 · 链路正常");
        assert_eq!(r.answered(), 1);
    }

    #[test]
    fn adapter_label_unknown_port_is_empty() {
        assert_eq!(adapter_label("COM_DOES_NOT_EXIST_999"), "");
    }
}
