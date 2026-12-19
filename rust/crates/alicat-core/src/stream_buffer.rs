//! A short, bounded history per device for fast reads and later plotting.
//! Port of stream_buffer.py.

use crate::model::DeviceSnapshot;
use std::collections::{BTreeMap, VecDeque};

#[derive(Debug, Clone, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Sample {
    pub t: f64,
    pub mass_flow: Option<f64>,
    pub setpoint: Option<f64>,
    pub pressure: Option<f64>,
    pub temperature: Option<f64>,
}

#[derive(Debug, Clone)]
pub struct StreamBuffer {
    pub window_s: f64,
    pub max_per_device: usize,
    series: BTreeMap<String, VecDeque<Sample>>,
}

impl StreamBuffer {
    pub fn new(window_s: f64, max_per_device: usize) -> Self {
        Self { window_s, max_per_device, series: BTreeMap::new() }
    }

    pub fn append(&mut self, device_id: &str, snapshot: &DeviceSnapshot, now: f64) {
        let series = self.series.entry(device_id.to_string()).or_default();
        while series.len() >= self.max_per_device { series.pop_front(); }
        series.push_back(Sample {
            t: now,
            mass_flow: snapshot.mass_flow,
            setpoint: snapshot.setpoint,
            pressure: snapshot.pressure,
            temperature: snapshot.temperature,
        });
        let cutoff = now - self.window_s;
        while let Some(front) = series.front() {
            if front.t < cutoff { series.pop_front(); } else { break; }
        }
    }

    pub fn append_now(&mut self, device_id: &str, snapshot: &DeviceSnapshot) {
        self.append(device_id, snapshot, wall_now());
    }

    pub fn tail(&self, device_id: &str, seconds: Option<f64>) -> Vec<Sample> {
        let Some(series) = self.series.get(device_id) else { return Vec::new(); };
        if series.is_empty() { return Vec::new(); }
        let Some(seconds) = seconds else { return series.iter().cloned().collect(); };
        let last_t = series.back().map(|s| s.t).unwrap_or(0.0);
        let cutoff = last_t - seconds;
        series.iter().filter(|s| s.t >= cutoff).cloned().collect()
    }

    pub fn devices(&self) -> Vec<String> { self.series.keys().cloned().collect() }

    pub fn clear(&mut self) { self.series.clear(); }
}

pub fn wall_now() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn snap(mass: f64) -> DeviceSnapshot {
        DeviceSnapshot { mass_flow: Some(mass), ..DeviceSnapshot::default() }
    }

    #[test]
    fn window_drops_old_samples() {
        let mut buf = StreamBuffer::new(60.0, 20000);
        buf.append("a", &snap(1.0), 100.0);
        buf.append("a", &snap(2.0), 150.0);
        buf.append("a", &snap(3.0), 200.0);
        let tail = buf.tail("a", None);
        assert_eq!(tail.len(), 2);
        assert_eq!(tail[0].mass_flow, Some(2.0));
    }

    #[test]
    fn maxlen_caps_memory() {
        let mut buf = StreamBuffer::new(1000.0, 3);
        for i in 0..10 { buf.append("a", &snap(i as f64), i as f64); }
        let tail = buf.tail("a", None);
        assert_eq!(tail.len(), 3);
        assert_eq!(tail.last().unwrap().mass_flow, Some(9.0));
    }

    #[test]
    fn seconds_filter() {
        let mut buf = StreamBuffer::new(60.0, 100);
        buf.append("a", &snap(1.0), 10.0);
        buf.append("a", &snap(2.0), 50.0);
        buf.append("a", &snap(3.0), 60.0);
        let tail = buf.tail("a", Some(15.0));
        assert_eq!(tail.len(), 2);
        assert!(tail.iter().all(|s| s.t >= 45.0));
    }

    #[test]
    fn unknown_device_is_empty() {
        let buf = StreamBuffer::new(60.0, 100);
        assert!(buf.tail("nope", None).is_empty());
        assert!(buf.devices().is_empty());
    }
}
