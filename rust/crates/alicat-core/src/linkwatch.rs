//! Watch each device for silence and report the gap once per episode (port of linkwatch.py).

use crate::model::DeviceSnapshot;
use std::collections::{BTreeMap, BTreeSet};

pub struct LinkWatchdog {
    pub threshold_s: f64,
    last_seen: BTreeMap<String, f64>,
    first_seen: BTreeMap<String, f64>,
    offline_since: BTreeMap<String, f64>,
    warned: BTreeSet<String>,
    clock: Box<dyn FnMut() -> f64>,
}

impl LinkWatchdog {
    pub fn new(threshold_s: f64) -> Self {
        use std::sync::atomic::{AtomicU64, Ordering};
        static START: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
        let _ = START.get_or_init(std::time::Instant::now);
        let _ = AtomicU64::new(0).load(Ordering::Relaxed);
        Self::with_clock(threshold_s, Box::new(|| START.get().map(|t| t.elapsed().as_secs_f64()).unwrap_or(0.0)))
    }

    pub fn with_clock(threshold_s: f64, clock: Box<dyn FnMut() -> f64>) -> Self {
        Self { threshold_s, last_seen: BTreeMap::new(), first_seen: BTreeMap::new(), offline_since: BTreeMap::new(), warned: BTreeSet::new(), clock }
    }

    pub fn observe(&mut self, snapshots: &[DeviceSnapshot]) -> Vec<(String, String)> {
        let now = (self.clock)();
        let mut events = Vec::new();
        for snap in snapshots {
            let key = snap.device_id.clone();
            if key.is_empty() { continue; }
            self.first_seen.entry(key.clone()).or_insert(now);
            if snap.online {
                if let Some(since) = self.offline_since.remove(&key) {
                    let gap = now - since;
                    self.warned.remove(&key);
                    events.push(("INFO".to_string(), format!("设备 {} 恢复应答，中断 {gap:.1} s。", Self::label(snap))));
                }
                self.last_seen.insert(key, now);
                continue;
            }
            let seen = *self.last_seen.get(&key).or_else(|| self.first_seen.get(&key)).unwrap_or(&now);
            let silent = now - seen;
            if silent < self.threshold_s { continue; }
            self.offline_since.entry(key.clone()).or_insert(seen);
            if self.warned.contains(&key) { continue; }
            self.warned.insert(key);
            events.push(("WARN".to_string(), format!("设备 {} 已 {silent:.1} s 无应答（阈值 {:.0} s）。", Self::label(snap), self.threshold_s)));
        }
        events
    }

    fn label(snap: &DeviceSnapshot) -> String {
        if snap.unit_id.is_empty() { "?".to_string() } else { snap.unit_id.clone() }
    }

    pub fn reset(&mut self) {
        self.last_seen.clear();
        self.first_seen.clear();
        self.offline_since.clear();
        self.warned.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Arc, Mutex};

    fn snap(id: &str, unit: &str, online: bool) -> DeviceSnapshot {
        DeviceSnapshot { device_id: id.into(), unit_id: unit.into(), online, ..Default::default() }
    }

    #[test]
    fn one_warn_and_one_recovery_per_outage() {
        let now = Arc::new(Mutex::new(0.0f64));
        let n2 = now.clone();
        let mut wd = LinkWatchdog::with_clock(3.0, Box::new(move || *n2.lock().unwrap()));
        assert!(wd.observe(&[snap("a", "A", true)]).is_empty());
        *now.lock().unwrap() = 1.0;
        assert!(wd.observe(&[snap("a", "A", false)]).is_empty(), "below threshold");
        *now.lock().unwrap() = 4.0;
        let ev = wd.observe(&[snap("a", "A", false)]);
        assert_eq!(ev.len(), 1);
        assert_eq!(ev[0].0, "WARN");
        assert!(ev[0].1.contains("设备 A"), "{}", ev[0].1);
        *now.lock().unwrap() = 5.0;
        assert!(wd.observe(&[snap("a", "A", false)]).is_empty(), "warned once");
        *now.lock().unwrap() = 6.0;
        let ev = wd.observe(&[snap("a", "A", true)]);
        assert_eq!(ev.len(), 1);
        assert_eq!(ev[0].0, "INFO");
        assert!(ev[0].1.contains("恢复应答"), "{}", ev[0].1);
        assert!(ev[0].1.contains("6.0 s"), "{}", ev[0].1);
        *now.lock().unwrap() = 7.0;
        assert!(wd.observe(&[snap("a", "A", true)]).is_empty());
    }
}
