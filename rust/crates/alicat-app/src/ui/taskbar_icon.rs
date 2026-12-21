//! Windows window chrome helpers ported from the Python reference.
//!
//! - `force_taskbar_icon` is alicat_console/taskbar_icon.py: on the real desktop the Windows 11
//!   taskbar button kept the generic window glyph while the app's own title bar carried the brand
//!   mark (ustc-mw 2026-12-21, REAL-ACCEPTANCE `7.11). The reference's fix does not rely on
//!   WM_SETICON alone: it extracts the large/small icon handles from the running executable with
//!   shell32!ExtractIconExW and installs each one BOTH as the window icon (WM_SETICON, ICON_BIG /
//!   ICON_SMALL) AND as the window-class icon (user32!SetClassLongPtrW, GCLP_HICON / GCLP_HICONSM).
//!   It also writes a small diagnostic log to <app_data>/logs/taskbar-icon.log, mirrored here.
//! - `disable_transitions` is alicat_console/win_anim.py: DWMWA_TRANSITIONS_FORCEDISABLED = 1 so
//!   the DWM open/close animation (the tiny preview) is switched off.

use std::path::Path;

fn append_log(log_path: Option<&Path>, message: &str) {
    let Some(path) = log_path else { return; };
    if let Some(dir) = path.parent() { let _ = std::fs::create_dir_all(dir); }
    use std::io::Write;
    if let Ok(mut file) = std::fs::OpenOptions::new().create(true).append(true).open(path) {
        let _ = writeln!(file, "{message}");
    }
}

/// One log line of the class-icon step, kept pure so it can be tested off Windows.
pub fn icon_step_line(size: i32, which: usize, index: i32, handle: isize, sent: isize, class_old: isize) -> String {
    format!("size={size} which={which} index={index} load={handle} seticon_old={sent} class_old={class_old}")
}

/// The handles summary line written at the end (WM_GETICON big / small).
pub fn icon_now_line(big_now: isize, small_now: isize) -> String {
    format!("big_now={big_now} small_now={small_now}")
}

#[cfg(all(windows, target_pointer_width = "64"))]
mod imp {
    use super::{append_log, icon_now_line, icon_step_line};
    use std::ffi::c_void;
    use std::path::Path;

    #[link(name = "shell32")]
    unsafe extern "system" {
        fn ExtractIconExW(file: *const u16, index: i32, large: *mut *mut c_void, small: *mut *mut c_void, count: u32) -> u32;
    }
    #[link(name = "user32")]
    unsafe extern "system" {
        fn SendMessageW(hwnd: *mut c_void, msg: u32, wparam: usize, lparam: isize) -> isize;
        fn SetClassLongPtrW(hwnd: *mut c_void, index: i32, value: isize) -> isize;
    }
    #[link(name = "dwmapi")]
    unsafe extern "system" {
        fn DwmSetWindowAttribute(hwnd: *mut c_void, attribute: u32, value: *const c_void, size: u32) -> i32;
    }

    const WM_SETICON: u32 = 0x0080;
    const WM_GETICON: u32 = 0x007F;
    const ICON_SMALL: usize = 0;
    const ICON_BIG: usize = 1;
    const GCLP_HICON: i32 = -14;
    const GCLP_HICONSM: i32 = -34;
    const DWMWA_TRANSITIONS_FORCEDISABLED: u32 = 3;

    /// taskbar_icon.force_taskbar_icon(window): the exe's own large/small icon becomes the window
    /// icon and the window-class icon (the taskbar button / Alt+Tab read these).
    pub fn force_taskbar_icon(hwnd: isize, log_path: Option<&Path>) {
        if hwnd == 0 { return; }
        let exe = std::env::current_exe().map(|p| p.to_string_lossy().to_string()).unwrap_or_default();
        append_log(log_path, &format!("hwnd={hwnd} exe={exe}"));
        let exe_w: Vec<u16> = exe.encode_utf16().chain(std::iter::once(0)).collect();
        let mut big: *mut c_void = std::ptr::null_mut();
        let mut small: *mut c_void = std::ptr::null_mut();
        unsafe {
            // ExtractIconExW cannot fail the process; a zero count just means no icon resource.
            let extracted = if exe_w.len() > 1 { ExtractIconExW(exe_w.as_ptr(), 0, &mut big, &mut small, 1) } else { 0 };
            append_log(log_path, &format!("extracted={extracted} big={} small={}", big as isize, small as isize));
            let hw = hwnd as *mut c_void;
            for (size, which, index, handle) in [
                (32i32, ICON_BIG, GCLP_HICON, big as isize),
                (16i32, ICON_SMALL, GCLP_HICONSM, small as isize),
            ] {
                if handle == 0 { continue; }
                let sent = SendMessageW(hw, WM_SETICON, which, handle);
                let class_old = SetClassLongPtrW(hw, index, handle);
                append_log(log_path, &icon_step_line(size, which, index, handle, sent, class_old));
            }
            let big_now = SendMessageW(hw, WM_GETICON, ICON_BIG, 0);
            let small_now = SendMessageW(hw, WM_GETICON, ICON_SMALL, 0);
            append_log(log_path, &icon_now_line(big_now, small_now));
        }
    }

    /// win_anim.disable_transitions(window): DwmSetWindowAttribute(DWMWA_TRANSITIONS_FORCEDISABLED).
    pub fn disable_transitions(hwnd: isize) {
        if hwnd == 0 { return; }
        let value: i32 = 1;
        unsafe {
            DwmSetWindowAttribute(hwnd as *mut c_void, DWMWA_TRANSITIONS_FORCEDISABLED, &value as *const i32 as *const c_void, 4);
        }
    }
}

#[cfg(not(all(windows, target_pointer_width = "64")))]
mod imp {
    use std::path::Path;
    pub fn force_taskbar_icon(_hwnd: isize, _log_path: Option<&Path>) {}
    pub fn disable_transitions(_hwnd: isize) {}
}

pub use imp::{disable_transitions, force_taskbar_icon};

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn diagnostic_lines_match_the_python_log_format() {
        // taskbar_icon.py note(): "size={size} which={which} load={handle}" plus the returned olds
        assert_eq!(icon_step_line(32, 1, -14, 1234, 0, 0), "size=32 which=1 index=-14 load=1234 seticon_old=0 class_old=0");
        assert_eq!(icon_step_line(16, 0, -34, 99, 0, 7), "size=16 which=0 index=-34 load=99 seticon_old=0 class_old=7");
        assert_eq!(icon_now_line(111, 222), "big_now=111 small_now=222");
    }

    #[test]
    fn append_log_creates_the_directory_and_appends() {
        let dir = std::env::temp_dir().join(format!("alicat-taskbar-log-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
        let path = dir.join("logs").join("taskbar-icon.log");
        append_log(Some(&path), "line one");
        append_log(Some(&path), "line two");
        append_log(None, "dropped");
        let text = std::fs::read_to_string(&path).unwrap();
        assert_eq!(text, "line one\nline two\n");
        let _ = std::fs::remove_dir_all(&dir);
    }
}
