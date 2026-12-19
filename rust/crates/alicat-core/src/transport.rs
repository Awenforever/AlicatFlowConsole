//! Serial transport with explicit request/response serialization.
//! Port of alicat_console/transport.py using the `serialport` crate.

use crate::error::{CoreError, CoreResult};
use crate::model::PortConfig;
use serialport::{ClearBuffer, DataBits, FlowControl, Parity, SerialPort, SerialPortType, StopBits};
use std::io::{ErrorKind, Read, Write};
use std::sync::Arc;
use std::time::{Duration, Instant};

pub type RawLogger = Arc<dyn Fn(&str, &str) + Send + Sync>;

/// Only polls, VE/LV/LS and ??D*/??M*/register reads are allowed in read-only mode.
pub fn is_read_only_command(command: &str) -> bool {
    let text = command.trim().to_uppercase();
    let mut chars = text.chars();
    let Some(first) = chars.next() else { return false; };
    if !first.is_ascii_alphabetic() { return false; }
    let rest: String = chars.collect();
    if rest.is_empty() { return true; }
    if rest == "VE" || rest == "LV" || rest == "LS" || rest == "??D*" || rest == "??M*" { return true; }
    if let Some(digits) = rest.strip_prefix("$$R") {
        return (1..=3).contains(&digits.len()) && digits.chars().all(|c| c.is_ascii_digit());
    }
    false
}

#[derive(Debug, Clone, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PortInfo {
    pub device: String,
    pub description: String,
    pub hwid: String,
    pub vid: Option<u16>,
    pub pid: Option<u16>,
    pub serial_number: String,
    pub manufacturer: String,
    pub product: String,
    pub location: String,
}

/// Enumerate serial ports, flattening USB metadata the way pyserial does.
pub fn list_serial_port_info() -> Vec<PortInfo> {
    let ports = match serialport::available_ports() { Ok(p) => p, Err(_) => return Vec::new() };
    let mut out = Vec::new();
    for p in ports {
        let mut info = PortInfo { device: p.port_name.clone(), ..PortInfo::default() };
        match &p.port_type {
            SerialPortType::UsbPort(usb) => {
                info.vid = Some(usb.vid);
                info.pid = Some(usb.pid);
                info.serial_number = usb.serial_number.clone().unwrap_or_default();
                info.manufacturer = usb.manufacturer.clone().unwrap_or_default();
                info.product = usb.product.clone().unwrap_or_default();
                info.description = if !info.product.is_empty() { info.product.clone() } else { info.manufacturer.clone() };
                info.hwid = format!("USB VID:PID={:04X}:{:04X}", usb.vid, usb.pid);
            }
            SerialPortType::PciPort => {
                info.description = p.port_name.clone();
                info.hwid = "PCI".into();
            }
            SerialPortType::BluetoothPort => {
                info.description = p.port_name.clone();
                info.hwid = "BTH".into();
            }
            SerialPortType::Unknown => {
                info.description = p.port_name.clone();
            }
        }
        out.push(info);
    }
    out
}

pub fn hex4(value: Option<u16>) -> String {
    value.map(|v| format!("{v:04X}")).unwrap_or_default()
}

/// Resolve a PortConfig to a concrete COM port name.
pub fn resolve_port_name(cfg: &PortConfig) -> CoreResult<String> {
    resolve_port_name_with(cfg, &list_serial_port_info())
}

pub fn resolve_port_name_with(cfg: &PortConfig, infos: &[PortInfo]) -> CoreResult<String> {
    if !cfg.port.trim().is_empty() { return Ok(cfg.port.trim().to_string()); }
    let mut matches: Vec<&PortInfo> = Vec::new();
    for info in infos {
        if !cfg.vid.is_empty() && hex4(info.vid).to_uppercase() != cfg.vid.trim().to_uppercase() { continue; }
        if !cfg.pid.is_empty() && hex4(info.pid).to_uppercase() != cfg.pid.trim().to_uppercase() { continue; }
        if !cfg.serial_number.is_empty() && cfg.serial_number.trim() != info.serial_number.trim() { continue; }
        if !cfg.description.is_empty() {
            let hay = format!("{} {} {}", info.description, info.product, info.manufacturer).to_lowercase();
            if !hay.contains(&cfg.description.trim().to_lowercase()) { continue; }
        }
        matches.push(info);
    }
    if matches.len() == 1 { return Ok(matches[0].device.clone()); }
    if matches.is_empty() {
        let available = if infos.is_empty() {
            "无".to_string()
        } else {
            infos.iter().map(|i| format!("{} ({})", i.device, i.description)).collect::<Vec<_>>().join(", ")
        };
        return Err(CoreError::PortNotFound(format!("串口 {} 找不到匹配设备；当前可用端口：{}", cfg.id, available)));
    }
    let names = matches.iter().map(|m| m.device.clone()).collect::<Vec<_>>().join(", ");
    Err(CoreError::PortNotFound(format!("串口 {} 匹配到多个设备（{}）；请填写明确的 COM 口或 USB 序列号。", cfg.id, names)))
}

pub struct SerialTransport {
    pub cfg: PortConfig,
    pub raw_logger: Option<RawLogger>,
    pub read_only: bool,
    port: Option<Box<dyn SerialPort>>,
    pub resolved_port: String,
    pub last_error: String,
    pub stray_bytes: u64,
}

impl SerialTransport {
    pub fn new(cfg: PortConfig, raw_logger: Option<RawLogger>, read_only: bool) -> Self {
        Self {
            cfg, raw_logger, read_only, port: None, resolved_port: String::new(),
            last_error: String::new(), stray_bytes: 0,
        }
    }

    pub fn is_open(&self) -> bool { self.port.is_some() }

    fn log(&self, direction: &str, text: &str) {
        if let Some(logger) = &self.raw_logger {
            let _ = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| logger(direction, text)));
        }
    }

    pub fn open(&mut self) -> CoreResult<()> {
        if self.is_open() { return Ok(()); }
        let name = resolve_port_name(&self.cfg)?;
        self.resolved_port = name.clone();
        let baud = if self.cfg.baud > 0 { self.cfg.baud as u32 } else { 19200 };
        let builder = serialport::new(&name, baud)
            .data_bits(DataBits::Eight)
            .parity(Parity::None)
            .stop_bits(StopBits::One)
            .flow_control(FlowControl::None)
            .timeout(Duration::from_millis(20));
        match builder.open() {
            Ok(port) => self.port = Some(port),
            Err(exc) => {
                let text = exc.to_string();
                let lowered = text.to_lowercase();
                if lowered.contains("access is denied") || text.contains("拒绝访问") || lowered.contains("permissionerror") {
                    return Err(CoreError::PortBusy(format!("{name} 被其他程序占用。请关闭 FlowVision、PuTTY 或其他串口程序。")));
                }
                return Err(CoreError::Transport(format!("打开 {name} 失败：{text}")));
            }
        }
        self.log("OPEN", &format!("{name} @ {} 8N1", self.cfg.baud));
        std::thread::sleep(Duration::from_millis(50));
        if let Some(port) = self.port.as_mut() {
            let _ = port.clear(ClearBuffer::Input);
            let _ = port.clear(ClearBuffer::Output);
        }
        Ok(())
    }

    pub fn close(&mut self) {
        if let Some(port) = self.port.as_mut() {
            let _ = port.clear(ClearBuffer::Input);
        }
        self.port = None;
    }

    /// Drop stray bytes before a frame's own unit letter.
    pub fn resync_line(line: &str, unit: &str) -> (String, bool) {
        if line.is_empty() || unit.is_empty() { return (line.to_string(), false); }
        if line.starts_with(unit) { return (line.to_string(), false); }
        let mut search_from = 0usize;
        while let Some(rel) = line[search_from..].find(unit) {
            let index = search_from + rel;
            let tail = &line[index..];
            let mut tail_chars = tail.chars();
            let _ = tail_chars.next();
            if let Some(second) = tail_chars.next() {
                if second == ' ' || second == '+' || second == '-' {
                    return (tail.to_string(), true);
                }
            }
            search_from = index + unit.len();
            if search_from >= line.len() { break; }
        }
        (line.to_string(), false)
    }

    fn read_line(&mut self, timeout_s: f64) -> CoreResult<String> {
        let deadline = Instant::now() + Duration::from_secs_f64(timeout_s);
        let mut data: Vec<u8> = Vec::new();
        let mut saw_terminator = false;
        let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
        let mut byte = [0u8; 1];
        while Instant::now() < deadline {
            match port.read(&mut byte) {
                Ok(0) => continue,
                Ok(_) => {
                    data.push(byte[0]);
                    if byte[0] == b'\r' || byte[0] == b'\n' { saw_terminator = true; break; }
                    if data.len() > 2048 { return Err(CoreError::Transport("响应过长，疑似串口噪声或错误设备".into())); }
                }
                Err(e) if e.kind() == ErrorKind::TimedOut || e.kind() == ErrorKind::WouldBlock => continue,
                Err(e) => return Err(CoreError::Transport(format!("读取串口失败：{e}"))),
            }
        }
        if data.is_empty() {
            return Err(CoreError::Transport(format!("等待响应超时（{timeout_s:.2}s）")));
        }
        if !saw_terminator {
            let _ = port.clear(ClearBuffer::Input);
            return Err(CoreError::Transport(format!("响应不完整（收到 {} 字节但没有结束符）", data.len())));
        }
        if port.bytes_to_read().unwrap_or(0) > 0 {
            let mut extra = [0u8; 1];
            if let Ok(1) = port.read(&mut extra) {
                if extra[0] != b'\n' && extra[0] != b'\r' {
                    let text = format!("<unexpected byte after terminator: {:?}>", extra[0]);
                    self.log("RX", &text);
                }
            }
        }
        Ok(String::from_utf8_lossy(&data).trim().to_string())
    }

    /// Single read-only probe that keeps the port open on a timeout.
    pub fn probe(&mut self, command: &str, timeout_ms: i64) -> CoreResult<Option<String>> {
        if self.read_only && !is_read_only_command(command) {
            return Err(CoreError::ReadOnlyViolation(format!("只读安全模式禁止写入命令：{command:?}。")));
        }
        let timeout_s = (timeout_ms as f64 / 1000.0).max(0.05);
        if !self.is_open() {
            if let Err(e) = self.open() { self.last_error = e.to_string(); return Ok(None); }
        }
        let result = self.probe_inner(command, timeout_s);
        match result {
            Ok(v) => Ok(Some(v)),
            Err(e) => {
                self.last_error = e.to_string();
                if let Some(port) = self.port.as_mut() { let _ = port.clear(ClearBuffer::Input); }
                Ok(None)
            }
        }
    }

    fn probe_inner(&mut self, command: &str, timeout_s: f64) -> CoreResult<String> {
        let payload = format!("{command}\r");
        {
            let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
            port.clear(ClearBuffer::Input).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.write_all(payload.as_bytes()).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.flush().map_err(|e| CoreError::Transport(e.to_string()))?;
        }
        self.read_line(timeout_s)
    }

    /// Read a multi-line answer (the ??D* capability table).
    pub fn transact_lines(&mut self, command: &str, timeout_ms: Option<i64>, max_lines: usize, quiet_ms: i64) -> CoreResult<Vec<String>> {
        if self.read_only && !is_read_only_command(command) {
            return Err(CoreError::ReadOnlyViolation(format!("只读安全模式禁止写入命令：{command:?}。")));
        }
        let timeout_s = (timeout_ms.unwrap_or(self.cfg.timeout_ms) as f64 / 1000.0).max(0.05);
        let quiet_s = (quiet_ms as f64 / 1000.0).max(0.02);
        if !self.is_open() { self.open()?; }
        let result = self.transact_lines_inner(command, timeout_s, quiet_s, max_lines);
        match result {
            Ok(v) => Ok(v),
            Err(e) => {
                self.last_error = e.to_string();
                Err(CoreError::Transport(format!("命令 {command:?} 失败：{e}")))
            }
        }
    }

    fn transact_lines_inner(&mut self, command: &str, timeout_s: f64, quiet_s: f64, max_lines: usize) -> CoreResult<Vec<String>> {
        let payload = format!("{command}\r");
        {
            let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
            port.clear(ClearBuffer::Input).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.write_all(payload.as_bytes()).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.flush().map_err(|e| CoreError::Transport(e.to_string()))?;
        }
        self.log("TX", command);
        let mut buf: Vec<u8> = Vec::new();
        let started = Instant::now();
        let mut last_rx = started;
        loop {
            let waiting = {
                let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
                port.bytes_to_read().unwrap_or(0) as usize
            };
            if waiting > 0 {
                let mut chunk = vec![0u8; waiting.min(4096)];
                let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
                if let Ok(n) = port.read(&mut chunk) {
                    buf.extend_from_slice(&chunk[..n]);
                    last_rx = Instant::now();
                    if buf.len() > 65536 { return Err(CoreError::Transport("数据表响应过长，疑似串口噪声".into())); }
                }
                continue;
            }
            let now = Instant::now();
            if !buf.is_empty() && now.duration_since(last_rx).as_secs_f64() >= quiet_s { break; }
            if buf.is_empty() && now.duration_since(started).as_secs_f64() >= timeout_s {
                return Err(CoreError::Transport(format!("等待响应超时（{timeout_s:.2}s）")));
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        let text = String::from_utf8_lossy(&buf).to_string();
        let cleaned: String = text.chars().map(|c| {
            let code = c as u32;
            if code <= 0x08 || code == 0x0B || code == 0x0C || (0x0E..=0x1F).contains(&code) || code == 0x7F { ' ' } else { c }
        }).collect();
        let mut lines: Vec<String> = cleaned.split(['\r', '\n'])
            .map(|row| row.split_whitespace().collect::<Vec<_>>().join(" "))
            .filter(|row| !row.is_empty())
            .collect();
        if lines.is_empty() { return Err(CoreError::Transport("设备返回空响应".into())); }
        for row in &lines { self.log("RX", row); }
        lines.truncate(max_lines);
        Ok(lines)
    }

    pub fn transact(&mut self, command: &str, timeout_ms: Option<i64>, retries: Option<i64>) -> CoreResult<String> {
        if self.read_only && !is_read_only_command(command) {
            return Err(CoreError::ReadOnlyViolation(format!("只读安全模式禁止写入命令：{command:?}。只允许轮询、VE/LV/LS 和 ??D*/??M* 查询。")));
        }
        let timeout_s = (timeout_ms.unwrap_or(self.cfg.timeout_ms) as f64 / 1000.0).max(0.05);
        let attempts = (retries.unwrap_or(self.cfg.retries)).max(0) + 1;
        let unit = command.chars().next().map(|c| c.to_uppercase().collect::<String>()).unwrap_or_default();
        let mut last_exc = String::new();
        for attempt in 1..=attempts {
            match self.transact_once(command, timeout_s, &unit) {
                Ok(v) => return Ok(v),
                Err(e) => {
                    last_exc = e.to_string();
                    self.last_error = last_exc.clone();
                    self.close();
                    if attempt < attempts { std::thread::sleep(Duration::from_millis(80 * attempt as u64)); }
                }
            }
        }
        Err(CoreError::Transport(format!("命令 {command:?} 失败：{last_exc}")))
    }

    fn transact_once(&mut self, command: &str, timeout_s: f64, unit: &str) -> CoreResult<String> {
        if !self.is_open() { self.open()?; }
        let payload = format!("{command}\r");
        {
            let Some(port) = self.port.as_mut() else { return Err(CoreError::Transport("串口未打开".into())); };
            port.clear(ClearBuffer::Input).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.write_all(payload.as_bytes()).map_err(|e| CoreError::Transport(e.to_string()))?;
            port.flush().map_err(|e| CoreError::Transport(e.to_string()))?;
        }
        self.log("TX", command);
        let response = self.read_line(timeout_s)?;
        self.log("RX", &response);
        if response.is_empty() { return Err(CoreError::Transport("空响应".into())); }
        let (repaired, changed) = Self::resync_line(&response, unit);
        if changed {
            self.log("RX", &format!("<re-aligned on {unit}: {repaired}>"));
            self.stray_bytes += 1;
        }
        Ok(repaired)
    }
}
