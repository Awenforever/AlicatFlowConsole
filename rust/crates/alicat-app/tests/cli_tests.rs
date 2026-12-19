//! CLI contract tests for P1 read-only modes (gas catalogue, port report).

use serde_json::Value;
use std::path::PathBuf;
use std::process::Command;

fn bin() -> &'static str { env!("CARGO_BIN_EXE_AlicatFlowConsole") }

fn tmp_file(tag: &str) -> PathBuf {
    std::env::temp_dir().join(format!("alicat-cli-{}-{}-{}.json", tag, std::process::id(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()))
}

struct ChildGuard(std::process::Child);
impl Drop for ChildGuard {
    fn drop(&mut self) { let _ = self.0.kill(); let _ = self.0.wait(); }
}

#[test]
fn version_flag() {
    let out = Command::new(bin()).arg("--version").output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8_lossy(&out.stdout).contains("0.4.0"));
}

#[test]
fn daemon_cli_starts_answers_rpc_and_shuts_down() {
    use std::io::{BufRead, BufReader};
    // find a free main port whose rpc port (main+1) is also free
    let mut chosen: Option<u16> = None;
    for _ in 0..20 {
        let l = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let p = l.local_addr().unwrap().port();
        drop(l);
        if p < 65000 {
            if let Ok(l2) = std::net::TcpListener::bind(("127.0.0.1", p + 1)) {
                drop(l2);
                chosen = Some(p);
                break;
            }
        }
    }
    let port = chosen.expect("no free port pair");
    let cfg = reference_config("config.example.json");
    let home = std::env::temp_dir().join(format!("alicat-cli-daemonhome-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&home).unwrap();
    let mut child = Command::new(bin()).env("ALICAT_FLOW_CONSOLE_HOME", &home).args([
        "--daemon", "--demo", "--daemon-port", &port.to_string(), "--config", cfg.to_str().unwrap(),
    ]).stdout(std::process::Stdio::piped()).stderr(std::process::Stdio::null()).spawn().unwrap();
    let mut child = ChildGuard(child);
    let stdout = child.0.stdout.take().unwrap();
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();
    reader.read_line(&mut line).unwrap();
    assert!(line.starts_with(&format!("alicatd listening on 127.0.0.1:{port} (rpc ")), "{line}");
    let rpc_text = line.split("(rpc ").nth(1).unwrap();
    let rpc_port: u16 = rpc_text.trim().trim_end_matches(')').trim().parse().unwrap();
    assert!(rpc_port > 0, "daemon must report its rpc port");
    let request = serde_json::json!({"method": "connect", "args": [], "kwargs": {}});
    let reply = alicat_core::daemon_boot::rpc_call("127.0.0.1", rpc_port, &request, 10.0).unwrap();
    assert_eq!(reply["ok"], true, "{reply}");
    assert_eq!(reply["result"]["connected"], true, "{reply}");
    assert_eq!(reply["result"]["message"], "已连接 4/4 台设备。");
    let request = serde_json::json!({"method": "shutdown", "args": [], "kwargs": {}});
    let reply = alicat_core::daemon_boot::rpc_call("127.0.0.1", rpc_port, &request, 5.0).unwrap();
    assert_eq!(reply["ok"], true, "{reply}");
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(8);
    let mut status = None;
    while std::time::Instant::now() < deadline {
        if let Some(s) = child.0.try_wait().unwrap() { status = Some(s); break; }
        std::thread::sleep(std::time::Duration::from_millis(50));
    }
    if status.is_none() { let _ = child.0.kill(); let _ = child.0.wait(); }
    let status = status.expect("daemon did not exit after shutdown");
    assert!(status.success(), "daemon exit status: {status}");
    let _ = std::fs::remove_dir_all(&home);
}

#[test]
fn modbus_probe_cli_skips_ascii_ports_and_writes_json() {
    let cfg_file = tmp_file("ascii-config.json");
    std::fs::write(&cfg_file, r#"{"ports":[{"id":"bus1","port":"COM9","protocol":"ascii","baud":19200}],"devices":[]}"#).unwrap();
    let out_file = tmp_file("modbus-probe.json");
    let out = Command::new(bin()).args(["--modbus-probe", "--config", cfg_file.to_str().unwrap(), "--output", out_file.to_str().unwrap()]).output().unwrap();
    assert_eq!(out.status.code(), Some(0), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let printed: Value = serde_json::from_slice(&out.stdout).unwrap();
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(printed, saved);
    assert_eq!(saved["app"], "AlicatFlowConsole");
    assert_eq!(saved["mode"], "modbus-probe");
    assert_eq!(saved["ports"][0]["port_id"], "bus1");
    assert_eq!(saved["ports"][0]["skipped"], "protocol is ascii");
}

#[test]
fn modbus_write_checks_report_no_modbus_devices_with_rc_2() {
    let cfg_file = tmp_file("ascii-config.json");
    std::fs::write(&cfg_file, r#"{"ports":[{"id":"bus1","port":"COM9","protocol":"ascii","baud":19200}],"devices":[]}"#).unwrap();
    let out_file = tmp_file("modbus-setpoint-check.json");
    let out = Command::new(bin()).args(["--modbus-setpoint-check", "--config", cfg_file.to_str().unwrap(), "--output", out_file.to_str().unwrap()]).output().unwrap();
    assert_eq!(out.status.code(), Some(2), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(saved["mode"], "modbus-setpoint-check");
    assert_eq!(saved["devices"].as_array().unwrap().len(), 0);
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

#[test]
fn link_check_reports_missing_port_without_hardware() {
    let out_file = tmp_file("linkcheck");
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).args([
        "--link-check", "--config", cfg.to_str().unwrap(), "--output", out_file.to_str().unwrap(),
    ]).output().unwrap();
    assert_eq!(out.status.code(), Some(1), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(saved["app"], "AlicatFlowConsole");
    assert_eq!(saved["mode"], "link-check");
    assert_eq!(saved["ok"], false);
    assert_eq!(saved["units"], serde_json::json!(["A", "B", "C", "D"]));
    let ports = saved["ports"].as_array().unwrap();
    assert_eq!(ports.len(), 1);
    assert_eq!(ports[0]["port_id"], "bus1");
    assert_eq!(ports[0]["opened"], false);
    assert_eq!(ports[0]["reused"], false);
    assert_eq!(ports[0]["verdict"], "串口打不开");
    assert!(ports[0]["error"].as_str().unwrap().contains("端口定位失败"));
    assert!(saved.get("config").is_some());
    let _ = std::fs::remove_file(out_file);
}

#[test]
fn link_watch_zero_seconds_finishes_without_recovery() {
    let out_file = tmp_file("linkwatch");
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).args([
        "--link-watch", "--watch-seconds", "0", "--config", cfg.to_str().unwrap(), "--output", out_file.to_str().unwrap(),
    ]).output().unwrap();
    assert_eq!(out.status.code(), Some(2), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(&out_file).unwrap()).unwrap();
    assert_eq!(saved["mode"], "link-watch");
    assert_eq!(saved["seconds"], 0);
    assert_eq!(saved["finished"], true);
    assert_eq!(saved["ok"], false);
    assert!(saved["ended"].is_string());
    assert_eq!(saved.get("recovered").unwrap(), &serde_json::json!([]));
    let _ = std::fs::remove_file(out_file);
}

#[test]
fn stream_probe_without_ports_reports_and_exits_3() {
    let home = std::env::temp_dir().join(format!("alicat-cli-probehome-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&home).unwrap();
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).env("ALICAT_FLOW_CONSOLE_HOME", &home).args([
        "--stream-probe", "--config", cfg.to_str().unwrap(),
    ]).output().unwrap();
    assert_eq!(out.status.code(), Some(3), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let lines: Vec<Value> = String::from_utf8_lossy(&out.stdout).lines().filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str(l).unwrap()).collect();
    assert_eq!(lines.len(), 4);
    assert_eq!(lines[0]["unit"], "A");
    assert_eq!(lines[0]["restored"], false);
    assert_eq!(lines[0]["note"], "no port configured");
    let saved: Value = serde_json::from_str(&std::fs::read_to_string(home.join("stream-probe.json")).unwrap()).unwrap();
    assert_eq!(saved.as_array().unwrap().len(), 4);
    let _ = std::fs::remove_dir_all(&home);
}
#[test]
fn snapshot_flag_renders_a_png_offscreen() {
    let out_file = tmp_file("snapshot").with_extension("png");
    let home = std::env::temp_dir().join(format!("alicat-cli-snaphome-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&home).unwrap();
    let cfg = reference_config("config.example.json");
    let excel = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../data/实验工况表.xlsx");
    let out = Command::new(bin()).env("ALICAT_FLOW_CONSOLE_HOME", &home).args([
        "--snapshot", out_file.to_str().unwrap(), "--demo", "--config", cfg.to_str().unwrap(), "--excel", excel.to_str().unwrap(),
    ]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let bytes = std::fs::read(&out_file).unwrap();
    assert!(bytes.len() > 50_000, "snapshot too small: {}", bytes.len());
    assert_eq!(&bytes[..8], &[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]);
    // PNG IHDR carries the window size (big-endian at bytes 16..24)
    let w = u32::from_be_bytes([bytes[16], bytes[17], bytes[18], bytes[19]]);
    let h = u32::from_be_bytes([bytes[20], bytes[21], bytes[22], bytes[23]]);
    assert_eq!((w, h), (1400, 860));
    let _ = std::fs::remove_file(&out_file);
    let _ = std::fs::remove_dir_all(&home);
}

#[test]
fn ui_smoke_flag_renders_and_writes_output() {
    let out_file = tmp_file("uismoke").with_extension("png");
    let home = std::env::temp_dir().join(format!("alicat-cli-smokehome-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&home).unwrap();
    let cfg = reference_config("config.example.json");
    let out = Command::new(bin()).env("ALICAT_FLOW_CONSOLE_HOME", &home).args([
        "--ui-smoke", "--ui-smoke-output", out_file.to_str().unwrap(), "--demo", "--config", cfg.to_str().unwrap(),
    ]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    assert!(out_file.exists());
    assert!(std::fs::metadata(&out_file).unwrap().len() > 20_000);
    let _ = std::fs::remove_file(&out_file);
    let _ = std::fs::remove_dir_all(&home);
}
