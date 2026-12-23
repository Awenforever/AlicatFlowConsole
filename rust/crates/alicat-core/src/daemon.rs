//! Headless I/O daemon: owns the serial bus so the UI cannot take it down.
//! Port of alicat_console/daemon.py. RPC framing is 4-byte big-endian length + JSON
//! (the Python version used pickle; JSON is the documented Rust-rewrite change).

use crate::bus::{AlicatBus, FlowBus};
use crate::config::load_config;
use crate::engine::Engine;
use crate::error::{CoreError, CoreResult};
use crate::model::*;
use crate::simulator::SimulatorBus;
use crate::stream_buffer::{wall_now, StreamBuffer};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

pub const DEFAULT_PORT: u16 = 8766;
pub const CLIENT_TIMEOUT_S: f64 = 3.0;
pub const POLL_INTERVAL_S: f64 = 0.2;

pub const ALLOWED: [&str; 20] = [
    "connect", "disconnect", "reconnect", "poll_all", "snapshot_list",
    "snapshots", "connected", "read_only", "apply_condition",
    "manual_setpoint", "shut_all", "change_gas", "change_units",
    "tare_device", "scan", "set_read_only", "last_write_note",
    "stream", "tail", "link_check",
];

/// Small, stable view of a device reading (no data tables).
pub fn snapshot_dict(snap: &DeviceSnapshot) -> Value {
    json!({
        "id": snap.device_id,
        "unit": snap.unit_id,
        "online": snap.online,
        "setpoint": snap.setpoint,
        "mass_flow": snap.mass_flow,
        "volumetric_flow": snap.volumetric_flow,
        "pressure": snap.pressure,
        "temperature": snap.temperature,
        "gas": snap.gas,
        "status": snap.status,
        "error": snap.error,
        "latency_ms": snap.latency_ms,
        "total": snap.total,
    })
}

fn error_type_name(e: &CoreError) -> &'static str {
    match e {
        CoreError::Transport(_) => "TransportError",
        CoreError::PortBusy(_) => "PortBusyError",
        CoreError::PortNotFound(_) => "PortNotFoundError",
        CoreError::ReadOnlyViolation(_) => "ReadOnlyViolation",
        CoreError::Protocol(_) => "ProtocolError",
        CoreError::UnitMismatch(_) => "UnitMismatchError",
        CoreError::DeviceRejected(_) => "DeviceRejectedError",
        CoreError::FrameNoise(_) => "FrameNoiseError",
        CoreError::Config(_) => "ConfigError",
    }
}

pub struct IoDaemon {
    pub cfg: AppConfig,
    pub engine: Arc<Mutex<Engine>>,
    pub host: String,
    pub port: u16,
    pub rpc_port: u16,
    rpc_wanted: Option<u16>,
    pub client_timeout_s: f64,
    pub poll_interval_s: f64,
    pub read_only: bool,
    pub stream: Arc<Mutex<StreamBuffer>>,
    pub last_state: Arc<Mutex<BTreeMap<String, Value>>>,
    pub stop: Arc<AtomicBool>,
    pub safe_stopped: Arc<AtomicBool>,
    had_client: Arc<AtomicBool>,
    client_seen: Arc<Mutex<Instant>>,
    client: Arc<Mutex<Option<(u64, TcpStream)>>>,
    rpc_conns: Arc<Mutex<BTreeMap<u64, TcpStream>>>,
    rpc_busy: Arc<AtomicBool>,
    next_conn_id: Arc<AtomicU64>,
    pub events: Arc<Mutex<Vec<(f64, String)>>>,
    threads: Vec<JoinHandle<()>>,
}

fn lock<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

impl IoDaemon {
    /// Direct safe-stop (used by tests and tools; the client path is shutdown RPC).
    pub fn safe_stop(&self, reason: &str) { DaemonShared::from(self).safe_stop(reason); }
    pub fn resume(&self) { DaemonShared::from(self).resume(); }

    pub fn new(cfg: AppConfig, bus: Box<dyn FlowBus>, host: &str, port: u16,
               rpc_port: Option<u16>, client_timeout_s: f64, poll_interval_s: f64,
               read_only: bool) -> Self {
        let mut engine = Engine::new(cfg.clone(), bus);
        if read_only { engine.set_read_only(true); }
        let window = cfg.ui_trend_window_s;
        Self {
            cfg, engine: Arc::new(Mutex::new(engine)), host: host.to_string(), port, rpc_port: 0, rpc_wanted: rpc_port,
            client_timeout_s, poll_interval_s, read_only,
            stream: Arc::new(Mutex::new(StreamBuffer::new(window, 20000))),
            last_state: Arc::new(Mutex::new(BTreeMap::new())),
            stop: Arc::new(AtomicBool::new(false)),
            safe_stopped: Arc::new(AtomicBool::new(false)),
            had_client: Arc::new(AtomicBool::new(false)),
            client_seen: Arc::new(Mutex::new(Instant::now())),
            client: Arc::new(Mutex::new(None)),
            rpc_conns: Arc::new(Mutex::new(BTreeMap::new())),
            rpc_busy: Arc::new(AtomicBool::new(false)),
            next_conn_id: Arc::new(AtomicU64::new(1)),
            events: Arc::new(Mutex::new(Vec::new())),
            threads: Vec::new(),
        }
    }

    pub fn start(&mut self) -> CoreResult<()> {
        {
            let mut eng = lock(&self.engine);
            eng.bus.connect()?;
        }
        let server = TcpListener::bind((self.host.as_str(), self.port)).map_err(|e| CoreError::Transport(format!("bind status port: {e}")))?;
        self.port = server.local_addr().map_err(|e| CoreError::Transport(e.to_string()))?.port();
        server.set_nonblocking(true).map_err(|e| CoreError::Transport(e.to_string()))?;
        let wanted: u16 = self.rpc_port_wanted().unwrap_or(self.port.saturating_add(1));
        let rpc = match TcpListener::bind((self.host.as_str(), wanted)) {
            Ok(l) => l,
            Err(_) => TcpListener::bind((self.host.as_str(), 0)).map_err(|e| CoreError::Transport(format!("bind rpc port: {e}")))?,
        };
        rpc.set_nonblocking(true).map_err(|e| CoreError::Transport(e.to_string()))?;
        self.rpc_port = rpc.local_addr().map_err(|e| CoreError::Transport(e.to_string()))?.port();
        let me = Arc::new(DaemonShared::from(&*self));
        let t_accept = thread::spawn(move || me.serve_control(server));
        let me2 = Arc::new(DaemonShared::from(&*self));
        let t_rpc = thread::spawn(move || me2.serve_rpc(rpc));
        let me3 = Arc::new(DaemonShared::from(&*self));
        let t_poll = thread::spawn(move || me3.poll_loop());
        self.threads = vec![t_accept, t_rpc, t_poll];
        Ok(())
    }

    fn rpc_port_wanted(&self) -> Option<u16> {
        // stored in rpc_port field before start? Use a separate member via port+1 default.
        self.rpc_wanted
    }

    pub fn stop(&mut self) {
        self.stop.store(true, Ordering::SeqCst);
        {
            let mut client = lock(&self.client);
            if let Some((_, sock)) = client.take() { let _ = sock.shutdown(std::net::Shutdown::Both); }
        }
        {
            let mut conns = lock(&self.rpc_conns);
            for (_, sock) in conns.iter() { let _ = sock.shutdown(std::net::Shutdown::Both); }
            conns.clear();
        }
        for handle in self.threads.drain(..) { let _ = handle.join(); }
    }
}

/// Shared state captured by daemon threads.
struct DaemonShared {
    cfg: AppConfig,
    engine: Arc<Mutex<Engine>>,
    host: String,
    port: u16,
    client_timeout_s: f64,
    poll_interval_s: f64,
    read_only: bool,
    stream: Arc<Mutex<StreamBuffer>>,
    last_state: Arc<Mutex<BTreeMap<String, Value>>>,
    stop: Arc<AtomicBool>,
    safe_stopped: Arc<AtomicBool>,
    had_client: Arc<AtomicBool>,
    client_seen: Arc<Mutex<Instant>>,
    client: Arc<Mutex<Option<(u64, TcpStream)>>>,
    rpc_conns: Arc<Mutex<BTreeMap<u64, TcpStream>>>,
    rpc_busy: Arc<AtomicBool>,
    next_conn_id: Arc<AtomicU64>,
    events: Arc<Mutex<Vec<(f64, String)>>>,
}

impl From<&IoDaemon> for DaemonShared {
    fn from(d: &IoDaemon) -> Self {
        Self {
            cfg: d.cfg.clone(), engine: d.engine.clone(), host: d.host.clone(), port: d.port,
            client_timeout_s: d.client_timeout_s, poll_interval_s: d.poll_interval_s, read_only: d.read_only,
            stream: d.stream.clone(), last_state: d.last_state.clone(), stop: d.stop.clone(),
            safe_stopped: d.safe_stopped.clone(), had_client: d.had_client.clone(),
            client_seen: d.client_seen.clone(), client: d.client.clone(), rpc_conns: d.rpc_conns.clone(),
            rpc_busy: d.rpc_busy.clone(), next_conn_id: d.next_conn_id.clone(), events: d.events.clone(),
        }
    }
}

impl DaemonShared {
    fn note(&self, text: &str) {
        lock(&self.events).push((wall_now(), text.to_string()));
    }

    pub fn resume(&self) {
        self.safe_stopped.store(false, Ordering::SeqCst);
        self.note("resumed by client");
    }

    pub fn safe_stop(&self, reason: &str) {
        if self.read_only {
            self.note(&format!("safe stop skipped in read-only mode ({reason})"));
            return;
        }
        if self.cfg.crash_policy == "keep" {
            self.note(&format!("window lost ({reason}); policy keep: devices untouched"));
            self.had_client.store(false, Ordering::SeqCst);
            return;
        }
        for device in self.cfg.devices.iter().filter(|d| d.enabled) {
            let result: CoreResult<()> = (|| {
                let mut eng = lock(&self.engine);
                eng.bus.shut_device(device)?;
                eng.bus.hold_closed(device)?;
                Ok(())
            })();
            if let Err(exc) = result {
                self.note(&format!("{}: safe stop failed: {exc}", device.unit_id));
            }
        }
        self.safe_stopped.store(true, Ordering::SeqCst);
        self.note(&format!("safe stop: {reason}"));
    }

    // -------------------------------------------------------------- control socket
    fn serve_control(self: Arc<Self>, server: TcpListener) {
        while !self.stop.load(Ordering::SeqCst) {
            match server.accept() {
                Ok((conn, _)) => { let _ = conn.set_nonblocking(false); self.attach(conn); }
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => thread::sleep(Duration::from_millis(20)),
                Err(_) => break,
            }
        }
    }

    fn attach(self: &Arc<Self>, mut conn: TcpStream) {
        let _ = conn.set_nodelay(true);
        let _ = conn.set_read_timeout(Some(Duration::from_millis(200)));
        let id = self.next_conn_id.fetch_add(1, Ordering::SeqCst);
        let reader_clone = conn.try_clone().ok();
        {
            let mut slot = lock(&self.client);
            if let Some((_, old)) = slot.take() { let _ = old.shutdown(std::net::Shutdown::Both); }
            *slot = reader_clone.map(|c| (id, c));
        }
        *lock(&self.client_seen) = Instant::now();
        let devices: Vec<String> = self.cfg.devices.iter().map(|d| d.unit_id.clone()).collect();
        let hello = json!({"type": "hello", "port": self.port, "devices": devices});
        let this = self.clone();
        thread::spawn(move || {
            this.send_json(&mut conn, &hello);
            this.read_client(conn, id);
        });
    }

    fn send_json(&self, conn: &mut TcpStream, payload: &Value) {
        let mut line = serde_json::to_string(payload).unwrap_or_else(|_| "{}".into());
        line.push('\n');
        let _ = conn.write_all(line.as_bytes());
        let _ = conn.flush();
    }

    fn read_client(self: Arc<Self>, mut conn: TcpStream, id: u64) {
        let mut buffer: Vec<u8> = Vec::new();
        let mut chunk = [0u8; 4096];
        while !self.stop.load(Ordering::SeqCst) {
            match conn.read(&mut chunk) {
                Ok(0) => break,
                Ok(n) => {
                    buffer.extend_from_slice(&chunk[..n]);
                    while let Some(pos) = buffer.iter().position(|&b| b == b'\n') {
                        let line: Vec<u8> = buffer.drain(..=pos).collect();
                        let text = String::from_utf8_lossy(&line[..line.len().saturating_sub(1)]).to_string();
                        match serde_json::from_str::<Value>(&text) {
                            Ok(message) => self.handle(&mut conn, &message),
                            Err(_) => self.send_json(&mut conn, &json!({"type": "error", "message": "bad json"})),
                        }
                    }
                }
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock || e.kind() == std::io::ErrorKind::TimedOut => continue,
                Err(_) => break,
            }
        }
        let mut slot = lock(&self.client);
        if slot.as_ref().map(|(cid, _)| *cid == id).unwrap_or(false) { *slot = None; }
    }

    fn device(&self, device_id: &str) -> Option<DeviceConfig> {
        self.cfg.devices.iter().find(|d| d.id == device_id).cloned()
    }

    fn handle(&self, conn: &mut TcpStream, message: &Value) {
        let cmd = message.get("cmd").and_then(|v| v.as_str()).unwrap_or("").to_lowercase();
        *lock(&self.client_seen) = Instant::now();
        match cmd.as_str() {
            "hello" | "ping" => {
                self.resume();
                self.send_json(conn, &json!({"type": "hello", "safe_stopped": self.safe_stopped.load(Ordering::SeqCst)}));
            }
            "state" => {
                let devices: Vec<Value> = lock(&self.last_state).values().cloned().collect();
                self.send_json(conn, &json!({"type": "state", "devices": devices, "safe_stopped": self.safe_stopped.load(Ordering::SeqCst)}));
            }
            "zero_all" => {
                self.safe_stop("zero_all by client");
                self.send_json(conn, &json!({"type": "ack", "cmd": cmd}));
            }
            "hold_all" => {
                let mut eng = lock(&self.engine);
                for device in self.cfg.devices.iter().filter(|d| d.enabled) {
                    let _ = eng.bus.hold_closed(device);
                }
                drop(eng);
                self.send_json(conn, &json!({"type": "ack", "cmd": cmd}));
            }
            "set" => {
                let Some(device) = message.get("device").and_then(|v| v.as_str()).and_then(|id| self.device(id)) else {
                    self.send_json(conn, &json!({"type": "error", "message": "unknown device"}));
                    return;
                };
                if self.safe_stopped.load(Ordering::SeqCst) {
                    self.send_json(conn, &json!({"type": "error", "message": "safe stop active; resume first"}));
                    return;
                }
                let value = match message.get("value") {
                    Some(Value::Number(n)) => n.as_f64(),
                    Some(Value::String(s)) => s.trim().parse::<f64>().ok(),
                    _ => None,
                };
                let Some(value) = value else {
                    self.send_json(conn, &json!({"type": "error", "message": "bad value"}));
                    return;
                };
                let mut eng = lock(&self.engine);
                match eng.bus.set_setpoint(&device, value) {
                    Ok(frame) => self.send_json(conn, &json!({"type": "ack", "cmd": cmd, "setpoint": frame.setpoint()})),
                    Err(exc) => self.send_json(conn, &json!({"type": "error", "message": exc.to_string()})),
                }
            }
            "stop" => {
                self.send_json(conn, &json!({"type": "ack", "cmd": cmd}));
                self.stop.store(true, Ordering::SeqCst);
            }
            _ => { self.send_json(conn, &json!({"type": "error", "message": "unknown command"})); }
        }
    }

    // -------------------------------------------------------------- rpc socket
    fn serve_rpc(self: Arc<Self>, server: TcpListener) {
        while !self.stop.load(Ordering::SeqCst) {
            match server.accept() {
                Ok((conn, _)) => {
                    let _ = conn.set_nonblocking(false);
                    let _ = conn.set_nodelay(true);
                    let _ = conn.set_read_timeout(Some(Duration::from_millis(100)));
                    let id = self.next_conn_id.fetch_add(1, Ordering::SeqCst);
                    if let Ok(clone) = conn.try_clone() {
                        lock(&self.rpc_conns).insert(id, clone);
                    }
                    let this = self.clone();
                    thread::spawn(move || this.rpc_session(conn, id));
                }
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => thread::sleep(Duration::from_millis(20)),
                Err(_) => break,
            }
        }
    }

    fn recv_exact(&self, conn: &mut TcpStream, size: usize) -> Option<Vec<u8>> {
        let mut out = Vec::with_capacity(size);
        let mut buf = [0u8; 4096];
        while out.len() < size {
            let want = (size - out.len()).min(buf.len());
            match conn.read(&mut buf[..want]) {
                Ok(0) => return None,
                Ok(n) => out.extend_from_slice(&buf[..n]),
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock || e.kind() == std::io::ErrorKind::TimedOut => {
                    if self.stop.load(Ordering::SeqCst) { return None; }
                    continue;
                }
                Err(_) => return None,
            }
        }
        Some(out)
    }

    fn rpc_reply(conn: &mut TcpStream, payload: &Value) {
        let body = match serde_json::to_vec(payload) { Ok(b) => b, Err(_) => return };
        let len = (body.len() as u32).to_be_bytes();
        let _ = conn.write_all(&len);
        let _ = conn.write_all(&body);
        let _ = conn.flush();
    }

    fn rpc_session(self: Arc<Self>, mut conn: TcpStream, id: u64) {
        while !self.stop.load(Ordering::SeqCst) {
            let Some(header) = self.recv_exact(&mut conn, 4) else { break; };
            let size = u32::from_be_bytes([header[0], header[1], header[2], header[3]]) as usize;
            if size > 64 * 1024 * 1024 { break; }
            let Some(body) = self.recv_exact(&mut conn, size) else { break; };
            let request: Value = match serde_json::from_slice(&body) {
                Ok(v) => v,
                Err(_) => { Self::rpc_reply(&mut conn, &json!({"ok": false, "error": "bad request"})); continue; }
            };
            let reply = self.dispatch(&request);
            Self::rpc_reply(&mut conn, &reply);
        }
        lock(&self.rpc_conns).remove(&id);
        let _ = conn.shutdown(std::net::Shutdown::Both);
    }

    pub fn dispatch(&self, request: &Value) -> Value {
        let method = request.get("method").and_then(|v| v.as_str()).unwrap_or("").to_string();
        *lock(&self.client_seen) = Instant::now();
        if self.safe_stopped.load(Ordering::SeqCst) {
            self.resume();
        }
        let args: Vec<Value> = request.get("args").and_then(|v| v.as_array()).cloned().unwrap_or_default();
        if method == "shutdown" {
            self.safe_stop("shutdown by client");
            self.stop.store(true, Ordering::SeqCst);
            return json!({"ok": true, "result": true});
        }
        if method.starts_with('_') || !ALLOWED.contains(&method.as_str()) {
            return json!({"ok": false, "error": format!("method not allowed: {method}")});
        }
        if method == "tail" {
            let device_id = args.first().and_then(|v| v.as_str()).unwrap_or("");
            let seconds = args.get(1).and_then(|v| v.as_f64());
            let samples = lock(&self.stream).tail(device_id, seconds);
            return json!({"ok": true, "result": samples});
        }
        if method == "stream" {
            let stream = lock(&self.stream);
            return json!({"ok": true, "result": {"window_s": stream.window_s, "max_per_device": stream.max_per_device, "devices": stream.devices()}});
        }
        self.rpc_busy.store(true, Ordering::SeqCst);
        let result: CoreResult<Value> = (|| {
            let mut eng = lock(&self.engine);
            let arg_str = |i: usize| args.get(i).and_then(|v| v.as_str()).unwrap_or("").to_string();
            match method.as_str() {
                "connect" => serde_json::to_value(eng.connect()).map_err(|e| CoreError::Config(e.to_string())),
                "disconnect" => { eng.disconnect(); Ok(Value::Null) }
                "reconnect" => serde_json::to_value(eng.reconnect()).map_err(|e| CoreError::Config(e.to_string())),
                "poll_all" => serde_json::to_value(eng.poll_all()).map_err(|e| CoreError::Config(e.to_string())),
                "snapshot_list" => serde_json::to_value(eng.snapshot_list()).map_err(|e| CoreError::Config(e.to_string())),
                "snapshots" => serde_json::to_value(&eng.snapshots).map_err(|e| CoreError::Config(e.to_string())),
                "connected" => Ok(json!(eng.connected)),
                "read_only" => Ok(json!(eng.read_only)),
                "apply_condition" => {
                    let cond: Condition = serde_json::from_value(args.first().cloned().unwrap_or(Value::Null))
                        .map_err(|e| CoreError::Config(format!("bad condition: {e}")))?;
                    serde_json::to_value(eng.apply_condition(&cond)).map_err(|e| CoreError::Config(e.to_string()))
                }
                "manual_setpoint" => {
                    let value = args.get(1).and_then(|v| v.as_f64()).unwrap_or(f64::NAN);
                    let (ok, msg) = eng.manual_setpoint(&arg_str(0), value);
                    Ok(json!([ok, msg]))
                }
                "shut_all" => serde_json::to_value(eng.shut_all()).map_err(|e| CoreError::Config(e.to_string())),
                "change_gas" => { let (ok, msg) = eng.change_gas(&arg_str(0), &arg_str(1)); Ok(json!([ok, msg])) }
                "change_units" => { let (ok, msg) = eng.change_units(&arg_str(0), &arg_str(1)); Ok(json!([ok, msg])) }
                "tare_device" => {
                    let confirm = args.get(1).and_then(|v| v.as_bool()).unwrap_or(false);
                    let min_interval = args.get(2).and_then(|v| v.as_f64()).unwrap_or(600.0);
                    let (ok, msg) = eng.tare_device(&arg_str(0), confirm, min_interval);
                    Ok(json!([ok, msg]))
                }
                "scan" => serde_json::to_value(eng.scan()).map_err(|e| CoreError::Config(e.to_string())),
                "set_read_only" => { eng.set_read_only(args.first().and_then(|v| v.as_bool()).unwrap_or(false)); Ok(Value::Null) }
                "last_write_note" => Ok(json!("")),
                "link_check" => {
                    // Diagnostics 链路自检 runs inside the process that owns the serial ports. The window uses
                    // the daemon's live transports here just like Python's main_window._live_transports hands
                    // them to LinkCheckThread ("The self test runs inside this process, which already owns the
                    // ports; hand it the live transports so it reports the real link instead of 拒绝访问"):
                    // reopening COM3/COM4 from the window while alicatd polls them fails with Access Denied.
                    // Only the poll loop is paused for the duration (rpc_busy) and no state is written.
                    let Engine { cfg, bus, .. } = &mut *eng;
                    let live = bus.as_any_mut().downcast_mut::<AlicatBus>().map(|b| &mut b.transports);
                    Ok(crate::linkcheck::link_check(cfg, live))
                }
                other => Err(CoreError::Transport(format!("method not allowed: {other}"))),
            }
        })();
        self.rpc_busy.store(false, Ordering::SeqCst);
        match result {
            Ok(value) => json!({"ok": true, "result": value}),
            Err(exc) => json!({"ok": false, "error": exc.to_string(), "type": error_type_name(&exc)}),
        }
    }

    // -------------------------------------------------------------- poll loop
    fn poll_loop(self: Arc<Self>) {
        let mut last_poll: Option<Instant> = None;
        while !self.stop.load(Ordering::SeqCst) {
            if self.rpc_busy.load(Ordering::SeqCst) {
                thread::sleep(Duration::from_millis(50));
                continue;
            }
            let now = Instant::now();
            let due = last_poll.map(|t| now.duration_since(t).as_secs_f64() >= self.poll_interval_s).unwrap_or(true);
            if due {
                last_poll = Some(now);
                let snaps = {
                    let mut eng = lock(&self.engine);
                    let _ = eng.poll_all();
                    eng.snapshot_list()
                };
                {
                    let mut stream = lock(&self.stream);
                    for snap in &snaps { stream.append_now(&snap.device_id, snap); }
                }
                let map: BTreeMap<String, Value> = snaps.iter().map(|s| (s.device_id.clone(), snapshot_dict(s))).collect();
                *lock(&self.last_state) = map;
            }
            self.watch_client();
            thread::sleep(Duration::from_millis(50));
        }
    }

    fn watch_client(&self) {
        let has_client = {
            let client = lock(&self.client);
            let conns = lock(&self.rpc_conns);
            client.is_some() || !conns.is_empty()
        };
        if has_client { self.had_client.store(true, Ordering::SeqCst); }
        if !self.had_client.load(Ordering::SeqCst) || self.safe_stopped.load(Ordering::SeqCst) { return; }
        if !has_client {
            self.safe_stop("client disconnected");
            return;
        }
        let seen = *lock(&self.client_seen);
        if seen.elapsed().as_secs_f64() > self.client_timeout_s {
            self.safe_stop(&format!("client silent for {:.0}s", self.client_timeout_s));
        }
    }
}

/// Run the daemon process loop (CLI --daemon).
pub fn main_loop(config: Option<&Path>, demo: bool, read_only: bool, port: u16, poll_ms: i64) -> i32 {
    let cfg = match load_config(config) {
        Ok(c) => c,
        Err(e) => { eprintln!("{e}"); return 1; }
    };
    let bus: Box<dyn FlowBus> = if demo {
        match SimulatorBus::new(&cfg.devices, 0.012, read_only, 0.0) {
            Ok(b) => Box::new(b),
            Err(e) => { eprintln!("{e}"); return 1; }
        }
    } else {
        // Pick the bus by port protocol (bus_select): ModbusBus when every enabled-device port speaks modbus.
        crate::bus_select::make_bus(cfg.clone(), read_only, None)
    };
    let mut daemon = IoDaemon::new(cfg, bus, "127.0.0.1", port, None, CLIENT_TIMEOUT_S,
        (poll_ms.max(20) as f64) / 1000.0, read_only);
    if let Err(e) = daemon.start() {
        eprintln!("alicatd 启动失败：{e}");
        return 1;
    }
    println!("alicatd listening on 127.0.0.1:{} (rpc {})", daemon.port, daemon.rpc_port);
    let _ = std::io::stdout().flush();
    let stop = daemon.stop.clone();
    while !stop.load(Ordering::SeqCst) {
        thread::sleep(Duration::from_millis(200));
    }
    daemon.stop();
    0
}
