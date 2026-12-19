//! Configuration tests ported from alicat_console tests + P1 checklist items.

use alicat_core::config::*;
use alicat_core::model::*;
use std::fs;
use std::path::{Path, PathBuf};

fn tmp_dir(tag: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("alicat-rust-{}-{}-{}", tag, std::process::id(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    fs::create_dir_all(&dir).unwrap();
    dir
}

#[test]
fn default_config_matches_the_python_profile() {
    let cfg = default_config();
    assert_eq!(cfg.schema_version, 1);
    assert_eq!(cfg.profile_name, "default");
    assert_eq!(cfg.ports.len(), 1);
    assert_eq!(cfg.ports[0].id, "bus1");
    assert_eq!(cfg.ports[0].port, "");
    assert_eq!(cfg.ports[0].baud, 19200);
    assert_eq!(cfg.devices.len(), 4);
    let ids: Vec<&str> = cfg.devices.iter().map(|d| d.id.as_str()).collect();
    assert_eq!(ids, vec!["ch4_main", "c2h4_500", "n2_250", "ch4_coflow"]);
    let units: Vec<&str> = cfg.devices.iter().map(|d| d.unit_id.as_str()).collect();
    assert_eq!(units, vec!["A", "B", "C", "D"]);
    assert_eq!(cfg.devices[0].label, "CH4 主流量 (500 SCCM)");
    assert_eq!(cfg.devices[0].gas, "CH4");
    assert_eq!(cfg.devices[3].gas, "Air");
    assert_eq!(cfg.devices[3].unit, "SCCM");
    assert_eq!(cfg.devices[3].full_scale, 2000.0);
    assert_eq!(cfg.excel.mappings.len(), 4);
    assert!(cfg.excel.mappings.iter().all(|m| m.column.is_empty()));
    assert_eq!(cfg.io_daemon, true);
    assert_eq!(cfg.io_daemon_port, 8767);
    assert_eq!(cfg.ui_scan_confirmed, false);
    assert_eq!(cfg.safety.poll_interval_ms, 200);
    assert_eq!(cfg.ui_trend_window_s, 60.0);
    assert_eq!(cfg.excel_backup_dir, "");
}

#[test]
fn reference_configs_load_and_roundtrip() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let dir = tmp_dir("roundtrip");
    for name in ["config.example.json", "config.flat.example.json", "config.rig.json"] {
        let source = root.join(name);
        if !source.exists() { continue; }
        let cfg = load_config(Some(&source)).unwrap();
        let text = config_as_json(&cfg);
        let target = dir.join(name);
        fs::write(&target, format!("{text}\n")).unwrap();
        let again = load_config(Some(&target)).unwrap();
        assert_eq!(cfg, again, "roundtrip mismatch for {name}");
    }
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn unknown_fields_are_preserved_and_known_fields_read() {
    let dir = tmp_dir("extra");
    let path = dir.join("config.json");
    let raw = r#"{"schema_version":1,"profile_name":"x","future_top":{"a":1},"excel_backup_dir":"D:\\backup","ports":[{"id":"p","port":"COM9","future_port":true}],"devices":[{"id":"d","label":"L","gas":"CH4","port_id":"p","unit_id":"A","custom_note":"keep me"}]}"#;
    fs::write(&path, raw).unwrap();
    let cfg = load_config(Some(&path)).unwrap();
    assert_eq!(cfg.extra.get("future_top").and_then(|v| v.get("a")).and_then(|v| v.as_i64()), Some(1));
    assert_eq!(cfg.ports[0].extra.get("future_port").and_then(|v| v.as_bool()), Some(true));
    assert_eq!(cfg.devices[0].extra.get("custom_note").and_then(|v| v.as_str()), Some("keep me"));
    assert_eq!(cfg.excel_backup_dir, "D:\\backup");
    let out = dir.join("out.json");
    save_config(&cfg, Some(&out)).unwrap();
    let saved: serde_json::Value = serde_json::from_str(&fs::read_to_string(&out).unwrap()).unwrap();
    assert!(saved.get("future_top").is_some());
    assert!(saved["ports"][0].get("future_port").is_some());
    assert!(saved["devices"][0].get("custom_note").is_some());
    let again = load_config(Some(&out)).unwrap();
    assert_eq!(cfg, again);
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn missing_file_writes_default_and_bom_is_tolerated() {
    let dir = tmp_dir("missing");
    let path = dir.join("config.json");
    let cfg = load_config(Some(&path)).unwrap();
    assert_eq!(cfg, default_config());
    assert!(path.exists());
    let text = fs::read_to_string(&path).unwrap();
    assert!(text.ends_with('\n'));
    assert!(text.contains("主流量"), "Chinese text must be raw UTF-8, not escaped");
    // BOM tolerated
    let bom = dir.join("bom.json");
    let mut bytes = vec![0xEF, 0xBB, 0xBF];
    bytes.extend_from_slice(text.as_bytes());
    fs::write(&bom, bytes).unwrap();
    let loaded = load_config(Some(&bom)).unwrap();
    assert_eq!(loaded.profile_name, "default");
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn malformed_json_is_a_config_error() {
    let dir = tmp_dir("badjson");
    let path = dir.join("config.json");
    fs::write(&path, "{not json").unwrap();
    let err = load_config(Some(&path)).unwrap_err();
    assert!(err.to_string().contains("配置文件无法解析"));
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn save_is_atomic_and_leaves_no_tmp() {
    let dir = tmp_dir("atomic");
    let path = dir.join("config.json");
    let cfg = default_config();
    save_config(&cfg, Some(&path)).unwrap();
    assert!(path.exists());
    let tmp = dir.join("config.json.tmp");
    assert!(!tmp.exists());
    let text = fs::read_to_string(&path).unwrap();
    assert!(text.ends_with('\n'));
    let parsed: serde_json::Value = serde_json::from_str(&text).unwrap();
    assert_eq!(parsed["ports"].as_array().unwrap().len(), 1);
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn migrate_matches_the_python_rules() {
    let mut cfg = AppConfig::default();
    cfg.schema_version = 0;
    cfg.safety.poll_interval_ms = 1000;
    cfg.ports.push(PortConfig { id: "p".into(), baud: 0, ..PortConfig::default() });
    cfg.devices.push(DeviceConfig { id: "d1".into(), unit_id: " b ".into(), role: " FUEL ".into(), full_scale: 500.0, max_setpoint: 0.0, ..DeviceConfig::default() });
    cfg.devices.push(DeviceConfig { id: "d2".into(), unit_id: "c".into(), role: "weird".into(), ..DeviceConfig::default() });
    migrate(&mut cfg);
    assert_eq!(cfg.schema_version, 1);
    assert_eq!(cfg.safety.poll_interval_ms, 200);
    assert_eq!(cfg.ports[0].baud, 19200);
    assert_eq!(cfg.devices[0].unit_id, "B");
    assert_eq!(cfg.devices[0].role, "fuel");
    assert_eq!(cfg.devices[0].max_setpoint, 500.0);
    assert_eq!(cfg.devices[1].role, "unknown");
    assert_eq!(cfg.devices[1].unit_id, "C");
}

#[test]
fn validate_config_reports_errors_and_warnings() {
    let mut cfg = default_config();
    let (errors, warnings) = validate_config(&mut cfg);
    assert!(errors.is_empty(), "default config errors: {errors:?}");
    assert_eq!(warnings.len(), 5, "warnings: {warnings:?}");

    let mut bad = default_config();
    bad.devices.clear();
    bad.ports.clear();
    bad.ui_view_mode = "mosaic".into();
    bad.ui_gauge_tolerance_pct = 0.01;
    bad.ui_trend_window_s = 5.0;
    bad.crash_policy = "explode".into();
    bad.safety.on_failure = "whatever".into();
    let (errors, _warnings) = validate_config(&mut bad);
    assert_eq!(bad.crash_policy, "zero");
    for needle in ["没有配置任何设备", "设备视图必须是 list 或 grid", "流量显示容差", "趋势窗口", "没有配置任何串口", "失败策略"] {
        assert!(errors.iter().any(|e| e.contains(needle)), "missing error {needle}: {errors:?}");
    }

    let mut dup = default_config();
    dup.devices[1].unit_id = "A".into();
    dup.devices[1].role = "nope".into();
    dup.devices[1].full_scale = 0.0;
    dup.devices[1].max_setpoint = 0.0;
    dup.devices[2].port_id = "missing".into();
    dup.excel.mappings[0].column = "H".into();
    dup.excel.mappings[1].column = "H".into();
    dup.excel.mappings[2].column = "I".into();
    dup.excel.mappings[2].blank = "wat".into();
    dup.excel.mappings.push(MappingConfig { device_id: "n2_250".into(), column: "J".into(), ..MappingConfig::default() });
    let (errors, _) = validate_config(&mut dup);
    for needle in ["角色无效", "不存在的串口", "同一串口上 Unit ID 重复", "满量程必须大于 0", "被多个设备关联", "空值策略无效", "被多个 Excel 列映射"] {
        assert!(errors.iter().any(|e| e.contains(needle)), "missing error {needle}: {errors:?}");
    }
}

#[test]
fn app_data_dir_prefers_the_env_override() {
    let dir = tmp_dir("datadir");
    let override_dir = dir.join("home");
    unsafe { std::env::set_var("ALICAT_FLOW_CONSOLE_HOME", &override_dir); }
    let resolved = app_data_dir();
    assert_eq!(resolved, override_dir);
    assert!(override_dir.join(".write-test").exists() == false);
    assert_eq!(config_path(), override_dir.join("config.json"));
    assert_eq!(logs_dir(), override_dir.join("logs"));
    unsafe { std::env::remove_var("ALICAT_FLOW_CONSOLE_HOME"); }
    let _ = fs::remove_dir_all(&dir);
}
