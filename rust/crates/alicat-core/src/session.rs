//! Per-run CSV and raw serial logging (port of session.py).
//! Files: events.csv, measurements.csv, apply_log.csv, condition_summary.csv,
//! raw_serial.log, ui.log, session.json; bounded rotation keeps generations 1..3.

use crate::config::logs_dir;
use crate::error::{CoreError, CoreResult};
use crate::model::{ApplyResult, DeviceSnapshot};
use chrono::Local;
use serde_json::Value;
use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

const EVENT_FIELDS: [&str; 5] = ["timestamp", "level", "condition", "device", "message"];
const MEASUREMENT_FIELDS: [&str; 14] = [
    "timestamp", "condition", "device_id", "unit_id", "online", "setpoint", "mass_flow",
    "volumetric_flow", "pressure", "temperature", "gas", "status", "error", "latency_ms",
];
const APPLY_FIELDS: [&str; 18] = [
    "timestamp", "condition", "duration_ms", "skew_ms", "success", "message", "device_id",
    "unit_id", "label", "target", "readback", "actual_start", "actual_end", "unit", "status",
    "error", "command", "frame",
];
const SUMMARY_FIELDS: [&str; 14] = [
    "timestamp", "condition", "device_id", "unit_id", "unit", "target", "mean", "min", "max",
    "std", "setpoint_mean", "deviation_pct", "samples", "window_s",
];

/// Python's repr() for the frame text (single-quoted, with \\r \\n \\t \\\\ and \' escapes), so the
/// raw_serial.log lines read like the reference's "{timestamp} [{port_id}] {dir} {text!r}".
pub fn py_repr(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('\'');
    for ch in s.chars() {
        match ch {
            '\\' => out.push_str("\\\\"),
            '\'' => out.push_str("\\'"),
            '\r' => out.push_str("\\r"),
            '\n' => out.push_str("\\n"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 || (c as u32) == 0x7f => { out.push_str(&format!("\\x{:02x}", c as u32)); }
            c => out.push(c),
        }
    }
    out.push('\'');
    out
}

fn now_iso_ms() -> String {
    Local::now().format("%Y-%m-%dT%H:%M:%S%.3f").to_string()
}

fn fmt_f(v: Option<f64>) -> String {
    match v { Some(f) => format!("{f}"), None => String::new() }
}

fn csv_field(s: &str) -> String {
    if s.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", s.replace('"', "\"\""))
    } else { s.to_string() }
}

fn csv_line(fields: &[String]) -> String {
    let mut line = fields.iter().map(|f| csv_field(f)).collect::<Vec<_>>().join(",");
    line.push_str("\r\n");
    line
}

fn create_csv(path: &Path, header: &[&str]) -> CoreResult<(File, u64)> {
    let mut file = File::create(path).map_err(|e| CoreError::Config(e.to_string()))?;
    file.write_all(&[0xEF, 0xBB, 0xBF]).map_err(|e| CoreError::Config(e.to_string()))?;
    let line = csv_line(&header.iter().map(|s| s.to_string()).collect::<Vec<_>>());
    file.write_all(line.as_bytes()).map_err(|e| CoreError::Config(e.to_string()))?;
    Ok((file, 3 + line.len() as u64))
}

pub struct SessionLogger {
    pub dir: PathBuf,
    events_path: PathBuf,
    measurements_path: PathBuf,
    raw_path: PathBuf,
    ui_path: PathBuf,
    apply_path: PathBuf,
    summary_path: PathBuf,
    events: File,
    measurements: Option<File>,
    raw: Option<File>,
    ui: File,
    apply: File,
    summary: File,
    events_bytes: u64,
    measurements_bytes: u64,
    raw_bytes: u64,
    rolled: [u32; 3],
    pub closed: bool,
    pub max_measurement_bytes: u64,
    pub max_raw_bytes: u64,
    pub max_event_bytes: u64,
    pub keep_generations: u32,
}

impl SessionLogger {
    pub fn new(session_name: Option<&str>) -> CoreResult<Self> {
        let stamp = match session_name { Some(s) if !s.is_empty() => s.to_string(), _ => Local::now().format("%Y%m%d-%H%M%S").to_string() };
        Self::new_in(&logs_dir(), &stamp)
    }

    pub fn new_in(base_dir: &Path, stamp: &str) -> CoreResult<Self> {
        let dir = base_dir.join(stamp);
        fs::create_dir_all(&dir).map_err(|e| CoreError::Config(e.to_string()))?;
        let events_path = dir.join("events.csv");
        let measurements_path = dir.join("measurements.csv");
        let raw_path = dir.join("raw_serial.log");
        let ui_path = dir.join("ui.log");
        let apply_path = dir.join("apply_log.csv");
        let summary_path = dir.join("condition_summary.csv");
        let (events, events_bytes) = create_csv(&events_path, &EVENT_FIELDS)?;
        let (measurements, measurements_bytes) = create_csv(&measurements_path, &MEASUREMENT_FIELDS)?;
        let raw = File::create(&raw_path).map_err(|e| CoreError::Config(e.to_string()))?;
        let ui = File::create(&ui_path).map_err(|e| CoreError::Config(e.to_string()))?;
        let (apply, _) = create_csv(&apply_path, &APPLY_FIELDS)?;
        let (summary, _) = create_csv(&summary_path, &SUMMARY_FIELDS)?;
        Ok(Self {
            dir, events_path, measurements_path, raw_path, ui_path, apply_path, summary_path,
            events, measurements: Some(measurements), raw: Some(raw), ui, apply, summary, events_bytes, measurements_bytes, raw_bytes: 0,
            rolled: [0; 3], closed: false,
            max_measurement_bytes: 100 * 1024 * 1024, max_raw_bytes: 50 * 1024 * 1024,
            max_event_bytes: 20 * 1024 * 1024, keep_generations: 3,
        })
    }

    pub fn close(&mut self) {
        if self.closed { return; }
        self.closed = true;
        let _ = self.events.flush();
        if let Some(f) = self.measurements.as_mut() { let _ = f.flush(); }
        if let Some(f) = self.raw.as_mut() { let _ = f.flush(); }
        let _ = self.ui.flush();
        let _ = self.apply.flush();
        let _ = self.summary.flush();
    }

    pub fn event(&mut self, level: &str, message: &str, condition: &str, device: &str) {
        if self.closed { return; }
        let fields: Vec<String> = vec![
            now_iso_ms(), level.to_string(), condition.to_string(), device.to_string(),
            message.replace('\n', " ").chars().take(2000).collect(),
        ];
        let line = csv_line(&fields);
        let _ = self.events.write_all(line.as_bytes());
        let _ = self.events.flush();
    }

    pub fn ui_log(&mut self, level: &str, message: &str, stamp: Option<&str>) {
        if self.closed { return; }
        let stamp = stamp.map(|s| s.to_string()).unwrap_or_else(|| Local::now().format("%H:%M:%S").to_string());
        let line = format!("[{stamp}] {} {}\n", level.to_uppercase(), message.replace('\n', " "));
        let _ = self.ui.write_all(line.as_bytes());
        let _ = self.ui.flush();
    }

    fn rotate(path: &Path, generation: u32, keep: u32) {
        let stem = path.file_stem().and_then(|s| s.to_str()).unwrap_or("log");
        let ext = path.extension().and_then(|s| s.to_str()).unwrap_or("");
        let target = path.with_file_name(if ext.is_empty() { format!("{stem}.{generation}") } else { format!("{stem}.{generation}.{ext}") });
        let _ = fs::rename(path, &target);
        if generation > keep {
            let stale = generation - keep;
            let old = path.with_file_name(if ext.is_empty() { format!("{stem}.{stale}") } else { format!("{stem}.{stale}.{ext}") });
            if old.exists() { let _ = fs::remove_file(&old); }
        }
    }

    fn roll_measurements(&mut self) {
        if self.measurements_bytes < self.max_measurement_bytes { return; }
        self.rolled[0] += 1;
        let generation = self.rolled[0];
        self.measurements = None;
        Self::rotate(&self.measurements_path, generation, self.keep_generations);
        if let Ok((file, bytes)) = create_csv(&self.measurements_path, &MEASUREMENT_FIELDS) {
            self.measurements = Some(file);
            self.measurements_bytes = bytes;
        }
    }

    fn roll_raw(&mut self) {
        if self.raw_bytes < self.max_raw_bytes { return; }
        self.rolled[1] += 1;
        let generation = self.rolled[1];
        self.raw = None;
        Self::rotate(&self.raw_path, generation, self.keep_generations);
        if let Ok(file) = File::create(&self.raw_path) { self.raw = Some(file); self.raw_bytes = 0; }
    }

    pub fn apply_result(&mut self, result: &ApplyResult) {
        if self.closed { return; }
        let condition = result.condition.as_ref().map(|c| c.display_name()).unwrap_or_default();
        let ts = if result.timestamp.is_empty() { now_iso_ms() } else { result.timestamp.clone() };
        let skew = result.skew_ms.map(|v| format!("{v:.1}")).unwrap_or_default();
        let duration = format!("{:.1}", result.duration_ms);
        let success = if result.success { "1" } else { "0" };
        if result.entries.is_empty() {
            let fields: Vec<String> = vec![
                ts.clone(), condition, duration, skew, success.to_string(), result.message.clone(),
                String::new(), String::new(), String::new(), String::new(), String::new(),
                String::new(), String::new(), String::new(), String::new(), String::new(),
                String::new(), String::new(),
            ];
            let _ = self.apply.write_all(csv_line(&fields).as_bytes());
        } else {
            for entry in &result.entries {
                let fields: Vec<String> = vec![
                    ts.clone(), condition.clone(), duration.clone(), skew.clone(), success.to_string(),
                    result.message.clone(), entry.device_id.clone(), entry.unit_id.clone(),
                    entry.label.clone(), fmt_f(entry.target), fmt_f(entry.readback),
                    fmt_f(entry.actual_start), fmt_f(entry.actual), entry.unit.clone(),
                    entry.status.join("|"), entry.error.clone(), entry.command.clone(), entry.frame.clone(),
                ];
                let _ = self.apply.write_all(csv_line(&fields).as_bytes());
            }
        }
        let _ = self.apply.flush();
    }

    pub fn measurement(&mut self, condition: &str, snap: &DeviceSnapshot) {
        if self.closed { return; }
        self.roll_measurements();
        let fields: Vec<String> = vec![
            now_iso_ms(), condition.to_string(), snap.device_id.clone(), snap.unit_id.clone(),
            if snap.online { "True".into() } else { "False".into() },
            fmt_f(snap.setpoint), fmt_f(snap.mass_flow), fmt_f(snap.volumetric_flow),
            fmt_f(snap.pressure), fmt_f(snap.temperature), snap.gas.clone(),
            snap.status.join("|"), snap.error.clone(),
            snap.latency_ms.map(|v| format!("{v:.1}")).unwrap_or_default(),
        ];
        let line = csv_line(&fields);
        self.measurements_bytes += line.len() as u64;
        if let Some(f) = self.measurements.as_mut() { let _ = f.write_all(line.as_bytes()); let _ = f.flush(); }
    }

    pub fn raw(&mut self, port_id: &str, direction: &str, text: &str) {
        if self.closed { return; }
        self.roll_raw();
        let line = format!("{} [{port_id}] {direction} {}\n", now_iso_ms(), py_repr(text));
        self.raw_bytes += line.len() as u64;
        if let Some(f) = self.raw.as_mut() { let _ = f.write_all(line.as_bytes()); let _ = f.flush(); }
    }

    pub fn write_session_meta(&mut self, data: &Value) {
        if self.closed { return; }
        let text = serde_json::to_string_pretty(data).unwrap_or_else(|_| "{}".into());
        let _ = fs::write(self.dir.join("session.json"), text.as_bytes());
    }

    /// Append one condition_summary.csv row per sampled device. Returns the first IO error so the window can log
    /// main_window._finish_dwell's WARN 稳态摘要写入失败：{exc} (an already closed logger is a silent no-op like Python's
    /// closed session object).
    pub fn condition_summary(&mut self, condition: &str, rows: &[Value], window_s: f64) -> std::io::Result<()> {
        if self.closed { return Ok(()); }
        let stamp = now_iso_ms();
        let mut out = Ok(());
        for row in rows {
            let get = |key: &str| row.get(key).map(|v| match v {
                Value::String(s) => s.clone(),
                Value::Null => String::new(),
                other => other.to_string(),
            }).unwrap_or_default();
            let fields: Vec<String> = vec![
                stamp.clone(), condition.to_string(), get("device_id"), get("unit_id"), get("unit"),
                get("target"), get("mean"), get("min"), get("max"), get("std"),
                get("setpoint_mean"), get("deviation_pct"), get("samples"), format!("{:?}", (window_s * 1000.0).round() / 1000.0),
            ];
            if let Err(e) = self.summary.write_all(csv_line(&fields).as_bytes()) { out = Err(e); break; }
        }
        if out.is_ok() { if let Err(e) = self.summary.flush() { out = Err(e); } }
        out
    }

    pub fn path(&self, name: &str) -> PathBuf { self.dir.join(name) }

    /// Path of the raw serial frame log (raw_serial.log) used by the diagnostics 通信原帧 pane.
    pub fn raw_path(&self) -> &Path { &self.raw_path }
}

impl Drop for SessionLogger {
    fn drop(&mut self) { self.close(); }
}

pub fn append_log_line(path: &Path, line: &str) -> CoreResult<()> {
    let mut f = OpenOptions::new().create(true).append(true).open(path).map_err(|e| CoreError::Config(e.to_string()))?;
    f.write_all(line.as_bytes()).map_err(|e| CoreError::Config(e.to_string()))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::ApplyEntry;

    fn tmp(tag: &str) -> PathBuf {
        std::env::temp_dir().join(format!("alicat-session-{tag}-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()))
    }

    #[test]
    fn ui_and_apply_logs_are_written() {
        let base = tmp("ui");
        let mut session = SessionLogger::new_in(&base, "log-test").unwrap();
        session.ui_log("INFO", "hello\nworld", Some("12:00:01"));
        session.event("WARN", "warn text", "cond", "A");
        let snap = DeviceSnapshot { device_id: "ch4_main".into(), unit_id: "A".into(), online: true, setpoint: Some(10.0), mass_flow: Some(9.5), gas: "CH4".into(), latency_ms: Some(1.2), ..Default::default() };
        session.measurement("selftest", &snap);
        session.raw("bus1", "TX", "A\r");
        let mut result = ApplyResult { success: true, message: "ok".into(), duration_ms: 12.3, skew_ms: Some(0.4), timestamp: "2026-12-20T01:00:00".into(), ..Default::default() };
        result.entries.push(ApplyEntry { device_id: "ch4_main".into(), unit_id: "A".into(), label: "CH4".into(), target: Some(10.0), readback: Some(10.0), actual: Some(9.9), unit: "SCCM".into(), status: vec!["HLD".into()], command: "AS10.0000".into(), frame: "A ...".into(), ..Default::default() });
        session.apply_result(&result);
        let _ = session.condition_summary("selftest", &[serde_json::json!({"device_id":"ch4_main","unit_id":"A","unit":"SCCM","target":10.0,"mean":9.9,"min":9.8,"max":10.0,"std":0.1,"setpoint_mean":10.0,"deviation_pct":-1.0,"samples":5})], 30.0);
        session.write_session_meta(&serde_json::json!({"excel": "x.xlsx"}));
        let dir = session.dir.clone();
        session.close();
        let ui = std::fs::read_to_string(dir.join("ui.log")).unwrap();
        assert!(ui.contains("[12:00:01] INFO hello world"), "{ui}");
        assert!(dir.join("events.csv").exists());
        assert!(dir.join("session.json").exists());
        let ms = std::fs::read_to_string(dir.join("measurements.csv")).unwrap();
        assert!(ms.contains("device_id") && ms.contains("ch4_main") && ms.contains("9.5"));
        let apply_text = std::fs::read_to_string(dir.join("apply_log.csv")).unwrap();
        assert!(apply_text.contains("AS10.0000") && apply_text.contains("ch4_main"));
        let summary = std::fs::read_to_string(dir.join("condition_summary.csv")).unwrap();
        assert!(summary.contains("ch4_main") && summary.contains("30"));
        let raw = std::fs::read_to_string(dir.join("raw_serial.log")).unwrap();
        assert!(raw.contains("[bus1] TX 'A\\r'"), "raw line uses Python repr: {raw}");
        assert_eq!(py_repr("line\nwith\ttab 'q' \\ slash"), "'line\\nwith\\ttab \\'q\\' \\\\ slash'");
        assert_eq!(py_repr("A 50.0 SCCM\r"), "'A 50.0 SCCM\\r'");
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn measurements_roll_and_old_generations_are_dropped() {
        let base = tmp("roll");
        let mut session = SessionLogger::new_in(&base, "roll-test").unwrap();
        session.max_measurement_bytes = 500;
        let snap = DeviceSnapshot { device_id: "d".into(), unit_id: "A".into(), online: true, ..Default::default() };
        for _i in 0..12 { session.measurement("c", &snap); }
        let dir = session.dir.clone();
        session.close();
        assert!(dir.join("measurements.1.csv").exists());
        // many rolls keep at most keep_generations generations
        let base2 = tmp("roll2");
        let mut s2 = SessionLogger::new_in(&base2, "r2").unwrap();
        s2.max_measurement_bytes = 200;
        for _i in 0..80 { s2.measurement("c", &snap); }
        let dir2 = s2.dir.clone();
        s2.close();
        let gens: Vec<String> = fs::read_dir(&dir2).unwrap().filter_map(|e| e.ok().map(|e| e.file_name().to_string_lossy().to_string())).filter(|n| n.starts_with("measurements.") && n != "measurements.csv").collect();
        assert!(gens.len() <= 3 && !gens.is_empty(), "generations={gens:?}");
        let _ = std::fs::remove_dir_all(&base);
        let _ = std::fs::remove_dir_all(&base2);
    }
    #[test]
    fn condition_summary_reports_write_errors() {
        let dir = tmp("summary_err");
        let mut session = SessionLogger::new_in(&dir, "selftest").unwrap();
        // replace the writable summary handle with a read-only one so write_all fails
        let ro = std::fs::File::open(session.path("condition_summary.csv")).unwrap();
        session.summary = ro;
        let res = session.condition_summary("selftest", &[serde_json::json!({"device_id":"d","mean":1.0})], 2.0);
        assert!(res.is_err(), "a read-only summary handle must surface the IO error: {res:?}");
        // closed loggers are a silent no-op
        session.closed = true;
        assert!(session.condition_summary("selftest", &[], 0.0).is_ok());
        let _ = std::fs::remove_dir_all(&dir);
    }

}
