//! Bring the I/O daemon up before the window tries to use it (port of daemon_boot.py).
//! The RPC frame format is 4-byte big-endian length + JSON, matching daemon.rs.

use crate::config::{active_config_path, app_data_dir, save_config};
use crate::error::{CoreError, CoreResult};
use crate::model::AppConfig;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
use std::net::{IpAddr, SocketAddr, TcpStream, ToSocketAddrs};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::{LazyLock, Mutex};
use std::time::{Duration, Instant};

#[cfg(windows)]
const DETACHED_PROCESS: u32 = 0x00000008;
#[cfg(windows)]
const CREATE_NEW_PROCESS_GROUP: u32 = 0x00000200;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

fn resolve(host: &str, port: u16) -> Option<SocketAddr> {
    if let Ok(ip) = host.parse::<IpAddr>() { return Some(SocketAddr::new(ip, port)); }
    (host, port).to_socket_addrs().ok()?.next()
}

pub fn daemon_reachable(host: &str, port: u16, timeout_s: f64) -> bool {
    let Some(addr) = resolve(host, port) else { return false; };
    let t = Duration::from_secs_f64(timeout_s.max(0.05));
    match TcpStream::connect_timeout(&addr, t) {
        Ok(stream) => { let _ = stream.shutdown(std::net::Shutdown::Both); true }
        Err(_) => false,
    }
}

static MONO_START: LazyLock<Instant> = LazyLock::new(Instant::now);
static REACH: LazyLock<Mutex<BTreeMap<(String, u16), (f64, bool)>>> = LazyLock::new(|| Mutex::new(BTreeMap::new()));
static REACH_BUSY: LazyLock<Mutex<BTreeSet<(String, u16)>>> = LazyLock::new(|| Mutex::new(BTreeSet::new()));

fn mono_now() -> f64 { MONO_START.elapsed().as_secs_f64() }

/// Liveness for the UI thread: never blocks, refreshes in the background.
pub fn daemon_reachable_cached(host: &str, port: u16, max_age: f64, timeout: f64) -> bool {
    let key = (host.to_string(), port);
    let now = mono_now();
    let seen = REACH.lock().unwrap_or_else(|e| e.into_inner()).get(&key).copied();
    if let Some((stamp, reachable)) = seen {
        if now - stamp < max_age { return reachable; }
    }
    let start_probe = {
        let mut busy = REACH_BUSY.lock().unwrap_or_else(|e| e.into_inner());
        if busy.contains(&key) { false } else { busy.insert(key.clone()); true }
    };
    if start_probe {
        let h = host.to_string();
        std::thread::spawn(move || {
            let ok = daemon_reachable(&h, port, timeout);
            REACH.lock().unwrap_or_else(|e| e.into_inner()).insert((h.clone(), port), (mono_now(), ok));
            REACH_BUSY.lock().unwrap_or_else(|e| e.into_inner()).remove(&(h, port));
        });
    }
    seen.map(|(_, reachable)| reachable).unwrap_or(false)
}

/// Start the daemon so its RPC port equals the configured port (main = port - 1).
pub fn daemon_command(port: u16, config_path: Option<&Path>) -> Vec<String> {
    let exe = std::env::current_exe().unwrap_or_else(|_| PathBuf::from("AlicatFlowConsole.exe"));
    let mut command = vec![exe.to_string_lossy().to_string(), "--daemon".into(), "--daemon-port".into()];
    command.push(port.saturating_sub(1).max(1).to_string());
    if let Some(path) = config_path {
        command.push("--config".into());
        command.push(path.to_string_lossy().to_string());
    }
    command
}

fn cfg_host_port(cfg: &AppConfig) -> (String, u16) {
    let host = if cfg.io_daemon_host.is_empty() { "127.0.0.1".to_string() } else { cfg.io_daemon_host.clone() };
    let port = if cfg.io_daemon_port > 0 { cfg.io_daemon_port as u16 } else { 8767 };
    (host, port)
}

/// Return True when a daemon is answering; start one if needed.
pub fn ensure_daemon(cfg: &AppConfig, log: &mut dyn FnMut(&str), wait_s: f64, config_path: Option<&Path>) -> bool {
    let (host, port) = cfg_host_port(cfg);
    let active = active_config_path();
    let cfg_path = config_path.map(|p| p.to_path_buf()).or(active);
    if daemon_reachable(&host, port, 0.25) { return true; }
    let args = daemon_command(port, cfg_path.as_deref());
    let exe = &args[0];
    let mut cmd = Command::new(exe);
    cmd.args(&args[1..]);
    let exe_path = PathBuf::from(exe);
    let cwd = exe_path.parent().map(|p| p.to_path_buf()).unwrap_or_else(|| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")));
    cmd.current_dir(cwd).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW);
    }
    match cmd.spawn() {
        Ok(_child) => {
            log(&format!("守护进程未运行，已在后台启动 alicatd（端口 {port}）。"));
        }
        Err(exc) => {
            log(&format!("守护进程启动失败：{exc}；本次回退为窗口直连串口。"));
            return false;
        }
    }
    let deadline = Instant::now() + Duration::from_secs_f64(wait_s.max(1.0));
    while Instant::now() < deadline {
        if daemon_reachable(&host, port, 0.3) { return true; }
        std::thread::sleep(Duration::from_millis(150));
    }
    log("守护进程在限定时间内没有应答；本次回退为窗口直连串口。");
    false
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

/// One length-prefixed JSON RPC call (matches DaemonEngine).
pub fn rpc_call(host: &str, port: u16, request: &Value, timeout_s: f64) -> CoreResult<Value> {
    let Some(addr) = resolve(host, port) else { return Err(CoreError::Transport(format!("cannot resolve {host}:{port}"))); };
    let t = Duration::from_secs_f64(timeout_s.max(0.05));
    let mut sock = TcpStream::connect_timeout(&addr, t).map_err(|e| CoreError::Transport(e.to_string()))?;
    let _ = sock.set_read_timeout(Some(t));
    let _ = sock.set_write_timeout(Some(t));
    let body = serde_json::to_vec(request).map_err(|e| CoreError::Config(e.to_string()))?;
    sock.write_all(&(body.len() as u32).to_be_bytes()).map_err(|e| CoreError::Transport(e.to_string()))?;
    sock.write_all(&body).map_err(|e| CoreError::Transport(e.to_string()))?;
    let _ = sock.flush();
    let Some(header) = recv_exact(&mut sock, 4) else { return Ok(json!({})); };
    let size = u32::from_be_bytes([header[0], header[1], header[2], header[3]]) as usize;
    let Some(reply) = recv_exact(&mut sock, size) else { return Ok(json!({})); };
    Ok(serde_json::from_slice(&reply).unwrap_or_else(|_| json!({})))
}

/// Safely stop a running daemon: zero/hold devices, then exit it.
pub fn stop_daemon(cfg: &AppConfig, log: &mut dyn FnMut(&str), wait_s: f64) -> bool {
    let (host, port) = cfg_host_port(cfg);
    if !daemon_reachable(&host, port, 0.25) { return true; }
    let request = json!({"method": "shutdown", "args": [], "kwargs": {}});
    if let Err(exc) = rpc_call(&host, port, &request, 3.0) {
        log(&format!("关闭守护进程失败：{exc}"));
        return false;
    }
    let deadline = Instant::now() + Duration::from_secs_f64(wait_s.max(1.0));
    while Instant::now() < deadline {
        if !daemon_reachable(&host, port, 0.25) {
            log("守护进程已安全归零并退出。");
            return true;
        }
        std::thread::sleep(Duration::from_millis(100));
    }
    log("守护进程未在限定时间内退出。");
    false
}

/// Stable digest of the ports and devices a daemon serves for a profile.
pub fn config_fingerprint(cfg: &AppConfig) -> String {
    let payload = json!({"ports": cfg.ports, "devices": cfg.devices});
    let blob = serde_json::to_string(&payload).unwrap_or_default();
    let mut hasher = Sha256::new();
    hasher.update(blob.as_bytes());
    let digest = hasher.finalize();
    digest.iter().map(|b| format!("{b:02x}")).collect::<String>()
}

/// Stop a daemon that holds an old profile, then start one for this config.
pub fn restart_daemon(cfg: &AppConfig, log: &mut dyn FnMut(&str), wait_s: f64, config_path: Option<&Path>) -> bool {
    let (host, port) = cfg_host_port(cfg);
    if daemon_reachable(&host, port, 0.25) {
        if !stop_daemon(cfg, log, wait_s) {
            log("旧守护进程未能停止；本次回退为窗口直连串口。");
            return false;
        }
    }
    ensure_daemon(cfg, log, wait_s, config_path)
}

/// What must happen before the window may talk to a daemon for this profile.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DaemonPrep { Ensure, PersistAndRestart }

fn default_profile_file() -> PathBuf { app_data_dir().join("daemon_profile.json") }

fn read_profile_fingerprint(path: &Path) -> Option<String> {
    let text = std::fs::read_to_string(path).ok()?;
    let value: Value = serde_json::from_str(&text).ok()?;
    value.get("fingerprint").and_then(|v| v.as_str()).map(|s| s.to_string())
}

/// Compare the stored daemon profile fingerprint with this config's fingerprint.
/// A missing profile file also counts as "changed" (unknown daemon profile).
pub fn daemon_profile_action(cfg: &AppConfig, profile_file: Option<&Path>) -> DaemonPrep {
    let path = profile_file.map(|p| p.to_path_buf()).unwrap_or_else(default_profile_file);
    let stored = read_profile_fingerprint(&path);
    if stored.as_deref() == Some(config_fingerprint(cfg).as_str()) { DaemonPrep::Ensure } else { DaemonPrep::PersistAndRestart }
}

fn write_profile_fingerprint(path: &Path, cfg: &AppConfig) -> std::io::Result<()> {
    if let Some(parent) = path.parent() { std::fs::create_dir_all(parent)?; }
    let payload = json!({
        "fingerprint": config_fingerprint(cfg),
        "profile_name": cfg.profile_name,
        "io_daemon_host": cfg.io_daemon_host,
        "io_daemon_port": cfg.io_daemon_port,
    });
    std::fs::write(path, serde_json::to_vec_pretty(&payload).unwrap_or_default())
}

/// Prepare the daemon for a window connect. Returns true when the daemon is answering
/// (use the RPC client) and false when the window should use its direct serial engine.
/// Order is fixed: persist the config first, restart a daemon holding an old profile,
/// write the new fingerprint; on any failure fall back to a direct serial link.
pub fn prepare_daemon_for_connect(cfg: &AppConfig, config_path: Option<&Path>, profile_file: Option<&Path>, log: &mut dyn FnMut(&str)) -> bool {
    if !cfg.io_daemon {
        log("IO 守护进程已关闭：窗口直连串口。");
        return false;
    }
    let (host, port) = cfg_host_port(cfg);
    let profile = profile_file.map(|p| p.to_path_buf()).unwrap_or_else(default_profile_file);
    match daemon_profile_action(cfg, Some(&profile)) {
        DaemonPrep::Ensure => {
            if daemon_reachable(&host, port, 0.25) { return true; }
            ensure_daemon(cfg, log, 6.0, config_path)
        }
        DaemonPrep::PersistAndRestart => {
            if let Err(exc) = save_config(cfg, config_path) {
                log(&format!("保存配置失败：{exc}；本次回退为窗口直连串口。"));
                return false;
            }
            let was_running = daemon_reachable(&host, port, 0.25);
            let ok = if was_running { restart_daemon(cfg, log, 6.0, config_path) } else { ensure_daemon(cfg, log, 6.0, config_path) };
            if !ok {
                // daemon_boot.restart_daemon/ensure_daemon already logged the specific reason (ending with 本次回退为窗口直连串口。)
                return false;
            }
            // main_window._prepare_daemon_for_connect: if ok and the fingerprint changed → INFO line after the restart logs.
            if was_running { log("配置已变更：守护进程已按新配置重启。"); }
            if let Err(exc) = write_profile_fingerprint(&profile, cfg) { log(&format!("写入守护进程配置指纹失败：{exc}")); }
            true
        }
    }
}
