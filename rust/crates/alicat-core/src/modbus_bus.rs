//! Modbus RTU bus implementing FlowBus (port of alicat_console/modbus_bus.py).
//! The transport is thin: one request, one reply, no retries inside a poll
//! beyond the single retry the Python bus performs. Addresses are register number - 1.

use crate::bus::{FlowBus, InfoRead, ScanRow};
use crate::error::{CoreError, CoreResult};
use crate::model::{AppConfig, DeviceConfig, Frame, PortConfig};
use crate::modbus::{self, FloatPair};
use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::time::{Duration, Instant};

pub const REG_SETPOINT: u16 = 1009;
pub const REG_GAS: u16 = 1199;
pub const REG_STATUS: u16 = 1200;
pub const REG_READINGS: u16 = 1202;
pub const READING_COUNT: usize = 20;
pub const REG_READING_INFO: u16 = 1399;
pub const READING_INFO_STRIDE: usize = 12;
pub const REG_CMD_ID: u16 = 1001;
pub const REG_CMD_ARG: u16 = 1003;
pub const REG_FW_MAJOR: u16 = 1089;
pub const REG_FW_MINOR: u16 = 1090;
pub const REG_FW_CUSTOM: u16 = 1091;
pub const REG_FW_INTERNAL: u16 = 1092;
pub const REG_SERIAL: u16 = 1093;

pub const STAT_MASS_FLOW: u16 = 5;
pub const STAT_VOLUMETRIC_FLOW: u16 = 4;
pub const STAT_PRESSURE_ABS: u16 = 2;
pub const STAT_PRESSURE_GAUGE: u16 = 6;
pub const STAT_PRESSURE_DIFF: u16 = 7;
pub const STAT_TEMPERATURE: u16 = 3;

pub const CMD_TARE: u16 = 4;
pub const CMD_HOLD_VALVE: u16 = 6;

/// One byte-level RTU exchange (send frame, return reply bytes).
pub trait ModbusTransport: Send {
    fn exchange(&mut self, frame: &[u8]) -> CoreResult<Vec<u8>>;
    fn close(&mut self);
}

/// Minimal RTU transport over the serialport crate; one exchange at a time.
pub struct RtuSerialTransport {
    port: Box<dyn serialport::SerialPort>,
    timeout: Duration,
}

impl RtuSerialTransport {
    pub fn open(port_cfg: &PortConfig, timeout_s: f64) -> CoreResult<Self> {
        let name = crate::transport::resolve_port_name(port_cfg)?;
        let baud = if port_cfg.baud > 0 { port_cfg.baud as u32 } else { 19200 };
        let timeout = Duration::from_secs_f64(if timeout_s.is_finite() && timeout_s > 0.0 { timeout_s } else { 0.35 });
        let port = serialport::new(&name, baud)
            .data_bits(serialport::DataBits::Eight)
            .parity(serialport::Parity::None)
            .stop_bits(serialport::StopBits::One)
            .flow_control(serialport::FlowControl::None)
            .timeout(timeout)
            .open()
            .map_err(|e| CoreError::Transport(format!("打开串口失败：{e}")))?;
        Ok(Self { port, timeout })
    }
}

fn hex(frame: &[u8]) -> String { frame.iter().map(|b| format!("{b:02x}")).collect() }

fn read_exact_timeout(port: &mut dyn serialport::SerialPort, n: usize) -> CoreResult<Vec<u8>> {
    let mut buf = vec![0u8; n];
    let mut got = 0usize;
    while got < n {
        match port.read(&mut buf[got..]) {
            Ok(0) => break,
            Ok(k) => got += k,
            Err(e) if e.kind() == std::io::ErrorKind::TimedOut || e.kind() == std::io::ErrorKind::WouldBlock => break,
            Err(e) => return Err(CoreError::Transport(format!("读取串口失败：{e}"))),
        }
    }
    buf.truncate(got);
    Ok(buf)
}

impl ModbusTransport for RtuSerialTransport {
    fn exchange(&mut self, frame: &[u8]) -> CoreResult<Vec<u8>> {
        let _ = self.port.clear(serialport::ClearBuffer::Input);
        self.port.write_all(frame).map_err(|e| CoreError::Transport(format!("写串口失败：{e}")))?;
        let _ = self.port.flush();
        let _ = self.timeout;
        let header = read_exact_timeout(self.port.as_mut(), 3)?;
        if header.len() < 3 { return Err(CoreError::Protocol(format!("应答超时（头部不足）：{}", hex(&header)))); }
        let rest_n = if header[1] & 0x80 != 0 { 2 } else if header[1] == 0x03 { header[2] as usize + 2 } else { 5 };
        let rest = read_exact_timeout(self.port.as_mut(), rest_n)?;
        let mut out = header;
        out.extend(rest);
        Ok(out)
    }
    fn close(&mut self) { let _ = self.port.clear(serialport::ClearBuffer::Input); }
}

pub type ModbusTransportFactory = Box<dyn FnMut(&PortConfig) -> CoreResult<Box<dyn ModbusTransport>> + Send>;

/// Engine-facing bus using the optimized Modbus reading block.
pub struct ModbusBus {
    pub cfg: AppConfig,
    pub read_only: bool,
    pub port_errors: BTreeMap<String, String>,
    pub last_write_note: String,
    factory: Option<ModbusTransportFactory>,
    tick: Duration,
    retry_delay: Duration,
    transports: BTreeMap<String, Box<dyn ModbusTransport>>,
    types: BTreeMap<String, Vec<u16>>,
}

impl ModbusBus {
    pub fn new(cfg: AppConfig, read_only: bool) -> Self {
        Self { cfg, read_only, port_errors: BTreeMap::new(), last_write_note: String::new(), factory: None, tick: Duration::from_millis(20), retry_delay: Duration::from_millis(120), transports: BTreeMap::new(), types: BTreeMap::new() }
    }

    /// Test / simulation constructor: transports come from the factory instead of real serial ports.
    pub fn with_factory(cfg: AppConfig, read_only: bool, factory: ModbusTransportFactory) -> Self {
        let mut bus = Self::new(cfg, read_only);
        bus.factory = Some(factory);
        bus
    }

    pub fn set_tick(&mut self, tick: Duration) { self.tick = tick; }
    pub fn set_retry_delay(&mut self, delay: Duration) { self.retry_delay = delay; }

    fn port_cfg(&self, device: &DeviceConfig) -> Option<PortConfig> {
        self.cfg.ports.iter().find(|p| p.id == device.port_id).cloned()
    }

    fn transport(&mut self, device: &DeviceConfig) -> CoreResult<&mut Box<dyn ModbusTransport>> {
        let port_id = device.port_id.clone();
        if !self.transports.contains_key(&port_id) {
            let Some(port_cfg) = self.port_cfg(device) else { return Err(CoreError::Protocol(format!("设备未绑定串口：{port_id}"))); };
            let created: CoreResult<Box<dyn ModbusTransport>> = match self.factory.as_mut() {
                Some(factory) => factory(&port_cfg),
                None => RtuSerialTransport::open(&port_cfg, 0.35).map(|t| Box::new(t) as Box<dyn ModbusTransport>),
            };
            match created {
                Ok(transport) => {
                    self.port_errors.remove(&port_id);
                    self.transports.insert(port_id.clone(), transport);
                }
                Err(e) => {
                    self.port_errors.insert(port_id.clone(), e.to_string());
                    return Err(CoreError::Protocol(format!("打开串口失败：{e}")));
                }
            }
        }
        Ok(self.transports.get_mut(&port_id).expect("transport inserted"))
    }

    pub fn connect(&mut self) -> CoreResult<()> {
        let devices: Vec<DeviceConfig> = self.cfg.devices.iter().filter(|d| d.enabled).cloned().collect();
        for device in devices { self.transport(&device)?; }
        Ok(())
    }

    pub fn disconnect(&mut self) {
        for (_, t) in self.transports.iter_mut() { t.close(); }
        self.transports.clear();
    }

    pub fn set_read_only(&mut self, flag: bool) { self.read_only = flag; }

    pub fn slave_address(device: &DeviceConfig) -> u8 {
        let explicit = device.slave_address;
        if explicit != 0 { return (explicit & 0xFF) as u8; }
        1
    }

    fn read(&mut self, device: &DeviceConfig, address: u16, count: u16) -> CoreResult<Vec<u16>> {
        let unit = Self::slave_address(device);
        let mut last: Option<CoreError> = None;
        for attempt in 0..2 {
            let outcome = (|| -> CoreResult<Vec<u16>> {
                let frame = modbus::build_read(unit, address, count)?;
                let reply = self.transport(device)?.exchange(&frame)?;
                modbus::parse_read(&reply, unit, count as usize)
            })();
            match outcome { Ok(v) => return Ok(v), Err(e) => { last = Some(e); if attempt == 0 { std::thread::sleep(self.retry_delay); } } }
        }
        Err(last.unwrap_or_else(|| CoreError::Protocol("read failed".into())))
    }

    /// Public raw register read used by the --modbus-probe diagnostic mode.
    pub fn read_registers(&mut self, device: &DeviceConfig, address: u16, count: u16) -> CoreResult<Vec<u16>> {
        self.read(device, address, count)
    }

    fn write(&mut self, device: &DeviceConfig, address: u16, values: &[u16]) -> CoreResult<()> {
        let unit = Self::slave_address(device);
        let mut last: Option<CoreError> = None;
        for attempt in 0..2 {
            let outcome = (|| -> CoreResult<()> {
                let frame = modbus::build_write_multiple(unit, address, values)?;
                let reply = self.transport(device)?.exchange(&frame)?;
                modbus::parse_write_multiple(&reply, unit, address, values.len())
            })();
            match outcome { Ok(()) => return Ok(()), Err(e) => { last = Some(e); if attempt == 0 { std::thread::sleep(self.retry_delay); } } }
        }
        Err(last.unwrap_or_else(|| CoreError::Protocol("write failed".into())))
    }

    fn reading_types_span(&mut self, device: &DeviceConfig) -> CoreResult<Vec<u16>> {
        if let Some(cached) = self.types.get(&device.id) { return Ok(cached.clone()); }
        let mut types: Vec<u16> = Vec::with_capacity(20);
        for start in [REG_READING_INFO, REG_READING_INFO + 10 * READING_INFO_STRIDE as u16] {
            let registers = self.read(device, start, (10 * READING_INFO_STRIDE) as u16)?;
            for index in 0..10 { types.push(registers[index * READING_INFO_STRIDE]); }
        }
        self.types.insert(device.id.clone(), types.clone());
        Ok(types)
    }

    fn index_of(types: &[u16], wanted: &[u16]) -> Option<usize> {
        types.iter().position(|v| wanted.contains(v))
    }

    fn finite(value: f64) -> Option<f64> {
        if value.is_nan() || value.is_infinite() { None } else { Some(value) }
    }

    pub fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        let registers = self.read(device, REG_READINGS, (READING_COUNT * 2) as u16)?;
        let values: Vec<f64> = (0..READING_COUNT).map(|index| FloatPair { high: registers[index * 2], low: registers[index * 2 + 1] }.value() as f64).collect();
        let sp_regs = self.read(device, REG_SETPOINT, 2)?;
        let setpoint = FloatPair { high: sp_regs[0], low: sp_regs[1] }.value() as f64;
        let types = self.reading_types_span(device)?;
        let pressure_idx = Self::index_of(&types, &[STAT_PRESSURE_ABS, STAT_PRESSURE_GAUGE, STAT_PRESSURE_DIFF]);
        let temp_idx = Self::index_of(&types, &[STAT_TEMPERATURE]);
        let vol_idx = Self::index_of(&types, &[STAT_VOLUMETRIC_FLOW]);
        let mass_idx = Self::index_of(&types, &[STAT_MASS_FLOW]);
        let at = |index: Option<usize>| -> Option<f64> {
            match index { Some(i) if i < values.len() => Self::finite(values[i]), _ => None }
        };
        let pressure = at(pressure_idx); let temperature = at(temp_idx); let volumetric = at(vol_idx); let mass = at(mass_idx);
        let setpoint = Self::finite(setpoint);
        let numeric = vec![pressure.unwrap_or(0.0), temperature.unwrap_or(0.0), volumetric.unwrap_or(0.0), mass.unwrap_or(0.0), setpoint.unwrap_or(0.0)];
        let status_bits = self.read(device, REG_STATUS, 2)?;
        let bits: u32 = ((status_bits[0] as u32) << 16) | status_bits[1] as u32;
        let mut status: Vec<String> = Vec::new();
        for (bit, code) in [(16u32, "MOV"), (64, "POV"), (256, "HLD"), (512, "ERR")] {
            if bits & bit != 0 { status.push(code.to_string()); }
        }
        let parts: Vec<String> = [pressure, temperature, volumetric, mass, setpoint].iter().map(|v| match v { Some(x) => format!("{x:.3}"), None => String::new() }).collect();
        let raw = format!("modbus {}", parts.join(" "));
        Ok(Frame { unit_id: device.unit_id.clone(), numeric, gas: device.gas.clone(), status, raw, setpoint_index: 4, warnings: Vec::new() })
    }

    fn check_write(&self) -> CoreResult<()> {
        if self.read_only { Err(CoreError::Protocol("只读模式：拒绝写设备".into())) } else { Ok(()) }
    }

    pub fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame> {
        self.check_write()?;
        let pair = FloatPair::from_value(value as f32);
        self.write(device, REG_SETPOINT, &[pair.high, pair.low])?;
        self.last_write_note = format!("modbus setpoint {}", format_g4(value));
        self.poll_device(device)
    }

    pub fn command(&mut self, device: &DeviceConfig, command_id: u32, argument: u32, timeout_s: f64) -> CoreResult<u32> {
        self.check_write()?;
        self.write(device, REG_CMD_ID, &[((command_id >> 16) & 0xFFFF) as u16, (command_id & 0xFFFF) as u16, ((argument >> 16) & 0xFFFF) as u16, (argument & 0xFFFF) as u16])?;
        let deadline = Instant::now() + Duration::from_secs_f64(timeout_s.max(0.0));
        loop {
            let regs = self.read(device, REG_CMD_ID, 8)?;
            let current_id = ((regs[0] as u32) << 16) | regs[1] as u32;
            let status = ((regs[4] as u32) << 16) | regs[5] as u32;
            let result = ((regs[6] as u32) << 16) | regs[7] as u32;
            if current_id != command_id || status == 1 {
                if Instant::now() >= deadline { return Err(CoreError::Protocol(format!("命令 {command_id} 超时未完成"))); }
                std::thread::sleep(self.tick);
                continue;
            }
            if status != 0 { return Err(CoreError::Protocol(format!("命令 {command_id} 失败：状态 {status}"))); }
            return Ok(result);
        }
    }

    pub fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.command(device, CMD_HOLD_VALVE as u32, 1, 1.0)?;
        self.poll_device(device)
    }

    pub fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.command(device, CMD_HOLD_VALVE as u32, 0, 1.0)?;
        self.poll_device(device)
    }

    /// FlowVision CODA SpecialCommand(4, 1): old-style two-register write at PDU 999
    /// (device registers 1000/1001), then poll the tare-running bits instead of the generic status block.
    pub fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String> {
        self.check_write()?;
        self.write(device, 999, &[CMD_TARE, 1])?;
        std::thread::sleep(Duration::from_millis(500));
        let deadline = Instant::now() + Duration::from_secs(15);
        while Instant::now() < deadline {
            let regs = self.read(device, 1200, 2)?;
            if regs.iter().all(|v| *v == 0) { return Ok("tare ok".into()); }
            std::thread::sleep(Duration::from_millis(500));
        }
        Err(CoreError::Protocol("调零 15 s 内未结束（寄存器 1201–1202 一直为运行中）".into()))
    }

    pub fn set_gas(&mut self, _device: &DeviceConfig, _gas_name: &str) -> CoreResult<Frame> {
        Err(CoreError::Protocol("Modbus 下的改气体命令尚未实现（避免误写 EEPROM）".into()))
    }

    pub fn set_units(&mut self, _device: &DeviceConfig, _unit: &str) -> CoreResult<String> {
        Err(CoreError::Protocol("设备不支持写单位：所有机型都没有单位写入命令；软件里的单位只是显示/换算，下发值始终按设备单位换算。".into()))
    }

    pub fn detect_setpoint_dialect(&mut self, _device: &DeviceConfig) -> String { "text".into() }

    pub fn read_info(&mut self, device: &DeviceConfig) -> InfoRead {
        let mut info = InfoRead::default();
        match self.read(device, REG_FW_MAJOR, 4) {
            Ok(regs) => { info.firmware = format!("{}v{:02}", regs[0], regs[1]); info.supported.insert("firmware".into(), true); }
            Err(e) => { info.firmware = String::new(); info.supported.insert("firmware".into(), false); info.errors.insert("firmware".into(), e.to_string()); }
        }
        match self.read(device, REG_SERIAL, 2) {
            Ok(regs) => { info.supported.insert("serial".into(), true); let serial = ((regs[0] as u32) << 16) | regs[1] as u32; info.control = serial.to_string(); }
            Err(e) => { info.supported.insert("serial".into(), false); info.errors.insert("serial".into(), e.to_string()); }
        }
        info
    }

    /// Sweep slave addresses A-Z on every Modbus port; read-only.
    pub fn scan(&mut self) -> Vec<ScanRow> {
        let mut found: Vec<ScanRow> = Vec::new();
        let ports: Vec<PortConfig> = self.cfg.ports.iter().filter(|p| p.protocol.eq_ignore_ascii_case("modbus")).cloned().collect();
        for port_cfg in ports {
            for index in 1..=26u8 {
                let probe = DeviceConfig { id: "probe".into(), label: "probe".into(), gas: String::new(), port_id: port_cfg.id.clone(), unit_id: ((b'A' + index - 1) as char).to_string(), slave_address: index as i64, enabled: true, ..DeviceConfig::default() };
                if self.factory.is_some() && !self.transports.contains_key(&port_cfg.id) {
                    match self.factory.as_mut() { Some(f) => match f(&port_cfg) { Ok(t) => { self.transports.insert(port_cfg.id.clone(), t); } Err(_) => continue }, None => {} }
                }
                if let Ok(regs) = self.read(&probe, REG_FW_MAJOR, 4) {
                    found.push(ScanRow { port_id: port_cfg.id.clone(), port: port_cfg.port.clone(), unit_id: probe.unit_id.clone(), raw: format!("modbus {}v{:02}", regs[0], regs[1]) });
                }
            }
        }
        found
    }
}

/// Python's format(value, '.4g') approximation used for last_write_note.
fn format_g4(value: f64) -> String {
    if value == 0.0 { return "0".into(); }
    if !value.is_finite() { return format!("{value}"); }
    let abs = value.abs();
    if (1e-4..1e5).contains(&abs) {
        let int_digits = if abs >= 1.0 { abs.log10().floor() as i32 + 1 } else { 0 };
        let decimals = (4 - int_digits).max(0) as usize;
        let s = format!("{value:.decimals$}");
        let trimmed = s.trim_end_matches('0').trim_end_matches('.');
        if trimmed.is_empty() || trimmed == "-" { "0".into() } else { trimmed.to_string() }
    } else {
        format!("{value:.3e}")
    }
}

impl FlowBus for ModbusBus {
    fn connect(&mut self) -> CoreResult<()> { ModbusBus::connect(self) }
    fn disconnect(&mut self) { ModbusBus::disconnect(self) }
    fn poll_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { ModbusBus::poll_device(self, device) }
    fn set_setpoint(&mut self, device: &DeviceConfig, value: f64) -> CoreResult<Frame> { ModbusBus::set_setpoint(self, device, value) }
    fn shut_device(&mut self, device: &DeviceConfig) -> CoreResult<Frame> {
        self.set_setpoint(device, 0.0)?;
        self.command(device, CMD_HOLD_VALVE as u32, 1, 1.0)?;
        self.poll_device(device)
    }
    fn hold_closed(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { ModbusBus::hold_closed(self, device) }
    fn cancel_hold(&mut self, device: &DeviceConfig) -> CoreResult<Frame> { ModbusBus::cancel_hold(self, device) }
    fn set_gas(&mut self, device: &DeviceConfig, gas_name: &str) -> CoreResult<Frame> { ModbusBus::set_gas(self, device, gas_name) }
    fn set_units(&mut self, device: &DeviceConfig, unit: &str) -> CoreResult<String> { ModbusBus::set_units(self, device, unit) }
    fn detect_setpoint_dialect(&mut self, device: &DeviceConfig) -> String { ModbusBus::detect_setpoint_dialect(self, device) }
    fn read_info(&mut self, device: &DeviceConfig) -> CoreResult<InfoRead> { Ok(ModbusBus::read_info(self, device)) }
    fn read_data_table(&mut self, _device: &DeviceConfig) -> CoreResult<Vec<String>> { Ok(Vec::new()) }
    fn read_manufacturer(&mut self, _device: &DeviceConfig) -> CoreResult<Vec<String>> { Ok(Vec::new()) }
    fn tare_device(&mut self, device: &DeviceConfig) -> CoreResult<String> { ModbusBus::tare_device(self, device) }
    fn set_read_only(&mut self, flag: bool) { ModbusBus::set_read_only(self, flag) }
    fn take_write_note(&mut self) -> String { let note = self.last_write_note.clone(); self.last_write_note.clear(); note }
    fn port_errors(&self) -> BTreeMap<String, String> { self.port_errors.clone() }
    fn scan(&mut self) -> Vec<ScanRow> { ModbusBus::scan(self) }
    fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Arc, Mutex};

    struct SlaveState {
        regs: Vec<u16>,
        unit: u8,
        respond: bool,
        tare_busy: bool,
        writes: Vec<(u16, Vec<u16>)>,
    }

    struct Slave { state: Arc<Mutex<SlaveState>> }

    fn reply(unit: u8, body: &[u8]) -> Vec<u8> {
        let mut out = vec![unit];
        out.extend_from_slice(body);
        let crc = modbus::crc16(&out);
        out.push((crc & 0xFF) as u8);
        out.push((crc >> 8) as u8);
        out
    }

    impl ModbusTransport for Slave {
        fn exchange(&mut self, frame: &[u8]) -> CoreResult<Vec<u8>> {
            let mut s = self.state.lock().unwrap();
            if !s.respond { return Err(CoreError::Protocol("no reply".into())); }
            modbus::check_crc(frame)?;
            if frame.len() < 8 || frame[0] != s.unit { return Err(CoreError::Protocol("no reply for unit".into())); }
            let func = frame[1];
            let address = ((frame[2] as u16) << 8) | frame[3] as u16;
            match func {
                0x03 => {
                    let count = (((frame[4] as u16) << 8) | frame[5] as u16) as usize;
                    if address as usize + count > s.regs.len() { return Ok(reply(s.unit, &[0x83, 0x02])); }
                    if address == 1200 && s.tare_busy {
                        s.tare_busy = false;
                        return Ok(reply(s.unit, &[0x03, 0x04, 0x00, 0x01, 0x00, 0x00]));
                    }
                    let mut body = vec![0x03, (count * 2) as u8];
                    for i in 0..count { body.push((s.regs[address as usize + i] >> 8) as u8); body.push((s.regs[address as usize + i] & 0xFF) as u8); }
                    Ok(reply(s.unit, &body))
                }
                0x10 => {
                    let count = (((frame[4] as u16) << 8) | frame[5] as u16) as usize;
                    let byte_count = frame[6] as usize;
                    if frame.len() < 7 + byte_count || byte_count != count * 2 { return Err(CoreError::Protocol("bad write frame".into())); }
                    let mut values = Vec::with_capacity(count);
                    for i in 0..count { values.push(((frame[7 + i * 2] as u16) << 8) | frame[8 + i * 2] as u16); }
                    if address as usize + count > s.regs.len() { return Ok(reply(s.unit, &[0x90, 0x02])); }
                    for (i, v) in values.iter().enumerate() { s.regs[address as usize + i] = *v; }
                    if address == 999 { s.tare_busy = true; }
                    s.writes.push((address, values));
                    let mut body = vec![0x10, frame[2], frame[3], frame[4], frame[5]];
                    Ok(reply(s.unit, &body))
                }
                other => { let mut body = vec![0x80 | other, 0x01]; body.truncate(2); Ok(reply(s.unit, &body)) }
            }
        }
        fn close(&mut self) {}
    }

    fn blank_state(unit: u8) -> Arc<Mutex<SlaveState>> {
        Arc::new(Mutex::new(SlaveState { regs: vec![0u16; 2000], unit, respond: true, tare_busy: false, writes: Vec::new() }))
    }

    fn prepared_state(unit: u8) -> Arc<Mutex<SlaveState>> {
        let state = blank_state(unit);
        {
            let mut s = state.lock().unwrap();
            for (i, v) in [12.5f32, 24.0, 100.0, 50.0].iter().enumerate() {
                let fp = FloatPair::from_value(*v);
                s.regs[1202 + i * 2] = fp.high; s.regs[1202 + i * 2 + 1] = fp.low;
            }
            let sp = FloatPair::from_value(25.0);
            s.regs[1009] = sp.high; s.regs[1010] = sp.low;
            for (i, t) in [STAT_PRESSURE_GAUGE, STAT_TEMPERATURE, STAT_VOLUMETRIC_FLOW, STAT_MASS_FLOW].iter().enumerate() {
                s.regs[1399 + i * 12] = *t;
            }
            s.regs[1201] = 16 | 256; // MOV | HLD in the low word of the status block
            s.regs[1089] = 2; s.regs[1090] = 7;          // firmware 2v07
            s.regs[1093] = 0x0012; s.regs[1094] = 0x3456; // serial 0x00123456
        }
        state
    }

    fn device(unit_id: &str, slave: i64) -> DeviceConfig {
        DeviceConfig { id: "d1".into(), label: "D1".into(), gas: "CH4".into(), unit: "SCCM".into(), unit_id: unit_id.into(), port_id: "bus1".into(), slave_address: slave, enabled: true, ..DeviceConfig::default() }
    }

    fn cfg_with(protocol: &str) -> AppConfig {
        AppConfig { ports: vec![PortConfig { id: "bus1".into(), port: "COM9".into(), protocol: protocol.into(), baud: 19200, ..PortConfig::default() }], devices: vec![device("A", 1)], ..AppConfig::default() }
    }

    fn bus_for(state: Arc<Mutex<SlaveState>>, protocol: &str, read_only: bool) -> ModbusBus {
        let shared = state.clone();
        let mut bus = ModbusBus::with_factory(cfg_with(protocol), read_only, Box::new(move |_p: &PortConfig| Ok(Box::new(Slave { state: shared.clone() }) as Box<dyn ModbusTransport>)));
        bus.set_retry_delay(Duration::ZERO);
        bus.set_tick(Duration::from_millis(1));
        bus
    }

    #[test]
    fn polls_readings_setpoint_and_status_bits_into_a_frame() {
        let state = prepared_state(1);
        let mut bus = bus_for(state, "modbus", false);
        let dev = device("A", 1);
        let frame = bus.poll_device(&dev).unwrap();
        assert_eq!(frame.unit_id, "A");
        assert_eq!(frame.gas, "CH4");
        assert_eq!(frame.setpoint_index, 4);
        assert_eq!(frame.numeric, vec![12.5, 24.0, 100.0, 50.0, 25.0]);
        assert_eq!(frame.setpoint(), Some(25.0));
        assert_eq!(frame.mass_flow(), Some(50.0));
        assert_eq!(frame.status, vec!["MOV".to_string(), "HLD".to_string()]);
        assert_eq!(frame.raw, "modbus 12.500 24.000 100.000 50.000 25.000");
    }

    #[test]
    fn set_setpoint_writes_float_registers_updates_note_and_obeys_read_only() {
        let state = prepared_state(1);
        let mut bus = bus_for(state.clone(), "modbus", false);
        let dev = device("A", 1);
        let frame = bus.set_setpoint(&dev, 30.0).unwrap();
        let pair = FloatPair::from_value(30.0);
        { let s = state.lock().unwrap(); assert_eq!(s.regs[1009], pair.high); assert_eq!(s.regs[1010], pair.low); }
        assert_eq!(frame.setpoint(), Some(30.0));
        assert_eq!(bus.last_write_note, "modbus setpoint 30");
        assert_eq!(bus.take_write_note(), "modbus setpoint 30");
        assert_eq!(bus.take_write_note(), "");
        // read-only refuses before any frame is written
        let writes_before = state.lock().unwrap().writes.len();
        bus.set_read_only(true);
        let err = bus.set_setpoint(&dev, 10.0).unwrap_err().to_string();
        assert!(err.contains("只读模式：拒绝写设备"), "{err}");
        assert_eq!(state.lock().unwrap().writes.len(), writes_before);
        assert!(bus.command(&dev, 6, 1, 0.05).is_err());
        assert!(bus.tare_device(&dev).is_err());
    }

    #[test]
    fn commands_hold_cancel_shut_and_unsupported_writes() {
        let state = prepared_state(1);
        let mut bus = bus_for(state.clone(), "modbus", false);
        let dev = device("A", 1);
        bus.hold_closed(&dev).unwrap();
        { let s = state.lock().unwrap(); let last = s.writes.last().unwrap(); assert_eq!(last.0, REG_CMD_ID); assert_eq!(last.1, vec![0, 6, 0, 1]); }
        bus.cancel_hold(&dev).unwrap();
        { let s = state.lock().unwrap(); let last = s.writes.last().unwrap(); assert_eq!(last.1, vec![0, 6, 0, 0]); }
        let frame = bus.shut_device(&dev).unwrap();
        { let s = state.lock().unwrap(); let last = s.writes.last().unwrap(); assert_eq!(last.0, REG_CMD_ID); assert_eq!(last.1, vec![0, 6, 0, 1]); }
        assert_eq!(frame.setpoint(), Some(0.0));
        let gas_err = bus.set_gas(&dev, "N2").unwrap_err().to_string();
        assert!(gas_err.contains("尚未实现"), "{gas_err}");
        let unit_err = FlowBus::set_units(&mut bus, &dev, "SLPM").unwrap_err().to_string();
        assert!(unit_err.contains("设备不支持写单位"), "{unit_err}");
        assert_eq!(bus.detect_setpoint_dialect(&dev), "text");
    }

    #[test]
    fn command_reports_failure_status_and_timeout() {
        let state = prepared_state(1);
        state.lock().unwrap().regs[1006] = 3; // status 3 -> failure
        let mut bus = bus_for(state.clone(), "modbus", false);
        let dev = device("A", 1);
        let err = bus.command(&dev, 7, 2, 0.2).unwrap_err().to_string();
        assert!(err.contains("命令 7 失败：状态 3"), "{err}");
        { let s = state.lock().unwrap(); let last = s.writes.last().unwrap(); assert_eq!(last.1, vec![0, 7, 0, 2]); }
        // status 1 means busy: polls until the deadline and times out
        let state2 = prepared_state(1);
        state2.lock().unwrap().regs[1006] = 1;
        let mut bus2 = bus_for(state2, "modbus", false);
        let err = bus2.command(&dev, 9, 0, 0.03).unwrap_err().to_string();
        assert!(err.contains("命令 9 超时未完成"), "{err}");
    }

    #[test]
    fn tare_writes_the_legacy_two_register_command_and_waits_for_idle() {
        let state = blank_state(1);
        let mut bus = bus_for(state.clone(), "modbus", false);
        let dev = device("A", 1);
        let started = Instant::now();
        assert_eq!(bus.tare_device(&dev).unwrap(), "tare ok");
        assert!(started.elapsed() >= Duration::from_millis(450));
        let s = state.lock().unwrap();
        let first = &s.writes[0];
        assert_eq!(first.0, 999);
        assert_eq!(first.1, vec![CMD_TARE, 1]);
        assert!(!s.tare_busy, "the busy poll must have been observed");
    }

    #[test]
    fn read_info_and_scan_cover_modbus_ports_only() {
        let state = prepared_state(1);
        let mut bus = bus_for(state.clone(), "modbus", false);
        let dev = device("A", 1);
        let info = FlowBus::read_info(&mut bus, &dev).unwrap();
        assert_eq!(info.firmware, "2v07");
        assert_eq!(info.supported.get("firmware"), Some(&true));
        assert_eq!(info.supported.get("serial"), Some(&true));
        assert_eq!(info.control, "1193046", "serial 0x00123456");
        // scan: one modbus port (COM9) plus an ascii port that must be skipped
        let shared = state.clone();
        let mut cfg = cfg_with("modbus");
        cfg.devices.clear();
        cfg.ports.push(PortConfig { id: "bus2".into(), port: "COM10".into(), protocol: "ascii".into(), baud: 19200, ..PortConfig::default() });
        let mut scanner = ModbusBus::with_factory(cfg, false, Box::new(move |_p: &PortConfig| Ok(Box::new(Slave { state: shared.clone() }) as Box<dyn ModbusTransport>)));
        scanner.set_retry_delay(Duration::ZERO);
        let rows = scanner.scan();
        assert_eq!(rows.len(), 1, "{:?}", rows.iter().map(|r| &r.unit_id).collect::<Vec<_>>());
        assert_eq!(rows[0].port_id, "bus1");
        assert_eq!(rows[0].port, "COM9");
        assert_eq!(rows[0].unit_id, "A");
        assert_eq!(rows[0].raw, "modbus 2v07");
        // silent slave yields no rows (factory still succeeds)
        state.lock().unwrap().respond = false;
        assert!(scanner.scan().is_empty());
    }
}
