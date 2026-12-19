//! Window state for the egui view (independent of eframe so kittest can drive it).

use alicat_core::bus::AlicatBus;
use alicat_core::config::load_config;
use alicat_core::daemon_boot;
use alicat_core::daemon_client::DaemonEngine;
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
    pub fn set_read_only(&mut self, value: bool) {
        if let Some(d) = self.daemon.as_mut() { let _ = d.set_read_only(value); }
        if let Some(e) = self.direct.as_mut() { e.set_read_only(value); }
    }
}

#[derive(Clone, Debug)]
pub struct LogEntry { pub time: String, pub level: String, pub text: String }

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum LogFilter { All, Condition, Info, Warn, Error }

impl LogFilter {
    pub fn label(&self) -> &'static str {
        match self { LogFilter::All => "全部", LogFilter::Condition => "工况", LogFilter::Info => "信息", LogFilter::Warn => "告警", LogFilter::Error => "错误" }
    }
    pub fn matches(&self, e: &LogEntry) -> bool {
        match self {
            LogFilter::All => true,
            LogFilter::Condition => e.level == "CONDITION" || e.level == "工况",
            LogFilter::Info => e.level == "INFO" || e.level == "信息",
            LogFilter::Warn => e.level == "WARN" || e.level == "告警" || e.level == "WARNING",
            LogFilter::Error => e.level == "ERROR" || e.level == "错误",
        }
    }
}

pub fn hhmmss() -> String { Local::now().format("%H:%M:%S").to_string() }

pub struct UiState {
    pub cfg: AppConfig,
    pub config_label: String,
    pub demo: bool,
    pub read_only: bool,
    pub engine: Option<EngineHandle>,
    pub stats: Option<ExperimentStats>,
    pub stats_path: PathBuf,
    pub profile_path: PathBuf,
    pub config_path_override: Option<PathBuf>,
    pub logger: Option<SessionLogger>,
    pub session_base: PathBuf,
    pub session_dir: Option<PathBuf>,
    pub log_search: String,
    pub log_search_open: bool,
    pending_logs: Arc<Mutex<Vec<(String, String)>>>,
    pub snapshots: Vec<DeviceSnapshot>,
    pub connected: bool,
    pub connect_message: String,
    pub connect_failed: bool,
    pub workbook: Option<WorkbookData>,
    pub workbook_path: String,
    pub selected_condition: Option<usize>,
    pub logs: Vec<LogEntry>,
    pub log_filter: LogFilter,
    pub filter_device: String,
    pub filter_status: String,
    pub filter_kind: String,
    pub search: String,
    pub last_poll: Option<Instant>,
    pub poll_ms: f64,
    pub started: Instant,
    pub connected_at: Option<Instant>,
    pub action_note: String,
    pub auto_step: bool,
    pub demo_latency_s: f64,
    pub view_mode: ViewMode,
}

fn offline_snapshot(device: &alicat_core::model::DeviceConfig) -> DeviceSnapshot {
    DeviceSnapshot {
        device_id: device.id.clone(), unit_id: device.unit_id.clone(), gas: device.gas.clone(),
        online: false, unit_label: device.unit.clone(), ..DeviceSnapshot::default()
    }
}

impl UiState {
    pub fn new(cfg: AppConfig, config_label: String, demo: bool, read_only: bool) -> Self {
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
            stats: None,
            cfg, config_label, demo, read_only, engine: None,
            pending_logs: Arc::new(Mutex::new(Vec::new())),
            snapshots, connected: false, connect_message: String::new(), connect_failed: false,
            workbook: None, workbook_path: String::new(), selected_condition: None,
            logs: Vec::new(), log_filter: LogFilter::All,
            filter_device: "全部设备".into(), filter_status: "全部状态".into(), filter_kind: "按设备类型".into(),
            search: String::new(), last_poll: None, poll_ms: 0.0, started: Instant::now(),
            connected_at: None, action_note: String::new(), auto_step: false, demo_latency_s: 0.012,
            view_mode,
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

    pub fn connect(&mut self) {
        let Some(engine) = self.engine.as_mut() else { return; };
        let result = engine.connect();
        self.connected = result.connected;
        self.connect_failed = !result.connected;
        self.connect_message = result.message.clone();
        if result.connected {
            self.connected_at = Some(Instant::now());
            self.snapshots = engine.snapshot_list();
        }
        self.drain_logs();
        self.last_poll = Some(Instant::now());
    }

    pub fn disconnect(&mut self) {
        if let Some(engine) = self.engine.as_mut() { engine.disconnect(); }
        self.connected = false;
        self.connected_at = None;
        self.drain_logs();
    }

    pub fn toggle_demo(&mut self) {
        if self.demo {
            if self.connected { self.disconnect(); }
            self.demo = false;
            self.push_log("INFO", "已退出演示模式：演示设备与连接已清理。".into());
        } else {
            self.demo = true;
            self.start_simulator();
            self.connect();
        }
    }

    pub fn set_read_only(&mut self, value: bool) {
        if value == self.read_only { return; }
        self.read_only = value;
        if let Some(engine) = self.engine.as_mut() { engine.set_read_only(value); }
        if value { self.push_log("INFO", "只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。".into()); }
        else { self.push_log("INFO", "只读安全模式已关闭：写入控制已恢复。".into()); }
    }

    pub fn load_workbook(&mut self, path: &str) -> bool {
        match excel::load_workbook_data(&self.cfg.excel, Some(path), &self.cfg.devices) {
            Ok(data) => {
                let n = data.conditions.len();
                let sheets = data.sheets.len();
                let first = !data.conditions.is_empty();
                let signature = data.stats.get("signature").and_then(|v| v.as_str()).unwrap_or("").to_string();
                let mut stats = ExperimentStats::with_path(self.stats_path.clone());
                stats.open(path, &signature);
                self.stats = Some(stats);
                self.workbook_path = path.to_string();
                self.workbook = Some(data);
                self.selected_condition = if first { Some(0) } else { None };
                self.push_log("INFO", format!("已加载 {n} 条工况，{sheets} 个 sheet。"));
                self.action_note = format!("已加载 {n} 条工况");
                true
            }
            Err(e) => {
                self.push_log("ERROR", format!("加载 Excel 失败：{e}"));
                self.action_note = "加载 Excel 失败".into();
                false
            }
        }
    }

    pub fn push_log(&mut self, level: &str, text: String) {
        self.ensure_logger();
        self.logs.push(LogEntry { time: hhmmss(), level: level.to_string(), text: text.clone() });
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

    pub fn log_matches_search(&self, e: &LogEntry) -> bool {
        let q = self.log_search.trim().to_lowercase();
        if q.is_empty() { return true; }
        e.text.to_lowercase().contains(&q) || e.time.contains(&q) || e.level.to_lowercase().contains(&q)
    }

    fn drain_logs(&mut self) {
        let drained: Vec<(String, String)> = { let mut g = self.pending_logs.lock().unwrap_or_else(|e| e.into_inner()); std::mem::take(&mut *g) };
        for (level, msg) in drained {
            let level = match level.to_uppercase().as_str() { "WARNING" => "WARN", other => other }.to_string();
            self.push_log(&level, msg);
        }
    }

    /// Advance time: drain logs, poll the demo engine every 200 ms.
    pub fn tick(&mut self) {
        self.drain_logs();
        let due = self.last_poll.map(|t| t.elapsed() >= Duration::from_millis(200)).unwrap_or(true);
        if self.connected && due {
            let started = Instant::now();
            if let Some(engine) = self.engine.as_mut() {
                engine.poll_all();
                self.snapshots = engine.snapshot_list();
            }
            self.poll_ms = started.elapsed().as_secs_f64() * 1000.0;
            self.last_poll = Some(Instant::now());
            self.write_measurements();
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
        let started = Instant::now();
        if let Some(engine) = self.engine.as_mut() {
            engine.poll_all();
            self.snapshots = engine.snapshot_list();
        }
        self.poll_ms = started.elapsed().as_secs_f64() * 1000.0;
        self.last_poll = Some(Instant::now());
        self.write_measurements();
        self.drain_logs();
    }

    pub fn conditions(&self) -> &[Condition] {
        self.workbook.as_ref().map(|w| w.conditions.as_slice()).unwrap_or(&[])
    }

    pub fn selected(&self) -> Option<&Condition> {
        let w = self.workbook.as_ref()?;
        self.selected_condition.and_then(|i| w.conditions.get(i))
    }

    pub fn condition_index_for_device(&self, device_id: &str) -> usize {
        self.cfg.devices.iter().position(|d| d.id == device_id).unwrap_or(0)
    }

    pub fn log_count(&self, filter: LogFilter) -> usize {
        self.logs.iter().filter(|e| filter.matches(e)).count()
    }

    pub fn online_count(&self) -> usize { self.snapshots.iter().filter(|s| s.online).count() }
    pub fn enabled_count(&self) -> usize { self.snapshots.len() }

    pub fn filtered_snapshots(&self) -> Vec<&DeviceSnapshot> {
        let q = self.search.trim().to_lowercase();
        self.snapshots.iter().filter(|s| {
            let device = self.cfg.devices.iter().find(|d| d.id == s.device_id);
            if self.filter_device != "全部设备" {
                if let Some(d) = device { if d.unit_id != self.filter_device.replace("Unit ", "") && d.gas != self.filter_device { return false; } }
            }
            match self.filter_status.as_str() {
                "在线" => if !s.online { return false; },
                "离线" => if s.online { return false; },
                _ => {}
            }
            if !q.is_empty() {
                let hay = format!("{} {} {} {}", s.device_id, s.unit_id, s.gas, device.map(|d| d.label.clone()).unwrap_or_default()).to_lowercase();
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
        for m in messages { self.push_log("INFO", m); }
        if daemon_ready {
            let daemon = DaemonEngine::from_config(&cfg, self.read_only);
            self.engine = Some(EngineHandle::daemon(daemon));
            self.push_log("INFO", "窗口经 alicatd 访问串口（IO 守护进程）".into());
        } else if cfg.io_daemon {
            self.push_log("WARN", "守护进程不可用：本次回退为窗口直连串口。".into());
            let mut engine = Engine::new(cfg.clone(), Box::new(AlicatBus::new(cfg.clone(), None, self.read_only)));
            if self.read_only { engine.set_read_only(true); }
            self.engine = Some(EngineHandle::direct(engine));
        } else {
            let mut engine = Engine::new(cfg.clone(), Box::new(AlicatBus::new(cfg.clone(), None, self.read_only)));
            if self.read_only { engine.set_read_only(true); }
            self.engine = Some(EngineHandle::direct(engine));
        }
        self.connect();
    }

    /// True when the window is served by the I/O daemon rather than an in-process engine.
    pub fn uses_daemon(&self) -> bool { self.engine.as_ref().map(|e| e.is_daemon()).unwrap_or(false) }

    pub fn from_config_file(config_file: Option<&str>, demo: bool, read_only: bool) -> Result<Self, String> {
        let cfg = load_config(config_file.map(Path::new)).map_err(|e| e.to_string())?;
        let label = config_file.map(|s| s.to_string()).unwrap_or_else(|| alicat_core::config::config_path().to_string_lossy().to_string());
        Ok(UiState::new(cfg, label, demo, read_only))
    }

    pub fn elapsed_label(&self) -> String {
        let secs = self.connected_at.map(|t| t.elapsed().as_secs()).unwrap_or(0);
        format!("{:02}:{:02}:{:02}", secs / 3600, (secs % 3600) / 60, secs % 60)
    }
}

impl Drop for UiState {
    fn drop(&mut self) {
        if let Some(logger) = self.logger.as_mut() { logger.close(); }
    }
}
