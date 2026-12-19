//! What is actually on each configured serial port, and who is using it.
//! Port of alicat_console/portinfo.py.

use crate::model::PortConfig;
use crate::transport::list_serial_port_info;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet};
use std::time::Duration;

pub const KNOWN_HOLDERS: [&str; 8] = [
    "FlowVision", "putty", "hypertrm", "realterm", "sscom", "comassistant",
    "AlicatFlowConsole", "viewer",
];

#[derive(Debug, Clone, Serialize, Default)]
pub struct PortFacts {
    pub port: String,
    pub present: bool,
    pub device: String,
    pub serial: String,
    pub vid_pid: String,
    pub expected_serial: String,
    pub serial_matches: Option<bool>,
    pub open_ok: Option<bool>,
    pub error_kind: String,
    pub error: String,
}

impl PortFacts {
    pub fn verdict(&self) -> String {
        if !self.present { return "端口不存在（设备未连接或被拔掉）".into(); }
        if self.open_ok == Some(true) { return "端口可打开".into(); }
        if self.error_kind == "in-use" { return "端口被占用".into(); }
        if self.error_kind == "denied" { return "没有权限打开".into(); }
        format!("打不开：{}", self.error)
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct PortFactsOut {
    pub port: String,
    pub present: bool,
    pub device: String,
    pub serial: String,
    pub vid_pid: String,
    pub expected_serial: String,
    pub serial_matches: Option<bool>,
    pub open_ok: Option<bool>,
    pub error_kind: String,
    pub error: String,
    pub verdict: String,
}

#[derive(Debug, Clone, Serialize, Default)]
pub struct PortReport {
    pub ports: Vec<PortFactsOut>,
    pub present: Vec<String>,
    pub likely_holders: Vec<String>,
}

#[derive(Debug, Clone, Default)]
pub struct PresentInfo {
    pub device: String,
    pub serial: String,
    pub vid_pid: String,
}

/// Map COM name -> device facts from the serial-port enumerator.
pub fn present_ports() -> BTreeMap<String, PresentInfo> {
    let mut found = BTreeMap::new();
    for info in list_serial_port_info() {
        let vid_pid = match (info.vid, info.pid) {
            (Some(vid), Some(pid)) => format!("{vid:04X}:{pid:04X}"),
            _ => String::new(),
        };
        found.insert(info.device.clone(), PresentInfo {
            device: info.description.clone(), serial: info.serial_number.clone(), vid_pid,
        });
    }
    found
}

fn parse_tasklist_csv(output: &str) -> Vec<String> {
    let mut names: BTreeSet<String> = BTreeSet::new();
    for line in output.lines() {
        let raw = line.split(',').next().unwrap_or("").trim().trim_matches('"');
        if raw.is_empty() { continue; }
        let lowered = raw.to_lowercase();
        if KNOWN_HOLDERS.iter().any(|h| lowered.contains(&h.to_lowercase())) {
            names.insert(raw.to_string());
        }
    }
    names.into_iter().collect()
}

/// Names of running programs that could hold a port.
pub fn running_apps() -> Vec<String> {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        let output = std::process::Command::new("tasklist")
            .args(["/FO", "CSV", "/NH"])
            .creation_flags(0x08000000)
            .output();
        match output {
            Ok(out) => parse_tasklist_csv(&String::from_utf8_lossy(&out.stdout)),
            Err(_) => Vec::new(),
        }
    }
    #[cfg(not(target_os = "windows"))]
    { Vec::new() }
}

/// Try to open and immediately close the port. Nothing is written.
pub fn probe(port: &str, timeout_s: f64) -> (bool, String, String) {
    if port.trim().is_empty() {
        return (false, "absent".into(), "could not open port '': FileNotFoundError(2, '系统找不到指定的路径。', None, 3)".into());
    }
    let builder = serialport::new(port, 9600)
        .timeout(Duration::from_secs_f64(timeout_s));
    match builder.open() {
        Ok(handle) => { drop(handle); (true, String::new(), String::new()) }
        Err(exc) => {
            let text = exc.to_string();
            let lowered = text.to_lowercase();
            if lowered.contains("access is denied") || lowered.contains("permission") || text.contains("拒绝访问") {
                return (false, "in-use".into(), text);
            }
            if lowered.contains("cannot find") || lowered.contains("not found") || lowered.contains("no such file")
                || lowered.contains("filename, directory name") || lowered.contains("invalid name")
                || text.contains("系统找不到") || text.contains("文件名、目录名或卷标语法不正确") {
                return (false, "absent".into(), text);
            }
            (false, "other".into(), text)
        }
    }
}

/// Build the port-report payload for the configured ports.
pub fn report(port_cfgs: &[PortConfig]) -> PortReport {
    let found = present_ports();
    let apps = running_apps();
    let mut rows: Vec<PortFactsOut> = Vec::new();
    for cfg in port_cfgs {
        let name = cfg.port.clone();
        let expected = String::new(); // Python reads getattr(cfg, "serial", ""): always empty in parity
        let mut facts = PortFacts { port: name.clone(), expected_serial: expected.clone(), ..PortFacts::default() };
        if let Some(info) = found.get(&name) {
            facts.present = true;
            facts.device = info.device.clone();
            facts.serial = info.serial.clone();
            facts.vid_pid = info.vid_pid.clone();
            if !expected.is_empty() {
                facts.serial_matches = if facts.serial.is_empty() { None } else { Some(&facts.serial == &expected) };
            }
        }
        let (ok, kind, error) = probe(&name, 0.4);
        facts.open_ok = Some(ok);
        facts.error_kind = kind;
        facts.error = error;
        let verdict = facts.verdict();
        rows.push(PortFactsOut {
            port: facts.port, present: facts.present, device: facts.device, serial: facts.serial,
            vid_pid: facts.vid_pid, expected_serial: facts.expected_serial, serial_matches: facts.serial_matches,
            open_ok: facts.open_ok, error_kind: facts.error_kind, error: facts.error, verdict,
        });
    }
    PortReport {
        ports: rows,
        present: found.keys().cloned().collect(),
        likely_holders: apps,
    }
}

/// Human-readable port report.
pub fn render(payload: &PortReport) -> String {
    let mut lines: Vec<String> = vec!["串口体检".into(), String::new()];
    for row in &payload.ports {
        let serial = if row.serial.is_empty() { "—" } else { row.serial.as_str() };
        let mut matching = String::new();
        if !row.expected_serial.is_empty() {
            match row.serial_matches {
                Some(true) => matching = "（与配置一致）".into(),
                Some(false) => matching = format!("（配置为 {}，不一致）", row.expected_serial),
                None => {}
            }
        }
        lines.push(format!("- {}: {}{}", row.port, row.verdict, matching));
        lines.push(format!("    设备 {} · S/N {} · VID:PID {}",
            if row.device.is_empty() { "—" } else { row.device.as_str() }, serial,
            if row.vid_pid.is_empty() { "—" } else { row.vid_pid.as_str() }));
        if !row.error.is_empty() { lines.push(format!("    错误 {}", row.error)); }
    }
    let holders = payload.likely_holders.join("、");
    lines.push(String::new());
    lines.push(format!("可能占用串口的程序：{}", if holders.is_empty() { "未发现".into() } else { holders }));
    lines.join("\n")
}
