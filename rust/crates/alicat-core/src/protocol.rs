//! Alicat ASCII protocol helpers (port of alicat_console/protocol.py).

use crate::error::{CoreError, CoreResult};
use crate::model::{is_status_code, DeviceConfig, Frame};
use regex::Regex;
use std::collections::BTreeMap;
use std::sync::LazyLock;

pub const EOL: &str = "\r";

static NUM_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$").unwrap());
static D2_3_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^\d{2,3}$").unwrap());
static NUM_RANGE_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?\d+(?:\.\d+)?(?:/\d+)?$").unwrap());
static SIGNED_NUM_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?\d+(?:\.\d+)?$").unwrap());
static WIDTH_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^\d+/\d+$").unwrap());
static TOKEN_DEC_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?\d+(?:\.(\d+))?$").unwrap());
static MODEL_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^(model number|model no\.?|model|mdl)\s*[:：]?\s*").unwrap());
static SERIAL_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^(serial number|serial no\.?|serial|s/n)\s*[:：]?\s*").unwrap());
static SOFTWARE_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^(software revision|software|firmware)\s*[:：]?\s*").unwrap());

pub const CONTROL_VARIABLES: &[(i64, &str)] = &[
    (36, "volumetric_flow"), (37, "mass_flow"), (34, "abs_pressure"),
    (38, "gauge_pressure"), (39, "diff_pressure"), (345, "second_abs_pressure"),
    (353, "second_gauge_pressure"), (361, "second_diff_pressure"),
];

pub const GAS_ALIASES: &[(&str, &str)] = &[
    ("METHANE", "CH4"), ("ETHYLENE", "C2H4"), ("NITROGEN", "N2"), ("AIR", "AIR"),
];

fn truncate(s: &str, n: usize) -> String { s.chars().take(n).collect() }

fn parse_number(token: &str) -> Option<f64> {
    if !NUM_RE.is_match(token) { return None; }
    token.parse::<f64>().ok()
}

pub fn normalize_gas(value: &str) -> String {
    let text = value.trim().to_uppercase().replace(' ', "");
    GAS_ALIASES.iter().find(|(k, _)| *k == text).map(|(_, v)| v.to_string()).unwrap_or(text)
}

pub fn build_poll(unit_id: &str) -> String { unit_id.trim().to_uppercase() }

/// Round half-up to the device's advertised decimal precision.
pub fn round_to_decimals(value: f64, decimals: i64) -> f64 {
    let places = decimals.clamp(0, 8) as usize;
    let text = format!("{}", value);
    if text.contains('e') || text.contains('E') || !text.chars().all(|c| c.is_ascii_digit() || c == '.' || c == '-') {
        let factor = 10f64.powi(places as i32);
        return (value * factor + if value >= 0.0 { 0.5 } else { -0.5 }).trunc() / factor;
    }
    let negative = text.starts_with('-');
    let body = text.trim_start_matches(['-', '+']);
    let (int_part, frac_part) = match body.split_once('.') { Some((a, b)) => (a, b), None => (body, "") };
    let mut digits: Vec<u8> = int_part.bytes().chain(frac_part.bytes()).map(|b| b - b'0').collect();
    let cut = int_part.len() + places;
    let mut result;
    if cut >= digits.len() {
        let frac = format!("{}{}", frac_part, "0".repeat(places.saturating_sub(frac_part.len())));
        let frac = &frac[..places.min(frac.len())];
        let int_part = if int_part.is_empty() { "0" } else { int_part };
        result = if places == 0 { int_part.to_string() } else { format!("{int_part}.{frac}") };
    } else {
        let round_up = digits[cut] >= 5;
        let mut kept: Vec<u8> = digits.drain(..cut).collect();
        if round_up {
            let mut i = kept.len();
            loop {
                if i == 0 { kept.insert(0, 1); break; }
                i -= 1;
                if kept[i] == 9 { kept[i] = 0; } else { kept[i] += 1; break; }
            }
        }
        let int_len = kept.len().saturating_sub(places);
        let int_str: String = kept[..int_len].iter().map(|d| (d + b'0') as char).collect();
        let frac_str: String = kept[int_len..].iter().map(|d| (d + b'0') as char).collect();
        let int_str = if int_str.is_empty() { "0".to_string() } else { int_str };
        result = if places == 0 { int_str } else { format!("{int_str}.{frac_str}") };
    }
    if negative { result.insert(0, '-'); }
    result.parse::<f64>().unwrap_or(value)
}

/// Infer the displayed setpoint precision from the raw data frame.
pub fn infer_setpoint_decimals(raw: &str, setpoint_index: i64) -> i64 {
    let normalized = raw.replace(['\r', '\n'], " ");
    let tokens: Vec<&str> = normalized.split_whitespace().collect();
    let index = 1usize + setpoint_index.max(0) as usize;
    if index >= tokens.len() { return 4; }
    let token = tokens[index].trim();
    if let Some(cap) = TOKEN_DEC_RE.captures(token) {
        let len = cap.get(1).map(|m| m.as_str().len()).unwrap_or(0) as i64;
        return len.clamp(0, 8);
    }
    4
}

pub fn build_setpoint(unit_id: &str, value: f64, decimals: i64) -> String {
    let places = decimals.clamp(0, 8) as usize;
    let rounded = round_to_decimals(value, places as i64);
    format!("{}S{:.*}", unit_id.trim().to_uppercase(), places, rounded)
}

/// Old-firmware setpoint: <unit> <integer count> (value / full_scale * 64000).
pub fn build_setpoint_counts(unit_id: &str, value: f64, full_scale: f64, counts_full_scale: f64) -> CoreResult<String> {
    if full_scale <= 0.0 { return Err(CoreError::Protocol("满量程未确认，无法换算设定值刻度".into())); }
    let counts = (value.max(0.0) / full_scale * counts_full_scale).round_ties_even() as i64;
    Ok(format!("{} {}", unit_id.trim().to_uppercase(), counts))
}

/// Zero setpoint in the device's own dialect.
pub fn build_shut(unit_id: &str, mode: &str, full_scale: Option<f64>) -> CoreResult<String> {
    if mode.trim().to_lowercase() == "counts" {
        let fs = full_scale.unwrap_or(0.0);
        if fs <= 0.0 { return Err(CoreError::Protocol("满量程未确认，无法发送 counts 归零".into())); }
        return build_setpoint_counts(unit_id, 0.0, fs, 64000.0);
    }
    Ok(build_setpoint(unit_id, 0.0, 4))
}

pub fn build_cancel_hold(unit_id: &str) -> String { format!("{}C", unit_id.trim().to_uppercase()) }
pub fn build_hold_closed(unit_id: &str) -> String { format!("{}HC", unit_id.trim().to_uppercase()) }
pub fn build_firmware(unit_id: &str) -> String { format!("{}VE", unit_id.trim().to_uppercase()) }
pub fn build_control_variable(unit_id: &str) -> String { format!("{}LV", unit_id.trim().to_uppercase()) }
pub fn build_setpoint_query(unit_id: &str) -> String { format!("{}LS", unit_id.trim().to_uppercase()) }

/// Write the device default unit with the FPS command.
pub fn build_default_unit(unit_id: &str, group: i64, code: i64) -> CoreResult<String> {
    if group < 0 || code < 0 { return Err(CoreError::Protocol("FPS 组或单位编号不能为负".into())); }
    Ok(format!("{} FPS 1 0 0 {} {}", unit_id.trim().to_uppercase(), group, code))
}

pub fn build_register_read(unit_id: &str, location: i64) -> String { format!("{} $$R{}", unit_id.trim().to_uppercase(), location) }
pub fn build_register_write(unit_id: &str, location: i64, value: impl std::fmt::Display) -> String { format!("{} $$W{}={}", unit_id.trim().to_uppercase(), location, value) }
pub fn build_totalizer_reset(unit_id: &str) -> String { format!("{} $$T", unit_id.trim().to_uppercase()) }
pub fn build_pressure_tare(unit_id: &str) -> String { format!("{} $$P", unit_id.trim().to_uppercase()) }
pub fn build_screen_lock(unit_id: &str) -> String { format!("{} $$L", unit_id.trim().to_uppercase()) }
pub fn build_screen_unlock(unit_id: &str) -> String { format!("{} $$U", unit_id.trim().to_uppercase()) }
/// Re-zero the flow sensor: $$V (Flow.Tare in FlowVision). Writes EEPROM.
pub fn build_tare(unit_id: &str) -> String { format!("{} $$V", unit_id.trim().to_uppercase()) }
pub fn build_data_frame_query(unit_id: &str) -> String { format!("{}??D*", unit_id.trim().to_uppercase()) }
pub fn build_manufacturer(unit_id: &str) -> String { format!("{}??M*", unit_id.trim().to_uppercase()) }

/// Drop whatever came before the frame we asked for (last whole-token unit id).
pub fn resync(raw: &str, expected_unit: Option<&str>) -> String {
    let Some(expected) = expected_unit else { return raw.to_string(); };
    let exp = expected.trim().to_uppercase();
    if exp.is_empty() { return raw.to_string(); }
    if !exp.chars().all(|c| c.is_ascii_alphanumeric()) { return raw.to_string(); }
    let exp_chars: Vec<char> = exp.chars().collect();
    let chars: Vec<char> = raw.chars().collect();
    let ascii_alnum = |c: char| c.is_ascii_alphanumeric();
    let mut last: Option<usize> = None;
    let mut i = 0usize;
    while i + exp_chars.len() <= chars.len() {
        let prev_ok = i == 0 || !ascii_alnum(chars[i - 1]);
        let next_idx = i + exp_chars.len();
        let next_ok = next_idx >= chars.len() || !ascii_alnum(chars[next_idx]);
        if prev_ok && next_ok && (0..exp_chars.len()).all(|k| chars[i + k].to_ascii_uppercase() == exp_chars[k].to_ascii_uppercase()) {
            last = Some(i);
        }
        i += 1;
    }
    match last {
        Some(start) => chars[start..].iter().collect::<String>().trim().to_string(),
        None => raw.to_string(),
    }
}

/// Insert spaces between glued signed numbers: "+101.33+025.00" -> "+101.33 +025.00".
fn split_glued_signs(raw: &str) -> String {
    let chars: Vec<char> = raw.chars().collect();
    let mut out = String::with_capacity(raw.len() + 8);
    for (i, &c) in chars.iter().enumerate() {
        if (c == '+' || c == '-') && i > 0 {
            let prev = chars[i - 1];
            let next = chars.get(i + 1).copied().unwrap_or(' ');
            if (prev.is_ascii_digit() || prev == '.') && (next.is_ascii_digit() || next == '.') {
                out.push(' ');
            }
        }
        out.push(c);
    }
    out
}

pub fn parse_frame(line: &str, expected_unit: Option<&str>, setpoint_index: i64) -> CoreResult<Frame> {
    let mut raw = line.replace('\0', "");
    raw = raw.trim().to_string();
    if raw.is_empty() { return Err(CoreError::Protocol("空响应".into())); }
    raw = raw.replace(['\r', '\n'], " ").trim().to_string();
    raw = resync(&raw, expected_unit);
    if raw.chars().any(|c| { let code = c as u32; !(0x20..=0x7E).contains(&code) }) {
        return Err(CoreError::FrameNoise(format!("响应含不可打印字节：{:?}", truncate(&raw, 80))));
    }
    if raw == "?" { return Err(CoreError::DeviceRejected("设备返回 ?（命令被拒绝或设备不支持）".into())); }
    raw = split_glued_signs(&raw);
    {
        let chars: Vec<char> = raw.chars().collect();
        if chars.len() > 1 && chars[0].is_ascii_alphabetic() {
            let next = chars[1];
            let after = chars.get(2).copied().unwrap_or(' ');
            if next.is_ascii_digit() || ((next == '+' || next == '-') && after.is_ascii_digit()) {
                let rest: String = chars[1..].iter().collect();
                raw = format!("{} {}", chars[0], rest);
            }
        }
    }
    let tokens: Vec<&str> = raw.split_whitespace().collect();
    if tokens.is_empty() { return Err(CoreError::Protocol("空响应".into())); }
    let unit = tokens[0].trim().to_uppercase();
    if let Some(expected) = expected_unit {
        if !expected.trim().is_empty() && unit != expected.trim().to_uppercase() {
            return Err(CoreError::UnitMismatch(format!("期望 Unit ID {}，收到 {}；可能串口/地址配置错误", expected, unit)));
        }
    }
    let mut numeric: Vec<f64> = Vec::new();
    let mut idx = 1usize;
    while idx < tokens.len() {
        let Some(value) = parse_number(tokens[idx]) else { break; };
        if !value.is_finite() || value.abs() > 1e7 {
            return Err(CoreError::FrameNoise(format!("数值越界，疑似位翻转：{:?}", tokens[idx])));
        }
        numeric.push(value);
        idx += 1;
    }
    if numeric.is_empty() {
        return Err(CoreError::FrameNoise(format!("响应中没有可用数值：{}", truncate(&raw, 160))));
    }
    if numeric.len() < 4 {
        return Err(CoreError::FrameNoise(format!("数值字段过少（{}），疑似帧被截断：{}", numeric.len(), truncate(&raw, 160))));
    }
    let gas = if idx < tokens.len() { tokens[idx].to_string() } else { String::new() };
    if !gas.is_empty() && !gas.replace('-', "").chars().all(|c| c.is_ascii_alphanumeric()) {
        return Err(CoreError::FrameNoise(format!("气体字段损坏：{:?}", gas)));
    }
    if !gas.is_empty() { idx += 1; }
    let mut status: Vec<String> = Vec::new();
    let mut warnings: Vec<String> = Vec::new();
    for token in &tokens[idx.min(tokens.len())..] {
        let upper = token.trim().to_uppercase();
        if is_status_code(&upper) { status.push(upper); }
        else if !upper.is_empty() { warnings.push(format!("未知状态码/字段：{token}")); }
    }
    if numeric.len() < 5 { warnings.push("数据帧数字字段少于 5 个；可能不是控制器，或数据帧被自定义。".into()); }
    let sp_index = setpoint_index.max(0) as usize;
    if sp_index >= numeric.len() {
        warnings.push(format!("setpoint 索引 {} 超出数字字段数 {}；请在设备设置中检查数据帧格式。", sp_index, numeric.len()));
    }
    Ok(Frame { unit_id: unit, numeric, gas, status, raw, setpoint_index: sp_index, warnings })
}

/// Parse a streaming frame (unit drops its address prefix in streaming mode).
pub fn parse_stream_frame(line: &str, unit_id: &str, setpoint_index: i64) -> CoreResult<Frame> {
    let raw = line.replace('\0', "").replace(['\r', '\n'], " ");
    let raw = raw.trim().to_string();
    if raw.is_empty() { return Err(CoreError::Protocol("空响应".into())); }
    let first = raw.split_whitespace().next().unwrap_or("");
    if !(first.starts_with('+') || first.starts_with('-') || first.starts_with('.') || first.chars().next().map(|c| c.is_ascii_digit()).unwrap_or(false)) {
        return Err(CoreError::FrameNoise(format!("不是流式帧：{:?}", truncate(&raw, 80))));
    }
    parse_frame(&format!("{} {}", unit_id, raw), Some(unit_id), setpoint_index)
}

/// Produce a standard MFC data frame for the simulator/tests.
pub fn format_frame(unit_id: &str, pressure: f64, temperature: f64, volumetric: f64, mass: f64, setpoint: f64, gas: &str, status: &[&str]) -> String {
    let gas_clean = gas.trim();
    let gas = if gas_clean.is_empty() { "Air" } else { gas_clean };
    let mut parts: Vec<String> = vec![
        unit_id.trim().to_uppercase(),
        format!("{:+08.2}", pressure),
        format!("{:+07.2}", temperature),
        format!("{:+08.3}", volumetric),
        format!("{:+08.3}", mass),
        format!("{:+09.4}", setpoint),
        gas.to_string(),
    ];
    for s in status { parts.push((*s).to_string()); }
    parts.join(" ")
}

/// Return (numeric loop variable, description) from an LV response.
pub fn parse_control_variable(line: &str) -> CoreResult<(Option<i64>, String)> {
    let raw = line.trim();
    if raw == "?" { return Err(CoreError::DeviceRejected("设备不支持 LV 查询".into())); }
    let normalized = raw.replace(['\r', '\n'], " ");
    let tokens: Vec<&str> = normalized.split_whitespace().collect();
    for token in tokens.iter().rev() {
        if let Ok(v) = token.parse::<f64>() {
            if !v.is_finite() { continue; }
            let value = v.trunc() as i64;
            let desc = CONTROL_VARIABLES.iter().find(|(k, _)| *k == value).map(|(_, d)| d.to_string()).unwrap_or_else(|| "unknown".into());
            return Ok((Some(value), desc));
        }
    }
    Err(CoreError::Protocol(format!("无法解析 LV 响应：{}", truncate(raw, 160))))
}

#[derive(Debug, Clone, PartialEq, Default)]
pub struct SetpointQuery {
    pub current: Option<f64>,
    pub requested: Option<f64>,
    pub unit_number: Option<f64>,
    pub unit_label: String,
    pub raw: String,
}

/// Parse a best-effort LS response.
pub fn parse_setpoint_query(line: &str) -> CoreResult<SetpointQuery> {
    let raw = line.trim();
    if raw == "?" { return Err(CoreError::DeviceRejected("设备不支持 LS 查询".into())); }
    let normalized = raw.replace(['\r', '\n'], " ");
    let tokens: Vec<&str> = normalized.split_whitespace().collect();
    let mut numbers: Vec<f64> = Vec::new();
    let mut labels: Vec<String> = Vec::new();
    for token in tokens.iter().skip(1) {
        if let Some(v) = parse_number(token) { numbers.push(v); } else { labels.push((*token).to_string()); }
    }
    Ok(SetpointQuery {
        current: numbers.first().copied(),
        requested: numbers.get(1).copied(),
        unit_number: if numbers.len() > 2 { numbers.last().copied() } else { None },
        unit_label: labels.last().cloned().unwrap_or_default(),
        raw: raw.to_string(),
    })
}

#[derive(Debug, Clone, PartialEq, Default, serde::Serialize, serde::Deserialize)]
pub struct DataTableRow {
    pub name: String,
    pub unit: String,
    pub min: String,
    pub max: String,
    pub raw: String,
}

const TABLE_KEYWORDS: &[&str] = &["s", "string", "char", "signed", "unsigned", "decimal", "float", "double", "int", "integer"];

fn clean_control(text: &str) -> String {
    let cleaned: String = text.chars().map(|c| {
        let code = c as u32;
        if code <= 0x08 || code == 0x0B || code == 0x0C || (0x0E..=0x1F).contains(&code) || code == 0x7F { ' ' } else { c }
    }).collect();
    cleaned.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// Read a ??D* capability table into {variable name: row}.
pub fn parse_data_table(rows: &[String]) -> BTreeMap<String, DataTableRow> {
    let mut out = BTreeMap::new();
    for row in rows {
        let text = clean_control(row);
        if text.is_empty() { continue; }
        // split on whitespace with maxsplit 2
        let mut parts_ws: Vec<&str> = Vec::new();
        let mut rest = text.as_str();
        for _ in 0..2 {
            rest = rest.trim_start();
            if rest.is_empty() { break; }
            let end = rest.find(char::is_whitespace).unwrap_or(rest.len());
            parts_ws.push(&rest[..end]);
            rest = &rest[end..];
        }
        let remainder = rest.trim_start();
        if !remainder.is_empty() { parts_ws.push(remainder); }
        if parts_ws.len() < 3 { continue; }
        if !parts_ws[1].to_uppercase().starts_with('D') { continue; }
        let body = parts_ws[2].trim();
        if body.is_empty() { continue; }
        let fields: Vec<&str> = body.split_whitespace().collect();
        let mut start = 0usize;
        while start < fields.len() && D2_3_RE.is_match(fields[start]) { start += 1; }
        let mut name_fields: Vec<&str> = Vec::new();
        for field in fields.iter().skip(start) {
            let low = field.to_lowercase();
            if TABLE_KEYWORDS.contains(&low.as_str()) || NUM_RANGE_RE.is_match(field) || D2_3_RE.is_match(field) || field.chars().all(|c| c.is_ascii_digit()) && !field.is_empty() {
                break;
            }
            name_fields.push(field);
        }
        let name = name_fields.join(" ");
        let name = name.trim_start_matches('*').trim().to_string();
        if name.is_empty() || name.contains("___") { continue; }
        let unit = fields.last().map(|s| (*s).to_string()).unwrap_or_default();
        let has_width_column = fields.iter().any(|f| WIDTH_RE.is_match(f));
        let numbers: Vec<String> = if has_width_column || fields.len() < 3 { Vec::new() } else {
            fields[fields.len() - 3..fields.len() - 1].iter().filter(|f| SIGNED_NUM_RE.is_match(f)).map(|s| (*s).to_string()).collect()
        };
        out.insert(name.to_lowercase(), DataTableRow {
            name, unit, min: numbers.first().cloned().unwrap_or_default(), max: numbers.get(1).cloned().unwrap_or_default(), raw: text.clone(),
        });
    }
    out
}

/// Pull model/serial/firmware out of a ??M* dump or a ??D* table.
pub fn parse_manufacturer(rows: &[String]) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    for row in rows {
        let text = clean_control(row);
        if text.is_empty() { continue; }
        // ^(\S+)\s+M0?(\d)\s+(.*)$
        let mut it = text.splitn(2, char::is_whitespace);
        let Some(_first) = it.next() else { continue; };
        let rest = it.next().unwrap_or("").trim_start();
        let chars: Vec<char> = rest.chars().collect();
        if chars.len() < 3 || chars[0] != 'M' { continue; }
        let mut pos = 1usize;
        if chars[pos] == '0' { pos += 1; }
        if pos >= chars.len() || !chars[pos].is_ascii_digit() { continue; }
        pos += 1;
        if pos >= chars.len() || !chars[pos].is_whitespace() { continue; }
        let body: String = chars[pos..].iter().collect();
        let body = body.trim();
        let low = body.to_lowercase();
        if low.contains("model") || low.starts_with("mdl") {
            let value = MODEL_RE.replace(body, "").trim().to_string();
            if !value.is_empty() { out.insert("model".into(), value); }
        } else if low.contains("serial") {
            let value = SERIAL_RE.replace(body, "").trim().to_string();
            if !value.is_empty() { out.insert("serial".into(), value); }
        } else if low.contains("software") || low.contains("firmware") {
            let value = SOFTWARE_RE.replace(body, "").trim().to_string();
            if !value.is_empty() { out.insert("firmware".into(), value); }
        }
    }
    out
}

/// Unit of one variable in a ??D* table ("mass" -> SCCM / SLPM / ...).
pub fn data_table_unit(rows: &[String], variable: &str) -> String {
    let table = parse_data_table(rows);
    let key = variable.trim().to_lowercase();
    if let Some(entry) = table.get(&key) { return entry.unit.clone(); }
    for (name, entry) in &table {
        if name.starts_with(&key) { return entry.unit.clone(); }
    }
    String::new()
}

pub fn setpoint_tolerance(device: &DeviceConfig, configured: f64) -> f64 {
    if configured > 0.0 { return configured; }
    (0.001 * device.full_scale.max(0.0)).max(0.01)
}

const GAS_SUFFIXES: [&str; 5] = ["A", "N", "H", "L", "M"];

fn gas_equivalent(exp: &str, act: &str) -> bool {
    if exp == act { return true; }
    let (longer, shorter) = if act.len() > exp.len() { (act, exp) } else { (exp, act) };
    if !longer.starts_with(shorter) { return false; }
    let suffix = &longer[shorter.len()..];
    GAS_SUFFIXES.contains(&suffix)
}

/// Do the configured and read-back gases describe the same species?
pub fn gas_matches(expected: &str, actual: &str) -> bool {
    let exp = normalize_gas(expected);
    let act = normalize_gas(actual);
    if exp.is_empty() { return true; }
    if act.is_empty() { return false; }
    gas_equivalent(&exp, &act)
}
