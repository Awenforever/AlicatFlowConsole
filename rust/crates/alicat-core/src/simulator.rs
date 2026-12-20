//! In-process Alicat simulator used by demo mode and tests (port of simulator.py).

use crate::bus::{FlowBus, InfoRead, ScanRow};
use crate::error::{CoreError, CoreResult};
use crate::model::{DeviceConfig, Frame};
use crate::protocol::*;
use crate::units::{fps_target, ASCII_MASS_UNIT_IDS};
use crate::util::format_g;
use std::collections::BTreeMap;
use std::time::{Duration, Instant};

pub struct FakeDevice {
    pub cfg: DeviceConfig,
    pub unit_label: String,
    pub pressure: f64,
    pub temperature: f64,
    pub volumetric: f64,
    pub mass: f64,
    pub setpoint: f64,
    pub gas: String,
    pub online: bool,
    pub hold_closed: bool,
    pub status: Vec<String>,
    pub firmware: String,
    pub control_variable: i64,
    pub fail_commands: i64,
    pub supply_factor: f64,
    pub latency_s: f64,
    pub anomaly_rate: f64,
    /// Simulated EEPROM-style register file for $$R / $$W commands (control-port register tools).
    pub registers: BTreeMap<i64, i64>,
    rng_state: u64,
    excursion_factor: f64,
    excursion_target: f64,
    excursion_until: Option<Instant>,
    last_frame_t: Option<Instant>,
}

impl FakeDevice {
    pub fn new(cfg: DeviceConfig, latency_s: f64, anomaly_rate: f64) -> Self {
        let configured = cfg.unit.trim().to_uppercase();
        let unit_label = if configured.is_empty() { "SCCM".to_string() } else { configured };
        let gas = if cfg.gas.is_empty() { "Air".to_string() } else { cfg.gas.clone() };
        let seed = cfg.unit_id.bytes().fold(0x9E3779B97F4A7C15u64, |acc, b| acc.wrapping_mul(131).wrapping_add(b as u64));
        Self {
            cfg, unit_label, pressure: 101.3, temperature: 24.0, volumetric: 0.0, mass: 0.0,
            setpoint: 0.0, gas, online: true, hold_closed: false, status: Vec::new(),
            firmware: "10v05".into(), control_variable: 37, fail_commands: 0, supply_factor: 1.0,
            latency_s, anomaly_rate, registers: BTreeMap::new(), rng_state: seed | 1, excursion_factor: 1.0,
            excursion_target: 1.0, excursion_until: None, last_frame_t: None,
        }
    }

    fn rng_f64(&mut self) -> f64 {
        self.rng_state = self.rng_state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((self.rng_state >> 11) as f64) / ((1u64 << 53) as f64)
    }

    fn rng_range(&mut self, lo: f64, hi: f64) -> f64 { lo + (hi - lo) * self.rng_f64() }

    fn check(&mut self) -> CoreResult<()> {
        if !self.online { return Err(CoreError::Transport(format!("模拟设备 {} 离线", self.cfg.unit_id))); }
        if self.fail_commands > 0 {
            self.fail_commands -= 1;
            return Err(CoreError::Transport(format!("模拟设备 {} 超时/丢包", self.cfg.unit_id)));
        }
        if self.latency_s > 0.0 { std::thread::sleep(Duration::from_secs_f64(self.latency_s)); }
        Ok(())
    }

    fn frame(&mut self) -> String {
        let now = Instant::now();
        let dt = match self.last_frame_t { Some(t) => now.duration_since(t).as_secs_f64().clamp(0.0, 2.0), None => 0.0 };
        self.last_frame_t = Some(now);
        let target = if self.hold_closed { 0.0 } else { self.setpoint * self.supply_factor };
        if dt > 0.0 {
            self.mass += (target - self.mass) * (1.0 - (-dt / 0.30).exp());
        } else {
            self.mass = target;
        }
        let actual = self.mass;
        let factor = self.next_anomaly(now);
        let measured = if actual != 0.0 { actual * (0.995 + 0.01 * self.rng_f64()) * factor } else { 0.0 };
        let vol = measured;
        let mut status: Vec<String> = self.status.clone();
        if self.hold_closed { status.push("HLD".into()); }
        let status_refs: Vec<&str> = status.iter().map(|s| s.as_str()).collect();
        format_frame(&self.cfg.unit_id, self.pressure, self.temperature, vol, measured, self.setpoint, &self.gas, &status_refs)
    }

    fn next_anomaly(&mut self, now: Instant) -> f64 {
        if self.anomaly_rate <= 0.0 { return 1.0; }
        if self.excursion_target == 1.0 && self.rng_f64() < self.anomaly_rate * 0.2 {
            let severe = self.rng_f64() < 0.35;
            let mut scale = if severe { self.rng_range(1.35, 1.70) } else { self.rng_range(1.12, 1.28) };
            if self.rng_f64() < 0.5 { scale = 1.0 / scale; }
            self.excursion_target = scale;
            let secs = self.rng_range(18.0, 30.0);
            self.excursion_until = Some(now + Duration::from_secs_f64(secs));
        }
        if let Some(until) = self.excursion_until { if now >= until { self.excursion_target = 1.0; } }
        self.excursion_factor += (self.excursion_target - self.excursion_factor) * 0.22;
        if (self.excursion_target - self.excursion_factor).abs() < 0.002 { self.excursion_factor = self.excursion_target; }
        let mut factor = self.excursion_factor;
        if self.rng_f64() < 0.004 { let s = self.rng_range(0.40, 0.60); factor *= s; }
        factor
    }

    pub fn command(&mut self, command: &str) -> CoreResult<String> {
        self.check()?;
        let cmd = command.trim();
        let unit = self.cfg.unit_id.to_uppercase();
        if !cmd.to_uppercase().starts_with(&unit) {
            return Err(CoreError::Transport(format!("模拟设备 {unit} 收到其他地址命令：{cmd:?}")));
        }
        let rest = cmd[unit.len()..].trim().to_string();
        let upper = rest.to_uppercase();
        if rest.is_empty() { return Ok(self.frame()); }
        if upper == "?" { return Ok("?".into()); }
        if let Some(value_text) = upper.strip_prefix('S') {
            let value = rest[1..].trim().parse::<f64>().map_err(|_| CoreError::DeviceRejected("无效 setpoint".into()))?;
            if value < 0.0 { return Err(CoreError::DeviceRejected("负 setpoint 被拒绝".into())); }
            self.setpoint = value;
            self.hold_closed = false;
            return Ok(self.frame());
        }
        if upper == "C" {
            self.hold_closed = false;
            self.status.retain(|s| s != "HLD");
            return Ok(self.frame());
        }
        if upper == "HC" { self.hold_closed = true; return Ok(self.frame()); }
        if upper == "VE" { return Ok(format!("{unit} {}", self.firmware)); }
        if upper == "LV" { return Ok(format!("{unit} {}", self.control_variable)); }
        if upper == "LS" { return Ok(format!("{unit} {:.4} {:.4} 0 {}", self.setpoint, self.setpoint, self.unit_label)); }
        if upper.starts_with("FPS 1 0 0 ") {
            let parts: Vec<&str> = rest.split_whitespace().collect();
            let code: i64 = parts.last().and_then(|s| s.parse().ok()).unwrap_or(-1);
            let label = ASCII_MASS_UNIT_IDS.iter().find(|(_, v)| *v == code).map(|(k, _)| k.to_string());
            let Some(label) = label else { return Err(CoreError::DeviceRejected(format!("模拟设备不支持单位编号 {code}"))); };
            self.unit_label = label;
            return Ok(self.frame());
        }
        if let Some(reg_text) = upper.strip_prefix("$$R") {
            // simulated register read: "A $$R<reg>" -> "A $$R<reg>=<value>"
            let reg: i64 = reg_text.trim().parse().map_err(|_| CoreError::DeviceRejected(format!("模拟设备：无效寄存器 {rest:?}")))?;
            let value = self.registers.get(&reg).copied().unwrap_or(0);
            return Ok(format!("{unit} $$R{reg}={value}"));
        }
        if let Some(body) = rest.get(3..) {
            if upper.starts_with("$$W") {
                // simulated register write: "A $$W<reg>=<value>"
                let (reg_text, value_text) = body.split_once('=').ok_or_else(|| CoreError::DeviceRejected(format!("模拟设备：无效寄存器写命令 {rest:?}")))?;
                let reg: i64 = reg_text.trim().parse().map_err(|_| CoreError::DeviceRejected(format!("模拟设备：无效寄存器 {rest:?}")))?;
                let value: i64 = value_text.trim().parse().map_err(|_| CoreError::DeviceRejected(format!("模拟设备：寄存器值必须是整数 {rest:?}")))?;
                self.registers.insert(reg, value);
                return Ok(format!("{unit} $$W{reg}={value} OK"));
            }
        }
        if upper.starts_with("$$") {
            let target = rest[2..].trim().to_uppercase();
            if target.starts_with("GAS") {
                return Err(CoreError::DeviceRejected("模拟设备不支持远程改气体（与真实固件一致：气体需在仪表上选择）".into()));
            }
            return Err(CoreError::DeviceRejected(format!("模拟设备不支持命令 {rest:?}")));
        }
        if upper.starts_with("??D") { return Ok(format!("{unit} pressure temperature volumetric_flow mass_flow setpoint gas")); }
        if upper.starts_with("??M") { return Ok(format!("{unit} Alicat Scientific, Inc. {}", self.cfg.label)); }
        if upper == "T" { return Ok(self.frame()); }
        Err(CoreError::DeviceRejected(format!("模拟设备不支持命令 {rest:?}")))
    }
}

pub struct SimulatorBus {
    pub devices: BTreeMap<String, FakeDevice>,
    pub connected: bool,
    pub read_only: bool,
    latency_s: f64,
    anomaly_rate: f64,
}

impl SimulatorBus {
    pub fn new(devices: &[DeviceConfig], latency_s: f64, read_only: bool, anomaly_rate: f64) -> CoreResult<Self> {
        let mut map = BTreeMap::new();
        let mut units: Vec<String> = Vec::new();
        for cfg in devices {
            let unit = cfg.unit_id.clone();
            if units.contains(&unit) { return Err(CoreError::Config("模拟设备的 Unit ID 必须唯一".into())); }
            units.push(unit);
            map.insert(cfg.id.clone(), FakeDevice::new(cfg.clone(), latency_s, anomaly_rate));
        }
        Ok(Self { devices: map, connected: false, read_only, latency_s, anomaly_rate })
    }

    pub fn set_device_config(&mut self, cfg: &DeviceConfig) {
        if let Some(fake) = self.devices.get_mut(&cfg.id) {
            fake.cfg = cfg.clone();
        }
    }

    fn check_write(&self) -> CoreResult<()> {
        if self.read_only {
            return Err(CoreError::ReadOnlyViolation("只读安全模式禁止修改流量或阀门状态。".into()));
        }
        Ok(())
    }

    fn parse_for(&self, device: &DeviceConfig, line: String) -> CoreResult<Frame> {
        parse_frame(&line, Some(&device.unit_id), device.setpoint_index)
    }

    fn device_mut(&mut self, device: &DeviceConfig) -> CoreResult<&mut FakeDevice> {
        self.devices.get_mut(&device.id).ok_or_else(|| CoreError::Transport(format!("模拟设备 {} 不存在", device.id)))
    }
}

impl FlowBus for SimulatorBus {
    fn connect(&mut self) -> CoreResult<()> { self.connected = true; Ok(()) }
    fn disconnect(&mut self) { self.connected = false; }

    fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        let line = self.device_mut(device)?.command(&build_poll(&device.unit_id))?;
        self.parse_for(device, line)
    }

    fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame> {
        self.check_write()?;
        let cmd = build_setpoint(&device.unit_id, value, device.decimals);
        let line = self.device_mut(device)?.command(&cmd)?;
        self.parse_for(device, line)
    }

    fn shut_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let cmd = build_shut(&device.unit_id, "text", None)?;
        let line = self.device_mut(device)?.command(&cmd)?;
        self.parse_for(device, line)
    }

    fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let cmd = build_hold_closed(&device.unit_id);
        let line = self.device_mut(device)?.command(&cmd)?;
        self.parse_for(device, line)
    }

    fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.check_write()?;
        let cmd = build_cancel_hold(&device.unit_id);
        let line = self.device_mut(device)?.command(&cmd)?;
        self.parse_for(device, line)
    }

    fn set_gas(&mut self, device: &DeviceConfig, _gas_name: &str) -> CoreResult<Frame> {
        self.check_write()?;
        Err(CoreError::Transport(format!("{}: 模拟设备不支持远程改气体", device.label)))
    }

    fn set_units(&mut self, device: &DeviceConfig, unit: &str) -> CoreResult<String> {
        self.check_write()?;
        let (group, code) = fps_target(unit).map_err(|e| CoreError::Protocol(e.to_string()))?;
        let cmd = build_default_unit(&device.unit_id, group, code)?;
        self.device_mut(device)?.command(&cmd)
    }

    fn detect_setpoint_dialect(&mut self, device: &DeviceConfig) -> String {
        match self.read_info(device) {
            Ok(info) if !info.firmware.trim().is_empty() => "text".into(),
            _ => "counts".into(),
        }
    }

    fn read_info(&mut self, device: &DeviceConfig) -> CoreResult<InfoRead> {
        let mut out = InfoRead::default();
        let unit = device.unit_id.clone();
        let fake = self.device_mut(device)?;
        for (key, command) in [
            ("firmware", build_firmware(&unit)),
            ("control", build_control_variable(&unit)),
            ("setpoint", build_setpoint_query(&unit)),
        ] {
            let text = fake.command(&command).unwrap_or_default();
            let non_empty = !text.trim().is_empty();
            match key {
                "firmware" => out.firmware = text,
                "control" => out.control = text,
                _ => out.setpoint = text,
            }
            out.supported.insert(key.into(), non_empty);
        }
        Ok(out)
    }

    fn raw_transact(&mut self, device: &DeviceConfig, command: &str, _timeout_ms: Option<i64>, max_lines: usize) -> CoreResult<Vec<String>> {
        let upper = command.trim().to_uppercase();
        if upper.contains("$$W") { self.check_write()?; }
        if upper.contains("??D") && max_lines > 1 {
            // the table query goes through the same structured answer read_data_table produces
            return self.read_data_table(device);
        }
        let line = self.device_mut(device)?.command(command)?;
        Ok(vec![line])
    }

    fn read_data_table(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>> {
        let fake = self.devices.get(&device.id).ok_or_else(|| CoreError::Transport(format!("模拟设备 {} 不存在", device.id)))?;
        let unit = if device.unit.trim().is_empty() { "SCCM".to_string() } else { device.unit.to_uppercase() };
        let full = format_g(device.full_scale, 6);
        let uid = &device.unit_id;
        let gas = if fake.cfg.gas.is_empty() { "Air".to_string() } else { fake.cfg.gas.clone() };
        Ok(vec![
            format!("{uid} D00 NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__"),
            format!("{uid} D01 Identifier char {uid} Z _"),
            format!("{uid} D02 Pressure signed +000.00 +160.00 PSIA"),
            format!("{uid} D03 Temperature signed -010.00 +050.00 C"),
            format!("{uid} D04 Volumetric signed +00.000 +{full} {unit}"),
            format!("{uid} D05 Mass signed +00.000 +{full} {unit}"),
            format!("{uid} D06 Setpoint signed +00.000 +{full} {unit}"),
            format!("{uid} D07 Gas char {gas} Z _"),
        ])
    }

    fn read_manufacturer(&mut self, device: &DeviceConfig) -> CoreResult<Vec<String>> {
        let fake = self.devices.get(&device.id).ok_or_else(|| CoreError::Transport(format!("模拟设备 {} 不存在", device.id)))?;
        let label = if fake.cfg.label.is_empty() { device.unit_id.clone() } else { fake.cfg.label.clone() };
        Ok(vec![format!("{} M00 {}", device.unit_id, label)])
    }

    fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String> {
        self.check_write()?;
        Err(CoreError::Transport(format!("{}: 模拟设备不支持调零", device.label)))
    }

    fn set_read_only(&mut self, flag: bool) { self.read_only = flag; }
    fn take_write_note(&mut self) -> String { String::new() }
    fn scan(&mut self) -> Vec<ScanRow> { Vec::new() }
    fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
}

impl std::fmt::Debug for SimulatorBus {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { write!(f, "SimulatorBus({} devices)", self.devices.len()) }
}

