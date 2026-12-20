//! Real hardware bus: one transport per COM port, one device map.
//! Port of alicat_console/bus.py.

use crate::error::{CoreError, CoreResult};
use crate::gases::gas_id;
use crate::model::{AppConfig, DeviceConfig, Frame};
use crate::protocol::*;
use crate::transport::{RawLogger, SerialTransport};
use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

#[derive(Debug, Clone, Default)]
pub struct InfoRead {
    pub firmware: String,
    pub control: String,
    pub setpoint: String,
    pub manufacturer: String,
    pub supported: BTreeMap<String, bool>,
    pub errors: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ScanRow {
    pub port_id: String,
    pub port: String,
    pub unit_id: String,
    pub raw: String,
}

/// Bus-level raw logger: (port_id, direction, text).
pub type BusLogger = Arc<dyn Fn(&str, &str, &str) + Send + Sync>;

pub struct AlicatBus {
    pub cfg: AppConfig,
    pub raw_logger: Option<BusLogger>,
    pub read_only: bool,
    pub transports: BTreeMap<String, SerialTransport>,
    pub port_names: BTreeMap<String, String>,
    pub port_errors: BTreeMap<String, String>,
    pub connected: bool,
    pub last_write_note: String,
    streaming: BTreeSet<String>,
}

impl AlicatBus {
    pub fn new(cfg: AppConfig, raw_logger: Option<BusLogger>, read_only: bool) -> Self {
        Self {
            cfg, raw_logger, read_only, transports: BTreeMap::new(), port_names: BTreeMap::new(),
            port_errors: BTreeMap::new(), connected: false, last_write_note: String::new(),
            streaming: BTreeSet::new(),
        }
    }

    pub fn connect(&mut self) -> CoreResult<()> {
        if self.connected { return Ok(()); }
        let used_ports: BTreeSet<String> = self.cfg.devices.iter().filter(|d| d.enabled).map(|d| d.port_id.clone()).collect();
        if used_ports.is_empty() { return Err(CoreError::Transport("没有启用的设备/串口。".into())); }
        self.transports.clear();
        self.port_names.clear();
        self.port_errors.clear();
        for port_id in used_ports {
            let Some(port_cfg) = self.cfg.ports.iter().find(|p| p.id == port_id).cloned() else {
                self.port_errors.insert(port_id.clone(), format!("设备引用了不存在的串口 {port_id}"));
                continue;
            };
            let sink: Option<RawLogger> = self.raw_logger.as_ref().map(|logger| {
                let logger = logger.clone();
                let pid = port_id.clone();
                Arc::new(move |direction: &str, text: &str| logger(&pid, direction, text)) as RawLogger
            });
            let mut transport = SerialTransport::new(port_cfg, sink, self.read_only);
            let open_result = transport.open();
            match open_result {
                Ok(()) => { self.port_names.insert(port_id.clone(), transport.resolved_port.clone()); }
                Err(e) => { self.port_errors.insert(port_id.clone(), e.to_string()); }
            }
            self.transports.insert(port_id, transport);
        }
        self.connected = true;
        Ok(())
    }

    fn check_write(&self) -> CoreResult<()> {
        if self.read_only {
            return Err(CoreError::ReadOnlyViolation("只读安全模式：禁止修改流量、阀门或设备设置。".into()));
        }
        Ok(())
    }

    pub fn disconnect(&mut self) {
        for transport in self.transports.values_mut() { transport.close(); }
        self.transports.clear();
        self.port_names.clear();
        self.connected = false;
    }

    fn transport_mut(&mut self, device: &DeviceConfig) -> CoreResult<&mut SerialTransport> {
        if !self.connected { return Err(CoreError::Transport("尚未连接".into())); }
        let id = device.id.clone();
        let port_id = device.port_id.clone();
        self.transports.get_mut(&port_id).ok_or_else(|| CoreError::Transport(format!("设备 {id} 的串口未打开")))
    }

    /// Flip the write latch on the live link.
    pub fn set_read_only(&mut self, flag: bool) {
        self.read_only = flag;
        for transport in self.transports.values_mut() { transport.read_only = flag; }
    }

    pub fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        let command = build_poll(&device.unit_id);
        let mut last_exc: Option<CoreError> = None;
        for _ in 0..3 {
            let line = {
                let t = self.transport_mut(device)?;
                t.transact(&command, None, Some(0))?
            };
            match parse_frame(&line, Some(&device.unit_id), device.setpoint_index) {
                Ok(frame) => return Ok(frame),
                Err(e) if e.is_protocol() => { last_exc = Some(e); continue; }
                Err(e) => return Err(e),
            }
        }
        Err(last_exc.unwrap_or_else(|| CoreError::Transport("轮询失败".into())))
    }

    /// Refuse a value the device cannot physically take (last gate before bytes leave).
    pub fn guard_setpoint(&self, device: &DeviceConfig, value: f64) -> CoreResult<()> {
        let full_scale = device.full_scale;
        let max_setpoint = device.max_setpoint;
        let limit = if max_setpoint > 0.0 { full_scale.min(max_setpoint) } else { full_scale };
        if full_scale <= 0.0 || limit <= 0.0 {
            return Err(CoreError::Transport(format!("{}: 满量程/最大设定未确认（{}, {}），拒绝写入", device.label, full_scale, max_setpoint)));
        }
        if !value.is_finite() || value < 0.0 {
            return Err(CoreError::Transport(format!("{}: 设定值 {} 不是非负有限数，拒绝写入", device.label, value)));
        }
        if value > limit + 1e-9 {
            return Err(CoreError::Transport(format!("{}: 设定值 {} 超出 0–{} {}，拒绝写入", device.label, crate::util::format_g(value, 6), limit, device.unit)));
        }
        Ok(())
    }

    pub fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame> {
        self.check_write()?;
        self.guard_setpoint(device, value)?;
        let command = if device.setpoint_mode.trim().to_lowercase() == "counts" {
            let counts_fs = if device.setpoint_counts != 0.0 { device.setpoint_counts } else { 64000.0 };
            build_setpoint_counts(&device.unit_id, value, device.full_scale, counts_fs)?
        } else {
            build_setpoint(&device.unit_id, value, device.decimals)
        };
        if !self.transports.contains_key(&device.port_id) {
            let _ = self.transport_mut(device)?;
        }
        let result = {
            let t = self.transport_mut(device)?;
            t.transact(&command, None, Some(0))
        };
        let parsed = match result {
            Ok(line) => parse_frame(&line, Some(&device.unit_id), device.setpoint_index),
            Err(e) => Err(e),
        };
        match parsed {
            Ok(frame) => Ok(frame),
            Err(exc) => {
                let frame = {
                    let poll = build_poll(&device.unit_id);
                    let t = self.transport_mut(device)?;
                    let line = t.transact(&poll, None, Some(0))?;
                    parse_frame(&line, Some(&device.unit_id), device.setpoint_index)?
                };
                let settled = frame.setpoint();
                if let Some(settled) = settled {
                    let tolerance = (value.abs() * 0.02).max(10f64.powi(-(device.decimals as i32)));
                    if (settled - value).abs() <= tolerance {
                        self.last_write_note = format!("回包损坏（{exc}），回读设定值 {settled} 已生效，未重发");
                        return Ok(frame);
                    }
                }
                Err(CoreError::Transport(format!("设定值写入未确认：回读 {:?}，期望 {:?}；未重发", settled, value)))
            }
        }
    }

    /// Change the calibrated gas and prove it took by reading the frame.
    pub fn set_gas(&mut self, device: &DeviceConfig, gas_name: &str) -> CoreResult<Frame> {
        self.check_write()?;
        let gas = gas_name.trim();
        let Some(identifier) = gas_id(gas) else {
            return Err(CoreError::Transport(format!("{gas:?} 不在气体表里，无法写入")));
        };
        let register = device.gas_register;
        if register <= 0 {
            return Err(CoreError::Transport(format!("{}: 未配置气体寄存器，拒绝写入", device.label)));
        }
        let command = build_register_write(&device.unit_id, register, identifier);
        {
            let transport = self.transport_mut(device)?;
            transport.transact(&command, None, Some(0))?;
        }
        let frame = self.poll_device(device)?;
        if !frame.gas.is_empty() && frame.gas.trim().to_uppercase() != gas.to_uppercase() {
            return Err(CoreError::Transport(format!("{}: 写入 {}({}) 后回读为 {:?}，气体未生效", device.label, gas, identifier, frame.gas)));
        }
        Ok(frame)
    }

    pub fn shut_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let command = build_shut(&device.unit_id, &device.setpoint_mode, Some(device.full_scale))?;
        let line = { let t = self.transport_mut(device)?; t.transact(&command, None, None)? };
        parse_frame(&line, Some(&device.unit_id), device.setpoint_index)
    }

    pub fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let command = build_hold_closed(&device.unit_id);
        let line = { let t = self.transport_mut(device)?; t.transact(&command, None, None)? };
        parse_frame(&line, Some(&device.unit_id), device.setpoint_index)
    }

    pub fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let command = build_cancel_hold(&device.unit_id);
        let line = { let t = self.transport_mut(device)?; t.transact(&command, None, None)? };
        parse_frame(&line, Some(&device.unit_id), device.setpoint_index)
    }

    /// No Alicat unit accepts a unit write; display units are software-only.
    pub fn set_units(&mut self, _device: &DeviceConfig, _unit: &str) -> CoreResult<String> {
        Err(CoreError::Transport("设备不支持写单位：所有机型都没有单位写入命令；软件里的单位只是显示/换算，下发值始终按设备单位换算。".into()))
    }

    /// Put one unit into streaming mode (danger tier, always restored).
    pub fn start_stream(&mut self, device: &DeviceConfig) -> CoreResult<()> {
        self.check_write()?;
        let command = format!("{}@=@", device.unit_id);
        { let t = self.transport_mut(device)?; t.transact(&command, None, Some(0))?; }
        self.streaming.insert(device.id.clone());
        Ok(())
    }

    /// Restore the unit id after streaming; safe to call twice.
    pub fn stop_stream(&mut self, device: &DeviceConfig) -> CoreResult<()> {
        self.check_write()?;
        let command = format!("@@={}", device.unit_id);
        let mut last_err: Option<CoreError> = None;
        for _ in 0..2 {
            let result = {
                let t = self.transport_mut(device);
                match t { Ok(t) => t.transact(&command, None, Some(0)), Err(e) => Err(e) }
            };
            match result { Ok(_) => { last_err = None; break; } Err(e) => last_err = Some(e) }
        }
        self.streaming.remove(&device.id);
        if let Some(e) = last_err { return Err(e); }
        Ok(())
    }

    pub fn streaming_devices(&self) -> BTreeSet<String> { self.streaming.clone() }

    /// Decide whether this unit takes a text setpoint or a raw count (VE probe is read-only).
    pub fn detect_setpoint_dialect(&mut self, device: &DeviceConfig) -> String {
        let reply = {
            let cmd = build_firmware(&device.unit_id);
            let t = self.transport_mut(device);
            match t { Ok(t) => t.transact(&cmd, None, Some(0)), Err(_) => return "counts".into() }
        };
        let Ok(reply) = reply else { return "counts".into(); };
        let text = reply.trim();
        if text.is_empty() || text.starts_with('?') { return "counts".into(); }
        if text.chars().any(|c| c.is_ascii_digit()) { "text".into() } else { "counts".into() }
    }

    /// Ask VE / LV / LS for identity; never stall on a firmware that lacks them.
    pub fn read_info(&mut self, device: &DeviceConfig, timeout_ms: i64) -> InfoRead {
        let mut out = InfoRead::default();
        let commands = [
            ("firmware", build_firmware(&device.unit_id)),
            ("control", build_control_variable(&device.unit_id)),
            ("setpoint", build_setpoint_query(&device.unit_id)),
        ];
        for (key, command) in commands {
            let answer = {
                let t = self.transport_mut(device);
                match t { Ok(t) => t.transact(&command, Some(timeout_ms), Some(0)), Err(e) => Err(e) }
            };
            match answer {
                Ok(text) => {
                    let supported = !text.trim().is_empty();
                    match key {
                        "firmware" => out.firmware = text,
                        "control" => out.control = text,
                        "setpoint" => out.setpoint = text,
                        _ => {}
                    }
                    out.supported.insert(key.into(), supported);
                }
                Err(e) => {
                    out.supported.insert(key.into(), false);
                    out.errors.insert(key.into(), e.to_string());
                }
            }
        }
        out
    }

    /// Send the zero/tare command; the engine owns every precondition.
    pub fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String> {
        self.check_write()?;
        let command = build_tare(&device.unit_id);
        let t = self.transport_mut(device)?;
        t.transact(&command, Some(1500), Some(0))
    }

    /// Read the ??M* nameplate block (model, serial, firmware).
    pub fn read_manufacturer(&mut self, device: &DeviceConfig, timeout_ms: i64) -> CoreResult<Vec<String>> {
        let command = build_manufacturer(&device.unit_id);
        let t = self.transport_mut(device)?;
        t.transact_lines(&command, Some(timeout_ms), 12, 200)
    }

    /// Fetch the ??D* capability table (multi-line) for one device.
    pub fn read_data_table(&mut self, device: &DeviceConfig, timeout_ms: i64) -> CoreResult<Vec<String>> {
        let command = build_data_frame_query(&device.unit_id);
        let t = self.transport_mut(device)?;
        t.transact_lines(&command, Some(timeout_ms), 44, 260)
    }

    /// Poll A-Z on every open port and report raw responses (read-only).
    pub fn scan(&mut self) -> Vec<ScanRow> {
        let mut found = Vec::new();
        let port_ids: Vec<String> = self.transports.keys().cloned().collect();
        for port_id in port_ids {
            for letter in 'A'..='Z' {
                let unit = letter.to_string();
                let outcome = self.transports.get_mut(&port_id).and_then(|t| {
                    let port = t.resolved_port.clone();
                    match t.transact(&unit, Some(180), Some(0)) {
                        Ok(line) => Some((port, line)),
                        Err(_) => None,
                    }
                });
                if let Some((port, line)) = outcome {
                    found.push(ScanRow { port_id: port_id.clone(), port, unit_id: unit, raw: line });
                }
            }
        }
        found
    }
}

/// Engine-facing bus interface: implemented by AlicatBus (real serial) and SimulatorBus.
pub trait FlowBus: Send {
    fn connect(&mut self) -> CoreResult<()>;
    fn disconnect(&mut self);
    fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame>;
    fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame>;
    fn shut_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame>;
    fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame>;
    fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame>;
    fn set_gas(&mut self, device: &DeviceConfig, gas_name: &str) -> CoreResult<Frame>;
    fn set_units(&mut self, device: &DeviceConfig, unit: &str) -> CoreResult<String>;
    fn detect_setpoint_dialect(&mut self, device: &DeviceConfig) -> String;
    fn read_info(&mut self, device: &DeviceConfig) -> CoreResult<InfoRead>;
    fn read_data_table(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>>;
    fn read_manufacturer(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>>;
    fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String>;
    fn set_read_only(&mut self, flag: bool);
    fn take_write_note(&mut self) -> String;
    fn port_names(&self) -> BTreeMap<String, String> { BTreeMap::new() }
    fn port_errors(&self) -> BTreeMap<String, String> { BTreeMap::new() }
    fn scan(&mut self) -> Vec<ScanRow> { Vec::new() }
    /// Raw text exchange for diagnostic / control-port commands (register read/write, LS, ??D*).
    /// Buses that cannot expose raw exchanges return an error instead of guessing.
    fn raw_transact(&mut self, device: &DeviceConfig, command: &str, timeout_ms: Option<i64>, max_lines: usize) -> CoreResult<Vec<String>> {
        let _ = (device, command, timeout_ms, max_lines);
        Err(CoreError::Transport("该总线不支持原始命令交换".into()))
    }
    fn as_any_mut(&mut self) -> &mut dyn std::any::Any;
}

impl FlowBus for AlicatBus {
    fn connect(&mut self) -> CoreResult<()> { AlicatBus::connect(self) }
    fn disconnect(&mut self) { AlicatBus::disconnect(self) }
    fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { AlicatBus::poll_device(self, device) }
    fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame> { AlicatBus::set_setpoint(self, device, value) }
    fn shut_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { AlicatBus::shut_device(self, device) }
    fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { AlicatBus::hold_closed(self, device) }
    fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { AlicatBus::cancel_hold(self, device) }
    fn set_gas(&mut self, device: &DeviceConfig, gas_name: &str) -> CoreResult<Frame> { AlicatBus::set_gas(self, device, gas_name) }
    fn set_units(&mut self, device: &DeviceConfig, unit: &str) -> CoreResult<String> { AlicatBus::set_units(self, device, unit) }
    fn detect_setpoint_dialect(&mut self, device: &DeviceConfig) -> String { AlicatBus::detect_setpoint_dialect(self, device) }
    fn read_info(&mut self, device: &DeviceConfig) -> CoreResult<InfoRead> { Ok(AlicatBus::read_info(self, device, 320)) }
    fn read_data_table(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>> { AlicatBus::read_data_table(self, device, 1200) }
    fn read_manufacturer(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>> { AlicatBus::read_manufacturer(self, device, 1200) }
    fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String> { AlicatBus::tare_device(self, device) }
    fn set_read_only(&mut self, flag: bool) { AlicatBus::set_read_only(self, flag) }
    fn take_write_note(&mut self) -> String { let note = self.last_write_note.clone(); self.last_write_note.clear(); note }
    fn port_names(&self) -> BTreeMap<String, String> { self.port_names.clone() }
    fn port_errors(&self) -> BTreeMap<String, String> { self.port_errors.clone() }
    fn raw_transact(&mut self, device: &DeviceConfig, command: &str, timeout_ms: Option<i64>, max_lines: usize) -> CoreResult<Vec<String>> {
        let t = self.transport_mut(device)?;
        if max_lines <= 1 {
            let line = t.transact(command, timeout_ms, Some(0))?;
            Ok(vec![line])
        } else {
            // same family of parameters the ??D* table uses: give the meter time to finish
            t.transact_lines(command, Some(timeout_ms.unwrap_or(900)), max_lines, 200)
        }
    }
    fn scan(&mut self) -> Vec<ScanRow> { AlicatBus::scan(self) }
    fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
}

