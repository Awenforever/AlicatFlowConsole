//! Startup guards: one console per machine (lock file with stale detection) and the
//! session.running crash marker (port of app.py startup order).

use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime};

pub const LOCK_FILE: &str = "alicat-console.lock";
pub const RUNNING_MARKER: &str = "session.running";

#[cfg(windows)]
fn process_alive(pid: u32, lock_epoch: Option<u64>) -> bool {
    // PIDs are recycled: OpenProcess succeeding on the recorded id is NOT enough (ustc-mw 2026-12-23: the stale
    // lock of a crashed session named PID 70396, which by then belonged to an msedge renderer, so the console
    // refused to start forever). Compare the lock timestamp written into the file with the process creation time:
    // the real owner created its process before writing the lock, a recycled PID started later.
    #[repr(C)]
    struct FileTime { lo: u32, hi: u32 }
    unsafe extern "system" {
        fn OpenProcess(access: u32, inherit: i32, pid: u32) -> *mut std::ffi::c_void;
        fn CloseHandle(handle: *mut std::ffi::c_void) -> i32;
        fn GetProcessTimes(handle: *mut std::ffi::c_void, creation: *mut FileTime, exit: *mut FileTime, kernel: *mut FileTime, user: *mut FileTime) -> i32;
    }
    const PROCESS_QUERY_LIMITED_INFORMATION: u32 = 0x1000;
    unsafe {
        let handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if handle.is_null() { return false; }
        let mut creation = FileTime { lo: 0, hi: 0 };
        let mut exit = FileTime { lo: 0, hi: 0 };
        let mut kernel = FileTime { lo: 0, hi: 0 };
        let mut user = FileTime { lo: 0, hi: 0 };
        let ok = GetProcessTimes(handle, &mut creation, &mut exit, &mut kernel, &mut user);
        CloseHandle(handle);
        if ok == 0 { return false; }
        let start_100ns = ((creation.hi as u64) << 32) | creation.lo as u64;
        let start_unix = (start_100ns / 10_000_000) as i64 - 11_644_473_600;
        match lock_epoch {
            Some(ts) if ts > 0 => start_unix <= ts as i64 + 5,
            // no timestamp in the lock file (older build): keep the conservative OpenProcess result
            _ => true,
        }
    }
}

#[cfg(not(windows))]
fn process_alive(_pid: u32, _lock_epoch: Option<u64>) -> bool { false }

/// Held for the lifetime of the console window. Dropping it removes the lock file.
#[derive(Debug)]
pub struct InstanceLock { path: PathBuf }

impl Drop for InstanceLock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.path); }
}

/// Try to become the one console instance for this data directory.
/// A lock left behind by a dead process (or older than stale_s without a live pid) is stolen.
pub fn acquire_instance_lock(data_dir: &Path, stale_s: f64) -> Result<InstanceLock, String> {
    let _ = fs::create_dir_all(data_dir);
    let path = data_dir.join(LOCK_FILE);
    for attempt in 0..2 {
        match OpenOptions::new().write(true).create_new(true).open(&path) {
            Ok(mut file) => {
                let _ = write!(file, "{} {} running", std::process::id(), SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0));
                let _ = file.flush();
                return Ok(InstanceLock { path });
            }
            Err(_) if attempt == 0 => {
                let stale = fs::metadata(&path).and_then(|m| m.modified()).ok()
                    .and_then(|t| t.elapsed().ok()).map(|d| d > Duration::from_secs_f64(stale_s.max(0.0))).unwrap_or(false);
                let lock_epoch = fs::read_to_string(&path).ok()
                    .and_then(|t| t.split_whitespace().nth(1).and_then(|s| s.parse::<u64>().ok()));
                let pid = fs::read_to_string(&path).ok()
                    .and_then(|t| t.split_whitespace().next().and_then(|p| p.parse::<u32>().ok()));
                let owner_alive = pid.map(|p| process_alive(p, lock_epoch)).unwrap_or(false);
                if !owner_alive || stale && pid.is_none() {
                    let _ = fs::remove_file(&path);
                    continue;
                }
                return Err("已经有一个 Alicat 控制台在运行。\n同一时间只允许一个实例，请先关闭已打开的窗口。".to_string());
            }
            Err(e) => return Err(format!("无法创建实例锁 {}：{e}", path.display())),
        }
    }
    Err("已经有一个 Alicat 控制台在运行。\n同一时间只允许一个实例，请先关闭已打开的窗口。".to_string())
}

/// Removes the session.running marker when the window closes normally.
#[derive(Debug)]
pub struct SessionRunningGuard { pub path: PathBuf }

impl Drop for SessionRunningGuard {
    fn drop(&mut self) { let _ = fs::remove_file(&self.path); }
}

/// Mark this session as running. Returns the guard and whether a previous marker was found
/// (true = the last run ended abnormally and the operator should be told).
pub fn mark_session_running(data_dir: &Path) -> (SessionRunningGuard, bool) {
    let _ = fs::create_dir_all(data_dir);
    let path = data_dir.join(RUNNING_MARKER);
    let recovered = path.exists();
    if fs::write(&path, "running").is_err() {
        return (SessionRunningGuard { path }, false);
    }
    (SessionRunningGuard { path }, recovered)
}

/// Remove a marker after a normal shutdown (also exposed for explicit cleanup).
pub fn clear_session_running(data_dir: &Path) { let _ = fs::remove_file(data_dir.join(RUNNING_MARKER)); }

#[cfg(test)]
mod tests {
    use super::*;

    fn tmp(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("alicat-startup-{tag}-{}-{}", std::process::id(),
            SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).unwrap().as_nanos()));
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn second_instance_is_refused_until_the_first_releases() {
        let dir = tmp("lock");
        let first = acquire_instance_lock(&dir, 5.0).expect("first lock");
        let second = acquire_instance_lock(&dir, 5.0);
        assert!(second.is_err());
        assert!(second.err().unwrap().contains("已经有一个 Alicat 控制台在运行"));
        drop(first);
        assert!(!dir.join(LOCK_FILE).exists());
        let third = acquire_instance_lock(&dir, 5.0).expect("lock after release");
        drop(third);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn lock_of_a_dead_process_is_stolen() {
        let dir = tmp("stale");
        fs::write(dir.join(LOCK_FILE), format!("{} 0 running", u32::MAX - 7)).unwrap();
        let lock = acquire_instance_lock(&dir, 5.0).expect("stale lock should be stolen");
        let text = fs::read_to_string(dir.join(LOCK_FILE)).unwrap();
        assert!(text.starts_with(&format!("{} ", std::process::id())));
        drop(lock);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn session_running_marker_detects_an_abnormal_previous_run() {
        let dir = tmp("running");
        let (guard, recovered) = mark_session_running(&dir);
        assert!(!recovered);
        assert!(dir.join(RUNNING_MARKER).exists());
        // simulate a second launch while the first is still marked running
        let (_guard2, recovered2) = mark_session_running(&dir);
        assert!(recovered2);
        drop(_guard2);
        assert!(!dir.join(RUNNING_MARKER).exists());
        drop(guard);
        let _ = fs::remove_dir_all(&dir);
    }


    #[test]
    fn lock_with_a_recycled_pid_that_started_after_the_lock_is_stolen() {
        // A crash leaves the lock behind; by the time the console is launched again the recorded PID belongs to
        // some unrelated process (ustc-mw: msedge renderer). Its process creation time is later than the lock
        // timestamp → the lock is stale and may be stolen. The current test process plays the recycled owner.
        let dir = tmp("recycled");
        let now = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).unwrap().as_secs();
        // pretend the lock was written long ago (one hour before now) by a process whose PID the test process reused
        fs::write(dir.join(LOCK_FILE), format!("{} {} running", std::process::id(), now.saturating_sub(3600))).unwrap();
        let lock = acquire_instance_lock(&dir, 5.0).expect("a recycled PID must not keep the lock alive");
        assert!(dir.join(LOCK_FILE).exists());
        drop(lock);
    }

    #[cfg(windows)]
    #[test]
    fn lock_owned_by_a_live_process_that_started_before_the_lock_is_respected() {
        let dir = tmp("live-owner");
        let now = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).unwrap().as_secs();
        // the current (live) process started at or before 'now', so a lock stamped now belongs to a live owner
        fs::write(dir.join(LOCK_FILE), format!("{} {} running", std::process::id(), now)).unwrap();
        let err = acquire_instance_lock(&dir, 5.0).err().expect("a live owner's lock must be respected");
        assert!(err.contains("已经有一个 Alicat 控制台在运行"));
        assert!(dir.join(LOCK_FILE).exists(), "the live owner's lock file is left untouched");
    }
}
