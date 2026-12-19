//! Display names used while the console runs against the built-in simulator
//! (port of alicat_console/demo_profile.py). Demo mode never persists these.

use crate::model::AppConfig;

pub const DEMO_LABELS: [(&str, &str); 4] = [
    ("ch4_main", "CH4 · MC-L-500 · 500 SCCM"),
    ("c2h4_500", "C2H4 · 21-1-02-0-500-500 · #470593"),
    ("n2_250", "N2 · 21-1-00-1-250-250 · #61953"),
    ("ch4_coflow", "Air · MFC 2 SLPM"),
];

pub fn demo_label(device_id: &str) -> Option<&'static str> {
    DEMO_LABELS.iter().find(|(id, _)| *id == device_id).map(|(_, label)| *label)
}

/// Rewrite device labels in place (only devices with a known demo nameplate).
pub fn apply_demo_labels(cfg: &mut AppConfig) {
    for device in cfg.devices.iter_mut() {
        if let Some(label) = demo_label(&device.id) { device.label = label.to_string(); }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::DeviceConfig;

    #[test]
    fn demo_labels_only_touch_known_devices() {
        let mut cfg = AppConfig::default();
        let mk = |id: &str, label: &str| DeviceConfig { id: id.into(), label: label.into(), gas: "CH4".into(), unit: "SCCM".into(), ..DeviceConfig::default() };
        cfg.devices = vec![mk("ch4_main", "CH4 主流量 (500 SCCM)"), mk("c2h4_500", "old"), mk("n2_250", "old"), mk("ch4_coflow", "old"), mk("custom", "keep me")];
        apply_demo_labels(&mut cfg);
        assert_eq!(cfg.devices[0].label, "CH4 · MC-L-500 · 500 SCCM");
        assert_eq!(cfg.devices[1].label, "C2H4 · 21-1-02-0-500-500 · #470593");
        assert_eq!(cfg.devices[2].label, "N2 · 21-1-00-1-250-250 · #61953");
        assert_eq!(cfg.devices[3].label, "Air · MFC 2 SLPM");
        assert_eq!(cfg.devices[4].label, "keep me");
        assert_eq!(cfg.devices[0].gas, "CH4");
        assert_eq!(demo_label("missing"), None);
    }
}
