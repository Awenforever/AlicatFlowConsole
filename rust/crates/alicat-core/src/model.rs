//! Data models shared by the Rust core (port of alicat_console/models.py).

use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;

pub const STATUS_CODES: [&str; 11] = [
    "ADC", "EXH", "HLD", "LCK", "MOV", "OPL", "OVR", "POV", "TMF", "TOV", "VOV",
];
pub const CRITICAL_STATUS: [&str; 2] = ["ADC", "OPL"];

pub fn is_status_code(token: &str) -> bool {
    STATUS_CODES.iter().any(|code| *code == token)
}

/// Gas-id register by firmware family: GP07 uses 46, 10v+ uses 125.
pub fn gas_register_for_firmware(firmware: &str) -> i64 {
    let text = firmware.trim().to_uppercase();
    if text.starts_with("GP") { 46 } else { 125 }
}

pub fn link_health(snapshots: &[DeviceSnapshot]) -> (&'static str, usize, usize) {
    let total = snapshots.len();
    let online = snapshots.iter().filter(|s| s.online).count();
    let state = if total > 0 && online == total { "ready" } else { "degraded" };
    (state, online, total)
}

pub type Extra = BTreeMap<String, Value>;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct PortConfig {
    pub id: String,
    pub port: String,
    pub vid: String,
    pub pid: String,
    pub serial_number: String,
    pub description: String,
    pub baud: i64,
    pub timeout_ms: i64,
    pub retries: i64,
    /// "ascii" (Alicat text protocol) or "modbus" (RTU).
    pub protocol: String,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for PortConfig {
    fn default() -> Self {
        Self {
            id: String::new(), port: String::new(), vid: String::new(), pid: String::new(),
            serial_number: String::new(), description: String::new(), baud: 19200,
            timeout_ms: 450, retries: 2, protocol: "ascii".into(), extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct DeviceConfig {
    pub id: String,
    pub label: String,
    pub gas: String,
    pub port_id: String,
    pub unit_id: String,
    pub unit: String,
    /// Experiment role: fuel / diluent / coflow / unknown.
    pub role: String,
    pub full_scale: f64,
    pub max_setpoint: f64,
    pub pipe_diameter_mm: f64,
    pub decimals: i64,
    pub gas_check: bool,
    pub strict_control_check: bool,
    pub enabled: bool,
    pub slave_address: i64,
    pub setpoint_mode: String,
    pub setpoint_counts: f64,
    pub gas_register: i64,
    pub setpoint_index: i64,
    pub notes: String,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for DeviceConfig {
    fn default() -> Self {
        Self {
            id: String::new(), label: String::new(), gas: String::new(), port_id: String::new(),
            unit_id: String::new(), unit: "SCCM".into(), role: "unknown".into(),
            full_scale: 0.0, max_setpoint: 0.0, pipe_diameter_mm: 0.0, decimals: 4,
            gas_check: true, strict_control_check: false, enabled: true, slave_address: 0,
            setpoint_mode: "auto".into(), setpoint_counts: 64000.0, gas_register: 0,
            setpoint_index: 4, notes: String::new(), extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct MappingConfig {
    pub device_id: String,
    pub column: String,
    pub header: String,
    /// Unit the Excel column is written in; empty means "already device units".
    pub unit: String,
    pub scale: f64,
    pub offset: f64,
    pub blank: String,
    pub enabled: bool,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for MappingConfig {
    fn default() -> Self {
        Self {
            device_id: String::new(), column: String::new(), header: String::new(),
            unit: String::new(), scale: 1.0, offset: 0.0, blank: "error".into(),
            enabled: true, extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct ExcelConfig {
    pub path: String,
    pub layout: String,
    pub sheets: Vec<String>,
    pub header_token: String,
    pub header_row: i64,
    pub data_start_row: i64,
    pub data_end_row: Option<i64>,
    pub pressure_column: String,
    pub mixture_column: String,
    pub sequence_column: String,
    pub condition_id_column: String,
    pub mappings: Vec<MappingConfig>,
    pub header_signature: String,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for ExcelConfig {
    fn default() -> Self {
        Self {
            path: String::new(), layout: "auto".into(), sheets: Vec::new(), header_token: String::new(),
            header_row: 0, data_start_row: 0, data_end_row: None, pressure_column: String::new(),
            mixture_column: String::new(), sequence_column: String::new(), condition_id_column: String::new(),
            mappings: Vec::new(), header_signature: String::new(), extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct SafetyConfig {
    pub on_failure: String,
    pub poll_interval_ms: i64,
    pub verify_tolerance: f64,
    pub ramp_seconds: f64,
    pub shut_on_exit: String,
    pub max_retries: i64,
    pub require_all_online: bool,
    pub hard_shut: bool,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for SafetyConfig {
    fn default() -> Self {
        Self {
            on_failure: "shut_all".into(), poll_interval_ms: 200, verify_tolerance: 0.0,
            ramp_seconds: 0.0, shut_on_exit: "prompt".into(), max_retries: 2,
            require_all_online: true, hard_shut: true, extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct AppConfig {
    pub schema_version: i64,
    pub profile_name: String,
    pub ports: Vec<PortConfig>,
    pub devices: Vec<DeviceConfig>,
    pub excel: ExcelConfig,
    pub safety: SafetyConfig,
    pub ui_card_order: Vec<String>,
    pub ui_view_mode: String,
    pub ui_view_mode_manual: bool,
    pub ui_gauge_tolerance_pct: f64,
    pub ui_scan_confirmed: bool,
    pub ui_trend_window_s: f64,
    pub ui_sheet_columns: BTreeMap<String, BTreeMap<String, Vec<String>>>,
    pub ui_window_geometry: String,
    pub ui_splitter_state: String,
    pub io_daemon: bool,
    pub io_daemon_host: String,
    pub io_daemon_port: i64,
    pub crash_policy: String,
    pub ui_scale_mode: String,
    pub ui_scale: f64,
    pub excel_backup_dir: String,
    #[serde(flatten)]
    pub extra: Extra,
}
impl Default for AppConfig {
    fn default() -> Self {
        Self {
            schema_version: 1, profile_name: "default".into(), ports: Vec::new(), devices: Vec::new(),
            excel: ExcelConfig::default(), safety: SafetyConfig::default(), ui_card_order: Vec::new(),
            ui_view_mode: "list".into(), ui_view_mode_manual: false, ui_gauge_tolerance_pct: 2.0,
            ui_scan_confirmed: false, ui_trend_window_s: 60.0, ui_sheet_columns: BTreeMap::new(),
            ui_window_geometry: String::new(), ui_splitter_state: String::new(), io_daemon: true,
            io_daemon_host: "127.0.0.1".into(), io_daemon_port: 8767, crash_policy: "zero".into(),
            ui_scale_mode: "auto".into(), ui_scale: 1.0, excel_backup_dir: String::new(),
            extra: Extra::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct Condition {
    pub index: i64,
    pub condition_id: String,
    pub sheet: String,
    pub pressure_kpa: Option<f64>,
    pub mixture: String,
    pub sequence: String,
    pub source_row: i64,
    pub block_index: i64,
    pub raw: BTreeMap<String, Option<f64>>,
    pub targets: BTreeMap<String, f64>,
    pub source_values: BTreeMap<String, Value>,
    pub errors: Vec<String>,
    pub warnings: Vec<String>,
    pub dwell_seconds: Option<f64>,
}
impl Condition {
    pub fn display_name(&self) -> String {
        let mut bits = vec![self.sheet.clone()];
        if !self.mixture.is_empty() { bits.push(self.mixture.clone()); }
        if !self.sequence.is_empty() { bits.push(format!("#{}", self.sequence)); }
        bits.join(" · ")
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct WorkbookData {
    pub path: String,
    pub layout: String,
    pub conditions: Vec<Condition>,
    pub sheets: Vec<String>,
    pub headers: BTreeMap<String, Vec<String>>,
    pub display_columns: Vec<(String, String)>,
    pub warnings: Vec<String>,
    pub errors: Vec<String>,
    pub max_by_device: BTreeMap<String, f64>,
    pub stats: Value,
    pub dwell_column: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct Frame {
    pub unit_id: String,
    pub numeric: Vec<f64>,
    pub gas: String,
    pub status: Vec<String>,
    pub raw: String,
    pub setpoint_index: usize,
    pub warnings: Vec<String>,
}
impl Frame {
    pub fn total(&self) -> Option<f64> { self.numeric.get(5).copied() }
    pub fn pressure(&self) -> Option<f64> { self.numeric.first().copied() }
    pub fn temperature(&self) -> Option<f64> { self.numeric.get(1).copied() }
    pub fn volumetric_flow(&self) -> Option<f64> { self.numeric.get(2).copied() }
    pub fn mass_flow(&self) -> Option<f64> { self.numeric.get(3).copied() }
    pub fn setpoint(&self) -> Option<f64> { self.numeric.get(self.setpoint_index).copied() }
    pub fn critical_status(&self) -> Vec<String> {
        self.status.iter().filter(|s| CRITICAL_STATUS.contains(&s.as_str())).cloned().collect()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct DeviceSnapshot {
    pub device_id: String,
    pub unit_id: String,
    pub online: bool,
    pub setpoint: Option<f64>,
    pub mass_flow: Option<f64>,
    pub volumetric_flow: Option<f64>,
    pub pressure: Option<f64>,
    pub temperature: Option<f64>,
    pub gas: String,
    pub status: Vec<String>,
    pub raw: String,
    pub error: String,
    pub latency_ms: Option<f64>,
    pub firmware: String,
    pub control_variable: String,
    pub unit_label: String,
    pub decimals: i64,
    pub retry_count: i64,
    pub next_retry_s: Option<f64>,
    pub total: Option<f64>,
    pub gauge_zero: Option<f64>,
    pub model: String,
    pub serial: String,
    pub data_table: BTreeMap<String, crate::protocol::DataTableRow>,
    pub table_rows: Vec<String>,
}
impl DeviceSnapshot {
    pub fn critical_status(&self) -> Vec<String> {
        self.status.iter().filter(|s| CRITICAL_STATUS.contains(&s.as_str())).cloned().collect()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct ApplyEntry {
    pub device_id: String,
    pub label: String,
    pub target: Option<f64>,
    pub readback: Option<f64>,
    pub actual: Option<f64>,
    pub unit: String,
    pub unit_id: String,
    pub actual_start: Option<f64>,
    pub status: Vec<String>,
    pub error: String,
    pub latency_ms: Option<f64>,
    pub command: String,
    pub frame: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct ApplyResult {
    pub success: bool,
    pub message: String,
    pub condition: Option<Condition>,
    pub entries: Vec<ApplyEntry>,
    pub duration_ms: f64,
    pub skew_ms: Option<f64>,
    pub fail_safe_message: String,
    pub timestamp: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct ShutResult {
    pub success: bool,
    pub message: String,
    pub entries: Vec<ApplyEntry>,
    pub partial: bool,
    pub timestamp: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct ConnectionResult {
    pub connected: bool,
    pub message: String,
    pub snapshots: Vec<DeviceSnapshot>,
    pub warnings: Vec<String>,
}
