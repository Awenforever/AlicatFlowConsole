//! Detect a likely empty gas cylinder / lost supply (port of supply.py).

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SupplyWarning {
    pub severity: String,
    pub text: String,
}

#[derive(Debug, Clone, Default)]
struct State {
    setpoint: f64,
    since: f64,
    baseline: Option<f64>,
    below_since: Option<f64>,
    warning: Option<SupplyWarning>,
    pressure_peak: Option<f64>,
}

#[derive(Debug, Clone)]
pub struct SupplyMonitor {
    pub settle_s: f64,
    pub hold_s: f64,
    states: std::collections::BTreeMap<String, State>,
}

impl SupplyMonitor {
    pub fn new(settle_s: f64, hold_s: f64) -> Self {
        Self { settle_s, hold_s, states: std::collections::BTreeMap::new() }
    }

    pub fn reset(&mut self, device_id: Option<&str>) {
        match device_id {
            None => self.states.clear(),
            Some(id) => { self.states.remove(id); }
        }
    }

    pub fn update(&mut self, device_id: &str, full_scale: f64, setpoint: Option<f64>, actual: Option<f64>, now: f64, pressure: Option<f64>) -> Option<SupplyWarning> {
        let (Some(setpoint), Some(actual)) = (setpoint, actual) else {
            self.reset(Some(device_id));
            return None;
        };
        let low_floor = (0.01 * full_scale.max(0.0)).max(0.5);
        if setpoint <= low_floor {
            self.reset(Some(device_id));
            return None;
        }
        let tolerance = (0.001 * full_scale.max(0.0)).max(0.01);
        let needs_reset = match self.states.get(device_id) {
            None => true,
            Some(st) => (setpoint - st.setpoint).abs() > tolerance,
        };
        if needs_reset {
            self.states.insert(device_id.to_string(), State {
                setpoint, since: now, baseline: Some(actual), ..State::default()
            });
            return None;
        }
        let st = self.states.get_mut(device_id).unwrap();
        if let Some(p) = pressure { st.pressure_peak = Some(st.pressure_peak.unwrap_or(p).max(p)); }
        if now - st.since < self.settle_s {
            st.baseline = Some(st.baseline.unwrap_or(actual).max(actual));
            return None;
        }
        st.baseline = Some(st.baseline.unwrap_or(actual).max(actual));
        let ratio = if setpoint != 0.0 { actual / setpoint } else { 1.0 };
        let drop = match st.baseline { Some(b) if b > 0.0 => 1.0 - actual / b, _ => 0.0 };
        let warning_now = ratio < 0.82 && (drop > 0.15 || ratio < 0.68);
        if warning_now {
            if st.below_since.is_none() { st.below_since = Some(now); }
            if now - st.below_since.unwrap_or(now) >= self.hold_s {
                let severity = if ratio < 0.35 { "critical" } else { "warning" };
                let text = if ratio >= 0.05 { format!("实际仅 {:.0}% 设定值", ratio * 100.0) } else { "实际流量接近 0".into() };
                let cause = Self::cause(st, pressure);
                st.warning = Some(SupplyWarning { severity: severity.into(), text: format!("{text}{cause}") });
                return st.warning.clone();
            }
            return st.warning.clone();
        }
        st.below_since = None;
        if ratio >= 0.90 { st.warning = None; }
        st.warning.clone()
    }

    fn cause(st: &State, pressure: Option<f64>) -> String {
        let Some(p) = pressure else { return "；检查气瓶/供气压力".into(); };
        let Some(peak) = st.pressure_peak else { return "；检查气瓶/供气压力".into(); };
        if peak <= 0.0 { return "；检查气瓶/供气压力".into(); }
        let drop = peak - p;
        let threshold = (0.03 * peak).max(0.5);
        if drop >= threshold {
            format!("；供气压力较峰值降 {drop:.1} PSI（疑似供气不足，检查气瓶/减压阀）")
        } else {
            "；供气压力未降（疑似下游阻塞或阀门问题）".into()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stable_flow_has_no_warning() {
        let mut m = SupplyMonitor::new(4.0, 3.0);
        for i in 0..20 {
            let t = i as f64 * 0.5;
            assert!(m.update("d", 500.0, Some(100.0), Some(100.0), t, Some(40.0)).is_none());
        }
    }

    #[test]
    fn decay_while_setpoint_unchanged_warns_after_settle_and_hold() {
        let mut m = SupplyMonitor::new(4.0, 3.0);
        let mut last = None;
        for i in 0..40 {
            let t = i as f64 * 0.5;
            let actual = if t < 4.5 { 100.0 } else { 60.0 };
            last = m.update("d", 500.0, Some(100.0), Some(actual), t, Some(14.0));
        }
        let w = last.expect("warning expected");
        assert_eq!(w.severity, "warning");
        assert!(w.text.contains("68") || w.text.contains("%"), "{}", w.text);
        assert!(w.text.contains("供气压力"), "{}", w.text);
    }

    #[test]
    fn setpoint_change_resets_and_zero_setpoint_clears() {
        let mut m = SupplyMonitor::new(4.0, 3.0);
        for i in 0..30 { m.update("d", 500.0, Some(100.0), Some(100.0), i as f64 * 0.5, Some(40.0)); }
        assert!(m.update("d", 500.0, Some(100.0), Some(100.0), 15.0, Some(40.0)).is_none());
        assert!(m.update("d", 500.0, Some(200.0), Some(200.0), 15.5, Some(40.0)).is_none());
        assert!(m.update("d", 500.0, Some(100.0), Some(100.0), 16.0, Some(40.0)).is_none());
        assert!(m.update("d", 500.0, Some(0.0), Some(0.0), 17.0, Some(40.0)).is_none());
        assert!(m.update("d", 500.0, Some(100.0), Some(100.0), 18.0, Some(40.0)).is_none());
    }
}
