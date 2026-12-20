//! Applying scan results to the configuration (port of main_window._apply_discovered_devices and
//! infer_role): a pure function so it can be tested without any UI or hardware.

use crate::discovery::DiscoveredDevice;
use crate::model::{AppConfig, DeviceConfig, PortConfig};
use std::collections::{BTreeSet, HashMap};

/// Ordered gas -> role table (main_window.ROLE_BY_GAS); the order matters for substring matching.
pub const ROLE_BY_GAS: &[(&str, &str)] = &[
    ("CH4", "fuel"), ("H2", "fuel"), ("C2H4", "fuel"), ("C2H6", "fuel"),
    ("C3H8", "fuel"), ("C3H6", "fuel"), ("CO", "fuel"), ("C4H10", "fuel"),
    ("N2", "diluent"), ("CO2", "diluent"), ("AR", "diluent"), ("HE", "diluent"),
    ("NE", "diluent"), ("KR", "diluent"), ("XE", "diluent"),
    ("AIR", "coflow"), ("O2", "coflow"),
];

/// Semantic role from the gas name; never overrides a manual choice.
/// Exact match first; otherwise the first table key the token starts with or contains.
pub fn infer_role(gas: &str) -> &'static str {
    let token = gas.trim().to_uppercase();
    if token.is_empty() { return "unknown"; }
    if let Some((_, role)) = ROLE_BY_GAS.iter().find(|(k, _)| *k == token) { return role; }
    for (key, role) in ROLE_BY_GAS {
        if token.starts_with(key) || token.contains(key) { return role; }
    }
    "unknown"
}

fn same_gas(left: &str, right: &str) -> bool {
    let a = left.trim().to_uppercase();
    let b = right.trim().to_uppercase();
    a.is_empty() || b.is_empty() || a == b
}

/// What is on the wire right now: (unit id, port id, baud) of every enabled device.
/// Used to decide whether applying a scan changes anything that would need a reconnect.
pub fn connection_signature(cfg: &AppConfig) -> BTreeSet<(String, String, i64)> {
    let baud_by_port: HashMap<&str, i64> = cfg.ports.iter().map(|p| (p.id.as_str(), p.baud)).collect();
    cfg.devices.iter().filter(|d| d.enabled)
        .map(|d| (d.unit_id.to_uppercase(), d.port_id.clone(), baud_by_port.get(d.port_id.as_str()).copied().unwrap_or(0)))
        .collect()
}

/// Apply the ticked scan results to a copy of cfg. Returns the new configuration and the number
/// of selected (enabled) devices. Existing devices with the same unit id AND gas are reused so
/// their label/range/mappings survive; a gas mismatch never donates the old identity. Ticking a
/// device means connect it; configured devices left unticked are disabled, never deleted.
pub fn apply_discovered(old_cfg: &AppConfig, discovered: &[DiscoveredDevice], demo: bool) -> (AppConfig, usize) {
    let mut cfg = old_cfg.clone();
    let old_devices = old_cfg.devices.clone();
    let old_ports = old_cfg.ports.clone();
    let mut used_ports: Vec<(String, PortConfig)> = Vec::new();
    let mut new_ports: Vec<PortConfig> = Vec::new();
    let mut new_devices: Vec<DeviceConfig> = Vec::new();

    let make_port = |key: &str, id: String| PortConfig { id, port: key.to_string(), baud: 19200, timeout_ms: 450, retries: 2, ..PortConfig::default() };

    for item in discovered {
        // ---- port_for(item.port): reuse an existing port group or create one ----
        let key: &str = if item.port == "DEMO" { "" } else { item.port.as_str() };
        let port_id: String = if let Some((_, p)) = used_ports.iter().find(|(k, _)| k == key) {
            p.id.clone()
        } else {
            let mut existing: Option<PortConfig> = old_ports.iter().find(|p| p.port == key).cloned();
            if existing.is_none() {
                existing = old_ports.iter().find(|p| p.port.is_empty() && !new_ports.iter().any(|x| x.id == p.id)).cloned();
            }
            let mut p = match existing {
                Some(mut p) => { p.port = key.to_string(); p }
                None => {
                    // first free portN: never reuse the id of an existing (old) port group
                    let mut n = new_ports.len() + 1;
                    let id = loop {
                        let cand = format!("port{n}");
                        if !new_ports.iter().any(|x| x.id == cand) && !old_ports.iter().any(|x| x.id == cand) { break cand; }
                        n += 1;
                    };
                    make_port(key, id)
                }
            };
            p.port = key.to_string();
            used_ports.push((key.to_string(), p.clone()));
            new_ports.push(p.clone());
            let _ = &mut p;
            new_ports.last().map(|p| p.id.clone()).unwrap_or_default()
        };
        let port_cfg_port = key.to_string();

        // ---- match an existing device: same unit id AND same gas ----
        let scanned_gas = item.gas.trim();
        let scanned_unit = item.unit.trim().to_uppercase();
        let mut matched: Option<DeviceConfig> = old_devices.iter().find(|d| {
            d.unit_id.to_uppercase() == item.unit_id.to_uppercase() && same_gas(&d.gas, scanned_gas)
                && (d.port_id.is_empty() || d.port_id == port_id)
        }).cloned();
        if matched.is_none() {
            matched = old_devices.iter().find(|d| {
                d.unit_id.to_uppercase() == item.unit_id.to_uppercase() && same_gas(&d.gas, scanned_gas)
                    && !new_devices.iter().any(|x| x.id == d.id)
            }).cloned();
        }
        let mut device: DeviceConfig = if let Some(mut m) = matched {
            let old_unit = m.unit.trim().to_uppercase();
            m.port_id = port_id.clone();
            if !item.gas.is_empty() { m.gas = item.gas.clone(); }
            if m.role.trim().to_lowercase() == "unknown" { m.role = infer_role(&m.gas).to_string(); }
            m.decimals = item.decimals;
            if !scanned_unit.is_empty() && scanned_unit != old_unit {
                // a unit change means a different instrument on this letter: drop the confirmed range
                m.unit = scanned_unit.clone();
                m.full_scale = 0.0;
                m.max_setpoint = 0.0;
                let gas = if m.gas.is_empty() { "Alicat".to_string() } else { m.gas.clone() };
                let port_label = if port_cfg_port.is_empty() { "demo" } else { port_cfg_port.as_str() };
                m.label = format!("{gas} {} · {port_label}", m.unit_id);
                m.notes = "扫描更新；单位已变化，必须先确认满量程/单位，未确认前禁止应用".into();
            }
            m.enabled = true;
            m
        } else {
            let base = format!("scan_{}", item.unit_id.to_lowercase());
            let mut device_id = base.clone();
            let mut suffix = 2;
            while new_devices.iter().any(|d| d.id == device_id) {
                device_id = format!("{base}_{suffix}");
                suffix += 1;
            }
            let scanned_scale = item.full_scale.unwrap_or(0.0);
            let port_label = if port_cfg_port.is_empty() { "demo" } else { port_cfg_port.as_str() };
            let gas_name = if scanned_gas.is_empty() { "Air".to_string() } else { scanned_gas.to_string() };
            let gas_label = if item.gas.is_empty() { "Alicat".to_string() } else { item.gas.clone() };
            DeviceConfig {
                id: device_id,
                label: format!("{gas_label} {} · {port_label}", item.unit_id),
                gas: gas_name,
                port_id: port_id.clone(),
                unit_id: item.unit_id.to_uppercase(),
                unit: if scanned_unit.is_empty() { "SCCM".to_string() } else { scanned_unit.clone() },
                role: infer_role(scanned_gas).to_string(),
                full_scale: scanned_scale,
                max_setpoint: scanned_scale,
                decimals: item.decimals,
                gas_check: true,
                notes: if scanned_scale > 0.0 { "扫描创建；读数来自设备 LS".into() } else { "扫描创建；必须先确认满量程/单位，未确认前禁止应用".into() },
                enabled: true,
                ..DeviceConfig::default()
            }
        };
        device.enabled = true;
        if !new_devices.contains(&device) { new_devices.push(device); }
    }

    // Anything already configured but left unticked is disabled, never deleted.
    let ticked_ids: BTreeSet<String> = new_devices.iter().map(|d| d.id.clone()).collect();
    for old_device in &old_devices {
        if !ticked_ids.contains(&old_device.id) {
            let mut od = old_device.clone();
            od.enabled = false;
            new_devices.push(od);
        }
    }
    if !demo { cfg.ui_scan_confirmed = true; }
    // Keep every old port, including those only now-disabled devices use.
    for port in &old_ports {
        if !new_ports.iter().any(|p| p.id == port.id) { new_ports.push(port.clone()); }
    }
    cfg.ports = new_ports;
    cfg.devices = new_devices;
    let keep_ids: BTreeSet<String> = cfg.devices.iter().map(|d| d.id.clone()).collect();
    cfg.excel.mappings.retain(|m| keep_ids.contains(&m.device_id));
    cfg.ui_card_order.retain(|id| keep_ids.contains(id));
    let selected = cfg.devices.iter().filter(|d| d.enabled).count();
    (cfg, selected)
}

/// Describe the live session without touching any serial transport (port of
/// main_window._scan_context): one DiscoveredDevice per enabled configured device, plus the
/// port names that must be skipped by a rescan because the live session holds them.
/// Empty when nothing is connected.
pub fn scan_context(cfg: &AppConfig, snapshots: &[crate::model::DeviceSnapshot], connected: bool) -> (Vec<DiscoveredDevice>, BTreeSet<String>) {
    let mut known: Vec<DiscoveredDevice> = Vec::new();
    let mut connected_ports: BTreeSet<String> = BTreeSet::new();
    if !connected { return (known, connected_ports); }
    for device in cfg.devices.iter().filter(|d| d.enabled) {
        let port = cfg.ports.iter().find(|p| p.id == device.port_id);
        let port_name = match port { Some(p) if !p.port.is_empty() => p.port.clone(), _ => "DEMO".to_string() };
        connected_ports.insert(port_name.clone());
        let snap = snapshots.iter().find(|s| s.device_id == device.id);
        let online = snap.map(|s| s.online).unwrap_or(false);
        let gas = match snap { Some(s) if !s.gas.is_empty() => s.gas.clone(), _ => device.gas.clone() };
        known.push(DiscoveredDevice {
            port: port_name,
            description: "当前连接 · 扫描期间保持连接".into(),
            unit_id: device.unit_id.clone(),
            gas,
            pressure: snap.and_then(|s| s.pressure),
            temperature: snap.and_then(|s| s.temperature),
            mass_flow: snap.and_then(|s| s.mass_flow),
            setpoint: snap.and_then(|s| s.setpoint),
            status: if online { Vec::new() } else { vec!["离线".to_string()] },
            firmware: snap.map(|s| s.firmware.clone()).unwrap_or_default(),
            control: snap.map(|s| s.control_variable.clone()).unwrap_or_default(),
            manufacturer: "Alicat Scientific (当前会话)".into(),
            decimals: device.decimals,
            raw: String::new(),
            selected: online,
            connected: online,
            ..DiscoveredDevice::default()
        });
    }
    (known, connected_ports)
}

/// Merge the devices known from the live session into a scan result (port of
/// DeviceScanDialog._merge_known): a matching row (port + unit id, case-insensitive) inherits
/// the live connection state (and is ticked while connected) plus any non-default readings;
/// known devices missing from the result are appended as-is.
pub fn merge_known(result: &mut crate::discovery::DiscoveryResult, known: &[DiscoveredDevice]) {
    let key = |d: &DiscoveredDevice| (d.port.trim().to_uppercase(), d.unit_id.trim().to_uppercase());
    for k in known {
        let kkey = key(k);
        match result.devices.iter_mut().find(|d| key(d) == kkey) {
            None => { result.devices.push(k.clone()); }
            Some(current) => {
                current.connected = k.connected;
                if k.connected { current.selected = true; }
                if !k.gas.is_empty() { current.gas = k.gas.clone(); }
                if k.pressure.is_some() { current.pressure = k.pressure; }
                if k.temperature.is_some() { current.temperature = k.temperature; }
                if k.mass_flow.is_some() { current.mass_flow = k.mass_flow; }
                if k.setpoint.is_some() { current.setpoint = k.setpoint; }
                if !k.firmware.is_empty() { current.firmware = k.firmware.clone(); }
                if !k.control.is_empty() { current.control = k.control.clone(); }
                if !k.manufacturer.is_empty() { current.manufacturer = k.manufacturer.clone(); }
                if k.decimals != 4 { current.decimals = k.decimals; }
                if !k.raw.is_empty() && current.raw.is_empty() { current.raw = k.raw.clone(); }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn discovered(port: &str, unit: &str, gas: &str, unit_name: &str, decimals: i64) -> DiscoveredDevice {
        DiscoveredDevice { port: port.into(), unit_id: unit.into(), gas: gas.into(), unit: unit_name.into(), decimals, selected: true, ..DiscoveredDevice::default() }
    }

    fn base_cfg() -> AppConfig {
        let mut cfg = AppConfig::default();
        cfg.ports = vec![PortConfig { id: "port1".into(), port: "COM3".into(), ..PortConfig::default() }];
        cfg.devices = vec![DeviceConfig { id: "ch4_main".into(), label: "CH4 主流量".into(), gas: "CH4".into(), port_id: "port1".into(), unit_id: "A".into(), unit: "SCCM".into(), role: "fuel".into(), full_scale: 500.0, max_setpoint: 500.0, pipe_diameter_mm: 4.0, decimals: 3, notes: "原有备注".into(), ..DeviceConfig::default() }];
        cfg
    }

    #[test]
    fn infer_role_maps_gases_like_the_reference() {
        assert_eq!(infer_role("CH4"), "fuel");
        assert_eq!(infer_role("ch4"), "fuel");
        assert_eq!(infer_role(" H2 "), "fuel");
        assert_eq!(infer_role("N2"), "diluent");
        assert_eq!(infer_role("CO2"), "diluent");
        assert_eq!(infer_role("Ar"), "diluent");
        assert_eq!(infer_role("He"), "diluent");
        assert_eq!(infer_role("Air"), "coflow");
        assert_eq!(infer_role("O2"), "coflow");
        // substring / prefix fallback in table order
        assert_eq!(infer_role("CH4-90"), "fuel");
        assert_eq!(infer_role("ARGON"), "diluent");
        assert_eq!(infer_role("COMPRESSED-AIR"), "fuel", "CO is found before AIR in the table order, like the Python dict");
        assert_eq!(infer_role("UNKNOWNIUM"), "unknown");
        assert_eq!(infer_role(""), "unknown");
        assert_eq!(infer_role("   "), "unknown");
    }

    #[test]
    fn same_instrument_is_updated_in_place_and_wire_signature_is_unchanged() {
        let old = base_cfg();
        let before = connection_signature(&old);
        let (cfg, selected) = apply_discovered(&old, &[discovered("COM3", "A", "CH4", "SCCM", 3)], false);
        assert_eq!(selected, 1);
        assert_eq!(cfg.devices.len(), 1);
        let d = &cfg.devices[0];
        assert_eq!(d.id, "ch4_main", "existing device reused");
        assert_eq!(d.label, "CH4 主流量", "label kept");
        assert_eq!(d.full_scale, 500.0, "confirmed range kept");
        assert_eq!(d.role, "fuel");
        assert_eq!(d.notes, "原有备注");
        assert!(d.enabled);
        assert_eq!(cfg.ports.len(), 1);
        assert_eq!(cfg.ports[0].id, "port1");
        assert_eq!(connection_signature(&cfg), before, "nothing on the wire changed");
        assert!(cfg.ui_scan_confirmed, "a real scan confirms the identity");
    }

    #[test]
    fn different_gas_on_the_same_letter_never_donates_the_old_identity() {
        let old = base_cfg();
        let mut item = discovered("COM3", "A", "He", "SLPM", 2);
        item.full_scale = None;
        let (cfg, selected) = apply_discovered(&old, &[item], false);
        assert_eq!(selected, 1);
        assert_eq!(cfg.devices.len(), 2);
        let new_dev = cfg.devices.iter().find(|d| d.id == "scan_a").expect("new device scan_a");
        assert_eq!(new_dev.gas, "He");
        assert_eq!(new_dev.unit, "SLPM");
        assert_eq!(new_dev.role, "diluent");
        assert_eq!(new_dev.label, "He A · COM3");
        assert_eq!(new_dev.full_scale, 0.0, "a scanned device arrives without a confirmed range");
        assert_eq!(new_dev.max_setpoint, 0.0);
        assert_eq!(new_dev.decimals, 2);
        assert!(new_dev.gas_check);
        assert_eq!(new_dev.notes, "扫描创建；必须先确认满量程/单位，未确认前禁止应用");
        assert!(new_dev.enabled);
        // the old CH4 device is disabled but kept (label, range, mappings stay)
        let old_dev = cfg.devices.iter().find(|d| d.id == "ch4_main").unwrap();
        assert!(!old_dev.enabled);
        assert_eq!(old_dev.full_scale, 500.0);
        assert_eq!(old_dev.label, "CH4 主流量");
        // the port group was reused (same port name COM3)
        assert_eq!(cfg.ports.len(), 1);
        assert_eq!(cfg.ports[0].id, "port1");
        assert_eq!(new_dev.port_id, "port1");
    }

    #[test]
    fn unit_change_resets_range_and_requires_confirmation() {
        let old = base_cfg();
        let (cfg, _) = apply_discovered(&old, &[discovered("COM3", "A", "CH4", "SLPM", 3)], false);
        let d = cfg.devices.iter().find(|d| d.enabled).unwrap();
        assert_eq!(d.id, "ch4_main");
        assert_eq!(d.unit, "SLPM");
        assert_eq!(d.full_scale, 0.0);
        assert_eq!(d.max_setpoint, 0.0);
        assert_eq!(d.label, "CH4 A · COM3");
        assert_eq!(d.notes, "扫描更新；单位已变化，必须先确认满量程/单位，未确认前禁止应用");
    }

    #[test]
    fn new_port_and_device_ids_are_unique_and_mappings_pruned() {
        let mut old = base_cfg();
        old.excel.mappings = vec![
            crate::model::MappingConfig { device_id: "ch4_main".into(), column: "D".into(), ..Default::default() },
            crate::model::MappingConfig { device_id: "ghost".into(), column: "E".into(), ..Default::default() },
        ];
        old.ui_card_order = vec!["ghost".into(), "ch4_main".into()];
        old.ports.push(PortConfig { id: "port2".into(), port: "".into(), ..PortConfig::default() });
        // two devices on a brand-new port COM7 plus one on a port with an empty-name placeholder
        let mut a = discovered("COM7", "B", "N2", "SCCM", 2); a.full_scale = Some(200.0);
        let b = discovered("COM7", "C", "Air", "SLPM", 2);
        let c = discovered("COM5", "D", "O2", "SCCM", 1);
        let (cfg, selected) = apply_discovered(&old, &[a.clone(), b.clone(), c.clone()], false);
        // three scanned meters on two new ports; the old CH4 meter was not ticked -> disabled
        assert_eq!(selected, 3);
        let scan_b = cfg.devices.iter().find(|d| d.id == "scan_b").expect("scan_b");
        assert_eq!(scan_b.full_scale, 200.0, "range from LS when the scan carries one");
        assert_eq!(scan_b.max_setpoint, 200.0);
        assert_eq!(scan_b.notes, "扫描创建；读数来自设备 LS");
        assert_eq!(scan_b.role, "diluent");
        assert_eq!(cfg.devices.iter().filter(|d| d.enabled).count(), 3);
        // ports: COM7 gets a new group (port3: port1=COM3, port2=empty placeholder for COM5? see below)
        let p_com7: Vec<_> = cfg.ports.iter().filter(|p| p.port == "COM7").collect();
        assert_eq!(p_com7.len(), 1, "one port group per port name");
        let com7 = p_com7[0];
        assert_eq!(com7.baud, 19200);
        assert_eq!(com7.timeout_ms, 450);
        assert_eq!(com7.retries, 2);
        // devices on the same COM7 share the group
        assert_eq!(scan_b.port_id, com7.id);
        assert_eq!(cfg.devices.iter().find(|d| d.id == "scan_c").unwrap().port_id, com7.id);
        let scan_c = cfg.devices.iter().find(|d| d.id == "scan_c").unwrap();
        assert_eq!(scan_c.unit, "SLPM");
        assert_eq!(scan_c.label, "Air C · COM7");
        // the first new port name (COM7) reuses the empty-name placeholder port2; COM5 then
        // gets a fresh group with a free id (port3) - it never collides with port1/port2
        assert_eq!(com7.id, "port2");
        let scan_d = cfg.devices.iter().find(|d| d.id == "scan_d").unwrap();
        assert_eq!(scan_d.port_id, "port3");
        assert_eq!(cfg.ports.iter().find(|p| p.id == "port3").unwrap().port, "COM5");
        let ids: Vec<&str> = cfg.ports.iter().map(|p| p.id.as_str()).collect();
        let mut sorted = ids.clone(); sorted.sort(); sorted.dedup();
        assert_eq!(sorted.len(), ids.len(), "port ids unique: {ids:?}");
        // old port groups kept, including ones used only by disabled devices
        assert!(cfg.ports.iter().any(|p| p.id == "port1" && p.port == "COM3"));
        // mappings / card order pruned to kept device ids (old device kept but disabled is still kept)
        assert!(cfg.excel.mappings.iter().all(|m| m.device_id != "ghost"));
        assert!(cfg.excel.mappings.iter().any(|m| m.device_id == "ch4_main"));
        assert_eq!(cfg.ui_card_order, vec!["ch4_main".to_string()]);
    }

    #[test]
    fn same_letter_device_on_another_port_is_still_reused_by_identity() {
        let old = base_cfg();
        // the CH4|A meter now answers on COM9: no port_id match (COM9 is a new port) but the
        // second-pass lookup by unit id + gas reuses it and moves it to the new port group.
        let (cfg, selected) = apply_discovered(&old, &[discovered("COM9", "A", "CH4", "SCCM", 3)], false);
        assert_eq!(selected, 1);
        assert_eq!(cfg.devices.len(), 1);
        let d = &cfg.devices[0];
        assert_eq!(d.id, "ch4_main");
        let port9 = cfg.ports.iter().find(|p| p.port == "COM9").expect("COM9 port group created");
        assert_eq!(d.port_id, port9.id);
        assert_eq!(cfg.ports.iter().find(|p| p.id == "port1").unwrap().port, "COM3", "old port kept");
    }

    #[test]
    fn demo_scan_does_not_confirm_identity_or_touch_other_settings() {
        let mut old = base_cfg();
        old.ports = vec![PortConfig { id: "port1".into(), port: "".into(), ..PortConfig::default() }];
        old.ui_scan_confirmed = false;
        let mut item = discovered("DEMO", "A", "CH4", "SCCM", 3);
        item.decimals = 3;
        let (cfg, selected) = apply_discovered(&old, &[item], true);
        assert_eq!(selected, 1);
        assert!(!cfg.ui_scan_confirmed, "demo scans never confirm the real wiring");
        let d = cfg.devices.iter().find(|d| d.enabled).unwrap();
        assert_eq!(d.port_id, "port1", "DEMO reuses the empty-name placeholder");
        assert_eq!(d.gas, "CH4");
        assert_eq!(cfg.ports[0].port, "");
    }

    #[test]
    fn unknown_role_is_filled_from_the_gas_but_a_manual_role_is_kept() {
        let mut old = base_cfg();
        old.devices[0].role = "unknown".into();
        let (cfg, _) = apply_discovered(&old, &[discovered("COM3", "A", "CH4", "SCCM", 3)], false);
        assert_eq!(cfg.devices[0].role, "fuel");
        let mut old2 = base_cfg();
        old2.devices[0].role = "coflow".into();
        let (cfg2, _) = apply_discovered(&old2, &[discovered("COM3", "A", "CH4", "SCCM", 3)], false);
        assert_eq!(cfg2.devices[0].role, "coflow", "a manual role is never overridden");
    }

    #[test]
    fn scan_context_describes_the_live_session_without_touching_transports() {
        use crate::model::{AppConfig, DeviceConfig, DeviceSnapshot, PortConfig};
        let mut cfg = AppConfig::default();
        cfg.ports = vec![
            PortConfig { id: "port1".into(), port: "COM3".into(), ..PortConfig::default() },
            PortConfig { id: "port2".into(), port: "".into(), ..PortConfig::default() },
        ];
        cfg.devices = vec![
            DeviceConfig { id: "a".into(), gas: "CH4".into(), port_id: "port1".into(), unit_id: "A".into(), decimals: 3, ..DeviceConfig::default() },
            DeviceConfig { id: "b".into(), gas: "N2".into(), port_id: "port2".into(), unit_id: "B".into(), decimals: 4, ..DeviceConfig::default() },
            DeviceConfig { id: "c".into(), gas: "O2".into(), port_id: "port1".into(), unit_id: "C".into(), enabled: false, ..DeviceConfig::default() },
        ];
        let snaps = vec![
            DeviceSnapshot { device_id: "a".into(), online: true, gas: "CH4".into(), pressure: Some(101.3), temperature: Some(24.0), mass_flow: Some(50.5), setpoint: Some(49.9), firmware: "10v05".into(), control_variable: "mass_flow".into(), ..DeviceSnapshot::default() },
            DeviceSnapshot { device_id: "b".into(), online: false, ..DeviceSnapshot::default() },
        ];
        // nothing connected -> nothing known
        let (known, ports) = scan_context(&cfg, &snaps, false);
        assert!(known.is_empty() && ports.is_empty());
        let (known, ports) = scan_context(&cfg, &snaps, true);
        assert_eq!(known.len(), 2, "only enabled devices appear");
        assert_eq!(ports.into_iter().collect::<Vec<_>>(), vec!["COM3".to_string(), "DEMO".to_string()]);
        let a = &known[0];
        assert_eq!(a.port, "COM3"); assert_eq!(a.unit_id, "A"); assert_eq!(a.gas, "CH4");
        assert_eq!(a.description, "当前连接 · 扫描期间保持连接");
        assert_eq!((a.pressure, a.temperature, a.mass_flow, a.setpoint), (Some(101.3), Some(24.0), Some(50.5), Some(49.9)));
        assert!(a.status.is_empty()); assert_eq!(a.firmware, "10v05"); assert_eq!(a.control, "mass_flow");
        assert_eq!(a.manufacturer, "Alicat Scientific (当前会话)"); assert_eq!(a.decimals, 3);
        assert!(a.raw.is_empty()); assert!(a.selected && a.connected);
        let b = &known[1];
        assert_eq!(b.port, "DEMO", "an empty port name is the demo port");
        assert_eq!(b.gas, "N2", "falls back to the configured gas");
        assert_eq!(b.status, vec!["离线".to_string()]);
        assert_eq!(b.firmware, ""); assert_eq!(b.decimals, 4);
        assert!(!b.selected && !b.connected);
    }

    #[test]
    fn merge_known_marks_connected_rows_and_appends_missing_ones() {
        use crate::discovery::DiscoveryResult;
        let mut result = DiscoveryResult {
            devices: vec![
                DiscoveredDevice { port: " com3 ".into(), unit_id: "a".into(), gas: "".into(), pressure: Some(1.0), temperature: None, mass_flow: Some(0.0), setpoint: Some(0.0), firmware: "old".into(), control: "".into(), manufacturer: "scan-manufacturer".into(), decimals: 4, raw: "A row".into(), selected: false, connected: false, ..DiscoveredDevice::default() },
            ],
            ports: vec![], issues: vec![],
        };
        let known = vec![
            DiscoveredDevice { port: "COM3".into(), unit_id: "A".into(), gas: "CH4".into(), pressure: Some(101.3), temperature: Some(24.0), mass_flow: Some(50.5), setpoint: Some(49.9), firmware: "10v05".into(), control: "mass_flow".into(), manufacturer: "Alicat Scientific (当前会话)".into(), decimals: 2, raw: "".into(), selected: false, connected: true, ..DiscoveredDevice::default() },
            DiscoveredDevice { port: "COM9".into(), unit_id: "Z".into(), gas: "He".into(), status: vec!["离线".into()], selected: false, connected: false, ..DiscoveredDevice::default() },
        ];
        merge_known(&mut result, &known);
        assert_eq!(result.devices.len(), 2, "missing known device appended");
        let a = &result.devices[0];
        assert!(a.connected, "live connection state wins"); assert!(a.selected, "a connected meter is ticked");
        assert_eq!(a.gas, "CH4", "empty scanned gas takes the live gas");
        assert_eq!((a.pressure, a.temperature, a.mass_flow, a.setpoint), (Some(101.3), Some(24.0), Some(50.5), Some(49.9)));
        assert_eq!(a.firmware, "10v05"); assert_eq!(a.control, "mass_flow");
        assert_eq!(a.manufacturer, "Alicat Scientific (当前会话)");
        assert_eq!(a.decimals, 2, "non-default decimals from the live session");
        assert_eq!(a.raw, "A row", "existing raw answer is kept");
        assert_eq!(a.port, " com3 ", "row identity untouched");
        let z = &result.devices[1];
        assert_eq!(z.unit_id, "Z"); assert!(!z.connected && !z.selected);
        // default values on the known side never overwrite: decimals 4 and empty strings are skipped
        let mut r2 = DiscoveryResult { devices: vec![DiscoveredDevice { port: "COM3".into(), unit_id: "A".into(), gas: "CH4".into(), manufacturer: "keep".into(), decimals: 3, raw: "keep raw".into(), ..DiscoveredDevice::default() }], ..DiscoveryResult::default() };
        let k2 = vec![DiscoveredDevice { port: "COM3".into(), unit_id: "A".into(), gas: "".into(), decimals: 4, raw: "x".into(), connected: false, ..DiscoveredDevice::default() }];
        merge_known(&mut r2, &k2);
        assert_eq!(r2.devices[0].decimals, 3); assert_eq!(r2.devices[0].raw, "keep raw"); assert_eq!(r2.devices[0].manufacturer, "keep"); assert_eq!(r2.devices[0].gas, "CH4"); assert!(!r2.devices[0].connected);
    }
}
