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
    let out = Command::new(bin()).arg("--self-test").output().unwrap();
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
