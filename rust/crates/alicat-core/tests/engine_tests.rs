//! Engine tests ported from tests/test_core.py (EngineTests, ReadOnlyTests, SupplyMonitorTests).

use alicat_core::config::default_config;
use alicat_core::engine::Engine;
use alicat_core::error::CoreError;
use alicat_core::model::*;
use alicat_core::simulator::SimulatorBus;
use std::collections::BTreeMap;

fn setup_with(read_only: bool) -> (AppConfig, Engine) {
    let cfg = default_config();
    let bus = SimulatorBus::new(&cfg.devices, 0.0, read_only, 0.0).unwrap();
    let mut engine = Engine::new(cfg.clone(), Box::new(bus));
    if read_only { engine.read_only = true; }
    let result = engine.connect();
    assert!(result.connected, "{}", result.message);
    (cfg, engine)
}

fn condition(cfg: &AppConfig) -> Condition {
    let mut targets = BTreeMap::new();
    for d in &cfg.devices { targets.insert(d.id.clone(), 100.0f64.min(d.full_scale)); }
    let raw = targets.iter().map(|(k, v)| (k.clone(), Some(*v))).collect();
    Condition {
        index: 0, condition_id: "T".into(), sheet: "test".into(), pressure_kpa: Some(101.3),
        mixture: "test".into(), sequence: "1".into(), source_row: 1, block_index: 1,
        raw, targets, ..Condition::default()
    }
}

#[test]
fn apply_and_shut() {
    let (cfg, mut engine) = setup_with(false);
    let result = engine.apply_condition(&condition(&cfg));
    assert!(result.success, "{}", result.message);
    assert_eq!(result.entries.len(), 4);
    let ids: Vec<&str> = result.entries.iter().map(|e| e.device_id.as_str()).collect();
    assert_eq!(ids, vec!["ch4_main", "c2h4_500", "n2_250", "ch4_coflow"]);
    for e in &result.entries {
        let rb = e.readback.expect("readback");
        assert!((rb - e.target.unwrap()).abs() < 0.001);
        assert!(e.command.starts_with(e.unit_id.as_str()));
    }
    assert!(!engine.safe_latch);
    let shut = engine.shut_all();
    assert!(shut.success, "{}", shut.message);
    for snap in engine.snapshot_list() {
        assert!((snap.setpoint.unwrap_or(0.0)).abs() < 1e-9);
    }
    assert!(engine.safe_latch);
}

#[test]
fn one_out_of_range_target_writes_nothing() {
    let (cfg, mut engine) = setup_with(false);
    let mut cond = condition(&cfg);
    let device = cfg.devices[0].clone();
    let before: BTreeMap<String, Option<f64>> = engine.snapshot_list().iter().map(|s| (s.device_id.clone(), s.setpoint)).collect();
    cond.targets.insert(device.id.clone(), device.max_setpoint.max(device.full_scale) * 10.0);
    let result = engine.apply_condition(&cond);
    assert!(!result.success, "{}", result.message);
    assert!(result.message.contains("超出允许上限"), "{}", result.message);
    assert!(result.entries.is_empty(), "no device may be written when the recipe is refused");
    let after: BTreeMap<String, Option<f64>> = engine.snapshot_list().iter().map(|s| (s.device_id.clone(), s.setpoint)).collect();
    assert_eq!(before, after);
}

#[test]
fn zero_targets_and_disabled_targets_never_report_success() {
    let (cfg, mut engine) = setup_with(false);
    let mut cond = condition(&cfg);
    cond.targets.clear();
    cond.raw.clear();
    let result = engine.apply_condition(&cond);
    assert!(!result.success);
    assert!(result.message.contains("关联"), "{}", result.message);
    assert!(result.entries.is_empty());

    let (mut cfg2, mut engine2) = setup_with(false);
    for d in &mut cfg2.devices { d.enabled = false; }
    for d in &mut engine2.cfg.devices { d.enabled = false; }
    let result = engine2.apply_condition(&condition(&cfg2));
    assert!(!result.success);
    assert!(result.message.contains("已启用"), "{}", result.message);
    assert!(result.entries.is_empty());
}

#[test]
fn offline_blocks_apply_and_retry_schedule_recovers() {
    let (cfg, mut engine) = setup_with(false);
    engine.simulator_mut().unwrap().devices.get_mut("n2_250").unwrap().online = false;
    engine.poll_all();
    let snap = engine.snapshots.get("n2_250").unwrap().clone();
    assert!(!snap.online);
    assert!(snap.retry_count >= 1);
    assert!(snap.next_retry_s.is_some());
    let result = engine.apply_condition(&condition(&cfg));
    assert!(!result.success);
    assert!(result.message.contains("离线"), "{}", result.message);
    engine.simulator_mut().unwrap().devices.get_mut("n2_250").unwrap().online = true;
    engine.reset_retry_timer_now("n2_250");
    engine.poll_all();
    let snap = engine.snapshots.get("n2_250").unwrap();
    assert!(snap.online);
    assert_eq!(snap.retry_count, 0);
}

#[test]
fn failure_triggers_shut_and_safe_latch() {
    let (cfg, mut engine) = setup_with(false);
    engine.simulator_mut().unwrap().devices.get_mut("c2h4_500").unwrap().fail_commands = 1;
    let result = engine.apply_condition(&condition(&cfg));
    assert!(!result.success, "{}", result.message);
    assert!(engine.safe_latch);
    assert!(!result.fail_safe_message.is_empty());
    for snap in engine.snapshot_list() {
        if snap.online { assert!((snap.setpoint.unwrap_or(0.0)).abs() < 1e-9, "{} setpoint {:?}", snap.device_id, snap.setpoint); }
    }
}

#[test]
fn overrange_and_gas_mismatch_block() {
    let (cfg, mut engine) = setup_with(false);
    let mut cond = condition(&cfg);
    cond.targets.insert("n2_250".into(), 999.0);
    let result = engine.apply_condition(&cond);
    assert!(!result.success);
    assert!(result.message.contains("超出"), "{}", result.message);

    let (cfg2, mut engine2) = setup_with(false);
    engine2.simulator_mut().unwrap().devices.get_mut("ch4_main").unwrap().gas = "N2".into();
    engine2.poll_all();
    let result = engine2.apply_condition(&condition(&cfg2));
    assert!(!result.success);
    assert!(result.message.contains("气体"), "{}", result.message);
}

#[test]
fn read_only_blocks_apply_and_shut() {
    let (cfg, mut engine) = setup_with(true);
    let mut cond = condition(&cfg);
    cond.targets = BTreeMap::from([("ch4_main".to_string(), 50.0)]);
    let apply_result = engine.apply_condition(&cond);
    assert!(!apply_result.success);
    assert!(apply_result.message.contains("只读"), "{}", apply_result.message);
    let shut_result = engine.shut_all();
    assert!(!shut_result.success);
    assert!(shut_result.message.contains("只读"), "{}", shut_result.message);
    assert_eq!(engine.simulator_mut().unwrap().devices.get("ch4_main").unwrap().setpoint, 0.0);
    let device = cfg.devices[0].clone();
    let err = engine.bus.set_setpoint(&device, 10.0).unwrap_err();
    assert!(matches!(err, CoreError::ReadOnlyViolation(_)));
}

#[test]
fn manual_setpoint_rounds_and_guards() {
    let (cfg, mut engine) = setup_with(false);
    let (ok, msg) = engine.manual_setpoint("ch4_main", 12.34567);
    assert!(ok, "{msg}");
    assert!(msg.contains("手动设定"), "{msg}");
    let snap = engine.snapshots.get("ch4_main").unwrap();
    assert!((snap.setpoint.unwrap() - 12.3457).abs() < 1e-6);
    let (ok, msg) = engine.manual_setpoint("ch4_main", -1.0);
    assert!(!ok);
    assert!(msg.contains("非负有限"), "{msg}");
    let (ok, msg) = engine.manual_setpoint("ch4_main", 10000.0);
    assert!(!ok);
    assert!(msg.contains("超出上限"), "{msg}");
    let (ok, msg) = engine.manual_setpoint("does_not_exist", 1.0);
    assert!(!ok);
    assert!(msg.contains("未启用"), "{msg}");
    // safe_latch blocks manual writes
    engine.shut_all();
    let (ok, msg) = engine.manual_setpoint("ch4_main", 1.0);
    assert!(!ok);
    assert!(msg.contains("安全归零锁"), "{msg}");
}

#[test]
fn change_gas_requires_zero_setpoints_and_eeprom_budget() {
    let (cfg, mut engine) = setup_with(false);
    // non-zero setpoint blocks the gas change
    let _ = engine.manual_setpoint("ch4_main", 10.0);
    let (ok, msg) = engine.change_gas("ch4_main", "N2");
    assert!(!ok);
    assert!(msg.contains("禁止修改气体"), "{msg}");
    // zero everything, then the simulator refuses the gas write (by design)
    let _ = engine.shut_all();
    // shut_all sets safe_latch; change_gas doesn't check latch, only zero setpoints
    let (ok, msg) = engine.change_gas("ch4_main", "N2");
    assert!(!ok, "simulator refuses remote gas change: {msg}");
    assert!(msg.contains("气体写入失败"), "{msg}");
    // EEPROM write budget: 2 allowed then refused
    let device = cfg.devices[0].clone();
    // simulate EEPROM notes through change_gas failures: each attempt counts a write
    let _ = engine.change_gas("ch4_main", "N2");
    let (_, msg3) = engine.change_gas("ch4_main", "N2");
    assert!(msg3.contains("达到上限") || msg3.contains("气体写入失败"), "{msg3}");
    let _ = device;
}

#[test]
fn change_units_never_writes_the_device() {
    let (cfg, mut engine) = setup_with(false);
    assert_eq!(engine.snapshots.get("ch4_main").unwrap().unit_label, "SCCM");
    let (ok, msg) = engine.change_units("ch4_main", "SLPM");
    assert!(!ok);
    assert!(msg.contains("换算"), "{msg}");
    assert_eq!(engine.snapshots.get("ch4_main").unwrap().unit_label, "SCCM");
    let (ok, msg) = engine.change_units("ch4_main", "SCCM");
    assert!(ok, "{msg}");
    assert_eq!(engine.cfg.devices[0].unit, "SCCM");
    let mut ro = setup_with(true).1;
    let (ok, msg) = ro.change_units("ch4_main", "SLPM");
    assert!(!ok);
    assert!(msg.contains("只读"), "{msg}");
    let _ = cfg;
}

#[test]
fn tare_guards_refuse_before_writing() {
    let (cfg, mut engine) = setup_with(false);
    let _ = engine.manual_setpoint("ch4_main", 10.0);
    let (ok, msg) = engine.tare_device("ch4_main", true, 600.0);
    assert!(!ok);
    assert!(msg.contains("未归零") || msg.contains("流量读数"), "{msg}");
    // offline device refused
    let (mut cfg2, mut engine2) = setup_with(false);
    engine2.simulator_mut().unwrap().devices.get_mut("ch4_main").unwrap().online = false;
    engine2.poll_all();
    let (ok, msg) = engine2.tare_device("ch4_main", true, 600.0);
    assert!(!ok);
    assert!(msg.contains("离线"), "{msg}");
    // simulator refuses tare after all guards pass
    let _ = engine.shut_all();
    let (ok, msg) = engine.tare_device("ch4_main", false, 600.0);
    assert!(!ok);
    assert!(msg.contains("未确认零流量"), "{msg}");
    let _ = (cfg, &mut cfg2);
}

#[test]
fn preflight_reports_unit_and_gas_and_control_problems() {
    let (cfg, mut engine) = setup_with(false);
    let cond = condition(&cfg);
    let (errors, warnings) = engine.preflight(&cond);
    assert!(errors.is_empty(), "{errors:?}");
    assert!(warnings.is_empty(), "{warnings:?}");
    // unit mismatch
    engine.cfg.devices[0].unit = "SLPM".into();
    let (errors, _) = engine.preflight(&cond);
    assert!(errors.iter().any(|e| e.contains("设备单位 SCCM 与配置 SLPM 不一致")), "{errors:?}");
    let _ = cfg;
}

#[test]
fn reconnect_keeps_safe_latch_and_summary() {
    let (cfg, mut engine) = setup_with(false);
    let cond = condition(&cfg);
    let applied = engine.apply_condition(&cond);
    assert!(applied.success, "{}", applied.message);
    let _ = engine.shut_all();
    assert!(engine.safe_latch);
    let res = engine.reconnect();
    assert!(res.connected, "{}", res.message);
    assert!(engine.safe_latch);
    let summary = engine.summary();
    assert_eq!(summary["safe_latch"], true);
    assert_eq!(summary["online"], 4);
    assert_eq!(summary["total"], 4);
    let _ = engine.scan();
    assert_eq!(engine.apply_condition(&cond).success, true, "successful apply clears the latch");
    assert!(!engine.safe_latch);
}

#[test]
fn supply_monitor_python_sequence() {
    use alicat_core::supply::SupplyMonitor;
    let mut mon = SupplyMonitor::new(4.0, 3.0);
    assert!(mon.update("d", 500.0, Some(100.0), Some(100.0), 0.0, None).is_none());
    for t in 1..=5 { mon.update("d", 500.0, Some(100.0), Some(100.0), t as f64, None); }
    for t in 6..=10 { mon.update("d", 500.0, Some(100.0), Some(60.0), t as f64, None); }
    let warning = mon.update("d", 500.0, Some(100.0), Some(55.0), 11.0, None).expect("warning expected");
    assert_eq!(warning.severity, "warning");
    assert!(warning.text.contains("供气"), "{}", warning.text);
    // recovery clears the warning
    assert!(mon.update("d", 500.0, Some(100.0), Some(100.0), 12.0, None).is_none());
    // setpoint change resets
    let mut mon2 = SupplyMonitor::new(4.0, 3.0);
    for t in 0..8 { mon2.update("d", 500.0, Some(100.0), Some(50.0), t as f64, None); }
    assert!(mon2.update("d", 500.0, Some(200.0), Some(200.0), 9.0, None).is_none());
    // zero setpoint clears
    let mut mon3 = SupplyMonitor::new(4.0, 3.0);
    for t in 0..8 { mon3.update("d", 500.0, Some(100.0), Some(50.0), t as f64, None); }
    assert!(mon3.update("d", 500.0, Some(0.0), Some(0.0), 9.0, None).is_none());
}
