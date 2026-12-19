//! Hold-time column and per-condition steady-state summaries (port of dwell.py).

use regex::Regex;
use serde_json::Value;
use std::collections::BTreeMap;
use std::sync::LazyLock;

pub const DWELL_TOKENS: [&str; 13] = [
    "保温", "保持", "稳定", "稳态", "采样", "停留", "计时",
    "hold", "dwell", "sample", "settle", "steady", "duration",
];

fn normalize_header(header: &str) -> String {
    header.split_whitespace().collect::<Vec<_>>().join("").to_lowercase()
}

/// Return the header that looks like a hold-time column, or "".
pub fn find_dwell_column(headers: &[String]) -> String {
    for header in headers {
        let text = normalize_header(header);
        if text.is_empty() { continue; }
        if DWELL_TOKENS.iter().any(|token| text.contains(token)) { return header.clone(); }
    }
    String::new()
}

static CLOCK_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(\d{1,3}):(\d{2})(?::(\d{2}))?$").unwrap());
static NUMBER_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[-+]?\d+(?:\.\d+)?").unwrap());

/// Turn a cell into seconds; accepts numbers, "30", "30s", "30 秒", "1:30".
pub fn parse_dwell_seconds(value: Option<&Value>) -> Option<f64> {
    let value = value?;
    if value.is_null() { return None; }
    match value {
        Value::Bool(_) => None,
        Value::Number(n) => {
            let seconds = n.as_f64()?;
            if seconds.is_finite() && seconds >= 0.0 { Some(seconds) } else { None }
        }
        Value::String(text) => {
            let text = text.trim();
            if text.is_empty() { return None; }
            if let Some(cap) = CLOCK_RE.captures(text) {
                let a: f64 = cap[1].parse().ok()?;
                let b: f64 = cap[2].parse().ok()?;
                if let Some(c) = cap.get(3) {
                    let c: f64 = c.as_str().parse().ok()?;
                    return Some(a * 3600.0 + b * 60.0 + c);
                }
                return Some(a * 60.0 + b);
            }
            let m = NUMBER_RE.find(text)?;
            let seconds: f64 = m.as_str().parse().ok()?;
            if seconds.is_finite() && seconds >= 0.0 { Some(seconds) } else { None }
        }
        _ => None,
    }
}

#[derive(Debug, Clone, Default)]
pub struct DeviceWindow {
    pub device_id: String,
    pub unit_id: String,
    pub unit: String,
    pub target: Option<f64>,
    pub values: Vec<f64>,
    pub setpoints: Vec<f64>,
}

impl DeviceWindow {
    pub fn add(&mut self, actual: Option<f64>, setpoint: Option<f64>) {
        if let Some(v) = actual { if v.is_finite() { self.values.push(v); } }
        if let Some(v) = setpoint { if v.is_finite() { self.setpoints.push(v); } }
    }

    pub fn count(&self) -> usize { self.values.len() }

    /// Summary stats as JSON-shape-friendly values; empty map when no samples.
    pub fn summary(&self) -> Option<DeviceSummary> {
        if self.values.is_empty() { return None; }
        let n = self.values.len() as f64;
        let mean = self.values.iter().sum::<f64>() / n;
        let variance = self.values.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / n;
        let setpoint_mean = if self.setpoints.is_empty() { None } else { Some(self.setpoints.iter().sum::<f64>() / self.setpoints.len() as f64) };
        let deviation = match self.target {
            Some(t) if t != 0.0 => Some((mean - t) / t * 100.0),
            _ => None,
        };
        Some(DeviceSummary {
            mean: round6(mean),
            min: round6(self.values.iter().cloned().fold(f64::INFINITY, f64::min)),
            max: round6(self.values.iter().cloned().fold(f64::NEG_INFINITY, f64::max)),
            std: round6(variance.sqrt()),
            setpoint_mean: setpoint_mean.map(round6),
            deviation_pct: deviation.map(|d| round4(d)),
            samples: self.values.len(),
        })
    }
}

fn round6(v: f64) -> f64 { (v * 1e6).round() / 1e6 }
fn round4(v: f64) -> f64 { (v * 1e4).round() / 1e4 }

#[derive(Debug, Clone, Default)]
pub struct DeviceSummary {
    pub mean: f64,
    pub min: f64,
    pub max: f64,
    pub std: f64,
    pub setpoint_mean: Option<f64>,
    pub deviation_pct: Option<f64>,
    pub samples: usize,
}

pub struct SummaryRecorder {
    pub condition_name: String,
    pub seconds: f64,
    pub started: f64,
    pub finished: Option<f64>,
    pub windows: BTreeMap<String, DeviceWindow>,
}

impl SummaryRecorder {
    pub fn new(condition_name: &str, seconds: f64) -> Self {
        Self { condition_name: condition_name.to_string(), seconds, started: 0.0, finished: None, windows: BTreeMap::new() }
    }

    pub fn window(&mut self, device_id: &str, unit_id: &str, unit: &str, target: Option<f64>) -> &mut DeviceWindow {
        let entry = self.windows.entry(device_id.to_string()).or_insert_with(|| DeviceWindow {
            device_id: device_id.to_string(), unit_id: unit_id.to_string(), unit: unit.to_string(), target, ..DeviceWindow::default()
        });
        if target.is_some() { entry.target = target; }
        entry
    }

    pub fn add_sample(&mut self, device_id: &str, actual: Option<f64>, setpoint: Option<f64>, unit_id: &str, unit: &str, target: Option<f64>) {
        self.window(device_id, unit_id, unit, target).add(actual, setpoint);
    }

    /// Rows ready for condition_summary.csv: one per device that saw samples.
    pub fn rows(&self) -> Vec<serde_json::Value> {
        let mut out = Vec::new();
        for window in self.windows.values() {
            let Some(summary) = window.summary() else { continue; };
            let mut row = serde_json::Map::new();
            row.insert("condition".into(), Value::String(self.condition_name.clone()));
            row.insert("device_id".into(), Value::String(window.device_id.clone()));
            row.insert("unit_id".into(), Value::String(window.unit_id.clone()));
            row.insert("unit".into(), Value::String(window.unit.clone()));
            row.insert("target".into(), window.target.map(|v| Value::from(v)).unwrap_or_else(|| Value::String(String::new())));
            row.insert("mean".into(), Value::from(summary.mean));
            row.insert("min".into(), Value::from(summary.min));
            row.insert("max".into(), Value::from(summary.max));
            row.insert("std".into(), Value::from(summary.std));
            row.insert("setpoint_mean".into(), summary.setpoint_mean.map(|v| Value::from(v)).unwrap_or_else(|| Value::String(String::new())));
            row.insert("deviation_pct".into(), summary.deviation_pct.map(|v| Value::from(v)).unwrap_or_else(|| Value::String(String::new())));
            row.insert("samples".into(), Value::from(summary.samples));
            out.push(Value::Object(row));
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn chinese_and_english_headers_are_found() {
        assert_eq!(find_dwell_column(&["CH4".into(), "保温时间(s)".into()]), "保温时间(s)");
        assert_eq!(find_dwell_column(&["Hold Seconds".into()]), "Hold Seconds");
        assert_eq!(find_dwell_column(&["压力".into(), "CH4".into()]), "");
    }

    #[test]
    fn seconds_are_parsed_from_numbers_and_text() {
        assert_eq!(parse_dwell_seconds(Some(&json!(30))), Some(30.0));
        assert_eq!(parse_dwell_seconds(Some(&json!("30s"))), Some(30.0));
        assert_eq!(parse_dwell_seconds(Some(&json!("30 秒"))), Some(30.0));
        assert_eq!(parse_dwell_seconds(Some(&json!("1:30"))), Some(90.0));
        assert_eq!(parse_dwell_seconds(Some(&json!("1:01:01"))), Some(3661.0));
        assert_eq!(parse_dwell_seconds(None), None);
        assert_eq!(parse_dwell_seconds(Some(&json!("abc"))), None);
        assert_eq!(parse_dwell_seconds(Some(&json!("-5"))), None);
        assert_eq!(parse_dwell_seconds(Some(&json!(true))), None);
    }

    #[test]
    fn mean_and_spread_come_from_the_samples() {
        let mut w = DeviceWindow { device_id: "d".into(), target: Some(100.0), ..DeviceWindow::default() };
        w.add(Some(90.0), Some(100.0));
        w.add(Some(110.0), Some(100.0));
        let s = w.summary().unwrap();
        assert_eq!(s.mean, 100.0);
        assert_eq!(s.min, 90.0);
        assert_eq!(s.max, 110.0);
        assert!((s.std - 10.0).abs() < 1e-9);
        assert_eq!(s.deviation_pct, Some(0.0));
        assert_eq!(s.samples, 2);
    }

    #[test]
    fn offline_devices_without_samples_produce_no_row_and_zero_target_no_deviation() {
        let mut rec = SummaryRecorder::new("cond", 5.0);
        rec.window("offline", "A", "SCCM", Some(10.0));
        rec.add_sample("d", Some(1.0), None, "B", "SCCM", Some(0.0));
        let rows = rec.rows();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["device_id"], "d");
        assert_eq!(rows[0]["deviation_pct"], "");
        assert_eq!(rows[0]["target"], 0.0);
        assert_eq!(rows[0]["samples"], 1);
    }
}
