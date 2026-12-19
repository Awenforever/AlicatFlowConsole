//! CLI contract tests for P1 read-only modes (gas catalogue, port report).

use serde_json::Value;
use std::path::PathBuf;
use std::process::Command;

fn bin() -> &'static str { env!("CARGO_BIN_EXE_AlicatFlowConsole") }

fn tmp_file(tag: &str) -> PathBuf {
    std::env::temp_dir().join(format!("alicat-cli-{}-{}-{}.json", tag, std::process::id(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()))
}

#[test]
fn version_and_daemon_stub() {
    let out = Command::new(bin()).arg("--version").output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8_lossy(&out.stdout).contains("0.4.0"));
    let out = Command::new(bin()).arg("--daemon").output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8_lossy(&out.stdout).contains("alicatd skeleton 0.4.0"));
}

#[test]
fn unimplemented_modes_exit_2_with_message() {
    let out = Command::new(bin()).arg("--residual-check").output().unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&out.stderr).contains("尚未在 Rust 版实现"));
}

#[test]
fn gas_catalogue_matches_the_reference_sample() {
    let out_file = tmp_file("gas");
    let out = Command::new(bin()).args(["--gas-catalogue", "--output", out_file.to_str().unwrap()]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let printed: Value = serde_json::from_slice(&out.stdout).unwrap();
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(printed, saved);
    assert_eq!(saved["app"], "AlicatFlowConsole");
    assert_eq!(saved["mode"], "gas-catalogue");
    assert_eq!(saved["count"], 127);
    assert_eq!(saved["first"][0], "Air");
    assert_eq!(saved["last"].as_array().unwrap().len(), 3);
    let _ = std::fs::remove_file(out_file);
}

fn reference_config(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../").join(name)
}

#[test]
fn port_report_json_has_the_reference_shape() {
    let cfg = reference_config("config.example.json");
    if !cfg.exists() { return; }
    let out = Command::new(bin()).args(["--port-report", "--port-report-json", "--config", cfg.to_str().unwrap()]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let payload: Value = serde_json::from_slice(&out.stdout).unwrap();
    assert!(payload["ports"].is_array());
    assert!(payload["present"].is_array());
    assert!(payload["likely_holders"].is_array());
    let row = &payload["ports"][0];
    for key in ["port", "present", "device", "serial", "vid_pid", "expected_serial", "serial_matches", "open_ok", "error_kind", "error", "verdict"] {
        assert!(row.get(key).is_some(), "missing key {key} in {row}");
    }
    assert_eq!(row["port"], "");
}

#[test]
fn port_report_text_mode_renders() {
    let cfg = reference_config("config.example.json");
    if !cfg.exists() { return; }
    let out = Command::new(bin()).args(["--port-report", "--config", cfg.to_str().unwrap()]).output().unwrap();
    assert!(out.status.success());
    let text = String::from_utf8_lossy(&out.stdout);
    assert!(text.contains("串口体检"));
    assert!(text.contains("可能占用串口的程序"));
}

#[test]
fn self_test_runs_the_simulator_end_to_end() {
    let out_file = tmp_file("selftest");
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).args([
        "--self-test", "--config", cfg.to_str().unwrap(), "--output", out_file.to_str().unwrap(),
    ]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let printed: Value = serde_json::from_slice(&out.stdout).unwrap();
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(printed, saved);
    assert_eq!(saved["app"], "AlicatFlowConsole");
    assert_eq!(saved["ok"], true);
    assert_eq!(saved["online"], 4);
    assert_eq!(saved["connect"], "已连接 4/4 台设备。");
    assert_eq!(saved["apply_ok"], true);
    assert_eq!(saved["apply_message"], "已应用 selftest · self-test · #1");
    assert_eq!(saved["shut_ok"], true);
    assert_eq!(saved["shut_message"], "全部归零完成。");
    assert_eq!(saved["excel_conditions"], 0);
    assert_eq!(saved["excel_note"], "no Excel supplied; using synthetic condition");
    let setpoints = saved["setpoints"].as_array().unwrap();
    assert_eq!(setpoints.len(), 4);
    assert_eq!(setpoints[0]["device"], "ch4_main");
    for s in setpoints {
        assert_eq!(s["target"], 100.0);
        assert_eq!(s["readback"], 100.0);
    }
    for key in ["app", "time", "config", "excel", "excel_conditions", "connect", "online",
                "apply_ok", "apply_message", "apply_skew_ms", "setpoints", "shut_ok", "shut_message", "ok"] {
        assert!(saved.get(key).is_some(), "missing key {key}");
    }
    let _ = std::fs::remove_file(out_file);
}

#[test]
fn probe_hardware_demo_is_read_only_and_reports_all_devices() {
    let out_file = tmp_file("probe");
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).args([
        "--probe-hardware", "--demo", "--config", cfg.to_str().unwrap(),
        "--samples", "2", "--interval-ms", "0", "--output", out_file.to_str().unwrap(),
    ]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(saved["mode"], "probe-hardware");
    assert_eq!(saved["read_only"], true);
    assert_eq!(saved["ok"], true);
    assert_eq!(saved["online_devices"], 4);
    assert_eq!(saved["enabled_devices"], 4);
    let devices = saved["devices"].as_array().unwrap();
    assert_eq!(devices.len(), 4);
    assert_eq!(devices[0]["online_samples"], 2);
    assert_eq!(devices[0]["all_online"], true);
    assert_eq!(devices[0]["mass_unit"], "SCCM");
    assert_eq!(devices[0]["unit_label_snapshot"], "SCCM");
    assert_eq!(devices[0]["last"]["gas"], "CH4");
    assert_eq!(devices[0]["last"]["setpoint"], 0.0);
    assert!(devices[0]["sample_frames"].as_array().unwrap().len() >= 1);
    assert!(saved["log"].as_array().unwrap().iter().any(|v| v.as_str().unwrap_or("").contains("已连接 4/4")));
    let _ = std::fs::remove_file(out_file);
}

