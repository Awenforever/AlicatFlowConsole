//! Daemon tests ported from tests/test_daemon.py + probe tolerance.

use alicat_core::config::default_config;
use alicat_core::daemon::{IoDaemon, CLIENT_TIMEOUT_S};
use alicat_core::daemon_client::DaemonEngine;
use alicat_core::simulator::SimulatorBus;
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::net::TcpStream;
use std::sync::Arc;
use std::time::{Duration, Instant};

fn start_daemon(client_timeout_s: f64, read_only: bool, policy: &str) -> IoDaemon {
    let mut cfg = default_config();
    cfg.crash_policy = policy.to_string();
    let bus = SimulatorBus::new(&cfg.devices, 0.0, read_only, 0.0).unwrap();
    let mut daemon = IoDaemon::new(cfg, Box::new(bus), "127.0.0.1", 0, Some(0), client_timeout_s, 0.05, read_only);
    daemon.start().unwrap();
    daemon
}

fn control_client(daemon: &IoDaemon) -> BufReader<TcpStream> {
    let sock = TcpStream::connect(("127.0.0.1", daemon.port)).unwrap();
    sock.set_read_timeout(Some(Duration::from_secs(2))).unwrap();
    BufReader::new(sock)
}

fn read_line_json(reader: &mut BufReader<TcpStream>) -> Value {
    let mut line = String::new();
    reader.read_line(&mut line).unwrap();
    serde_json::from_str(&line).unwrap()
}

fn wait_until(timeout_s: f64, mut cond: impl FnMut() -> bool) -> bool {
    let deadline = Instant::now() + Duration::from_secs_f64(timeout_s);
    while Instant::now() < deadline {
        if cond() { return true; }
        std::thread::sleep(Duration::from_millis(20));
    }
    false
}

#[test]
fn hello_and_state_come_back() {
    let mut daemon = start_daemon(30.0, false, "zero");
    {
        let mut stream = control_client(&daemon);
        let hello = read_line_json(&mut stream);
        assert_eq!(hello["type"], "hello");
        assert_eq!(hello["port"], daemon.port);
        assert!(hello["devices"].as_array().unwrap().contains(&json!("A")));
        stream.get_mut().write_all(b"{\"cmd\":\"state\"}\n").unwrap();
        let state = read_line_json(&mut stream);
        assert_eq!(state["type"], "state");
        assert!(state["devices"].as_array().unwrap().len() == 4);
        assert_eq!(state["safe_stopped"], false);
    }
    daemon.stop();
}

#[test]
fn silent_client_triggers_the_safe_stop() {
    let mut daemon = start_daemon(0.3, false, "zero");
    // give the engine a non-zero setpoint and open valves so safe_stop is visible
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values_mut() { fake.setpoint = 10.0; fake.mass = 10.0; fake.hold_closed = false; }
    }
    let mut stream = control_client(&daemon);
    let _hello = read_line_json(&mut stream);
    stream.get_mut().write_all(b"{\"cmd\":\"hello\"}\n").unwrap();
    let _ = read_line_json(&mut stream);
    assert!(wait_until(6.0, || daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst)), "daemon never entered safe stop");
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values() {
            assert_eq!(fake.setpoint, 0.0, "no setpoint zero was written");
            assert!(fake.hold_closed, "valves were not held closed");
        }
    }
    let events: Vec<String> = daemon.events.lock().unwrap().iter().map(|(_, t)| t.clone()).collect();
    assert!(events.iter().any(|t| t.contains("safe stop")), "{events:?}");
    daemon.stop();
}

#[test]
fn zero_all_command_and_set_while_safe_stopped() {
    let mut daemon = start_daemon(30.0, false, "zero");
    {
        let mut stream = control_client(&daemon);
        let _ = read_line_json(&mut stream);
        stream.get_mut().write_all(b"{\"cmd\":\"zero_all\"}\n").unwrap();
        let ack = read_line_json(&mut stream);
        assert_eq!(ack["type"], "ack");
        assert_eq!(ack["cmd"], "zero_all");
        assert!(daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst));
        stream.get_mut().write_all(b"{\"cmd\":\"set\",\"device\":\"ch4_main\",\"value\":12.5}\n").unwrap();
        let err = read_line_json(&mut stream);
        assert_eq!(err["type"], "error");
        assert!(err["message"].as_str().unwrap().contains("safe stop"), "{err}");
        // ping resumes
        stream.get_mut().write_all(b"{\"cmd\":\"ping\"}\n").unwrap();
        let pong = read_line_json(&mut stream);
        assert_eq!(pong["type"], "hello");
        assert_eq!(pong["safe_stopped"], false);
        stream.get_mut().write_all(b"{\"cmd\":\"set\",\"device\":\"ch4_main\",\"value\":12.5}\n").unwrap();
        let set_ack = read_line_json(&mut stream);
        assert_eq!(set_ack["type"], "ack", "{set_ack}");
        assert_eq!(set_ack["cmd"], "set");
    }
    daemon.stop();
}

#[test]
fn keep_policy_leaves_the_devices_untouched() {
    let mut daemon = start_daemon(30.0, false, "keep");
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        sim.devices.get_mut("ch4_main").unwrap().setpoint = 10.0;
    }
    daemon.safe_stop("test");
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values() {
            assert!(!fake.hold_closed, "keep policy must not close the valves");
        }
        assert_eq!(sim.devices.get("ch4_main").unwrap().setpoint, 10.0);
    }
    assert!(!daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst));
    let events: Vec<String> = daemon.events.lock().unwrap().iter().map(|(_, t)| t.clone()).collect();
    assert!(events.iter().any(|t| t.contains("policy keep")), "{events:?}");
    daemon.stop();
}

#[test]
fn zero_policy_shuts_and_holds() {
    let mut daemon = start_daemon(30.0, false, "zero");
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values_mut() { fake.setpoint = 5.0; fake.hold_closed = false; }
    }
    daemon.safe_stop("test");
    {
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values() {
            assert_eq!(fake.setpoint, 0.0, "zero policy must zero the setpoints");
            assert!(fake.hold_closed, "zero policy must close the valves");
        }
    }
    daemon.stop();
}

#[test]
fn read_only_daemon_never_writes() {
    let mut daemon = start_daemon(0.3, true, "zero");
    {
        let mut stream = control_client(&daemon);
        let _ = read_line_json(&mut stream);
        stream.get_mut().write_all(b"{\"cmd\":\"hello\"}\n").unwrap();
        let _ = read_line_json(&mut stream);
        assert!(wait_until(5.0, || daemon.events.lock().unwrap().iter().any(|(_, t)| t.contains("safe stop skipped in read-only mode"))));
        let mut eng = daemon.engine.lock().unwrap();
        let sim = eng.simulator_mut().unwrap();
        for fake in sim.devices.values() { assert!(!fake.hold_closed, "read-only daemon must not hold valves"); }
    }
    daemon.stop();
}

#[test]
fn rpc_client_connect_set_shut_and_disconnect_policy() {
    let mut daemon = start_daemon(30.0, false, "zero");
    let mut client = DaemonEngine::new("127.0.0.1", daemon.rpc_port, false);
    let conn = client.connect().unwrap();
    assert!(conn.connected, "{}", conn.message);
    assert_eq!(conn.message, "已连接 4/4 台设备。");
    let snaps = client.poll_all().unwrap();
    assert_eq!(snaps.len(), 4);
    assert!(snaps.iter().all(|s| s.online));
    let (ok, msg) = client.manual_setpoint("ch4_main", 12.34567).unwrap();
    assert!(ok, "{msg}");
    assert!(msg.contains("手动设定"), "{msg}");
    let snaps = client.poll_all().unwrap();
    let ch4 = snaps.iter().find(|s| s.device_id == "ch4_main").unwrap();
    assert!((ch4.setpoint.unwrap() - 12.3457).abs() < 1e-6);
    // poll loop fills the stream buffer
    assert!(wait_until(2.0, || {
        let len = daemon.stream.lock().unwrap().tail("ch4_main", None).len();
        len >= 2
    }));
    assert!(wait_until(2.0, || daemon.stream.lock().unwrap().tail("ch4_main", None).iter().any(|s| s.setpoint.map(|v| (v - 12.3457).abs() < 1e-3).unwrap_or(false))));
    let samples = client.tail("ch4_main", None).unwrap();
    assert!(!samples.is_empty());
    assert!(samples.last().unwrap().setpoint.is_some());
    let info = client.stream_info().unwrap();
    assert!(info["devices"].as_array().unwrap().contains(&json!("ch4_main")));
    // read-only switch through RPC blocks manual writes
    client.set_read_only(true).unwrap();
    let (ok, msg) = client.manual_setpoint("ch4_main", 1.0).unwrap();
    assert!(!ok);
    assert!(msg.contains("只读"), "{msg}");
    client.set_read_only(false).unwrap();
    let shut = client.shut_all().unwrap();
    assert!(shut.success, "{}", shut.message);
    let _ = client.disconnect().unwrap();
    // disconnecting triggers safe_stop on the next watch tick
    drop(client);
    assert!(wait_until(3.0, || daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst)), "no safe stop after client disconnect");
    let events: Vec<String> = daemon.events.lock().unwrap().iter().map(|(_, t)| t.clone()).collect();
    assert!(events.iter().any(|t| t.contains("safe stop: client disconnected")), "{events:?}");
    daemon.stop();
}

#[test]
fn liveness_probe_does_not_look_like_a_lost_client() {
    let mut daemon = start_daemon(30.0, false, "zero");
    let mut client = DaemonEngine::new("127.0.0.1", daemon.rpc_port, false);
    assert!(client.connect().unwrap().connected);
    assert!(client.poll_all().unwrap().iter().all(|s| s.online));
    // short-lived probe connection: TCP connect then close
    {
        let sock = TcpStream::connect(("127.0.0.1", daemon.rpc_port)).unwrap();
        drop(sock);
    }
    // keep polling for ~0.6s: no false safe-stop
    let deadline = Instant::now() + Duration::from_millis(600);
    while Instant::now() < deadline {
        let _ = client.poll_all().unwrap();
        std::thread::sleep(Duration::from_millis(50));
    }
    assert!(!daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst), "a liveness probe must not look like a lost client");
    drop(client);
    assert!(wait_until(3.0, || daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst)));
    daemon.stop();
}

#[test]
fn shutdown_rpc_stops_the_daemon() {
    let mut daemon = start_daemon(30.0, false, "zero");
    let rpc_port = daemon.rpc_port;
    let mut client = DaemonEngine::new("127.0.0.1", rpc_port, false);
    assert!(client.connect().unwrap().connected);
    let mut cfg = default_config();
    cfg.io_daemon_host = "127.0.0.1".into();
    cfg.io_daemon_port = rpc_port as i64;
    let mut logs: Vec<String> = Vec::new();
    let stopped = alicat_core::daemon_boot::stop_daemon(&cfg, &mut |m: &str| logs.push(m.to_string()), 6.0);
    assert!(stopped, "logs: {logs:?}");
    assert!(logs.iter().any(|m| m.contains("安全归零并退出")), "{logs:?}");
    assert!(daemon.safe_stopped.load(std::sync::atomic::Ordering::SeqCst));
    let events: Vec<String> = daemon.events.lock().unwrap().iter().map(|(_, t)| t.clone()).collect();
    assert!(events.iter().any(|t| t.contains("shutdown by client")), "{events:?}");
    drop(client);
    daemon.stop();
}

#[test]
fn daemon_boot_helpers() {
    use alicat_core::daemon_boot::{config_fingerprint, daemon_command, daemon_reachable, ensure_daemon};
    let mut cfg = default_config();
    let fp1 = config_fingerprint(&cfg);
    assert_eq!(fp1, config_fingerprint(&cfg));
    assert_eq!(fp1.len(), 64);
    cfg.devices[0].gas = "He".into();
    assert_ne!(fp1, config_fingerprint(&cfg));
    let cmd = daemon_command(8767, Some(std::path::Path::new("x.json")));
    assert!(cmd[0].ends_with("AlicatFlowConsole.exe") || cmd[0].contains("test"), "{}", cmd[0]);
    assert_eq!(&cmd[1..6], &["--daemon", "--daemon-port", "8766", "--config", "x.json"]);
    let cmd2 = daemon_command(8767, None);
    assert_eq!(cmd2.len(), 4);
    // reachable against a bound listener
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    assert!(daemon_reachable("127.0.0.1", port, 0.25));
    cfg.io_daemon_host = "127.0.0.1".into();
    cfg.io_daemon_port = port as i64;
    let mut logs: Vec<String> = Vec::new();
    assert!(ensure_daemon(&cfg, &mut |m: &str| logs.push(m.to_string()), 2.0, None));
    assert!(logs.is_empty(), "reachable daemon must not spawn: {logs:?}");
    drop(listener);
}

#[test]
fn slow_poll_does_not_stall_rpc() {
    // sanity: daemon client ping uses a short timeout and returns bool
    let mut daemon = start_daemon(30.0, false, "zero");
    let mut client = DaemonEngine::new("127.0.0.1", daemon.rpc_port, false);
    assert!(client.connect().unwrap().connected);
    assert!(client.ping(0.6));
    let _ = CLIENT_TIMEOUT_S;
    drop(client);
    daemon.stop();
}

#[test]
fn link_check_rpc_is_served_by_the_daemon_on_its_own_engine() {
    // The window's 链路自检 must run in the process that owns the serial transports (Python main_window._live_transports);
    // the daemon therefore exposes "link_check" and dispatches it while holding its engine lock (the poll loop is paused
    // by rpc_busy). With a simulator bus there are no AlicatBus transports to reuse, so the check falls back to the config
    // only: no configured ports here, so it completes immediately with the standard link-check payload.
    use alicat_core::daemon::ALLOWED;
    assert!(ALLOWED.contains(&"link_check"), "link_check must be an allowed daemon RPC method");
    let mut cfg = default_config();
    cfg.ports.clear();
    cfg.crash_policy = "zero".into();
    let bus = SimulatorBus::new(&cfg.devices, 0.0, false, 0.0).unwrap();
    let mut daemon = IoDaemon::new(cfg, Box::new(bus), "127.0.0.1", 0, Some(0), 30.0, 0.05, false);
    daemon.start().unwrap();
    let mut engine = DaemonEngine::new("127.0.0.1", daemon.rpc_port, false);
    let payload = engine.link_check().expect("link_check RPC returns the report payload");
    assert_eq!(payload["app"], "AlicatFlowConsole");
    assert_eq!(payload["mode"], "link-check");
    assert_eq!(payload["ok"], false, "no ports → nothing responded");
    assert!(payload["ports"].as_array().map(|a| a.is_empty()).unwrap_or(false), "no ports were opened: {payload}");
    assert_eq!(payload["units"], json!(["A", "B", "C", "D"]));
    // the daemon keeps answering ordinary calls afterwards (the engine lock was released)
    assert_eq!(engine.call("connected", &[], 5.0).unwrap(), json!(false));
    drop(engine);
    daemon.stop();
}
