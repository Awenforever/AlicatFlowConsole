//! Flow/pressure units: one table, one source of truth (port of units.py).

use crate::error::CoreError;
use regex::Regex;
use std::sync::LazyLock;

/// Canonical flow units, and how many SCCM one of them is worth.
pub const FLOW_TO_SCCM: &[(&str, f64)] = &[
    ("SCCM", 1.0), ("NCCM", 1.0), ("CCM", 1.0), ("MLPM", 1.0),
    ("SLPM", 1000.0), ("NLPM", 1000.0), ("LPM", 1000.0), ("SLM", 1000.0),
    ("SCMH", 60000.0), ("CMM", 1000000.0),
];

pub const FLOW_UNITS: [&str; 10] = [
    "SCCM", "NCCM", "CCM", "MLPM", "SLPM", "NLPM", "LPM", "SLM", "SCMH", "CMM",
];

pub fn flow_to_sccm(unit: &str) -> Option<f64> {
    let key = normalize_unit(unit);
    FLOW_TO_SCCM.iter().find(|(name, _)| *name == key).map(|(_, factor)| *factor)
}

pub fn normalize_unit(unit: &str) -> String { unit.trim().to_uppercase() }

/// How many target units one source unit is worth; None when unknown.
pub fn conversion_factor(source: &str, target: &str) -> Option<f64> {
    let a = flow_to_sccm(&normalize_unit(source))?;
    let b = flow_to_sccm(&normalize_unit(target))?;
    if a == 0.0 || b == 0.0 { None } else { Some(a / b) }
}

pub fn convert_flow(value: Option<f64>, source: &str, target: &str) -> Option<f64> {
    let v = value?;
    let factor = conversion_factor(source, target)?;
    Some(v * factor)
}

static UNIT_GROUP_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[（(\[\s]([A-Za-z]{2,6})[)）\]\s]").unwrap());
static UNIT_WORD_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[A-Za-z]{2,6}").unwrap());

/// The unit a column header declares, e.g. "CH4 流量 (SLPM)" -> SLPM.
pub fn parse_declared_unit(text: &str) -> String {
    for cap in UNIT_GROUP_RE.captures_iter(text) {
        let token = normalize_unit(&cap[1]);
        if flow_to_sccm(&token).is_some() { return token; }
    }
    for m in UNIT_WORD_RE.find_iter(text) {
        let token = normalize_unit(m.as_str());
        if flow_to_sccm(&token).is_some() { return token; }
    }
    String::new()
}

pub fn same_unit(a: &str, b: &str) -> bool {
    !a.is_empty() && !b.is_empty() && normalize_unit(a) == normalize_unit(b)
}

pub const PSI_TO_KPA: f64 = 6.894757293168361;
pub const PRESSURE_UNITS: [&str; 2] = ["PSIA", "kPa"];

pub fn normalize_pressure_unit(unit: &str) -> &'static str {
    let raw = unit.trim().to_uppercase().replace(' ', "");
    if raw == "KPA" || raw == "KPAABS" || raw == "KPAA" { "kPa" } else { "PSIA" }
}

pub fn convert_pressure(value_psia: Option<f64>, unit: &str) -> Option<f64> {
    let v = value_psia?;
    if normalize_pressure_unit(unit) == "kPa" { Some(v * PSI_TO_KPA) } else { Some(v) }
}

/// Value plus unit, ready for a label; an em dash when there is none.
pub fn format_pressure(value_psia: Option<f64>, unit: &str) -> String {
    let Some(v) = value_psia else { return "—".into(); };
    let target = normalize_pressure_unit(unit);
    let converted = convert_pressure(Some(v), target).unwrap_or(v);
    let places = if target == "kPa" { 1 } else { 2 };
    format!("{:.*} {}", places, converted, target)
}

/// Gauge pressure in kPa against a captured zero, signed.
pub fn format_gauge(value_psia: Option<f64>, zero_psia: Option<f64>) -> String {
    let (Some(v), Some(z)) = (value_psia, zero_psia) else { return "—".into(); };
    let delta_kpa = (v - z) * PSI_TO_KPA;
    if delta_kpa.abs() < 0.05 { return "0.0 kPa".into(); }
    format!("{:+.1} kPa", delta_kpa)
}

/// Return (sign, "123.4 kPa") so the sign can hold its own column.
pub fn split_gauge(value_psia: Option<f64>, zero_psia: Option<f64>) -> (String, String) {
    let (Some(v), Some(z)) = (value_psia, zero_psia) else { return (String::new(), "—".into()); };
    let delta_kpa = (v - z) * PSI_TO_KPA;
    if delta_kpa.abs() < 0.05 { return (String::new(), "0.0 kPa".into()); }
    let sign = if delta_kpa > 0.0 { "+" } else { "-" };
    (sign.into(), format!("{:.1} kPa", delta_kpa.abs()))
}

pub const FPS_GROUP_MASS_FLOW: i64 = 5;
pub const FPS_GROUP_PRESSURE: i64 = 2;

pub const ASCII_MASS_UNIT_IDS: &[(&str, i64)] = &[
    ("SCCM", 12), ("CCM", 12), ("SLPM", 7), ("SLM", 7), ("LPM", 7),
    ("NLPM", 37), ("NCCM", 42), ("CMM", 14), ("SCMH", 13), ("MLPM", 4),
];
pub const ASCII_PRESSURE_UNIT_IDS: &[(&str, i64)] = &[("PSIA", 10), ("KPA", 4)];

/// (group, unit code) for the FPS command, or an error.
pub fn fps_target(unit: &str) -> Result<(i64, i64), CoreError> {
    let token = normalize_unit(unit);
    if let Some((_, code)) = ASCII_MASS_UNIT_IDS.iter().find(|(n, _)| *n == token) {
        return Ok((FPS_GROUP_MASS_FLOW, *code));
    }
    if let Some((_, code)) = ASCII_PRESSURE_UNIT_IDS.iter().find(|(n, _)| *n == token) {
        return Ok((FPS_GROUP_PRESSURE, *code));
    }
    Err(CoreError::Protocol(format!("没有可用的 FPS 单位编号：{unit:?}")))
}
