//! High-level control engine: preflight, apply, verify, shut down safely.
//! Port of alicat_console/engine.py.

use crate::bus::{FlowBus, ScanRow};
use crate::error::{CoreError, CoreResult};
use crate::model::*;
use crate::portinfo::running_apps;
use crate::protocol::*;
use crate::units::{normalize_unit, same_unit};
use crate::util::format_g;
use chrono::Local;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

pub const PRESSURE_CONTROL: [&str; 6] = [
    "abs_pressure", "gauge_pressure", "diff_pressure",
    "second_abs_pressure", "second_gauge_pressure", "second_diff_pressure",
];

pub type LogCallback = Box<dyn FnMut(&str, &str) + Send>;

fn now_ts() -> String { Local::now().format("%Y-%m-%dT%H:%M:%S").to_string() }

/// Cross-process tare guard ledger (see Engine::tare_device): last successful tare per physical unit id, Unix seconds.
pub const TARE_HISTORY_FILE: &str = "tare-history.json";

fn unix_now() -> i64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(0)
}

fn tare_history_path() -> PathBuf { crate::config::logs_dir().join(TARE_HISTORY_FILE) }

/// Seconds still to wait before this unit may be tared again, from a persisted ledger. None = not blocked.
/// A timestamp in the future (clock moved back) counts as elapsed 0 and therefore waits the full interval.
pub(crate) fn persisted_tare_wait(history: &BTreeMap<String, i64>, unit_id: &str, now_unix: i64, min_interval_s: f64) -> Option<i64> {
    let last = *history.get(unit_id)?;
    let elapsed = now_unix.saturating_sub(last).max(0) as f64;
    if elapsed < min_interval_s { Some((min_interval_s - elapsed) as i64) } else { None }
}

/// Missing, unreadable or corrupt ledgers read as empty (fail open: an IO problem must not lock a device out).
fn read_tare_history(path: &Path) -> BTreeMap<String, i64> {
    let Ok(text) = std::fs::read_to_string(path) else { return BTreeMap::new(); };
    let Ok(value) = serde_json::from_str::<serde_json::Value>(&text) else { return BTreeMap::new(); };
    value.get("tare_at_unix").and_then(|v| v.as_object())
        .map(|m| m.iter().filter_map(|(k, v)| v.as_i64().or_else(|| v.as_f64().map(|f| f as i64)).map(|n| (k.clone(), n))).collect())
        .unwrap_or_default()
}

fn write_tare_history(path: &Path, history: &BTreeMap<String, i64>) {
    if let Some(parent) = path.parent() { let _ = std::fs::create_dir_all(parent); }
    let value = serde_json::json!({"version": 1, "tare_at_unix": history});
    if let Ok(text) = serde_json::to_string_pretty(&value) {
        let mut tmp = path.as_os_str().to_os_string();
        tmp.push(".tmp");
        let tmp = PathBuf::from(tmp);
        if std::fs::write(&tmp, text.as_bytes()).is_ok() { let _ = std::fs::rename(&tmp, path); }
    }
}

#[derive(Debug, Clone, Default)]
struct RetryState {
    attempts: i64,
    next: Option<Instant>,
}

pub struct Engine {
    pub cfg: AppConfig,
    pub bus: Box<dyn FlowBus>,
    log_cb: Option<LogCallback>,
    pub read_only: bool,
    pub connected: bool,
    pub snapshots: BTreeMap<String, DeviceSnapshot>,
    pub safe_latch: bool,
    pub last_condition: Option<Condition>,
    pub last_apply: Option<ApplyResult>,
    pub connection_warnings: Vec<String>,
    retry_state: BTreeMap<String, RetryState>,
    noise_counts: BTreeMap<String, i64>,
    eeprom_writes: BTreeMap<String, i64>,
    pub dialect_notes: BTreeMap<String, String>,
    tare_at: BTreeMap<String, Instant>,
    zero_pressure: BTreeMap<String, f64>,
    zero_window: BTreeMap<String, Vec<f64>>,
    zero_started: BTreeMap<String, Instant>,
    zero_last: BTreeMap<String, Instant>,
}

impl Engine {
    pub fn new(cfg: AppConfig, bus: Box<dyn FlowBus>) -> Self {
        Self::with_log(cfg, bus, None)
    }

    pub fn with_log(cfg: AppConfig, bus: Box<dyn FlowBus>, log_cb: Option<LogCallback>) -> Self {
        let mut snapshots = BTreeMap::new();
        for d in &cfg.devices {
            snapshots.insert(d.id.clone(), DeviceSnapshot {
                device_id: d.id.clone(), unit_id: d.unit_id.clone(), decimals: d.decimals,
                ..DeviceSnapshot::default()
            });
        }
        Self {
            cfg, bus, log_cb, read_only: false, connected: false, snapshots,
            safe_latch: false, last_condition: None, last_apply: None,
            connection_warnings: Vec::new(), retry_state: BTreeMap::new(),
            noise_counts: BTreeMap::new(), eeprom_writes: BTreeMap::new(),
            dialect_notes: BTreeMap::new(), tare_at: BTreeMap::new(),
            zero_pressure: BTreeMap::new(), zero_window: BTreeMap::new(),
            zero_started: BTreeMap::new(), zero_last: BTreeMap::new(),
        }
    }

    /// Test helper: the simulator behind this engine, when it is a SimulatorBus.
    pub fn simulator_mut(&mut self) -> Option<&mut crate::simulator::SimulatorBus> {
        self.bus.as_any_mut().downcast_mut::<crate::simulator::SimulatorBus>()
    }

    /// Test helper: make the next poll retry immediately after a retry backoff.
    pub fn reset_retry_timer_now(&mut self, device_id: &str) {
        if let Some(state) = self.retry_state.get_mut(device_id) {
            state.next = Some(Instant::now() - Duration::from_secs(1));
        }
    }

    pub fn log(&mut self, level: &str, message: &str) {
        if let Some(cb) = self.log_cb.as_mut() { cb(&level.to_uppercase(), message); }
    }

    fn log_simple(&self, level: &str, message: &str) {
        // Logging without &mut self is only used where no callback state changes.
        let _ = (level, message);
    }

    fn device_by_id(&self, id: &str) -> Option<&DeviceConfig> {
        self.cfg.devices.iter().find(|d| d.id == id)
    }

    // ------------------------------------------------------------------ connection
    pub fn connect(&mut self) -> ConnectionResult {
        let mut warnings: Vec<String> = Vec::new();
        if let Err(exc) = self.bus.connect() {
            self.connected = false;
            return ConnectionResult { connected: false, message: format!("连接失败：{exc}"), snapshots: Vec::new(), warnings: vec![exc.to_string()] };
        }
        self.connected = true;
        self.retry_state.clear();
        let port_errors = self.bus.port_errors();
        let mut holder_hint = String::new();
        let mut needs_hint = false;
        for text in port_errors.values() {
            let lowered = text.to_lowercase();
            if text.contains("拒绝访问") || lowered.contains("access is denied") { needs_hint = true; }
        }
        if needs_hint {
            let holders = running_apps();
            if !holders.is_empty() { holder_hint = format!("；可能占用的程序：{}", holders.join("、")); }
        }
        for (port_id, err) in &port_errors {
            warnings.push(format!("串口 {port_id}: {err}{holder_hint}"));
        }
        let device_list: Vec<DeviceConfig> = self.cfg.devices.clone();
        for device in &device_list {
            if !device.enabled { continue; }
            let snap = match self.poll_one(device, true, Some(&mut warnings)) {
                Ok(s) => s,
                Err(_) => continue,
            };
            if snap.online {
                self.read_info(device, &mut warnings);
                self.apply_auto_dialect(device);
            } else {
                self.schedule_retry(device);
            }
        }
        let enabled: Vec<&DeviceConfig> = self.cfg.devices.iter().filter(|d| d.enabled).collect();
        let total = enabled.len();
        let online = enabled.iter().filter(|d| self.snapshots.get(&d.id).map(|s| s.online).unwrap_or(false)).count();
        if online == 0 {
            let required: std::collections::BTreeSet<String> = enabled.iter()
                .filter(|d| !d.port_id.is_empty()).map(|d| d.port_id.clone()).collect();
            let all_failed = !required.is_empty() && required.iter().all(|p| port_errors.contains_key(p));
            if all_failed {
                let detail = required.iter().map(|p| format!("{p}: {}", port_errors[p])).collect::<Vec<_>>().join("；");
                let msg = format!("串口打开失败：{detail}");
                self.log("ERROR", &msg);
                self.connected = false;
                self.bus.disconnect();
                return ConnectionResult { connected: false, message: msg, snapshots: Vec::new(), warnings };
            }
            let msg = "串口已打开，但没有任何受控设备响应。请检查 Unit ID、波特率、供电和接线。".to_string();
            self.connection_warnings = warnings.clone();
            self.log("INFO", &msg);
            return ConnectionResult { connected: true, message: msg, snapshots: self.snapshot_list(), warnings };
        }
        let msg = if online < total {
            format!("已连接 {online}/{total} 台设备；请先处理离线设备。")
        } else {
            format!("已连接 {online}/{total} 台设备。")
        };
        self.connection_warnings = warnings.clone();
        self.log("INFO", &msg);
        ConnectionResult { connected: true, message: msg, snapshots: self.snapshot_list(), warnings }
    }

    pub fn disconnect(&mut self) {
        self.bus.disconnect();
        self.connected = false;
    }

    pub fn read_info_public(&mut self, device: &DeviceConfig, warnings: &mut Vec<String>) {
        self.read_info(device, warnings);
    }

    fn read_info(&mut self, device: &DeviceConfig, warnings: &mut Vec<String>) {
        let info = match self.bus.read_info(device) {
            Ok(info) => info,
            Err(exc) => { warnings.push(format!("{}: 读取设备信息失败：{exc}", device.id)); return; }
        };
        let supported = info.supported.clone();
        let firmware = info.firmware.trim().to_string();
        if !firmware.is_empty() {
            if let Some(snap) = self.snapshots.get_mut(&device.id) { snap.firmware = firmware.clone(); }
            if device.gas_register == 0 {
                let register = gas_register_for_firmware(&firmware);
                if let Some(d) = self.cfg.devices.iter_mut().find(|d| d.id == device.id) { d.gas_register = register; }
            }
        }
        if !supported.is_empty() && ["firmware", "control", "setpoint"].iter().any(|k| !supported.get(*k).copied().unwrap_or(true)) {
            let missing: Vec<&str> = [("firmware", "VE"), ("control", "LV"), ("setpoint", "LS")].iter()
                .filter(|(key, _)| !supported.get(*key).copied().unwrap_or(true))
                .map(|(_, label)| *label).collect();
            self.log("INFO", &format!("{}（Unit {}）：该固件不响应 {}，已跳过设备身份读取；单位与控制变量以配置和轮询为准。",
                device.label, device.unit_id, missing.join("/")));
        }
        let control_raw = info.control.trim().to_string();
        if !control_raw.is_empty() {
            match parse_control_variable(&control_raw) {
                Ok((code, description)) => {
                    if let Some(snap) = self.snapshots.get_mut(&device.id) { snap.control_variable = description.clone(); }
                    if PRESSURE_CONTROL.contains(&description.as_str()) {
                        warnings.push(format!("{}: 当前控制变量是 {}，不是流量；应用流量设定前必须改为流量控制。", device.id, description));
                    } else if description == "unknown" {
                        warnings.push(format!("{}: 控制变量未知（LV={:?}）。", device.id, code));
                    }
                }
                Err(_) => { if supported.get("control").copied().unwrap_or(true) { warnings.push(format!("{}: 无法解析 LV 响应。", device.id)); } }
            }
        }
        let setpoint_raw = info.setpoint.trim().to_string();
        if !setpoint_raw.is_empty() {
            if let Ok(parsed) = parse_setpoint_query(&setpoint_raw) {
                let label = parsed.unit_label.trim().to_string();
                if !label.is_empty() {
                    if let Some(snap) = self.snapshots.get_mut(&device.id) { snap.unit_label = label.clone(); }
                    if !device.unit.is_empty() && label.to_uppercase() != device.unit.to_uppercase() {
                        warnings.push(format!("{}: 设备单位显示 {}，配置为 {}；首次应用前必须核对。", device.id, label, device.unit));
                    }
                }
            }
        }
        let rows = match self.bus.read_data_table(device) {
            Ok(rows) => rows,
            Err(exc) => { warnings.push(format!("{}: 读取设备数据表失败：{exc}", device.id)); return; }
        };
        let table = parse_data_table(&rows);
        let mut identity = parse_manufacturer(&rows);
        if !identity.get("model").map(|s| !s.is_empty()).unwrap_or(false)
            || !identity.get("serial").map(|s| !s.is_empty()).unwrap_or(false) {
            if let Ok(more) = self.bus.read_manufacturer(device) {
                for (k, v) in parse_manufacturer(&more) { identity.insert(k, v); }
            }
        }
        let mut unit_mismatch: Option<String> = None;
        if let Some(snap) = self.snapshots.get_mut(&device.id) {
            snap.table_rows = rows.iter().take(40).cloned().collect();
            if let Some(v) = identity.get("model") { if !v.is_empty() { snap.model = v.clone(); } }
            if let Some(v) = identity.get("serial") { if !v.is_empty() { snap.serial = v.clone(); } }
            let unit = table.get("mass flow").or_else(|| table.get("mass")).map(|r| r.unit.clone()).unwrap_or_default();
            if !unit.is_empty() && unit != "_" && snap.unit_label.is_empty() {
                snap.unit_label = unit.clone();
                if !device.unit.is_empty() && unit.to_uppercase() != device.unit.to_uppercase() {
                    unit_mismatch = Some(format!("{}: 设备数据表单位是 {}，配置为 {}；请核对。", device.id, unit, device.unit));
                }
            }
            snap.data_table = table;
        }
        if let Some(msg) = unit_mismatch { warnings.push(msg); }
    }

    const NOISE_RETRIES: i64 = 2;
    const NOISE_BEFORE_OFFLINE: i64 = 3;

    fn note_noise(&mut self, device: &DeviceConfig, exc: &CoreError, old: &DeviceSnapshot) -> CoreResult<DeviceSnapshot> {
        let count = self.noise_counts.get(&device.id).copied().unwrap_or(0) + 1;
        self.noise_counts.insert(device.id.clone(), count);
        if count >= Self::NOISE_BEFORE_OFFLINE { return Err(exc.clone()); }
        let note = format!("响应噪声（{count}/{}）：{exc}", Self::NOISE_BEFORE_OFFLINE);
        let mut snap = old.clone();
        snap.error = note;
        snap.online = old.online;
        self.snapshots.insert(device.id.clone(), snap.clone());
        Ok(snap)
    }

    fn poll_one(&mut self, device: &DeviceConfig, _initial: bool, warnings: Option<&mut Vec<String>>) -> CoreResult<DeviceSnapshot> {
        let old = self.snapshots.get(&device.id).cloned().unwrap_or_else(|| DeviceSnapshot {
            device_id: device.id.clone(), unit_id: device.unit_id.clone(), decimals: device.decimals, ..DeviceSnapshot::default()
        });
        let t0 = Instant::now();
        let first = self.bus.poll_device(device);
        match first {
            Ok(frame) => {
                let latency = t0.elapsed().as_secs_f64() * 1000.0;
                let was_offline = !old.online;
                let recovering = was_offline && (!old.error.is_empty() || old.retry_count != 0);
                if recovering { self.reset_zero(&device.id); }
                let mut snap = self.snap_from_frame(device, &frame, latency);
                self.snapshots.insert(device.id.clone(), snap.clone());
                self.noise_counts.remove(&device.id);
                self.retry_state.remove(&device.id);
                if recovering {
                    self.log("INFO", &format!("{}（Unit {} / {}）通讯恢复。", device.label, device.unit_id, device.port_id));
                }
                if was_offline && self.safe_latch && snap.online && !self.read_only {
                    self.log("WARN", &format!("{}: 重连后处于安全锁，补发 0 设定值。", device.id));
                    let shut = self.bus.shut_device(device);
                    match shut.and_then(|_| self.bus.poll_device(device)) {
                        Ok(frame2) => {
                            snap = self.snap_from_frame(device, &frame2, latency);
                            self.snapshots.insert(device.id.clone(), snap.clone());
                        }
                        Err(exc) => {
                            snap.error = format!("安全补 0 失败：{exc}");
                            snap.online = false;
                            self.snapshots.insert(device.id.clone(), snap.clone());
                        }
                    }
                }
                Ok(snap)
            }
            Err(CoreError::FrameNoise(noise)) => {
                for _ in 0..Self::NOISE_RETRIES {
                    match self.bus.poll_device(device) {
                        Ok(frame) => {
                            let snap = self.snap_from_frame(device, &frame, t0.elapsed().as_secs_f64() * 1000.0);
                            self.snapshots.insert(device.id.clone(), snap.clone());
                            self.noise_counts.remove(&device.id);
                            self.retry_state.remove(&device.id);
                            return Ok(snap);
                        }
                        Err(CoreError::FrameNoise(_)) => continue,
                        Err(_) => break,
                    }
                }
                let exc = CoreError::FrameNoise(noise);
                self.note_noise(device, &exc, &old)
            }
            Err(exc) => {
                let latency = t0.elapsed().as_secs_f64() * 1000.0;
                let mut snap = DeviceSnapshot {
                    device_id: device.id.clone(), unit_id: device.unit_id.clone(), online: false,
                    error: exc.to_string(), latency_ms: Some(latency),
                    firmware: old.firmware.clone(), control_variable: old.control_variable.clone(),
                    unit_label: old.unit_label.clone(), decimals: old.decimals,
                    retry_count: old.retry_count, next_retry_s: old.next_retry_s,
                    model: old.model.clone(), serial: old.serial.clone(),
                    data_table: old.data_table.clone(), table_rows: old.table_rows.clone(),
                    total: old.total, gauge_zero: old.gauge_zero,
                    ..DeviceSnapshot::default()
                };
                snap.online = false;
                self.snapshots.insert(device.id.clone(), snap.clone());
                if let Some(w) = warnings { w.push(format!("{}: {exc}", device.id)); }
                Ok(snap)
            }
        }
    }

    const EEPROM_BUDGET: i64 = 2;

    fn note_eeprom_write(&mut self, device: &DeviceConfig, what: &str) -> CoreResult<()> {
        let count = self.eeprom_writes.get(&device.id).copied().unwrap_or(0) + 1;
        self.eeprom_writes.insert(device.id.clone(), count);
        if count > Self::EEPROM_BUDGET {
            return Err(CoreError::Transport(format!("{}: 本次会话已写 EEPROM {} 次，达到上限 {}；{what} 被拒绝",
                device.unit_id, count - 1, Self::EEPROM_BUDGET)));
        }
        self.log("WARN", &format!("{}: EEPROM 写入 {what}（{count}/{}）", device.unit_id, Self::EEPROM_BUDGET));
        Ok(())
    }

    fn apply_auto_dialect(&mut self, device: &DeviceConfig) {
        let mode = device.setpoint_mode.to_lowercase();
        if mode != "auto" && !mode.is_empty() { return; }
        let detected = match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| self.bus.detect_setpoint_dialect(device))) {
            Ok(d) => d,
            Err(_) => { self.log("WARN", &format!("{}: 方言探测失败", device.unit_id)); return; }
        };
        if let Some(d) = self.cfg.devices.iter_mut().find(|d| d.id == device.id) { d.setpoint_mode = detected.clone(); }
        self.dialect_notes.insert(device.id.clone(), detected.clone());
        self.log("INFO", &format!("{}: 设定值方言自动识别为 {}", device.unit_id, if detected == "text" { "明文" } else { "刻度" }));
    }

    fn snap_from_frame(&mut self, device: &DeviceConfig, frame: &Frame, latency_ms: f64) -> DeviceSnapshot {
        let old = self.snapshots.get(&device.id).cloned();
        let decimals = if !frame.raw.is_empty() {
            infer_setpoint_decimals(&frame.raw, device.setpoint_index)
        } else if let Some(o) = &old { o.decimals } else { device.decimals };
        let gauge_zero = self.capture_zero(&device.id, frame.pressure());
        DeviceSnapshot {
            device_id: device.id.clone(),
            unit_id: frame.unit_id.clone(),
            online: true,
            setpoint: frame.setpoint(),
            mass_flow: frame.mass_flow(),
            volumetric_flow: frame.volumetric_flow(),
            pressure: frame.pressure(),
            temperature: frame.temperature(),
            gas: frame.gas.clone(),
            status: frame.status.clone(),
            raw: frame.raw.clone(),
            latency_ms: Some(latency_ms),
            firmware: old.as_ref().map(|o| o.firmware.clone()).unwrap_or_default(),
            control_variable: old.as_ref().map(|o| o.control_variable.clone()).unwrap_or_default(),
            unit_label: old.as_ref().map(|o| o.unit_label.clone()).unwrap_or_default(),
            decimals,
            total: frame.total(),
            gauge_zero,
            data_table: old.as_ref().map(|o| o.data_table.clone()).unwrap_or_default(),
            model: old.as_ref().map(|o| o.model.clone()).unwrap_or_default(),
            serial: old.as_ref().map(|o| o.serial.clone()).unwrap_or_default(),
            ..DeviceSnapshot::default()
        }
    }

    fn reset_zero(&mut self, device_id: &str) {
        self.zero_pressure.remove(device_id);
        self.zero_window.remove(device_id);
        self.zero_started.remove(device_id);
        self.zero_last.remove(device_id);
    }

    const ZERO_WINDOW_S: f64 = 8.0;
    const ZERO_GAP_S: f64 = 2.0;

    fn capture_zero(&mut self, device_id: &str, pressure: Option<f64>) -> Option<f64> {
        if let Some(v) = self.zero_pressure.get(device_id) { return Some(*v); }
        let pressure = pressure?;
        let now = Instant::now();
        let last = self.zero_last.get(device_id).copied();
        let window = self.zero_window.entry(device_id.to_string()).or_default();
        if let Some(last) = last { if now.duration_since(last).as_secs_f64() > Self::ZERO_GAP_S { window.clear(); } }
        if window.is_empty() { self.zero_started.insert(device_id.to_string(), now); }
        window.push(pressure);
        let len = window.len();
        let mean = window.iter().sum::<f64>() / len as f64;
        self.zero_last.insert(device_id.to_string(), now);
        let started = self.zero_started.get(device_id).copied().unwrap_or(now);
        let elapsed = now.duration_since(started).as_secs_f64();
        if len >= 2 && (elapsed >= Self::ZERO_WINDOW_S || len >= 60) {
            let spread = window.iter().cloned().fold(f64::MIN, f64::max) - window.iter().cloned().fold(f64::MAX, f64::min);
            self.zero_pressure.insert(device_id.to_string(), mean);
            let msg = format!("{device_id}: 表压零点取设备连接后 {elapsed:.1} s 内 {len} 次读数的平均 {mean:.3} PSIA（{:.1} kPa，极差 {spread:.3} PSI），后续表压相对它计算。", mean * 6.894757);
            self.log("INFO", &msg);
            return Some(mean);
        }
        Some(mean)
    }

    fn schedule_retry(&mut self, device: &DeviceConfig) {
        let mut state = self.retry_state.get(&device.id).cloned().unwrap_or_default();
        state.attempts += 1;
        let attempts = state.attempts;
        let delay = (0.5 * 2f64.powi((attempts - 1).min(4) as i32)).min(5.0);
        state.next = Some(Instant::now() + Duration::from_secs_f64(delay));
        self.retry_state.insert(device.id.clone(), state);
        let (retry_count, next_retry_s, last_error) = if let Some(snap) = self.snapshots.get_mut(&device.id) {
            snap.retry_count = attempts;
            snap.next_retry_s = Some(delay);
            (snap.retry_count, snap.next_retry_s, snap.error.clone())
        } else { (attempts, Some(delay), String::new()) };
        let _ = (retry_count, next_retry_s);
        if attempts == 1 || attempts % 5 == 0 {
            let recent = if last_error.is_empty() { "无响应".to_string() } else { last_error };
            self.log("WARN", &format!("{}（Unit {} / 串口 {}）自动重试第 {attempts} 次，{delay:.1}s 后重新轮询；最近错误：{recent}",
                device.label, device.unit_id, device.port_id));
        }
    }

    pub fn set_read_only(&mut self, flag: bool) {
        self.read_only = flag;
        self.bus.set_read_only(flag);
    }

    pub fn poll_all(&mut self) -> Vec<DeviceSnapshot> {
        if !self.connected { return self.snapshot_list(); }
        let now = Instant::now();
        let devices: Vec<DeviceConfig> = self.cfg.devices.clone();
        for device in &devices {
            if !device.enabled { continue; }
            let should_skip = {
                let snap = self.snapshots.get(&device.id);
                let state = self.retry_state.get(&device.id);
                match (snap, state) {
                    (Some(snap), Some(state)) if !snap.online => {
                        if let Some(next) = state.next {
                            if now < next {
                                let remaining = next.duration_since(now).as_secs_f64().max(0.0);
                                Some(remaining)
                            } else { None }
                        } else { None }
                    }
                    _ => None,
                }
            };
            if let Some(remaining) = should_skip {
                if let Some(snap) = self.snapshots.get_mut(&device.id) { snap.next_retry_s = Some(remaining); }
                continue;
            }
            let new_snap = self.poll_one(device, false, None);
            match new_snap {
                Ok(snap) if snap.online => { self.retry_state.remove(&device.id); }
                Ok(_) => { self.schedule_retry(device); }
                Err(_) => { self.schedule_retry(device); }
            }
        }
        self.snapshot_list()
    }

    pub fn reconnect(&mut self) -> ConnectionResult {
        let safe = self.safe_latch;
        self.bus.disconnect();
        self.connected = false;
        if safe {
            for snap in self.snapshots.values_mut() { snap.online = false; }
        }
        let result = self.connect();
        self.safe_latch = safe;
        result
    }

    pub fn snapshot_list(&self) -> Vec<DeviceSnapshot> {
        self.cfg.devices.iter().filter(|d| d.enabled)
            .filter_map(|d| self.snapshots.get(&d.id).cloned()).collect()
    }

    // ------------------------------------------------------------------ preflight
    pub fn preflight(&self, condition: &Condition) -> (Vec<String>, Vec<String>) {
        let mut errors: Vec<String> = Vec::new();
        let mut warnings: Vec<String> = Vec::new();
        if !self.connected { errors.push("尚未连接设备。".into()); }
        if self.safe_latch { warnings.push("当前处于安全归零锁；成功应用新工况后会解除。".into()); }
        errors.extend(condition.errors.clone());
        warnings.extend(condition.warnings.clone());
        if condition.targets.is_empty() {
            errors.push("没有已关联的设备来源列，未执行任何写入；请先在设备卡片选择来源列。".into());
        }
        for device in &self.cfg.devices {
            if !device.enabled { continue; }
            let snap = self.snapshots.get(&device.id);
            let Some(target_raw) = condition.targets.get(&device.id).copied() else { continue; };
            if !target_raw.is_finite() { errors.push(format!("{}: 目标值不是有限数字。", device.id)); continue; }
            let target = round_to_decimals(target_raw, device.decimals);
            if device.full_scale <= 0.0 { errors.push(format!("{}: 满量程未确认，禁止应用；请先在设备设置中填写。", device.id)); continue; }
            if device.max_setpoint <= 0.0 { errors.push(format!("{}: 最大设定值未确认，禁止应用。", device.id)); continue; }
            let limit = device.full_scale.min(device.max_setpoint);
            if target < 0.0 { errors.push(format!("{}: 目标 {} < 0。", device.id, format_g(target, 6))); }
            if limit > 0.0 && target.abs() > limit + 1e-9 {
                errors.push(format!("{}: 目标 {} 超出允许上限 {} {}。", device.id, format_g(target, 6), format_g(limit, 6), device.unit));
            }
            let online = snap.map(|s| s.online).unwrap_or(false);
            if snap.is_none() || !online {
                errors.insert(0, format!("{}: 离线，不能应用。", device.id));
                continue;
            }
            let snap = snap.unwrap();
            if !snap.status.is_empty() {
                let critical: Vec<&str> = snap.status.iter().filter(|s| *s == "ADC" || *s == "OPL").map(|s| s.as_str()).collect();
                if !critical.is_empty() { errors.push(format!("{}: 设备状态 {}，禁止应用。", device.id, critical.join(","))); }
            }
            if device.gas_check {
                if snap.gas.is_empty() { errors.push(format!("{}: 无法从数据帧确认气体。", device.id)); }
                else if !gas_matches(&device.gas, &snap.gas) {
                    errors.push(format!("{}: 设备回读气体 {}，与期望 {} 不一致（列声明或设备设置）。", device.id, snap.gas, device.gas));
                }
            }
            if PRESSURE_CONTROL.contains(&snap.control_variable.as_str()) {
                errors.push(format!("{}: 控制变量是 {}，不是流量。", device.id, snap.control_variable));
            } else if snap.control_variable.is_empty() && device.strict_control_check {
                errors.push(format!("{}: 无法确认控制变量是流量。", device.id));
            } else if snap.control_variable.is_empty() {
                warnings.push(format!("{}: 未能读取控制变量，请人工确认是流量控制。", device.id));
            }
            if !device.unit.is_empty() && snap.unit_label.is_empty() && device.strict_control_check {
                errors.push(format!("{}: 未能读取设备单位，无法确认 {} 的写入刻度。", device.id, device.unit));
            } else if !snap.unit_label.is_empty() && !device.unit.is_empty() && !same_unit(&snap.unit_label, &device.unit) {
                errors.push(format!("{}: 设备单位 {} 与配置 {} 不一致。", device.id, snap.unit_label, device.unit));
            }
        }
        (errors.iter().map(|m| self.humanize(m)).collect(), warnings.iter().map(|m| self.humanize(m)).collect())
    }

    fn device_name(&self, device: &DeviceConfig) -> String {
        let gas = self.snapshots.get(&device.id).map(|s| s.gas.clone()).unwrap_or_default();
        if !device.unit_id.is_empty() {
            if gas.is_empty() { format!("Unit {}", device.unit_id) } else { format!("Unit {} · {}", device.unit_id, gas) }
        } else if !device.label.is_empty() { device.label.clone() } else { device.id.clone() }
    }

    fn humanize(&self, message: &str) -> String {
        let mut out = message.to_string();
        for device in &self.cfg.devices {
            let name = self.device_name(device);
            out = out.replace(&format!("{}:", device.id), &format!("{name}:"));
            out = out.replace(&format!("{} ", device.id), &format!("{name} "));
        }
        out
    }

    // ------------------------------------------------------------------ apply / shut
    /// Configured device for a control-port register call, or the Python-compatible error text.
    fn device_for_register(&self, device_id: &str) -> CoreResult<DeviceConfig> {
        if !self.connected { return Err(CoreError::Transport("尚未连接设备".into())); }
        self.cfg.devices.iter().find(|d| d.id == device_id).cloned()
            .ok_or_else(|| CoreError::Transport(format!("没有设备 {device_id}")))
    }

    /// Read one Alicat register ($$R). Read-only, no EEPROM write.
    pub fn read_register(&mut self, device_id: &str, reg: i64) -> CoreResult<String> {
        let device = self.device_for_register(device_id)?;
        let command = crate::protocol::build_register_read(&device.unit_id, reg);
        let lines = self.bus.raw_transact(&device, &command, None, 1)?;
        Ok(lines.into_iter().last().unwrap_or_default())
    }

    /// The LS answer: setpoint, unit code and unit text as the device sees it.
    pub fn read_units_line(&mut self, device_id: &str) -> CoreResult<String> {
        let device = self.device_for_register(device_id)?;
        let command = format!("{}LS", device.unit_id);
        let lines = self.bus.raw_transact(&device, &command, None, 1)?;
        Ok(lines.into_iter().last().unwrap_or_default())
    }

    /// The MB-style register table (??D*), read only; lines joined with " | " like the Python window.
    pub fn read_device_table(&mut self, device_id: &str) -> CoreResult<String> {
        let device = self.device_for_register(device_id)?;
        let command = format!("{}??D*", device.unit_id);
        let lines = self.bus.raw_transact(&device, &command, Some(900), 40)?;
        Ok(lines.iter().map(|l| l.trim().to_string()).filter(|l| !l.is_empty()).collect::<Vec<_>>().join(" | "))
    }

    /// Write a register back with the value it already holds (one EEPROM cycle; the device state
    /// cannot change: any mismatch between read and write target aborts before writing).
    pub fn write_register_same(&mut self, device_id: &str, reg: i64) -> CoreResult<crate::registers::RegisterSameResult> {
        if self.read_only { return Err(CoreError::ReadOnlyViolation("只读安全模式：禁止写寄存器".into())); }
        let device = self.device_for_register(device_id)?;
        let before = self.read_register(device_id, reg)?;
        let value = crate::registers::parse_register_number(&before)
            .ok_or_else(|| CoreError::Transport(format!("回读里没有数值：{before:?}")))?;
        let command = crate::protocol::build_register_write(&device.unit_id, reg, &value);
        let after_lines = self.bus.raw_transact(&device, &command, None, 1)?;
        let after = after_lines.into_iter().last().unwrap_or_default();
        Ok(crate::registers::RegisterSameResult { register: reg, value, command, before, after })
    }

    /// Write one register, but only if it still holds expect_current. The expected value is the
    /// operator's declaration of the device state; a mismatch aborts before anything is written.
    pub fn write_register(&mut self, device_id: &str, reg: i64, value: i64, expect_current: i64) -> CoreResult<crate::registers::RegisterWriteResult> {
        if self.read_only { return Err(CoreError::ReadOnlyViolation("只读安全模式：禁止写寄存器".into())); }
        let device = self.device_for_register(device_id)?;
        let before = self.read_register(device_id, reg)?;
        let digits = crate::registers::parse_register_number(&before)
            .ok_or_else(|| CoreError::Transport(format!("回读里没有数值：{before:?}")))?;
        let current = crate::registers::register_current(&digits)
            .ok_or_else(|| CoreError::Transport(format!("回读里没有数值：{before:?}")))?;
        if current != expect_current {
            return Err(CoreError::Transport(format!("寄存器 {reg} 当前是 {current}，与声明的 {expect_current} 不符，未写入")));
        }
        let command = crate::protocol::build_register_write(&device.unit_id, reg, value);
        let reply_lines = self.bus.raw_transact(&device, &command, None, 1)?;
        let reply = reply_lines.into_iter().last().unwrap_or_default();
        let after = self.read_register(device_id, reg)?;
        Ok(crate::registers::RegisterWriteResult { register: reg, current, target: value, command, reply, after })
    }

    pub fn apply_condition(&mut self, condition: &Condition) -> ApplyResult {
        let started = Instant::now();
        let ts = now_ts();
        if self.read_only {
            let msg = "只读安全模式：禁止修改流量或阀门状态。".to_string();
            self.log("WARN", &msg);
            return ApplyResult { success: false, message: msg, condition: Some(condition.clone()), timestamp: ts, ..ApplyResult::default() };
        }
        let (errors, warnings) = self.preflight(condition);
        if !errors.is_empty() {
            let msg = format!("预检失败：{}", errors.iter().take(6).cloned().collect::<Vec<_>>().join("；"));
            self.log("ERROR", &msg);
            return ApplyResult { success: false, message: msg, condition: Some(condition.clone()), timestamp: ts, ..ApplyResult::default() };
        }
        let writable: Vec<DeviceConfig> = self.cfg.devices.iter()
            .filter(|d| d.enabled && condition.targets.contains_key(&d.id)).cloned().collect();
        if writable.is_empty() {
            let msg = "没有已启用且已关联的目标设备，未执行任何写入。".to_string();
            self.log("ERROR", &msg);
            return ApplyResult { success: false, message: msg, condition: Some(condition.clone()), timestamp: ts, ..ApplyResult::default() };
        }
        let all_devices = self.cfg.devices.clone();
        for device in &all_devices {
            if !device.enabled || !condition.targets.contains_key(&device.id) { continue; }
            let hold = self.snapshots.get(&device.id).map(|s| s.status.iter().any(|x| x == "HLD")).unwrap_or(false);
            if hold {
                match self.bus.cancel_hold(device) {
                    Ok(_) => { self.log("INFO", &format!("{}: 已取消阀门保持。", device.id)); }
                    Err(exc) => {
                        let msg = format!("{}: 取消阀门保持失败：{exc}", device.id);
                        self.log("ERROR", &msg);
                        let shut = self.shut_all();
                        return ApplyResult {
                            success: false, message: msg, condition: Some(condition.clone()),
                            duration_ms: started.elapsed().as_secs_f64() * 1000.0,
                            fail_safe_message: shut.message, timestamp: ts, ..ApplyResult::default()
                        };
                    }
                }
            }
        }
        let mut entries: Vec<ApplyEntry> = Vec::new();
        let mut t_first: Option<Instant> = None;
        let mut t_last: Option<Instant> = None;
        let mut apply_error = String::new();
        let mut start_actual: BTreeMap<String, Option<f64>> = BTreeMap::new();
        for d in &all_devices {
            if d.enabled {
                start_actual.insert(d.id.clone(), self.snapshots.get(&d.id).and_then(|s| s.mass_flow));
            }
        }
        let targets: Vec<(DeviceConfig, f64)> = all_devices.iter()
            .filter(|d| d.enabled && condition.targets.contains_key(&d.id))
            .map(|d| { let raw = condition.targets[&d.id]; (d.clone(), round_to_decimals(raw, d.decimals)) }).collect();
        let rounded_notes: Vec<String> = targets.iter().filter_map(|(d, target)| {
            let raw = condition.targets[&d.id];
            if (raw - target).abs() > 1e-12 { Some(format!("{} {}→{}", d.id, format_g(raw, 6), format_g(*target, 6))) } else { None }
        }).collect();
        if !rounded_notes.is_empty() {
            self.log("INFO", &format!("按设备精度四舍五入：{}", rounded_notes.join("；")));
        }
        let ramp_s = self.cfg.safety.ramp_seconds.max(0.0);
        if ramp_s > 0.0 {
            let mut start_values: BTreeMap<String, f64> = BTreeMap::new();
            for (d, _) in &targets {
                let v = self.snapshots.get(&d.id).and_then(|s| s.setpoint).unwrap_or(0.0);
                start_values.insert(d.id.clone(), v);
            }
            let steps = ((ramp_s / 0.1) as i64).max(1);
            'ramp: for step in 1..=steps {
                for (d, target) in &targets {
                    let start_v = start_values[&d.id];
                    let value = start_v + (*target - start_v) * step as f64 / steps as f64;
                    match self.bus.set_setpoint(d, value) {
                        Ok(_) => {
                            if step == steps { t_last = Some(Instant::now()); }
                            if t_first.is_none() { t_first = Some(Instant::now()); }
                        }
                        Err(exc) => { apply_error = format!("{}: 斜坡写入失败：{exc}", d.id); break 'ramp; }
                    }
                }
                std::thread::sleep(Duration::from_millis(100));
            }
        }
        if apply_error.is_empty() {
            for (d, target) in &targets {
                let result: Result<(), CoreError> = (|| {
                    let frame = self.bus.set_setpoint(d, *target)?;
                    if t_first.is_none() { t_first = Some(Instant::now()); }
                    t_last = Some(Instant::now());
                    let mut entry = self.entry(d, *target, &frame, start_actual.get(&d.id).copied().unwrap_or(None));
                    let tolerance = setpoint_tolerance(d, self.cfg.safety.verify_tolerance);
                    if entry.readback.map(|r| (r - *target).abs() > tolerance).unwrap_or(true) {
                        let frame2 = self.bus.set_setpoint(d, *target)?;
                        entry = self.entry(d, *target, &frame2, start_actual.get(&d.id).copied().unwrap_or(None));
                    }
                    if entry.readback.map(|r| (r - *target).abs() > tolerance).unwrap_or(true) {
                        return Err(CoreError::Transport(format!("回读 setpoint={:?}，目标={:?}，超出容差 {}", entry.readback, target, tolerance)));
                    }
                    if entry.status.iter().any(|s| s == "ADC" || s == "OPL") {
                        return Err(CoreError::Transport(format!("设备状态异常：{}", entry.status.join(","))));
                    }
                    entries.push(entry);
                    Ok(())
                })();
                if let Err(exc) = result {
                    apply_error = format!("{}: {exc}", d.id);
                    entries.push(ApplyEntry {
                        device_id: d.id.clone(), label: d.label.clone(), target: Some(*target),
                        readback: None, actual: None, unit: d.unit.clone(), unit_id: d.unit_id.clone(),
                        actual_start: start_actual.get(&d.id).copied().unwrap_or(None),
                        error: exc.to_string(), ..ApplyEntry::default()
                    });
                    break;
                }
            }
        }
        let duration = started.elapsed().as_secs_f64() * 1000.0;
        let skew = match (t_first, t_last) {
            (Some(a), Some(b)) if b >= a => Some(b.duration_since(a).as_secs_f64() * 1000.0),
            (Some(_), Some(_)) => Some(0.0),
            _ => None,
        };
        if !apply_error.is_empty() {
            self.log("ERROR", &format!("应用失败：{apply_error}"));
            let mut fail_msg = String::new();
            if self.cfg.safety.on_failure == "shut_all" {
                let shut = self.shut_all();
                fail_msg = shut.message;
            }
            self.safe_latch = true;
            let mut msg = format!("应用失败：{apply_error}");
            if !fail_msg.is_empty() { msg.push('；'); msg.push_str(&fail_msg); }
            return ApplyResult {
                success: false, message: msg, condition: Some(condition.clone()), entries,
                duration_ms: duration, skew_ms: skew, fail_safe_message: fail_msg, timestamp: ts,
            };
        }
        std::thread::sleep(Duration::from_millis(150));
        for device in &all_devices {
            if !device.enabled { continue; }
            let _ = self.poll_one(device, false, None);
            if let Some(entry) = entries.iter_mut().find(|e| e.device_id == device.id) {
                if let Some(snap) = self.snapshots.get(&device.id) {
                    entry.actual = snap.mass_flow;
                    entry.status = snap.status.clone();
                }
            }
        }
        let duration = started.elapsed().as_secs_f64() * 1000.0;
        if entries.is_empty() {
            let msg = "应用未产生任何设备写入，已按失败处理。".to_string();
            self.log("ERROR", &msg);
            self.safe_latch = true;
            return ApplyResult { success: false, message: msg, condition: Some(condition.clone()), entries, duration_ms: duration, timestamp: ts, ..ApplyResult::default() };
        }
        self.safe_latch = false;
        self.last_condition = Some(condition.clone());
        let success = ApplyResult {
            success: true, message: format!("已应用 {}", condition.display_name()), condition: Some(condition.clone()),
            entries, duration_ms: duration, skew_ms: skew, timestamp: ts, ..ApplyResult::default()
        };
        self.last_apply = Some(success.clone());
        if !warnings.is_empty() {
            self.log("WARN", &warnings.iter().take(4).cloned().collect::<Vec<_>>().join("；"));
        }
        let mut success_msg = format!("应用成功：{}，耗时 {duration:.0} ms", condition.display_name());
        if let Some(s) = skew { success_msg.push_str(&format!("，首尾差 {s:.0} ms")); }
        self.log("INFO", &success_msg);
        success
    }

    fn entry(&self, device: &DeviceConfig, target: f64, frame: &Frame, actual_start: Option<f64>) -> ApplyEntry {
        let decimals = if device.decimals == 0 { 4 } else { device.decimals };
        ApplyEntry {
            device_id: device.id.clone(), label: device.label.clone(), target: Some(target),
            readback: frame.setpoint(), actual: frame.mass_flow(), unit: device.unit.clone(),
            unit_id: device.unit_id.clone(), actual_start,
            status: frame.status.clone(),
            command: build_setpoint(&device.unit_id, target, decimals),
            frame: frame.raw.clone(),
            ..ApplyEntry::default()
        }
    }

    pub fn change_gas(&mut self, device_id: &str, gas: &str) -> (bool, String) {
        if self.read_only { return (false, "只读安全模式：禁止修改气体。".into()); }
        let Some(device) = self.device_by_id(device_id).cloned() else { return (false, format!("{device_id}: 设备未启用")); };
        if !device.enabled { return (false, format!("{device_id}: 设备未启用")); }
        if !self.connected { return (false, "尚未连接设备。".into()); }
        for other in self.cfg.devices.clone() {
            if !other.enabled { continue; }
            if let Some(snap) = self.snapshots.get(&other.id) {
                if let Some(setpoint) = snap.setpoint {
                    if setpoint.abs() > 1e-9 {
                        let msg = format!("{}: 设定 {} {} 非零，禁止修改气体；请先全部归零。", other.label, format_g(setpoint, 6), other.unit);
                        self.log("WARN", &msg);
                        return (false, msg);
                    }
                }
            }
        }
        if let Err(exc) = self.note_eeprom_write(&device, "改气体") {
            let msg = format!("{}: 气体写入失败：{exc}", device.label);
            self.log("ERROR", &msg);
            return (false, msg);
        }
        if let Err(exc) = self.bus.set_gas(&device, gas) {
            let msg = format!("{}: 气体写入失败：{exc}", device.label);
            self.log("ERROR", &msg);
            return (false, msg);
        }
        if let Some(d) = self.cfg.devices.iter_mut().find(|d| d.id == device_id) { d.gas = gas.to_string(); }
        let msg = format!("{}: 气体已写入设备并回读确认 → {gas}", device.label);
        self.log("INFO", &msg);
        (true, msg)
    }

    pub fn change_units(&mut self, device_id: &str, unit: &str) -> (bool, String) {
        let Some(device) = self.device_by_id(device_id).cloned() else { return (false, format!("{device_id}: 没有这台设备")); };
        let target = unit.trim().to_uppercase();
        if target.is_empty() { return (false, format!("{}: 目标单位为空", if device.label.is_empty() { device_id } else { &device.label })); }
        if self.read_only { return (false, format!("{}: 只读安全模式，未修改设备单位。", device.label)); }
        let readback = normalize_unit(self.snapshots.get(&device.id).map(|s| s.unit_label.clone()).unwrap_or_default().as_str());
        if !readback.is_empty() && same_unit(&readback, &target) {
            if let Some(d) = self.cfg.devices.iter_mut().find(|d| d.id == device_id) { d.unit = target.clone(); }
            return (true, format!("{}: 设备单位已经是 {target}，无需改动。", device.label));
        }
        (false, format!("{}: 设备单位写入已停用（操作员决策）；设备保持 {}，Excel 列的 {} 由软件换算",
            device.label, if readback.is_empty() { "原单位".to_string() } else { readback }, target))
    }

    pub fn tare_device(&mut self, device_id: &str, confirm_zero_flow: bool, min_interval_s: f64) -> (bool, String) {
        let Some(device) = self.device_by_id(device_id).cloned() else { return (false, format!("{device_id}: no such device")); };
        if self.read_only { return (false, format!("{}: 只读安全模式，未执行零点校验。", device.label)); }
        if !self.connected { return (false, format!("{}: 尚未连接，无法零点校验。", device.label)); }
        let snap = match self.snapshots.get(&device.id) { Some(s) if s.online => s.clone(), _ => return (false, format!("{}: 设备离线，无法零点校验。", device.label)) };
        let now = Instant::now();
        if let Some(last) = self.tare_at.get(&device.id).copied() {
            let since = now.duration_since(last).as_secs_f64();
            if since < min_interval_s {
                let wait_s = (min_interval_s - since) as i64;
                return (false, format!("{}: 距上次调零不足 {} 秒，请等待 {} 秒（保护 EEPROM）。", device.label, min_interval_s as i64, wait_s));
            }
        }
        let zero_tol = (0.001 * device.full_scale.max(0.0)).max(1e-9);
        if let Some(setpoint) = snap.setpoint {
            if setpoint.abs() > zero_tol {
                return (false, format!("{}: 设定值为 {}，未归零；调零前必须先把设定值归零并停止控制。", device.label, format_g(setpoint, 6)));
            }
        }
        let flow_floor = (0.01 * device.full_scale.max(0.0)).max(1e-9);
        let flows: Vec<f64> = [snap.mass_flow, snap.volumetric_flow].into_iter().flatten().collect();
        if !flows.is_empty() {
            let max_abs = flows.iter().map(|v| v.abs()).fold(0.0, f64::max);
            if max_abs > flow_floor {
                return (false, format!("{}: 流量读数 {}，不为零；调零前必须关断气源。", device.label, format_g(max_abs, 6)));
            }
        }
        if !confirm_zero_flow { return (false, format!("{}: 未确认零流量，已取消。", device.label)); }
        // Cross-process EEPROM protection: the in-memory tare_at / eeprom_writes only cover this Engine (one process).
        // On ustc-mw 2026-12-23 Unit B (CH4 B · COM4 / scan_b) was tared by the GUI at 16:58:04 and then again by
        // alicatd's RPC at ~17:07 because neither process could see the other's timer (two EEPROM writes in ~10 min).
        // For the real serial bus the last successful tare per physical unit id is persisted to <logs>/tare-history.json,
        // so the 600 s guard now also holds across the window, alicatd and CLI processes. Simulator/stub buses have no
        // EEPROM and keep the in-memory guard only.
        let real_bus = self.bus.as_any_mut().downcast_mut::<crate::bus::AlicatBus>().is_some();
        let history_path = tare_history_path();
        if real_bus {
            let history = read_tare_history(&history_path);
            if let Some(wait_s) = persisted_tare_wait(&history, &device.unit_id, unix_now(), min_interval_s) {
                return (false, format!("{}: 距上次调零不足 {} 秒，请等待 {} 秒（保护 EEPROM）。", device.label, min_interval_s as i64, wait_s.max(0)));
            }
        }
        let before = (snap.mass_flow, snap.pressure, snap.temperature);
        if let Err(exc) = self.note_eeprom_write(&device, "调零") {
            let msg = format!("{}: 调零被拒绝：{exc}", device.label);
            self.log("ERROR", &msg);
            return (false, msg);
        }
        let answer = match self.bus.tare_device(&device) {
            Ok(a) => a,
            Err(exc) => { let msg = format!("{}: 调零被拒绝：{exc}", device.label); self.log("ERROR", &msg); return (false, msg); }
        };
        self.tare_at.insert(device.id.clone(), Instant::now());
        if real_bus {
            let mut history = read_tare_history(&history_path);
            history.insert(device.unit_id.clone(), unix_now());
            write_tare_history(&history_path, &history);
        }
        self.log("INFO", &format!("{}: 已发送调零命令 {}，设备应答 {:?}", device.label, build_tare(&device.unit_id), answer));
        let after_snap = match self.poll_one(&device, false, None) { Ok(s) => s, Err(e) => { return (false, format!("{}: 调零后轮询失败：{e}", device.label)); } };
        if !after_snap.online {
            return (true, format!("{}: 调零命令已发送，但回读失败（{}）。", device.label, after_snap.error));
        }
        self.log("INFO", &format!("{}: 调零后流量 {:?}（调零前 {:?}），压力 {:?}，温度 {:?}。",
            device.label, after_snap.mass_flow, before.0, after_snap.pressure, after_snap.temperature));
        (true, format!("{}: 调零完成，调零后流量 {:?}，压力 {:?} PSIA。", device.label, after_snap.mass_flow, after_snap.pressure))
    }

    pub fn shut_all(&mut self) -> ShutResult {
        let ts = now_ts();
        let mut entries: Vec<ApplyEntry> = Vec::new();
        let mut errors: Vec<String> = Vec::new();
        if self.read_only {
            return ShutResult { success: false, message: "只读安全模式：禁止发送归零/关阀命令。".into(), entries, partial: true, timestamp: ts };
        }
        if !self.connected {
            return ShutResult { success: false, message: "尚未连接，无法归零。".into(), entries, partial: true, timestamp: ts };
        }
        let devices = self.cfg.devices.clone();
        for device in &devices {
            if !device.enabled { continue; }
            match self.bus.shut_device(device) {
                Ok(frame) => {
                    let mut entry = self.entry(device, 0.0, &frame, None);
                    let tolerance = setpoint_tolerance(device, self.cfg.safety.verify_tolerance);
                    if let Some(rb) = entry.readback {
                        if rb.abs() > tolerance {
                            entry.error = format!("归零回读 setpoint={rb}，超出容差 {tolerance}");
                            errors.push(format!("{}: {}", device.id, entry.error));
                        }
                    }
                    if self.cfg.safety.hard_shut {
                        if let Err(exc) = self.bus.hold_closed(device) {
                            let prefix = if entry.error.is_empty() { String::new() } else { format!("{}；", entry.error) };
                            entry.error = format!("{prefix}HC 兜底失败：{exc}");
                            errors.push(format!("{}: HC 兜底失败：{exc}", device.id));
                        }
                    }
                    entries.push(entry);
                }
                Err(exc) => {
                    match self.bus.hold_closed(device) {
                        Ok(frame) => {
                            let mut entry = self.entry(device, 0.0, &frame, None);
                            entry.error = format!("S0 失败，已用 HC 关闭阀门：{exc}");
                            errors.push(format!("{}: {}", device.id, entry.error));
                            entries.push(entry);
                            self.log("WARN", &format!("{}: S0 失败，已发 HC。", device.id));
                        }
                        Err(exc2) => {
                            entries.push(ApplyEntry {
                                device_id: device.id.clone(), label: device.label.clone(), target: Some(0.0),
                                readback: None, actual: None, unit: device.unit.clone(), unit_id: device.unit_id.clone(),
                                error: format!("S0 失败：{exc}; HC 失败：{exc2}"), ..ApplyEntry::default()
                            });
                            errors.push(format!("{}: {exc2}", device.id));
                            self.log("ERROR", &format!("{}: 归零失败：{exc2}", device.id));
                        }
                    }
                }
            }
        }
        for device in &devices {
            if device.enabled { let _ = self.poll_one(device, false, None); }
        }
        self.safe_latch = true;
        let partial = !errors.is_empty();
        if entries.is_empty() && errors.is_empty() {
            let msg = "没有可归零的设备。".to_string();
            self.log("ERROR", &msg);
            return ShutResult { success: false, message: msg, entries, partial: false, timestamp: ts };
        }
        let msg = if !partial { "全部归零完成。".to_string() } else { format!("部分归零：{}", errors.iter().take(4).cloned().collect::<Vec<_>>().join("；")) };
        self.log(if !partial { "INFO" } else { "ERROR" }, &msg);
        ShutResult { success: !partial, message: msg, entries, partial, timestamp: ts }
    }

    pub fn manual_setpoint(&mut self, device_id: &str, value: f64) -> (bool, String) {
        if self.read_only {
            let msg = "只读安全模式：禁止修改流量或阀门状态。".to_string();
            self.log("WARN", &msg);
            return (false, msg);
        }
        if self.safe_latch { return (false, "安全归零锁已置位；请先确认设备状态后再应用工况。".into()); }
        if !self.connected { return (false, "尚未连接设备。".into()); }
        let Some(device) = self.device_by_id(device_id).cloned() else { return (false, format!("设备 {device_id} 未启用。")); };
        if !device.enabled { return (false, format!("设备 {device_id} 未启用。")); }
        if !value.is_finite() || value < 0.0 { return (false, "手动设定值必须是非负有限数字。".into()); }
        let snap = match self.snapshots.get(&device.id) { Some(s) if s.online => s.clone(), _ => return (false, format!("{}: 设备离线，禁止手动写入。", device.label)) };
        if device.full_scale <= 0.0 || device.max_setpoint <= 0.0 {
            return (false, format!("{}: 满量程/最大设定未确认，禁止写入。", device.label));
        }
        let target = round_to_decimals(value, device.decimals);
        let limit = device.full_scale.min(device.max_setpoint);
        if target > limit + 1e-12 { return (false, format!("{}: 手动值 {} 超出上限 {}。", device.label, format_g(target, 6), format_g(limit, 6))); }
        if !snap.critical_status().is_empty() {
            return (false, format!("{}: 设备状态 {}，禁止手动写入。", device.label, snap.critical_status().join(",")));
        }
        if device.gas_check {
            if snap.gas.is_empty() { return (false, format!("{}: 无法确认回读气体。", device.label)); }
            if !gas_matches(&device.gas, &snap.gas) {
                return (false, format!("{}: 回读气体 {} 与配置 {} 不一致。", device.label, snap.gas, device.gas));
            }
        }
        if !device.unit.is_empty() && !snap.unit_label.is_empty() && !same_unit(&snap.unit_label, &device.unit) {
            return (false, format!("{}: 设备单位 {} 与配置 {} 不一致，禁止按错误刻度写入。", device.label, snap.unit_label, device.unit));
        }
        if !device.unit.is_empty() && snap.unit_label.is_empty() && device.strict_control_check {
            return (false, format!("{}: 未能读取设备单位，无法确认 {} 的写入刻度。", device.label, device.unit));
        }
        if PRESSURE_CONTROL.contains(&snap.control_variable.as_str()) {
            return (false, format!("{}: 当前控制变量是 {}，不是流量。", device.label, snap.control_variable));
        }
        let write_result: Result<(), CoreError> = (|| {
            let frame = self.bus.set_setpoint(&device, target)?;
            let readback = frame.setpoint().ok_or_else(|| CoreError::Transport("写入后没有 setpoint 回读".into()))?;
            let tolerance = setpoint_tolerance(&device, self.cfg.safety.verify_tolerance);
            if (readback - target).abs() > tolerance {
                return Err(CoreError::Transport(format!("回读 setpoint={readback}，目标={target}，超出容差 {tolerance}")));
            }
            let _ = self.poll_one(&device, false, None);
            Ok(())
        })();
        if let Err(exc) = write_result {
            let msg = format!("{}: 手动设定失败：{exc}", device.label);
            self.log("ERROR", &msg);
            return (false, msg);
        }
        let rounded_note = if (value - target).abs() > 1e-12 {
            format!("（输入 {}，按 {} 位精度四舍五入）", format_g(value, 6), device.decimals)
        } else { String::new() };
        let note = self.bus.take_write_note();
        let msg = format!("{}: 手动设定 {:.*} {}{}{}", device.label, device.decimals.max(0) as usize, target, device.unit, rounded_note,
            if note.is_empty() { String::new() } else { format!("；{note}") });
        self.log("INFO", &msg);
        (true, msg)
    }

    pub fn scan(&mut self) -> Vec<ScanRow> {
        if !self.connected { return Vec::new(); }
        self.bus.scan()
    }

    pub fn summary(&self) -> serde_json::Value {
        let list = self.snapshot_list();
        let online = list.iter().filter(|s| s.online).count();
        let total = list.len();
        serde_json::json!({
            "connected": self.connected,
            "read_only": self.read_only,
            "safe_latch": self.safe_latch,
            "online": online,
            "total": total,
            "reconnecting": total - online,
            "last_condition": self.last_condition.as_ref().map(|c| c.display_name()).unwrap_or_default(),
        })
    }
}


#[cfg(test)]
mod tare_history_guard_tests {
    use super::*;

    #[test]
    fn persisted_tare_wait_is_zero_until_interval_elapsed() {
        let mut h = BTreeMap::new();
        assert_eq!(persisted_tare_wait(&h, "B", 1_000, 600.0), None, "an unknown unit is not blocked");
        h.insert("B".to_string(), 1_000);
        assert_eq!(persisted_tare_wait(&h, "B", 1_004, 600.0), Some(596), "596 s left after 4 s");
        assert_eq!(persisted_tare_wait(&h, "B", 1_000, 600.0), Some(600));
        assert_eq!(persisted_tare_wait(&h, "B", 999, 600.0), Some(600), "a future timestamp (clock moved back) waits the full interval");
        assert_eq!(persisted_tare_wait(&h, "B", 1_600, 600.0), None, "at the interval boundary the guard opens");
        assert_eq!(persisted_tare_wait(&h, "A", 1_004, 600.0), None, "another unit is independent");
    }

    #[test]
    fn tare_history_roundtrips_and_ignores_corrupt_files() {
        let dir = std::env::temp_dir().join(format!("alicat-tare-history-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
        let path = dir.join("tare-history.json");
        let mut h = BTreeMap::new();
        h.insert("B".to_string(), 1_798_000_000_i64);
        write_tare_history(&path, &h);
        assert_eq!(read_tare_history(&path).get("B").copied(), Some(1_798_000_000));
        assert!(!path.with_extension("json.tmp").exists(), "atomic write leaves no temp file behind");
        std::fs::write(&path, b"not json").unwrap();
        assert!(read_tare_history(&path).is_empty(), "a corrupt ledger fails open (no device is locked out)");
        assert!(read_tare_history(&dir.join("missing.json")).is_empty());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
