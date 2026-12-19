//! Discovery, units, physics, gases and write-guard tests (ported from Python).

use alicat_core::bus::AlicatBus;
use alicat_core::config::default_config;
use alicat_core::discovery::{parse_ls_tail, scan_ports};
use alicat_core::error::CoreError;
use alicat_core::gases;
use alicat_core::model::*;
use alicat_core::physics::*;
use alicat_core::units::*;

#[test]
fn demo_scan_reports_four_meters_and_air() {
    let cfg = default_config();
    let result = scan_ports(&cfg, true);
    assert_eq!(result.devices.len(), 4);
    assert!(result.devices.iter().any(|d| d.gas == "Air"));
    assert!(result.devices.iter().all(|d| "ABCD".contains(&d.unit_id)));
    assert!(result.devices.iter().all(|d| d.port == "DEMO"));
    assert!(result.devices.iter().all(|d| d.selected));
    assert_eq!(result.ports[0].device, "DEMO");
    assert!(result.issues.is_empty());
}

#[test]
fn demo_scan_marks_only_configured_enabled_devices() {
    let mut cfg = default_config();
    cfg.devices[0].enabled = false;
    let result = scan_ports(&cfg, true);
    assert_eq!(result.devices.len(), 3);
    assert!(!result.devices.iter().any(|d| d.unit_id == "A"));
}

#[test]
fn ls_tail_is_a_format_code_not_a_range() {
    assert_eq!(parse_ls_tail("B +000.00 +000.00 12 SCCM"), (Some(12.0), "SCCM".to_string()));
    assert_ne!(parse_ls_tail("B +000.00 +000.00 12 SCCM").0, Some(500.0));
    assert_eq!(parse_ls_tail("F +000.00 +000.00 0 SCCM"), (Some(0.0), "SCCM".to_string()));
    assert_eq!(parse_ls_tail(""), (None, String::new()));
    assert_eq!(parse_ls_tail("A +1"), (None, String::new()));
    let d = alicat_core::discovery::DiscoveredDevice { port: "COM4".into(), unit_id: "B".into(), ..Default::default() };
    assert!(d.full_scale.is_none());
}

#[test]
fn candidate_bauds_lead_with_the_configured_baud() {
    let mut cfg = default_config();
    assert_eq!(alicat_core::discovery::candidate_bauds(&cfg, "COM3"), vec![19200, 9600, 38400, 57600, 115200]);
    cfg.ports[0].port = "COM3".into();
    cfg.ports[0].baud = 57600;
    assert_eq!(alicat_core::discovery::candidate_bauds(&cfg, "com3"), vec![57600, 19200, 9600, 38400, 115200]);
}

#[test]
fn flow_units_and_conversions() {
    assert!(FLOW_UNITS.contains(&"SLPM"));
    assert!(FLOW_UNITS.contains(&"SCCM"));
    assert_eq!(conversion_factor("SLPM", "SCCM"), Some(1000.0));
    assert!((conversion_factor("SCCM", "SLPM").unwrap() - 0.001).abs() < 1e-12);
    assert_eq!(conversion_factor("LPM", "LPM"), Some(1.0));
    assert_eq!(conversion_factor("PSIA", "SCCM"), None);
    assert_eq!(conversion_factor("", "SCCM"), None);
    assert_eq!(normalize_unit(" slpm "), "SLPM");
    assert!(same_unit("sccm", " SCCM "));
    assert!(!same_unit("SCCM", "SLPM"));
    assert_eq!(parse_declared_unit("CH4 流量 (SLPM)"), "SLPM");
    assert_eq!(parse_declared_unit("质量流量 sccm"), "SCCM");
    assert_eq!(parse_declared_unit("流量"), "");
    assert_eq!(convert_flow(Some(500.0), "SCCM", "SLPM"), Some(0.5));
    assert_eq!(convert_flow(Some(1.0), "SLPM", "SCCM"), Some(1000.0));
    assert_eq!(convert_flow(Some(1.0), "SCCM", "PSIA"), None);
    assert_eq!(convert_flow(None, "SCCM", "SLPM"), None);
}

#[test]
fn fps_codes_match_the_table() {
    assert_eq!(fps_target("a").ok(), None);
    assert_eq!(fps_target("SLPM"), Ok((FPS_GROUP_MASS_FLOW, 7)));
    assert_eq!(fps_target("SCCM"), Ok((FPS_GROUP_MASS_FLOW, 12)));
    assert_eq!(fps_target("KPA"), Ok((FPS_GROUP_PRESSURE, 4)));
    assert!(fps_target("BANANAS").is_err());
}

#[test]
fn pressure_units_and_formats() {
    assert_eq!(normalize_pressure_unit(""), "PSIA");
    assert_eq!(normalize_pressure_unit("whatever"), "PSIA");
    for alias in ["kPa", "kpa", "KPA", "kpaa"] { assert_eq!(normalize_pressure_unit(alias), "kPa"); }
    let v = convert_pressure(Some(14.6959), "kPa").unwrap();
    assert!((v - 101.325).abs() < 0.01);
    assert!((convert_pressure(Some(1.0), "kPa").unwrap() - PSI_TO_KPA).abs() < 1e-6);
    assert_eq!(convert_pressure(Some(14.81), "PSIA"), Some(14.81));
    assert_eq!(format_pressure(Some(14.81), "PSIA"), "14.81 PSIA");
    assert_eq!(format_pressure(Some(14.81), "kPa"), "102.1 kPa");
    assert_eq!(format_pressure(None, "kPa"), "—");
    assert_eq!(format_pressure(None, "PSIA"), "—");
    assert_eq!(format_gauge(Some(15.0), Some(14.7)), "+2.1 kPa");
    assert_eq!(format_gauge(Some(14.7), Some(14.7)), "0.0 kPa");
    assert_eq!(format_gauge(None, Some(14.7)), "—");
    assert_eq!(split_gauge(Some(15.0), Some(14.7)), ("+".into(), "2.1 kPa".into()));
    assert_eq!(split_gauge(Some(14.7), Some(14.7)), (String::new(), "0.0 kPa".into()));
}

#[test]
fn velocity_accepts_every_known_unit() {
    let missing: Vec<&str> = FLOW_TO_SCCM.iter().map(|(u, _)| *u).filter(|u| velocity_mps(Some(1.0), u, 10.0).is_none()).collect();
    assert!(missing.is_empty(), "velocity missing for {missing:?}");
    let v1 = velocity_mps(Some(1.0), "SCCM", 10.0).unwrap();
    let v2 = velocity_mps(Some(1.0), "NCCM", 10.0).unwrap();
    assert!((v1 - v2).abs() < 1e-12);
    let slpm = velocity_mps(Some(1.0), "SLPM", 10.0).unwrap();
    let sccm = velocity_mps(Some(1000.0), "SCCM", 10.0).unwrap();
    assert!((slpm - sccm).abs() < 1e-12);
    assert!(velocity_mps(Some(1.0), "SCMH", 10.0).unwrap() > velocity_mps(Some(1.0), "SLPM", 10.0).unwrap());
    assert_eq!(velocity_mps(Some(1.0), "XYZ", 10.0), None);
    assert_eq!(velocity_mps(Some(1.0), "SLPM", 0.0), None);
    assert_eq!(velocity_mps(None, "SLPM", 10.0), None);
}

#[test]
fn physics_rules() {
    let rho = actual_density("Air", Some(14.7), Some(20.0)).unwrap();
    assert!(rho > 1.15 && rho < 1.25, "rho={rho}");
    let r0 = standard_ratio(Some(14.6959), Some(0.0), None).unwrap();
    assert!((r0 - 1.0).abs() < 0.01);
    assert!(standard_ratio_25c(Some(14.6959), Some(0.0)).unwrap() > r0);
    assert_eq!(standard_ratio(None, Some(20.0), None), None);
    assert_eq!(is_flowing(Some(0.0), 500.0), false);
    assert_eq!(is_flowing(Some(2.0), 500.0), false);
    assert_eq!(is_flowing(Some(3.0), 500.0), true);
    assert_eq!(is_flowing(None, 500.0), false);
    assert_eq!(workpoint_pct(Some(250.0), 500.0), Some(50.0));
    assert_eq!(workpoint_pct(None, 500.0), None);
    assert_eq!(noise_pct(&[Some(0.0); 5], 500.0), Some(0.0));
    assert_eq!(noise_pct(&[Some(1.0); 4], 500.0), None);
    assert_eq!(flow_regime(Some(1000.0)), "层流");
    assert_eq!(flow_regime(Some(3000.0)), "过渡");
    assert_eq!(flow_regime(Some(5000.0)), "湍流");
    assert_eq!(flow_unit_pair("SCCM", "CCM"), "CCM/SCCM");
    assert_eq!(measured_ratio(Some(1.02), Some(1.0)), Some(1.02));
    assert_eq!(measured_ratio(Some(0.0), Some(1.0)), None);
    assert!((standard_gap(Some(1.1), Some(1.0)).unwrap() - 0.1).abs() < 1e-9);
    let derived_ratio = standard_ratio(Some(14.7), Some(20.0), None).unwrap();
    let (hint, mismatch) = physics_hint("Air", Some(100.0), Some(100.0 * derived_ratio), Some(14.7), Some(20.0), 4.0, 500.0, Some(1.23), "");
    assert!(!hint.is_empty());
    assert!(hint.contains("标况"));
    assert!(!mismatch);
    let (empty, _) = physics_hint("Air", Some(0.0), Some(0.0), Some(14.7), Some(20.0), 4.0, 500.0, None, "");
    assert!(empty.is_empty());
}

#[test]
fn gas_catalogue_has_127_entries() {
    let names = gases::gas_names();
    let source = gases::gas_catalogue_source();
    if source.contains("内置") { assert_eq!(names.len(), 127); } else { assert!(names.len() >= 100); }
    assert!(names.iter().any(|n| n == "Air"));
    assert!(names.iter().any(|n| n == "CH4"));
    assert_eq!(gases::gas_id("CH4"), Some(2));
    assert_eq!(gases::gas_id("air"), Some(0));
    assert_eq!(gases::gas_id("not-a-gas"), None);
    assert!(source.contains("气体表"));
}

#[test]
fn write_guard_and_unit_write_refusal() {
    let cfg = default_config();
    let mut bus = AlicatBus::new(cfg.clone(), None, false);
    let mut device = cfg.devices[0].clone();
    bus.guard_setpoint(&device, 25.0).unwrap();
    bus.guard_setpoint(&device, 500.0).unwrap();
    let err = bus.guard_setpoint(&device, 500.01).unwrap_err();
    assert!(err.to_string().contains("超出"), "{err}");
    assert!(bus.guard_setpoint(&device, -1.0).is_err());
    let mut unknown = device.clone();
    unknown.full_scale = 0.0; unknown.max_setpoint = 0.0;
    assert!(bus.guard_setpoint(&unknown, 1.0).is_err());
    let mut capped = device.clone();
    capped.max_setpoint = 200.0;
    assert!(bus.guard_setpoint(&capped, 300.0).is_err());
    assert!(bus.guard_setpoint(&capped, 200.0).is_ok());
    let mut ro = AlicatBus::new(cfg.clone(), None, true);
    let err = ro.set_units(&device, "SLPM").unwrap_err();
    assert!(err.to_string().contains("设备不支持写单位"));
    let err = ro.set_setpoint(&device, 1.0).unwrap_err();
    assert!(matches!(err, CoreError::ReadOnlyViolation(_)));
    assert!(ro.tare_device(&device).is_err());
    assert!(ro.start_stream(&device).is_err());
    // No transports yet but write latch disabled: still refuses without opening anything.
    device.setpoint_mode = "counts".into();
    assert!(matches!(bus.set_setpoint(&device, 1.0), Err(CoreError::Transport(_))));
}
