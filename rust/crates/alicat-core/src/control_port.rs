//! Loopback control channel (port of alicat_console/control_port.py, transport part).
//! 127.0.0.1 only, one JSON object per line, whitelisted commands, hard hold limit and a
//! per-command cap of 10% of full scale. Off unless the app is started with --control-port.

use crate::error::{CoreError, CoreResult};
use crate::model::DeviceConfig;
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::Duration;

pub const MAX_HOLD_S: f64 = 30.0;
/// Per single command, as a fraction of full scale.
pub const HARD_CAP_FRACTION: f64 = 0.10;

/// The window (or any host) supplies state and executes accepted steps.
pub trait ControlHost: Send {
    fn is_connected(&self) -> bool;
    fn is_read_only(&self) -> bool;
    /// JSON array for the "devices" field of a state reply.
    fn state_devices_json(&self) -> Value;
    /// Configured devices used for address / limit validation.
    fn devices(&self) -> Vec<DeviceConfig>;
    fn audit(&mut self, level: &str, message: &str);
    fn change_gas(&mut self, device_id: &str, gas: &str) -> Result<(), String>;
    /// A validated small step: set the device and return to zero after hold_s seconds.
    fn queue_step(&mut self, device_id: &str, value: f64, hold_s: f64) -> Result<(), String>;
    /// Raw device-register / table commands (main_window.read_device_register & friends).
    /// Hosts without a device link keep the default: an explicit error, never a guess.
    fn read_register(&mut self, _device_id: &str, _reg: i64) -> Result<String, String> { Err("command 'reg' (device registers/tables) is not available on this control host".into()) }
    fn write_register_same(&mut self, _device_id: &str, _reg: i64) -> Result<crate::registers::RegisterSameResult, String> { Err("command 'reg_same' (device registers/tables) is not available on this control host".into()) }
    fn read_units(&mut self, _device_id: &str) -> Result<String, String> { Err("command 'ls' (device registers/tables) is not available on this control host".into()) }
    fn read_table(&mut self, _device_id: &str) -> Result<String, String> { Err("command 'table' (device registers/tables) is not available on this control host".into()) }
    fn write_register(&mut self, _device_id: &str, _reg: i64, _value: i64, _expect_current: i64) -> Result<crate::registers::RegisterWriteResult, String> { Err("command 'reg_write' (device registers/tables) is not available on this control host".into()) }
}

fn number_text(value: f64) -> String {
    if value == value.trunc() && value.abs() < 1e15 { format!("{value:.1}") } else { format!("{value}") }
}

fn parse_number(value: Option<&Value>) -> Option<f64> {
    match value {
        Some(Value::Number(n)) => n.as_f64(),
        Some(Value::String(s)) => s.trim().parse::<f64>().ok(),
        _ => None,
    }
}

/// Validate one "set"/"zero" request (no state is changed here).
/// Returns (value, hold_s) or the error text used by the control port.
pub fn validate_write(device: Option<&DeviceConfig>, read_only: bool, command: &str, request: &Value) -> Result<(f64, f64), String> {
    let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim();
    let Some(device) = device else { return Err(format!("unknown device '{device_id}'")); };
    if read_only { return Err("read-only mode refuses writes".into()); }
    let value = if command == "zero" { 0.0 } else {
        match parse_number(request.get("value")) { Some(v) if v.is_finite() => v, _ => return Err("value must be a number".into()) }
    };
    if value < 0.0 { return Err("value must be >= 0".into()); }
    let limit = if device.full_scale > 0.0 { device.full_scale.min(device.max_setpoint) } else { 0.0 };
    if value > limit + 1e-12 { return Err(format!("{} above limit {}", number_text(value), number_text(limit))); }
    if value > limit * HARD_CAP_FRACTION + 1e-12 {
        return Err(format!("{} is more than {:.0}% of full scale; this port only does small steps", number_text(value), HARD_CAP_FRACTION * 100.0));
    }
    let hold_s = parse_number(request.get("hold_s")).map(|h| h.clamp(0.0, MAX_HOLD_S)).unwrap_or(MAX_HOLD_S);
    Ok((value, hold_s))
}

fn err(message: String) -> Value { json!({"ok": false, "error": message}) }

/// Integer request field the way Python's int(request.get(key)) accepts it: a JSON integer
/// (integral floats included) or a numeric string.
fn int_field(request: &Value, key: &str) -> Option<i64> {
    match request.get(key)? {
        Value::Number(n) => n.as_i64().or_else(|| n.as_f64().filter(|f| f.is_finite() && f.fract() == 0.0).map(|f| f as i64)),
        Value::String(s) => s.trim().parse::<i64>().ok(),
        _ => None,
    }
}

/// {"ok": true, **fields}: the ok flag first, then every field of the result object.
fn ok_merge(fields: Value) -> Value {
    let mut m = serde_json::Map::new();
    m.insert("ok".into(), json!(true));
    if let Value::Object(o) = fields { for (k, v) in o { m.insert(k, v); } }
    Value::Object(m)
}

/// Handle one request line (without the trailing newline).
pub fn handle_request(host: &mut dyn ControlHost, devices: &[DeviceConfig], line: &[u8]) -> Value {
    let text = String::from_utf8_lossy(line);
    let trimmed = text.trim();
    let request: Value = if trimmed.is_empty() { json!({}) } else {
        match serde_json::from_str(trimmed) { Ok(v) => v, Err(e) => return err(format!("invalid json: {e}")) }
    };
    if !request.is_object() { return err("invalid json: request must be an object".into()); }
    let command = request.get("cmd").and_then(|v| v.as_str()).unwrap_or("").trim().to_lowercase();
    if matches!(command.as_str(), "reg_same" | "reg_write") && host.is_read_only() {
        return err("只读安全模式：控件口写寄存器被拒绝".into());
    }
    match command.as_str() {
        "state" => json!({"ok": true, "connected": host.is_connected(), "read_only": host.is_read_only(), "devices": host.state_devices_json()}),
        "reg" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let Some(reg) = int_field(&request, "reg") else { return err("reg must be an integer".into()); };
            if !(1..=999).contains(&reg) { return err("reg out of range".into()); }
            match host.read_register(&device_id, reg) {
                Ok(line) => json!({"ok": true, "device": device_id, "register": reg, "line": line}),
                Err(e) => err(e),
            }
        }
        "reg_same" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let Some(reg) = int_field(&request, "reg") else { return err("reg must be an integer".into()); };
            match host.write_register_same(&device_id, reg) {
                Ok(result) => {
                    host.audit("INFO", &format!("控制口：{device_id} 寄存器 {reg} 同值写回 {}（命令 {}）", result.value, result.command));
                    ok_merge(result.fields())
                }
                Err(e) => err(e),
            }
        }
        "ls" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            match host.read_units(&device_id) {
                Ok(text) => json!({"ok": true, "ls": text}),
                Err(e) => err(e),
            }
        }
        "table" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            match host.read_table(&device_id) {
                Ok(text) => json!({"ok": true, "table": text}),
                Err(e) => err(e),
            }
        }
        "reg_write" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let (Some(reg), Some(value), Some(expect)) = (int_field(&request, "reg"), int_field(&request, "value"), int_field(&request, "expect_current")) else {
                return err("reg, value and expect_current must be integers".into());
            };
            match host.write_register(&device_id, reg, value, expect) {
                Ok(result) => {
                    host.audit("INFO", &format!("控制口：{device_id} 寄存器 {reg} {} → {value}（命令 {}）", result.current, result.command));
                    ok_merge(result.fields())
                }
                Err(e) => err(e),
            }
        }
        "gas" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let gas = request.get("gas").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            if gas.is_empty() { return err("gas is required".into()); }
            if host.is_read_only() { return err("read-only mode refuses writes".into()); }
            if !devices.iter().any(|d| d.id == device_id) { return err(format!("unknown device '{device_id}'")); }
            match host.change_gas(&device_id, &gas) {
                Ok(()) => json!({"ok": true, "device": device_id, "gas": gas, "note": "queued; watch the log for the read-back result"}),
                Err(e) => err(e),
            }
        }
        "set" | "zero" => {
            let device_id = request.get("device").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let device = devices.iter().find(|d| d.id == device_id);
            match validate_write(device, host.is_read_only(), &command, &request) {
                Ok((value, hold_s)) => match host.queue_step(&device_id, value, hold_s) {
                    Ok(()) => json!({"ok": true, "device": device_id, "value": value, "auto_zero_in_s": hold_s}),
                    Err(e) => err(e),
                },
                Err(e) => err(e),
            }
        }
        other => err(format!("unknown command '{other}'")),
    }
}

/// Running loopback server. Dropping it stops the accept loop and closes the listener.
pub struct ControlServer {
    stop: Arc<AtomicBool>,
    handle: Option<JoinHandle<()>>,
    pub port: u16,
}

impl ControlServer {
    /// Bind 127.0.0.1:port (0 picks a free port) and start serving.
    pub fn start(host: Arc<Mutex<dyn ControlHost>>, port: u16) -> CoreResult<ControlServer> {
        let listener = TcpListener::bind(("127.0.0.1", port)).map_err(|e| CoreError::Transport(format!("控制口无法监听 127.0.0.1:{port}：{e}")))?;
        let bound = listener.local_addr().map_err(|e| CoreError::Transport(e.to_string()))?.port();
        listener.set_nonblocking(true).map_err(|e| CoreError::Transport(e.to_string()))?;
        if let Ok(mut h) = host.lock() {
            h.audit("INFO", &format!("本机控制口已开启：127.0.0.1:{bound}（仅本机）"));
        }
        let stop = Arc::new(AtomicBool::new(false));
        let stop_accept = stop.clone();
        let handle = thread::spawn(move || {
            while !stop_accept.load(Ordering::SeqCst) {
                match listener.accept() {
                    Ok((stream, _)) => {
                        let host = host.clone();
                        let stop_conn = stop_accept.clone();
                        thread::spawn(move || serve_connection(stream, host, stop_conn));
                    }
                    Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => thread::sleep(Duration::from_millis(20)),
                    Err(_) => break,
                }
            }
        });
        Ok(ControlServer { stop, handle: Some(handle), port: bound })
    }

    pub fn stop(&mut self) {
        self.stop.store(true, Ordering::SeqCst);
        if let Some(h) = self.handle.take() { let _ = h.join(); }
    }
}

impl Drop for ControlServer {
    fn drop(&mut self) { self.stop(); }
}

fn serve_connection(stream: TcpStream, host: Arc<Mutex<dyn ControlHost>>, stop: Arc<AtomicBool>) {
    let _ = stream.set_nonblocking(false);
    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
    let Ok(write_stream) = stream.try_clone() else { return; };
    let mut writer = write_stream;
    let mut reader = BufReader::new(stream);
    loop {
        if stop.load(Ordering::SeqCst) { break; }
        let mut line: Vec<u8> = Vec::new();
        match reader.read_until(b'\n', &mut line) {
            Ok(0) => break,
            Ok(_) => {
                if line.last() == Some(&b'\n') { line.pop(); }
                if line.last() == Some(&b'\r') { line.pop(); }
                let reply = match host.lock() {
                    Ok(mut h) => { let devices = h.devices(); handle_request(&mut *h, &devices, &line) }
                    Err(_) => err("control host is unavailable".into()),
                };
                let mut text = serde_json::to_string(&reply).unwrap_or_else(|_| "{}".into());
                text.push('\n');
                if writer.write_all(text.as_bytes()).is_err() || writer.flush().is_err() { break; }
            }
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock || e.kind() == std::io::ErrorKind::TimedOut => continue,
            Err(_) => break,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;

    #[derive(Default)]
    struct TestHost {
        connected: bool, read_only: bool, devices: Vec<DeviceConfig>, steps: Vec<(String, f64, f64)>, logs: Vec<String>, gas: Vec<(String, String)>,
        regs: std::collections::BTreeMap<i64, i64>, reg_calls: Vec<String>,
    }
    impl ControlHost for TestHost {
        fn is_connected(&self) -> bool { self.connected }
        fn is_read_only(&self) -> bool { self.read_only }
        fn state_devices_json(&self) -> Value {
            Value::Array(self.devices.iter().map(|d| json!({"id": d.id, "unit": d.unit_id, "online": self.connected})).collect())
        }
        fn devices(&self) -> Vec<DeviceConfig> { self.devices.clone() }
        fn audit(&mut self, level: &str, message: &str) { self.logs.push(format!("{level} {message}")); }
        fn change_gas(&mut self, device_id: &str, gas: &str) -> Result<(), String> { self.gas.push((device_id.into(), gas.into())); Ok(()) }
        fn queue_step(&mut self, device_id: &str, value: f64, hold_s: f64) -> Result<(), String> { self.steps.push((device_id.into(), value, hold_s)); Ok(()) }
        fn read_register(&mut self, device_id: &str, reg: i64) -> Result<String, String> {
            if device_id != "ch4_main" { return Err(format!("没有设备 {device_id}")); }
            self.reg_calls.push(format!("read {reg}"));
            Ok(format!("A $$R{reg}={}", self.regs.get(&reg).copied().unwrap_or(0)))
        }
        fn write_register_same(&mut self, device_id: &str, reg: i64) -> Result<crate::registers::RegisterSameResult, String> {
            let before = self.read_register(device_id, reg)?;
            let value = crate::registers::parse_register_number(&before).ok_or_else(|| "回读里没有数值".to_string())?;
            self.reg_calls.push(format!("same {reg}"));
            Ok(crate::registers::RegisterSameResult { register: reg, value: value.clone(), command: format!("A $$W{reg}={value}"), before, after: format!("A $$W{reg}={value} OK") })
        }
        fn read_units(&mut self, _device_id: &str) -> Result<String, String> { Ok("A 12.500 12.500 0 SCCM".into()) }
        fn read_table(&mut self, _device_id: &str) -> Result<String, String> { Ok("A D00 NAME | A D01 Identifier".into()) }
        fn write_register(&mut self, device_id: &str, reg: i64, value: i64, expect_current: i64) -> Result<crate::registers::RegisterWriteResult, String> {
            let before = self.read_register(device_id, reg)?;
            let digits = crate::registers::parse_register_number(&before).ok_or_else(|| "回读里没有数值".to_string())?;
            let current = crate::registers::register_current(&digits).ok_or_else(|| "回读里没有数值".to_string())?;
            if current != expect_current {
                return Err(format!("寄存器 {reg} 当前是 {current}，与声明的 {expect_current} 不符，未写入"));
            }
            self.regs.insert(reg, value);
            self.reg_calls.push(format!("write {reg} {value}"));
            Ok(crate::registers::RegisterWriteResult { register: reg, current, target: value, command: format!("A $$W{reg}={value}"), reply: format!("A $$W{reg}={value} OK"), after: format!("A $$R{reg}={value}") })
        }
    }

    /// A host that implements only the original four commands: register commands must fail explicitly.
    struct BareHost;
    impl ControlHost for BareHost {
        fn is_connected(&self) -> bool { true }
        fn is_read_only(&self) -> bool { false }
        fn state_devices_json(&self) -> Value { Value::Array(vec![]) }
        fn devices(&self) -> Vec<DeviceConfig> { vec![dev()] }
        fn audit(&mut self, _level: &str, _message: &str) {}
        fn change_gas(&mut self, _device_id: &str, _gas: &str) -> Result<(), String> { Ok(()) }
        fn queue_step(&mut self, _device_id: &str, _value: f64, _hold_s: f64) -> Result<(), String> { Ok(()) }
    }
    fn dev() -> DeviceConfig {
        DeviceConfig { id: "ch4_main".into(), unit_id: "A".into(), full_scale: 500.0, max_setpoint: 500.0, enabled: true, ..DeviceConfig::default() }
    }
    fn host() -> TestHost { TestHost { connected: true, devices: vec![dev()], ..TestHost::default() } }
    fn call(h: &mut TestHost, line: &str) -> Value { let devices = h.devices.clone(); handle_request(h, &devices, line.as_bytes()) }

    #[test]
    fn state_and_small_steps_are_accepted_with_hold_cap() {
        let mut h = host();
        let state = call(&mut h, r#"{"cmd":"state"}"#);
        assert_eq!(state["ok"], true); assert_eq!(state["connected"], true); assert_eq!(state["devices"][0]["id"], "ch4_main");
        // 10% of 500 = 50 is allowed; hold_s defaults to 30 and is clamped
        let r = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":50}"#);
        assert_eq!(r["ok"], true, "{r}"); assert_eq!(r["value"], 50.0); assert_eq!(r["auto_zero_in_s"], 30.0);
        let r = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":"12.5","hold_s":99}"#);
        assert_eq!(r["ok"], true, "{r}"); assert_eq!(r["auto_zero_in_s"], 30.0);
        let r = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":5,"hold_s":-3}"#);
        assert_eq!(r["auto_zero_in_s"], 0.0);
        let r = call(&mut h, r#"{"cmd":"zero","device":"ch4_main"}"#);
        assert_eq!(r["ok"], true, "{r}"); assert_eq!(r["value"], 0.0);
        assert_eq!(h.steps.len(), 4);
        assert_eq!(h.steps[0], ("ch4_main".into(), 50.0, 30.0));
    }

    #[test]
    fn hard_cap_and_input_validation_messages() {
        let mut h = host();
        let over_cap = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":50.1}"#);
        assert_eq!(over_cap["ok"], false);
        assert!(over_cap["error"].as_str().unwrap().contains("more than 10% of full scale"), "{over_cap}");
        let over_limit = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":600}"#);
        assert!(over_limit["error"].as_str().unwrap().contains("above limit 500.0"), "{over_limit}");
        let negative = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":-1}"#);
        assert_eq!(negative["error"], "value must be >= 0");
        let bad = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":"abc"}"#);
        assert_eq!(bad["error"], "value must be a number");
        let unknown = call(&mut h, r#"{"cmd":"set","device":"nope","value":1}"#);
        assert_eq!(unknown["error"], "unknown device 'nope'");
        let unknown_cmd = call(&mut h, r#"{"cmd":"launch"}"#);
        assert_eq!(unknown_cmd["error"], "unknown command 'launch'");
        let bad_json = call(&mut h, "{not json");
        assert!(bad_json["error"].as_str().unwrap().starts_with("invalid json"), "{bad_json}");
        assert!(h.steps.is_empty());
    }

    #[test]
    fn read_only_host_refuses_writes_and_reg_commands() {
        let mut h = host(); h.read_only = true;
        let r = call(&mut h, r#"{"cmd":"set","device":"ch4_main","value":1}"#);
        assert_eq!(r["error"], "read-only mode refuses writes");
        let z = call(&mut h, r#"{"cmd":"zero","device":"ch4_main"}"#);
        assert_eq!(z["error"], "read-only mode refuses writes");
        let g = call(&mut h, r#"{"cmd":"gas","device":"ch4_main","gas":"N2"}"#);
        assert_eq!(g["error"], "read-only mode refuses writes");
        let reg = call(&mut h, r#"{"cmd":"reg_write","device":"ch4_main","reg":1,"value":2,"expect_current":2}"#);
        assert_eq!(reg["error"], "只读安全模式：控件口写寄存器被拒绝");
        assert!(h.steps.is_empty() && h.gas.is_empty());
    }

    #[test]
    fn gas_command_and_bare_host_keeps_register_commands_explicitly_unavailable() {
        let mut h = host();
        let r = call(&mut h, r#"{"cmd":"gas","device":"ch4_main","gas":"N2"}"#);
        assert_eq!(r["ok"], true, "{r}"); assert_eq!(r["note"], "queued; watch the log for the read-back result");
        assert_eq!(h.gas, vec![("ch4_main".into(), "N2".into())]);
        assert_eq!(call(&mut h, r#"{"cmd":"gas","device":"ch4_main"}"#)["error"], "gas is required");
        // a host without a device link answers with an explicit error, never a fake value
        let mut bare = BareHost;
        let devices = bare.devices();
        let reg = handle_request(&mut bare, &devices, br#"{"cmd":"reg","device":"ch4_main","reg":3}"#);
        assert_eq!(reg["ok"], false);
        assert!(reg["error"].as_str().unwrap().contains("not available on this control host"), "{reg}");
    }

    #[test]
    fn register_commands_read_write_guard_and_audit() {
        let mut h = host();
        h.regs.insert(3, 42);
        // reg: a read-only register read with validation of the parameter
        let r = call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":3}"#);
        assert_eq!(r, json!({"ok": true, "device": "ch4_main", "register": 3, "line": "A $$R3=42"}));
        let r = call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":"7"}"#);
        assert_eq!(r["ok"], true, "a numeric string is accepted like int() in Python: {r}");
        assert_eq!(r["register"], 7);
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":"x"}"#)["error"], "reg must be an integer");
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"ch4_main"}"#)["error"], "reg must be an integer");
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":0}"#)["error"], "reg out of range");
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":1000}"#)["error"], "reg out of range");
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"ch4_main","reg":999}"#)["ok"], true);
        assert_eq!(call(&mut h, r#"{"cmd":"reg","device":"nope","reg":3}"#)["error"], "没有设备 nope");
        // reg_same: writes the value it just read back and audits it
        let same = call(&mut h, r#"{"cmd":"reg_same","device":"ch4_main","reg":3}"#);
        assert_eq!(same["ok"], true, "{same}");
        assert_eq!(same["register"], 3); assert_eq!(same["value"], "42");
        assert_eq!(same["command"], "A $$W3=42");
        assert_eq!(same["before"], "A $$R3=42");
        assert_eq!(same["after"], "A $$W3=42 OK");
        assert!(h.logs.iter().any(|l| l == "INFO 控制口：ch4_main 寄存器 3 同值写回 42（命令 A $$W3=42）"), "{:?}", h.logs);
        // ls and table: read-only answers passed through
        let ls = call(&mut h, r#"{"cmd":"ls","device":"ch4_main"}"#);
        assert_eq!(ls, json!({"ok": true, "ls": "A 12.500 12.500 0 SCCM"}));
        let table = call(&mut h, r#"{"cmd":"table","device":"ch4_main"}"#);
        assert_eq!(table, json!({"ok": true, "table": "A D00 NAME | A D01 Identifier"}));
        // reg_write: a mismatch with the declared current value aborts before writing
        let mismatch = call(&mut h, r#"{"cmd":"reg_write","device":"ch4_main","reg":3,"value":50,"expect_current":41}"#);
        assert_eq!(mismatch["ok"], false);
        assert_eq!(mismatch["error"], "寄存器 3 当前是 42，与声明的 41 不符，未写入");
        assert_eq!(h.regs.get(&3), Some(&42), "the register was not touched");
        let bad = call(&mut h, r#"{"cmd":"reg_write","device":"ch4_main","reg":3,"value":50}"#);
        assert_eq!(bad["error"], "reg, value and expect_current must be integers");
        let bad = call(&mut h, r#"{"cmd":"reg_write","device":"ch4_main","reg":3,"value":"x","expect_current":42}"#);
        assert_eq!(bad["error"], "reg, value and expect_current must be integers");
        let ok = call(&mut h, r#"{"cmd":"reg_write","device":"ch4_main","reg":3,"value":50,"expect_current":42}"#);
        assert_eq!(ok["ok"], true, "{ok}");
        assert_eq!(ok["register"], 3); assert_eq!(ok["current"], 42); assert_eq!(ok["target"], 50);
        assert_eq!(ok["command"], "A $$W3=50"); assert_eq!(ok["reply"], "A $$W3=50 OK"); assert_eq!(ok["after"], "A $$R3=50");
        assert_eq!(h.regs.get(&3), Some(&50));
        assert!(h.logs.iter().any(|l| l == "INFO 控制口：ch4_main 寄存器 3 42 → 50（命令 A $$W3=50）"), "{:?}", h.logs);
        // reg_same now echoes the new value
        let same2 = call(&mut h, r#"{"cmd":"reg_same","device":"ch4_main","reg":3}"#);
        assert_eq!(same2["value"], "50");
    }

    #[test]
    fn tcp_server_answers_lines_and_stops() {
        let shared: Arc<Mutex<dyn ControlHost>> = Arc::new(Mutex::new(host()));
        let mut server = ControlServer::start(shared.clone(), 0).expect("bind loopback");
        assert!(server.port > 0);
        let mut stream = TcpStream::connect(("127.0.0.1", server.port)).unwrap();
        stream.set_read_timeout(Some(Duration::from_secs(3))).unwrap();
        stream.write_all(b"{\"cmd\":\"state\"}\n{\"cmd\":\"set\",\"device\":\"ch4_main\",\"value\":5}\nnot json\n").unwrap();
        let mut reader = BufReader::new(stream.try_clone().unwrap());
        let mut replies: Vec<Value> = Vec::new();
        for _ in 0..3 { let mut line = String::new(); reader.read_line(&mut line).unwrap(); replies.push(serde_json::from_str(&line).unwrap()); }
        assert_eq!(replies[0]["ok"], true); assert_eq!(replies[0]["devices"][0]["unit"], "A");
        assert_eq!(replies[1]["ok"], true); assert_eq!(replies[1]["value"], 5.0);
        assert!(replies[2]["error"].as_str().unwrap().starts_with("invalid json"));
        // server bound to loopback only
        let addr = stream.local_addr().unwrap(); assert!(addr.ip().is_loopback());
        server.stop();
        let _ = stream.set_nonblocking(true);
        let mut buf = [0u8; 1];
        let _ = stream.read(&mut buf);
    }
}
