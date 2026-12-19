//! Pure diagnostics: turn config + live snapshots into findings and fixes
//! (port of alicat_console/diagnostics.py). No UI here: the dialog only renders what this decides.

use crate::model::{AppConfig, DeviceSnapshot, PortConfig};
use crate::protocol::gas_matches;
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};

pub const SEVERITY_ERROR: &str = "error";
pub const SEVERITY_WARN: &str = "warn";
pub const SEVERITY_INFO: &str = "info";

/// One thing worth telling the operator, and what can be done about it.
#[derive(Clone, Debug, PartialEq)]
pub struct Finding {
    pub severity: String,
    pub title: String,
    pub detail: String,
    pub fix: Option<String>,
    pub fix_hint: String,
    pub data: Value,
}

impl Finding {
    fn new(severity: &str, title: impl Into<String>, detail: impl Into<String>, fix: Option<&str>, fix_hint: &str) -> Self {
        Self { severity: severity.to_string(), title: title.into(), detail: detail.into(), fix: fix.map(|s| s.to_string()), fix_hint: fix_hint.to_string(), data: json!({}) }
    }
    fn with_data(mut self, data: Value) -> Self { self.data = data; self }
}

/// A stale COM number and the port that should replace it.
#[derive(Clone, Debug, PartialEq)]
pub struct PortFix {
    pub port_id: String,
    pub old_port: String,
    pub new_port: String,
    pub candidates: Vec<String>,
    pub reason: String,
}

impl PortFix {
    pub fn actionable(&self) -> bool { !self.new_port.is_empty() }
    pub fn to_json(&self) -> Value {
        json!({"port_id": self.port_id, "old_port": self.old_port, "new_port": self.new_port, "candidates": self.candidates, "reason": self.reason, "actionable": self.actionable()})
    }
}

/// One enumerated system port (same keys the Python enumerate call provides).
#[derive(Clone, Debug, PartialEq, Default)]
pub struct SystemPortInfo {
    pub device: String,
    pub description: String,
    pub vid: String,
    pub pid: String,
    pub serial_number: String,
}

fn same_hex(left: &str, right: &str) -> bool {
    fn norm(value: &str) -> String {
        let raw = value.trim();
        if raw.is_empty() { return String::new(); }
        let mut text = raw.to_uppercase();
        if let Some(rest) = text.strip_prefix("0X") { text = rest.to_string(); }
        if text.is_empty() || !text.chars().all(|c| c.is_ascii_digit() || c.is_ascii_uppercase()) { return String::new(); }
        if !text.chars().all(|c| c.is_ascii_hexdigit()) { return String::new(); }
        let tail: String = { let chars: Vec<char> = text.chars().collect(); chars[chars.len().saturating_sub(4)..].iter().collect() };
        format!("{tail:0>4}")
    }
    let a = norm(left);
    !a.is_empty() && a == norm(right)
}

/// System ports that could be the device this port config describes.
pub fn match_candidates(port: &PortConfig, system_ports: &[SystemPortInfo], used: &BTreeSet<String>) -> Vec<SystemPortInfo> {
    let mut matches: Vec<SystemPortInfo> = Vec::new();
    for info in system_ports {
        let name = info.device.trim().to_uppercase();
        if used.contains(&name) { continue; }
        if !port.vid.is_empty() && !same_hex(&port.vid, &info.vid) { continue; }
        if !port.pid.is_empty() && !same_hex(&port.pid, &info.pid) { continue; }
        let serial = port.serial_number.trim();
        if !serial.is_empty() && serial != info.serial_number.trim() { continue; }
        matches.push(info.clone());
    }
    let identifies = !port.vid.is_empty() || !port.pid.is_empty() || !port.serial_number.is_empty();
    if identifies { return matches; }
    if matches.len() == 1 { return matches; }
    Vec::new()
}

/// Return a fix when the configured COM is not present on this machine.
pub fn propose_port_fix(port: &PortConfig, system_ports: &[SystemPortInfo], used: &BTreeSet<String>) -> Option<PortFix> {
    let configured = port.port.trim().to_uppercase();
    if configured.is_empty() { return None; }
    let names: BTreeSet<String> = system_ports.iter().map(|i| i.device.trim().to_uppercase()).collect();
    if names.contains(&configured) { return None; }
    let free: BTreeSet<String> = names.difference(used).cloned().collect();
    let mut used_for_match = used.clone();
    used_for_match.remove(&configured);
    let candidates = match_candidates(port, system_ports, &used_for_match);
    let mut fix = PortFix { port_id: port.id.clone(), old_port: configured.clone(), new_port: String::new(), candidates: Vec::new(), reason: format!("配置的 {configured} 在这台电脑上找不到") };
    let identifies = !port.vid.is_empty() || !port.pid.is_empty() || !port.serial_number.is_empty();
    if candidates.len() == 1 {
        fix.new_port = candidates[0].device.clone();
    } else if !candidates.is_empty() {
        fix.candidates = candidates.iter().map(|c| c.device.clone()).collect();
    } else if identifies {
        fix.reason.push_str("；按 VID/PID/序列号匹配到的端口已被其它串口组占用");
    } else {
        fix.candidates = free.into_iter().collect();
    }
    Some(fix)
}

fn device_label(device: &crate::model::DeviceConfig) -> String {
    if device.label.is_empty() { device.id.clone() } else { device.label.clone() }
}

/// Everything worth reporting, most severe first.
/// system_ports = None means the machine could not be enumerated at all, so the
/// port checks are skipped instead of calling every configured port missing.
pub fn analyze(cfg: &AppConfig, snapshots: &[DeviceSnapshot], system_ports: Option<&[SystemPortInfo]>, connected: bool, read_only: bool) -> Vec<Finding> {
    let mut findings: Vec<Finding> = Vec::new();
    let ports_known = system_ports.is_some();
    let system_ports: &[SystemPortInfo] = system_ports.unwrap_or(&[]);
    // Config order is preserved (the Python dict preserves insertion order) for stable detail texts.
    let devices: Vec<&crate::model::DeviceConfig> = cfg.devices.iter().filter(|d| d.enabled).collect();
    let used_ports: BTreeSet<String> = devices.iter().map(|d| d.port_id.clone()).collect();
    for port_id in &used_ports {
        let port = cfg.ports.iter().find(|p| &p.id == port_id);
        let Some(port) = port else {
            findings.push(Finding::new(SEVERITY_ERROR, format!("设备引用了不存在的串口组 {port_id}"), "在全局设置的串口页补上这个串口组，或把设备改到已有串口组。", Some("open_settings"), "打开全局设置"));
            continue;
        };
        if ports_known {
            let claimed: BTreeSet<String> = cfg.ports.iter().filter(|p| &p.id != port_id && !p.port.trim().is_empty()).map(|p| p.port.trim().to_uppercase()).collect();
            if let Some(fix) = propose_port_fix(port, system_ports, &claimed) {
                let mut detail = fix.reason.clone();
                if !fix.new_port.is_empty() { detail.push_str(&format!("；系统里只有 {} 看起来是它", fix.new_port)); }
                else if !fix.candidates.is_empty() { detail.push_str(&format!("；可用端口：{}", fix.candidates.join("、"))); }
                let (fix_id, hint) = if fix.actionable() { ("port".to_string(), format!("改用 {}", fix.new_port)) }
                    else if !fix.candidates.is_empty() { ("port_options".to_string(), "选择端口".to_string()) }
                    else { ("open_settings".to_string(), "打开全局设置".to_string()) };
                findings.push(Finding::new(SEVERITY_ERROR, format!("串口组 {port_id} 的端口不存在"), detail, Some(&fix_id), &hint).with_data(json!({"port_fix": fix.to_json()})));
            }
        }
    }
    if !connected {
        findings.push(Finding::new(SEVERITY_WARN, "尚未连接设备", "还没有连接设备。接好线后点「重新连接」。", Some("restart"), "重新连接"));
    } else if !snapshots.is_empty() && snapshots.iter().all(|s| !s.online) {
        findings.push(Finding::new(SEVERITY_ERROR, "所有设备都离线", "所有设备都没有响应。请确认端口和 Unit ID 是否正确。", Some("reconnect"), "重试连接"));
    }
    for snap in snapshots {
        let device = devices.iter().find(|d| d.id == snap.device_id).copied();
        let name = device.map(device_label).unwrap_or_else(|| snap.device_id.clone());
        if !snap.online {
            findings.push(Finding::new(SEVERITY_ERROR, format!("{name} 离线"), "这台设备没有响应。检查线缆和端口后点「重试连接」。", Some("reconnect"), "重试连接").with_data(json!({"device_id": snap.device_id})));
            continue;
        }
        if let Some(device) = device {
            if !snap.gas.is_empty() && !device.gas.is_empty() && !gas_matches(&device.gas, &snap.gas) {
                findings.push(Finding::new(SEVERITY_ERROR, format!("{name} 气体不一致"), format!("配置写的是 {}，仪表回读的是 {}。", device.gas, snap.gas), Some("open_device"), "打开设备设置").with_data(json!({"device_id": snap.device_id})));
            }
        }
        let critical = snap.critical_status();
        if !critical.is_empty() {
            findings.push(Finding::new(SEVERITY_ERROR, format!("{name} 报告故障状态"), critical.join("、"), Some("open_device"), "打开设备设置").with_data(json!({"device_id": snap.device_id})));
        }
        if !snap.error.is_empty() {
            findings.push(Finding::new(SEVERITY_WARN, format!("{name} 有错误信息"), snap.error.clone(), Some("reconnect"), "重试连接").with_data(json!({"device_id": snap.device_id})));
        }
        if snap.retry_count != 0 {
            findings.push(Finding::new(SEVERITY_WARN, format!("{name} 正在重试"), format!("已重试 {} 次，可能是线缆或端口被占用。", snap.retry_count), Some("reconnect"), "重试连接").with_data(json!({"device_id": snap.device_id})));
        }
        if let Some(latency) = snap.latency_ms {
            if latency > 500.0 {
                findings.push(Finding::new(SEVERITY_WARN, format!("{name} 轮询延迟偏高"), format!("最近一次往返 {latency:.0} ms，可以换 USB 口或降低通信负载。"), None, ""));
            }
        }
    }
    let mut seen_units: BTreeMap<(String, String), Vec<String>> = BTreeMap::new();
    for device in &devices {
        seen_units.entry((device.port_id.clone(), device.unit_id.clone())).or_default().push(device_label(device));
        if device.full_scale <= 0.0 {
            findings.push(Finding::new(SEVERITY_ERROR, format!("{} 没有满量程", device_label(device)), "满量程是百分比和安全上限的依据，请先在设备设置里填写。", Some("open_device"), "打开设备设置").with_data(json!({"device_id": device.id})));
        }
    }
    for ((port_id, unit_id), labels) in &seen_units {
        if labels.len() > 1 {
            findings.push(Finding::new(SEVERITY_ERROR, format!("Unit {unit_id} 在串口组 {port_id} 上重复"), format!("同一个 Unit ID 只能对应一台仪表：{}", labels.join("、")), Some("open_settings"), "打开全局设置"));
        }
    }
    let mapped: BTreeSet<&str> = cfg.excel.mappings.iter().filter(|m| m.enabled && !m.column.is_empty()).map(|m| m.device_id.as_str()).collect();
    let unbound: Vec<String> = devices.iter().filter(|d| !mapped.contains(d.id.as_str())).map(|d| device_label(d)).collect();
    if !unbound.is_empty() {
        findings.push(Finding::new(SEVERITY_WARN, format!("{} 台设备没有选择来源列", unbound.len()), format!("{} 还没有选择来源列，应用时会跳过它们。", unbound.join("、")), Some("open_settings"), "打开全局设置"));
    }
    if cfg.excel.path.trim().is_empty() {
        findings.push(Finding::new(SEVERITY_INFO, "还没有加载 Excel 工况表", "没有工况表时只能手动设定单台设备。", Some("open_settings"), "打开全局设置"));
    }
    if read_only {
        findings.push(Finding::new(SEVERITY_INFO, "当前是只读模式", "只读模式下不会向仪表下发任何设定值。", None, ""));
    }
    let order = |severity: &str| match severity { SEVERITY_ERROR => 0, SEVERITY_WARN => 1, SEVERITY_INFO => 2, _ => 3 };
    findings.sort_by_key(|f| order(&f.severity));
    findings
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::{DeviceConfig, MappingConfig};

    fn port(id: &str, com: &str) -> PortConfig { PortConfig { id: id.into(), port: com.into(), ..PortConfig::default() } }
    fn dev(id: &str, label: &str, port_id: &str, unit_id: &str) -> DeviceConfig {
        DeviceConfig { id: id.into(), label: label.into(), port_id: port_id.into(), unit_id: unit_id.into(), gas: "CH4".into(), full_scale: 500.0, max_setpoint: 500.0, enabled: true, ..DeviceConfig::default() }
    }
    fn sp(device: &str, vid: &str, pid: &str, serial: &str) -> SystemPortInfo { SystemPortInfo { device: device.into(), description: "USB serial".into(), vid: vid.into(), pid: pid.into(), serial_number: serial.into() } }
    fn cfg_with(devices: Vec<DeviceConfig>, ports: Vec<PortConfig>) -> AppConfig {
        let mut cfg = AppConfig::default();
        cfg.devices = devices; cfg.ports = ports;
        cfg.excel.path = "C:/data/plan.xlsx".into();
        cfg.excel.mappings = cfg.devices.iter().map(|d| MappingConfig { device_id: d.id.clone(), column: "设定".into(), enabled: true, ..MappingConfig::default() }).collect();
        cfg
    }
    fn used(names: &[&str]) -> BTreeSet<String> { names.iter().map(|s| s.to_string()).collect() }

    #[test]
    fn hex_normalisation_and_candidate_matching() {
        assert!(same_hex("0403", "0x403"));
        assert!(same_hex("403", "0403"));
        assert!(!same_hex("", "0403"));
        assert!(!same_hex("0403", "0404"));
        let system = vec![sp("COM7", "0403", "6001", "A1"), sp("COM8", "0403", "6001", "B2"), sp("COM9", "1A86", "7523", "")];
        let mut p = port("bus1", "COM3");
        p.vid = "0403".into(); p.pid = "0x6001".into();
        let m = match_candidates(&p, &system, &used(&["COM8"]));
        assert_eq!(m.len(), 1); assert_eq!(m[0].device, "COM7");
        // without identifiers, only an unambiguous single match is returned
        let plain = port("bus1", "COM3");
        assert!(match_candidates(&plain, &system, &used(&["COM7", "COM8"])).len() == 1);
        assert!(match_candidates(&plain, &system, &used(&[])).is_empty());
        // serial narrows to one
        let mut ps = port("bus1", "COM3"); ps.serial_number = "B2".into();
        let m = match_candidates(&ps, &system, &used(&[]));
        assert_eq!(m.len(), 1); assert_eq!(m[0].device, "COM8");
    }

    #[test]
    fn propose_port_fix_actionable_candidates_and_busy() {
        let system = vec![sp("COM7", "0403", "6001", "A1"), sp("COM9", "1A86", "7523", "")];
        // configured port still present -> no fix
        assert!(propose_port_fix(&port("bus1", "com7"), &system, &used(&[])).is_none());
        assert!(propose_port_fix(&port("bus1", " "), &system, &used(&[])).is_none());
        // single VID/PID match -> actionable
        let mut p = port("bus1", "COM3"); p.vid = "0403".into(); p.pid = "6001".into();
        let fix = propose_port_fix(&p, &system, &used(&[])).unwrap();
        assert!(fix.actionable()); assert_eq!(fix.new_port, "COM7"); assert_eq!(fix.old_port, "COM3");
        assert!(fix.reason.contains("配置的 COM3 在这台电脑上找不到"));
        // matched port already claimed by another group -> busy hint, not actionable
        let fix = propose_port_fix(&p, &system, &used(&["COM7"])).unwrap();
        assert!(!fix.actionable()); assert!(fix.candidates.is_empty());
        assert!(fix.reason.contains("已被其它串口组占用"), "{}", fix.reason);
        // no identifiers and a single free port -> that port is the unambiguous candidate
        let fix = propose_port_fix(&port("bus1", "COM3"), &system, &used(&["COM7"])).unwrap();
        assert_eq!(fix.new_port, "COM9"); assert!(fix.actionable()); assert_eq!(fix.old_port, "COM3");
        // no identifiers and several free ports -> candidates list, nothing chosen automatically
        let system3 = vec![sp("COM7", "0403", "6001", "A1"), sp("COM9", "1A86", "7523", "")];
        let fix = propose_port_fix(&port("bus1", "COM3"), &system3, &used(&[])).unwrap();
        assert!(!fix.actionable()); assert_eq!(fix.candidates, vec!["COM7".to_string(), "COM9".to_string()]);
        // multiple identifier matches -> candidates, no automatic choice
        let system2 = vec![sp("COM7", "0403", "6001", "A1"), sp("COM8", "0403", "6001", "B2")];
        let fix = propose_port_fix(&p, &system2, &used(&[])).unwrap();
        assert!(!fix.actionable()); assert_eq!(fix.candidates, vec!["COM7".to_string(), "COM8".to_string()]);
    }

    #[test]
    fn analyze_reports_missing_serial_group_and_unconnected_state_first() {
        let cfg = cfg_with(vec![dev("ch4", "CH4 主流量", "bus9", "A")], vec![port("bus1", "COM3")]);
        let findings = analyze(&cfg, &[], None, false, false);
        let titles: Vec<&str> = findings.iter().map(|f| f.title.as_str()).collect();
        assert!(titles.contains(&"设备引用了不存在的串口组 bus9"), "{titles:?}");
        let unknown = findings.iter().find(|f| f.title.contains("bus9")).unwrap();
        assert_eq!(unknown.severity, "error"); assert_eq!(unknown.fix.as_deref(), Some("open_settings")); assert_eq!(unknown.fix_hint, "打开全局设置");
        let nc = findings.iter().find(|f| f.title == "尚未连接设备").unwrap();
        assert_eq!(nc.severity, "warn"); assert_eq!(nc.fix.as_deref(), Some("restart")); assert_eq!(nc.fix_hint, "重新连接");
        // errors sort before warns before infos
        let rank = |s: &str| match s { "error" => 0, "warn" => 1, _ => 2 };
        let ranks: Vec<i32> = findings.iter().map(|f| rank(&f.severity)).collect();
        let mut sorted = ranks.clone(); sorted.sort(); assert_eq!(ranks, sorted);
        // system_ports = None skips the COM check entirely
        assert!(!titles.iter().any(|t| t.contains("的端口不存在")));
        // with enumerated ports, a stale COM is reported with the proposed fix
        let cfg2 = cfg_with(vec![dev("ch4", "CH4 主流量", "bus1", "A")], vec![port("bus1", "COM3")]);
        let sys = vec![sp("COM7", "0403", "6001", "")];
        let findings2 = analyze(&cfg2, &[], Some(&sys), false, false);
        let missing = findings2.iter().find(|f| f.title == "串口组 bus1 的端口不存在").unwrap();
        assert!(missing.detail.contains("COM7"), "{}", missing.detail);
        assert_eq!(missing.fix.as_deref(), Some("port")); assert_eq!(missing.fix_hint, "改用 COM7");
        assert_eq!(missing.data["port_fix"]["new_port"], "COM7");
    }

    #[test]
    fn analyze_device_findings_for_online_and_offline_devices() {
        let cfg = cfg_with(vec![dev("ch4", "CH4 主流量", "bus1", "A"), dev("c2h4", "C2H4 一路", "bus1", "B")], vec![port("bus1", "COM7")]);
        let sys = vec![sp("COM7", "", "", "")];
        // connected, all offline
        let snaps_off = vec![DeviceSnapshot { device_id: "ch4".into(), online: false, ..DeviceSnapshot::default() }];
        let f = analyze(&cfg, &snaps_off, Some(&sys), true, false);
        assert!(f.iter().any(|x| x.title == "所有设备都离线" && x.fix.as_deref() == Some("reconnect")));
        assert!(f.iter().any(|x| x.title == "CH4 主流量 离线" && x.data["device_id"] == "ch4"));
        // online device with mismatched gas, critical status, error, retries, high latency
        let mut snap = DeviceSnapshot { device_id: "ch4".into(), online: true, gas: "N2".into(), error: "超时".into(), retry_count: 3, latency_ms: Some(620.4), ..DeviceSnapshot::default() };
        snap.status = vec!["OVR".into(), "ADC".into(), "NORMAL".into(), "OPL".into()];
        let f = analyze(&cfg, &[snap], Some(&sys), true, false);
        let gas = f.iter().find(|x| x.title == "CH4 主流量 气体不一致").unwrap();
        assert_eq!(gas.detail, "配置写的是 CH4，仪表回读的是 N2。"); assert_eq!(gas.fix.as_deref(), Some("open_device"));
        let fault = f.iter().find(|x| x.title == "CH4 主流量 报告故障状态").unwrap();
        assert_eq!(fault.detail, "ADC、OPL");
        let err = f.iter().find(|x| x.title == "CH4 主流量 有错误信息").unwrap();
        assert_eq!(err.detail, "超时"); assert_eq!(err.severity, "warn");
        assert!(f.iter().any(|x| x.title == "CH4 主流量 正在重试" && x.detail == "已重试 3 次，可能是线缆或端口被占用。"));
        assert!(f.iter().any(|x| x.title == "CH4 主流量 轮询延迟偏高" && x.detail == "最近一次往返 620 ms，可以换 USB 口或降低通信负载。" && x.fix.is_none()));
        assert!(!f.iter().any(|x| x.title == "所有设备都离线"));
        // matching gas / normal status / low latency produce no device findings
        let good = DeviceSnapshot { device_id: "ch4".into(), online: true, gas: "ch4".into(), latency_ms: Some(300.0), ..DeviceSnapshot::default() };
        let f = analyze(&cfg, &[good], Some(&sys), true, false);
        assert!(!f.iter().any(|x| x.title.starts_with("CH4 主流量")), "{:?}", f.iter().map(|x| &x.title).collect::<Vec<_>>());
    }

    #[test]
    fn analyze_config_checks_duplicates_unbound_and_read_only() {
        let mut cfg = cfg_with(vec![dev("ch4", "CH4 主流量", "bus1", "A"), dev("c2h4", "C2H4 一路", "bus1", "A"), dev("n2", "", "bus1", "B")], vec![port("bus1", "COM7")]);
        cfg.devices[2].full_scale = 0.0;
        cfg.excel.mappings = vec![MappingConfig { device_id: "ch4".into(), column: "设定".into(), enabled: true, ..MappingConfig::default() }];
        cfg.excel.path = "".into();
        let sys = vec![sp("COM7", "", "", "")];
        let f = analyze(&cfg, &[], Some(&sys), true, true);
        assert!(f.iter().any(|x| x.title == "Unit A 在串口组 bus1 上重复" && x.detail == "同一个 Unit ID 只能对应一台仪表：CH4 主流量、C2H4 一路"), "{:?}", f.iter().map(|x| &x.title).collect::<Vec<_>>());
        let no_fs = f.iter().find(|x| x.title == "n2 没有满量程").unwrap();
        assert_eq!(no_fs.fix.as_deref(), Some("open_device")); assert_eq!(no_fs.data["device_id"], "n2");
        // device n2 has an empty label -> falls back to its id
        let unbound = f.iter().find(|x| x.title == "2 台设备没有选择来源列").unwrap();
        assert!(unbound.detail.starts_with("C2H4 一路、n2 还没有选择来源列"), "{}", unbound.detail);
        assert_eq!(unbound.fix_hint, "打开全局设置");
        let excel = f.iter().find(|x| x.title == "还没有加载 Excel 工况表").unwrap();
        assert_eq!(excel.severity, "info"); assert_eq!(excel.fix.as_deref(), Some("open_settings"));
        let ro = f.iter().find(|x| x.title == "当前是只读模式").unwrap();
        assert_eq!(ro.severity, "info"); assert!(ro.fix.is_none());
        // last two are the infos (stable order), errors come before warns
        let n = f.len();
        assert_eq!(f[n - 2].title, "还没有加载 Excel 工况表");
        assert_eq!(f[n - 1].title, "当前是只读模式");
        assert!(f.iter().position(|x| x.severity == "error").unwrap() < f.iter().position(|x| x.severity == "warn").unwrap());
    }
}
