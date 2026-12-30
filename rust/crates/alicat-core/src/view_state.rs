//! Device card view state (port of the state derivation in alicat_console/ui/view_state.py:
//! build_device_view_state), independent of any UI toolkit.

use crate::model::{DeviceConfig, DeviceSnapshot};
use crate::physics::{flow_unit_pair, noise_pct, physics_hint, velocity_mps, workpoint_pct};
use crate::protocol::gas_matches;
use crate::supply::SupplyWarning;

pub const WORKPOINT_LOW_PCT: f64 = 5.0;
pub const WORKPOINT_HIGH_PCT: f64 = 95.0;
pub const NOISE_WARN_PCT: f64 = 1.0;
pub const DEFAULT_TOLERANCE_PCT: f64 = 2.0;

#[derive(Clone, Debug, PartialEq)]
pub struct CardState {
    pub online: bool,
    /// "online" | "reconnecting" | "offline"
    pub connection: &'static str,
    pub deviation_pct: Option<f64>,
    /// "stable" | "drift" | "alarm" | "settling" | "unknown"
    pub flow_state: &'static str,
    pub status_text: String,
    /// "ok" | "warn" | "error" | "connecting" | "muted"
    pub status_tone: &'static str,
    pub alarms: Vec<String>,
    /// Neutral note when the meter reports another gas than configured.
    pub gas_note: String,
    /// Derived physics line for the card's reserved strip ("" when not flowing).
    pub physics_hint: String,
    /// True when the strip carries a problem (alarms or running-point warnings), not just information.
    pub physics_warning: bool,
}

/// Relative deviation of the measured flow from the setpoint; when the setpoint is zero it is
/// expressed as a percentage of full scale.
pub fn deviation_pct(device: &DeviceConfig, snap: Option<&DeviceSnapshot>) -> Option<f64> {
    let snap = snap?;
    let m = snap.mass_flow?;
    let sp = snap.setpoint?;
    if sp.abs() < 1e-12 {
        Some(m.abs() / device.full_scale.max(1e-9) * 100.0)
    } else {
        Some((m - sp).abs() / sp.abs() * 100.0)
    }
}

fn tol_text(tolerance_pct: f64) -> String {
    if (tolerance_pct - tolerance_pct.round()).abs() < 1e-9 { format!("{}", tolerance_pct.round() as i64) } else { format!("{tolerance_pct}") }
}

/// One state object for both card layouts (list and grid) without changing the core math.
/// settle: "" (normal), "settling" (reading still climbing towards a fresh setpoint) or "settled".
pub fn build_card_state(device: &DeviceConfig, snap: Option<&DeviceSnapshot>, tolerance_pct: f64, settle: &str, recent: &[Option<f64>], supply_warning: Option<&SupplyWarning>) -> CardState {
    let Some(snap) = snap else {
        return CardState { online: false, connection: "offline", deviation_pct: None, flow_state: "unknown", status_text: "离线".into(), status_tone: "muted", alarms: Vec::new(), gas_note: String::new(), physics_hint: String::new(), physics_warning: false };
    };
    let dev = deviation_pct(device, Some(snap));
    let limit = (tolerance_pct * 2.0).max(8.0);
    // R308 (#11 user review, 2026-12-31): experiment-relevance gate. The relative formula alone flags a tiny
    // setpoint at the slightest noise and, at large setpoints, ignores whether the absolute error matters. An
    // error inside the instrument's accuracy envelope (±0.8 % of reading + ±0.2 % of full scale, Alicat spec) is
    // indistinguishable from measurement noise and has no experimental significance. `significant` requires the
    // absolute error to exceed BOTH the tolerance band and that accuracy floor → tiny signals are judged on
    // their true (absolute + noise) impact; at normal/large setpoints the tolerance band dominates as before.
    let (abs_err, accuracy_floor) = match (snap.mass_flow, snap.setpoint) {
        (Some(m), Some(sp)) => ((m - sp).abs(), (0.008 * sp.abs() + 0.002 * device.full_scale.max(0.0)).max(0.0)),
        _ => (0.0, 0.0),
    };
    let significant = abs_err > accuracy_floor && abs_err > tolerance_pct / 100.0 * snap.setpoint.unwrap_or(0.0).abs();
    let settling = settle == "settling";
    let mismatch = snap.online && !snap.gas.is_empty() && !device.gas.is_empty() && !gas_matches(&device.gas, &snap.gas);
    let critical = snap.critical_status();
    let mut alarms: Vec<String> = Vec::new();
    let mut gas_note = String::new();
    if mismatch {
        gas_note = format!("设备气体 {}，期望 {}（可写入同步，未同步前不允许应用工况）", snap.gas, device.gas);
    }
    if !critical.is_empty() { alarms.push(format!("设备故障：{}", critical.join(", "))); }
    if snap.online && !snap.error.is_empty() { alarms.push(format!("通讯异常：{}", snap.error)); }
    let tol = tol_text(tolerance_pct);
    let mut deviation_line = String::new();
    if let Some(d) = dev {
        deviation_line = if d > tolerance_pct { format!("流量偏差 {d:.1}%（超出 ±{tol}%）") } else { format!("流量偏差 {d:.1}%（±{tol}% 内）") };
    }
    if let Some(d) = dev {
        if d > tolerance_pct && !settling && significant { alarms.push(deviation_line.clone()); }
    }
    let mut warning_text = String::new();
    if let Some(w) = supply_warning {
        warning_text = format!("疑似供气异常：{}", w.text);
        alarms.push(warning_text.clone());
        if !deviation_line.is_empty() && !alarms.contains(&deviation_line) { alarms.push(deviation_line.clone()); }
    }
    let (flow_state, tone, text): (&'static str, &'static str, String) = if !snap.online {
        let tone = if snap.retry_count != 0 { "connecting" } else { "muted" };
        let mut text = if snap.retry_count != 0 { "重连中".to_string() } else { "离线".to_string() };
        if !snap.error.is_empty() && snap.retry_count == 0 { text = format!("离线：{}", snap.error); }
        ("unknown", tone, text)
    } else {
        let flow_state = match dev {
            None => "unknown",
            Some(d) if d <= tolerance_pct || !significant => "stable", // R308: within accuracy floor → stable, never red
            Some(_) if settling => "settling",
            Some(d) if d <= limit => "drift",
            Some(_) => "alarm",
        };
        let tone = if !critical.is_empty() || !snap.error.is_empty() || flow_state == "alarm" { "error" }
            else if supply_warning.is_some() || flow_state == "drift" || (flow_state == "settling" && dev.map(|d| d > limit).unwrap_or(false)) { "warn" }
            else { "ok" };
        let text = if mismatch { "气体待同步".to_string() }
            else if !critical.is_empty() { "设备故障".to_string() }
            else if !snap.error.is_empty() { "通讯异常".to_string() }
            else if flow_state == "settling" {
                match dev { Some(d) if d > limit => format!("调整中 · 偏差 {d:.0}%"), _ => "调整中".to_string() }
            }
            else if flow_state == "alarm" { format!("流量异常 {:.0}%", dev.unwrap_or(0.0)) }
            else { "在线".to_string() };
        (flow_state, tone, text)
    };
    let mut warnings: Vec<String> = Vec::new();
    if snap.online {
        let point = workpoint_pct(snap.mass_flow, device.full_scale);
        let flowing = point.map(|p| p > 0.05).unwrap_or(false);
        if flowing {
            if let Some(p) = point {
                if p < WORKPOINT_LOW_PCT { warnings.push(format!("工作点 {p:.0}%FS 偏低")); }
                else if p > WORKPOINT_HIGH_PCT { warnings.push(format!("工作点 {p:.0}%FS 偏高")); }
            }
        }
        let spread = noise_pct(recent, device.full_scale);
        if flowing {
            if let Some(s) = spread { if s > NOISE_WARN_PCT { warnings.push(format!("波动 ±{s:.1}%FS")); } }
            if device.pipe_diameter_mm <= 0.0 { warnings.push("需填管径".to_string()); }
        }
    }
    let (mut hint, hint_warning) = if snap.online {
        let gas = if snap.gas.is_empty() { device.gas.clone() } else { snap.gas.clone() };
        let pair = flow_unit_pair(&device.unit, "");
        let velocity = velocity_mps(snap.volumetric_flow, &device.unit, device.pipe_diameter_mm);
        physics_hint(&gas, snap.mass_flow, snap.volumetric_flow, snap.pressure, snap.temperature, device.pipe_diameter_mm, device.full_scale, velocity, &pair)
    } else { (String::new(), false) };
    let physics_warning = !warnings.is_empty() || hint_warning;
    if !warnings.is_empty() {
        let mut parts = warnings;
        if !hint.is_empty() { parts.push(hint); }
        hint = parts.join(" · ");
    }
    CardState {
        online: snap.online,
        connection: if snap.online { "online" } else if snap.retry_count != 0 { "reconnecting" } else { "offline" },
        deviation_pct: dev,
        flow_state,
        status_text: text,
        status_tone: tone,
        alarms,
        gas_note,
        physics_hint: hint,
        physics_warning,
    }
}

/// Default settle window (s): how long a reading may take to approach a fresh setpoint before a
/// lack of progress is called a fault.
pub const SETTLE_SECONDS: f64 = 3.0;

/// Tell a normal approach apart from a loop that is running away (port of view_state.SettleTracker).
/// A setpoint change opens a settle window: inside it a large deviation is expected. A deviation
/// that grows again (diverging) or stops making progress for a whole window (failed) is a fault.
#[derive(Clone, Debug)]
pub struct SettleTracker {
    pub settle_s: f64,
    /// None = the Python sentinel "no setpoint seen yet"; Some(setpoint) afterwards.
    setpoint: Option<Option<f64>>,
    best: Option<f64>,
    prev: Option<f64>,
    improved_at: f64,
    pub phase: &'static str,
}

impl SettleTracker {
    pub fn new(settle_s: f64) -> Self {
        Self { settle_s, setpoint: None, best: None, prev: None, improved_at: 0.0, phase: "unknown" }
    }
    /// Feed one reading; returns the phase: "unknown" | "settling" | "converged" | "diverging" | "failed".
    pub fn update(&mut self, now: f64, setpoint: Option<f64>, deviation: Option<f64>, tolerance: f64) -> &'static str {
        let Some(deviation) = deviation else {
            self.setpoint = Some(setpoint);
            self.best = None; self.prev = None; self.improved_at = now; self.phase = "unknown";
            return self.phase;
        };
        if self.setpoint != Some(setpoint) {
            self.setpoint = Some(setpoint);
            self.best = Some(deviation); self.prev = Some(deviation); self.improved_at = now; self.phase = "settling";
            return self.phase;
        }
        if deviation <= tolerance {
            self.best = Some(deviation); self.prev = Some(deviation); self.improved_at = now; self.phase = "converged";
            return self.phase;
        }
        let best = match self.best { Some(b) => b.min(deviation), None => deviation };
        let mut phase = "settling";
        if let Some(prev) = self.prev {
            if deviation > best * 1.15 + tolerance {
                phase = "diverging"; // overshoot or run-away: moving away from target
            } else if deviation < prev * 0.999 {
                phase = "settling"; // still climbing towards target
                self.improved_at = now;
            } else if now - self.improved_at > self.settle_s {
                phase = "failed"; // stalled well outside tolerance
            }
        } else if now - self.improved_at > self.settle_s {
            phase = "failed";
        }
        self.phase = phase;
        self.best = Some(best);
        self.prev = Some(deviation);
        self.phase
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn device() -> DeviceConfig {
        DeviceConfig { id: "mfc".into(), label: "CH4".into(), gas: "CH4".into(), port_id: "bus1".into(), unit_id: "A".into(), unit: "SCCM".into(), role: "fuel".into(), full_scale: 500.0, max_setpoint: 500.0, pipe_diameter_mm: 10.0, ..DeviceConfig::default() }
    }
    fn snap() -> DeviceSnapshot {
        DeviceSnapshot { device_id: "mfc".into(), unit_id: "A".into(), online: true, setpoint: Some(196.7), mass_flow: Some(196.5), volumetric_flow: Some(196.5), pressure: Some(101.3), temperature: Some(24.0), gas: "CH4".into(), control_variable: "mass_flow".into(), ..DeviceSnapshot::default() }
    }

    #[test]
    fn stable_online_device() {
        let s = build_card_state(&device(), Some(&snap()), DEFAULT_TOLERANCE_PCT, "", &[], None);
        assert!(s.online); assert_eq!(s.connection, "online");
        assert_eq!(s.flow_state, "stable"); assert_eq!(s.status_tone, "ok"); assert_eq!(s.status_text, "在线");
        assert!(s.alarms.is_empty());
        let dev = s.deviation_pct.unwrap();
        assert!((dev - 0.10168).abs() < 1e-3, "{dev}");
        assert!(!s.physics_hint.is_empty() && s.physics_hint.contains("标况"), "{}", s.physics_hint);
    }

    #[test]
    fn deviation_alarm_drift_and_tolerance() {
        // 300 vs setpoint 475 -> 36.8 % off -> alarm (> 2*tolerance = 8 %) with an alarm line
        let mut d = device(); d.full_scale = 500.0;
        let mut s = snap(); s.setpoint = Some(475.0); s.mass_flow = Some(300.0);
        let st = build_card_state(&d, Some(&s), 2.0, "", &[], None);
        assert_eq!(st.flow_state, "alarm"); assert_eq!(st.status_tone, "error");
        assert!(st.status_text.starts_with("流量异常"), "{}", st.status_text);
        let line = st.alarms.iter().find(|a| a.starts_with("流量偏差")).expect("deviation alarm");
        assert!(line.contains("超出 ±2%"), "{line}"); assert!(line.contains("36.8%"), "{line}");
        // 470 vs 475 -> 1.05 % -> stable (within tolerance), no alarm line
        let mut s2 = snap(); s2.setpoint = Some(475.0); s2.mass_flow = Some(470.0);
        let st2 = build_card_state(&d, Some(&s2), 2.0, "", &[], None);
        assert_eq!(st2.flow_state, "stable"); assert_eq!(st2.status_tone, "ok");
        assert!(st2.alarms.is_empty());
        // 450 vs 475 -> 5.26 % -> drift (within 8 % limit) -> warn
        let mut s3 = snap(); s3.setpoint = Some(475.0); s3.mass_flow = Some(450.0);
        let st3 = build_card_state(&d, Some(&s3), 2.0, "", &[], None);
        assert_eq!(st3.flow_state, "drift"); assert_eq!(st3.status_tone, "warn");
        assert!(st3.alarms.iter().any(|a| a.contains("超出 ±2%")));
        // while settling the deviation is expected: flow_state settling, status text 调整中
        let mut s4 = snap(); s4.setpoint = Some(475.0); s4.mass_flow = Some(300.0);
        let st4 = build_card_state(&d, Some(&s4), 2.0, "settling", &[], None);
        assert_eq!(st4.flow_state, "settling"); assert_eq!(st4.status_tone, "warn");
        assert!(st4.status_text.starts_with("调整中"), "{}", st4.status_text);
        assert!(!st4.alarms.iter().any(|a| a.starts_with("流量偏差")));
    }

    #[test]
    fn zero_setpoint_deviation_uses_full_scale() {
        let mut s = snap(); s.setpoint = Some(0.0); s.mass_flow = Some(25.0);
        let st = build_card_state(&device(), Some(&s), 2.0, "", &[], None);
        assert!((st.deviation_pct.unwrap() - 5.0).abs() < 1e-9);
        assert_eq!(st.flow_state, "drift");
    }

    #[test]
    fn supply_warning_is_separate_from_online_and_keeps_deviation() {
        let mut s = snap(); s.setpoint = Some(475.0); s.mass_flow = Some(470.0);
        let w = SupplyWarning { severity: "warning".into(), text: "实际仅 67% 设定值；检查气源压力".into() };
        let st = build_card_state(&device(), Some(&s), 2.0, "settling", &[], Some(&w));
        assert!(st.online);
        assert_eq!(st.status_tone, "warn");
        assert!(st.alarms.iter().any(|a| a == "疑似供气异常：实际仅 67% 设定值；检查气源压力"), "{:?}", st.alarms);
        let dev = st.alarms.iter().find(|a| a.starts_with("流量偏差")).expect("deviation rides along");
        assert!(dev.contains("±2% 内"), "{dev}");
        // without a supply warning the in-tolerance deviation produces no alarm line
        let st2 = build_card_state(&device(), Some(&s), 2.0, "settling", &[], None);
        assert!(!st2.alarms.iter().any(|a| a.starts_with("流量偏差")));
        // in tolerance while settling: stable / ok (only a supply warning or a drift raises the tone)
        assert_eq!(st2.flow_state, "stable");
        assert_eq!(st2.status_tone, "ok");
    }

    #[test]
    fn offline_reconnecting_and_never_stale_measurements() {
        let mut s = snap(); s.online = false; s.mass_flow = None; s.volumetric_flow = None; s.pressure = None; s.temperature = None; s.setpoint = None; s.error = "no heartbeat".into(); s.retry_count = 1;
        let st = build_card_state(&device(), Some(&s), 2.0, "", &[], None);
        assert!(!st.online); assert_eq!(st.connection, "reconnecting"); assert_eq!(st.status_tone, "connecting");
        assert_eq!(st.status_text, "重连中");
        assert!(st.physics_hint.is_empty());
        // without retry the error is shown in the badge text
        s.retry_count = 0;
        let st2 = build_card_state(&device(), Some(&s), 2.0, "", &[], None);
        assert_eq!(st2.status_tone, "muted"); assert_eq!(st2.status_text, "离线：no heartbeat");
        // None snapshot -> plain offline
        let st3 = build_card_state(&device(), None, 2.0, "", &[], None);
        assert_eq!(st3.status_tone, "muted"); assert_eq!(st3.status_text, "离线"); assert_eq!(st3.connection, "offline");
    }

    #[test]
    fn critical_status_error_and_gas_mismatch_notes() {
        let mut s = snap(); s.status = vec!["ADC".into(), "NORMAL".into(), "OPL".into()];
        let st = build_card_state(&device(), Some(&s), 2.0, "", &[], None);
        assert_eq!(st.status_tone, "error"); assert_eq!(st.status_text, "设备故障");
        assert!(st.alarms.iter().any(|a| a == "设备故障：ADC, OPL"), "{:?}", st.alarms);
        // comm error alone
        let mut s2 = snap(); s2.error = "timeout".into();
        let st2 = build_card_state(&device(), Some(&s2), 2.0, "", &[], None);
        assert_eq!(st2.status_tone, "error"); assert_eq!(st2.status_text, "通讯异常");
        assert!(st2.alarms.iter().any(|a| a == "通讯异常：timeout"));
        // gas mismatch is a neutral note, not an alarm
        let mut s3 = snap(); s3.gas = "N2".into();
        let st3 = build_card_state(&device(), Some(&s3), 2.0, "", &[], None);
        assert_eq!(st3.status_text, "气体待同步");
        assert!(st3.gas_note.contains("设备气体 N2，期望 CH4"), "{}", st3.gas_note);
        assert!(!st3.alarms.iter().any(|a| a.contains("气体")));
    }


    #[test]
    fn settle_tracker_phases() {
        let mut t = SettleTracker::new(SETTLE_SECONDS);
        assert_eq!(t.update(0.0, Some(475.0), None, 2.0), "unknown");
        assert_eq!(t.update(1.0, Some(475.0), Some(30.0), 2.0), "settling");
        assert_eq!(t.update(2.0, Some(475.0), Some(20.0), 2.0), "settling"); // improving
        assert_eq!(t.update(3.0, Some(475.0), Some(1.0), 2.0), "converged"); // inside tolerance
        // a new setpoint opens a fresh settle window even with the same deviation
        assert_eq!(t.update(4.0, Some(300.0), Some(25.0), 2.0), "settling");
        assert_eq!(t.update(5.0, Some(300.0), Some(40.0), 2.0), "diverging"); // 40 > min(25,40)*1.15+2 = 30.75
        // a missing deviation resets to unknown
        assert_eq!(t.update(6.0, None, None, 2.0), "unknown");
    }

    #[test]
    fn settle_tracker_stalls_to_failed_after_the_window() {
        let mut s = SettleTracker::new(3.0);
        assert_eq!(s.update(0.0, Some(100.0), Some(10.0), 2.0), "settling");
        assert_eq!(s.update(1.0, Some(100.0), Some(10.0), 2.0), "settling");
        assert_eq!(s.update(2.0, Some(100.0), Some(10.0), 2.0), "settling");
        assert_eq!(s.update(4.5, Some(100.0), Some(10.0), 2.0), "failed"); // no progress for > 3 s
        // progress again clears the stall (still outside tolerance -> settling)
        assert_eq!(s.update(5.0, Some(100.0), Some(9.0), 2.0), "settling");
        // convergence wins regardless of the window
        assert_eq!(s.update(6.0, Some(100.0), Some(2.0), 2.0), "converged");
    }

    #[test]
    fn settle_phase_drives_card_state() {
        let d = device();
        let mut s = snap(); s.setpoint = Some(475.0); s.mass_flow = Some(300.0); s.volumetric_flow = Some(300.0);
        // while settling: expected deviation -> warn, 调整中 text, no deviation alarm
        let st = build_card_state(&d, Some(&s), 2.0, "settling", &[], None);
        assert_eq!(st.flow_state, "settling"); assert_eq!(st.status_tone, "warn");
        assert_eq!(st.status_text, "调整中 · 偏差 37%");
        assert!(!st.alarms.iter().any(|a| a.starts_with("流量偏差")), "{:?}", st.alarms);
        // a tracker that reports "settling" feeds exactly that phase into the card state
        let mut t = SettleTracker::new(SETTLE_SECONDS);
        let dev = deviation_pct(&d, Some(&s));
        assert_eq!(t.update(0.0, s.setpoint, dev, 2.0), "settling");
        let st = build_card_state(&d, Some(&s), 2.0, t.phase, &[], None);
        assert_eq!(st.status_tone, "warn");
        assert!(st.status_text.starts_with("调整中"));
        // a stalled / failed approach is reported as the alarm it is
        let st = build_card_state(&d, Some(&s), 2.0, "failed", &[], None);
        assert_eq!(st.flow_state, "alarm"); assert_eq!(st.status_tone, "error");
        assert_eq!(st.status_text, "流量异常 37%");
        assert!(st.alarms.iter().any(|a| a.contains("超出 ±2%")));
        // within tolerance the phase is irrelevant
        let mut ok = s.clone(); ok.mass_flow = Some(470.0);
        let st = build_card_state(&d, Some(&ok), 2.0, "converged", &[], None);
        assert_eq!(st.flow_state, "stable"); assert_eq!(st.status_tone, "ok");
    }

    #[test]
    fn running_point_warnings_prepend_the_physics_hint() {
        // high work point: 480 / 500 = 96 %FS > 95
        let mut s = snap(); s.mass_flow = Some(480.0); s.setpoint = Some(480.0);
        let st = build_card_state(&device(), Some(&s), 2.0, "", &[], None);
        assert!(st.physics_warning);
        assert!(st.physics_hint.starts_with("工作点 96%FS 偏高"), "{}", st.physics_hint);
        assert!(st.physics_hint.contains("标况"), "{}", st.physics_hint);
        // low work point: 10 / 500 = 2 %FS < 5
        let mut s2 = snap(); s2.mass_flow = Some(10.0); s2.setpoint = Some(0.0);
        let st2 = build_card_state(&device(), Some(&s2), 2.0, "", &[], None);
        assert!(st2.physics_hint.starts_with("工作点 2%FS 偏低"), "{}", st2.physics_hint);
        // noise warning from a shaky recent series
        let mut s3 = snap(); s3.mass_flow = Some(200.0); s3.setpoint = Some(200.0);
        let recent = vec![Some(190.0), Some(210.0), Some(190.0), Some(210.0), Some(190.0), Some(210.0)];
        let st3 = build_card_state(&device(), Some(&s3), 2.0, "", &recent, None);
        assert!(st3.physics_hint.contains("波动 ±"), "{}", st3.physics_hint);
        // missing bore: needs the pipe diameter
        let mut no_bore = device(); no_bore.pipe_diameter_mm = 0.0;
        let st4 = build_card_state(&no_bore, Some(&s3), 2.0, "", &[], None);
        assert!(st4.physics_hint.contains("需填管径"), "{}", st4.physics_hint);
        // idle meter: no warnings, no hint
        let mut s5 = snap(); s5.mass_flow = Some(0.0); s5.volumetric_flow = Some(0.0); s5.setpoint = Some(0.0);
        let st5 = build_card_state(&device(), Some(&s5), 2.0, "", &[], None);
        assert!(!st5.physics_warning); assert_eq!(st5.physics_hint, "");
    }

    /// R290 (#11 user review): audit lock against Python 3138d28 view_state.py. Zero / very small setpoints:
    /// deviation is %FS when setpoint==0 and relative when setpoint!=0 (deviation_pct 52–57); a card turns red
    /// only when tone=="error": critical status, comm error, or flow_state=="alarm" (dev > max(8, 2*tolerance) and
    /// not settling). Zero-point noise on a normally ranged meter is therefore harmless; full_scale==0 makes
    /// the Python formula itself yield ~2e9 %.
    /// R308 (user 2026-12-31): the alarm is additionally gated on experiment relevance — the absolute error must
    /// exceed the instrument accuracy envelope (±0.8 % of reading + ±0.2 % of FS) as well as the tolerance band.
    #[test]
    fn zero_and_small_setpoint_alarm_conditions_follow_experiment_relevance() {
        // zero setpoint, full_scale 500, tiny zero noise 0.02 → 0.004 %FS → stable/ok, no alarm
        let mut z = snap(); z.setpoint = Some(0.0); z.mass_flow = Some(0.02); z.volumetric_flow = Some(0.02);
        let st = build_card_state(&device(), Some(&z), 2.0, "", &[], None);
        assert_eq!(st.flow_state, "stable"); assert_eq!(st.status_tone, "ok"); assert!(st.alarms.is_empty(), "{:?}", st.alarms);
        assert!((st.deviation_pct.unwrap() - 0.004).abs() < 1e-9);
        // full_scale == 0 (unconfirmed scan profile) is an invalid range: accuracy floor is 0 → still alarm/error
        let mut d0 = device(); d0.full_scale = 0.0;
        let st0 = build_card_state(&d0, Some(&z), 2.0, "", &[], None);
        assert_eq!(st0.flow_state, "alarm"); assert_eq!(st0.status_tone, "error");
        assert_eq!(st0.status_text, "流量异常 2000000000%");
        assert!(st0.alarms[0] == "流量偏差 2000000000.0%（超出 ±2%）", "{:?}", st0.alarms);
        // small setpoint 0.5 on a 500 SCCM meter: accuracy floor = 0.008·0.5 + 0.002·500 = 1.004 SCCM.
        // 0.52 (4 % rel, 0.02 abs) and 0.55 (10 % rel, 0.05 abs) are far inside the noise envelope → stable/ok.
        let mut sp = snap(); sp.setpoint = Some(0.5); sp.mass_flow = Some(0.52); sp.volumetric_flow = Some(0.52);
        let sd = build_card_state(&device(), Some(&sp), 2.0, "", &[], None);
        assert_eq!(sd.flow_state, "stable"); assert_eq!(sd.status_tone, "ok"); assert!(sd.alarms.is_empty(), "{:?}", sd.alarms);
        sp.mass_flow = Some(0.55);
        let sa = build_card_state(&device(), Some(&sp), 2.0, "", &[], None);
        assert_eq!(sa.flow_state, "stable"); assert_eq!(sa.status_tone, "ok"); assert!(sa.alarms.is_empty(), "{:?}", sa.alarms);
        // a 1.5 SCCM leak on that 0.5 SCCM target exceeds the 1.004 floor and is a real (300 %) alarm
        sp.mass_flow = Some(2.0);
        let sk = build_card_state(&device(), Some(&sp), 2.0, "", &[], None);
        assert_eq!(sk.flow_state, "alarm"); assert_eq!(sk.status_tone, "error"); assert_eq!(sk.status_text, "流量异常 300%");
        assert!(sk.alarms[0].starts_with("流量偏差 300.0%（超出 ±2%）"), "{:?}", sk.alarms);
        // mid setpoint 20 SCCM: floor = 1.16 SCCM > tolerance band 0.4 → 1.0 SCCM off (5 %) is still inside accuracy → stable
        let mut m = snap(); m.setpoint = Some(20.0); m.mass_flow = Some(19.0); m.volumetric_flow = Some(19.0);
        let sm = build_card_state(&device(), Some(&m), 2.0, "", &[], None);
        assert_eq!(sm.flow_state, "stable"); assert_eq!(sm.status_tone, "ok"); assert!(sm.alarms.is_empty(), "{:?}", sm.alarms);
        // 2 SCCM off (10 %) exceeds accuracy 1.16 and tolerance 0.4 → alarm
        m.mass_flow = Some(18.0);
        let sma = build_card_state(&device(), Some(&m), 2.0, "", &[], None);
        assert_eq!(sma.flow_state, "alarm"); assert_eq!(sma.status_tone, "error"); assert_eq!(sma.status_text, "流量异常 10%");
        // large setpoint 500: 485 (3 %, 15 abs) → drift/warn; 459 (8.2 %, 41 abs) → alarm/error
        let mut big = snap(); big.setpoint = Some(500.0); big.mass_flow = Some(485.0); big.volumetric_flow = Some(485.0);
        let sb = build_card_state(&device(), Some(&big), 2.0, "", &[], None);
        assert_eq!(sb.flow_state, "drift"); assert_eq!(sb.status_tone, "warn");
        assert!(sb.alarms.iter().any(|a| a.starts_with("流量偏差 3.0%（超出 ±2%）")), "{:?}", sb.alarms);
        big.mass_flow = Some(459.0);
        let sba = build_card_state(&device(), Some(&big), 2.0, "", &[], None);
        assert_eq!(sba.flow_state, "alarm"); assert_eq!(sba.status_tone, "error"); assert_eq!(sba.status_text, "流量异常 8%");
        // settling suppresses the alarm on a significant error: 450 vs 500 (10 %) → warn "调整中 · 偏差 10%"
        big.mass_flow = Some(450.0);
        let ss = build_card_state(&device(), Some(&big), 2.0, "settling", &[], None);
        assert_eq!(ss.flow_state, "settling"); assert_eq!(ss.status_tone, "warn"); assert_eq!(ss.status_text, "调整中 · 偏差 10%");
        assert!(ss.alarms.is_empty(), "{:?}", ss.alarms);
    }
}
