//! Process memory sampling (footer "内存 NN MB"). Port of the Win32 part of memory.py.

/// Process memory sample in MiB (mirrors alicat_console.memory.MemorySample).
#[derive(Debug, Clone, Copy)]
pub struct MemorySample { pub working_set_mb: f64, pub private_mb: f64 }

/// alicat_console.memory thresholds (MiB of private bytes): warn, shed, exit.
pub const WARN_MB: f64 = 1536.0;
pub const SHED_MB: f64 = 2560.0;
pub const EXIT_MB: f64 = 3072.0;

/// alicat_console.memory.level_for: ok / warn / shed / exit from private bytes.
pub fn level_for(private_mb: f64) -> &'static str {
    if private_mb >= EXIT_MB { "exit" } else if private_mb >= SHED_MB { "shed" } else if private_mb >= WARN_MB { "warn" } else { "ok" }
}

/// Current process memory: working set and private bytes in MiB (K32GetProcessMemoryInfo).
#[cfg(windows)]
pub fn sample() -> Option<MemorySample> {
    use std::ffi::c_void;
    #[repr(C)]
    struct ProcessMemoryCounters {
        cb: u32,
        page_fault_count: u32,
        peak_working_set_size: usize,
        working_set_size: usize,
        quota_peak_paged_pool_usage: usize,
        quota_paged_pool_usage: usize,
        quota_peak_non_paged_pool_usage: usize,
        quota_non_paged_pool_usage: usize,
        pagefile_usage: usize,
        peak_pagefile_usage: usize,
        private_usage: usize,
    }
    unsafe extern "system" {
        fn K32GetProcessMemoryInfo(process: *mut c_void, counters: *mut ProcessMemoryCounters, cb: u32) -> i32;
        fn GetCurrentProcess() -> *mut c_void;
    }
    unsafe {
        let mut counters: ProcessMemoryCounters = std::mem::zeroed();
        counters.cb = std::mem::size_of::<ProcessMemoryCounters>() as u32;
        let ok = K32GetProcessMemoryInfo(GetCurrentProcess(), &mut counters, counters.cb);
        if ok != 0 { Some(MemorySample { working_set_mb: counters.working_set_size as f64 / (1024.0 * 1024.0), private_mb: counters.private_usage as f64 / (1024.0 * 1024.0) }) } else { None }
    }
}

#[cfg(not(windows))]
pub fn sample() -> Option<MemorySample> { None }

/// Current process working set in MiB (None when unavailable).
pub fn current_working_set_mb() -> Option<f64> { sample().map(|s| s.working_set_mb) }

/// Footer text: "NN MB" or "— MB".
pub fn format_mb(mb: Option<f64>) -> String {
    match mb { Some(v) if v.is_finite() => format!("{v:.0} MB"), _ => "— MB".to_string() }
}

/// Bar fill fraction for the footer memory bar (clamped, relative to 256 MiB).
pub fn memory_fraction(mb: Option<f64>) -> f32 {
    match mb { Some(v) if v.is_finite() => ((v / 256.0).clamp(0.04, 1.0)) as f32, _ => 0.0 }
}

/// alicat_console.memory.write_diagnostics: leave a machine-readable record next to the run logs —
/// `<folder>/memory-diagnostics-YYYYMMDD-HHMMSS.json` with pretty UTF-8 JSON and an `at` timestamp default.
pub fn write_diagnostics(folder: &std::path::Path, mut payload: serde_json::Value) -> std::io::Result<std::path::PathBuf> {
    std::fs::create_dir_all(folder)?;
    let stamp = chrono::Local::now().format("%Y%m%d-%H%M%S").to_string();
    let path = folder.join(format!("memory-diagnostics-{stamp}.json"));
    if let serde_json::Value::Object(ref mut map) = payload {
        map.entry("at".to_string()).or_insert_with(|| serde_json::Value::String(chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string()));
    }
    let text = serde_json::to_string_pretty(&payload).unwrap_or_else(|_| "{}".to_string());
    std::fs::write(&path, text)?;
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn memory_levels_match_python_thresholds() {
        assert_eq!(level_for(0.0), "ok");
        assert_eq!(level_for(1535.9), "ok");
        assert_eq!(level_for(1536.0), "warn");
        assert_eq!(level_for(2559.9), "warn");
        assert_eq!(level_for(2560.0), "shed");
        assert_eq!(level_for(3071.9), "shed");
        assert_eq!(level_for(3072.0), "exit");
    }

    #[test]
    fn formatting_and_fraction() {
        assert_eq!(format_mb(Some(72.4)), "72 MB");
        assert_eq!(format_mb(None), "— MB");
        assert_eq!(memory_fraction(None), 0.0);
        assert!(memory_fraction(Some(64.0)) > 0.2 && memory_fraction(Some(64.0)) < 0.3);
        assert_eq!(memory_fraction(Some(100000.0)), 1.0);
    }

    #[cfg(windows)]
    #[test]
    fn reports_a_positive_working_set() {
        let mb = current_working_set_mb().expect("K32GetProcessMemoryInfo failed");
        assert!(mb > 0.5 && mb < 1_000_000.0, "unexpected working set {mb} MiB");
        assert!(format_mb(Some(mb)).ends_with(" MB"));
    }
}
