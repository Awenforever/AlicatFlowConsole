//! Modbus RTU framing and register helpers (port of alicat_console/modbus.py).
//! Pure protocol layer: no serial port, no UI. The Modbus bus driver itself is P5c.

use crate::error::{CoreError, CoreResult};

pub const READ_HOLDING: u8 = 0x03;
pub const WRITE_SINGLE: u8 = 0x06;
pub const WRITE_MULTIPLE: u8 = 0x10;

pub fn exception_text(code: u8) -> String {
    match code {
        1 => "非法功能码".into(),
        2 => "非法寄存器地址".into(),
        3 => "非法数据值".into(),
        4 => "从站设备故障".into(),
        6 => "从站忙".into(),
        other => format!("未知代码 {other}"),
    }
}

fn bad(message: String) -> CoreError { CoreError::Protocol(message) }

/// Modbus RTU CRC-16 (polynomial 0xA001, init 0xFFFF).
pub fn crc16(data: &[u8]) -> u16 {
    let mut crc: u16 = 0xFFFF;
    for byte in data {
        crc ^= *byte as u16;
        for _ in 0..8 {
            if crc & 1 != 0 { crc = (crc >> 1) ^ 0xA001; } else { crc >>= 1; }
        }
    }
    crc
}

fn append_crc(body: &[u8]) -> Vec<u8> {
    let crc = crc16(body);
    let mut out = body.to_vec();
    out.push((crc & 0xFF) as u8);
    out.push((crc >> 8) as u8);
    out
}

fn hex(frame: &[u8]) -> String { frame.iter().map(|b| format!("{b:02x}")).collect() }

/// FC03: read 'count' holding registers starting at 'address' (1..=125).
pub fn build_read(unit: u8, address: u16, count: u16) -> CoreResult<Vec<u8>> {
    if !(1..=125).contains(&count) { return Err(bad(format!("寄存器数量超出范围：{count}"))); }
    Ok(append_crc(&[unit, READ_HOLDING, (address >> 8) as u8, address as u8, (count >> 8) as u8, count as u8]))
}

/// FC06: write one holding register.
pub fn build_write(unit: u8, address: u16, value: u16) -> Vec<u8> {
    append_crc(&[unit, WRITE_SINGLE, (address >> 8) as u8, address as u8, (value >> 8) as u8, value as u8])
}

/// FC16: write consecutive holding registers (1..=123).
pub fn build_write_multiple(unit: u8, address: u16, values: &[u16]) -> CoreResult<Vec<u8>> {
    if values.is_empty() || values.len() > 123 { return Err(bad(format!("寄存器数量超出范围：{}", values.len()))); }
    let byte_count = (values.len() * 2) as u8;
    let mut body = vec![unit, WRITE_MULTIPLE, (address >> 8) as u8, address as u8, (values.len() >> 8) as u8, values.len() as u8, byte_count];
    for v in values { body.push((v >> 8) as u8); body.push((v & 0xFF) as u8); }
    Ok(append_crc(&body))
}

pub fn check_crc(frame: &[u8]) -> CoreResult<()> {
    if frame.len() < 4 { return Err(bad(format!("帧过短：{}", hex(frame)))); }
    let body = &frame[..frame.len() - 2];
    let crc = frame[frame.len() - 2] as u16 | ((frame[frame.len() - 1] as u16) << 8);
    if crc16(body) != crc { return Err(bad(format!("CRC 校验失败：{}", hex(frame)))); }
    Ok(())
}

/// Validate an FC03 reply and return its registers. Exception replies carry the code text.
pub fn parse_read(frame: &[u8], unit: u8, count: usize) -> CoreResult<Vec<u16>> {
    check_crc(frame)?;
    if frame.len() < 5 { return Err(bad(format!("应答过短：{}", hex(frame)))); }
    if frame[0] != unit { return Err(bad(format!("从站地址不符：{} != {unit}", frame[0]))); }
    if frame[1] & 0x80 != 0 {
        let code = frame[2];
        return Err(bad(format!("设备异常应答：[{}] {}", code, exception_text(code))));
    }
    if frame[1] != READ_HOLDING { return Err(bad(format!("功能码不符：{}", frame[1]))); }
    let byte_count = frame[2] as usize;
    let data = &frame[3..frame.len() - 2];
    if byte_count != data.len() || byte_count != 2 * count {
        return Err(bad(format!("字节数不符：{byte_count}/{} /{}", data.len(), 2 * count)));
    }
    Ok(data.chunks_exact(2).map(|c| ((c[0] as u16) << 8) | c[1] as u16).collect())
}

/// FC06 replies echo the request; anything else is a failure.
pub fn parse_write(frame: &[u8], unit: u8, address: u16, value: u16) -> CoreResult<()> {
    check_crc(frame)?;
    if frame.len() != 8 { return Err(bad(format!("写应答长度异常：{}", hex(frame)))); }
    if frame[0] != unit || frame[1] != WRITE_SINGLE { return Err(bad(format!("写应答头不符：{}", hex(frame)))); }
    let echoed_address = ((frame[2] as u16) << 8) | frame[3] as u16;
    let echoed_value = ((frame[4] as u16) << 8) | frame[5] as u16;
    if echoed_address != address || echoed_value != value {
        return Err(bad(format!("写应答回显不符：{echoed_address}/{echoed_value}")));
    }
    Ok(())
}

/// FC16 replies carry the start address and the register count.
pub fn parse_write_multiple(frame: &[u8], unit: u8, address: u16, count: usize) -> CoreResult<()> {
    check_crc(frame)?;
    if frame.len() != 8 { return Err(bad(format!("多寄存器写应答长度异常：{}", hex(frame)))); }
    if frame[0] != unit || frame[1] != WRITE_MULTIPLE { return Err(bad(format!("多寄存器写应答头不符：{}", hex(frame)))); }
    let echoed_address = ((frame[2] as u16) << 8) | frame[3] as u16;
    let echoed_count = ((frame[4] as u16) << 8) | frame[5] as u16;
    if echoed_address != address || echoed_count != count as u16 {
        return Err(bad(format!("多寄存器写应答不符：{echoed_address}/{echoed_count}")));
    }
    Ok(())
}

/// Two registers holding one IEEE-754 single, big-endian (ABCD).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FloatPair { pub high: u16, pub low: u16 }

impl FloatPair {
    pub fn from_value(value: f32) -> Self {
        let bits = value.to_bits();
        Self { high: (bits >> 16) as u16, low: (bits & 0xFFFF) as u16 }
    }
    pub fn value(&self) -> f32 { f32::from_bits(((self.high as u32) << 16) | self.low as u32) }
    pub fn registers(&self) -> (u16, u16) { (self.high, self.low) }
    pub fn registers_to_bytes(&self) -> [u8; 4] { [(self.high >> 8) as u8, self.high as u8, (self.low >> 8) as u8, self.low as u8] }
}

pub fn registers_to_float(registers: &[u16], index: usize) -> Option<f32> {
    let high = *registers.get(index)?; let low = *registers.get(index + 1)?;
    Some(FloatPair { high, low }.value())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hx(bytes: &[u8]) -> String { hex(bytes) }

    #[test]
    fn crc_and_frames_match_python_reference() {
        assert_eq!(crc16(b"123456789"), 0x4B37);
        assert_eq!(hx(&build_read(1, 0, 2).unwrap()), "010300000002c40b");
        assert_eq!(hx(&build_read(0x21, 125, 1).unwrap()), "2103007d00011372");
        assert_eq!(hx(&build_write(1, 0x00F4, 500)), "010600f401f4c82f");
        assert_eq!(hx(&build_write_multiple(1, 0x0010, &[0x4248, 0x0000, 0x3F80, 0x0000]).unwrap()), "01100010000408424800003f8000003794");
    }

    #[test]
    fn build_bounds_are_enforced() {
        assert!(build_read(1, 0, 0).is_err());
        assert!(build_read(1, 0, 126).is_err());
        assert!(build_write_multiple(1, 0, &[]).is_err());
        assert!(build_write_multiple(1, 0, &vec![0u16; 124]).is_err());
    }

    #[test]
    fn float_pair_round_trip() {
        let fp = FloatPair::from_value(12.375);
        assert_eq!((fp.high, fp.low), (16710, 0));
        assert_eq!(hx(&fp.registers_to_bytes()), "41460000");
        assert_eq!(fp.value(), 12.375);
        assert_eq!(registers_to_float(&[0x4248, 0], 0), Some(50.0));
        assert_eq!(registers_to_float(&[0x4248], 0), None);
    }

    #[test]
    fn read_reply_parsing_and_errors() {
        let reply = [0x01, 0x03, 0x04, 0x42, 0x48, 0x00, 0x00, 0x6e, 0x5d];
        assert_eq!(parse_read(&reply, 1, 2).unwrap(), vec![16968, 0]);
        let mut corrupt = reply; corrupt[3] ^= 0xFF;
        assert!(parse_read(&corrupt, 1, 2).unwrap_err().to_string().contains("CRC"));
        assert!(parse_read(&reply, 2, 2).unwrap_err().to_string().contains("从站地址不符"));
        let exc = [0x01, 0x83, 0x02, 0xc0, 0xf1];
        let err = parse_read(&exc, 1, 2).unwrap_err().to_string();
        assert!(err.contains("非法寄存器地址") && err.contains("[2]"), "{err}");
        assert!(parse_read(&reply, 1, 1).unwrap_err().to_string().contains("字节数不符"));
        assert!(parse_read(&[0x01, 0x03], 1, 1).unwrap_err().to_string().contains("帧过短"));
    }

    #[test]
    fn write_echo_validation() {
        let reply = append_crc(&[1, 0x06, 0x00, 0xF4, 0x01, 0xF4]);
        parse_write(&reply, 1, 0x00F4, 500).unwrap();
        assert!(parse_write(&reply, 1, 0x00F4, 499).unwrap_err().to_string().contains("回显不符"));
        assert!(parse_write(&reply, 1, 0x00F5, 500).unwrap_err().to_string().contains("回显不符"));
        let multi = append_crc(&[1, 0x10, 0x00, 0x10, 0x00, 0x04]);
        parse_write_multiple(&multi, 1, 0x10, 4).unwrap();
        assert!(parse_write_multiple(&multi, 1, 0x10, 3).unwrap_err().to_string().contains("应答不符"));
        assert!(parse_write(&multi, 1, 0x10, 4).unwrap_err().to_string().contains("写应答头不符"));
    }
}
