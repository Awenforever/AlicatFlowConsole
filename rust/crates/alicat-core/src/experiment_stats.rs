//! Persistent active-experiment timing statistics (port of experiment_stats.py).

use crate::config::config_path;
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

pub fn now_epoch() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

pub fn format_duration(seconds: Option<f64>) -> String {
    let Some(s) = seconds else { return "0s".into(); };
    if s <= 0.0 { return "0s".into(); }
    if s < 60.0 { format!("{s:.0}s") }
    else if s < 3600.0 { format!("{:.1} min", s / 60.0) }
    else if s < 86400.0 { format!("{:.2} h", s / 3600.0) }
    else { format!("{:.1} d", s / 86400.0) }
}

#[derive(Debug, Clone)]
pub struct ExperimentStats {
    pub path: PathBuf,
    pub key: String,
    pub accumulated_s: f64,
    pub applied_ids: BTreeSet<String>,
    pub started_at: Option<f64>,
    pub last_active_at: Option<f64>,
    pub active: bool,
    pub idle_pending: bool,
}

impl Default for ExperimentStats {
    fn default() -> Self {
        Self { path: PathBuf::new(), key: String::new(), accumulated_s: 0.0, applied_ids: BTreeSet::new(), started_at: None, last_active_at: None, active: false, idle_pending: false }
    }
}

impl ExperimentStats {
    pub fn new() -> Self {
        let mut s = Self::default();
        s.path = config_path().parent().map(|p| p.join("experiment_stats.json")).unwrap_or_else(|| PathBuf::from("experiment_stats.json"));
        s
    }

    pub fn with_path(path: PathBuf) -> Self {
        let mut s = Self::default();
        s.path = path;
        s
    }

    fn load_raw(&self) -> Value {
        fs::read_to_string(&self.path).ok().and_then(|t| serde_json::from_str(&t).ok()).unwrap_or(Value::Null)
    }

    fn save(&self) {
        let payload = json!({
            "key": self.key,
            "accumulated_s": (self.accumulated_s * 1000.0).round() / 1000.0,
            "applied_ids": self.applied_ids.iter().cloned().collect::<Vec<_>>(),
            "started_at": self.started_at,
            "last_active_at": self.last_active_at,
            "active": self.active,
            "idle_pending": self.idle_pending,
        });
        if let Some(parent) = self.path.parent() { let _ = fs::create_dir_all(parent); }
        if let Ok(text) = serde_json::to_string_pretty(&payload) { let _ = fs::write(&self.path, text.as_bytes()); }
    }

    /// Load stats for a workbook; return true when the workbook changed.
    pub fn open(&mut self, excel_path: &str, signature: &str) -> bool {
        let new_key = format!("{excel_path}|{signature}");
        let raw = self.load_raw();
        let old_key = raw.get("key").and_then(|v| v.as_str()).unwrap_or("").to_string();
        let changed = !new_key.is_empty() && new_key != old_key;
        if new_key == self.key && !self.key.is_empty() { return false; }
        if changed {
            self.accumulated_s = 0.0;
            self.applied_ids.clear();
            self.started_at = None;
            self.last_active_at = None;
            self.active = false;
            self.idle_pending = false;
        } else {
            self.accumulated_s = raw.get("accumulated_s").and_then(|v| v.as_f64()).unwrap_or(0.0);
            self.applied_ids = raw.get("applied_ids").and_then(|v| v.as_array()).map(|a| a.iter().filter_map(|x| x.as_str().map(|s| s.to_string())).collect()).unwrap_or_default();
            self.started_at = raw.get("started_at").and_then(|v| v.as_f64());
            self.last_active_at = raw.get("last_active_at").and_then(|v| v.as_f64());
            self.active = raw.get("active").and_then(|v| v.as_bool()).unwrap_or(false);
            self.idle_pending = raw.get("idle_pending").and_then(|v| v.as_bool()).unwrap_or(false);
            if self.active {
                if let Some(last) = self.last_active_at {
                    let start = self.started_at.unwrap_or(last);
                    self.accumulated_s += (last - start).max(0.0);
                    self.active = false;
                    self.idle_pending = false;
                    self.started_at = None;
                }
            }
        }
        self.key = new_key;
        self.save();
        changed
    }

    pub fn record_apply(&mut self, condition_id: &str, now: Option<f64>) {
        let now = now.unwrap_or_else(now_epoch);
        if !self.active { self.started_at = Some(now); self.active = true; }
        self.last_active_at = Some(now);
        self.idle_pending = false;
        if !condition_id.is_empty() { self.applied_ids.insert(condition_id.to_string()); }
        self.save();
    }

    pub fn record_shut(&mut self, now: Option<f64>) {
        if !self.active { return; }
        let now = now.unwrap_or_else(now_epoch);
        self.last_active_at = Some(now);
        self.idle_pending = true;
        self.save();
    }

    /// End the active session at the last real activity.
    pub fn settle_idle(&mut self, now: Option<f64>) -> bool {
        if !self.active { return false; }
        let end = self.last_active_at.unwrap_or_else(|| now.unwrap_or_else(now_epoch));
        let start = self.started_at.unwrap_or(end);
        self.accumulated_s += (end - start).max(0.0);
        self.started_at = None;
        self.active = false;
        self.idle_pending = false;
        self.save();
        true
    }

    pub fn close(&mut self) {
        if !self.active { return; }
        if !self.idle_pending { self.last_active_at = Some(now_epoch()); }
        self.settle_idle(None);
    }

    pub fn current_total(&self, now: Option<f64>) -> f64 {
        let mut total = self.accumulated_s;
        if self.active {
            if let Some(start) = self.started_at {
                let end = if self.idle_pending { self.last_active_at } else { Some(now.unwrap_or_else(now_epoch)) };
                if let Some(end) = end { total += (end - start).max(0.0); }
            }
        }
        total
    }

    pub fn applied_count(&self) -> usize { self.applied_ids.len() }

    pub fn average_s(&self) -> Option<f64> {
        if self.applied_count() == 0 { None } else { Some(self.accumulated_s / self.applied_count() as f64) }
    }

    pub fn summary(&self, now: Option<f64>) -> String {
        let total_s = self.current_total(now);
        let total = format_duration(Some(total_s));
        let average = if self.applied_count() == 0 { "—".to_string() } else { format!("{}/工况", format_duration(Some(total_s / self.applied_count() as f64))) };
        format!("实验 {total} · 平均 {average}")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tmp(tag: &str) -> PathBuf {
        std::env::temp_dir().join(format!("alicat-stats-{tag}-{}-{}.json", std::process::id(),
            SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()))
    }

    #[test]
    fn duration_formatting() {
        assert_eq!(format_duration(None), "0s");
        assert_eq!(format_duration(Some(0.0)), "0s");
        assert_eq!(format_duration(Some(42.4)), "42s");
        assert_eq!(format_duration(Some(90.0)), "1.5 min");
        assert_eq!(format_duration(Some(7200.0)), "2.00 h");
        assert_eq!(format_duration(Some(172800.0)), "2.0 d");
    }

    #[test]
    fn record_apply_shut_settle_and_persistence() {
        let path = tmp("flow");
        let mut stats = ExperimentStats::with_path(path.clone());
        assert!(stats.open("book.xlsx", "sig1"));
        stats.record_apply("c1", Some(100.0));
        stats.record_apply("c2", Some(110.0));
        assert_eq!(stats.applied_count(), 2);
        stats.record_shut(Some(120.0));
        assert!(stats.idle_pending);
        assert!((stats.current_total(Some(200.0)) - 20.0).abs() < 1e-9, "idle_pending ends at shut");
        assert!(stats.settle_idle(None));
        assert!((stats.current_total(Some(300.0)) - 20.0).abs() < 1e-9);
        // reload same workbook resumes accumulated value
        let mut again = ExperimentStats::with_path(path.clone());
        assert!(!again.open("book.xlsx", "sig1"));
        assert!((again.accumulated_s - 20.0).abs() < 1e-9);
        assert_eq!(again.applied_count(), 2);
        // new signature resets
        assert!(again.open("book.xlsx", "sig2"));
        assert_eq!(again.accumulated_s, 0.0);
        assert_eq!(again.applied_count(), 0);
        let _ = fs::remove_file(&path);
    }

    #[test]
    fn crash_without_clean_shutdown_settles_at_last_activity() {
        let path = tmp("crash");
        let mut stats = ExperimentStats::with_path(path.clone());
        stats.open("b", "s");
        stats.record_apply("c", Some(50.0));
        stats.record_apply("c", Some(70.0));
        // simulate a new process reading an active record
        let mut next = ExperimentStats::with_path(path.clone());
        next.open("b", "s");
        assert!(!next.active);
        assert!((next.accumulated_s - 20.0).abs() < 1e-9);
        assert!(next.summary(None).starts_with("实验 "));
        let _ = fs::remove_file(&path);
    }
}
