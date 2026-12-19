//! Configuration loading, validation, migration and app-data locations.
//! Port of alicat_console/config.py (schema_version 1).

use crate::error::{CoreError, CoreResult};
use crate::model::*;
use serde_json::Value;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{LazyLock, RwLock};

pub const APP_NAME: &str = "AlicatFlowConsole";
pub const APP_TITLE: &str = "Alicat Manifold Vision";
pub const CONFIG_SCHEMA_VERSION: i64 = 1;
pub const ROLES: [&str; 4] = ["fuel", "diluent", "coflow", "unknown"];

static ACTIVE_CONFIG_PATH: LazyLock<RwLock<Option<PathBuf>>> = LazyLock::new(|| RwLock::new(None));

/// The config file this process loaded, if any (used by daemon boot in P3).
pub fn active_config_path() -> Option<PathBuf> {
    ACTIVE_CONFIG_PATH.read().ok().and_then(|g| g.clone())
}

pub fn set_active_config_path(path: Option<&Path>) {
    if let Ok(mut guard) = ACTIVE_CONFIG_PATH.write() {
        *guard = path.map(|p| p.to_path_buf());
    }
}

pub fn exe_dir() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
        .unwrap_or_else(|| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")))
}

fn data_pointer_file() -> PathBuf {
    exe_dir().join("data-path.txt")
}

/// Persist a new data directory; the next start uses it.
pub fn set_data_dir(path: impl AsRef<Path>) -> CoreResult<PathBuf> {
    let target = path.as_ref();
    fs::create_dir_all(target).map_err(|e| CoreError::Config(e.to_string()))?;
    let resolved = target.canonicalize().unwrap_or_else(|_| target.to_path_buf());
    fs::write(data_pointer_file(), resolved.to_string_lossy().as_bytes())
        .map_err(|e| CoreError::Config(e.to_string()))?;
    Ok(target.to_path_buf())
}

/// The directory saved by set_data_dir(), when it still exists.
pub fn remembered_data_dir() -> Option<PathBuf> {
    let raw = fs::read_to_string(data_pointer_file()).ok()?;
    let text = raw.trim();
    if text.is_empty() { return None; }
    let path = PathBuf::from(text);
    if path.is_dir() { Some(path) } else { None }
}

/// Return a writable portable data directory.
///
/// Order: ALICAT_FLOW_CONSOLE_HOME override, remembered data-path.txt,
/// <exe dir>/AlicatFlowConsole-data, then TEMP/AlicatFlowConsole.  The first
/// candidate where a write probe succeeds wins.
pub fn app_data_dir() -> PathBuf {
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(override_dir) = std::env::var("ALICAT_FLOW_CONSOLE_HOME") {
        if !override_dir.is_empty() { candidates.push(PathBuf::from(override_dir)); }
    }
    if let Some(remembered) = remembered_data_dir() { candidates.push(remembered); }
    candidates.push(exe_dir().join(format!("{APP_NAME}-data")));
    let temp_root = std::env::var("TEMP").ok().filter(|s| !s.is_empty())
        .or_else(|| std::env::var("TMP").ok().filter(|s| !s.is_empty()));
    if let Some(root) = temp_root {
        candidates.push(PathBuf::from(root).join(APP_NAME));
    } else {
        candidates.push(std::env::temp_dir().join(APP_NAME));
    }
    for path in &candidates {
        if fs::create_dir_all(path).is_err() { continue; }
        let probe = path.join(".write-test");
        if fs::write(&probe, b"ok").is_ok() {
            let _ = fs::remove_file(&probe);
            return path.clone();
        }
    }
    let fallback = std::env::temp_dir().join(APP_NAME);
    let _ = fs::create_dir_all(&fallback);
    fallback
}

pub fn logs_dir() -> PathBuf {
    let path = app_data_dir().join("logs");
    let _ = fs::create_dir_all(&path);
    path
}

pub fn config_path() -> PathBuf {
    app_data_dir().join("config.json")
}

/// A safe starting profile for the user's four MFCs.
pub fn default_config() -> AppConfig {
    let ports = vec![PortConfig {
        id: "bus1".into(), port: String::new(), baud: 19200, timeout_ms: 450, retries: 2,
        ..PortConfig::default()
    }];
    let devices = vec![
        DeviceConfig {
            id: "ch4_main".into(),
            label: "CH4 主流量 (500 SCCM)".into(),
            gas: "CH4".into(),
            port_id: "bus1".into(),
            unit_id: "A".into(),
            unit: "SCCM".into(),
            role: "fuel".into(),
            full_scale: 500.0,
            max_setpoint: 500.0,
            decimals: 4,
            notes: "铭牌 MC-L-500 ... CH4；Unit ID/COM 待确认".into(),
            ..DeviceConfig::default()
        },
        DeviceConfig {
            id: "c2h4_500".into(),
            label: "C2H4 (500 SCCM)".into(),
            gas: "C2H4".into(),
            port_id: "bus1".into(),
            unit_id: "B".into(),
            unit: "SCCM".into(),
            role: "fuel".into(),
            full_scale: 500.0,
            max_setpoint: 500.0,
            decimals: 4,
            notes: "铭牌 21-1-02-0-500-500-DB9M-25-KM7100；手写乙烯".into(),
            ..DeviceConfig::default()
        },
        DeviceConfig {
            id: "n2_250".into(),
            label: "N2 稀释剂 (250 SCCM)".into(),
            gas: "N2".into(),
            port_id: "bus1".into(),
            unit_id: "C".into(),
            unit: "SCCM".into(),
            role: "diluent".into(),
            full_scale: 250.0,
            max_setpoint: 250.0,
            decimals: 4,
            notes: "铭牌 21-1-00-1-250-250-25-KM7100；气体待确认".into(),
            ..DeviceConfig::default()
        },
        DeviceConfig {
            id: "ch4_coflow".into(),
            label: "Air co-flow (2 SLPM)".into(),
            gas: "Air".into(),
            port_id: "bus1".into(),
            unit_id: "D".into(),
            unit: "SCCM".into(),
            role: "coflow".into(),
            full_scale: 2000.0,
            max_setpoint: 2000.0,
            decimals: 4,
            notes: "伴流实际为空气；Unit ID/角色待确认".into(),
            ..DeviceConfig::default()
        },
    ];
    let mappings = vec![
        MappingConfig { device_id: "ch4_main".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "c2h4_500".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "n2_250".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "ch4_coflow".into(), ..MappingConfig::default() },
    ];
    AppConfig {
        schema_version: CONFIG_SCHEMA_VERSION,
        profile_name: "default".into(),
        ports,
        devices,
        excel: ExcelConfig { mappings, ..ExcelConfig::default() },
        safety: SafetyConfig::default(),
        ..AppConfig::default()
    }
}

/// Build an AppConfig from parsed JSON. Unknown keys are kept in `extra`.
pub fn config_from_value(data: &Value) -> CoreResult<AppConfig> {
    serde_json::from_value::<AppConfig>(data.clone())
        .map_err(|e| CoreError::Config(format!("配置字段无法解析：{e}")))
}

/// Load a profile (default: app_data_dir()/config.json). Missing file -> default saved.
pub fn load_config(path: Option<&Path>) -> CoreResult<AppConfig> {
    let p = match path { Some(p) => p.to_path_buf(), None => config_path() };
    let resolved = p.canonicalize().unwrap_or_else(|_| p.clone());
    set_active_config_path(Some(&resolved));
    if !p.exists() {
        let cfg = default_config();
        save_config(&cfg, Some(&p))?;
        return Ok(cfg);
    }
    let raw = fs::read_to_string(&p)
        .map_err(|e| CoreError::Config(format!("配置文件无法解析：{}\n{e}\n请修复该 JSON，或删除它让程序重新生成默认配置。", p.display())))?;
    let text = raw.trim_start_matches('\u{feff}');
    let data: Value = serde_json::from_str(text).map_err(|e| CoreError::Config(format!(
        "配置文件无法解析：{}\n{e}\n请修复该 JSON，或删除它让程序重新生成默认配置。", p.display())))?;
    let mut cfg = config_from_value(&data)?;
    migrate(&mut cfg);
    Ok(cfg)
}

/// Serialize a profile the way the Python reference does (2-space indent, no trailing newline).
pub fn config_as_json(cfg: &AppConfig) -> String {
    serde_json::to_string_pretty(cfg).unwrap_or_else(|_| "{}".into())
}

/// Write atomically: <path>.tmp then replace. Returns the path written.
pub fn save_config(cfg: &AppConfig, path: Option<&Path>) -> CoreResult<PathBuf> {
    let p = match path { Some(p) => p.to_path_buf(), None => config_path() };
    if let Some(parent) = p.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent).map_err(|e| CoreError::Config(e.to_string()))?;
        }
    }
    let mut payload = config_as_json(cfg);
    payload.push('\n');
    let mut tmp_os = p.as_os_str().to_os_string();
    tmp_os.push(".tmp");
    let tmp = PathBuf::from(tmp_os);
    fs::write(&tmp, payload.as_bytes()).map_err(|e| CoreError::Config(e.to_string()))?;
    fs::rename(&tmp, &p).map_err(|e| CoreError::Config(e.to_string()))?;
    Ok(p)
}

pub fn migrate(cfg: &mut AppConfig) {
    if cfg.schema_version == 0 { cfg.schema_version = CONFIG_SCHEMA_VERSION; }
    if cfg.safety.poll_interval_ms > 500 { cfg.safety.poll_interval_ms = 200; }
    for d in &mut cfg.devices {
        if d.max_setpoint <= 0.0 && d.full_scale > 0.0 { d.max_setpoint = d.full_scale; }
        if !d.unit_id.is_empty() {
            let upper = d.unit_id.trim().to_uppercase();
            d.unit_id = upper.chars().take(1).collect();
        }
        let role = d.role.trim().to_lowercase();
        if ROLES.contains(&role.as_str()) { d.role = role; } else { d.role = "unknown".into(); }
    }
    for p in &mut cfg.ports {
        if p.baud <= 0 { p.baud = 19200; }
    }
}

/// Returns (errors, warnings). Mirrors validate_config in config.py, including
/// resetting an invalid crash_policy to "zero".
pub fn validate_config(cfg: &mut AppConfig) -> (Vec<String>, Vec<String>) {
    let mut errors: Vec<String> = Vec::new();
    let mut warnings: Vec<String> = Vec::new();
    if cfg.devices.is_empty() { errors.push("没有配置任何设备。".into()); }
    if cfg.crash_policy != "zero" && cfg.crash_policy != "keep" { cfg.crash_policy = "zero".into(); }
    if cfg.ui_view_mode != "list" && cfg.ui_view_mode != "grid" {
        errors.push("设备视图必须是 list 或 grid。".into());
    }
    if !(0.1..=50.0).contains(&cfg.ui_gauge_tolerance_pct) {
        errors.push("流量显示容差必须在 0.1%–50% 之间。".into());
    }
    if !(20.0..=300.0).contains(&cfg.ui_trend_window_s) {
        errors.push("趋势窗口必须在 20–300 秒之间。".into());
    }
    if cfg.ports.is_empty() { errors.push("没有配置任何串口。".into()); }
    let port_ids: Vec<&str> = cfg.ports.iter().map(|p| p.id.as_str()).collect();
    let unique_ports: HashSet<&str> = port_ids.iter().copied().collect();
    if port_ids.len() != unique_ports.len() { errors.push("串口 ID 有重复。".into()); }
    let device_ids: Vec<&str> = cfg.devices.iter().map(|d| d.id.as_str()).collect();
    let unique_devices: HashSet<&str> = device_ids.iter().copied().collect();
    if device_ids.len() != unique_devices.len() { errors.push("设备 ID 有重复。".into()); }
    let mut used_unit_ids: BTreeSet<(String, String)> = BTreeSet::new();
    for d in &cfg.devices {
        if !ROLES.contains(&d.role.as_str()) {
            errors.push(format!("设备 {} 的角色无效：{}。", d.id, d.role));
        }
        if !port_ids.contains(&d.port_id.as_str()) {
            errors.push(format!("设备 {} 引用了不存在的串口 {}。", d.id, d.port_id));
        }
        let mut chars = d.unit_id.chars();
        let unit_ok = chars.next().map(|c| c.is_ascii_alphabetic()).unwrap_or(false) && chars.next().is_none();
        if !unit_ok {
            errors.push(format!("设备 {} 的 Unit ID 必须是单个字母 A-Z。", d.id));
        }
        let key = (d.port_id.clone(), d.unit_id.to_uppercase());
        if used_unit_ids.contains(&key) {
            errors.push(format!("同一串口上 Unit ID 重复：{}。", d.unit_id));
        }
        used_unit_ids.insert(key);
        if d.full_scale <= 0.0 { errors.push(format!("设备 {} 的满量程必须大于 0。", d.id)); }
        if d.max_setpoint <= 0.0 { errors.push(format!("设备 {} 的最大设定值必须大于 0。", d.id)); }
        if d.full_scale > 0.0 && d.max_setpoint > d.full_scale {
            warnings.push(format!("设备 {} 的最大设定值超过满量程。", d.id));
        }
        if d.gas.is_empty() { warnings.push(format!("设备 {} 未填写气体。", d.id)); }
    }
    let mut mapped: HashMap<String, usize> = HashMap::new();
    let mut seen_columns: HashSet<String> = HashSet::new();
    for m in &cfg.excel.mappings {
        if !m.enabled { continue; }
        if !device_ids.contains(&m.device_id.as_str()) {
            errors.push(format!("映射引用了不存在的设备 {}。", m.device_id));
        }
        if m.column.is_empty() { continue; }
        if seen_columns.contains(&m.column) {
            errors.push(format!("Excel 列 {} 被多个设备关联；请先解除其中一个（卡片来源图标右键 → 解除来源列绑定）。", m.column));
        }
        seen_columns.insert(m.column.clone());
        *mapped.entry(m.device_id.clone()).or_insert(0) += 1;
        if m.blank != "error" && m.blank != "zero" && m.blank != "hold" {
            errors.push(format!("设备 {} 的空值策略无效：{}。", m.device_id, m.blank));
        }
    }
    for d in cfg.devices.iter().filter(|d| d.enabled) {
        let count = mapped.get(&d.id).copied().unwrap_or(0);
        if count == 0 {
            warnings.push(format!("受控设备 {} 还没有 Excel 来源列；应用前需要在卡片或映射页选择。", d.id));
        } else if count > 1 {
            errors.push(format!("受控设备 {} 被多个 Excel 列映射。", d.id));
        }
    }
    for p in &cfg.ports {
        if p.port.is_empty() && p.vid.is_empty() && p.pid.is_empty() && p.serial_number.is_empty() && p.description.is_empty() {
            warnings.push(format!("串口 {} 尚未指定 COM 口或 USB 匹配条件；连接前需要在设置里填写。", p.id));
        }
    }
    if cfg.safety.on_failure != "shut_all" && cfg.safety.on_failure != "hold" {
        errors.push("失败策略必须是 shut_all 或 hold。".into());
    }
    (errors, warnings)
}
