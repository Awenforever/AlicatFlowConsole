//! Window state for the egui view (independent of eframe so kittest can drive it).

use alicat_core::bus::AlicatBus;
use alicat_core::config::load_config;
use alicat_core::control_port::ControlHost;
use alicat_core::daemon_boot;
use alicat_core::daemon_client::DaemonEngine;
use alicat_core::dwell::SummaryRecorder;
use alicat_core::engine::Engine;
use alicat_core::excel;
use alicat_core::experiment_stats::ExperimentStats;
use alicat_core::model::{AppConfig, ApplyResult, Condition, ConnectionResult, DeviceSnapshot, ShutResult, WorkbookData};
use alicat_core::session::SessionLogger;
use alicat_core::simulator::SimulatorBus;
use chrono::Local;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

static NEXT_SESSION: AtomicU64 = AtomicU64::new(1);

/// Result of applying a scan selection (see UiState::apply_scan_result).
#[derive(Clone, Debug, Default, PartialEq)]
pub struct ScanApplyOutcome { pub selected: usize, pub unchanged: bool, pub reconnected: bool }

/// What the last condition apply did (feeds the status strip's 上次下发 / 首尾差 labels).
#[derive(Clone, Debug, PartialEq)]
pub struct LastApply { pub index: usize, pub duration_ms: f64, pub skew_ms: Option<f64>, pub success: bool }

/// A running hold ("保温") window opened by a successful apply of a condition that carries a dwell
/// time in the workbook (port of main_window._maybe_start_dwell / _feed_dwell_samples / _finish_dwell).
pub struct DwellState {
    pub recorder: SummaryRecorder,
    pub condition: String,
    pub seconds: f64,
    pub deadline: Instant,
}

/// Outcome of closing a hold window (see UiState::finish_dwell).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DwellFinish {
    /// No hold window was running.
    Idle,
    /// Summary written (or warned), no auto-step.
    Done,
    /// Auto-step is armed: the next condition is selected and should be applied by the caller.
    Advance(usize),
    /// Auto-step was armed but the last condition was reached (auto_step switched off).
    FinishedLast,
}

/// Python's format(x, "g") (default precision 6): six significant digits, fixed notation for
/// exponents -4..5, scientific otherwise ("1.23457e+06"), trailing zeros stripped. Used for the
/// hold summary log lines ("均值 {mean:g}（{n} 点，{elapsed:g}s，极差 {range:g}）").
pub fn fmt_general(v: f64) -> String {
    if !v.is_finite() { return format!("{v}"); }
    let v = if v == 0.0 { 0.0 } else { v };
    if v == 0.0 { return "0".to_string(); }
    let exp = v.abs().log10().floor() as i32;
    if !(-4..6).contains(&exp) {
        let sci = format!("{:.*e}", 5, v);
        let (mant, e) = match sci.split_once('e') { Some(x) => x, None => return sci };
        let mant = trim_g_fixed(mant);
        let e: i32 = e.parse().unwrap_or(0);
        format!("{}e{:+03}", mant, e)
    } else {
        let decimals = (5 - exp).max(0) as usize;
        trim_g_fixed(&format!("{:.*}", decimals, v))
    }
}

fn trim_g_fixed(s: &str) -> String {
    if !s.contains('.') { return s.to_string(); }
    let t = s.trim_end_matches('0').trim_end_matches('.');
    if t.is_empty() || t == "-" { "0".to_string() } else { t.to_string() }
}

/// Blink interval of the degraded daemon glyph (port of StatusStrip._daemon_timer: 650 ms).
pub const DAEMON_BLINK_MS: u64 = 650;

/// Colour phase of the degraded daemon glyph after elapsed_ms spent in the degraded state
/// (port of StatusStrip.set_daemon_state / _blink_daemon / _paint_daemon): _daemon_blink starts
/// False when the state becomes "degraded" and toggles every 650 ms; the 15 px disc is
/// "#F79009" amber while blinking and "#D92D20" red otherwise — the first frame is red.
pub fn daemon_degraded_amber(elapsed_ms: u64) -> bool { (elapsed_ms / DAEMON_BLINK_MS) % 2 == 1 }

/// Link health shown in the status strip (four states, mirroring StatusStrip).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum LinkState { Local, Healthy, Degraded, Down }

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum ViewMode { List, Grid }

/// Unified engine front-end: either an in-process Engine (demo / direct serial fallback)
/// or the RPC client of the I/O daemon.
pub struct EngineHandle {
    direct: Option<Engine>,
    daemon: Option<DaemonEngine>,
}

impl EngineHandle {
    pub fn direct(engine: Engine) -> Self { Self { direct: Some(engine), daemon: None } }
    pub fn daemon(daemon: DaemonEngine) -> Self { Self { direct: None, daemon: Some(daemon) } }
    pub fn is_daemon(&self) -> bool { self.daemon.is_some() }
    /// Endpoint of the I/O daemon when this window is served by alicatd. The diagnostics 链路自检 needs it to
    /// ask the daemon (the process that owns the serial transports) to run the check on its live connections.
    pub fn daemon_endpoint(&self) -> Option<(String, u16)> {
        self.daemon.as_ref().map(|d| (d.host.clone(), d.port))
    }
    /// Run the diagnostics 链路自检 against the in-process serial transports this window already holds
    /// (port of Python main_window._live_transports: the self test runs inside the process that owns the
    /// ports, so it must be handed the live transports and report the real link instead of 拒绝访问).
    /// Only a direct engine whose bus is an open AlicatBus qualifies; the daemon engine is handled by the
    /// daemon's own "link_check" RPC and the demo simulator / a disconnected engine return None so the
    /// caller falls back to the detached config-only check (the ports are free in those cases).
    pub fn link_check_live_in_process(&mut self) -> Option<serde_json::Value> {
        let e = self.direct.as_mut()?;
        let has_live = e.bus.as_any_mut().downcast_mut::<AlicatBus>()
            .map(|b| b.transports.values().any(|t| t.is_open())).unwrap_or(false);
        if !has_live { return None; }
        let Engine { cfg, bus, .. } = e;
        let live = bus.as_any_mut().downcast_mut::<AlicatBus>().map(|b| &mut b.transports);
        Some(alicat_core::linkcheck::link_check(cfg, live))
    }
    pub fn connect(&mut self) -> ConnectionResult {
        if let Some(d) = self.daemon.as_mut() {
            return d.connect().unwrap_or_else(|e| ConnectionResult { connected: false, message: e.to_string(), ..ConnectionResult::default() });
        }
        if let Some(e) = self.direct.as_mut() { return e.connect(); }
        ConnectionResult::default()
    }
    pub fn disconnect(&mut self) {
        if let Some(d) = self.daemon.as_mut() { let _ = d.disconnect(); }
        if let Some(e) = self.direct.as_mut() { e.disconnect(); }
    }
    pub fn poll_all(&mut self) {
        if let Some(d) = self.daemon.as_mut() { let _ = d.poll_all(); }
        else if let Some(e) = self.direct.as_mut() { e.poll_all(); }
    }
    /// Adopt the setpoint precision inferred from the device's setpoint echo into the direct engine's copy of the
    /// configuration, so its manual/condition rounding uses the detected decimals (main_window.on_snapshots mutates
    /// `device.decimals` on the shared device objects; the daemon owns its own server-side configuration).
    pub fn adopt_decimals(&mut self, device_id: &str, decimals: i64) {
        if let Some(e) = self.direct.as_mut() {
            if let Some(d) = e.cfg.devices.iter_mut().find(|d| d.id == device_id) { d.decimals = decimals; }
        }
    }
    pub fn snapshot_list(&mut self) -> Vec<DeviceSnapshot> {
        if let Some(d) = self.daemon.as_mut() { return d.snapshot_list().unwrap_or_else(|_| d.snapshots().values().cloned().collect()); }
        if let Some(e) = self.direct.as_mut() { return e.snapshot_list(); }
        Vec::new()
    }
    pub fn apply_condition(&mut self, cond: &Condition) -> ApplyResult {
        if let Some(d) = self.daemon.as_mut() {
            return d.apply_condition(cond).unwrap_or_else(|e| ApplyResult { success: false, message: e.to_string(), ..ApplyResult::default() });
        }
        if let Some(e) = self.direct.as_mut() { return e.apply_condition(cond); }
        ApplyResult { success: false, message: "没有可用引擎".into(), ..ApplyResult::default() }
    }
    pub fn manual_setpoint(&mut self, device_id: &str, value: f64) -> (bool, String) {
        if let Some(d) = self.daemon.as_mut() { return d.manual_setpoint(device_id, value).unwrap_or_else(|e| (false, e.to_string())); }
        if let Some(e) = self.direct.as_mut() { return e.manual_setpoint(device_id, value); }
        (false, "没有可用引擎".into())
    }
    pub fn shut_all(&mut self) -> ShutResult {
        if let Some(d) = self.daemon.as_mut() {
            return d.shut_all().unwrap_or_else(|e| ShutResult { success: false, message: e.to_string(), ..ShutResult::default() });
        }
        if let Some(e) = self.direct.as_mut() { return e.shut_all(); }
        ShutResult { success: false, message: "没有可用引擎".into(), ..ShutResult::default() }
    }
    pub fn change_gas(&mut self, device_id: &str, gas: &str) -> (bool, String) {
        if let Some(d) = self.daemon.as_mut() { return d.change_gas(device_id, gas).unwrap_or_else(|e| (false, e.to_string())); }
        if let Some(e) = self.direct.as_mut() { return e.change_gas(device_id, gas); }
        (false, "没有可用引擎".into())
    }
    pub fn change_units(&mut self, device_id: &str, unit: &str) -> (bool, String) {
        if let Some(d) = self.daemon.as_mut() { return d.change_units(device_id, unit).unwrap_or_else(|e| (false, e.to_string())); }
        if let Some(e) = self.direct.as_mut() { return e.change_units(device_id, unit); }
        (false, "没有可用引擎".into())
    }
    pub fn tare_device(&mut self, device_id: &str, confirm_zero_flow: bool, min_interval_s: f64) -> (bool, String) {
        if let Some(d) = self.daemon.as_mut() { return d.tare_device(device_id, confirm_zero_flow, min_interval_s).unwrap_or_else(|e| (false, e.to_string())); }
        if let Some(e) = self.direct.as_mut() { return e.tare_device(device_id, confirm_zero_flow, min_interval_s); }
        (false, "没有可用引擎".into())
    }
    /// Register/table tools of the control port work on the in-process engine (demo simulator
    /// or direct serial). The daemon client does not expose raw register RPCs yet.
    fn no_register_support() -> String { "守护进程模式不支持寄存器命令（仅直连串口或演示模拟器）".to_string() }
    pub fn read_register(&mut self, device_id: &str, reg: i64) -> Result<String, String> {
        match self.direct.as_mut() { Some(e) => e.read_register(device_id, reg).map_err(|e| e.to_string()), None => Err(Self::no_register_support()) }
    }
    pub fn write_register_same(&mut self, device_id: &str, reg: i64) -> Result<alicat_core::registers::RegisterSameResult, String> {
        match self.direct.as_mut() { Some(e) => e.write_register_same(device_id, reg).map_err(|e| e.to_string()), None => Err(Self::no_register_support()) }
    }
    pub fn read_units_line(&mut self, device_id: &str) -> Result<String, String> {
        match self.direct.as_mut() { Some(e) => e.read_units_line(device_id).map_err(|e| e.to_string()), None => Err(Self::no_register_support()) }
    }
    pub fn read_device_table(&mut self, device_id: &str) -> Result<String, String> {
        match self.direct.as_mut() { Some(e) => e.read_device_table(device_id).map_err(|e| e.to_string()), None => Err(Self::no_register_support()) }
    }
    pub fn write_register(&mut self, device_id: &str, reg: i64, value: i64, expect_current: i64) -> Result<alicat_core::registers::RegisterWriteResult, String> {
        match self.direct.as_mut() { Some(e) => e.write_register(device_id, reg, value, expect_current).map_err(|e| e.to_string()), None => Err(Self::no_register_support()) }
    }
    pub fn set_read_only(&mut self, value: bool) {
        if let Some(d) = self.daemon.as_mut() { let _ = d.set_read_only(value); }
        if let Some(e) = self.direct.as_mut() { e.set_read_only(value); }
    }
}


/// Shared state for the loopback control port (--control-port): the server thread
/// exchanges commands and log lines with the UI thread through this bridge.
pub struct ControlBridge {
    pub cfg_devices: Vec<alicat_core::model::DeviceConfig>,
    pub connected: bool,
    pub read_only: bool,
    pub snapshots: Vec<DeviceSnapshot>,
    /// Commands queued for the UI thread. This is a lock of its own so the server thread can
    /// block on a register reply (holding the bridge lock) while the UI thread takes commands
    /// without needing the bridge lock -> no deadlock.
    pub cmd_queue: Arc<Mutex<Vec<ControlCommand>>>,
    pub logs: Vec<(String, String)>,
}

/// How long the control-port worker waits for the UI thread to execute a command.
const CONTROL_REPLY_TIMEOUT: Duration = Duration::from_secs(8);

pub enum ControlCommand {
    Set { device_id: String, value: f64, hold_s: f64 },
    Gas { device_id: String, gas: String },
    ReadRegister { device_id: String, reg: i64, reply: std::sync::mpsc::SyncSender<Result<String, String>> },
    WriteRegisterSame { device_id: String, reg: i64, reply: std::sync::mpsc::SyncSender<Result<alicat_core::registers::RegisterSameResult, String>> },
    ReadUnits { device_id: String, reply: std::sync::mpsc::SyncSender<Result<String, String>> },
    ReadTable { device_id: String, reply: std::sync::mpsc::SyncSender<Result<String, String>> },
    WriteRegister { device_id: String, reg: i64, value: i64, expect_current: i64, reply: std::sync::mpsc::SyncSender<Result<alicat_core::registers::RegisterWriteResult, String>> },
}

impl ControlBridge {
    pub fn new(devices: Vec<alicat_core::model::DeviceConfig>, read_only: bool) -> Self {
        Self { cfg_devices: devices, connected: false, read_only, snapshots: Vec::new(), cmd_queue: Arc::new(Mutex::new(Vec::new())), logs: Vec::new() }
    }
    fn push(&self, cmd: ControlCommand) -> Result<(), String> {
        self.cmd_queue.lock().map_err(|_| "控制口：命令队列不可用".to_string())?.push(cmd);
        Ok(())
    }
    fn await_reply<T>(rx: std::sync::mpsc::Receiver<Result<T, String>>) -> Result<T, String> {
        rx.recv_timeout(CONTROL_REPLY_TIMEOUT).map_err(|_| format!("控制口：界面线程未在 {} 秒内完成命令", CONTROL_REPLY_TIMEOUT.as_secs()))?
    }
}

impl ControlHost for ControlBridge {
    fn is_connected(&self) -> bool { self.connected }
    fn is_read_only(&self) -> bool { self.read_only }
    fn state_devices_json(&self) -> serde_json::Value {
        // control_port.py _state() / _snapshot(): every configured device always carries its config fields
        // id / unit (= d.unit_id) / label / unit_text (= configured d.unit) / full_scale / max_setpoint /
        // enabled, and — only when a snapshot exists for it — the live fields online / setpoint / mass_flow /
        // pressure / temperature / gas / status (the list of status tokens). The old Rust shape had
        // unit_label instead of unit_text, no enabled, no status, and always emitted gas/online with config
        // fallbacks, so a driver written against the Python contract missed keys.
        let list: Vec<serde_json::Value> = self.cfg_devices.iter().map(|d| {
            let mut o = serde_json::Map::new();
            o.insert("id".into(), serde_json::json!(d.id));
            o.insert("unit".into(), serde_json::json!(d.unit_id));
            o.insert("label".into(), serde_json::json!(d.label));
            o.insert("unit_text".into(), serde_json::json!(d.unit));
            o.insert("full_scale".into(), serde_json::json!(d.full_scale));
            o.insert("max_setpoint".into(), serde_json::json!(d.max_setpoint));
            o.insert("enabled".into(), serde_json::json!(d.enabled));
            if let Some(s) = self.snapshots.iter().find(|s| s.device_id == d.id) {
                o.insert("online".into(), serde_json::json!(s.online));
                o.insert("setpoint".into(), serde_json::json!(s.setpoint));
                o.insert("mass_flow".into(), serde_json::json!(s.mass_flow));
                o.insert("pressure".into(), serde_json::json!(s.pressure));
                o.insert("temperature".into(), serde_json::json!(s.temperature));
                o.insert("gas".into(), serde_json::json!(s.gas));
                o.insert("status".into(), serde_json::json!(s.status));
                // Rust-only extras kept for existing consumers of this bridge (not part of the Python reply).
                o.insert("unit_label".into(), serde_json::json!(s.unit_label));
                o.insert("volumetric_flow".into(), serde_json::json!(s.volumetric_flow));
                o.insert("error".into(), serde_json::json!(s.error));
            }
            serde_json::Value::Object(o)
        }).collect();
        serde_json::Value::Array(list)
    }
    fn devices(&self) -> Vec<alicat_core::model::DeviceConfig> { self.cfg_devices.clone() }
    fn audit(&mut self, level: &str, message: &str) { self.logs.push((level.to_string(), message.to_string())); }
    fn change_gas(&mut self, device_id: &str, gas: &str) -> Result<(), String> {
        self.push(ControlCommand::Gas { device_id: device_id.to_string(), gas: gas.to_string() })
    }
    fn queue_step(&mut self, device_id: &str, value: f64, hold_s: f64) -> Result<(), String> {
        self.push(ControlCommand::Set { device_id: device_id.to_string(), value, hold_s })
    }
    fn read_register(&mut self, device_id: &str, reg: i64) -> Result<String, String> {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        self.push(ControlCommand::ReadRegister { device_id: device_id.to_string(), reg, reply: tx })?;
        Self::await_reply(rx)
    }
    fn write_register_same(&mut self, device_id: &str, reg: i64) -> Result<alicat_core::registers::RegisterSameResult, String> {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        self.push(ControlCommand::WriteRegisterSame { device_id: device_id.to_string(), reg, reply: tx })?;
        Self::await_reply(rx)
    }
    fn read_units(&mut self, device_id: &str) -> Result<String, String> {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        self.push(ControlCommand::ReadUnits { device_id: device_id.to_string(), reply: tx })?;
        Self::await_reply(rx)
    }
    fn read_table(&mut self, device_id: &str) -> Result<String, String> {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        self.push(ControlCommand::ReadTable { device_id: device_id.to_string(), reply: tx })?;
        Self::await_reply(rx)
    }
    fn write_register(&mut self, device_id: &str, reg: i64, value: i64, expect_current: i64) -> Result<alicat_core::registers::RegisterWriteResult, String> {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        self.push(ControlCommand::WriteRegister { device_id: device_id.to_string(), reg, value, expect_current, reply: tx })?;
        Self::await_reply(rx)
    }
}

#[derive(Clone, Debug)]
pub struct LogEntry { pub time: String, pub level: String, pub text: String }

/// LogPanel.max_entries in the Python reference: the panel keeps only the newest 1000 rows.
pub const MAX_LOG_ENTRIES: usize = 1000;

/// log_panel.CONDITION_PREFIXES: an INFO message whose raw text starts with one of these is shown as a
/// 工况 (COND) row.
pub const LOG_CONDITION_PREFIXES: [&str; 4] = ["应用成功：", "全部归零完成", "部分归零", "手动设定 "];

/// log_panel.SUCCESS_TOKENS / LogEntry.success: stored on the Python entry (not painted by the Rust panel).
pub const LOG_SUCCESS_TOKENS: [&str; 6] = ["成功", "已连接", "已加载", "已归零", "完成", "恢复正常"];

/// log_panel.classify_level((level or "INFO").upper(), message): WARNING → WARN; INFO whose raw message
/// (untrimmed) starts with a LOG_CONDITION_PREFIXES entry → COND; everything else keeps the upper-cased
/// level (unknown levels stay as they are, like "FOO" → "FOO"). Rust's legacy spellings "CONDITION" /
/// "工况" (COND) and the Chinese display words 告警 / 错误 / 调试 are normalised to the Python tokens
/// INFO / COND / WARN / ERROR / DEBUG so that the stored level equals what Python's LogPanel keeps.
pub fn classify_log_level(level: &str, message: &str) -> String {
    let raw = if level.is_empty() { "INFO".to_string() } else { level.to_uppercase() };
    let mapped = match raw.as_str() {
        "WARNING" => "WARN".to_string(),
        "CONDITION" | "COND" | "工况" => "COND".to_string(),
        "告警" => "WARN".to_string(),
        "错误" => "ERROR".to_string(),
        "调试" => "DEBUG".to_string(),
        other => other.to_string(),
    };
    if mapped == "INFO" && LOG_CONDITION_PREFIXES.iter().any(|p| message.starts_with(p)) { return "COND".to_string(); }
    mapped
}

/// log_panel.append: success = level in (INFO, COND) and any SUCCESS_TOKENS in message (kept on the entry).
pub fn log_entry_success(level: &str, message: &str) -> bool {
    (level == "INFO" || level == "COND") && LOG_SUCCESS_TOKENS.iter().any(|t| message.contains(t))
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum LogFilter { All, Condition, Info, Warn, Error }

impl LogFilter {
    pub fn label(&self) -> &'static str {
        match self { LogFilter::All => "全部", LogFilter::Condition => "工况", LogFilter::Info => "信息", LogFilter::Warn => "告警", LogFilter::Error => "错误" }
    }
    pub fn matches(&self, e: &LogEntry) -> bool {
        match self {
            LogFilter::All => true,
            LogFilter::Condition => e.level == "CONDITION" || e.level == "COND" || e.level == "工况",
            LogFilter::Info => e.level == "INFO" || e.level == "信息",
            LogFilter::Warn => e.level == "WARN" || e.level == "告警" || e.level == "WARNING",
            LogFilter::Error => e.level == "ERROR" || e.level == "错误",
        }
    }
}

pub fn hhmmss() -> String { Local::now().format("%H:%M:%S").to_string() }

/// main_window._memory_summary(): values shown on the settings 运行 page (private/working-set MiB, peak private MiB,
/// watchdog level, trend/card history points, log rows, configured poll interval).
#[derive(Debug, Clone)]
pub struct MemorySummary {
    pub memory_mb: f64,
    pub working_set_mb: f64,
    pub peak_mb: f64,
    pub level: &'static str,
    pub trend_points: usize,
    pub log_rows: usize,
    pub poll_ms: i64,
}


/// main_window.__init__ schedules the first connect with `_later(250, self.connect_clicked)`.
pub const STARTUP_CONNECT_DELAY_MS: u64 = 250;

/// Python MainWindow.__init__ (≈561–565): "Demo starts with simulated hardware. A real profile starts
/// connecting only after the first explicit scan has been confirmed; later launches reconnect
/// automatically." — `if demo or (cfg.ui_scan_confirmed and cfg.devices): _later(250, self.connect_clicked)`.
/// Demo mode is connected by demo_from_config(autoconnect) already; this is the real-profile condition.
pub fn startup_connect_wanted(cfg: &AppConfig) -> bool {
    cfg.ui_scan_confirmed && !cfg.devices.is_empty()
}

/// Per-device transient-spike latch (device_card.DeviceCard._spike_until / _spike_shown / _was_negative).
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct SpikeLatch {
    /// Monotonic deadline (seconds on the caller's clock): while now < until, _transient_spike reports True.
    pub until: f64,
    /// _spike_shown: the value last published to the reading label's Qt dynamic property spike.
    pub shown: bool,
    /// _was_negative: sign of the previous actual reading.
    pub was_negative: bool,
}

/// device_card.DeviceCard._transient_spike (2880–2897) wrapped by _update_list (2911–2942): advance the
/// transient-spike latch one snapshot callback and return the spike flag.
///
/// Python:
///   history = [v for v in list(self._recent_actuals)[:-1][-6:] if v is not None]   # drop the current sample
///   if state.actual is None or len(history) < 3: return False
///   ordered = sorted(history); median = ordered[len(ordered) // 2]
///   scale = max(abs(median), full_scale * 0.01, 1e-9); jump = abs(actual - median) / scale * 100
///   if jump >= max(6.0, tolerance_pct * 2): _spike_until = now + 1.4
///   return now < _spike_until
/// _update_list: spike = state.online and _transient_spike(state) — an offline snapshot never latches, never
/// extends the deadline and never reports True; a negative reading followed by a non-negative one is a recovery:
/// the latch is cleared and the flag forced False for that poll (2926–2931).
/// recent is the per-device _recent_actuals list INCLUDING this poll's sample as its last element (Python appends
/// it in update_snapshot at 2625 before calling _update_list; Rust's record_recent_actuals does the same).
///
/// At reference 3138d28 the flag is only stored through setProperty("spike", spike) on the actual QLabel; no
/// stylesheet, theme rule or paint code reads that property (theme.py has no spike selector, and _update_list
/// picks the reading colour without the latch, 2950–2954). The latch therefore never changes what is drawn;
/// Rust keeps the same state machine for parity and nothing in the painters reads it.
pub fn transient_spike_tick(latch: &mut SpikeLatch, actual: Option<f64>, online: bool, recent: &[Option<f64>], tolerance_pct: f64, full_scale: f64, now: f64) -> bool {
    let was_negative = latch.was_negative;
    let negative = actual.map(|v| v < 0.0).unwrap_or(false);
    latch.was_negative = negative;
    if was_negative && !negative { latch.until = 0.0; latch.shown = false; }
    let mut spike = false;
    if online {
        // _transient_spike: the current (last) sample is excluded, then the six samples before it, skipping gaps
        let end = recent.len().saturating_sub(1);
        let start = end.saturating_sub(6);
        let mut history: Vec<f64> = recent[start..end].iter().filter_map(|v| *v).collect();
        if let Some(value) = actual {
            if history.len() >= 3 {
                history.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
                let median = history[history.len() / 2];
                let scale = median.abs().max(full_scale * 0.01).max(1e-9);
                let jump = (value - median).abs() / scale * 100.0;
                if jump >= (tolerance_pct * 2.0).max(6.0) { latch.until = now + 1.4; }
                spike = now < latch.until;
            }
        }
    }
    if was_negative && !negative { latch.until = 0.0; spike = false; }
    latch.shown = spike;
    spike
}

pub struct UiState {
    pub cfg: AppConfig,
    pub config_label: String,
    pub demo: bool,
    /// main_window._identity_known (653, 3374, 3892–3894, 4177): whether the wiring identity is known. The device
    /// panel shows the card board / filter bar / action bar — and the view toggle is enabled — only while
    /// `identity_known || connected` (_update_identity_ui: `show = bool(self._identity_known or self.connected)`);
    /// otherwise the dashed "尚未扫描设备" placeholder is shown. Starts as `cfg.ui_scan_confirmed or demo`; a
    /// successful connect (real or demo) or an applied scan sets it true; leaving demo recomputes
    /// `cfg.ui_scan_confirmed and cfg.devices`.
    pub identity_known: bool,
    /// main_window._pre_demo_cfg (572, 3835, 3885–3887): the real-profile configuration saved before demo mode
    /// rewrites the in-memory cfg (demo nameplate labels from start_simulator). Leaving demo restores it
    /// (_restore_real_profile); None outside demo (or before any demo entry).
    pub pre_demo_cfg: Option<AppConfig>,
    pub read_only: bool,
    pub engine: Option<EngineHandle>,
    pub stats: Option<ExperimentStats>,
    /// main_window._experiment_idle_timer (660–663): single-shot 60 s timer armed by a successful shut-all
    /// (3684), stopped by a successful apply (5754) or a workbook load (3137). When it fires
    /// _settle_experiment_idle (5745–5747) closes the active experiment at its last real activity.
    pub stats_idle_due: Option<Instant>,
    pub stats_path: PathBuf,
    pub profile_path: PathBuf,
    pub config_path_override: Option<PathBuf>,
    pub logger: Option<SessionLogger>,
    pub session_base: PathBuf,
    pub session_dir: Option<PathBuf>,
    pub log_search: String,
    pub log_search_open: bool,
    pending_logs: Arc<Mutex<Vec<(String, String)>>>,
    /// Raw serial frames captured by the direct-connect bus: (port_id, direction, text). Drained
    /// into raw_serial.log on the UI thread (port of worker.py raw_logger=self.session.raw).
    raw_queue: Arc<Mutex<Vec<(String, String, String)>>>,
    pub snapshots: Vec<DeviceSnapshot>,
    pub connected: bool,
    pub connect_message: String,
    pub connect_failed: bool,
    /// worker._connect_attempts: consecutive failed connect attempts since the last explicit connect request
    /// or the last successful connect. Drives the retry backoff min(30, 2 ** min(attempts, 5)) s.
    pub connect_attempts: u32,
    /// worker._next_connect_retry: when the supervisor may attempt the transport again while disconnected.
    /// Set by a failed connect, cleared on success and on an explicit connect request.
    pub next_connect_retry: Option<Instant>,
    /// main_window._connection_log_sig: (device_id, online, error) per snapshot when the per-device 设备连接 lines were last logged; reset on disconnect.
    pub connection_log_sig: Option<Vec<(String, bool, String)>>,
    pub workbook: Option<WorkbookData>,
    pub workbook_path: String,
    pub selected_condition: Option<usize>,
    pub logs: Vec<LogEntry>,
    /// main_window._append_log dedup table: last accepted instant for each raw (level, message) pair.
    log_recent: std::collections::HashMap<(String, String), Instant>,
    /// Test hook: substitute clock for push_log's dedup window (None = std::time::Instant::now).
    pub log_clock: Option<Instant>,
    pub log_filter: LogFilter,
    pub filter_device: String,
    pub filter_status: String,
    pub filter_kind: String,
    pub search: String,
    pub last_poll: Option<Instant>,
    /// Test hook: when true, tick() does not poll the engine (keeps hand-crafted snapshots stable).
    pub freeze_poll: bool,
    /// Per-device card runtime tracking (see update_card_tracking): settle phase, recent flow samples and the gas-supply monitor.
    pub card_settle: std::collections::BTreeMap<String, alicat_core::view_state::SettleTracker>,
    pub card_recent: std::collections::BTreeMap<String, Vec<Option<f64>>>,
    /// main_window._trend_history: per-device ring of TrendPoints for the card trend charts, appended by
    /// append_trends every snapshot callback while connected (bounded by trend_capacity(); 2400 points / 1800 s at
    /// the default 200 ms poll). Cleared by workbook load, leaving demo, applying scan results and reset_buffers;
    /// kept across a plain disconnect like Python. NOT trend_shed while the memory watchdog has shed collection.
    pub trend_history: std::collections::BTreeMap<String, std::collections::VecDeque<crate::ui::trend::TrendPoint>>,
    /// One actual-flow sample per poll for the grid dial's observation window (port of
    /// device_card._recent_actuals: None while offline; capped at 60, dropping the oldest 20).
    pub recent_actuals: std::collections::BTreeMap<String, Vec<Option<f64>>>,
    /// device_card.DeviceCard transient-spike latch per device (_spike_until / _spike_shown / _was_negative),
    /// advanced by update_card_tracking through transient_spike_tick. State parity only: the reference reading
    /// colour ignores the latch and no stylesheet keys on the Qt spike property, so the painters ignore it too.
    pub spike_latch: std::collections::BTreeMap<String, SpikeLatch>,
    card_sig: std::collections::BTreeMap<String, String>,
    pub supply_monitor: alicat_core::supply::SupplyMonitor,
    pub supply_warnings: std::collections::BTreeMap<String, alicat_core::supply::SupplyWarning>,
    supply_log_seen: std::collections::BTreeMap<String, String>,
    /// main_window._alarm_seen: per-device alarm set last seen on the card — identity (numbers → "#") →
    /// (raw text, status tone). The mirror only logs when this set changes.
    alarm_seen: std::collections::BTreeMap<String, std::collections::BTreeMap<String, (String, &'static str)>>,
    /// main_window._alarm_clear_at: per-device monotonic second the alarm set went empty (4 s hold before 告警解除).
    alarm_clear_at: std::collections::BTreeMap<String, f64>,
    /// main_window._alarm_logged: per-device alarm set already announced in the run log.
    alarm_logged: std::collections::BTreeMap<String, std::collections::BTreeMap<String, (String, &'static str)>>,
    /// main_window._bore_noticed (3571–3585): devices already told 「管径未配置…」 this session (never cleared).
    bore_noticed: std::collections::BTreeSet<String>,
    pub poll_ms: f64,
    /// Peak private memory MiB seen by memory_summary/refresh_memory_peak (Watchdog.peak_mb).
    pub memory_peak_mb: f64,
    /// Watchdog.level: sticky ok → warn → shed → exit ladder (memory.py Watchdog.update returns a step only when it rises).
    pub memory_level: &'static str,
    pub memory_reduced: bool,
    pub trend_shed: bool,
    pub last_memory_check: Option<Instant>,
    pub memory_sample: Option<alicat_core::memory::MemorySample>,
    /// Set when the memory watchdog reaches exit; MainView sends ViewportCommand::Close (Python self.close()).
    pub exit_requested: bool,
    pub started: Instant,
    pub connected_at: Option<Instant>,
    pub action_note: String,
    /// The most recent apply of the session (None until an apply ran).
    pub last_apply: Option<LastApply>,
    /// R295 (#15): Python main_window.applied_history — indices of conditions that were successfully applied in
    /// this experiment (cleared with last_apply on workbook / column changes; drives the 「已执行」 status pill).
    pub applied_history: std::collections::BTreeSet<usize>,
    /// When the last successful apply finished (drives the strip's "当前工况 {时长}" hold label,
    /// like main_window._condition_applied_at: set on apply success, cleared on a successful shut).
    pub condition_applied_at: Option<Instant>,
    /// Per-sheet visible columns of the loaded workbook (port of main_window._sheet_visible_columns:
    /// sheet -> upper-case letters); None until a workbook was loaded.
    pub sheet_visible_columns: Option<std::collections::BTreeMap<String, std::collections::BTreeSet<String>>>,
    /// Config key of the loaded workbook (port of main_window._table_columns_key):
    /// sha256(path|repr(sheets)|repr(headers))[:16].
    pub table_columns_key: String,
    /// The complete workbook of the last load (all conditions, unfiltered): _apply_sheet_columns
    /// re-filters from this list when the column choice changes, like Python's self.workbook.
    pub workbook_full: Option<alicat_core::model::WorkbookData>,
    // ---- link source Excel (main_window._source_linked / _pending_edits / _edited_cells) ----
    pub source_linked: bool,
    /// Edited source cells: (sheet, source_row, LETTER).
    pub edited_cells: std::collections::BTreeSet<(String, i64, String)>,
    /// Table edits waiting to be written to the source workbook; None = blank cell.
    pub pending_edits: std::collections::BTreeMap<(String, i64, String), Option<String>>,
    /// _source_sync_guard: ignore watcher echoes until this instant.
    pub source_sync_guard_until: Option<Instant>,
    /// mtime of the last write we made to the source (echo detection).
    pub source_expected_mtime: Option<std::time::SystemTime>,
    /// Pending coalesced reload of an externally saved source workbook (400 ms timer).
    pub source_reload_at: Option<Instant>,
    /// main_window._status_detail text (e.g. 源 Excel 正被占用，未写入).
    pub status_detail: String,
    /// Running hold window (保温) with its steady-state summary recorder, if any.
    /// Poll-based source-file watcher (QFileSystemWatcher substitute): path being watched, its
    /// last seen mtime and the last time we polled it (throttled to 250 ms).
    pub source_watch_path: String,
    pub source_watch_mtime: Option<std::time::SystemTime>,
    pub source_watch_checked_at: Option<Instant>,
    pub dwell: Option<DwellState>,
    pub auto_step: bool,
    pub demo_latency_s: f64,
    pub view_mode: ViewMode,
    pub bridge: Option<Arc<Mutex<ControlBridge>>>,
    /// The bridge's command queue (cloned at attach time so taking commands never needs the
    /// bridge lock, which the control-port worker holds while waiting for a register reply).
    bridge_queue: Option<Arc<Mutex<Vec<ControlCommand>>>>,
    /// Control-port "set"/"zero" steps queued by drain_bridge (device_id, value, hold_s). The view executes
    /// them through the same manual-setpoint path the card editor uses (Python _run_control_step ->
    /// _manual_setpoint_requested) and owns the auto-zero deadlines (QTimer.singleShot in _run_control_step).
    pub control_set_requests: Vec<(String, f64, f64)>,
    /// Control-port "gas" requests queued by drain_bridge; the view executes them through the same UI path
    /// as picking a gas in the card menu (change_gas_selected: write, config persistence, log, toast).
    pub control_gas_requests: Vec<(String, String)>,
}

fn offline_snapshot(device: &alicat_core::model::DeviceConfig) -> DeviceSnapshot {
    DeviceSnapshot {
        device_id: device.id.clone(), unit_id: device.unit_id.clone(), gas: device.gas.clone(),
        online: false, unit_label: device.unit.clone(), ..DeviceSnapshot::default()
    }
}

/// One source cell as the status strip shows it (port of main_window._source_text):
/// booleans are 是/否, numbers lose a trailing .0 (and use 10 significant digits otherwise),
/// text collapses runs of whitespace.
pub fn source_cell_text(value: &serde_json::Value) -> String {
    match value {
        serde_json::Value::Null => String::new(),
        serde_json::Value::Bool(b) => if *b { "是".to_string() } else { "否".to_string() },
        serde_json::Value::Number(n) => {
            let f = n.as_f64().unwrap_or(f64::NAN);
            if f.is_finite() && f.fract() == 0.0 && f.abs() < 1e15 { format!("{}", f as i64) }
            else if f.is_finite() { alicat_core::util::format_g(f, 10) }
            else { n.to_string() }
        }
        serde_json::Value::String(s) => s.split_whitespace().collect::<Vec<_>>().join(" "),
        other => other.to_string(),
    }
}

/// Zero-based index of a spreadsheet column letter ("A" -> 0, "AA" -> 26), like _col_index.
fn column_index(letter: &str) -> usize {
    let mut index = 0usize;
    for ch in letter.chars() {
        let d = ch.to_ascii_uppercase() as u8;
        if !(b'A'..=b'Z').contains(&d) { continue; }
        index = index * 26 + (d - b'A') as usize + 1;
    }
    index.saturating_sub(1)
}


impl UiState {
    pub fn new(cfg: AppConfig, config_label: String, demo: bool, read_only: bool) -> Self {
        let identity_known = cfg.ui_scan_confirmed || demo; // main_window.__init__ 653
        // main_window.__init__ 572: self._pre_demo_cfg = copy.deepcopy(cfg) if demo else None (taken before demo labels)
        let pre_demo_cfg = if demo { Some(cfg.clone()) } else { None };
        let snapshots = cfg.devices.iter().filter(|d| d.enabled).map(offline_snapshot).collect();
        let view_mode = if cfg.ui_view_mode == "grid" { ViewMode::Grid } else { ViewMode::List };
        Self {
            stats_path: alicat_core::config::app_data_dir().join("experiment_stats.json"),
            profile_path: alicat_core::config::app_data_dir().join("daemon_profile.json"),
            config_path_override: None,
            logger: None,
            session_base: alicat_core::config::logs_dir(),
            session_dir: None,
            log_search: String::new(),
            log_search_open: false,
            log_recent: std::collections::HashMap::new(),
            log_clock: None,
            stats: None, stats_idle_due: None,
            cfg, config_label, demo, read_only, identity_known, pre_demo_cfg, engine: None,
            pending_logs: Arc::new(Mutex::new(Vec::new())),
            raw_queue: Arc::new(Mutex::new(Vec::new())),
            snapshots, connected: false, connect_message: String::new(), connect_failed: false, connect_attempts: 0, next_connect_retry: None, connection_log_sig: None,
            workbook: None, workbook_path: String::new(), selected_condition: None,
            logs: Vec::new(), log_filter: LogFilter::All,
            filter_device: String::new(), filter_status: "全部状态".into(), filter_kind: "按设备类型".into(),
            search: String::new(), last_poll: None, freeze_poll: false,
            card_settle: std::collections::BTreeMap::new(), card_recent: std::collections::BTreeMap::new(), trend_history: std::collections::BTreeMap::new(), card_sig: std::collections::BTreeMap::new(), recent_actuals: std::collections::BTreeMap::new(), spike_latch: std::collections::BTreeMap::new(),
            supply_monitor: alicat_core::supply::SupplyMonitor::new(4.0, 3.0), supply_warnings: std::collections::BTreeMap::new(), supply_log_seen: std::collections::BTreeMap::new(),
            alarm_seen: std::collections::BTreeMap::new(), alarm_clear_at: std::collections::BTreeMap::new(), alarm_logged: std::collections::BTreeMap::new(),
            bore_noticed: std::collections::BTreeSet::new(),
            poll_ms: 0.0, memory_peak_mb: 0.0, memory_level: "ok", memory_reduced: false, trend_shed: false, last_memory_check: Some(Instant::now()), memory_sample: None, exit_requested: false, started: Instant::now(),
            connected_at: None, action_note: String::new(), last_apply: None, applied_history: std::collections::BTreeSet::new(), condition_applied_at: None, sheet_visible_columns: None, table_columns_key: String::new(), workbook_full: None, dwell: None, auto_step: false, source_linked: false, edited_cells: std::collections::BTreeSet::new(), pending_edits: std::collections::BTreeMap::new(), source_sync_guard_until: None, source_expected_mtime: None, source_reload_at: None, status_detail: String::new(), source_watch_path: String::new(), source_watch_mtime: None, source_watch_checked_at: None, demo_latency_s: 0.012,
            view_mode,
            bridge: None, bridge_queue: None, control_set_requests: Vec::new(), control_gas_requests: Vec::new(),
        }
    }

    /// Build a demo state from a config file (used by --demo and snapshot tests).
    pub fn demo_from_config(cfg: AppConfig, config_label: String, read_only: bool, autoconnect: bool) -> Self {
        let mut state = UiState::new(cfg, config_label, true, read_only);
        state.start_simulator();
        if autoconnect { state.connect(); }
        state
    }

    fn start_simulator(&mut self) {
        if self.engine.is_some() { return; }
        // demo uses the lab nameplate labels (in memory only; never persisted)
        alicat_core::demo_profile::apply_demo_labels(&mut self.cfg);
        match SimulatorBus::new(&self.cfg.devices, self.demo_latency_s, self.read_only, 0.0) {
            Ok(bus) => {
                let sink = self.pending_logs.clone();
                let engine = Engine::with_log(self.cfg.clone(), Box::new(bus), Some(Box::new(move |level, msg| {
                    if let Ok(mut g) = sink.lock() { g.push((level.to_string(), msg.to_string())); }
                })));
                self.engine = Some(EngineHandle::direct(engine));
                self.push_log("INFO", "演示模式：模拟器已启动".to_string());
            }
            Err(e) => self.push_log("ERROR", format!("模拟器启动失败：{e}")),
        }
    }

    /// Explicit connect request (main_window.connect_clicked → worker.connect_devices): resets the worker's
    /// auto-connect streak (_connect_attempts = 0, _next_connect_retry = 0.0) and attempts the transport once.
    pub fn connect(&mut self) {
        self.connect_attempts = 0;
        self.next_connect_retry = None;
        self.connect_attempt();
    }

    /// worker._do_connect: one transport connect attempt on the existing engine. A failed attempt grows the
    /// streak and schedules the supervisor retry min(30, 2 ** min(attempts, 5)) s later (2, 4, 8, 16, 30, 30 …);
    /// UiState::tick fires the retry while disconnected and the deadline passed. A successful attempt resets
    /// the streak and, when earlier attempts had failed, logs the worker's recovery line.
    fn connect_attempt(&mut self) {
        let Some(engine) = self.engine.as_mut() else { return; };
        let was_attempt = self.connect_attempts;
        let result = engine.connect();
        self.connected = result.connected;
        self.connect_failed = !result.connected;
        self.connect_message = result.message.clone();
        if result.connected {
            self.connected_at = Some(Instant::now());
            self.snapshots = engine.snapshot_list();
        } else {
            // main_window.on_connected: last snapshots = {s.device_id: s for s in result.snapshots}
            self.snapshots = result.snapshots.clone();
        }
        // main_window.on_connected (3373–3377): a successful real connect marks the wiring identity as known and
        // persists it once — `if not self.demo and not self.cfg.ui_scan_confirmed: self.cfg.ui_scan_confirmed = True;
        // self._persist_config()` — so the next launch auto-connects (R142 startup_connect_wanted). Python
        // debounces the write 250 ms (CONFIG_WRITE_DELAY_MS); Rust saves synchronously like its other config writes.
        // A failed save is a WARN and leaves the flag set in memory for this session.
        if result.connected {
            // main_window.on_connected 3374: if result.connected: self._identity_known = True (before the persist)
            self.identity_known = true;
        }
        if result.connected && !self.demo && !self.cfg.ui_scan_confirmed {
            self.cfg.ui_scan_confirmed = true;
            if let Err(e) = alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref()) {
                self.push_log("WARN", format!("保存配置失败：{e}"));
            }
        }
        // worker._do_connect: the counter and its WARN are emitted before the result reaches on_connected
        // (which logs the ERROR and the engine warnings below).
        if result.connected {
            self.connect_attempts = 0;
            self.next_connect_retry = None;
        } else {
            self.connect_attempts = self.connect_attempts.saturating_add(1);
            let delay = 2.0_f64.powi(self.connect_attempts.min(5) as i32).min(30.0);
            self.next_connect_retry = Some(Instant::now() + Duration::from_secs_f64(delay));
            self.push_log("WARN", format!("自动连接失败（第 {} 次）：{}；{:.0}s 后重试。", self.connect_attempts, result.message, delay));
        }
        // main_window.on_connected: a failed connection logs its message as ERROR; engine warnings are WARN; the
        // per-device 设备连接 lines are logged only when the (device_id, online, error) signature changes.
        if !result.connected { self.push_log("ERROR", result.message.clone()); }
        for warning in &result.warnings { self.push_log("WARN", warning.clone()); }
        let sig: Vec<(String, bool, String)> = result.snapshots.iter().map(|s| (s.device_id.clone(), s.online, s.error.clone())).collect();
        if self.connection_log_sig.as_ref() != Some(&sig) {
            self.connection_log_sig = Some(sig);
            for snap in &result.snapshots {
                let label = self.cfg.devices.iter().find(|d| d.id == snap.device_id).map(|d| d.label.clone()).unwrap_or_else(|| snap.device_id.clone());
                if snap.online {
                    self.push_log("INFO", format!("设备连接：{label} · Unit {} · 在线", snap.unit_id));
                } else {
                    let mut line = format!("设备连接：{label} · Unit {} · 离线", snap.unit_id);
                    if !snap.error.is_empty() { line.push_str(&format!("（{}）", snap.error)); }
                    self.push_log("WARN", line);
                }
            }
        }
        // worker._do_connect after connected.emit / main_window.on_connected
        if result.connected {
            if was_attempt > 0 {
                self.push_log("INFO", format!("自动连接恢复成功（此前失败 {was_attempt} 次）。"));
            }
            let total = result.snapshots.len();
            let online = result.snapshots.iter().filter(|s| s.online).count();
            if total > 0 && online == 0 {
                self.push_log("WARN", "串口已打开但没有设备响应；将继续按设备进行轮询重试。".to_string());
            }
        } else {
            // main_window.on_connected failure tail: the supervisor keeps retrying in the background
            self.push_log("WARN", "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。".to_string());
        }
        self.drain_logs();
        self.last_poll = Some(Instant::now());
        self.sync_bridge();
    }

    pub fn disconnect(&mut self) {
        if let Some(engine) = self.engine.as_mut() { engine.disconnect(); }
        self.connected = false;
        // main_window.stop_worker: _connection_log_sig = None
        self.connection_log_sig = None;
        self.connected_at = None;
        self.reset_card_tracking();
        self.drain_logs();
        self.sync_bridge();
    }

    pub fn toggle_demo(&mut self) {
        if self.demo {
            // main_window.set_demo_mode 3832–3833: `if self.worker: self.stop_worker()` runs for BOTH directions —
            // leaving demo stops the simulator worker/engine as well (no worker survives the mode switch; Python's
            // worker is what later emits the read-only "链路保持不变" line, so a stale engine must not outlive demo).
            if self.engine.is_some() {
                if self.connected { self.disconnect(); }
                self.engine = None;
            }
            self.demo = false;
            self.restore_real_profile();
            self.push_log("INFO", "已退出演示模式：演示设备与连接已清理。".into());
            // main_window._rebuild_after_mode_switch → _rebuild_cards (3864) → _make_card: the restored real profile's
            // unit declarations are reported again.
            self.log_card_unit_declarations();
        } else {
            // Demo and read-only are opposite promises (Python set_demo_mode: "Turning demo on
            // leaves read-only first") — the switch logs 只读安全模式已关闭 before the simulator starts.
            if self.read_only { self.set_read_only(false); }
            // main_window.set_demo_mode(True): if self.worker: self.stop_worker() — stop whatever engine is live first
            // (start_simulator keeps an existing engine and would otherwise connect the real bus in demo mode)
            if self.engine.is_some() {
                if self.connected { self.disconnect(); }
                self.engine = None;
            }
            // main_window.set_demo_mode 3835: self._pre_demo_cfg = copy.deepcopy(self.cfg) before _apply_demo_labels
            self.pre_demo_cfg = Some(self.cfg.clone());
            // main_window.set_demo_mode(True) logs 演示模式已开启。 after clearing read-only and before the rebuild
            self.push_log("INFO", "演示模式已开启。".into());
            self.demo = true;
            self.start_simulator();
            self.connect();
            // main_window._rebuild_after_mode_switch → _rebuild_cards (3864) → _make_card: the demo cards' unit
            // declarations are reported (after 演示模式已开启。 / the simulator start).
            self.log_card_unit_declarations();
        }
    }

    /// main_window._restore_real_profile (3883–3913) — undo the in-memory demo overrides when demo mode is left:
    /// restore cfg from the _pre_demo_cfg backup (or reload the real profile like load_config() when there is none),
    /// retarget the workbook conditions against the real mappings, recompute _identity_known, drop the demo session's
    /// tracking/edits/supply verdicts and put the real profile's enabled devices back as offline snapshots
    /// (_last_snapshots = {}, _rebuild_cards). The workbook itself is untouched.
    fn restore_real_profile(&mut self) {
        let backup = self.pre_demo_cfg.take();
        self.cfg = match backup {
            Some(cfg) => cfg,
            None => {
                // Python: self.cfg = copy.deepcopy(backup) if backup is not None else load_config()
                let path = self.config_path_override.clone();
                match alicat_core::config::load_config(path.as_deref()) {
                    Ok(cfg) => cfg,
                    Err(e) => { self.push_log("WARN", format!("读取配置失败：{e}")); self.cfg.clone() }
                }
            }
        };
        // Demo mode forces every mapping to be associated; the real profile has to drop those associations/targets again
        // (main_window 3902–3905: if self.workbook is not None: retarget_conditions(self.conditions, self.cfg.excel.mappings))
        if let Some(wb) = self.workbook.as_mut() {
            alicat_core::excel::retarget_conditions(&mut wb.conditions, &self.cfg.excel.mappings);
        }
        // main_window 3892–3894: self._identity_known = bool(self.cfg.ui_scan_confirmed and self.cfg.devices)
        self.identity_known = self.cfg.ui_scan_confirmed && !self.cfg.devices.is_empty();
        // _trend_history.clear(); _supply_warnings.clear(); supply_monitor.reset(); _connection_log_sig = None
        // (reset_card_tracking also drops card_settle/card_recent/card_sig/recent_actuals/supply_log_seen)
        self.reset_card_tracking();
        self.connection_log_sig = None;
        // _edited_cells.clear(); _pending_edits.clear()
        self.edited_cells.clear();
        self.pending_edits.clear();
        // _last_snapshots = {} then _rebuild_cards: the real profile's enabled devices are listed offline again (no
        // simulated readings survive the demo session); connected/state was already cleared by disconnect()
        // main_window._restore_real_profile 3895: self._trend_history.clear()
        self.trend_history.clear();
        self.connected = false;
        self.snapshots = self.cfg.devices.iter().filter(|d| d.enabled).map(offline_snapshot).collect();
        // _set_state("disconnected", "已退出演示模式")
        self.status_detail = "已退出演示模式".to_string();
    }

    pub fn set_read_only(&mut self, value: bool) {
        if value == self.read_only { return; }
        self.read_only = value;
        if let Some(engine) = self.engine.as_mut() { engine.set_read_only(value); }
        self.sync_bridge();
        // main_window.set_read_only_mode 3968–3972: INFO 「只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。」
        // or 「只读安全模式已关闭。」 (the Rust-only suffix 「：写入控制已恢复」 was never Python's wording).
        if value { self.push_log("INFO", "只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。".into()); }
        else { self.push_log("INFO", "只读安全模式已关闭。".into()); }
        // main_window.set_read_only_mode 3963–3964: `if self.worker: self.worker.set_read_only(self.read_only)` →
        // worker._do_read_only (worker.py 384–391): engine.set_read_only(flag) and the worker's queued INFO line
        // 「已切换到只读模式（链路保持不变）。」 / 「已退出只读模式（链路保持不变）。」 lands right after the main
        // window's line. A live engine stands in for Python's worker: stop_worker clears it (disconnect_everything,
        // both directions of toggle_demo), so without a worker only the main line is logged.
        if self.engine.is_some() {
            self.push_log("INFO", if value { "已切换到只读模式（链路保持不变）。" } else { "已退出只读模式（链路保持不变）。" }.into());
        }
    }

    /// main_window._make_card (1540–1555; reached from _rebuild_cards / _build_board / _set_view_mode): for every
    /// enabled device whose enabled workbook mapping declares a unit (mapping.unit, filled by
    /// parse_declared_unit), log how the card's numbers relate to the instrument unit — once per card build:
    ///   device unit differs → "{label}: 表头声明 {declared}，设备单位 {device_unit}；显示与写入按 {factor:g} 换算。"
    ///     (factor = device_card._display_factor(): conversion_factor(device_unit, declared), 1.0 when unknown)
    ///   same, or the device unit is unusable → "{label}: 表头单位 {declared} 与设备一致，无需换算。"
    /// Mapping lookup mirrors Python's self._mappings = {m.device_id: m for m in cfg.excel.mappings if m.enabled}:
    /// the last enabled mapping for an id wins; disabled devices and disabled mappings are skipped. A mapping that
    /// declares no unit says nothing. INFO lines only; nothing is persisted.
    pub fn log_card_unit_declarations(&mut self) {
        let mut lines: Vec<String> = Vec::new();
        for device in self.cfg.devices.iter().filter(|d| d.enabled) {
            let Some(mapping) = self.cfg.excel.mappings.iter().filter(|m| m.enabled && m.device_id == device.id).last() else { continue; };
            let declared = mapping.unit.clone();
            if declared.is_empty() { continue; }
            let device_unit = alicat_core::units::normalize_unit(&device.unit);
            if !device_unit.is_empty() && device_unit != declared {
                let factor = alicat_core::units::conversion_factor(&device_unit, &declared).unwrap_or(1.0);
                lines.push(format!("{}: 表头声明 {}，设备单位 {}；显示与写入按 {} 换算。", device.label, declared, device_unit, alicat_core::util::format_g(factor, 6)));
            } else {
                lines.push(format!("{}: 表头单位 {} 与设备一致，无需换算。", device.label, declared));
            }
        }
        for line in lines {
            self.push_log("INFO", line);
        }
    }

    pub fn load_workbook(&mut self, path: &str) -> bool {
        match excel::load_workbook_data(&self.cfg.excel, Some(path), &self.cfg.devices) {
            Ok(data) => {
                // Per-sheet column visibility, non-interactive path (port of main_window._apply_workbook):
                // workbook key -> saved choice in cfg.ui_sheet_columns -> normalized letters.
                let key = alicat_core::sheet_columns::workbook_key(&data);
                let saved = self.cfg.ui_sheet_columns.get(&key).cloned();
                let selections = alicat_core::sheet_columns::normalize_sheet_columns(&data, saved.as_ref());
                // Python persists only an explicit import or an existing saved choice (never a plain
                // auto-load), so an untouched workbook leaves the config alone.
                self.apply_workbook_data(data, path, &selections, saved.is_some())
            }
            Err(e) => {
                self.push_log("ERROR", format!("加载 Excel 失败：{e}"));
                self.action_note = "加载 Excel 失败".into();
                false
            }
        }
    }

    /// The screen half of a workbook load, shared by the plain load and the import preview dialog
    /// agreeing on a column choice (main_window._apply_workbook). `selections` maps sheet -> chosen
    /// letters; they are normalized against the workbook's headers, the conditions of sheets with
    /// no visible column are dropped, and when `persist` is true the normalized map is written to
    /// cfg.ui_sheet_columns[workbook_key] and the config is saved.
    pub fn apply_workbook_data(&mut self, mut data: alicat_core::model::WorkbookData, path: &str, selections: &alicat_core::sheet_columns::SheetColumns, persist: bool) -> bool {
        let key = alicat_core::sheet_columns::workbook_key(&data);
        let full = data.clone();
        let chosen = alicat_core::sheet_columns::to_config_selection(selections);
        let normalized = alicat_core::sheet_columns::normalize_sheet_columns(&data, Some(&chosen));
        data.conditions = alicat_core::sheet_columns::filter_conditions(&data.conditions, &normalized);
        self.sheet_visible_columns = Some(normalized.clone());
        self.table_columns_key = key.clone();
        self.workbook_full = Some(full);
        let n = data.conditions.len();
        let sheets = data.sheets.len();
        let first = !data.conditions.is_empty();
        let signature = data.stats.get("signature").and_then(|v| v.as_str()).unwrap_or("").to_string();
        let mut stats = ExperimentStats::with_path(self.stats_path.clone());
        let stats_changed = stats.open(path, &signature);
        // main_window._apply_workbook: changed = experiment_stats.open(...); the clock-reset line is logged later when
        // changed and no condition has been applied yet (the clock is tied to the workbook, not to source mappings).
        let timing_reset = stats_changed && stats.applied_count() == 0;
        self.stats = Some(stats);
        // main_window._apply_workbook 3137: self._experiment_idle_timer.stop() — loading a workbook cancels any
        // pending idle settle (the freshly opened clock must not be settled by the old shut's timer).
        self.stats_idle_due = None;
        let loaded_path = if data.path.is_empty() { path.to_string() } else { data.path.clone() };
        self.workbook_path = loaded_path.clone();
        // Python's _apply_workbook sets cfg.excel.path / header_signature on every load; the
        // diagnostics rule "还没有加载 Excel 工况表" and the settings dialog read that path.
        // (true-desktop finding on ustc-mw, 2026-12-21: loading via --excel left the path empty)
        self.cfg.excel.path = loaded_path;
        self.cfg.excel.header_signature = signature.clone();
        // Python persists after cfg.excel.path / header_signature are set (interactive import or an
        // existing saved choice): the config file carries the new path and the normalized columns.
        if persist {
            self.cfg.ui_sheet_columns.insert(key.clone(), alicat_core::sheet_columns::to_config_selection(&normalized));
            if let Err(e) = alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref()) {
                self.push_log("WARN", format!("保存列选择到配置失败：{e}"));
            }
        }
        // main_window._apply_workbook 3125: self._trend_history.clear() — a new workbook starts fresh trend histories.
        self.trend_history.clear();
        self.workbook = Some(data);
        self.selected_condition = if first { Some(0) } else { None };
        // Python _apply_workbook: applied_index = None, applied_history.clear()
        self.last_apply = None;
        self.applied_history.clear();
        // main_window._apply_workbook: the clock reset line precedes the load summary; then up to 20 workbook
        // warnings and the three condition/cell summary warnings (same wording / counts as Python)
        if timing_reset { self.push_log("INFO", "实验计时已随工作簿切换清零。".into()); }
        self.push_log("INFO", format!("已加载 {n} 条工况，{sheets} 个 sheet。"));
        let (warnings, bad, warned, abnormal) = {
            let wb = self.workbook.as_ref().unwrap();
            let bad = wb.conditions.iter().filter(|c| !c.errors.is_empty()).count();
            let warned = wb.conditions.iter().filter(|c| !c.warnings.is_empty()).count();
            let abnormal: usize = wb.conditions.iter().map(|cond| cond.source_values.keys().filter(|letter| !self.cell_anomalies(cond, letter).is_empty()).count()).sum();
            (wb.warnings.clone(), bad, warned, abnormal)
        };
        for warning in warnings.iter().take(20) { self.push_log("WARN", warning.clone()); }
        if bad > 0 { self.push_log("WARN", format!("有 {bad} 条工况存在列/量程错误，应用前会被拦截。")); }
        if warned > 0 { self.push_log("WARN", format!("有 {warned} 条工况使用了空值/精度回退，应用时会记录警告。")); }
        if abnormal > 0 { self.push_log("WARN", format!("有 {abnormal} 个已关联单元格异常（淡红色）；双击可编辑。")); }
        // main_window._apply_workbook 3155: self._rebuild_cards() → _make_card logs the unit declarations again.
        self.log_card_unit_declarations();
        self.action_note = format!("已加载 {n} 条工况");
        true
    }

    /// main_window._apply_sheet_columns: re-apply a column choice made in the import preview dialog
    /// to the workbook already loaded (the 显示列 button). The complete condition list lives in
    /// workbook_full, so widening the selection brings hidden conditions back; the table returns to
    /// the first condition and the applied mark / running dwell are cleared, as Python resets
    /// current_index, applied_index and applied_history.
    pub fn apply_sheet_columns(&mut self, selections: &alicat_core::sheet_columns::SheetColumns) {
        let Some(full) = self.workbook_full.clone() else { return; };
        let chosen = alicat_core::sheet_columns::to_config_selection(selections);
        let normalized = alicat_core::sheet_columns::normalize_sheet_columns(&full, Some(&chosen));
        self.sheet_visible_columns = Some(normalized.clone());
        let key = self.table_columns_key.clone();
        if !key.is_empty() {
            self.cfg.ui_sheet_columns.insert(key, alicat_core::sheet_columns::to_config_selection(&normalized));
            if let Err(e) = alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref()) {
                self.push_log("WARN", format!("保存列选择到配置失败：{e}"));
            }
        }
        let filtered = alicat_core::sheet_columns::filter_conditions(&full.conditions, &normalized);
        if let Some(wb) = self.workbook.as_mut() { wb.conditions = filtered; }
        self.cancel_dwell("列选择已更改");
        self.condition_applied_at = None;
        // Python _apply_sheet_columns: applied_index = None, applied_history.clear()
        self.last_apply = None;
        self.applied_history.clear();
        self.selected_condition = if self.conditions().is_empty() { None } else { Some(0) };
        let n = self.conditions().len();
        self.action_note = format!("已加载 {n} 条工况");
    }

    pub fn push_log(&mut self, level: &str, text: String) {
        // main_window._append_log: one line per event — a repeated identical (raw level, message) within
        // 3.0 s is the same event and is dropped (the accepted timestamp is not refreshed, so a persistent
        // repeat is accepted again once 3 s have passed since it was last recorded). The table is pruned
        // to the last 30 s when it grows beyond 400 entries. The dedup uses the raw level, before
        // LogPanel.append's classification, exactly like Python.
        let now = self.log_clock.unwrap_or_else(Instant::now);
        let key = (level.to_string(), text.clone());
        if let Some(&seen) = self.log_recent.get(&key) {
            if now.saturating_duration_since(seen) < std::time::Duration::from_millis(3000) { return; }
        }
        self.log_recent.insert(key, now);
        if self.log_recent.len() > 400 {
            let cutoff = now.checked_sub(std::time::Duration::from_secs(30));
            self.log_recent.retain(|_, &mut v| Some(v) >= cutoff);
        }
        self.ensure_logger();
        // LogPanel.append → classify_level: the entry stores the classified Python level token (INFO / COND /
        // WARN / ERROR / DEBUG); the session logger keeps receiving the raw level, as in Python (_append_log
        // writes session.ui_log(level, …) before log_panel.append).
        self.logs.push(LogEntry { time: hhmmss(), level: classify_log_level(level, &text), text: text.clone() });
        // Python LogPanel.append: len(self.entries) > self.max_entries (1000) drops the oldest rows.
        if self.logs.len() > MAX_LOG_ENTRIES { let drop = self.logs.len() - MAX_LOG_ENTRIES; self.logs.drain(0..drop); }
        if let Some(logger) = self.logger.as_mut() {
            logger.ui_log(level, &text, None);
            logger.event(level, &text, "", "");
        }
    }

    fn ensure_logger(&mut self) {
        if self.logger.is_some() { return; }
        let seq = NEXT_SESSION.fetch_add(1, Ordering::SeqCst);
        let stamp = format!("{}-{}-{}", Local::now().format("%Y%m%d-%H%M%S"), std::process::id(), seq);
        if let Ok(logger) = SessionLogger::new_in(&self.session_base, &stamp) {
            self.session_dir = Some(logger.path(""));
            self.logger = Some(logger);
        }
    }

    /// Write one measurement row per online device into the session measurements.csv.
    fn write_measurements(&mut self) {
        if self.logger.is_none() || self.snapshots.is_empty() { return; }
        let condition = self.selected().map(|c| c.display_name()).unwrap_or_default();
        let snaps = self.snapshots.clone();
        if let Some(logger) = self.logger.as_mut() {
            for snap in snaps.iter().filter(|s| s.online) { logger.measurement(&condition, snap); }
        }
    }

    /// Append a real ApplyResult to apply_log.csv.
    pub fn log_apply(&mut self, result: &ApplyResult) {
        if let Some(logger) = self.logger.as_mut() { logger.apply_result(result); }
    }

    /// Append a shut-all outcome as an apply_log row.
    pub fn log_shut(&mut self, shut: &ShutResult) {
        if let Some(logger) = self.logger.as_mut() {
            let result = ApplyResult { success: shut.success, message: shut.message.clone(), entries: shut.entries.clone(), timestamp: shut.timestamp.clone(), ..ApplyResult::default() };
            logger.apply_result(&result);
        }
    }

    pub fn session_dir(&self) -> Option<PathBuf> { self.session_dir.clone() }

    /// Start the demo simulator on an existing state (optionally connecting right away).
    pub fn start_demo_with(&mut self, autoconnect: bool) {
        self.demo = true;
        self.start_simulator();
        if autoconnect { self.connect(); }
    }

    /// Point the session logger at another base directory (tests); the next log line opens a fresh session there.
    pub fn set_session_base(&mut self, base: PathBuf) {
        if let Some(mut logger) = self.logger.take() { logger.close(); }
        self.session_dir = None;
        self.session_base = base;
    }

    /// Status-strip poll metric: Python main_window._refresh_status sets it from the CONFIGURED
    /// interval (cfg.safety.poll_interval_ms), not from a measured poll duration.
    pub fn poll_interval_label(&self) -> String {
        format!("轮询: {} ms", self.cfg.safety.poll_interval_ms)
    }

    // ================================================================ hold window (dwell)

    /// Port of main_window._maybe_start_dwell: a condition with a dwell time (> 0 s) opens a hold
    /// window right after its successful apply; one recording window per target of the condition
    /// (labels from the configured device), the first samples taken immediately.
    pub fn maybe_start_dwell(&mut self, index: Option<usize>) {
        let Some(index) = index else { return; };
        let Some(cond) = self.workbook.as_ref().and_then(|w| w.conditions.get(index)).cloned() else { return; };
        let seconds = cond.dwell_seconds.unwrap_or(0.0);
        if !(seconds > 0.0) { return; }
        let mut recorder = SummaryRecorder::new(&cond.display_name(), seconds);
        for (device_id, target) in &cond.targets {
            let device = self.cfg.devices.iter().find(|d| &d.id == device_id);
            let (unit_id, unit) = device.map(|d| (d.unit_id.clone(), d.unit.clone())).unwrap_or_default();
            recorder.window(device_id, &unit_id, &unit, Some(*target));
        }
        self.dwell = Some(DwellState {
            condition: cond.display_name(),
            seconds,
            deadline: Instant::now() + Duration::from_secs_f64(seconds),
            recorder,
        });
        self.feed_dwell_samples();
    }

    /// Port of _feed_dwell_samples: every online snapshot lands in its target's window.
    pub fn feed_dwell_samples(&mut self) {
        let Some(dwell) = self.dwell.as_mut() else { return; };
        for w in dwell.recorder.windows.values_mut() {
            if let Some(snap) = self.snapshots.iter().find(|s| s.device_id == w.device_id) {
                if snap.online { w.add(snap.mass_flow, snap.setpoint); }
            }
        }
    }

    /// Time left in the running hold window (None when no hold is active).
    pub fn dwell_remaining(&self) -> Option<Duration> {
        self.dwell.as_ref().map(|d| d.deadline.saturating_duration_since(Instant::now()))
    }

    /// Port of _dwell_sample_count: the largest sample count among the target windows.
    pub fn dwell_sample_count(&self) -> usize {
        self.dwell.as_ref().map(|d| d.recorder.windows.values().map(|w| w.count()).max().unwrap_or(0)).unwrap_or(0)
    }

    /// Port of _update_dwell_status: "保温 {condition} · 剩余 {remaining}s · 已采样 {n}".
    pub fn dwell_status_text(&self) -> Option<String> {
        let d = self.dwell.as_ref()?;
        let remaining = d.deadline.saturating_duration_since(Instant::now());
        Some(format!("保温 {} · 剩余 {}s · 已采样 {}", d.condition, remaining.as_secs_f64().round() as i64, self.dwell_sample_count()))
    }

    /// main_window._finish_dwell: a failed condition_summary write logs WARN 稳态摘要写入失败：{exc} and the per-row
    /// 均值 lines are still emitted (logging must not break runs).
    pub(crate) fn report_summary_result(&mut self, res: std::io::Result<()>) {
        if let Err(exc) = res { self.push_log("WARN", format!("稳态摘要写入失败：{exc}")); }
    }

    /// Port of _cancel_dwell: drop a running hold window without writing a summary.
    pub fn cancel_dwell(&mut self, reason: &str) {
        if self.dwell.take().is_some() {
            self.push_log("INFO", format!("{reason}：已取消保温窗口。"));
        }
    }

    /// Port of _finish_dwell: feed one last sample batch, write one condition_summary.csv row per
    /// target device that saw samples, log "均值 …（n 点，elapsed s，极差 …）" for each, or a warning
    /// when nothing was sampled; then auto-step advances (returns Advance(next) for the caller to
    /// apply) or reports the end of the condition list.
    pub fn finish_dwell(&mut self) -> DwellFinish {
        if self.dwell.is_none() { return DwellFinish::Idle; }
        self.feed_dwell_samples();
        let Some(dwell) = self.dwell.take() else { return DwellFinish::Idle; };
        let rows = dwell.recorder.rows();
        let elapsed = dwell.seconds.max(0.0);
        let name = dwell.recorder.condition_name.clone();
        if rows.is_empty() {
            self.push_log("WARN", format!("{name}: 保温期间没有采到样本。"));
        } else {
            let res = if let Some(logger) = self.logger.as_mut() {
                logger.condition_summary(&name, &rows, elapsed)
            } else { Ok(()) };
            self.report_summary_result(res);
            for row in &rows {
                let cond = row.get("condition").and_then(|v| v.as_str()).unwrap_or("");
                let device = row.get("device_id").and_then(|v| v.as_str()).unwrap_or("");
                let mean = row.get("mean").and_then(|v| v.as_f64()).unwrap_or(0.0);
                let max = row.get("max").and_then(|v| v.as_f64()).unwrap_or(0.0);
                let min = row.get("min").and_then(|v| v.as_f64()).unwrap_or(0.0);
                let samples = row.get("samples").and_then(|v| v.as_u64()).unwrap_or(0);
                self.push_log("INFO", format!("{cond} · {device}: 均值 {}（{samples} 点，{}s，极差 {}）", fmt_general(mean), fmt_general(elapsed), fmt_general(max - min)));
            }
        }
        if self.auto_step && !self.read_only {
            let current = self.selected_condition.unwrap_or(0);
            let applied = self.last_apply.as_ref().filter(|l| l.success).map(|l| l.index);
            let next_index = if applied.is_none() { current } else { current + 1 };
            if next_index < self.conditions().len() {
                self.selected_condition = Some(next_index);
                return DwellFinish::Advance(next_index);
            }
            self.push_log("INFO", "自动步进：已到最后一个工况。".into());
            self.auto_step = false;
            return DwellFinish::FinishedLast;
        }
        DwellFinish::Done
    }

    /// Port of main_window.set_auto_step: arming/disarming auto-step logs what it means.
    pub fn set_auto_step(&mut self, enabled: bool) {
        self.auto_step = enabled;
        if enabled {
            self.push_log("INFO", "已开启自动步进：每个工况按 Excel 保温列自动推进。".into());
        } else {
            self.push_log("INFO", "已关闭自动步进；当前工况继续保温。".into());
        }
    }

    /// The status strip's first right-hand metric: how long the current condition has been
    /// applied (port of main_window._hold_text). "当前工况 —" until a condition was applied and
    /// not since shut.
    pub fn hold_status_label(&self) -> String {
        let applied = self.last_apply.as_ref().filter(|l| l.success);
        match (self.condition_applied_at, applied) {
            (Some(started), Some(_)) => format!("当前工况 {}", alicat_core::experiment_stats::format_duration(Some(started.elapsed().as_secs_f64()))),
            _ => "当前工况 —".to_string(),
        }
    }

    /// Source columns whose cells are mostly free text: the candidates for the status strip's
    /// meta chips (port of main_window._text_source_columns). Rust has no per-sheet column
    /// visibility yet, so every workbook column is a candidate, as in Python after load_excel.
    pub fn text_source_columns(&self) -> Vec<(String, String)> {
        let Some(wb) = &self.workbook else { return Vec::new(); };
        let conditions = self.conditions();
        if conditions.is_empty() { return Vec::new(); }
        let mapped: std::collections::BTreeSet<String> = self.cfg.excel.mappings.iter()
            .filter(|m| m.enabled && !m.column.trim().is_empty())
            .map(|m| m.column.trim().to_uppercase()).collect();
        // every workbook column (plain letters), labelled from display_columns ("Sheet!H" keys
        // for multi-sheet books collapse to their letter like Python's _letter_of)
        let mut visible: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
        match &self.sheet_visible_columns {
            // Python's _table_source_columns only covers the visible columns of the workbook
            Some(sel) => { visible = alicat_core::sheet_columns::visible_letters(sel); }
            None => {
                for sheet in &wb.sheets {
                    for idx in 0..wb.headers.get(sheet).map(|h| h.len()).unwrap_or(0) {
                        visible.insert(alicat_core::excel::column_letter(idx + 1).to_uppercase());
                    }
                }
            }
        }
        let mut labels: std::collections::BTreeMap<String, String> = std::collections::BTreeMap::new();
        for (key, header) in &wb.display_columns {
            let letter = key.rsplit('!').next().unwrap_or(key).trim().to_uppercase();
            if !visible.contains(&letter) { continue; }
            let label = header.trim();
            let slot = labels.entry(letter).or_default();
            if slot.is_empty() && !label.is_empty() { *slot = label.to_string(); }
        }
        let mut source: Vec<(String, String)> = Vec::new();
        for letter in &visible {
            let label = labels.get(letter).cloned().unwrap_or_default();
            source.push((letter.clone(), if label.is_empty() { format!("列 {letter}") } else { label }));
        }
        source.sort_by_key(|(letter, _)| column_index(letter));
        let mut result = Vec::new();
        for (letter, header) in source {
            if mapped.contains(&letter) { continue; }
            let mut nonempty = 0usize;
            let mut textish = 0usize;
            for cond in conditions {
                let Some(value) = cond.source_values.get(&letter) else { continue; };
                let text = source_cell_text(value);
                if text.trim().is_empty() { continue; }
                nonempty += 1;
                if alicat_core::excel::parse_number(value).1 != "ok" { textish += 1; }
            }
            if nonempty > 0 && textish >= 2 && (textish as f64 / nonempty as f64) >= 0.6 {
                result.push((letter, header));
            }
        }
        result
    }

    /// Meta chips of the status strip for the current condition (port of
    /// main_window._condition_meta_fields): the sheet name when the workbook has several sheets,
    /// then (header, text) for every text-dominant source column.
    pub fn condition_meta_fields(&self) -> Vec<(String, String)> {
        let Some(cond) = self.selected() else { return Vec::new(); };
        let mut fields: Vec<(String, String)> = Vec::new();
        if let Some(wb) = &self.workbook {
            if wb.sheets.len() > 1 && !cond.sheet.is_empty() {
                fields.push(("Sheet".to_string(), cond.sheet.clone()));
            }
        }
        for (letter, header) in self.text_source_columns() {
            let Some(value) = cond.source_values.get(&letter) else { continue; };
            let text = source_cell_text(value);
            let text = text.trim();
            if !text.is_empty() { fields.push((header, text.to_string())); }
        }
        fields
    }

    /// Status-strip labels for the last apply (port of main_window._update_status's parsing of the
    /// "上次下发 #n · X ms [· 首尾差 Y ms]" detail): (上次下发…, 首尾差: …).
    pub fn apply_status_labels(&self) -> (String, String) {
        let dash = ("上次下发: —".to_string(), "首尾差: —".to_string());
        if !self.connected { return dash; }
        // main_window._refresh_status: detail_text = _status_detail or "" — the apply / skew labels are
        // only split out of a detail that starts with 上次下发; any other detail (e.g. 源 Excel 正被
        // 占用，未写入) shows the dashes.
        if !self.status_detail.is_empty() && !self.status_detail.starts_with("上次下发") { return dash; }
        // while a hold window runs Python's status detail reads 保温 … and the strip shows dashes
        // (main_window._update_dwell_status -> _refresh_status); the real labels come back afterwards
        if self.dwell.is_some() { return dash; }
        let Some(la) = self.last_apply.as_ref().filter(|l| l.success) else { return dash; };
        // while the applied row is still the selected one the strip drops the row number
        let mut apply_part = if self.selected_condition == Some(la.index) { "上次下发".to_string() } else { format!("上次下发: #{}", la.index + 1) };
        apply_part = format!("{apply_part} · {:.0} ms", la.duration_ms);
        let skew = match la.skew_ms { Some(s) => format!("首尾差: {s:.0} ms"), None => "首尾差: —".to_string() };
        (apply_part, skew)
    }

    /// Link health for the status strip.
    pub fn link_state(&self) -> LinkState {
        if self.demo { return LinkState::Local; }
        if self.connected {
            if self.uses_daemon() {
                let online = self.online_count(); let total = self.enabled_count();
                if total > 0 && online == 0 { LinkState::Down } else if online < total { LinkState::Degraded } else { LinkState::Healthy }
            } else { LinkState::Local }
        } else if self.connect_failed { LinkState::Down } else { LinkState::Local }
    }

    pub fn link_state_text(&self) -> String {
        match self.link_state() {
            LinkState::Local | LinkState::Healthy => "尚未加载工况".to_string(),
            LinkState::Degraded => format!("部分设备离线（{}/{} 在线）", self.online_count(), self.enabled_count()),
            LinkState::Down => format!("设备未连接（{}/{} 在线）", self.online_count(), self.enabled_count()),
        }
    }

    /// Condition title at the left of the status strip (port of main_window._update_header):
    /// "尚未加载工况" without conditions, else "当前工况 #{selected+1}/{total}" (bold 11px #15233A).
    pub fn condition_title(&self) -> String {
        match self.workbook.as_ref() {
            Some(w) if !w.conditions.is_empty() => {
                let idx = self.selected_condition.unwrap_or(0).min(w.conditions.len() - 1);
                format!("当前工况 #{}/{}", idx + 1, w.conditions.len())
            }
            _ => "尚未加载工况".to_string(),
        }
    }

    /// Tone of the headline health glyph when the UI itself owns the serial link (port of
    /// main_window._refresh_status's "ready" branch): any card in the error tone → "error";
    /// any card in the warn tone, or any gas-supply warning → "warn"; otherwise "ok".
    pub fn headline_tone(&self) -> &'static str {
        let mut warn = !self.supply_warnings.is_empty();
        let mut error = false;
        for device in self.cfg.devices.iter().filter(|d| d.enabled) {
            let Some(snap) = self.snapshots.iter().find(|s| s.device_id == device.id) else { continue; };
            let settle = self.card_settle.get(&device.id).map(|t| t.phase).unwrap_or("");
            let recent = self.card_recent.get(&device.id).map(|v| v.as_slice()).unwrap_or(&[]);
            let warning = self.supply_warnings.get(&device.id);
            let card = alicat_core::view_state::build_card_state(device, Some(snap), self.cfg.ui_gauge_tolerance_pct, settle, recent, warning);
            match card.status_tone {
                "error" => error = true,
                "warn" => warn = true,
                _ => {}
            }
        }
        if error { "error" } else if warn { "warn" } else { "ok" }
    }

    pub fn log_matches_search(&self, e: &LogEntry) -> bool {
        // Python LogPanel._matches: query = self.search.text().strip().casefold(); query in entry.message.casefold()
        // (the message text only — not the timestamp or level).
        let q = self.log_search.trim().to_lowercase();
        if q.is_empty() { return true; }
        e.text.to_lowercase().contains(&q)
    }

    /// Drain the raw serial frames queued by the direct-connect bus into the session's
    /// raw_serial.log (one line per frame: "{timestamp} [{port_id}] {dir} '{text}'", SessionLogger::raw).
    fn drain_raw_frames(&mut self) {
        let frames: Vec<(String, String, String)> = { let mut g = self.raw_queue.lock().unwrap_or_else(|e| e.into_inner()); std::mem::take(&mut *g) };
        if frames.is_empty() { return; }
        self.ensure_logger();
        if let Some(logger) = self.logger.as_mut() {
            for (port_id, direction, text) in frames { logger.raw(&port_id, &direction, &text); }
        }
    }

    /// session.json next to the session logs (port of app.py _write_session_meta): what a later
    /// reader needs to interpret the session — app/version/started, runtime, config path, the
    /// read-only/demo flags, the configured ports and devices and the poll interval.
    pub fn write_session_meta(&mut self) {
        self.ensure_logger();
        let started = Local::now().format("%Y-%m-%dT%H:%M:%S").to_string();
        let config_path = self.config_path_override.clone().or_else(|| {
            let p = PathBuf::from(&self.config_label);
            if p.extension().map(|e| e == "json").unwrap_or(false) { Some(p) } else { None }
        }).unwrap_or_else(alicat_core::config::config_path);
        let ports: Vec<serde_json::Value> = self.cfg.ports.iter().map(|p| serde_json::json!({
            "id": p.id, "port": p.port, "baud": p.baud, "vid": p.vid, "pid": p.pid, "serial": p.serial_number,
        })).collect();
        let devices: Vec<serde_json::Value> = self.cfg.devices.iter().map(|d| serde_json::json!({
            "id": d.id, "label": d.label, "unit_id": d.unit_id, "port_id": d.port_id, "gas": d.gas,
            "unit": d.unit, "full_scale": d.full_scale, "pipe_diameter_mm": d.pipe_diameter_mm,
        })).collect();
        let meta = serde_json::json!({
            "app": "AlicatFlowConsole",
            "version": env!("CARGO_PKG_VERSION"),
            "started": started,
            "runtime": format!("rust {} ({} {})", env!("CARGO_PKG_VERSION"), std::env::consts::OS, std::env::consts::ARCH),
            "windows": std::env::var("OS").unwrap_or_else(|_| std::env::consts::OS.to_string()),
            "config_path": config_path.to_string_lossy(),
            "read_only": self.read_only,
            "demo": self.demo,
            "ports": ports,
            "devices": devices,
            "poll_interval_ms": self.cfg.safety.poll_interval_ms,
        });
        if let Some(logger) = self.logger.as_mut() { logger.write_session_meta(&meta); }
    }

    fn drain_logs(&mut self) {
        self.drain_raw_frames();
        let drained: Vec<(String, String)> = { let mut g = self.pending_logs.lock().unwrap_or_else(|e| e.into_inner()); std::mem::take(&mut *g) };
        for (level, msg) in drained {
            let level = match level.to_uppercase().as_str() { "WARNING" => "WARN", other => other }.to_string();
            self.push_log(&level, msg);
        }
    }

    /// Forget the current gas-supply verdicts (after a successful apply or shut-all, like
    /// main_window.on_apply_finished / on_shut_finished: supply_monitor.reset(); _supply_warnings.clear()).
    pub fn clear_supply_warnings(&mut self) {
        self.supply_monitor.reset(None);
        self.supply_warnings.clear();
    }

    /// Drop all per-device card runtime tracking (disconnect / mode change).
    pub fn reset_card_tracking(&mut self) {
        self.card_settle.clear(); self.card_recent.clear(); self.card_sig.clear(); self.recent_actuals.clear(); self.spike_latch.clear();
        self.supply_monitor.reset(None); self.supply_warnings.clear(); self.supply_log_seen.clear();
    }

    fn card_signature(snap: Option<&DeviceSnapshot>) -> String {
        match snap {
            None => "none".into(),
            Some(s) => format!("{}|{}|{:?}|{:?}|{:?}|{:?}|{:?}|{}|{}|{}|{:?}|{}", s.online, s.retry_count, s.mass_flow, s.setpoint,
                s.volumetric_flow, s.pressure, s.temperature, s.error, s.unit_label, s.decimals, s.status, s.gas),
        }
    }

    /// device_card.set_state's history line: every poll appends the actual reading (None while
    /// offline) to the per-card list; beyond 60 entries the oldest 20 are dropped.
    pub fn record_recent_actuals(&mut self) {
        for snap in &self.snapshots {
            let v = if snap.online { snap.mass_flow } else { None };
            let list = self.recent_actuals.entry(snap.device_id.clone()).or_default();
            list.push(v);
            if list.len() > 60 { list.drain(..20); }
        }
    }

    /// Feed one poll round into the per-device card trackers: the gas-supply monitor
    /// (main_window.on_snapshots), the settle tracker and the recent-flow history
    /// (device_card.update_snapshot). Only a changed snapshot advances the settle tracker and the
    /// history, like Python's snapshot signature check.
    pub fn update_card_tracking(&mut self, now: f64) {
        use alicat_core::view_state::{deviation_pct, SettleTracker, SETTLE_SECONDS};
        // main_window._make_card builds every DeviceCard with cfg.ui_gauge_tolerance_pct and each card hands it to
        // SettleTracker.update and build_device_view_state: the alarm mirror below must derive the same state.
        let tolerance_pct = self.cfg.ui_gauge_tolerance_pct;
        if !self.connected {
            // main_window._update_cards runs with no snapshots too (card.update_snapshot(None, …) → offline state,
            // alarms empty): the alarm mirror then arms its 4 s clear hold and later logs 告警解除.
            let devices = self.cfg.devices.clone();
            for device in devices.iter().filter(|d| d.enabled) {
                let card = alicat_core::view_state::build_card_state(device, None, tolerance_pct, "", &[], None);
                self.log_device_alarms(device, &card, false, now);
                // update_snapshot(None) → _update_list: offline state never spikes; a negative sign that just
                // cleared is a recovery (latch cleared)
                let latch = self.spike_latch.entry(device.id.clone()).or_default();
                transient_spike_tick(latch, None, false, &[], tolerance_pct, device.full_scale, now);
            }
            if !self.supply_warnings.is_empty() || !self.supply_log_seen.is_empty() {
                self.supply_monitor.reset(None); self.supply_warnings.clear(); self.supply_log_seen.clear();
            }
            return;
        }
        self.feed_dwell_samples();
        // main_window.on_snapshots: for every enabled device whose snapshot reports a different setpoint precision
        // than the configured one, adopt the detected decimals (log once per change) — the experiment display,
        // manual rounding and (direct engine) the worker-side rounding all follow the detected precision.
        let precision_changes: Vec<(usize, String, String, i64)> = self.cfg.devices.iter().enumerate()
            .filter(|(_, d)| d.enabled)
            .filter_map(|(idx, d)| {
                let snap = self.snapshots.iter().find(|s| s.device_id == d.id)?;
                if snap.decimals != d.decimals { Some((idx, d.id.clone(), d.label.clone(), snap.decimals)) } else { None }
            })
            .collect();
        for (idx, device_id, label, decimals) in precision_changes {
            if let Some(d) = self.cfg.devices.get_mut(idx) { d.decimals = decimals; }
            if let Some(engine) = self.engine.as_mut() { engine.adopt_decimals(&device_id, decimals); }
            self.push_log("INFO", format!("{label}: 自动识别设定精度为 {decimals} 位小数。"));
        }
        let devices = self.cfg.devices.clone();
        for device in &devices {
            let snap = self.snapshots.iter().find(|s| s.device_id == device.id).cloned();
            // main_window.on_snapshots 3571–3585: tell the operator where to fix a missing bore once per session per
            // device, as soon as the meter is really flowing (is_flowing: above the 0.5 %FS noise floor); polling
            // stays quiet afterwards. Devices with a bore configured never get the notice (same as Python's
            // _bore_noticed set, which is never cleared).
            if device.enabled && device.pipe_diameter_mm <= 0.0 && !self.bore_noticed.contains(&device.id) {
                if let Some(s) = snap.as_ref().filter(|s| s.online) {
                    if alicat_core::physics::is_flowing(s.mass_flow, device.full_scale) {
                        self.bore_noticed.insert(device.id.clone());
                        self.push_log("INFO", format!("{}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。", device.label));
                    }
                }
            }
            // --- gas supply monitor ---
            let warning = match snap.as_ref().filter(|s| s.online) {
                Some(s) => self.supply_monitor.update(&device.id, device.full_scale, s.setpoint, s.mass_flow, now, s.pressure),
                None => { self.supply_monitor.reset(Some(&device.id)); None }
            };
            let logged = self.supply_log_seen.get(&device.id).cloned();
            if let Some(w) = warning {
                self.supply_warnings.insert(device.id.clone(), w.clone());
                if logged.as_deref() != Some(w.severity.as_str()) {
                    self.supply_log_seen.insert(device.id.clone(), w.severity.clone());
                    let level = if w.severity == "critical" { "ERROR" } else { "WARN" };
                    self.push_log(level, format!("{}: {}", device.label, w.text));
                }
            } else {
                if logged.is_some() {
                    let online_now = snap.as_ref().map(|s| s.online).unwrap_or(false);
                    let high_enough = online_now && device.full_scale > 0.0 && snap.as_ref().and_then(|s| s.setpoint).map(|sp| sp.abs() >= device.full_scale * 0.9).unwrap_or(false);
                    if high_enough { self.push_log("INFO", format!("{}: 供气恢复正常。", device.label)); }
                    else {
                        self.push_log("INFO", format!("{}: 供气告警解除（{}），判断暂停。", device.label,
                            if !online_now { "设备离线" } else { "设定值低于判定阈值" }));
                    }
                    self.supply_log_seen.remove(&device.id);
                }
                self.supply_warnings.remove(&device.id);
            }
            // --- settle tracker + recent samples (only when the snapshot changed) ---
            let sig = Self::card_signature(snap.as_ref());
            if self.card_sig.get(&device.id) != Some(&sig) {
                self.card_sig.insert(device.id.clone(), sig);
                let dev = deviation_pct(device, snap.as_ref());
                let setpoint = snap.as_ref().and_then(|s| s.setpoint);
                let tracker = self.card_settle.entry(device.id.clone()).or_insert_with(|| SettleTracker::new(SETTLE_SECONDS));
                tracker.update(now, setpoint, dev, tolerance_pct);
                // main_window._append_trends: no curve samples while the memory watchdog has shed trend collection
                if !self.trend_shed {
                    let recent = self.card_recent.entry(device.id.clone()).or_default();
                    recent.push(snap.as_ref().and_then(|s| s.mass_flow));
                    if recent.len() > 60 { recent.drain(..20); }
                }
                // --- transient spike latch (device_card._update_list 2911–2942) ---
                // Runs only for a changed snapshot signature, exactly when Python's update_snapshot reaches
                // _update_list (an identical signature returns early). state.actual is snap.mass_flow (None when
                // the snapshot is missing); negative recovery clears the latch and forces the flag False.
                let actual = snap.as_ref().and_then(|s| s.mass_flow);
                let online = snap.as_ref().map(|s| s.online).unwrap_or(false);
                let recent_actuals = self.recent_actuals.get(&device.id).map(|v| v.as_slice()).unwrap_or(&[]);
                let latch = self.spike_latch.entry(device.id.clone()).or_default();
                transient_spike_tick(latch, actual, online, recent_actuals, tolerance_pct, device.full_scale, now);
            }
            // main_window._update_cards → _log_device_alarms(device, card._state): mirror the card's alarm set into
            // the run log once per change (only enabled devices own a card; card._state was just rebuilt by
            // update_snapshot(snap, target, supply_warning) from the same inputs build_card_state uses here).
            if device.enabled {
                let settle = self.card_settle.get(&device.id).map(|t| t.phase).unwrap_or("");
                let recent = self.card_recent.get(&device.id).map(|v| v.as_slice()).unwrap_or(&[]);
                let warning = self.supply_warnings.get(&device.id);
                let card = alicat_core::view_state::build_card_state(device, snap.as_ref(), tolerance_pct, settle, recent, warning);
                let supply_present = warning.is_some();
                self.log_device_alarms(device, &card, supply_present, now);
            }
        }
        // main_window.on_snapshots 3623: self._append_trends(snapshots, now) — one TrendPoint per enabled device on
        // every snapshot callback (after the per-device loop, before the cards are refreshed).
        self.append_trends(now);
    }

    /// main_window._trend_capacity (5757–5763): TREND_SPAN_S 1800 s / poll_s seconds, at least 600 points and never
    /// more than TREND_MAX_POINTS 2400; poll_s = max(0.05, (poll_interval_ms or 200) / 1000). At the default 200 ms
    /// poll the ring holds 2400 points (8 minutes); after the watchdog drops to 1 Hz it holds 1800, at 2 Hz-shed
    /// 2000 ms it holds 900, and a very slow poll bottoms out at 600.
    pub const TREND_SPAN_S: f64 = 1800.0;
    pub const TREND_MAX_POINTS: usize = 2400;
    pub fn trend_capacity(&self) -> usize {
        let poll_ms = if self.cfg.safety.poll_interval_ms <= 0 { 200 } else { self.cfg.safety.poll_interval_ms };
        let poll_s = (poll_ms as f64 / 1000.0).max(0.05);
        let points = (Self::TREND_SPAN_S / poll_s).max(600.0);
        points.min(Self::TREND_MAX_POINTS as f64) as usize
    }

    /// main_window._append_trends (5846–5864): while connected, every snapshot callback appends one TrendPoint per
    /// enabled device — (now, mass_flow, setpoint, temperature, online=true) for an online snapshot, an offline gap
    /// marker (all readings None, online=false) when the snapshot is missing or offline. The ring is re-bounded to
    /// trend_capacity() (the newest points survive when the capacity changes). trend_shed (memory watchdog shed)
    /// stops collection entirely. Disabled devices are not tracked (Python loops self._devices).
    pub fn append_trends(&mut self, now: f64) {
        if self.trend_shed { return; }
        let cap = self.trend_capacity();
        for i in 0..self.cfg.devices.len() {
            if !self.cfg.devices[i].enabled { continue; }
            let id = self.cfg.devices[i].id.clone();
            let point = match self.snapshots.iter().find(|s| s.device_id == id) {
                Some(snap) if snap.online => crate::ui::trend::TrendPoint {
                    t: now, actual: snap.mass_flow, setpoint: snap.setpoint, temperature: snap.temperature, online: true,
                },
                _ => crate::ui::trend::TrendPoint { t: now, actual: None, setpoint: None, temperature: None, online: false },
            };
            let entry = self.trend_history.entry(id).or_default();
            entry.push_back(point);
            if entry.len() > cap { let drop = entry.len() - cap; entry.drain(0..drop); }
        }
    }

    /// main_window._alarm_kind (5958–5964): alarm identity without its live numbers — the regex
    /// [-+]?\d+(?:[.,]\d+)? replaced by "#", so a changing percentage is the same event.
    fn alarm_kind(text: &str) -> String {
        let chars: Vec<char> = text.chars().collect();
        let mut out = String::new();
        let mut i = 0;
        while i < chars.len() {
            let c = chars[i];
            let signed = (c == '+' || c == '-') && i + 1 < chars.len() && chars[i + 1].is_ascii_digit();
            if c.is_ascii_digit() || signed {
                let mut j = i;
                if !chars[j].is_ascii_digit() { j += 1; } // the sign
                while j < chars.len() && chars[j].is_ascii_digit() { j += 1; }
                if j + 1 < chars.len() && (chars[j] == '.' || chars[j] == ',') && chars[j + 1].is_ascii_digit() {
                    j += 2; // separator + first fraction digit
                    while j < chars.len() && chars[j].is_ascii_digit() { j += 1; }
                }
                out.push('#');
                i = j;
            } else {
                out.push(c);
                i += 1;
            }
        }
        out
    }

    /// main_window._log_device_alarms (5887–5955): mirror card alarms into the run log, once per change.
    /// Keyed on the alarm set itself (kind → (text, tone)) so a reading on the tolerance edge does not flood the
    /// log. 疑似供气异常 lines are always dropped (the supply monitor already writes the cause), 流量偏差 lines too
    /// while a supply warning is present; a severity (tone) change is a new event; an alarm set that empties must
    /// stay empty for 4 s before "{label}（{gas}） 告警解除" is logged INFO.
    pub(crate) fn log_device_alarms(&mut self, device: &alicat_core::model::DeviceConfig, state: &alicat_core::view_state::CardState, supply_warning: bool, now: f64) {
        let mut texts: Vec<&String> = state.alarms.iter().filter(|t| !t.starts_with("疑似供气异常")).collect();
        if supply_warning { texts.retain(|t| !t.starts_with("流量偏差")); }
        let tone = state.status_tone;
        let mut current: std::collections::BTreeMap<String, (String, &'static str)> = std::collections::BTreeMap::new();
        for text in texts { current.insert(Self::alarm_kind(text), (text.clone(), tone)); }
        let previous = self.alarm_seen.get(&device.id).cloned().unwrap_or_default();
        let gas = if device.gas.is_empty() { "—" } else { device.gas.as_str() };
        let label = format!("{}（{}）", device.label, gas);
        if current == previous {
            // A reading on the tolerance edge flips the set on and off every poll: hold the clear message so the
            // log gets one event, not a flap.
            if current.is_empty() {
                if let Some(t0) = self.alarm_clear_at.get(&device.id).copied() {
                    if now - t0 >= 4.0 {
                        self.alarm_clear_at.remove(&device.id);
                        self.alarm_logged.remove(&device.id);
                        self.push_log("INFO", format!("{label} 告警解除"));
                    }
                }
            }
            return;
        }
        self.alarm_seen.insert(device.id.clone(), current.clone());
        if !current.is_empty() {
            self.alarm_clear_at.remove(&device.id);
            let announced = self.alarm_logged.get(&device.id).cloned().unwrap_or_default();
            // BTreeMap iteration = Python's sorted(changed) over the alarm identities.
            let changed: Vec<(String, &'static str)> = current.iter()
                .filter(|(kind, (_, tone_now))| announced.get(*kind).map(|(_, t)| t != tone_now).unwrap_or(true))
                .map(|(_, (text, tone_now))| (text.clone(), *tone_now))
                .collect();
            for (text, tone_now) in changed {
                let level = if tone_now == "error" { "ERROR" } else { "WARN" };
                self.push_log(level, format!("{label} {text}"));
            }
            self.alarm_logged.insert(device.id.clone(), current);
            return;
        }
        // The alarm set went empty: remember when, and only announce the clear once it stayed empty long enough.
        if !previous.is_empty() { self.alarm_clear_at.insert(device.id.clone(), now); }
    }

    /// Advance time: drain logs, poll the demo engine every 200 ms.
    pub fn tick(&mut self) {
        self.refresh_memory_peak();
        // main_window._experiment_idle_timer (single shot 60 s): fire the settle once its deadline passed
        self.tick_stats_idle(Instant::now());
        // main_window._memory_timer (5 s): sample the process and step down the memory ladder when needed
        if self.last_memory_check.map(|t| t.elapsed() >= Duration::from_secs(5)).unwrap_or(true) {
            self.last_memory_check = Some(Instant::now());
            self.check_memory();
        }
        self.drain_logs();
        self.drain_bridge();
        // worker.run supervisor branch: while disconnected, retry the transport once the backoff deadline passes
        // (failed attempts set it in connect_attempt; freeze_poll keeps tests deterministic like the poll block).
        if !self.connected && !self.freeze_poll {
            if let Some(at) = self.next_connect_retry {
                if Instant::now() >= at {
                    self.next_connect_retry = None;
                    self.connect_attempt();
                }
            }
        }
        let due = self.last_poll.map(|t| t.elapsed() >= Duration::from_millis(200)).unwrap_or(true);
        if self.connected && due && !self.freeze_poll {
            let started = Instant::now();
            if let Some(engine) = self.engine.as_mut() {
                engine.poll_all();
                self.snapshots = engine.snapshot_list();
            }
            self.poll_ms = started.elapsed().as_secs_f64() * 1000.0;
            self.last_poll = Some(Instant::now());
            self.write_measurements();
            let now_s = self.started.elapsed().as_secs_f64();
            self.record_recent_actuals();
            self.update_card_tracking(now_s);
        } else if !self.connected && !self.freeze_poll {
            // disconnected: cards show the offline state (no alarms) and main_window._update_cards keeps running,
            // so the alarm mirror's 4 s clear hold can mature and log 告警解除.
            self.update_card_tracking(self.started.elapsed().as_secs_f64());
        }
    }

    pub fn finalize_logs(&mut self) { self.drain_logs(); }

    /// Force one poll cycle now and report whether the engine was polled.
    pub fn poll_now_ok(&mut self) -> bool {
        let had = self.engine.is_some();
        self.poll_now();
        had
    }

    /// Force one poll cycle now (tests / snapshots).
    pub fn poll_now(&mut self) {
        self.drain_bridge();
        let started = Instant::now();
        if let Some(engine) = self.engine.as_mut() {
            engine.poll_all();
            self.snapshots = engine.snapshot_list();
        }
        self.poll_ms = started.elapsed().as_secs_f64() * 1000.0;
        self.last_poll = Some(Instant::now());
        self.write_measurements();
        self.drain_logs();
        let now_s = self.started.elapsed().as_secs_f64();
        self.record_recent_actuals();
        self.update_card_tracking(now_s);
        self.sync_bridge();
    }

    /// Attach the loopback control-port bridge (called once at startup when --control-port > 0).
    pub fn attach_bridge(&mut self, bridge: Arc<Mutex<ControlBridge>>) {
        self.bridge_queue = bridge.lock().ok().map(|g| g.cmd_queue.clone());
        self.bridge = Some(bridge);
        self.sync_bridge();
    }

    /// Mirror connection/read-only/snapshot facts into the bridge for control-port clients.
    pub fn sync_bridge(&self) {
        if let Some(b) = &self.bridge {
            // Never block the UI thread on the bridge lock: a control-port worker holds it while
            // it waits for this very thread to execute a command (e.g. a register read). If the
            // lock is busy, the next tick mirrors the state instead.
            if let Ok(mut g) = b.try_lock() {
                g.connected = self.connected; g.read_only = self.read_only; g.snapshots = self.snapshots.clone();
                // Python's ControlServer reads window.cfg.devices live for every request (state's config
                // fields, set/zero limits, gas's device existence). Rust's bridge holds a copy taken at
                // attach time, so mirror the current config on every sync or settings edits / gas saves /
                // scan-added devices would stay invisible to the control port until a restart.
                g.cfg_devices = self.cfg.devices.clone();
            }
        }
    }

    /// Execute queued control-port commands (ui thread) and flush bridge audit lines to the UI log.
    pub fn drain_bridge(&mut self) {
        let (Some(b), Some(queue)) = (self.bridge.clone(), self.bridge_queue.clone()) else { return; };
        // Take queued commands through the queue's own lock FIRST: the control-port worker may be
        // blocked waiting for a register reply while holding the bridge lock, and that reply is
        // produced right here -> never lock the bridge before the queued commands are answered.
        let commands: Vec<ControlCommand> = { let Ok(mut q) = queue.lock() else { return; }; std::mem::take(&mut *q) };
        for cmd in commands {
            match cmd {
                ControlCommand::Set { device_id, value, hold_s } => {
                    // Python ControlServer's set/zero command calls window._run_control_step(device_id, value, hold_s):
                    // it logs 「控制口：{label} → {text} {unit}（{hold_s:g} 秒后自动归零）」, then runs the very same
                    // _manual_setpoint_requested path as the card editor (rounding to the device decimals, the
                    // 尚未连接 / 只读 / 非数字 / 非负有限 / 满量程未确认 / 上限 gates, status detail, engine log), and
                    // only when hold_s > 0 schedules an auto-zero that logs 「控制口：{label} 自动归零。」 and again
                    // goes through _manual_setpoint_requested("0"). The view owns that UI path and the timer, so
                    // UiState only hands the step over; MainView::drain_control_steps runs it right after tick().
                    // The old direct engine write used Rust-only wording (「控制口：{id} 设定 {value}（{hold_s:.1}s 后
                    // 自动归零）」), skipped the manual gates, and zeroed immediately when hold_s was 0 (Python does
                    // not schedule an auto-zero at all in that case).
                    self.control_set_requests.push((device_id, value, hold_s));
                }
                ControlCommand::Gas { device_id, gas } => {
                    // Python ControlServer's "gas" command calls window.change_device_gas(device_id, gas) — the same
                    // operation as picking a gas in the card menu (worker.change_gas → on_gas_finished: persist
                    // config, rebuild cards, INFO/WARN log + toast; disconnected → WARN + warn toast; current gas
                    // or unknown device → silent). The write needs the view (toast, card rebuild/source-pick
                    // cancel, config save), so UiState only hands the request over; MainView::drain_control_gas
                    // runs change_gas_selected on the UI thread right after tick(). Keeping a direct engine write
                    // here logged a Rust-only INFO/ERROR line and left cfg.devices[].gas and the config file stale.
                    self.control_gas_requests.push((device_id, gas));
                }
                // ---- register / table tools: synchronous request/reply with the control-port worker ----
                ControlCommand::ReadRegister { device_id, reg, reply } => {
                    let r = self.engine.as_mut().ok_or_else(|| "尚未连接设备".to_string()).and_then(|e| e.read_register(&device_id, reg));
                    let _ = reply.send(r);
                }
                ControlCommand::WriteRegisterSame { device_id, reg, reply } => {
                    let r = self.engine.as_mut().ok_or_else(|| "尚未连接设备".to_string()).and_then(|e| e.write_register_same(&device_id, reg));
                    let _ = reply.send(r);
                }
                ControlCommand::ReadUnits { device_id, reply } => {
                    let r = self.engine.as_mut().ok_or_else(|| "尚未连接设备".to_string()).and_then(|e| e.read_units_line(&device_id));
                    let _ = reply.send(r);
                }
                ControlCommand::ReadTable { device_id, reply } => {
                    let r = self.engine.as_mut().ok_or_else(|| "尚未连接设备".to_string()).and_then(|e| e.read_device_table(&device_id));
                    let _ = reply.send(r);
                }
                ControlCommand::WriteRegister { device_id, reg, value, expect_current, reply } => {
                    let r = self.engine.as_mut().ok_or_else(|| "尚未连接设备".to_string()).and_then(|e| e.write_register(&device_id, reg, value, expect_current));
                    let _ = reply.send(r);
                }
            }
        }
        // replies are out: the bridge lock is free again, flush the audit lines and mirror state
        let logs = { b.try_lock().ok().map(|mut g| std::mem::take(&mut g.logs)).unwrap_or_default() };
        for (level, text) in logs { self.push_log(&level, text); }
        self.sync_bridge();
    }

    /// main_window._locate_current: which row 定位当前工况 goes to — the applied condition when the
    /// last apply succeeded (Python's applied_index), otherwise the current selection.
    pub fn locate_current_index(&self) -> Option<usize> {
        let n = self.conditions().len();
        if n == 0 { return None; }
        let applied = self.last_apply.as_ref().filter(|a| a.success).map(|a| a.index).filter(|i| *i < n);
        applied.or_else(|| self.selected_condition.filter(|i| *i < n))
    }

    pub fn conditions(&self) -> &[Condition] {
        self.workbook.as_ref().map(|w| w.conditions.as_slice()).unwrap_or(&[])
    }

    pub fn selected(&self) -> Option<&Condition> {
        let w = self.workbook.as_ref()?;
        self.selected_condition.and_then(|i| w.conditions.get(i))
    }

    /// main_window._mappings_for_letter: mappings whose column letter equals `letter` (case-insensitive).
    pub fn mappings_for_letter(&self, letter: &str) -> Vec<&alicat_core::model::MappingConfig> {
        let upper = letter.trim().to_uppercase();
        self.cfg.excel.mappings.iter().filter(|m| !m.column.trim().is_empty() && m.column.trim().to_uppercase() == upper).collect()
    }

    /// main_window._cell_anomalies: problems of one source cell for the devices mapped to its column.
    pub fn cell_anomalies(&self, cond: &Condition, letter: &str) -> Vec<String> {
        let mut messages: Vec<String> = Vec::new();
        let raw = cond.source_values.get(letter).cloned().unwrap_or(serde_json::Value::Null);
        let (number, status) = alicat_core::excel::parse_number(&raw);
        for mapping in self.mappings_for_letter(letter) {
            let label = self.cfg.devices.iter().find(|d| d.id == mapping.device_id).map(|d| d.label.clone()).unwrap_or_else(|| mapping.device_id.clone());
            if status == "invalid" {
                let shown = match &raw { serde_json::Value::String(s) => format!("'{s}'"), other => other.to_string() };
                messages.push(format!("{label}: 非数字 {shown}"));
                continue;
            }
            if status == "blank" { messages.push(format!("{label}: 空值")); continue; }
            let target = number.unwrap_or(0.0) * mapping.scale + mapping.offset;
            if !target.is_finite() { messages.push(format!("{label}: 目标值不是有限数字")); continue; }
            if target < 0.0 { messages.push(format!("{label}: 目标 {} < 0", Self::fmt_g(target))); }
            let device = self.cfg.devices.iter().find(|d| d.id == mapping.device_id);
            if let Some(device) = device {
                let limit = if device.full_scale > 0.0 { device.full_scale.min(device.max_setpoint) } else { device.max_setpoint };
                if limit > 0.0 && target.abs() > limit + 1e-9 {
                    messages.push(format!("{label}: 目标 {} 超出 {} {}", Self::fmt_g(target), Self::fmt_g(limit), device.unit));
                }
            }
        }
        messages
    }

    /// Python format(x, "g"): 6 significant digits, plain decimal when moderate.
    fn fmt_g(x: f64) -> String {
        if !x.is_finite() { return format!("{x}"); }
        if x == 0.0 { return "0".to_string(); }
        let mag = x.abs().log10().floor() as i32;
        if (-4..6).contains(&mag) {
            let digits = (5 - mag).max(0) as usize;
            let s = format!("{:.*}", digits, x);
            let s = s.trim_end_matches('0').trim_end_matches('.').to_string();
            s
        } else {
            let s = format!("{:.*e}", 5, x);
            let (mant, exp) = s.split_once('e').unwrap_or((&s, "0"));
            let mant = mant.trim_end_matches('0').trim_end_matches('.');
            let e: i32 = exp.parse().unwrap_or(0);
            format!("{mant}e{:+03}", e)
        }
    }

    pub fn condition_index_for_device(&self, device_id: &str) -> usize {
        self.cfg.devices.iter().position(|d| d.id == device_id).unwrap_or(0)
    }

    pub fn log_count(&self, filter: LogFilter) -> usize {
        self.logs.iter().filter(|e| filter.matches(e)).count()
    }

    pub fn online_count(&self) -> usize { self.snapshots.iter().filter(|s| s.online).count() }
    pub fn enabled_count(&self) -> usize { self.snapshots.len() }
    /// Header summary of the device panel (port of main_window._update_connection_pill's label):
    /// "未连接" until connected, then "{online}/{enabled} 在线".
    pub fn device_summary_label(&self) -> String {
        if self.connected && self.enabled_count() > 0 { format!("{}/{} 在线", self.online_count(), self.enabled_count()) } else { "未连接".to_string() }
    }

    /// main_window._apply_device_filters with default card inputs (the device panel itself uses the full
    /// view state with live settle/history/supply inputs): deviceFilter picks a device id ("" = all),
    /// statusFilter is 全部状态 / 在线 / 需关注 (status_tone warn|error or connection reconnecting) / 离线,
    /// role_filter maps 燃料 fuel · 稀释气 diluent · 伴流气体 coflow · 未分类 unknown, and the search text
    /// matches label · gas · unit_id · port label · device id · status text · warning text (case-insensitive).
    pub fn filtered_snapshots(&self) -> Vec<&DeviceSnapshot> {
        let q = self.search.trim().to_lowercase();
        let role_want: Option<&'static str> = match self.filter_kind.as_str() {
            "燃料" => Some("fuel"), "稀释气" => Some("diluent"), "伴流气体" => Some("coflow"), "未分类" => Some("unknown"), _ => None,
        };
        self.snapshots.iter().filter(|s| {
            let device = self.cfg.devices.iter().find(|d| d.id == s.device_id);
            if !self.filter_device.is_empty() && s.device_id != self.filter_device { return false; }
            let state = device.map(|d| alicat_core::view_state::build_card_state(d, Some(s), self.cfg.ui_gauge_tolerance_pct, "", &[], None));
            match self.filter_status.as_str() {
                "在线" => if !s.online { return false; },
                "离线" => if s.online { return false; },
                "需关注" => { let concern = state.as_ref().map(|st| matches!(st.status_tone, "warn" | "error") || st.connection == "reconnecting").unwrap_or(false); if !concern { return false; } },
                _ => {}
            }
            if let Some(want) = role_want {
                let role = device.map(|d| d.role.trim().to_lowercase()).unwrap_or_default();
                let role = if role.is_empty() { "unknown".to_string() } else { role };
                if role != want { return false; }
            }
            if !q.is_empty() {
                let label = device.map(|d| d.label.clone()).unwrap_or_default();
                let port_label = device.map(|d| {
                    self.cfg.ports.iter().find(|p| p.id == d.port_id).map(|p| if p.port.trim().is_empty() { p.id.clone() } else { p.port.trim().to_string() })
                        .unwrap_or_else(|| if d.port_id.is_empty() { "未配置串口".to_string() } else { d.port_id.clone() })
                }).unwrap_or_default();
                let status_text = state.as_ref().map(|st| st.status_text.clone()).unwrap_or_default();
                let hay = format!("{label} {} {} {port_label} {} {status_text}", s.gas, s.unit_id, s.device_id).to_lowercase();
                if !hay.contains(&q) { return false; }
            }
            true
        }).collect()
    }

    /// Record a successful condition apply in the experiment timer.
    pub fn record_apply(&mut self, cond: &Condition) {
        if let Some(stats) = self.stats.as_mut() { stats.record_apply(&cond.condition_id, None); }
    }

    /// Record a successful shut-all (timing goes idle).
    pub fn record_shut(&mut self) {
        if let Some(stats) = self.stats.as_mut() { stats.record_shut(None); }
    }

    /// main_window._experiment_idle_timer interval (660–663): single shot, 60 000 ms.
    pub const EXPERIMENT_IDLE_MS: u64 = 60_000;

    /// main_window.on_shut_finished 3684: self._experiment_idle_timer.start() — a successful shut-all arms the
    /// single-shot 60 s idle settle.
    pub fn arm_stats_idle(&mut self, now: Instant) {
        self.stats_idle_due = Some(now + Duration::from_millis(Self::EXPERIMENT_IDLE_MS));
    }

    /// main_window._record_experiment_apply 5754: self._experiment_idle_timer.stop() — a successful apply cancels
    /// the pending idle settle (also done by a workbook load, _apply_workbook 3137).
    pub fn stop_stats_idle(&mut self) { self.stats_idle_due = None; }

    /// The single-shot timer firing: main_window._settle_experiment_idle (5745–5747) —
    /// if experiment_stats.settle_idle() changed the stats, refresh the labels (the status strip re-reads
    /// stats_summary() every frame in Rust). Ends the active session at its last real activity.
    pub fn tick_stats_idle(&mut self, now: Instant) {
        let Some(due) = self.stats_idle_due else { return; };
        if now < due { return; }
        self.stats_idle_due = None;
        if let Some(stats) = self.stats.as_mut() { let _ = stats.settle_idle(None); }
    }

    /// main_window.closeEvent (6267–6272 / 6310–6315): the periodic timers are stopped and experiment_stats.close()
    /// settles an active session (at the last active time when a shut-all already went idle, else now). Idempotent:
    /// close() returns early once the session is inactive.
    pub fn close_stats_on_exit(&mut self) {
        self.stats_idle_due = None;
        if let Some(stats) = self.stats.as_mut() { stats.close(); }
    }

    pub fn stats_summary(&self) -> String {
        match &self.stats { Some(stats) => stats.summary(None), None => "实验 0s · 平均 —".to_string() }
    }

    pub fn applied_count(&self) -> usize { self.stats.as_ref().map(|s| s.applied_count()).unwrap_or(0) }

    /// Replace the in-memory configuration and persist it (atomic save via core::config).
    /// Returns the file written; on failure the previous configuration stays active.
    pub fn apply_config_and_save(&mut self, new_cfg: AppConfig) -> Result<PathBuf, String> {
        match alicat_core::config::save_config(&new_cfg, self.config_path_override.as_deref()) {
            Ok(path) => { self.cfg = new_cfg; Ok(path) }
            Err(e) => Err(e.to_string()),
        }
    }

    /// Apply the ticked scan results (port of main_window._apply_discovered_devices): the
    /// configuration is updated (persisted for real hardware; demo changes stay in memory),
    /// unchanged wiring keeps the live session, anything else tears the engine down and
    /// reconnects with the new topology.
    pub fn apply_scan_result(&mut self, discovered: &[alicat_core::discovery::DiscoveredDevice]) -> Result<ScanApplyOutcome, String> {
        if discovered.is_empty() { return Ok(ScanApplyOutcome::default()); }
        let (out, reconnect) = self.apply_scan_config(discovered)?;
        // main_window._apply_discovered_devices 4195: self._trend_history.clear()
        self.trend_history.clear();
        if !reconnect { return Ok(out); }
        self.reconnect_with_current_cfg();
        Ok(ScanApplyOutcome { selected: out.selected, unchanged: false, reconnected: self.connected })
    }

    /// Tear down the live engine (if any) and connect again with the current configuration — the steps
    /// apply_scan_result used after a wiring change (demo restarts its simulator, real hardware reconnects via
    /// connect_real). Shared with the settings-save flows (main_window.open_settings / open_device_config).
    pub fn reconnect_with_current_cfg(&mut self) {
        if self.connected { self.disconnect(); }
        self.engine = None;
        self.snapshots.clear();
        self.reset_card_tracking();
        if self.demo { self.start_simulator(); self.connect(); }
        else { self.connect_real(); }
    }


    /// First half of apply_scan_result without touching the engine: update (and for real
    /// hardware persist) the configuration. Returns the outcome and whether the wire changed
    /// (needs_reconnect). Kept separate so persistence can be tested without opening any port.
    pub fn apply_scan_config(&mut self, discovered: &[alicat_core::discovery::DiscoveredDevice]) -> Result<(ScanApplyOutcome, bool), String> {
        let before = alicat_core::scan_apply::connection_signature(&self.cfg);
        let demo = self.demo;
        let (new_cfg, selected) = alicat_core::scan_apply::apply_discovered(&self.cfg, discovered, demo);
        let after = alicat_core::scan_apply::connection_signature(&new_cfg);
        if demo {
            self.cfg = new_cfg; // demo nameplates/ports are never persisted
        } else {
            alicat_core::config::save_config(&new_cfg, self.config_path_override.as_deref()).map_err(|e| format!("保存配置失败：{e}"))?;
            self.cfg = new_cfg;
        }
        // main_window._apply_discovered_devices 4177: self._identity_known = True (also in demo)
        self.identity_known = true;
        self.push_log("INFO", format!("扫描选中 {} 台设备；正在建立连接。", selected));
        if self.connected && before == after {
            self.push_log("INFO", "设备与端口均未变化，保持现有连接不重连。".into());
            return Ok((ScanApplyOutcome { selected, unchanged: true, reconnected: false }, false));
        }
        Ok((ScanApplyOutcome { selected, unchanged: false, reconnected: false }, true))
    }

    /// Real-hardware path (never used for demo): prepare the I/O daemon (persisting the
    /// config and restarting the daemon when its profile fingerprint changed), fall back
    /// to a direct serial engine when the daemon is unavailable or disabled.
    pub fn connect_real(&mut self) {
        if self.demo || self.connected { return; }
        let cfg = self.cfg.clone();
        let config_path = self.config_path_override.clone().or_else(|| {
            let p = PathBuf::from(&self.config_label);
            if p.extension().map(|e| e == "json").unwrap_or(false) { Some(p) } else { None }
        });
        let mut messages: Vec<String> = Vec::new();
        let daemon_ready = daemon_boot::prepare_daemon_for_connect(&cfg, config_path.as_deref(), Some(&self.profile_path), &mut |m| messages.push(m.to_string()));
        for m in messages { let level = Self::daemon_boot_level(&m); self.push_log(level, m); }
        if daemon_ready {
            let daemon = DaemonEngine::from_config(&cfg, self.read_only);
            self.engine = Some(EngineHandle::daemon(daemon));
            self.push_log("INFO", "窗口经 alicatd 访问串口（IO 守护进程）".into());
        } else if cfg.io_daemon {
            self.push_log("WARN", "守护进程不可用：本次回退为窗口直连串口。".into());
            let bus = alicat_core::bus_select::make_bus(cfg.clone(), self.read_only, Some(raw_bus_logger(&self.raw_queue)));
            let mut engine = Engine::new(cfg.clone(), bus);
            if self.read_only { engine.set_read_only(true); }
            self.engine = Some(EngineHandle::direct(engine));
        } else {
            let bus = alicat_core::bus_select::make_bus(cfg.clone(), self.read_only, Some(raw_bus_logger(&self.raw_queue)));
            let mut engine = Engine::new(cfg.clone(), bus);
            if self.read_only { engine.set_read_only(true); }
            self.engine = Some(EngineHandle::direct(engine));
        }
        self.connect();
    }

/// main_window._prepare_daemon_for_connect's log callback: daemon_boot messages are WARN when they mention 回退
/// (fall back to the window-direct serial link), INFO otherwise.
pub(crate) fn daemon_boot_level(message: &str) -> &'static str {
    if message.contains("回退") { "WARN" } else { "INFO" }
}

    /// True when the window is served by the I/O daemon rather than an in-process engine.
    pub fn uses_daemon(&self) -> bool { self.engine.as_ref().map(|e| e.is_daemon()).unwrap_or(false) }

    pub fn from_config_file(config_file: Option<&str>, demo: bool, read_only: bool) -> Result<Self, String> {
        let cfg = load_config(config_file.map(Path::new)).map_err(|e| e.to_string())?;
        let label = config_file.map(|s| s.to_string()).unwrap_or_else(|| alicat_core::config::config_path().to_string_lossy().to_string());
        let mut state = UiState::new(cfg, label, demo, read_only);
        // main_window.__init__ 585: self._infer_missing_roles() runs once the window knows demo/read_only (UiState::new
        // has applied the demo labels by now) and before anything reads roles; a change is persisted outside demo
        // mode (_persist_config skips saving in demo, 3938–3939).
        state.infer_missing_roles_and_persist();
        Ok(state)
    }

    /// main_window._infer_missing_roles (3915–3930): give every device whose role is still unknown/empty one from
    /// its gas (infer_role); a manual choice is never overridden; when anything changed the migrated config is
    /// written (outside demo mode — _persist_config skips saving in demo). Called from from_config_file (the
    /// window's startup path, like MainWindow.__init__ 585).
    pub fn infer_missing_roles_and_persist(&mut self) {
        let mut changed = false;
        for device in self.cfg.devices.iter_mut() {
            let role = device.role.trim().to_lowercase();
            if !role.is_empty() && role != "unknown" { continue; }
            let guessed = alicat_core::scan_apply::infer_role(&device.gas);
            if guessed != "unknown" {
                device.role = guessed.to_string();
                changed = true;
            }
        }
        if changed && !self.demo {
            if let Err(e) = alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref()) {
                self.push_log("WARN", format!("保存配置失败：{e}"));
            }
        }
    }

    /// Tick hook (Watchdog.update every 3 s in Python; sampled more often here): remember the peak private MiB.
    pub fn refresh_memory_peak(&mut self) {
        if let Some(s) = alicat_core::memory::sample() {
            let private_mb = (s.private_mb * 10.0).round() / 10.0;
            if private_mb > self.memory_peak_mb { self.memory_peak_mb = private_mb; }
        }
    }

    /// main_window._memory_summary(): sample now (private/working-set MiB rounded to 0.1 like Python), report the peak
    /// private MiB, level by the Python thresholds, poll interval and buffer sizes. trend_points is the Python
    /// measure sum(len(h) for h in _trend_history.values()) over the TrendPoint rings.
    pub fn memory_summary(&self) -> MemorySummary {
        let (working_set_mb, memory_mb) = match alicat_core::memory::sample() {
            Some(s) => (((s.working_set_mb * 10.0).round() / 10.0), ((s.private_mb * 10.0).round() / 10.0)),
            None => (0.0, 0.0),
        };
        let trend_points: usize = self.trend_history.values().map(|v| v.len()).sum();
        MemorySummary {
            memory_mb,
            working_set_mb,
            peak_mb: self.memory_peak_mb.max(memory_mb),
            level: if self.memory_level == "ok" { alicat_core::memory::level_for(memory_mb) } else { self.memory_level },
            trend_points,
            log_rows: self.logs.len(),
            poll_ms: self.cfg.safety.poll_interval_ms,
        }
    }

    /// main_window._reset_buffers(): operator escape hatch — drop trace history and the log view, reset the memory
    /// peak state, then append the confirmation line (the log ends up holding just that INFO line).
    pub fn reset_buffers(&mut self) {
        // main_window._reset_buffers 5811–5812: history.clear() on every device's _trend_history deque
        for h in self.trend_history.values_mut() { h.clear(); }
        self.card_recent.clear();
        self.recent_actuals.clear();
        self.logs.clear();
        self.memory_peak_mb = 0.0;
        // main_window._reset_buffers: _trend_shed = False; _memory_reduced = False (the watchdog level ladder, like Python, is not lowered)
        self.memory_reduced = false;
        self.trend_shed = false;
        self.push_log("INFO", "已重置曲线与日志缓冲。".into());
    }

    /// main_window._check_memory: sample the process (called by tick every 5 s).
    pub fn check_memory(&mut self) { self.check_memory_with_sample(alicat_core::memory::sample()); }

    /// main_window._check_memory / Watchdog.update: remember the sample and peak; when the private-MiB level rises a
    /// step: warn → poll interval at least 1000 ms + WARN log; shed → trend_shed, _trim_buffers (last 200 logs), 2000 ms
    /// poll + ERROR log; exit → write the memory diagnostics file (INFO or ERROR log) + ERROR log + exit_requested.
    pub fn check_memory_with_sample(&mut self, value: Option<alicat_core::memory::MemorySample>) {
        let Some(value) = value else { return; };
        let round1 = |x: f64| (x * 10.0).round() / 10.0;
        let sample = alicat_core::memory::MemorySample { working_set_mb: round1(value.working_set_mb), private_mb: round1(value.private_mb) };
        self.memory_sample = Some(sample);
        let private_mb = sample.private_mb;
        if private_mb > self.memory_peak_mb { self.memory_peak_mb = private_mb; }
        let level = alicat_core::memory::level_for(private_mb);
        let rank = |l: &str| match l { "warn" => 1, "shed" => 2, "exit" => 3, _ => 0 };
        if rank(level) <= rank(self.memory_level) { return; }
        self.memory_level = level;
        match level {
            "warn" => {
                self.memory_reduced = true;
                let cur = if self.cfg.safety.poll_interval_ms <= 0 { 200 } else { self.cfg.safety.poll_interval_ms };
                self.cfg.safety.poll_interval_ms = cur.max(1000);
                self.push_log("WARN", format!("内存 {private_mb:.0} MB 超过 1.5 GB，轮询已降到 1 Hz。"));
            }
            "shed" => {
                self.trend_shed = true;
                self.trim_buffers();
                self.cfg.safety.poll_interval_ms = 2000;
                self.push_log("ERROR", format!("内存 {private_mb:.0} MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。"));
            }
            "exit" => {
                self.write_memory_diagnostics();
                self.push_log("ERROR", format!("内存 {private_mb:.0} MB 超过 3 GB，控制台将自行退出。"));
                self.exit_requested = true;
            }
            _ => {}
        }
    }

    /// main_window._trim_buffers: cap each device's trend history at the newest 600 points (the ring's capacity is
    /// kept), card_recent as well, and keep only the newest 200 log rows.
    pub fn trim_buffers(&mut self) {
        for h in self.trend_history.values_mut() {
            if h.len() > 600 { let drop = h.len() - 600; h.drain(0..drop); }
        }
        for v in self.card_recent.values_mut() {
            if v.len() > 600 { let drop = v.len() - 600; v.drain(0..drop); }
        }
        if self.logs.len() > 200 { let drop = self.logs.len() - 200; self.logs.drain(0..drop); }
    }

    /// main_window._write_memory_diagnostics: write <session_base>/memory-diagnostics-YYYYMMDD-HHMMSS.json with the
    /// memory summary and enabled device ids, logging INFO 内存诊断已写入 {path} or ERROR 内存诊断写入失败：{exc}.
    pub fn write_memory_diagnostics(&mut self) {
        let s = self.memory_summary();
        let summary = serde_json::json!({
            "memory_mb": s.memory_mb, "working_set_mb": s.working_set_mb, "peak_mb": s.peak_mb,
            "level": s.level, "trend_points": s.trend_points, "log_rows": s.log_rows, "poll_ms": s.poll_ms
        });
        let devices: Vec<String> = self.cfg.devices.iter().filter(|d| d.enabled).map(|d| d.id.clone()).collect();
        let payload = serde_json::json!({"summary": summary, "devices": devices});
        match alicat_core::memory::write_diagnostics(&self.session_base, payload) {
            Ok(path) => self.push_log("INFO", format!("内存诊断已写入 {}", path.display())),
            Err(exc) => self.push_log("ERROR", format!("内存诊断写入失败：{exc}")),
        }
    }

    /// main_window._device_zero_state: unknown when no online snapshot; unzeroed when any online snapshot has a
    /// non-zero setpoint or mass flow (abs > 1e-9); zero when every online device reads 0 / None.
    pub fn device_zero_state(&self) -> &'static str {
        let online: Vec<&DeviceSnapshot> = self.snapshots.iter().filter(|s| s.online).collect();
        if online.is_empty() { return "unknown"; }
        for snap in online {
            for value in [snap.setpoint, snap.mass_flow] {
                if let Some(v) = value { if v.abs() > 1e-9 { return "unzeroed"; } }
            }
        }
        "zero"
    }

    pub fn elapsed_label(&self) -> String {
        let secs = self.connected_at.map(|t| t.elapsed().as_secs()).unwrap_or(0);
        format!("{:02}:{:02}:{:02}", secs / 3600, (secs % 3600) / 60, secs % 60)
    }
}

/// Bus-level raw logger that queues frames for UiState::drain_raw_frames (the direct-connect
/// path passes this to bus_select::make_bus, the counterpart of worker.py raw_logger=session.raw).
pub fn raw_bus_logger(queue: &Arc<Mutex<Vec<(String, String, String)>>>) -> alicat_core::bus::BusLogger {
    let q = queue.clone();
    std::sync::Arc::new(move |port_id: &str, direction: &str, text: &str| {
        if let Ok(mut g) = q.lock() { g.push((port_id.to_string(), direction.to_string(), text.to_string())); }
    })
}

/// Test access to the state's raw frame queue (lets tests push frames as the bus would).
pub fn raw_queue_of(state: &UiState) -> Arc<Mutex<Vec<(String, String, String)>>> { state.raw_queue.clone() }

impl Drop for UiState {
    fn drop(&mut self) {
        if let Some(logger) = self.logger.as_mut() { logger.close(); }
    }
}
