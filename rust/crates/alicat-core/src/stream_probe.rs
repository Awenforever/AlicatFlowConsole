//! One-shot streaming probe (port of stream_probe.py).
//! Danger tier: re-addresses a unit as @ and always attempts the restore.

use crate::config::{app_data_dir, load_config};
use crate::model::{AppConfig, DeviceConfig};
use serde_json::{json, Value};
use serialport::{ClearBuffer, SerialPort};
use std::path::Path;
use std::time::{Duration, Instant};

fn port_name(cfg: &AppConfig, port_id: &str) -> String {
    cfg.ports.iter().find(|p| p.id == port_id).map(|p| p.port.clone()).unwrap_or_default()
}

fn read_now(port: &mut Box<dyn SerialPort>, limit: usize) -> Vec<u8> {
    let waiting = port.bytes_to_read().unwrap_or(0) as usize;
    if waiting == 0 { return Vec::new(); }
    let mut buf = vec![0u8; waiting.min(limit)];
    match port.read(&mut buf) { Ok(n) => buf[..n].to_vec(), Err(_) => Vec::new() }
}

fn read_for(port: &mut Box<dyn SerialPort>, seconds: f64) -> Vec<u8> {
    let end = Instant::now() + Duration::from_secs_f64(seconds);
    let mut chunks: Vec<u8> = Vec::new();
    while Instant::now() < end {
        let mut part = read_now(port, 4096);
        if part.is_empty() { std::thread::sleep(Duration::from_millis(10)); continue; }
        chunks.append(&mut part);
    }
    chunks
}

fn poll_ok(port: &mut Box<dyn SerialPort>, unit: &str, attempts: u32) -> (bool, Vec<u8>) {
    let mut last: Vec<u8> = Vec::new();
    for _ in 0..attempts {
        let _ = port.clear(ClearBuffer::Input);
        let payload = format!("{unit}\r");
        if port.write_all(payload.as_bytes()).is_err() { continue; }
        let _ = port.flush();
        std::thread::sleep(Duration::from_millis(120));
        let mut got: Vec<u8> = Vec::new();
        loop {
            let part = read_now(port, 512);
            if part.is_empty() { break; }
            got.extend_from_slice(&part);
            if got.len() >= 512 { break; }
        }
        last = got;
        if last.starts_with(unit.as_bytes()) { return (true, last); }
    }
    (false, last)
}

fn lossy(bytes: &[u8]) -> String { String::from_utf8_lossy(bytes).to_string() }

/// Probe one unit's streaming mode and restore its own address afterwards.
pub fn probe_unit(cfg: &AppConfig, device: &DeviceConfig) -> Value {
    let name = port_name(cfg, &device.port_id);
    let unit = device.unit_id.clone();
    let mut result = json!({
        "unit": unit, "port": name, "started": false, "bytes": 0, "restored": false,
        "baseline": "", "sample": "", "still_answers": null, "after": "", "note": ""
    });
    if name.is_empty() { result["note"] = json!("no port configured"); return result; }
    let mut port = match serialport::new(&name, 19200)
        .timeout(Duration::from_millis(50))
        .open() {
        Ok(p) => p,
        Err(exc) => { result["note"] = json!(format!("cannot open {}: {}", name, exc)); return result; }
    };
    let mut started = false;
    let outcome: Result<(), String> = (|| {
        let (ok, frame) = poll_ok(&mut port, &unit, 6);
        result["baseline"] = json!(lossy(&frame).trim());
        if !ok { result["note"] = json!("no answer to the baseline poll; skipped"); return Ok(()); }
        let _ = port.clear(ClearBuffer::Input);
        let start_cmd = format!("{unit}@=@\r");
        let _ = port.write_all(start_cmd.as_bytes());
        let _ = port.flush();
        started = true;
        std::thread::sleep(Duration::from_millis(50));
        let streamed = read_for(&mut port, 1.2);
        result["bytes"] = json!(streamed.len());
        result["started"] = json!(streamed.len() > 40);
        result["sample"] = json!(lossy(&streamed[..streamed.len().min(200)]));
        let _ = port.clear(ClearBuffer::Input);
        let poll_cmd = format!("{unit}\r");
        let _ = port.write_all(poll_cmd.as_bytes());
        std::thread::sleep(Duration::from_millis(150));
        let mut echo: Vec<u8> = Vec::new();
        for _ in 0..4 { let mut p = read_now(&mut port, 256); echo.append(&mut p); if echo.len() >= 256 { break; } }
        result["still_answers"] = json!(echo.starts_with(unit.as_bytes()));
        let restore = format!("@@={unit}\r");
        let _ = port.write_all(restore.as_bytes());
        std::thread::sleep(Duration::from_millis(250));
        let (mut ok2, mut frame2) = poll_ok(&mut port, &unit, 6);
        if !ok2 {
            std::thread::sleep(Duration::from_millis(500));
            let _ = port.write_all(restore.as_bytes());
            std::thread::sleep(Duration::from_millis(400));
            let (o, f) = poll_ok(&mut port, &unit, 10);
            ok2 = o; frame2 = f;
        }
        result["restored"] = json!(ok2);
        result["after"] = json!(lossy(&frame2).trim());
        Ok(())
    })();
    if let Err(msg) = outcome {
        result["note"] = json!(msg);
        if started {
            let restore = format!("@@={unit}\r");
            let _ = port.write_all(restore.as_bytes());
            let _ = port.flush();
            std::thread::sleep(Duration::from_millis(300));
            let (ok2, _) = poll_ok(&mut port, &unit, 10);
            result["restored"] = json!(ok2);
        }
    }
    result
}

/// Run the streaming probe over enabled devices (optionally only one unit id).
pub fn run_stream_probe(config_file: Option<&Path>, only: &str) -> i32 {
    let cfg = match load_config(config_file) {
        Ok(c) => c,
        Err(e) => { eprintln!("{e}"); return 1; }
    };
    let mut out: Vec<Value> = Vec::new();
    for device in cfg.devices.iter().filter(|d| d.enabled) {
        if !only.is_empty() && device.unit_id.to_uppercase() != only.to_uppercase() { continue; }
        let result = probe_unit(&cfg, device);
        println!("{}", serde_json::to_string(&result).unwrap_or_else(|_| "{}".into()));
        out.push(result);
        std::thread::sleep(Duration::from_millis(300));
    }
    let path = app_data_dir().join("stream-probe.json");
    if let Ok(text) = serde_json::to_string_pretty(&out) { let _ = std::fs::write(&path, text.as_bytes()); }
    let all_restored = out.iter().all(|r| r.get("restored").and_then(|v| v.as_bool()).unwrap_or(false));
    if all_restored { 0 } else { 3 }
}
