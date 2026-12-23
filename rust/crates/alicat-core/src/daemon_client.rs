//! The window's half of the I/O split (port of daemon_client.py).

use crate::error::{CoreError, CoreResult};
use crate::model::*;
use crate::stream_buffer::Sample;
use crate::bus::ScanRow;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream, ToSocketAddrs};
use std::time::Duration;

pub const DEFAULT_RPC_PORT: u16 = 8767;
pub const CONNECT_TIMEOUT_S: f64 = 3.0;
pub const CALL_TIMEOUT_S: f64 = 20.0;
pub const CONNECT_TIMEOUT_S_LONG: f64 = 240.0;
pub const PING_TIMEOUT_S: f64 = 0.6;
/// Diagnostics 链路自检 in the daemon: live transports only poll the units (about half a second per port);
/// a disconnected daemon opens the ports itself and may listen 2 s per port plus two 0.8 s polls per unit.
pub const LINK_CHECK_TIMEOUT_S: f64 = 60.0;

pub struct DaemonEngine {
    pub host: String,
    pub port: u16,
    sock: Option<TcpStream>,
    cache_snapshots: BTreeMap<String, DeviceSnapshot>,
    connected_cache: bool,
    pub read_only: bool,
    pub last_write_note: String,
    last: Option<Value>,
}

fn resolve(host: &str, port: u16) -> Option<SocketAddr> {
    if let Ok(ip) = host.parse::<std::net::IpAddr>() { return Some(SocketAddr::new(ip, port)); }
    (host, port).to_socket_addrs().ok()?.next()
}

impl DaemonEngine {
    pub fn new(host: &str, port: u16, read_only: bool) -> Self {
        Self {
            host: host.to_string(), port, sock: None, cache_snapshots: BTreeMap::new(),
            connected_cache: false, read_only, last_write_note: String::new(), last: None,
        }
    }

    pub fn from_config(cfg: &AppConfig, read_only: bool) -> Self {
        let host = if cfg.io_daemon_host.is_empty() { "127.0.0.1" } else { cfg.io_daemon_host.as_str() };
        let port = if cfg.io_daemon_port > 0 { cfg.io_daemon_port as u16 } else { DEFAULT_RPC_PORT };
        Self::new(host, port, read_only)
    }

    fn ensure(&mut self) -> CoreResult<()> {
        if self.sock.is_some() { return Ok(()); }
        let Some(addr) = resolve(&self.host, self.port) else {
            return Err(CoreError::Transport(format!("cannot resolve {}:{}", self.host, self.port)));
        };
        let sock = TcpStream::connect_timeout(&addr, Duration::from_secs_f64(CONNECT_TIMEOUT_S))
            .map_err(|e| CoreError::Transport(e.to_string()))?;
        let _ = sock.set_nodelay(true);
        let _ = sock.set_read_timeout(Some(Duration::from_secs_f64(CALL_TIMEOUT_S)));
        let _ = sock.set_write_timeout(Some(Duration::from_secs_f64(CALL_TIMEOUT_S)));
        self.sock = Some(sock);
        Ok(())
    }

    pub fn close(&mut self) {
        if let Some(sock) = self.sock.take() { let _ = sock.shutdown(std::net::Shutdown::Both); }
    }

    fn recv_exact(sock: &mut TcpStream, size: usize) -> Option<Vec<u8>> {
        let mut out = Vec::with_capacity(size);
        let mut buf = [0u8; 4096];
        while out.len() < size {
            let want = (size - out.len()).min(buf.len());
            match sock.read(&mut buf[..want]) {
                Ok(0) => return None,
                Ok(n) => out.extend_from_slice(&buf[..n]),
                Err(_) => return None,
            }
        }
        Some(out)
    }

    pub fn call(&mut self, method: &str, args: &[Value], timeout_s: f64) -> CoreResult<Value> {
        self.ensure()?;
        let payload = json!({"method": method, "args": args, "kwargs": {}});
        let body = serde_json::to_vec(&payload).map_err(|e| CoreError::Config(e.to_string()))?;
        let frame_ok: CoreResult<()> = (|| {
            let sock = self.sock.as_mut().ok_or_else(|| CoreError::Transport("daemon closed the connection".into()))?;
            let t = Duration::from_secs_f64(timeout_s.max(0.05));
            sock.set_read_timeout(Some(t)).map_err(|e| CoreError::Transport(e.to_string()))?;
            sock.set_write_timeout(Some(t)).map_err(|e| CoreError::Transport(e.to_string()))?;
            sock.write_all(&(body.len() as u32).to_be_bytes()).map_err(|e| CoreError::Transport(e.to_string()))?;
            sock.write_all(&body).map_err(|e| CoreError::Transport(e.to_string()))?;
            sock.flush().map_err(|e| CoreError::Transport(e.to_string()))?;
            let Some(header) = Self::recv_exact(sock, 4) else {
                return Err(CoreError::Transport("daemon closed the connection".into()));
            };
            let size = u32::from_be_bytes([header[0], header[1], header[2], header[3]]) as usize;
            let Some(reply_body) = Self::recv_exact(sock, size) else {
                return Err(CoreError::Transport("daemon closed the connection".into()));
            };
            let reply: Value = serde_json::from_slice(&reply_body).map_err(|e| CoreError::Transport(format!("bad reply: {e}")))?;
            if !reply.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) {
                return Err(CoreError::Transport(reply.get("error").and_then(|v| v.as_str()).unwrap_or("daemon call failed").to_string()));
            }
            self.last = Some(reply.get("result").cloned().unwrap_or(Value::Null));
            Ok(())
        })();
        frame_ok?;
        Ok(self.last.take().unwrap_or(Value::Null))
    }

    pub fn ping(&mut self, timeout_s: f64) -> bool {
        self.call("connected", &[], timeout_s).ok().and_then(|v| v.as_bool()).unwrap_or(false)
    }

    pub fn connect(&mut self) -> CoreResult<ConnectionResult> {
        let value = self.call("connect", &[], CONNECT_TIMEOUT_S_LONG)?;
        let result = match &value {
            Value::Bool(ok) => ConnectionResult {
                connected: *ok,
                message: if *ok { "由 alicatd 接管".into() } else { "连接失败".into() },
                ..ConnectionResult::default()
            },
            _ => serde_json::from_value(value).unwrap_or_default(),
        };
        self.connected_cache = result.connected;
        Ok(result)
    }

    pub fn disconnect(&mut self) -> CoreResult<()> {
        let result = self.call("disconnect", &[], CALL_TIMEOUT_S);
        self.connected_cache = false;
        result.map(|_| ())
    }

    pub fn reconnect(&mut self) -> CoreResult<ConnectionResult> {
        let value = self.call("reconnect", &[], CALL_TIMEOUT_S)?;
        Ok(serde_json::from_value(value).unwrap_or_default())
    }

    pub fn poll_all(&mut self) -> CoreResult<Vec<DeviceSnapshot>> {
        let value = self.call("poll_all", &[], CALL_TIMEOUT_S)?;
        let list: Vec<DeviceSnapshot> = serde_json::from_value(value).unwrap_or_default();
        self.cache_snapshots = list.iter().cloned().map(|s| (s.device_id.clone(), s)).collect();
        Ok(list)
    }

    pub fn snapshot_list(&mut self) -> CoreResult<Vec<DeviceSnapshot>> {
        if !self.cache_snapshots.is_empty() {
            return Ok(self.cache_snapshots.values().cloned().collect());
        }
        let value = self.call("snapshot_list", &[], CALL_TIMEOUT_S)?;
        let list: Vec<DeviceSnapshot> = serde_json::from_value(value).unwrap_or_default();
        self.cache_snapshots = list.iter().cloned().map(|s| (s.device_id.clone(), s)).collect();
        Ok(list)
    }

    pub fn snapshots(&self) -> &BTreeMap<String, DeviceSnapshot> { &self.cache_snapshots }
    pub fn connected(&self) -> bool { self.connected_cache }

    pub fn apply_condition(&mut self, condition: &Condition) -> CoreResult<ApplyResult> {
        let args = vec![serde_json::to_value(condition).map_err(|e| CoreError::Config(e.to_string()))?];
        let value = self.call("apply_condition", &args, CALL_TIMEOUT_S)?;
        Ok(serde_json::from_value(value).unwrap_or_default())
    }

    fn call_pair(&mut self, method: &str, args: &[Value]) -> CoreResult<(bool, String)> {
        let value = self.call(method, args, CALL_TIMEOUT_S)?;
        let ok = value.get(0).and_then(|v| v.as_bool()).unwrap_or(false);
        let msg = value.get(1).and_then(|v| v.as_str()).unwrap_or("").to_string();
        Ok((ok, msg))
    }

    pub fn manual_setpoint(&mut self, device_id: &str, value: f64) -> CoreResult<(bool, String)> {
        self.call_pair("manual_setpoint", &[json!(device_id), json!(value)])
    }

    pub fn shut_all(&mut self) -> CoreResult<ShutResult> {
        let value = self.call("shut_all", &[], CALL_TIMEOUT_S)?;
        Ok(serde_json::from_value(value).unwrap_or_default())
    }

    pub fn change_gas(&mut self, device_id: &str, gas: &str) -> CoreResult<(bool, String)> {
        self.call_pair("change_gas", &[json!(device_id), json!(gas)])
    }

    pub fn change_units(&mut self, device_id: &str, unit: &str) -> CoreResult<(bool, String)> {
        self.call_pair("change_units", &[json!(device_id), json!(unit)])
    }

    pub fn tare_device(&mut self, device_id: &str, confirm_zero_flow: bool, min_interval_s: f64) -> CoreResult<(bool, String)> {
        self.call_pair("tare_device", &[json!(device_id), json!(confirm_zero_flow), json!(min_interval_s)])
    }

    pub fn scan(&mut self) -> CoreResult<Vec<ScanRow>> {
        let value = self.call("scan", &[], CALL_TIMEOUT_S)?;
        Ok(serde_json::from_value(value).unwrap_or_default())
    }

    pub fn set_read_only(&mut self, value: bool) -> CoreResult<()> {
        self.read_only = value;
        self.call("set_read_only", &[json!(value)], CALL_TIMEOUT_S).map(|_| ())
    }

    pub fn tail(&mut self, device_id: &str, seconds: Option<f64>) -> CoreResult<Vec<Sample>> {
        let args = vec![json!(device_id), match seconds { Some(s) => json!(s), None => Value::Null }];
        let value = self.call("tail", &args, CALL_TIMEOUT_S)?;
        Ok(serde_json::from_value(value).unwrap_or_default())
    }

    pub fn stream_info(&mut self) -> CoreResult<Value> {
        self.call("stream", &[], CALL_TIMEOUT_S)
    }

    /// Diagnostics 链路自检, executed by the daemon on the serial transports it already owns (read-only polls).
    pub fn link_check(&mut self) -> CoreResult<Value> {
        self.call("link_check", &[], LINK_CHECK_TIMEOUT_S)
    }
}

impl Drop for DaemonEngine {
    fn drop(&mut self) { self.close(); }
}
