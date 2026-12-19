//! Window state for the egui view (independent of eframe so kittest can drive it).

use alicat_core::config::load_config;
use alicat_core::engine::Engine;
use alicat_core::excel;
use alicat_core::model::{AppConfig, Condition, DeviceSnapshot, WorkbookData};
use alicat_core::simulator::SimulatorBus;
use chrono::Local;
use std::path::Path;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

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

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum ViewMode { List, Grid }

pub struct UiState {
    pub cfg: AppConfig,
    pub config_label: String,
    pub demo: bool,
    pub read_only: bool,
    pub engine: Option<Engine>,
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
        match SimulatorBus::new(&self.cfg.devices, self.demo_latency_s, self.read_only, 0.0) {
            Ok(bus) => {
                let sink = self.pending_logs.clone();
                let engine = Engine::with_log(self.cfg.clone(), Box::new(bus), Some(Box::new(move |level, msg| {
                    if let Ok(mut g) = sink.lock() { g.push((level.to_string(), msg.to_string())); }
                })));
                self.engine = Some(engine);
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
        self.logs.push(LogEntry { time: hhmmss(), level: level.to_string(), text });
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
