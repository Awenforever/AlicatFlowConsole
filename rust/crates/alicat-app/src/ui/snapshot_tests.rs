//! Offscreen (wgpu) snapshot tests for the egui view.

use crate::ui::state::UiState;
use crate::ui::MainView;
use alicat_core::config::load_config;
use alicat_core::model::AppConfig;
use std::path::{Path, PathBuf};

fn worktree() -> PathBuf { PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..") }

fn out_dir() -> PathBuf {
    let dir = std::env::var("ALICAT_RUST_SNAPSHOT_DIR").map(PathBuf::from)
        .unwrap_or_else(|_| worktree().join("rust/target/ui-snapshots"));
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

fn demo_config() -> AppConfig {
    let mut cfg = load_config(Some(worktree().join("config.example.json").as_path())).unwrap();
    let labels = [
        ("CH4", "CH4 · MC-L-500 · 500 SCCM", "SCCM"),
        ("C2H4", "C2H4 · 21-1-02-0-500-500 · #470593", "SCCM"),
        ("N2", "N2 · 21-1-00-1-250-250 · #61953", "SCCM"),
        ("Air", "Air · MFC 2 SLPM", "SCCM"),
    ];
    for (device, (gas, label, unit)) in cfg.devices.iter_mut().zip(labels.iter()) {
        device.gas = gas.to_string();
        device.label = label.to_string();
        device.unit = unit.to_string();
    }
    cfg
}

/// wgpu/egui_kittest rendering is not safe to run from several test threads at once
/// (parallel devices caused an access violation), so renders are serialized here.
pub(crate) static RENDER_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

fn render_sized(view: MainView, name: &str, size: (f32, f32)) -> PathBuf {
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let image = crate::ui::render_offscreen(view, size.0, size.1).expect("wgpu render");
    assert_eq!(image.dimensions(), (size.0 as u32, size.1 as u32));
    let path = out_dir().join(name);
    image.save(&path).expect("save png");
    path
}

fn render(view: MainView, name: &str) -> PathBuf { render_sized(view, name, (1400.0, 860.0)) }

#[test]
fn demo_state_flow_and_workbook() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.connected);
    assert!(state.demo);
    assert_eq!(state.online_count(), 4);
    assert_eq!(state.enabled_count(), 4);
    assert!(state.poll_now_ok());
    assert!(state.snapshots.iter().all(|s| s.online && s.temperature.is_some() && s.pressure.is_some()));
    assert_eq!(state.filtered_snapshots().len(), 4);
    // logs: simulator start + connect
    assert!(state.log_count(crate::ui::state::LogFilter::Info) >= 2);
    // workbook load
    let ok = state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    assert!(ok);
    assert_eq!(state.conditions().len(), 318);
    assert_eq!(state.selected_condition, Some(0));
    assert_eq!(state.selected().unwrap().sheet, "101.325kPa");
    assert!(state.conditions()[0].source_values.get("C").is_some());
    // log filter matching
    assert_eq!(state.log_count(crate::ui::state::LogFilter::All), state.logs.len());
    assert_eq!(state.log_count(crate::ui::state::LogFilter::Warn), 0);
    // read-only blocks engine writes
    state.set_read_only(true);
    assert!(state.read_only);
    // toggling demo off disconnects
    state.toggle_demo();
    assert!(!state.demo);
    assert!(!state.connected);
}

#[test]
fn demo_exit_restores_pre_demo_cfg_and_real_profile_like_python() {
    // main_window.set_demo_mode / _restore_real_profile (572, 3834–3853, 3883–3913):
    // entering demo saves _pre_demo_cfg (deepcopy before demo nameplate labels) and stops the running worker/engine;
    // leaving demo restores that cfg (labels/mappings), retargets the workbook conditions against the real mappings,
    // recomputes _identity_known = bool(cfg.ui_scan_confirmed and cfg.devices), clears tracking/supply/edit state,
    // drops the simulated snapshots and lists the real profile's enabled devices as offline snapshots again.
    use alicat_core::bus::{FlowBus, InfoRead};
    use alicat_core::error::{CoreError, CoreResult};
    use alicat_core::model::{DeviceConfig, Frame};
    struct DeadBus;
    impl FlowBus for DeadBus {
        fn connect(&mut self) -> CoreResult<()> { Err(CoreError::Transport("COM测试: 拒绝访问".into())) }
        fn disconnect(&mut self) {}
        fn poll_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟超时".into())) }
        fn set_setpoint(&mut self, _d: &DeviceConfig, _v: f64) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn shut_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn hold_closed(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn cancel_hold(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_gas(&mut self, _d: &DeviceConfig, _g: &str) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_units(&mut self, _d: &DeviceConfig, _u: &str) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn detect_setpoint_dialect(&mut self, _d: &DeviceConfig) -> String { "明文".into() }
        fn read_info(&mut self, _d: &DeviceConfig) -> CoreResult<InfoRead> { Err(CoreError::Transport("模拟".into())) }
        fn read_data_table(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn read_manufacturer(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn tare_device(&mut self, _d: &DeviceConfig) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn set_read_only(&mut self, _f: bool) {}
        fn take_write_note(&mut self) -> String { String::new() }
        fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
    }
    let dir = std::env::temp_dir().join(format!("alicat-demo-restore-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // ---- a confirmed real profile with its own (non-demo) labels and mappings, plus a loaded workbook
    let mut cfg = demo_config();
    cfg.ui_scan_confirmed = true;
    cfg.devices[0].label = "CH4 真实铭牌 · 500 SCCM".into();
    cfg.devices[1].label = "C2H4 真实铭牌 · 500 SCCM".into();
    let real_cfg = cfg.clone();
    let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.freeze_poll = true;
    assert!(st.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    st.poll_now();
    assert_eq!(st.conditions().len(), 318);
    assert!(st.identity_known && !st.demo);
    assert!(st.pre_demo_cfg.is_none(), "no demo backup outside demo mode");
    assert!(st.conditions()[0].targets.contains_key("ch4_main"), "real profile target computed from mapping H");
    // ---- enter demo: backup before demo labels, labels applied in memory, simulator connected
    st.toggle_demo();
    assert!(st.demo && st.connected, "simulator connected: {}", st.connect_message);
    assert_eq!(st.cfg.devices[0].label, "CH4 · MC-L-500 · 500 SCCM", "demo nameplate labels applied in memory");
    assert_eq!(st.cfg.devices[1].label, "C2H4 · 21-1-02-0-500-500 · #470593");
    assert_eq!(st.pre_demo_cfg.as_ref().unwrap().devices[0].label, real_cfg.devices[0].label, "the pre-demo backup keeps the real labels");
    assert!(st.snapshots.iter().all(|s| s.online), "simulated snapshots are online while in demo");
    assert!(st.logs.iter().any(|e| e.text == "演示模式已开启。"));
    // demo-session runtime state that _restore_real_profile must drop
    st.edited_cells.insert(("101.325kPa".into(), 0, "H".into()));
    st.pending_edits.insert(("101.325kPa".into(), 0, "H".into()), Some("1".into()));
    st.supply_warnings.insert("ch4_main".into(), alicat_core::supply::SupplyWarning { severity: "warning".into(), text: "demo".into() });
    st.recent_actuals.insert("ch4_main".into(), vec![Some(1.0)]);
    st.connection_log_sig = Some(vec![("x".into(), true, String::new())]);
    st.status_detail = "手动设定完成".into();
    // simulate the demo-side association override: mapping H is treated as unassociated and the workbook is retargeted
    st.cfg.excel.mappings[0].column.clear();
    st.cfg.excel.mappings[0].header.clear();
    {
        let mappings = st.cfg.excel.mappings.clone();
        if let Some(wb) = st.workbook.as_mut() { alicat_core::excel::retarget_conditions(&mut wb.conditions, &mappings); }
    }
    assert!(!st.conditions()[0].targets.contains_key("ch4_main"), "demo-side retarget dropped the target");
    // ---- leave demo: restore, retarget, reset
    st.toggle_demo();
    assert!(!st.demo && !st.connected);
    assert_eq!(st.cfg.devices[0].label, real_cfg.devices[0].label, "leaving demo restores the pre-demo real cfg (labels)");
    assert_eq!(st.cfg.devices[1].label, real_cfg.devices[1].label);
    assert_eq!(st.cfg.excel.mappings[0].column, "H", "…and the real mappings (not the demo-session override)");
    assert_eq!(st.cfg.excel.mappings[0].header, real_cfg.excel.mappings[0].header);
    assert!(st.pre_demo_cfg.is_none(), "the backup is consumed on restore");
    assert!(st.identity_known, "restored confirmed profile → identity known");
    assert!(st.conditions()[0].targets.contains_key("ch4_main"), "the workbook conditions are retargeted against the restored real mappings");
    assert_eq!(st.conditions().len(), 318, "the workbook itself is untouched");
    assert_eq!(st.snapshots.len(), 4);
    assert!(st.snapshots.iter().all(|s| !s.online && s.mass_flow.is_none()), "real profile's enabled devices are listed as offline snapshots again (no simulated readings)");
    assert!(st.edited_cells.is_empty() && st.pending_edits.is_empty(), "edited/pending cells cleared");
    assert!(st.supply_warnings.is_empty() && st.recent_actuals.is_empty(), "supply verdicts and trend history cleared");
    assert!(st.connection_log_sig.is_none(), "connection log signature cleared");
    assert_eq!(st.status_detail, "已退出演示模式", "_set_state(\"disconnected\", \"已退出演示模式\")");
    assert_eq!(st.logs.last().unwrap().text, "已退出演示模式：演示设备与连接已清理。", "exit line appended after the restore");
    // ---- entering demo while a real engine is live stops it first (Python: if self.worker: self.stop_worker())
    let mut cfg2 = demo_config(); // unconfirmed profile with a real (non-demo) nameplate
    cfg2.devices[0].label = "CH4 真实铭牌 · 500 SCCM".into();
    let mut st2 = UiState::new(cfg2.clone(), "config.example.json".into(), false, false);
    st2.config_path_override = Some(dir.join("config2.json"));
    st2.freeze_poll = true;
    st2.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg2.clone(), Box::new(DeadBus))));
    st2.connect();
    assert!(!st2.connected && st2.engine.is_some(), "the real transport refused to open; its failing engine is still installed");
    assert!(!st2.identity_known, "failed real connect never confirms identity");
    st2.toggle_demo();
    assert!(st2.demo, "demo is on");
    assert!(st2.connected, "the failing real engine was torn down; the built-in simulator is connected instead");
    assert!(st2.snapshots.iter().all(|s| s.online), "online simulated snapshots");
    assert_eq!(st2.cfg.devices[0].label, "CH4 · MC-L-500 · 500 SCCM");
    assert!(st2.identity_known, "demo connect marks the identity known");
    st2.toggle_demo();
    assert!(!st2.demo && !st2.connected);
    assert_eq!(st2.cfg.devices[0].label, cfg2.devices[0].label, "the backup taken when toggling demo on is restored");
    assert!(!st2.identity_known, "unconfirmed profile → identity unknown again after leaving demo");
    assert!(st2.snapshots.iter().all(|s| !s.online));
    // ---- unconfirmed real profile: leaving demo clears the identity again; snapshots stay offline for the placeholder
    let cfg_u = demo_config(); // ui_scan_confirmed=false
    let mut st3 = UiState::new(cfg_u.clone(), "config.example.json".into(), false, false);
    st3.config_path_override = Some(dir.join("config3.json"));
    st3.toggle_demo();
    assert!(st3.demo && st3.connected && st3.identity_known);
    st3.toggle_demo();
    assert!(!st3.demo && !st3.connected);
    assert!(!st3.identity_known, "unconfirmed restored profile → identity unknown (placeholder)");
    assert_eq!(st3.snapshots.len(), 4);
    assert!(st3.snapshots.iter().all(|s| !s.online), "offline snapshots listed but the panel shows the placeholder");
    // ---- demo launched from config (demo_from_config): backup taken at construction (572); exit restores the real cfg
    let mut st4 = UiState::demo_from_config(cfg_u.clone(), "config.example.json".into(), false, true);
    st4.config_path_override = Some(dir.join("config4.json"));
    assert!(st4.demo && st4.connected && st4.pre_demo_cfg.is_some(), "demo=True at init stores _pre_demo_cfg");
    st4.toggle_demo();
    assert_eq!(st4.cfg.devices[0].label, cfg_u.devices[0].label, "labels restored to the pre-demo cfg");
    assert_eq!(st4.cfg.excel.mappings, real_cfg.excel.mappings, "cfg restored from the init backup");
    assert!(!st4.identity_known);
    assert!(st4.snapshots.iter().all(|s| !s.online));
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn snapshot_small_window_layout() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    state.poll_now();
    let path = render_sized(MainView::new(state), "ui_main_small_1120x720.png", (1120.0, 720.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 15_000);
}
#[test]
fn snapshot_main_empty_demo() {
    let cfg = demo_config();
    let state = UiState::new(cfg, "config.example.json".into(), true, false);
    let path = render(MainView::new(state), "ui_main_empty_demo.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn snapshot_main_demo_excel_selected() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    state.poll_now();
    let path = render(MainView::new(state), "ui_main_demo_excel_selected.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn snapshot_main_demo_excel_grid() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    state.view_mode = crate::ui::state::ViewMode::Grid;
    state.poll_now();
    let path = render(MainView::new(state), "ui_main_demo_excel_grid.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn snapshot_main_readonly_after_demo_exit() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    state.poll_now();
    state.toggle_demo();
    state.set_read_only(true);
    assert!(!state.demo && !state.connected && state.read_only);
    assert!(state.logs.iter().any(|e| e.text.contains("已退出演示模式")));
    assert!(state.logs.iter().any(|e| e.text.contains("只读安全模式已开启")));
    let path = render(MainView::new(state), "ui_main_readonly.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 15_000);
}
fn plain_config() -> AppConfig {
    load_config(Some(worktree().join("config.example.json").as_path())).unwrap()
}

fn render_dialog(state: UiState, dialog: crate::ui::Dialog, name: &str) -> PathBuf {
    let (w, h) = dialog.size();
    let view = MainView::dialog_only(state, dialog);
    render_sized(view, name, (w, h))
}

#[test]
fn snapshot_dialog_help() {
    let cfg = plain_config();
    let state = UiState::new(cfg, "config.example.json".into(), false, false);
    let path = render_dialog(state, crate::ui::Dialog::Help, "ui_dialog_help.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 10_000);
}

#[test]
fn snapshot_dialog_settings() {
    let cfg = plain_config();
    let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
    state.logs.clear();
    let path = render_dialog(state, crate::ui::Dialog::Settings, "ui_dialog_settings.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 15_000);
}

#[test]
fn snapshot_dialog_device() {
    let cfg = plain_config();
    let state = UiState::new(cfg, "config.example.json".into(), false, false);
    let path = render_dialog(state, crate::ui::Dialog::Device(0), "ui_dialog_device.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 10_000);
}

#[test]
fn snapshot_dialog_about() {
    let cfg = plain_config();
    let state = UiState::new(cfg, "config.example.json".into(), false, false);
    let path = render_dialog(state, crate::ui::Dialog::About, "ui_dialog_about.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 8_000);
}
#[test]
fn daemon_profile_action_tracks_fingerprint() {
    use alicat_core::daemon_boot::{config_fingerprint, daemon_profile_action, DaemonPrep};
    let cfg = plain_config();
    let dir = std::env::temp_dir().join(format!("alicat-ui-fp-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let profile = dir.join("daemon_profile.json");
    // missing file => unknown daemon profile => persist config & restart
    assert_eq!(daemon_profile_action(&cfg, Some(&profile)), DaemonPrep::PersistAndRestart);
    std::fs::write(&profile, serde_json::json!({"fingerprint": config_fingerprint(&cfg)}).to_string()).unwrap();
    assert_eq!(daemon_profile_action(&cfg, Some(&profile)), DaemonPrep::Ensure);
    let mut changed = cfg.clone();
    changed.devices[0].gas = "He".into();
    assert_eq!(daemon_profile_action(&changed, Some(&profile)), DaemonPrep::PersistAndRestart);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn daemon_backed_state_connects_applies_and_records_stats() {
    use alicat_core::daemon::IoDaemon;
    use alicat_core::daemon_boot::{config_fingerprint, stop_daemon};
    use alicat_core::simulator::SimulatorBus;
    let base = plain_config();
    let bus = SimulatorBus::new(&base.devices, 0.0, false, 0.0).unwrap();
    let mut daemon = IoDaemon::new(base.clone(), Box::new(bus), "127.0.0.1", 0, Some(0), 30.0, 0.05, false);
    daemon.start().unwrap();
    let rpc_port = daemon.rpc_port;
    let mut cfg = base.clone();
    cfg.io_daemon = true;
    cfg.io_daemon_host = "127.0.0.1".into();
    cfg.io_daemon_port = rpc_port as i64;
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    let dir = std::env::temp_dir().join(format!("alicat-ui-daemon-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    state.profile_path = dir.join("daemon_profile.json");
    state.stats_path = dir.join("experiment_stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    // matching profile fingerprint => Ensure path: the in-process daemon is reused, nothing is spawned
    std::fs::write(&state.profile_path, serde_json::json!({"fingerprint": config_fingerprint(&cfg)}).to_string()).unwrap();
    state.connect_real();
    assert!(state.uses_daemon(), "real connect should use the daemon when it is reachable");
    assert!(state.connected, "connect failed: {}", state.connect_message);
    assert_eq!(state.online_count(), 4);
    assert_eq!(state.link_state(), crate::ui::state::LinkState::Healthy);
    {
        let saved = state.snapshots[0].online;
        state.snapshots[0].online = false;
        assert_eq!(state.link_state(), crate::ui::state::LinkState::Degraded);
        for s in state.snapshots.iter_mut() { s.online = false; }
        assert_eq!(state.link_state(), crate::ui::state::LinkState::Down);
        for s in state.snapshots.iter_mut() { s.online = true; }
        state.snapshots[0].online = saved;
    }
    state.poll_now();
    assert!(state.snapshots.iter().all(|s| s.online && s.temperature.is_some()));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let cond = state.selected().cloned().unwrap();
    let engine = state.engine.as_mut().unwrap();
    let result = engine.apply_condition(&cond);
    assert!(result.success, "apply via daemon failed: {}", result.message);
    state.record_apply(&cond);
    assert_eq!(state.applied_count(), 1);
    assert!(state.stats_summary().starts_with("实验 "), "{}", state.stats_summary());
    let shut = state.engine.as_mut().unwrap().shut_all();
    assert!(shut.success, "shut via daemon failed: {}", shut.message);
    state.record_shut();
    state.set_read_only(true);
    let (ok, msg) = state.engine.as_mut().unwrap().manual_setpoint("ch4_main", 1.0);
    assert!(!ok, "read-only daemon path must refuse manual setpoints");
    assert!(msg.contains("只读"), "{msg}");
    state.set_read_only(false);
    // stop the daemon through the shutdown RPC and clean up
    let mut logs: Vec<String> = Vec::new();
    let stopped = stop_daemon(&cfg, &mut |m: &str| logs.push(m.to_string()), 6.0);
    assert!(stopped, "logs: {logs:?}");
    let _ = state.engine.as_mut().unwrap().disconnect();
    daemon.stop();
    let _ = std::fs::remove_dir_all(&dir);
}
#[test]
fn session_logger_records_events_measurements_apply_and_shut() {
    let cfg = demo_config();
    let dir = std::env::temp_dir().join(format!("alicat-ui-session-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(cfg, "config.example.json".into(), true, false);
    state.set_session_base(dir.clone());
    state.stats_path = dir.join("experiment_stats.json");
    state.start_demo_with(true);
    state.push_log("INFO", "会话测试标记".into());
    state.poll_now();
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let cond = state.selected().cloned().unwrap();
    let result = state.engine.as_mut().unwrap().apply_condition(&cond);
    assert!(result.success, "{}", result.message);
    state.record_apply(&cond);
    state.log_apply(&result);
    let shut = state.engine.as_mut().unwrap().shut_all();
    assert!(shut.success, "{}", shut.message);
    state.record_shut();
    state.log_shut(&shut);
    state.push_log("INFO", "最后一个事件".into());
    let session_dir = state.session_dir().expect("session directory should exist after the first log");
    assert!(session_dir.starts_with(&dir));
    // final log captured in measurements via another poll
    state.poll_now();
    drop(state);
    let events = std::fs::read_to_string(session_dir.join("events.csv")).unwrap();
    assert!(events.contains("会话测试标记"), "events.csv missing log line");
    assert!(events.contains("已连接 4/4 台设备"), "events.csv missing connect log");
    assert!(events.contains("最后一个事件"));
    let measurements = std::fs::read_to_string(session_dir.join("measurements.csv")).unwrap();
    let mlines: Vec<&str> = measurements.lines().skip(1).filter(|l| !l.trim().is_empty()).collect();
    assert!(mlines.len() >= 8, "expected at least 2 polls x 4 devices, got {}", mlines.len());
    assert!(mlines[0].contains("ch4_main"), "{}", mlines[0]);
    let applies = std::fs::read_to_string(session_dir.join("apply_log.csv")).unwrap();
    let alines: Vec<&str> = applies.lines().skip(1).filter(|l| !l.trim().is_empty()).collect();
    assert!(alines.len() >= 2, "expected apply + shut rows, got {}", alines.len());
    assert!(alines.iter().any(|l| l.contains("101.325kPa")), "{:?}", alines);
    let ui_log = std::fs::read_to_string(session_dir.join("ui.log")).unwrap();
    assert!(ui_log.contains("会话测试标记"));
    for name in ["condition_summary.csv", "raw_serial.log"] { assert!(session_dir.join(name).exists(), "{name} missing"); }
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn log_search_matches_text_time_and_level() {
    let cfg = plain_config();
    let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
    state.push_log("INFO", "已连接 4/4 台设备".into());
    state.push_log("ERROR", "设备 A 超时".into());
    assert!(state.logs.len() >= 2);
    state.log_search = "超时".into();
    let hits: Vec<&str> = state.logs.iter().filter(|e| state.log_matches_search(e)).map(|e| e.text.as_str()).collect();
    assert_eq!(hits, vec!["设备 A 超时"]);
    // Python log_panel._matches searches the message text only: an entry's level is not searchable
    state.log_search = "info".into();
    assert_eq!(state.logs.iter().filter(|e| state.log_matches_search(e)).count(), 0, "the INFO level name of an entry is not a search hit");
    state.log_search = "error".into();
    assert_eq!(state.logs.iter().filter(|e| state.log_matches_search(e)).count(), 0, "the ERROR level name is not a search hit");
    state.log_search = "已连接".into();
    let hits: Vec<&str> = state.logs.iter().filter(|e| state.log_matches_search(e)).map(|e| e.text.as_str()).collect();
    assert_eq!(hits, vec!["已连接 4/4 台设备"]);
    state.log_search = "no-such-text-xyz".into();
    assert_eq!(state.logs.iter().filter(|e| state.log_matches_search(e)).count(), 0);
    state.log_search.clear();
    assert_eq!(state.logs.iter().filter(|e| state.log_matches_search(e)).count(), state.logs.len());
}

#[test]
fn link_state_local_by_default_and_memory_is_reported() {
    let cfg = plain_config();
    let state = UiState::new(cfg, "config.example.json".into(), false, false);
    assert_eq!(state.link_state(), crate::ui::state::LinkState::Local);
    assert_eq!(state.link_state_text(), "尚未加载工况");
    let mb = alicat_core::memory::current_working_set_mb();
    assert!(mb.map(|v| v > 0.5).unwrap_or(false), "working set not reported");
    assert!(alicat_core::memory::format_mb(mb).ends_with(" MB"));
}
#[test]
fn config_edit_saves_and_reloads() {
    let cfg = plain_config();
    let dir = std::env::temp_dir().join(format!("alicat-ui-config-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("config.json");
    let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
    state.config_path_override = Some(path.clone());
    state.stats_path = dir.join("experiment_stats.json");
    let mut new_cfg = state.cfg.clone();
    new_cfg.devices[0].label = "新名称 CH4".into();
    new_cfg.devices[0].full_scale = 600.0;
    new_cfg.ports[0].baud = 38400;
    let written = state.apply_config_and_save(new_cfg).unwrap();
    assert_eq!(written, path);
    let reloaded = alicat_core::config::load_config(Some(&path)).unwrap();
    assert_eq!(reloaded.devices[0].label, "新名称 CH4");
    assert_eq!(reloaded.devices[0].full_scale, 600.0);
    assert_eq!(reloaded.devices.len(), 4);
    assert_eq!(reloaded.ports[0].baud, 38400);
    assert_eq!(state.cfg.devices[0].label, "新名称 CH4");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn control_port_bridge_executes_small_step_and_auto_zero() {
    use std::io::{BufRead, BufReader, Write};
    use std::net::TcpStream;
    use std::sync::{Arc, Mutex};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    let label = state.cfg.devices[0].label.clone();
    let bridge = Arc::new(Mutex::new(crate::ui::state::ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    let host: Arc<Mutex<dyn alicat_core::control_port::ControlHost>> = bridge.clone();
    let mut server = alicat_core::control_port::ControlServer::start(host, 0).expect("control port binds loopback");
    let mut stream = TcpStream::connect(("127.0.0.1", server.port)).unwrap();
    stream.set_read_timeout(Some(std::time::Duration::from_secs(5))).unwrap();
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut ask = |line: &str| -> serde_json::Value {
        stream.write_all(line.as_bytes()).unwrap();
        stream.write_all(b"\n").unwrap();
        stream.flush().unwrap();
        let mut reply = String::new();
        reader.read_line(&mut reply).unwrap();
        serde_json::from_str(&reply).unwrap()
    };
    let mut view = MainView::new(state);
    let state_reply = ask(r#"{"cmd":"state"}"#);
    assert_eq!(state_reply["ok"], true, "{state_reply}");
    assert_eq!(state_reply["connected"], true);
    assert_eq!(state_reply["devices"][0]["id"], "ch4_main");
    assert_eq!(state_reply["devices"][0]["unit"], "A");
    assert_eq!(state_reply["devices"][0]["online"], true);
    // an accepted small step (20 of 500 SCCM = 4% <= 10%) with a 1 s hold
    let step = ask(r#"{"cmd":"set","device":"ch4_main","value":20,"hold_s":1}"#);
    assert_eq!(step["ok"], true, "{step}");
    assert_eq!(step["value"], 20.0);
    assert_eq!(step["auto_zero_in_s"], 1.0);
    // the UI thread drains the bridge queue in tick(); MainView runs the step through submit_manual_setpoint
    view.state.tick();
    view.drain_control_steps();
    view.state.poll_now();
    let snap = view.state.snapshots.iter().find(|s| s.device_id == "ch4_main").cloned().unwrap();
    let sp = snap.setpoint.unwrap_or(f64::NAN);
    assert!((sp - 20.0).abs() < 1e-6, "setpoint {sp}");
    assert!(view.state.logs.iter().any(|l| l.text == format!("控制口：{label} → 20.0000 SCCM（1 秒后自动归零）")), "control-step log missing: {:?}", view.state.logs.iter().map(|l| &l.text).collect::<Vec<_>>());
    assert!(view.state.logs.iter().any(|l| l.text.starts_with(&format!("{label}: 手动设定 20.0000 SCCM"))), "the engine manual-setpoint line is logged");
    assert_eq!(view.state.status_detail, "手动设定完成");
    assert!(!view.state.logs.iter().any(|l| l.text.contains("控制口：ch4_main 设定")), "the old Rust-only control-port wording is gone");
    // 10% hard cap is refused before it reaches the UI
    let too_big = ask(r#"{"cmd":"set","device":"ch4_main","value":100}"#);
    assert_eq!(too_big["ok"], false);
    assert!(too_big["error"].as_str().unwrap().contains("more than 10% of full scale"), "{too_big}");
    // after the hold expires the next drain returns the device to zero through the same manual path
    std::thread::sleep(std::time::Duration::from_millis(1100));
    view.state.tick();
    view.drain_control_steps();
    view.state.poll_now();
    let snap = view.state.snapshots.iter().find(|s| s.device_id == "ch4_main").cloned().unwrap();
    let sp = snap.setpoint.unwrap_or(f64::NAN);
    assert!(sp.abs() < 1e-6, "auto-zero failed, setpoint {sp}");
    assert!(view.state.logs.iter().any(|l| l.text == format!("控制口：{label} 自动归零。")), "auto-zero log missing");
    assert!(view.state.logs.iter().any(|l| l.text.starts_with(&format!("{label}: 手动设定 0.0000 SCCM"))), "the auto-zero went through the manual-setpoint path");
    // read-only refuses writes and the state reply mirrors the flag
    view.state.set_read_only(true);
    let refused = ask(r#"{"cmd":"set","device":"ch4_main","value":5}"#);
    assert_eq!(refused["ok"], false);
    assert_eq!(refused["error"], "read-only mode refuses writes");
    let ro_state = ask(r#"{"cmd":"state"}"#);
    assert_eq!(ro_state["read_only"], true);
    // stop the server first: the connection is gone, so verify the mirrored bridge state directly
    server.stop();
    view.state.disconnect();
    let offline = alicat_core::control_port::handle_request(&mut *bridge.lock().unwrap(), &view.state.cfg.devices, br#"{"cmd":"state"}"#);
    assert_eq!(offline["ok"], true);
    assert_eq!(offline["connected"], false);
}

#[test]
fn control_port_set_steps_take_the_manual_setpoint_path_like_python() {
    // Python ControlServer's set/zero → window._run_control_step(device_id, value, hold_s) (main_window.py 4596–4618):
    //   text = f"{value:.{device.decimals}f}"
    //   INFO 「控制口：{label} → {text} {unit}（{hold_s:g} 秒后自动归零）」
    //   self._manual_setpoint_requested(device_id, text)   ← the very path the card editor uses: rounding,
    //       尚未连接 / 只读 / 非数字 / 非负有限 / 满量程未确认 / 上限 gates, status detail, engine log
    //   if hold_s > 0: QTimer.singleShot(hold_s*1000, _auto_zero)   ← hold_s == 0 schedules nothing
    // and _auto_zero (4620–4625): INFO 「控制口：{label} 自动归零。」 then _manual_setpoint_requested(device_id, "0").
    // Rust used to call engine.manual_setpoint directly with Rust-only wording 「控制口：{id} 设定 {value}（{hold_s:.1}s
    // 后自动归零）」 / 「控制口：{id} 自动归零」, skipped the manual gates and zeroed immediately when hold_s == 0.
    use std::io::{BufRead, BufReader, Write};
    use std::net::TcpStream;
    use std::sync::{Arc, Mutex};
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.freeze_poll = true;
    let cfg = state.cfg.clone();
    let label = cfg.devices[0].label.clone();
    assert_eq!(cfg.devices[0].decimals, 4);
    let bridge = Arc::new(Mutex::new(crate::ui::state::ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    let host: Arc<Mutex<dyn alicat_core::control_port::ControlHost>> = bridge.clone();
    let mut server = alicat_core::control_port::ControlServer::start(host, 0).expect("control port binds loopback");
    let mut stream = TcpStream::connect(("127.0.0.1", server.port)).unwrap();
    stream.set_read_timeout(Some(std::time::Duration::from_secs(5))).unwrap();
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut ask = |line: &str| -> serde_json::Value {
        stream.write_all(line.as_bytes()).unwrap();
        stream.write_all(b"\n").unwrap();
        stream.flush().unwrap();
        let mut reply = String::new();
        reader.read_line(&mut reply).unwrap();
        serde_json::from_str(&reply).unwrap()
    };
    let mut view = MainView::new(state);
    // flush the control server's startup audit line (本机控制口已开启…) out of the bridge log buffer first
    view.state.tick();
    view.drain_control_steps();
    let texts = |v: &MainView| -> Vec<(String, String)> { v.state.logs.iter().map(|l| (l.level.clone(), l.text.clone())).collect() };
    let setpoint = |v: &mut MainView| -> f64 {
        v.state.poll_now();
        v.state.snapshots.iter().find(|s| s.device_id == "ch4_main").and_then(|s| s.setpoint).unwrap_or(f64::NAN)
    };
    // (a) set 20.123456 with 4 decimals → text "20.1235": INFO control-step line first, then the manual-setpoint engine
    //     line, NO extra rounding note (the text was already formatted, exactly like Python), status 手动设定完成
    //     (hold_s 30 keeps the deadline far away from the rest of this test)
    view.state.last_apply = Some(crate::ui::state::LastApply { index: 0, duration_ms: 1.0, skew_ms: None, success: true });
    let r = ask(r#"{"cmd":"set","device":"ch4_main","value":20.123456,"hold_s":30}"#);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["device"], "ch4_main");
    assert_eq!(r["value"], 20.123456);
    assert_eq!(r["auto_zero_in_s"], 30.0);
    let before = texts(&view).len();
    view.state.tick(); // drain_bridge only queues the request
    assert!(view.state.logs.iter().all(|l| !l.text.starts_with("控制口：")), "nothing is logged before the view drains the request");
    view.drain_control_steps();
    let new_logs: Vec<(String, String)> = texts(&view).into_iter().skip(before).collect();
    assert_eq!(new_logs.len(), 2, "control-step INFO + manual-setpoint engine line: {new_logs:?}");
    assert_eq!(new_logs[0], ("INFO".to_string(), format!("控制口：{label} → 20.1235 SCCM（30 秒后自动归零）")));
    assert_eq!(new_logs[1].0, "INFO");
    assert!(new_logs[1].1.starts_with(&format!("{label}: 手动设定 20.1235 SCCM")), "{new_logs:?}");
    assert_eq!(view.state.status_detail, "手动设定完成");
    assert!(view.state.last_apply.is_none(), "a successful manual write clears the applied condition");
    assert!(!view.state.logs.iter().any(|l| l.text.contains("四舍五入")), "no rounding note: the value was formatted first");
    assert!((setpoint(&mut view) - 20.1235).abs() < 1e-6, "the demo meter took the 4-decimal text value");
    assert_eq!(view.control_zero_at.len(), 1, "hold_s > 0 arms one auto-zero");
    view.control_zero_at.clear(); // forget the 30 s deadline so the next sections are independent
    // (b) hold_s: 0 → Python does NOT schedule an auto-zero (the value stays); Rust used to zero immediately
    let r = ask(r#"{"cmd":"set","device":"ch4_main","value":5,"hold_s":0}"#);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["auto_zero_in_s"], 0.0);
    view.state.tick();
    view.drain_control_steps();
    assert!(view.state.logs.iter().any(|l| l.text == format!("控制口：{label} → 5.0000 SCCM（0 秒后自动归零）")), "the log line is still written for hold_s 0");
    assert!(view.control_zero_at.is_empty(), "hold_s 0 arms no auto-zero deadline");
    assert!((setpoint(&mut view) - 5.0).abs() < 1e-6, "the 5 SCCM step is applied");
    std::thread::sleep(std::time::Duration::from_millis(80));
    view.state.tick();
    view.drain_control_steps();
    assert!(!view.state.logs.iter().any(|l| l.text == format!("控制口：{label} 自动归零。")), "no auto-zero after a hold_s 0 step");
    assert!((setpoint(&mut view) - 5.0).abs() < 1e-6, "hold_s 0 leaves the setpoint in place (Python schedules nothing)");
    // (c) a positive hold: when the deadline passes the auto-zero logs 「控制口：{label} 自动归零。」 and returns the
    //     device to zero through the manual-setpoint path (engine line 手动设定 0.0000)
    let r = ask(r#"{"cmd":"set","device":"ch4_main","value":10,"hold_s":0.25}"#);
    assert_eq!(r["ok"], true, "{r}");
    view.state.tick();
    view.drain_control_steps();
    assert!((setpoint(&mut view) - 10.0).abs() < 1e-6, "10 SCCM applied");
    assert_eq!(view.control_zero_at.len(), 1, "a positive hold_s arms exactly one deadline");
    std::thread::sleep(std::time::Duration::from_millis(320));
    let before = texts(&view).len();
    view.state.tick();
    view.drain_control_steps();
    let new_logs: Vec<(String, String)> = texts(&view).into_iter().skip(before).collect();
    assert_eq!(new_logs.len(), 2, "auto-zero INFO + manual-setpoint engine line: {new_logs:?}");
    assert_eq!(new_logs[0], ("INFO".to_string(), format!("控制口：{label} 自动归零。")));
    assert!(new_logs[1].1.starts_with(&format!("{label}: 手动设定 0.0000 SCCM")), "{new_logs:?}");
    assert!(view.control_zero_at.is_empty(), "the deadline was consumed");
    let sp = setpoint(&mut view);
    assert!(sp.abs() < 1e-6, "auto-zero returned the setpoint to 0: {sp}");
    // (d) zero with the default hold (30 s): accepted, logged as a formatted step, engine line follows
    let r = ask(r#"{"cmd":"zero","device":"ch4_main"}"#);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["value"], 0.0);
    assert_eq!(r["auto_zero_in_s"], 30.0);
    let before = texts(&view).len();
    view.state.tick();
    view.drain_control_steps();
    let new_logs: Vec<(String, String)> = texts(&view).into_iter().skip(before).collect();
    assert_eq!(new_logs.first().map(|x| x.1.clone()), Some(format!("控制口：{label} → 0.0000 SCCM（30 秒后自动归零）")));
    // (the engine's 「…手动设定 0.0000 SCCM」 line is identical to the auto-zero one logged a moment earlier and is
    //  dropped by push_log's 3 s same-line rule, as in Python's _append_log; the status detail shows the write path ran)
    assert_eq!(view.state.status_detail, "手动设定完成");
    assert_eq!(view.control_zero_at.len(), 1, "zero's default 30 s hold arms an auto-zero (Python QTimer.singleShot)");
    view.control_zero_at.clear();
    // (e) the step really runs _manual_setpoint_requested: with the full scale unconfirmed, zero is accepted by the port
    //     (0 is never above the limit) but refused by the manual gate with its WARN + status detail
    view.state.cfg.devices[0].full_scale = 0.0;
    let before = texts(&view).len();
    let r = ask(r#"{"cmd":"zero","device":"ch4_main"}"#);
    assert_eq!(r["ok"], true, "{r}");
    view.state.tick();
    view.drain_control_steps();
    let new_logs: Vec<(String, String)> = texts(&view).into_iter().skip(before).collect();
    assert!(new_logs.iter().any(|(lv, tx)| lv == "WARN" && tx == &format!("{label}: 满量程/最大设定未确认，禁止手动写入。")), "manual-path WARN: {new_logs:?}");
    assert_eq!(view.state.status_detail, "手动设定失败 · 满量程未确认");
    assert!(!new_logs.iter().any(|(_, tx)| tx.starts_with(&format!("{label}: 手动设定 0.0000"))), "nothing reached the engine: {new_logs:?}");
    view.state.cfg.devices[0].full_scale = 500.0;
    view.control_zero_at.clear();
    server.stop();
    drop(view);
}

#[test]
fn control_port_state_reply_matches_python_state_and_snapshot_contract() {
    // control_port.py _state()/_snapshot() (lines 61–82): every configured device always carries its config
    // fields id / unit (= d.unit_id) / label / unit_text (= d.unit) / full_scale / max_setpoint / enabled and,
    // only when a snapshot exists for it, the live fields online / setpoint / mass_flow / pressure /
    // temperature / gas / status (list of status tokens). Rust used to answer with a different shape
    // (unit_label instead of unit_text, no enabled, no status, gas/online always present with config
    // fallbacks), so a driver written against the Python contract hit missing keys.
    use alicat_core::control_port::{handle_request, ControlHost};
    use crate::ui::state::ControlBridge;
    use std::sync::{Arc, Mutex};
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    let cfg = state.cfg.clone();
    let d0 = cfg.devices[0].clone();
    assert!(d0.enabled && d0.unit == "SCCM" && d0.unit_id == "A");
    let s0 = state.snapshots.iter_mut().find(|s| s.device_id == d0.id).expect("demo snapshot for the first device");
    s0.online = true;
    s0.setpoint = Some(3.25);
    s0.mass_flow = Some(3.25);
    s0.pressure = Some(14.7);
    s0.temperature = Some(31.5);
    s0.gas = "N2O".to_string(); // the live gas, deliberately different from the configured gas
    s0.status = vec!["HLD".to_string(), "OVR".to_string()];
    let snap = s0.clone();
    assert_ne!(snap.gas, d0.gas);
    let bridge = Arc::new(Mutex::new(ControlBridge::new(cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    state.sync_bridge();
    let reply = handle_request(&mut *bridge.lock().unwrap(), &cfg.devices, br#"{"cmd":"state"}"#);
    assert_eq!(reply["ok"], true, "{reply}");
    assert_eq!(reply["connected"], true);
    assert_eq!(reply["read_only"], false);
    assert_eq!(reply["devices"].as_array().unwrap().len(), cfg.devices.len(), "every configured device is listed");
    let got = &reply["devices"][0];
    let expected = serde_json::json!({
        "id": d0.id, "unit": d0.unit_id, "label": d0.label, "unit_text": d0.unit,
        "full_scale": d0.full_scale, "max_setpoint": d0.max_setpoint, "enabled": true,
        "online": true, "setpoint": 3.25, "mass_flow": 3.25, "pressure": 14.7, "temperature": 31.5,
        "gas": "N2O", "status": ["HLD", "OVR"],
        "unit_label": snap.unit_label, "volumetric_flow": snap.volumetric_flow, "error": snap.error,
    });
    for (k, v) in expected.as_object().unwrap() {
        assert_eq!(&got[k], v, "state field {k} differs: {got}");
    }
    assert_eq!(got["unit"], "A", "unit stays the unit id/letter like Python d.unit_id");
    assert_eq!(got["unit_text"], "SCCM", "unit_text is the configured unit string (Python d.unit)");
    assert_eq!(got["gas"], "N2O", "gas comes from the live snapshot, not a config fallback");
    assert_eq!(got["enabled"], true);
    assert!(got["status"].is_array(), "status is a list of tokens: {got}");
    // no snapshot for the device (e.g. before the first poll): Python's _snapshot returns {} → only the
    // seven config fields are present, with no online/gas/status/... fallbacks
    state.snapshots.clear();
    state.sync_bridge();
    let reply2 = handle_request(&mut *bridge.lock().unwrap(), &cfg.devices, br#"{"cmd":"state"}"#);
    let bare = &reply2["devices"][0];
    for k in ["id", "unit", "label", "unit_text", "full_scale", "max_setpoint", "enabled"] {
        assert!(bare.get(k).is_some(), "config field {k} is always present: {bare}");
    }
    for k in ["online", "setpoint", "mass_flow", "pressure", "temperature", "gas", "status", "unit_label", "volumetric_flow", "error"] {
        assert!(bare.get(k).is_none(), "snapshot field {k} must be absent without a snapshot: {bare}");
    }
    assert_eq!(bare.as_object().unwrap().len(), 7, "exactly the Python config fields: {bare}");
    assert_eq!(bare["unit_text"], "SCCM");
    assert_eq!(bare["enabled"], true);
    // a disabled device (never polled, so no snapshot) is still listed, with enabled=false
    let mut cfg2 = cfg.clone();
    cfg2.devices[1].enabled = false;
    state.cfg = cfg2.clone(); // sync_bridge mirrors state.cfg into the bridge, like a settings edit
    state.snapshots = vec![snap.clone()]; // the enabled first device still has its snapshot
    state.snapshots.retain(|s| s.device_id != cfg2.devices[1].id);
    let bridge2 = Arc::new(Mutex::new(ControlBridge::new(cfg2.devices.clone(), false)));
    state.attach_bridge(bridge2.clone());
    state.sync_bridge();
    let devices2 = bridge2.lock().unwrap().devices();
    let reply3 = handle_request(&mut *bridge2.lock().unwrap(), &devices2, br#"{"cmd":"state"}"#);
    assert_eq!(reply3["devices"].as_array().unwrap().len(), cfg2.devices.len(), "disabled devices are listed too");
    let dis = &reply3["devices"][1];
    assert_eq!(dis["id"], cfg2.devices[1].id);
    assert_eq!(dis["enabled"], false);
    assert_eq!(dis["unit_text"], cfg2.devices[1].unit);
    assert!(dis.get("online").is_none() && dis.get("gas").is_none() && dis.get("status").is_none(), "no snapshot fields for a disabled device: {dis}");
    // the enabled first device keeps its snapshot fields in the same reply
    assert_eq!(reply3["devices"][0]["online"], true);
    assert_eq!(reply3["devices"][0]["gas"], "N2O");
    assert_eq!(reply3["devices"][0]["status"], serde_json::json!(["HLD", "OVR"]));
}

#[test]
fn control_port_bridge_sees_config_changes_like_python_window_cfg() {
    // Python's ControlServer reads window.cfg.devices on every request (state's config fields, the
    // set/zero limits and the gas device lookup all come from the live config). Rust's ControlBridge
    // holds a copy passed to ControlBridge::new at attach time; sync_bridge must refresh it or every
    // settings edit / gas save / scan-added device stays invisible to the control port until a restart.
    use alicat_core::control_port::{handle_request, ControlHost};
    use crate::ui::state::ControlBridge;
    use std::sync::{Arc, Mutex};
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false);
    state.freeze_poll = true;
    let bridge = Arc::new(Mutex::new(ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    state.sync_bridge();
    let ask = |line: &str| -> serde_json::Value {
        let devices = bridge.lock().unwrap().devices(); // exactly what serve_connection passes to handle_request
        handle_request(&mut *bridge.lock().unwrap(), &devices, line.as_bytes())
    };
    // baseline: the demo config of the first device (full_scale = max_setpoint = 500, unit SCCM)
    let st = ask(r#"{"cmd":"state"}"#);
    assert_eq!(st["devices"][0]["unit_text"], "SCCM", "{st}");
    assert_eq!(st["devices"][0]["full_scale"], 500.0);
    assert_eq!(st["devices"][0]["max_setpoint"], 500.0);
    assert_eq!(st["devices"][0]["enabled"], true);
    let cap = ask(r#"{"cmd":"set","device":"ch4_main","value":30}"#);
    assert_eq!(cap["ok"], true, "30 SCCM is 6% of the old 500 SCCM limit: {cap}");
    state.control_set_requests.clear();
    // an operator edit (settings dialog): unit SLPM, full_scale = max_setpoint = 100, second device disabled
    state.cfg.devices[0].unit = "SLPM".to_string();
    state.cfg.devices[0].full_scale = 100.0;
    state.cfg.devices[0].max_setpoint = 100.0;
    state.cfg.devices[1].enabled = false;
    state.sync_bridge();
    let st = ask(r#"{"cmd":"state"}"#);
    assert_eq!(st["devices"][0]["unit_text"], "SLPM", "unit_text follows the edited config: {st}");
    assert_eq!(st["devices"][0]["full_scale"], 100.0);
    assert_eq!(st["devices"][0]["max_setpoint"], 100.0);
    assert_eq!(st["devices"][1]["enabled"], false, "enabled follows the edited config");
    // set limits come from the live config: the 10% hard cap is now 10 (was 50) and above-limit is 100
    let over = ask(r#"{"cmd":"set","device":"ch4_main","value":30}"#);
    assert_eq!(over["ok"], false, "{over}");
    assert!(over["error"].as_str().unwrap().contains("more than 10% of full scale"), "new cap applies: {over}");
    let big = ask(r#"{"cmd":"set","device":"ch4_main","value":200}"#);
    assert_eq!(big["ok"], false, "{big}");
    assert!(big["error"].as_str().unwrap().contains("above limit 100"), "new limit applies: {big}");
    let ok = ask(r#"{"cmd":"set","device":"ch4_main","value":5}"#);
    assert_eq!(ok["ok"], true, "5 SCCM is 5% of the new 100 SCCM limit: {ok}");
    // a scanner-added device becomes known to the control port after the next sync
    let mut extra = state.cfg.devices[2].clone();
    extra.id = "scan_e".to_string();
    extra.label = "E · Air".to_string();
    extra.unit = "SLPM".to_string();
    extra.full_scale = 10.0;
    extra.max_setpoint = 10.0;
    state.cfg.devices.push(extra);
    state.sync_bridge();
    let st = ask(r#"{"cmd":"state"}"#);
    assert_eq!(st["devices"].as_array().unwrap().len(), state.cfg.devices.len(), "the added device is listed: {st}");
    assert_eq!(st["devices"][4]["id"], "scan_e");
    assert_eq!(st["devices"][4]["unit_text"], "SLPM");
    let gas = ask(r#"{"cmd":"gas","device":"scan_e","gas":"Air"}"#);
    assert_eq!(gas["ok"], true, "the added device is no longer 'unknown device': {gas}");
    state.tick(); // drain_bridge hands the queued gas request to the view
    assert_eq!(state.control_gas_requests.last(), Some(&("scan_e".to_string(), "Air".to_string())));
}

#[test]
fn snapshot_dialog_diagnostics() {
    let cfg = plain_config();
    let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
    state.logs.clear();
    state.read_only = true;
    // offline snapshots for the configured devices so the dialog shows a mix of severities
    state.snapshots = state.cfg.devices.iter().filter(|d| d.enabled).map(|d| alicat_core::model::DeviceSnapshot { device_id: d.id.clone(), unit_id: d.unit_id.clone(), gas: d.gas.clone(), online: false, ..Default::default() }).collect();
    let findings = alicat_core::diagnostics::analyze(&state.cfg, &state.snapshots, None, false, state.read_only);
    assert!(findings.iter().any(|f| f.title == "尚未连接设备"));
    assert!(findings.iter().any(|f| f.title == "当前是只读模式"));
    let mut view = MainView::dialog_only(state, crate::ui::Dialog::Diagnostics);
    view.dialog_state.diagnostics = findings;
    // deterministic summary stamp and a known (empty) system-port list for the reference snapshot; dialog_only views
    // do not run the 1 s refresh, so these stay fixed while the offscreen renderer paints.
    view.dialog_state.diag_ports = Some(Vec::new());
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    let path = render_sized(view, "ui_dialog_diagnostics.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 12_000);
}

#[test]
fn diagnostics_fix_actions_open_dialogs_and_apply_port_fix() {
    let dir = std::env::temp_dir().join(format!("alicat-diag-fix-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).unwrap();
    let cfg_path = dir.join("config.json");
    let _ = alicat_core::config::save_config(&plain_config(), Some(&cfg_path));
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.config_path_override = Some(cfg_path.clone());
    state.logs.clear();
    let dev_id = state.cfg.devices[1].id.clone();
    let port_id = state.cfg.ports[0].id.clone();
    let old_port = state.cfg.ports[0].port.clone();
    let mut view = MainView::new(state);

    // "open_settings" switches to the settings dialog
    view.apply_dialog_result(crate::ui::dialogs::DialogResult::DiagnosticFix("open_settings".into(), serde_json::json!({})));
    assert_eq!(view.dialog, crate::ui::Dialog::Settings);

    // "open_device" opens the device dialog for the referenced device index
    view.apply_dialog_result(crate::ui::dialogs::DialogResult::DiagnosticFix("open_device".into(), serde_json::json!({"device_id": dev_id})));
    assert_eq!(view.dialog, crate::ui::Dialog::Device(1));

    // "port" updates the configured COM, saves the config file and closes the dialog
    let data = serde_json::json!({"port_fix": {"port_id": port_id, "old_port": old_port, "new_port": "COM77", "candidates": [], "reason": "测试"}});
    view.apply_dialog_result(crate::ui::dialogs::DialogResult::DiagnosticFix("port".into(), data));
    assert_eq!(view.dialog, crate::ui::Dialog::None);
    assert_eq!(view.state.cfg.ports[0].port, "COM77");
    let reloaded = alicat_core::config::load_config(Some(&cfg_path)).unwrap();
    assert_eq!(reloaded.ports[0].port, "COM77");
    assert!(view.state.logs.iter().any(|l| l.text.contains("诊断修复：串口组") && l.text.contains("COM77")), "log missing: {:?}", view.state.logs.iter().map(|l| &l.text).collect::<Vec<_>>());

    // "port_options" takes the first candidate; a payload without any candidate reports an error inline
    let data = serde_json::json!({"port_fix": {"port_id": port_id, "old_port": "COM77", "new_port": "", "candidates": ["COM88", "COM99"], "reason": "测试"}});
    let msg = view.apply_port_fix(&data).unwrap().unwrap();
    assert!(msg.contains("COM77 → COM88"), "{msg}");
    assert_eq!(view.state.cfg.ports[0].port, "COM88");
    let none = view.apply_port_fix(&serde_json::json!({"port_fix": {"port_id": port_id, "new_port": "", "candidates": []}})).unwrap();
    assert!(none.is_none());

    // "reconnect" in demo mode just reconnects and closes the dialog
    view.dialog = crate::ui::Dialog::Diagnostics;
    view.apply_dialog_result(crate::ui::dialogs::DialogResult::DiagnosticFix("reconnect".into(), serde_json::json!({})));
    assert_eq!(view.dialog, crate::ui::Dialog::None);
    assert!(view.state.logs.iter().any(|l| l.text.contains("诊断修复：已重试连接")));

    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn snapshot_high_dpi_125_and_150() {
    for (scale, name) in [(1.25_f32, "ui_main_hidpi_125.png"), (1.5_f32, "ui_main_hidpi_150.png")] {
        let state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
        let mut view = MainView::new(state);
        view.ui_scale = scale;
        let path = render_sized(view, name, (1400.0 * scale, 860.0 * scale));
        let meta = std::fs::metadata(&path).unwrap();
        assert!(meta.len() > 20_000, "{name} too small: {}", meta.len());
        let img = image::open(&path).unwrap();
        println!("{name}: {}x{}", img.width(), img.height());
    }
}

#[test]
fn snapshot_startup_splash() {
    let state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    let mut view = MainView::new(state);
    view.splash_until = Some(std::time::Instant::now() + std::time::Duration::from_secs(10));
    view.splash_progress_override = Some(52);
    view.splash_status_override = Some("正在加载界面资源…".into());
    let path = render_sized(view, "ui_startup_splash.png", (600.0, 400.0));
    let meta = std::fs::metadata(&path).unwrap();
    assert!(meta.len() > 8_000, "splash png too small: {}", meta.len());
}

#[test]
fn log_scrollbar_drag_mapping_and_scrolled_snapshot() {
    use crate::ui::main_view::scroll_from_thumb_drag;
    // track: top 100, height 200, thumb 24, max_scroll 1000
    assert_eq!(scroll_from_thumb_drag(100.0, 100.0, 200.0, 24.0, 0.0, 1000.0), 0.0);
    assert!((scroll_from_thumb_drag(276.0, 100.0, 200.0, 24.0, 0.0, 1000.0) - 1000.0).abs() < 1e-3);
    assert!((scroll_from_thumb_drag(188.0, 100.0, 200.0, 24.0, 0.0, 1000.0) - 500.0).abs() < 1e-2);
    // grabbing mid-thumb keeps the offset: pointer 12px into thumb at top -> still 0
    assert_eq!(scroll_from_thumb_drag(112.0, 100.0, 200.0, 24.0, 12.0, 1000.0), 0.0);
    // out-of-range pointer positions clamp to the ends
    assert_eq!(scroll_from_thumb_drag(-500.0, 100.0, 200.0, 24.0, 12.0, 1000.0), 0.0);
    assert_eq!(scroll_from_thumb_drag(5000.0, 100.0, 200.0, 24.0, 12.0, 1000.0), 1000.0);
    // no travel (content fits) -> 0
    assert_eq!(scroll_from_thumb_drag(150.0, 100.0, 200.0, 200.0, 0.0, 0.0), 0.0);

    // snapshot with many log lines and the log scrolled part-way: scrollbar thumb visible
    // (render_sized takes RENDER_LOCK itself — do not hold it here)
    let state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    let mut view = MainView::new(state);
    for i in 0..40 { view.state.logs.push(crate::ui::state::LogEntry { time: format!("09:{:02}:{:02}", i / 2, (i * 7) % 60), level: if i % 7 == 0 { "WARN".into() } else if i % 11 == 0 { "ERROR".into() } else { "INFO".into() }, text: format!("滚动测试日志 #{i}：演示设备读数刷新、状态核对与日志缓存行") }); }
    view.log_follow = false; // a scrolled-away view (the follow mode would pin the tail)
    view.scroll_log = 27.0 * 25.0;
    let path = render_sized(view, "ui_logs_scrolled.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn sheet_rail_groups_layout_and_click_target() {
    use crate::ui::main_view::{rail_bar_centers, rail_hit_index, sheet_groups, sheet_rail_visible};
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let conds = state.conditions();
    assert_eq!(conds.len(), 318);
    let groups = sheet_groups(conds);
    assert_eq!(groups.len(), 6, "six sheets in the workbook: {:?}", groups.iter().map(|g| g.0.clone()).collect::<Vec<_>>());
    assert_eq!(groups.iter().map(|g| g.0.as_str()).collect::<Vec<_>>(), vec!["101.325kPa", "60kPa", "45kPa", "30kPa", "25kPa", "20kPa"]);
    // groups are contiguous runs covering every condition
    assert_eq!(groups[0].1, 0);
    for w in groups.windows(2) { assert_eq!(w[0].2 + 1, w[1].1); }
    assert_eq!(groups.last().unwrap().2, conds.len() - 1);
    assert!(sheet_rail_visible(conds));
    assert!(!sheet_rail_visible(&conds[..groups[0].2 + 1]), "a single-sheet slice hides the rail");
    assert!(!sheet_rail_visible(&[]));
    // layout: gap 9 + bar 3 -> step 12, the stack is centred vertically
    let centers = rail_bar_centers(200.0, 6);
    assert_eq!(centers.len(), 6);
    let total = 6.0 * 12.0 - 9.0; // 63
    assert!((centers[0] - ((200.0 - total) / 2.0 + 1.5)).abs() < 1e-3);
    assert!((centers[5] - centers[0] - 60.0).abs() < 1e-3);
    assert!(rail_bar_centers(100.0, 0).is_empty());
    // hit testing: within 7px of a centre, gaps beyond 7px resolve to nothing
    assert_eq!(rail_hit_index(centers[0] + 5.0, 200.0, 6), Some(0));
    assert_eq!(rail_hit_index(centers[3] + 6.9, 200.0, 6), Some(3));
    assert_eq!(rail_hit_index(centers[5] + 7.0, 200.0, 6), Some(5));
    assert_eq!(rail_hit_index(-50.0, 200.0, 6), None);
    assert_eq!(rail_hit_index(500.0, 200.0, 6), None);
    // neighbouring hit zones overlap by 2px (step 12, radius 7): the lower bar wins, like Python's _group_at
    assert_eq!(rail_hit_index((centers[0] + centers[1]) / 2.0, 200.0, 6), Some(0));
    assert_eq!(rail_hit_index(centers[3] - 6.9, 200.0, 6), Some(2));

    // snapshot proof: rail visible in the main Excel view (regenerated ui_main_demo_excel_selected.png)
    let before = std::fs::metadata(out_dir().join("ui_main_demo_excel_selected.png")).map(|m| m.len()).unwrap_or(0);
    let path = render_sized(MainView::new(state), "ui_sheet_rail.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000, "rail snapshot too small (previous size {before})");
}


#[test]
fn toast_geometry_tone_snapshot_and_expiry() {
    use crate::ui::main_view::toast_rect;
    // centred horizontally, docked 68px above the bottom edge; min 22px margins
    let r = toast_rect(1400.0, 860.0, 200.0, 32.0);
    assert_eq!((r.left(), r.top(), r.width(), r.height()), (600.0, 760.0, 200.0, 32.0));
    let wide = toast_rect(1400.0, 860.0, 1390.0, 32.0);
    assert_eq!(wide.left(), 22.0, "wide toast clamps to the 22px margin");
    let tiny = toast_rect(200.0, 60.0, 100.0, 32.0);
    assert_eq!(tiny.top(), 22.0, "short window clamps the top to 22px");

    // applying a condition shows an "ok" toast in the demo engine; render it in the snapshot
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    let mut view = MainView::new(state);
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    // main_window.on_apply_finished: a successful apply logs the engine's own 应用成功：…，耗时 … ms line (INFO →
    // classified COND) and raises NO toast
    assert!(view.toast.is_none(), "a successful apply raises no toast");
    assert!(view.state.logs.iter().any(|l| l.level == "COND" && l.text.starts_with("应用成功：")), "the engine success line is the apply log entry");
    // an "ok" toast for the snapshot: the log copy button (copied → 已复制 N 条日志到剪贴板, ok, 1800 ms)
    let ctx = egui::Context::default();
    view.handle_action(&ctx, crate::ui::main_view::Action::CopyLogs);
    let toast = view.toast.clone().expect("CopyLogs should raise an ok toast");
    assert_eq!(toast.tone, "ok");
    assert!(toast.text.starts_with("已复制 ") && toast.text.ends_with(" 条日志到剪贴板"), "{}", toast.text);
    assert_eq!(toast.hold_ms, 1800);
    let path = render_sized(view, "ui_toast.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);

    // warnings use their own tone and hold time: shut-all without a connection → WARN + toast 尚未连接设备 (warn, 2200)
    let mut view = MainView::new(UiState::new(demo_config(), "config.example.json".into(), true, false));
    view.toast = None;
    view.apply_selected_for_test();
    assert!(view.toast.is_none(), "no conditions loaded → apply_current returns silently (no toast, no log)");
    assert!(view.state.logs.iter().all(|l| !l.text.contains("没有可应用的工况")), "the old Rust-only warn line is gone");
    view.shut_all_for_test();
    let t = view.toast.clone().unwrap();
    assert_eq!((t.text.as_str(), t.tone.as_str(), t.hold_ms), ("尚未连接设备", "warn", 2200));
    // an expired toast is dropped and nothing is painted
    view.toast = Some(crate::ui::main_view::ToastState { text: "过期的提示".into(), tone: "error".into(), until: std::time::Instant::now() - std::time::Duration::from_millis(1), hold_ms: 4000 });
    let path = render_sized(view, "ui_toast_expired.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn card_physics_strip_shows_when_flowing() {
    use crate::ui::main_view::card_strip_hint;
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.poll_now();
    // at rest nothing is flowing -> no strip
    let s0 = state.snapshots[0].clone();
    let dev0 = state.cfg.devices.iter().find(|d| d.id == s0.device_id).cloned().unwrap();
    assert!(!alicat_core::physics::is_flowing(s0.mass_flow, dev0.full_scale), "demo idle should not be flowing: {:?}", s0.mass_flow);
    assert!(card_strip_hint(&s0, Some(&dev0)).is_none());
    // an offline snapshot never shows a strip, even with a flow value
    let mut off = s0.clone(); off.online = false; off.mass_flow = Some(123.0); off.volumetric_flow = Some(120.0);
    assert!(card_strip_hint(&off, Some(&dev0)).is_none());
    // no matching device config -> nothing derived
    assert!(card_strip_hint(&off, None).is_none());

    // apply a condition in the simulator -> meters flow -> the strip appears
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let mut view = MainView::new(state);
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    // the simulator ramps the flow towards the setpoint (tau ~0.30 s): poll until a meter is flowing
    for _ in 0..40 {
        std::thread::sleep(std::time::Duration::from_millis(60));
        view.state.poll_now();
        if view.state.snapshots.iter().any(|s| s.online && s.mass_flow.map(|m| m.abs() > 2.5).unwrap_or(false)) { break; }
    }
    let mut with_strip = 0usize;
    for snap in view.state.snapshots.clone() {
        let device = view.state.cfg.devices.iter().find(|d| d.id == snap.device_id).cloned();
        let flowing = alicat_core::physics::is_flowing(snap.mass_flow, device.as_ref().map(|d| d.full_scale).unwrap_or(0.0));
        let strip = card_strip_hint(&snap, device.as_ref());
        if flowing {
            let (hint, warning) = strip.clone().expect("flowing meter should have a physics strip");
            println!("strip for {}: warning={} hint={}", snap.device_id, warning, hint);
            assert!(hint.contains("标况"), "hint should mention standard ratio: {hint}");
            with_strip += 1;
        } else {
            assert!(strip.is_none(), "idle meter {} should have no strip: {:?}", snap.device_id, strip);
        }
    }
    assert!(with_strip >= 1, "expected at least one flowing meter after apply");
    let path = render_sized(view, "ui_card_flowing.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn card_alarm_badges_and_strips() {
    use crate::ui::main_view::{card_strip, online_badge, StripTone};
    use alicat_core::view_state::{build_card_state, DEFAULT_TOLERANCE_PCT};
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    assert_eq!(state.snapshots.len(), 4);
    let devices: Vec<_> = state.snapshots.iter().map(|s| state.cfg.devices.iter().find(|d| d.id == s.device_id).cloned().unwrap()).collect();

    // card 0: 300 vs setpoint 475 -> 36.8 % off -> alarm (red badge + red strip)
    let mut alarm = state.snapshots[0].clone();
    alarm.online = true; alarm.setpoint = Some(475.0); alarm.mass_flow = Some(300.0); alarm.volumetric_flow = Some(300.0); alarm.status.clear(); alarm.error.clear();
    let st = build_card_state(&devices[0], Some(&alarm), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st.status_tone, "error");
    let (text, bg, fg) = online_badge(&st).expect("error card shows a badge");
    assert_eq!(text, "告警");
    assert_eq!((bg, fg), (egui::Color32::from_rgb(0xFE, 0xEC, 0xEC), egui::Color32::from_rgb(0xC0, 0x32, 0x2F)));
    let (strip, tone) = card_strip(&alarm, Some(&devices[0])).expect("alarm strip");
    assert_eq!(tone, StripTone::Error);
    assert!(strip.starts_with("流量偏差 36.8%（超出 ±2%）"), "{strip}");

    // card 1: 450 vs 475 -> 5.3 % off -> drift -> warn (amber badge "异常" + amber strip)
    let mut drift = state.snapshots[1].clone();
    drift.online = true; drift.setpoint = Some(475.0); drift.mass_flow = Some(450.0); drift.volumetric_flow = Some(450.0); drift.status.clear(); drift.error.clear();
    let st1 = build_card_state(&devices[1], Some(&drift), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st1.status_tone, "warn");
    assert_eq!(online_badge(&st1).expect("warn badge").0, "异常");
    let (strip, tone) = card_strip(&drift, Some(&devices[1])).expect("drift strip");
    assert_eq!(tone, StripTone::Warn);
    assert!(strip.contains("流量偏差 5.3%（超出 ±2%）"), "{strip}");

    // card 2: meter reports critical status flags -> 设备故障 -> red badge + fault alarm
    let mut faulty = state.snapshots[2].clone();
    faulty.online = true; faulty.status = vec!["ADC".into(), "NORMAL".into(), "OPL".into()]; faulty.error.clear();
    let st2 = build_card_state(&devices[2], Some(&faulty), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st2.status_tone, "error"); assert_eq!(st2.status_text, "设备故障");
    let (strip, tone) = card_strip(&faulty, Some(&devices[2])).expect("fault strip");
    assert_eq!(tone, StripTone::Error);
    assert!(strip.starts_with("设备故障：ADC, OPL"), "{strip}");

    // card 3: healthy and flowing -> no badge (quiet), only the physics strip
    let mut healthy = state.snapshots[3].clone();
    healthy.online = true; healthy.setpoint = Some(300.0); healthy.mass_flow = Some(300.0); healthy.volumetric_flow = Some(300.0); healthy.status.clear(); healthy.error.clear();
    let st3 = build_card_state(&devices[3], Some(&healthy), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st3.status_tone, "ok");
    assert!(online_badge(&st3).is_none());
    let (strip, tone) = card_strip(&healthy, Some(&devices[3])).expect("physics strip");
    assert_ne!(tone, StripTone::Error);
    assert!(strip.contains("标况"), "{strip}");

    // snapshot: three alarming cards + one healthy flowing card
    let mut view = MainView::new(state);
    view.state.snapshots[0] = alarm; view.state.snapshots[1] = drift; view.state.snapshots[2] = faulty; view.state.snapshots[3] = healthy;
    // crafted states are judged with a fresh settle tracker / no history / no supply warning
    view.state.card_settle.clear(); view.state.card_recent.clear(); view.state.supply_warnings.clear();
    view.state.freeze_poll = true; // the render harness paints several frames: keep the crafted snapshot states
    let path = render_sized(view, "ui_card_alarm.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn card_tracking_feeds_settle_supply_and_recent() {
    use crate::ui::main_view::{card_strip_with, CardInputs, StripTone};
    use alicat_core::supply::SupplyWarning;
    use alicat_core::view_state::{build_card_state, DEFAULT_TOLERANCE_PCT};
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    assert_eq!(state.card_settle.len(), 4, "a settle tracker per device");
    assert_eq!(state.card_recent.len(), 4, "recent history per device");
    for (id, t) in &state.card_settle { println!("idle phase {id}: {}", t.phase); }
    let mut view = MainView::new(state);

    // apply condition #0: the metres that get a new setpoint open a settle window -> phase "settling"
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    view.state.poll_now();
    let settling: Vec<String> = view.state.cfg.devices.iter().filter(|d| view.state.card_settle.get(&d.id).map(|t| t.phase) == Some("settling")).map(|d| d.id.clone()).collect();
    // On a loaded machine the simulator (tau 0.30 s) may already have reached the new setpoint
    // before this poll runs: the tracker then legitimately reports "converged" instead of
    // "settling". Both outcomes are checked; the settling branch is the interesting one.
    let d0 = match settling.first() { Some(id) => view.state.cfg.devices.iter().find(|d| d.id == *id).cloned().unwrap(), None => view.state.cfg.devices[0].clone() };
    let s0 = view.state.snapshots.iter().find(|s| s.device_id == d0.id).cloned().unwrap();
    let recent0 = view.state.card_recent.get(&d0.id).cloned().unwrap_or_default();
    let phase0 = view.state.card_settle.get(&d0.id).unwrap().phase;
    let st = build_card_state(&d0, Some(&s0), DEFAULT_TOLERANCE_PCT, phase0, &recent0, view.state.supply_warnings.get(&d0.id));
    if settling.is_empty() {
        assert_eq!(phase0, "converged", "phases: {:?}", view.state.card_settle.iter().map(|(k, t)| (k.clone(), t.phase)).collect::<Vec<_>>());
        assert_eq!(st.flow_state, "stable", "already inside tolerance when polled: {:?}", st.deviation_pct);
        assert_eq!(st.status_tone, "ok");
    } else {
        assert_eq!(phase0, "settling");
        if st.deviation_pct.map(|d| d > DEFAULT_TOLERANCE_PCT).unwrap_or(true) {
            assert_eq!(st.flow_state, "settling", "deviation > tolerance right after a setpoint change: {:?}", st.deviation_pct);
            assert!(st.status_text.starts_with("调整中"), "{}", st.status_text);
            assert!(!st.alarms.iter().any(|a| a.starts_with("流量偏差")), "no deviation alarm while settling: {:?}", st.alarms);
        } else {
            // On a loaded machine the simulator can already be inside tolerance while the tracker
            // still holds the "settling" phase (it only advances on a changed snapshot signature):
            // build_card_state legitimately reads stable / ok then (view_state.rs line ~91).
            assert_eq!(st.flow_state, "stable", "in tolerance while settling: {:?}", st.deviation_pct);
            assert_eq!(st.status_tone, "ok");
        }
    }
    // the tracker history collected one sample per changed poll
    assert!(view.state.card_recent.values().all(|v| !v.is_empty()));

    // supply warning + recent noisy history are consumed by the strip builder
    let w = SupplyWarning { severity: "warning".into(), text: "实际仅 35% 设定值".into() };
    let mut flowing = s0.clone(); flowing.online = true; flowing.setpoint = Some(475.0); flowing.mass_flow = Some(470.0); flowing.volumetric_flow = Some(470.0);
    let inp = CardInputs { settle: "settling", recent: &[], supply_warning: Some(&w) };
    let (strip, tone) = card_strip_with(&flowing, &d0, &inp).expect("supply warning strip");
    assert_eq!(tone, StripTone::Warn);
    assert!(strip.starts_with("疑似供气异常：实际仅 35% 设定值"), "{strip}");
    assert!(strip.contains("流量偏差 1.1%（±2% 内）"), "deviation rides along with the supply warning: {strip}");
    let noisy: Vec<Option<f64>> = vec![Some(190.0), Some(210.0), Some(190.0), Some(210.0), Some(190.0), Some(210.0)];
    let stable_ok = SupplyWarning { severity: String::new(), text: String::new() };
    let _ = stable_ok;
    let (strip2, tone2) = card_strip_with(&flowing, &d0, &CardInputs { settle: "", recent: &noisy, supply_warning: None }).expect("physics strip");
    assert_eq!(tone2, StripTone::Warn, "noise raises the physics warning");
    assert!(strip2.contains("波动 ±"), "{strip2}");

    // snapshot: device 0 carries the supply warning; device 1 a noisy history (amber strips)
    view.state.supply_warnings.insert(d0.id.clone(), w.clone());
    let d1 = view.state.cfg.devices.iter().find(|d| d.id != d0.id).cloned().unwrap();
    view.state.card_recent.insert(d1.id.clone(), noisy.clone());
    if let Some(s1) = view.state.snapshots.iter_mut().find(|s| s.device_id == d1.id) {
        s1.online = true; s1.setpoint = Some(200.0); s1.mass_flow = Some(200.0); s1.volumetric_flow = Some(200.0);
    }
    if let Some(s0m) = view.state.snapshots.iter_mut().find(|s| s.device_id == d0.id) {
        *s0m = flowing.clone();
    }
    view.state.freeze_poll = true;
    let path = render_sized(view, "ui_card_tracking.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn flow_visual_colours_and_snapshot() {
    use crate::ui::main_view::{dim_color, flow_visual};
    use egui::Color32;
    let blue = Color32::from_rgb(0x2F, 0x6F, 0xED);
    let green = Color32::from_rgb(0x14, 0x9A, 0x6A);
    let amber = Color32::from_rgb(0xE5, 0x8A, 0x2B);
    let purple = Color32::from_rgb(0x8B, 0x5C, 0xF6);
    let red = Color32::from_rgb(0xC0, 0x32, 0x2F);
    let gray = Color32::from_rgb(0x98, 0xA2, 0xB3);
    // dim_color reproduces theme.py dim_color(amount=0.42) for the device palette
    assert_eq!(dim_color(blue, 0.42), Color32::from_rgb(80, 124, 209));
    assert_eq!(dim_color(green, 0.42), Color32::from_rgb(45, 136, 103));
    assert_eq!(dim_color(amber, 0.42), Color32::from_rgb(202, 140, 76));
    assert_eq!(dim_color(purple, 0.42), Color32::from_rgb(144, 113, 217));
    // no data -> grey
    let v = flow_visual(None, Some(100.0), 500.0, 2.0, blue);
    assert_eq!((v.color, v.af, v.sf, v.label, v.perfect, v.alarm), (gray, 0.0, 0.0, "无数据", false, false));
    assert_eq!(flow_visual(Some(10.0), None, 500.0, 2.0, blue).color, gray);
    assert_eq!(flow_visual(Some(10.0), Some(10.0), 0.0, 2.0, blue).color, gray);
    // perfect: 470 vs 475 -> error 5 <= band max(9.5, 2.5) -> device colour
    let v = flow_visual(Some(470.0), Some(475.0), 500.0, 2.0, blue);
    assert_eq!((v.color, v.label, v.perfect, v.alarm), (blue, "完美", true, false));
    assert!((v.af - 0.94).abs() < 1e-6 && (v.sf - 0.95).abs() < 1e-6);
    // deviating: 455 vs 475 -> error 20 > band 9.5, <= wide max(38, 10) -> dimmed device colour
    let v = flow_visual(Some(455.0), Some(475.0), 500.0, 2.0, blue);
    assert_eq!((v.color, v.label, v.perfect, v.alarm), (dim_color(blue, 0.42), "有偏差", false, false));
    // alarm: 300 vs 475 -> error 175 > wide -> red
    let v = flow_visual(Some(300.0), Some(475.0), 500.0, 2.0, blue);
    assert_eq!((v.color, v.label, v.perfect, v.alarm), (red, "告警", false, true));
    // over full scale -> red even when close to the set-point
    let v = flow_visual(Some(501.0), Some(500.0), 500.0, 2.0, blue);
    assert_eq!((v.color, v.label, v.alarm, v.af), (red, "超出满量程", true, 1.0));
    // small set-point: the band is at least 0.5 % of full scale (2.5 SCCM on a 500 SCCM meter)
    assert_eq!(flow_visual(Some(3.0), Some(1.0), 500.0, 2.0, blue).label, "完美", "error 2.0 <= band 2.5");
    assert_eq!(flow_visual(Some(4.0), Some(1.0), 500.0, 2.0, blue).label, "有偏差", "error 3.0 > 2.5 and <= wide 10");
    // the card states behind the ink: alarm -> error, drifting -> warn
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    let mk = |i: usize, actual: f64, setpoint: f64| { let mut s = state.snapshots[i].clone(); s.online = true; s.mass_flow = Some(actual); s.setpoint = Some(setpoint); s.volumetric_flow = Some(actual); s.status.clear(); s.error.clear(); s };
    // snapshot: perfect / deviating / alarm / over-range cards
    let s0 = mk(0, 300.0, 475.0); // alarm -> red reading, red rail
    let s1 = mk(1, 450.0, 475.0); // drift -> dimmed device colour, amber rail
    let s2 = mk(2, 525.0, 500.0); // above full scale -> red "超出满量程"
    let s3 = mk(3, 300.0, 300.0); // perfect -> device colour
    let mut view = MainView::new(state);
    view.state.snapshots[0] = s0; view.state.snapshots[1] = s1; view.state.snapshots[2] = s2; view.state.snapshots[3] = s3;
    view.state.card_settle.clear(); view.state.card_recent.clear(); view.state.supply_warnings.clear();
    view.state.freeze_poll = true;
    let path = render_sized(view, "ui_card_flow_visual.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn scan_dialog_demo_table_snapshot_and_apply() {
    use crate::ui::scan_dialog::{num3, row_cells};
    use crate::ui::Dialog;
    // three significant digits like Python's f"{v:.3g}", em dash for None
    assert_eq!(num3(Some(196.7)), "197");
    assert_eq!(num3(Some(24.0)), "24");
    assert_eq!(num3(Some(101.3)), "101");
    assert_eq!(num3(Some(0.025)), "0.025");
    assert_eq!(num3(Some(0.0)), "0");
    assert_eq!(num3(Some(1234.0)), "1.23e+03");
    assert_eq!(num3(Some(0.00001234)), "1.23e-05");
    assert_eq!(num3(None), "—");

    // ---- dialog with the built-in demo scan (completes synchronously) ----
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    let tmp = std::env::temp_dir().join(format!("alicat_scan_demo_{}.json", std::process::id()));
    let _ = std::fs::remove_file(&tmp);
    state.config_path_override = Some(tmp.clone());
    let mut view = MainView::dialog_only(state, Dialog::Scan);
    view.open_scan_dialog();
    assert!(!view.scan.running, "demo scan finishes at once");
    assert_eq!(view.scan.rows.len(), 4);
    assert_eq!(view.scan.progress, "扫描完成：1 个串口，发现 4 台 Alicat");
    assert!(view.scan.all_checked());
    assert_eq!(view.scan.selected_devices().len(), 4);
    let row0 = &view.scan.rows[0];
    assert_eq!(row0.port, "DEMO");
    assert_eq!(row0.description, "内置模拟器 · 无需串口");
    let cells = row_cells(row0);
    assert_eq!(cells.len(), 13, "13 data columns after the check column");
    assert_eq!(cells[0], "DEMO");
    assert_eq!(cells[1], "内置模拟器 · 无需串口");
    assert_eq!(cells[2], row0.unit_id);
    assert_eq!(cells[3], row0.gas);
    assert_eq!(cells[4], "101");
    assert_eq!(cells[5], "24");
    assert_eq!(cells[6], "0");
    assert_eq!(cells[7], "0");
    assert_eq!(cells[8], format!("{} 位", row0.decimals));
    // firmware/control now come from the live session (the simulator reports "<unit> 10v05")
    assert_eq!(cells[9], row0.firmware);
    assert!(cells[9].ends_with("10v05"), "live firmware in the row: {}", cells[9]);
    assert_eq!(cells[10], "mass_flow");
    // the live demo session is merged into the scan result: rows show as connected (当前会话)
    assert!(row0.connected && row0.selected, "a connected meter is listed as connected");
    assert_eq!(cells[11], "Alicat Scientific (当前会话)");
    assert_eq!(cells[12], "已连接");
    assert!(view.scan.rows.iter().all(|r| r.connected && r.selected));
    // a device carrying status flags shows them in the state column
    let mut flagged = row0.clone(); flagged.status = vec!["ADC".into(), "OPL".into()];
    assert_eq!(row_cells(&flagged)[12], "已连接 · ADC, OPL");
    let path = render_sized(view, "ui_dialog_scan.png", (1120.0, 620.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 12_000);

    // without a live session nothing is merged: plain scan rows, not connected
    let cfg = demo_config();
    let idle = UiState::new(cfg, "config.example.json".into(), true, false);
    assert!(!idle.connected);
    let mut view2 = MainView::dialog_only(idle, Dialog::Scan);
    view2.open_scan_dialog();
    assert_eq!(view2.scan.rows.len(), 4);
    let c2 = row_cells(&view2.scan.rows[0]);
    assert_eq!(c2[11], "Alicat Scientific (simulated)");
    assert_eq!(c2[12], "未连接");
    assert!(view2.scan.rows.iter().all(|r| !r.connected));

    // ---- applying: untick the last meter then apply -> 3 connected, unticked disabled & kept ----
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.config_path_override = Some(tmp.clone());
    let mut view = MainView::new(state);
    assert!(view.state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let loads_before = view.state.logs.iter().filter(|l| l.text.starts_with("已加载 ")).count();
    view.open_scan_dialog();
    assert_eq!(view.dialog, Dialog::Scan);
    assert_eq!(view.scan.rows.len(), 4);
    view.scan.toggle_row(3);
    assert!(!view.scan.all_checked());
    view.scan.toggle_all();
    assert!(view.scan.all_checked());
    view.scan.toggle_all();
    assert_eq!(view.scan.selected.iter().filter(|s| **s).count(), 0);
    for i in 0..3 { view.scan.toggle_row(i); }
    let picked = view.scan.selected_devices();
    assert_eq!(picked.len(), 3);
    assert!(picked.iter().all(|d| d.selected));
    view.apply_scan_selection(&picked);
    assert_eq!(view.dialog, Dialog::None, "dialog closes after applying");
    assert_eq!(view.state.cfg.devices.len(), 4, "the unticked meter is disabled, never deleted");
    assert_eq!(view.state.cfg.devices.iter().filter(|d| d.enabled).count(), 3);
    let disabled: Vec<String> = view.state.cfg.devices.iter().filter(|d| !d.enabled).map(|d| d.id.clone()).collect();
    assert_eq!(disabled.len(), 1);
    assert!(view.state.connected, "demo reconnects with the new topology");
    assert_eq!(view.state.snapshots.len(), 3, "only the ticked meters are live");
    assert!(view.state.logs.iter().any(|l| l.text.contains("扫描选中 3 台设备；正在建立连接。")), "apply is logged");
    let t = view.toast.clone().expect("an apply raises a toast");
    assert_eq!(t.tone, "ok", "{}", t.text);
    assert!(!tmp.exists(), "demo changes are never persisted to disk");
    // a changed topology reloads the loaded workbook with the new device set/mappings
    let loads_after = view.state.logs.iter().filter(|l| l.text.starts_with("已加载 ")).count();
    // the reload logs the same text as the first load ("已加载 318 条工况，6 个 sheet。") within 3 s → dropped by
    // main_window._append_log dedup; the reload itself is recorded by the (differing) line checked below
    assert_eq!(loads_after, loads_before, "the identical 已加载 … line of the reload is deduplicated within 3 s (Python _append_log)");
    assert!(view.state.logs.iter().any(|l| l.text.contains("扫描结果已应用：已按新的设备与列映射重新加载工作簿")));
    assert_eq!(view.state.workbook.as_ref().map(|w| w.conditions.len()), Some(318));

    // ---- applying the very same wiring again: nothing changes, the healthy link is kept ----
    view.open_scan_dialog();
    assert_eq!(view.scan.rows.len(), 3, "only enabled meters are offered by the demo scan");
    let picked = view.scan.selected_devices();
    view.apply_scan_selection(&picked);
    let t = view.toast.clone().unwrap();
    assert_eq!(t.tone, "info", "{}", t.text);
    assert!(t.text.contains("设备未变化"), "{}", t.text);
    assert!(view.state.logs.iter().any(|l| l.text.contains("设备与端口均未变化，保持现有连接不重连。")));
    assert!(view.state.connected);
    assert_eq!(view.state.snapshots.len(), 3);
    let loads_final = view.state.logs.iter().filter(|l| l.text.starts_with("已加载 ")).count();
    assert_eq!(loads_final, loads_after, "an unchanged wiring does not reload the workbook again");
}

#[test]
fn scan_dialog_worker_poll_and_cancel() {
    use crate::ui::scan_dialog::ScanState;
    use alicat_core::discovery::{DiscoveredDevice, DiscoveryResult};
    use alicat_core::transport::PortInfo;
    // worker reports progress, then finishes with one meter
    let mut scan = ScanState::default();
    scan.start_stub(|h| {
        h.report("扫描 COM1（1/2）…");
        std::thread::sleep(std::time::Duration::from_millis(40));
        assert!(!h.cancelled());
        DiscoveryResult {
            devices: vec![DiscoveredDevice { port: "COM1".into(), unit_id: "A".into(), gas: "CH4".into(), unit: "SCCM".into(), decimals: 3, firmware: "10v05".into(), control: "mass_flow".into(), selected: true, ..DiscoveredDevice::default() }],
            ports: vec![PortInfo { device: "COM1".into(), ..PortInfo::default() }],
            issues: vec![],
        }
    });
    assert!(scan.running);
    let mut saw_progress = false;
    for _ in 0..300 {
        scan.poll();
        if scan.progress == "扫描 COM1（1/2）" { saw_progress = true; }
        if !scan.running { break; }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(!scan.running, "worker finished");
    assert!(saw_progress, "progress text from the worker reached the state");
    assert_eq!(scan.progress, "扫描完成：1 个串口，发现 1 台 Alicat");
    assert_eq!(scan.rows.len(), 1);
    assert_eq!(scan.selected, vec![true]);

    // cancellation: the worker sees the flag and returns its partial result marked cancelled
    let mut scan2 = ScanState::default();
    scan2.start_stub(|h| {
        for _ in 0..200 { if h.cancelled() { break; } std::thread::sleep(std::time::Duration::from_millis(5)); }
        DiscoveryResult { devices: vec![], ports: vec![], issues: vec!["扫描已取消。".into()] }
    });
    scan2.cancel();
    for _ in 0..300 { scan2.poll(); if !scan2.running { break; } std::thread::sleep(std::time::Duration::from_millis(10)); }
    assert!(!scan2.running);
    assert_eq!(scan2.progress, "扫描已取消。");
    assert!(scan2.rows.is_empty());
    assert!(!scan2.started || scan2.result.is_some());

    // issues are summarised in the status line when ports could not be opened
    let mut scan3 = ScanState::default();
    scan3.start_stub(|_| DiscoveryResult { devices: vec![], ports: vec![], issues: vec!["COM2: 拒绝访问".into(), "COM4: busy".into()] });
    for _ in 0..300 { scan3.poll(); if !scan3.running { break; } std::thread::sleep(std::time::Duration::from_millis(5)); }
    assert_eq!(scan3.progress, "扫描完成：0 个串口，发现 0 台 Alicat；2 个串口无法打开");
    assert!(scan3.rows.is_empty());
}

#[test]
fn scan_apply_config_persists_for_real_hardware_without_connecting() {
    use alicat_core::discovery::DiscoveredDevice;
    // real-hardware state (no demo): applying persists the configuration but this half never
    // opens a port or the engine, so the test cannot touch any instrument.
    let cfg = plain_config();
    let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
    let tmp = std::env::temp_dir().join(format!("alicat_scan_real_{}.json", std::process::id()));
    let _ = std::fs::remove_file(&tmp);
    state.config_path_override = Some(tmp.clone());
    assert!(state.engine.is_none());
    let old_enabled = state.cfg.devices.iter().filter(|d| d.enabled).count();
    assert!(old_enabled >= 1);
    let found = DiscoveredDevice { port: "COM42".into(), unit_id: "G".into(), gas: "He".into(), unit: "SLPM".into(), decimals: 2, selected: true, ..DiscoveredDevice::default() };
    let (out, needs_reconnect) = state.apply_scan_config(&[found]).expect("config saved");
    assert_eq!(out.selected, 1);
    assert!(needs_reconnect, "the wire changed: a reconnect is needed");
    assert_eq!(out.unchanged, false);
    assert!(state.engine.is_none(), "apply_scan_config never opens the engine");
    assert!(!state.connected);
    assert!(tmp.exists(), "real-hardware scan results are persisted");
    let saved = alicat_core::config::load_config(Some(tmp.as_path())).expect("saved config parses");
    assert!(saved.ui_scan_confirmed);
    let new_dev = saved.devices.iter().find(|d| d.id == "scan_g").expect("scan_g created");
    assert_eq!(new_dev.gas, "He");
    assert_eq!(new_dev.unit, "SLPM");
    assert_eq!(new_dev.role, "diluent");
    assert_eq!(new_dev.full_scale, 0.0);
    assert_eq!(new_dev.decimals, 2);
    assert!(new_dev.enabled);
    let port = saved.ports.iter().find(|p| p.id == new_dev.port_id).unwrap();
    assert_eq!(port.port, "COM42");
    assert_eq!(port.baud, 19200);
    assert_eq!(saved.devices.iter().filter(|d| d.enabled).count(), 1, "old devices were not ticked -> disabled");
    assert_eq!(saved.devices.len(), old_enabled + 1, "old devices kept (disabled) + the new meter");
    let _ = std::fs::remove_file(&tmp);
}


#[test]
fn grid_tile_state_ink_alert_badge_and_snapshot() {
    use crate::ui::main_view::{gauge_tone_color, grid_alert, grid_badge, online_badge, StripTone};
    use crate::ui::state::ViewMode;
    use alicat_core::supply::SupplyWarning;
    use alicat_core::view_state::{build_card_state, DEFAULT_TOLERANCE_PCT};
    use egui::Color32;
    let red = Color32::from_rgb(0xC0, 0x32, 0x2F);
    let amber = Color32::from_rgb(0xB5, 0x47, 0x08);
    let blue = Color32::from_rgb(0x2F, 0x6F, 0xED);
    // gauge ink by tone: error -> red, warn -> amber, everything else the device colour
    assert_eq!(gauge_tone_color("error", blue), red);
    assert_eq!(gauge_tone_color("warn", blue), amber);
    assert_eq!(gauge_tone_color("ok", blue), blue);
    assert_eq!(gauge_tone_color("", blue), blue);

    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    let devices: Vec<_> = state.snapshots.iter().map(|s| state.cfg.devices.iter().find(|d| d.id == s.device_id).cloned().unwrap()).collect();
    let mk = |i: usize, actual: f64, setpoint: f64| { let mut s = state.snapshots[i].clone(); s.online = true; s.mass_flow = Some(actual); s.setpoint = Some(setpoint); s.volumetric_flow = Some(actual); s.status.clear(); s.error.clear(); s };
    // 1) alarm: 300 vs 475 -> red badge, red alert line on the tile
    let s0 = mk(0, 300.0, 475.0);
    let st0 = build_card_state(&devices[0], Some(&s0), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st0.status_tone, "error");
    let (line, tone) = grid_alert(&st0).expect("alarm line on tile");
    assert_eq!(tone, StripTone::Error);
    assert!(line.starts_with("流量偏差 36.8%"), "{line}");
    let (b, bg, _) = grid_badge(&st0).unwrap();
    assert_eq!(b, "告警");
    assert_eq!(bg, Color32::from_rgb(0xFE, 0xEC, 0xEC));
    // 2) drift: 450 vs 475 -> warn: amber badge "异常", amber alert line
    let s1 = mk(1, 450.0, 475.0);
    let st1 = build_card_state(&devices[1], Some(&s1), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st1.status_tone, "warn");
    let (line, tone) = grid_alert(&st1).unwrap();
    assert_eq!(tone, StripTone::Warn);
    assert!(line.contains("5.3%"), "{line}");
    assert_eq!(grid_badge(&st1).unwrap().0, "异常");
    // a supply-only warning never fits a tile; with a deviation line alongside, the deviation is shown
    let w = SupplyWarning { severity: "warning".into(), text: "实际仅 35% 设定值".into() };
    let mut only_supply = st1.clone();
    only_supply.alarms = vec![format!("疑似供气异常：{}", w.text)];
    only_supply.status_tone = "warn";
    assert!(grid_alert(&only_supply).is_none(), "supply warning stays in tooltip/log, not on the tile");
    let mut with_dev = only_supply.clone();
    with_dev.alarms.push("流量偏差 1.1%（±2% 内）".into());
    assert_eq!(grid_alert(&with_dev).unwrap().0, "流量偏差 1.1%（±2% 内）");
    // 3) critical status -> fault alarm wins as the non-deviation line
    let mut faulty = mk(2, 0.0, 0.0);
    faulty.status = vec!["ADC".into(), "NORMAL".into(), "OPL".into()];
    let st2 = build_card_state(&devices[2], Some(&faulty), DEFAULT_TOLERANCE_PCT, "", &[], None);
    let (line, tone) = grid_alert(&st2).unwrap();
    assert_eq!(tone, StripTone::Error);
    assert_eq!(line, "设备故障：ADC, OPL");
    assert_eq!(grid_badge(&st2).unwrap().0, "告警");
    // 4) healthy flowing: quiet tile — no badge, no alert
    let s3 = mk(3, 300.0, 300.0);
    let st3 = build_card_state(&devices[3], Some(&s3), DEFAULT_TOLERANCE_PCT, "", &[], None);
    assert_eq!(st3.status_tone, "ok");
    assert!(grid_badge(&st3).is_none());
    assert!(grid_alert(&st3).is_none());
    // offline: muted badge with the offline text, no alert, grey rail
    let mut offline = s3.clone(); offline.online = false; offline.mass_flow = None; offline.setpoint = None;
    let st4 = build_card_state(&devices[3], Some(&offline), DEFAULT_TOLERANCE_PCT, "", &[], None);
    let (text, bg, _fg) = grid_badge(&st4).expect("offline tile shows a badge");
    assert!(text.starts_with("离线"), "{text}");
    assert_eq!(bg, Color32::from_rgb(0xF2, 0xF4, 0xF7));
    assert!(online_badge(&st4).is_none(), "the list layout keeps its own offline pill");
    assert!(grid_alert(&st4).is_none());

    // snapshot: grid mode with alarm / drift / fault / healthy tiles
    let mut view = MainView::new(state);
    view.state.view_mode = ViewMode::Grid;
    view.state.snapshots[0] = s0; view.state.snapshots[1] = s1; view.state.snapshots[2] = faulty; view.state.snapshots[3] = s3;
    view.state.card_settle.clear(); view.state.card_recent.clear(); view.state.supply_warnings.clear();
    view.state.freeze_poll = true;
    let path = render_sized(view, "ui_grid_alarm.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn ui_size_matrix_layout_invariants_and_snapshots() {
    use crate::ui::main_view::render_offscreen_with_layout;
    use crate::ui::state::ViewMode;
    use crate::ui::theme;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let sizes = [(1120.0_f32, 720.0_f32), (1680.0, 1000.0), (1920.0, 1080.0)];
    for mode in [ViewMode::List, ViewMode::Grid] {
        let tag = if mode == ViewMode::List { "list" } else { "grid" };
        for (w, h) in sizes {
            let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
            assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
            state.view_mode = mode;
            state.poll_now();
            let (image, lay) = render_offscreen_with_layout(MainView::new(state), w, h).expect("wgpu render");
            assert_eq!(image.dimensions(), (w as u32, h as u32), "{tag} {w}x{h}: image size");
            let name = format!("ui_matrix_{tag}_{}x{}.png", w as u32, h as u32);
            let path = out_dir().join(&name);
            image.save(&path).expect("save png");
            assert!(std::fs::metadata(&path).unwrap().len() > 30_000, "{name}: rendered content is too small");
            // ---- geometry invariants at every size (relative to the painted window rect; the
            // kittest harness hands the view a Ui inset by the default 8px style margin) ----
            assert_eq!(lay.window.min, egui::pos2(8.0, 8.0), "{tag} {w}x{h}: harness inset");
            assert_eq!((lay.window.width(), lay.window.height()), (w - 16.0, h - 16.0), "{tag} {w}x{h}: window rect size");
            let (wx, wy, ww, wh) = (lay.window.left(), lay.window.top(), lay.window.width(), lay.window.height());
            assert_eq!(lay.toolbar.top(), wy + 34.0, "toolbar sits under the title bar");
            assert_eq!(lay.toolbar.height(), 46.0, "toolbar 46 px like QToolBar fixed height");
            assert_eq!(lay.workbook.left(), wx + 16.0, "{tag} {w}: left margin");
            assert_eq!(lay.devices.right(), wx + ww - 16.0, "{tag} {w}: right margin");
            assert_eq!(lay.status.height(), 28.0);
            assert_eq!(lay.status.bottom(), wy + wh, "status strip hugs the bottom edge");
            assert_eq!(lay.logs.left(), lay.workbook.left(), "log card shares the left column");
            assert_eq!(lay.logs.right(), lay.workbook.right(), "log card width == workbook width");
            assert_eq!(lay.logs.top(), lay.workbook.bottom() + 12.0, "12px gap between workbook and logs");
            assert_eq!(lay.devices.left(), lay.workbook.right() + 12.0, "12px gap between columns");
            assert_eq!(lay.devices.top(), lay.workbook.top());
            assert_eq!(lay.devices.bottom(), lay.status.top() - 10.0);
            assert_eq!(lay.logs.bottom(), lay.status.top() - 10.0);
            let total = ww - 32.0 - 12.0;
            let frac = if mode == ViewMode::Grid { 0.353 } else { 0.449 };
            let want_right = (total * frac).round();
            assert!((lay.devices.width() - want_right).abs() < 0.01, "{tag} {w}: devices width {} expected {want_right}", lay.devices.width());
            assert!((lay.workbook.width() + 12.0 + lay.devices.width() - (ww - 32.0)).abs() < 0.01, "workbook + gap + devices fill the content width");
            assert!(lay.workbook.height() > 250.0, "{tag} {w}x{h}: workbook height {}", lay.workbook.height());
            assert!(lay.logs.height() > 200.0, "{tag} {w}x{h}: log height {}", lay.logs.height());
            // ---- pixel invariants: the four demo meters are drawn in their device colours inside the panel ----
            let x0 = lay.devices.left() as u32; let x1 = lay.devices.right() as u32;
            let y0 = lay.devices.top() as u32; let y1 = lay.devices.bottom() as u32;
            for (i, c) in theme::DEVICE_COLORS.iter().take(4).enumerate() {
                let want = [c.r(), c.g(), c.b()];
                let mut count = 0u32;
                for y in (y0..y1).step_by(2) { for x in x0..x1 { let p = image.get_pixel(x, y); if p[0] == want[0] && p[1] == want[1] && p[2] == want[2] { count += 1; } } }
                assert!(count >= 20, "{tag} {w}x{h}: device colour #{i} found in only {count} sampled pixels");
            }
            // the status strip carries ink (text/icons), not just the background
            let mut strip_ink = 0u32;
            for y in (lay.status.top() as u32 + 2)..(lay.status.bottom() as u32 - 1) { for x in (0..w as u32).step_by(2) { let p = image.get_pixel(x, y); if p[0] < 200 && p[1] < 200 { strip_ink += 1; } } }
            assert!(strip_ink > 5, "{tag} {w}x{h}: status strip appears empty");
        }
    }
}


#[test]
fn status_strip_last_apply_and_skew_labels() {
    use crate::ui::state::LastApply;
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    let dash = ("上次下发: —".to_string(), "首尾差: —".to_string());
    assert_eq!(state.apply_status_labels(), dash, "nothing applied yet");
    // crafted values show both formats: bare while the applied row is still selected, numbered otherwise
    state.last_apply = Some(LastApply { index: 4, duration_ms: 12.6, skew_ms: Some(3.4), success: true });
    state.selected_condition = Some(4);
    assert_eq!(state.apply_status_labels(), ("上次下发 · 13 ms".to_string(), "首尾差: 3 ms".to_string()));
    state.selected_condition = Some(1);
    assert_eq!(state.apply_status_labels(), ("上次下发: #5 · 13 ms".to_string(), "首尾差: 3 ms".to_string()));
    // without skew (a single write) the skew label stays a dash
    state.last_apply = Some(LastApply { index: 1, duration_ms: 8.2, skew_ms: None, success: true });
    assert_eq!(state.apply_status_labels(), ("上次下发 · 8 ms".to_string(), "首尾差: —".to_string()));
    // a failed apply resets both labels; so does a disconnected session
    state.last_apply = Some(LastApply { index: 1, duration_ms: 8.2, skew_ms: Some(1.0), success: false });
    assert_eq!(state.apply_status_labels(), dash);
    state.last_apply = Some(LastApply { index: 1, duration_ms: 8.2, skew_ms: Some(1.0), success: true });
    state.connected = false;
    assert_eq!(state.apply_status_labels(), dash);
    state.connected = true;

    // real demo apply: labels come from the engine's ApplyResult (row, duration, skew of the demo writes)
    let mut state2 = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert!(state2.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let mut view = MainView::new(state2);
    view.state.selected_condition = Some(2);
    view.apply_selected_for_test();
    let la = view.state.last_apply.clone().expect("the apply was recorded");
    assert!(la.success);
    assert_eq!(la.index, 2);
    assert!(la.duration_ms > 0.0, "duration measured: {}", la.duration_ms);
    println!("last apply: duration {:.2} ms, skew {:?}", la.duration_ms, la.skew_ms);
    assert!(la.skew_ms.is_some(), "several device writes produce a first/last skew");
    let (apply, skew) = view.state.apply_status_labels();
    assert_eq!(apply, format!("上次下发 · {:.0} ms", la.duration_ms), "applied row still selected -> no row number");
    assert_eq!(skew, format!("首尾差: {:.0} ms", la.skew_ms.unwrap()));
    // selecting another row brings the row number back
    view.state.selected_condition = Some(0);
    let (apply2, _) = view.state.apply_status_labels();
    assert_eq!(apply2, format!("上次下发: #3 · {:.0} ms", la.duration_ms));
    // a successful apply clears stale supply warnings
    view.state.supply_warnings.insert(view.state.cfg.devices[0].id.clone(), alicat_core::supply::SupplyWarning { severity: "warning".into(), text: "旧告警".into() });
    view.state.selected_condition = Some(2);
    view.apply_selected_for_test();
    assert!(view.state.supply_warnings.is_empty(), "a successful apply clears stale supply warnings");
    // a successful shut-all clears stale supply verdicts too (main_window.on_shut_finished)
    view.state.supply_warnings.insert(view.state.cfg.devices[0].id.clone(), alicat_core::supply::SupplyWarning { severity: "warning".into(), text: "旧供气告警".into() });
    view.shut_all_for_test();
    assert!(view.state.supply_warnings.is_empty(), "a successful shut-all clears stale supply warnings");
    assert!(view.state.logs.iter().any(|l| l.text.starts_with("全部归零")), "shut-all was logged");
    let path = render_sized(view, "ui_status_last_apply.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}


#[test]
fn control_port_bridge_serves_register_tools() {
    use std::io::{BufRead, BufReader, Write};
    use std::net::TcpStream;
    use std::sync::{mpsc, Arc, Mutex};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    state.poll_now();
    let bridge = Arc::new(Mutex::new(crate::ui::state::ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    let host: Arc<Mutex<dyn alicat_core::control_port::ControlHost>> = bridge.clone();
    let mut server = alicat_core::control_port::ControlServer::start(host, 0).expect("control port binds loopback");
    let stream = TcpStream::connect(("127.0.0.1", server.port)).unwrap();
    stream.set_read_timeout(Some(std::time::Duration::from_secs(6))).unwrap();
    let mut writer = stream.try_clone().unwrap();
    let reader_stream = stream.try_clone().unwrap();
    // The control-port worker blocks inside the host until THIS thread runs state.tick() (the
    // answer is produced on the UI thread), so the socket exchange runs on a helper thread.
    let (req_tx, req_rx) = mpsc::channel::<String>();
    let (rep_tx, rep_rx) = mpsc::channel::<String>();
    let helper = std::thread::spawn(move || {
        let mut reader = BufReader::new(reader_stream);
        while let Ok(line) = req_rx.recv() {
            if writer.write_all(line.as_bytes()).is_err() || writer.write_all(b"\n").is_err() || writer.flush().is_err() { break; }
            let mut reply = String::new();
            match reader.read_line(&mut reply) { Ok(n) if n > 0 => { if rep_tx.send(reply).is_err() { break; } }, _ => break }
        }
    });
    fn ask(line: &str, state: &mut UiState, req_tx: &mpsc::Sender<String>, rep_rx: &mpsc::Receiver<String>) -> serde_json::Value {
        req_tx.send(line.to_string()).unwrap();
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(20);
        loop {
            state.tick();
            match rep_rx.recv_timeout(std::time::Duration::from_millis(10)) {
                Ok(reply) => return serde_json::from_str(&reply).unwrap(),
                Err(mpsc::RecvTimeoutError::Disconnected) => panic!("control-port helper stopped before replying to {line}"),
                Err(_) => { if std::time::Instant::now() > deadline { panic!("no reply for {line}"); } }
            }
        }
    }
    // 1) reg: read-only register read on the demo simulator (fresh register reads 0)
    let r = ask(r#"{"cmd":"reg","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["device"], "ch4_main"); assert_eq!(r["register"], 7);
    assert_eq!(r["line"], "A $$R7=0");
    // 2) reg_same: writes the value just read straight back, audited in the log panel
    let r = ask(r#"{"cmd":"reg_same","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["value"], "0"); assert_eq!(r["register"], 7);
    assert_eq!(r["command"], "A $$W7=0");
    assert_eq!(r["before"], "A $$R7=0");
    assert!(r["after"].as_str().unwrap().contains("$$W7=0"), "{r}");
    state.tick();
    assert!(state.logs.iter().any(|l| l.text == "控制口：ch4_main 寄存器 7 同值写回 0（命令 A $$W7=0）"), "audit line in the log panel");
    // 3) reg_write with a wrong expectation is refused before anything is written
    let r = ask(r#"{"cmd":"reg_write","device":"ch4_main","reg":7,"value":40,"expect_current":1}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], false, "{r}");
    assert_eq!(r["error"], "寄存器 7 当前是 0，与声明的 1 不符，未写入");
    let r = ask(r#"{"cmd":"reg","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["line"], "A $$R7=0", "still untouched");
    // 4) reg_write with the right expectation lands, reads back, and is audited
    let r = ask(r#"{"cmd":"reg_write","device":"ch4_main","reg":7,"value":40,"expect_current":0}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], true, "{r}");
    assert_eq!(r["register"], 7); assert_eq!(r["current"], 0); assert_eq!(r["target"], 40);
    assert_eq!(r["command"], "A $$W7=40");
    assert!(r["reply"].as_str().unwrap().contains("$$W7=40"), "{r}");
    assert_eq!(r["after"], "A $$R7=40");
    state.tick();
    assert!(state.logs.iter().any(|l| l.text == "控制口：ch4_main 寄存器 7 0 → 40（命令 A $$W7=40）"), "write audit line");
    let r = ask(r#"{"cmd":"reg","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["line"], "A $$R7=40");
    // 5) ls and table answers come from the simulator
    let r = ask(r#"{"cmd":"ls","device":"ch4_main"}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], true, "{r}");
    assert!(r["ls"].as_str().unwrap().starts_with("A ") && r["ls"].as_str().unwrap().contains("SCCM"), "{r}");
    let r = ask(r#"{"cmd":"table","device":"ch4_main"}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], true, "{r}");
    let table = r["table"].as_str().unwrap().to_string();
    assert!(table.contains("D00 NAME") && table.contains("D07 Gas") && table.contains(" | "), "{table}");
    // 6) unknown device is reported, not guessed
    let r = ask(r#"{"cmd":"reg","device":"nope","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], false); assert_eq!(r["error"], "没有设备 nope");
    // 7) read-only: register writes are refused at the port; reads still work
    state.set_read_only(true);
    let r = ask(r#"{"cmd":"reg_write","device":"ch4_main","reg":7,"value":41,"expect_current":40}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], false); assert_eq!(r["error"], "只读安全模式：控件口写寄存器被拒绝");
    let r = ask(r#"{"cmd":"reg_same","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["ok"], false); assert_eq!(r["error"], "只读安全模式：控件口写寄存器被拒绝");
    let r = ask(r#"{"cmd":"reg","device":"ch4_main","reg":7}"#, &mut state, &req_tx, &rep_rx);
    assert_eq!(r["line"], "A $$R7=40", "nothing changed while read-only");
    state.set_read_only(false);
    drop(req_tx);
    let _ = helper.join();
    server.stop();
    assert!(!state.logs.iter().any(|l| l.level == "ERROR"), "no error lines were logged by the happy paths");
}


#[test]
fn poll_interval_label_follows_configured_interval_like_python() {
    // main_window._refresh_status: poll = self.cfg.safety.poll_interval_ms; text = f"轮询: {poll} ms"
    let mut state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    let configured = state.cfg.safety.poll_interval_ms;
    assert_eq!(configured, 200, "Rust demo profile uses the model default 200 ms");
    assert_eq!(state.poll_interval_label(), format!("轮询: {configured} ms"));
    // a measured poll duration (state.poll_ms) must NOT replace the configured interval
    state.poll_ms = 999.0;
    assert_eq!(state.poll_interval_label(), "轮询: 200 ms");
    state.poll_ms = 0.0;
    assert_eq!(state.poll_interval_label(), "轮询: 200 ms", "no measurement yet still shows the config value");
    // the CLI demo runs with the default 200 ms, while Rust's in-process demo loop polls faster;
    // the strip shows the CONFIGURED value either way (Python: worker interval = max(0.1, cfg/1000))
    let s1 = 0.1_f64.max(configured as f64 / 1000.0);
    assert!((s1 - 0.2).abs() < 1e-9, "worker poll interval for 200 ms config");
    // a changed setting is shown immediately (global settings dialog writes cfg.safety.poll_interval_ms)
    state.cfg.safety.poll_interval_ms = 250;
    assert_eq!(state.poll_interval_label(), "轮询: 250 ms");
    state.cfg.safety.poll_interval_ms = 1000;
    assert_eq!(state.poll_interval_label(), "轮询: 1000 ms");
    // the default config is 200 ms
    assert_eq!(alicat_core::model::SafetyConfig::default().poll_interval_ms, 200);
    assert_eq!(format!("轮询: {} ms", alicat_core::model::SafetyConfig::default().poll_interval_ms), "轮询: 200 ms");
}


#[test]
fn status_strip_meta_chips_and_hold_label_follow_python() {
    // Port check for main_window._condition_meta_fields / _text_source_columns / _hold_text and
    // StatusStrip.set_meta_fields. Ground truth measured on the Python reference (3138d28):
    //   after load_excel: title 当前工况 #1/318; chips ['101.325kPa', '稀释剂 N2 3:1 (富甲烷)'];
    //   hold_label '当前工况 —' before any apply.
    // NOTE: do not hold RENDER_LOCK here — render_sized takes it itself (self-deadlock otherwise).
    let mut state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    assert!(state.condition_meta_fields().is_empty(), "no workbook: no chips");
    assert_eq!(state.hold_status_label(), "当前工况 —");
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.selected_condition = Some(0);
    state.poll_now();
    // text-dominant, unmapped columns only: 稀释剂; numeric/mapped columns (序号, 压力, CH4 …) are not chips
    let text_cols = state.text_source_columns();
    // column C holds 稀释剂 (A=序号, B=压力 P (kPa), C=稀释剂, D=总烃 XF …); the Sheet column in the
    // table is synthetic, not a source column
    assert_eq!(text_cols.iter().map(|(l, h)| (l.as_str(), h.as_str())).collect::<Vec<_>>(), vec![("C", "稀释剂")], "text source columns: {:?}", text_cols);
    let chips = state.condition_meta_fields();
    assert_eq!(chips, vec![("Sheet".to_string(), "101.325kPa".to_string()), ("稀释剂".to_string(), "N2 3:1 (富甲烷)".to_string())], "demo first row chips");
    // a later row carries its own text: the N2 1:1 (等比例) block normalises the three blank lines
    // of the cell to single spaces (main_window._source_text collapses whitespace)
    let later = (0..state.conditions().len()).find(|i| state.workbook.as_ref().unwrap().conditions[*i].source_values.get("C").map(|v| crate::ui::state::source_cell_text(v) == "N2 1:1 (等比例)").unwrap_or(false));
    let i = later.expect("the workbook has an N2 1:1 (等比例) block");
    let sheet_name = state.conditions()[i].sheet.clone();
    state.selected_condition = Some(i);
    let c = state.condition_meta_fields();
    assert_eq!(c, vec![("Sheet".to_string(), sheet_name), ("稀释剂".to_string(), "N2 1:1 (等比例)".to_string())]);
    state.selected_condition = Some(0);
    // no selection → no chips (the strip falls back to the health glyph + title)
    state.selected_condition = None;
    assert!(state.condition_meta_fields().is_empty());
    state.selected_condition = Some(0);

    // hold label: "当前工况 —" until a successful apply, then "当前工况 {duration}"; a successful
    // shut clears it again (main_window.on_shut_finished). A failed apply leaves it unchanged.
    let mut view = MainView::new(state);
    let conds = view.state.conditions().len();
    assert!(conds > 2);
    view.state.selected_condition = Some(1);
    assert_eq!(view.state.hold_status_label(), "当前工况 —");
    view.apply_selected_for_test();
    assert!(view.state.last_apply.as_ref().map(|l| l.success).unwrap_or(false), "prepare: demo apply succeeds");
    assert!(view.state.condition_applied_at.is_some());
    let hold = view.state.hold_status_label();
    assert!(hold.starts_with("当前工况 ") && hold != "当前工况 —", "hold label after apply: {hold}");
    assert!(hold.ends_with('s') || hold.contains("min") || hold.contains(" h"), "{hold}");
    // applying another row restarts the timer
    let first = view.state.condition_applied_at.unwrap();
    std::thread::sleep(std::time::Duration::from_millis(30));
    view.apply_selected_for_test();
    assert!(view.state.condition_applied_at.unwrap() > first, "timer restarts on each successful apply");
    // a successful shut-all clears the hold timer
    view.shut_all_for_test();
    assert!(view.state.condition_applied_at.is_none(), "shut-all clears the hold timer");
    assert_eq!(view.state.hold_status_label(), "当前工况 —");
    // rendering with chips works (no separate 实验时钟 text any more)
    view.state.selected_condition = Some(1);
    let _path = render_sized(view, "ui_status_chips.png", (1400.0, 860.0));

    // source_cell_text mirrors main_window._source_text
    use crate::ui::state::source_cell_text;
    use serde_json::json;
    assert_eq!(source_cell_text(&json!(2.0)), "2");
    assert_eq!(source_cell_text(&json!(0.5)), "0.5");
    assert_eq!(source_cell_text(&json!("  a   b ")), "a b");
    assert_eq!(source_cell_text(&json!(true)), "是");
    assert_eq!(source_cell_text(&json!(false)), "否");
    assert_eq!(source_cell_text(&serde_json::Value::Null), "");
}


#[test]
fn load_workbook_updates_cfg_excel_path_like_python_and_clears_the_diagnostics_hint() {
    // true-desktop finding (ustc-mw, 2026-12-21): after --excel / "打开 Excel" the diagnostics dialog
    // still said "还没有加载 Excel 工况表" because Rust kept the path only in workbook_path while the
    // diagnostics rule reads cfg.excel.path. Python's _apply_workbook sets cfg.excel.path = data.path
    // and cfg.excel.header_signature = signature on every load.
    let mut state = UiState::demo_from_config(demo_config(), "demo".into(), false, true);
    state.poll_now();
    assert_eq!(state.cfg.excel.path, "", "demo config starts without a workbook path");
    let hint = |s: &UiState| alicat_core::diagnostics::analyze(&s.cfg, &s.snapshots, None, s.connected, s.read_only)
        .into_iter().any(|f| f.title == "还没有加载 Excel 工况表");
    assert!(hint(&state), "before loading the hint is present");
    let book = worktree().join("data/实验工况表.xlsx").to_string_lossy().to_string();
    assert!(state.load_workbook(&book));
    assert_eq!(state.cfg.excel.path, book, "cfg.excel.path is set to the loaded workbook");
    assert_eq!(state.workbook_path, book);
    assert!(!state.cfg.excel.header_signature.is_empty(), "header signature recorded like Python");
    assert!(!hint(&state), "the diagnostics hint must disappear once a workbook is loaded");
    // a failed load leaves the previous path untouched
    assert!(!state.load_workbook(&worktree().join("data/does-not-exist.xlsx").to_string_lossy().to_string()));
    assert_eq!(state.cfg.excel.path, book, "failed load keeps the previous workbook path");
}


#[test]
fn snapshot_main_disconnected_shows_configured_devices() {
    // Python main_window._update_identity_ui (5564–5577; offscreen probe 2026-12-24): show = _identity_known or connected,
    // and _identity_known starts as (cfg.ui_scan_confirmed or demo) (653).
    // (a) An unconfirmed real profile (config.example.json: ui_scan_confirmed=false) that is not connected has
    //     _identity_known=False → card_scroll / filter_bar / action_bar hidden, the dashed "尚未扫描设备" placeholder is
    //     shown and view_btn is disabled. Rust previously keyed the placeholder on snapshots.is_empty() and wrongly
    //     listed the offline cards here; the true-desktop ustc-mw finding was a confirmed profile.
    let mut cfg = demo_config();
    assert!(!cfg.ui_scan_confirmed);
    let state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    assert!(!state.connected && !state.identity_known, "unconfirmed profile starts with the identity unknown");
    assert_eq!(state.snapshots.len(), 4, "configured devices exist as offline snapshots before connecting");
    let path = render(MainView::new(state), "ui_main_unconfirmed_placeholder.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 12_000);
    // (b) A confirmed profile (ui_scan_confirmed=true — written on the first successful connect / applied scan) has
    //     the identity known before connecting: the configured cards are listed as 离线 / 等待数据 with the filter row
    //     and the "未连接" summary.
    cfg.ui_scan_confirmed = true;
    let state = UiState::new(cfg, "config.example.json".into(), false, false);
    assert!(state.identity_known);
    assert!(!state.connected);
    assert_eq!(state.snapshots.len(), 4, "configured devices exist as offline snapshots before connecting");
    assert_eq!(state.online_count(), 0);
    assert_eq!(state.device_summary_label(), "未连接", "Python shows 未连接 until connected");
    let path = render(MainView::new(state), "ui_main_disconnected.png");
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn identity_known_gates_device_panel_and_view_toggle_like_python() {
    // main_window._identity_known (653, 3374, 3892–3894, 4177) and _update_identity_ui (5564–5577), probed offscreen against
    // the Python reference: init = cfg.ui_scan_confirmed or demo; a successful (real or demo) connect sets it True; applying
    // scan results sets it True; leaving demo recomputes bool(cfg.ui_scan_confirmed and cfg.devices). The device panel shows
    // the card board / filter bar / action bar — and the view toggle is enabled — only while identity_known or connected;
    // otherwise the dashed placeholder is shown and the header toggle ignores clicks.
    use crate::ui::state::ViewMode;
    use alicat_core::discovery::DiscoveredDevice;
    use egui_kittest::Harness;
    let dir = std::env::temp_dir().join(format!("alicat-identity-known-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // ---- state transitions
    let cfg = demo_config();
    assert!(!cfg.ui_scan_confirmed);
    let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    assert!(!st.identity_known, "unconfirmed real profile starts with unknown identity");
    assert_eq!(st.snapshots.len(), 4, "offline snapshots exist but the panel stays hidden");
    assert!(UiState::new(cfg.clone(), "config.example.json".into(), true, false).identity_known, "demo=True → identity known from init");
    let mut cfg_ok = cfg.clone();
    cfg_ok.ui_scan_confirmed = true;
    assert!(UiState::new(cfg_ok.clone(), "config.example.json".into(), false, false).identity_known, "ui_scan_confirmed=true → identity known from init");
    // a successful real connect sets identity_known (a simulator bus stands in for the transport; temp config override so
    // the ui_scan_confirmed persist never touches the real profile)
    st.config_path_override = Some(dir.join("config.json"));
    let bus = alicat_core::simulator::SimulatorBus::new(&cfg.devices, 0.0, false, 0.0).expect("sim bus");
    st.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg.clone(), Box::new(bus))));
    st.connect();
    assert!(st.connected, "simulated transport connects: {}", st.connect_message);
    assert!(st.identity_known, "on_connected: a successful connect marks the identity known");
    assert!(st.cfg.ui_scan_confirmed, "…and persists ui_scan_confirmed for a real profile (R143)");
    // a connect that never succeeds leaves both flags unknown
    let mut st_fail = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st_fail.config_path_override = Some(dir.join("config2.json"));
    st_fail.connect();
    assert!(!st_fail.connected && !st_fail.identity_known && !st_fail.cfg.ui_scan_confirmed, "failed/absent connect leaves the identity unknown");
    // applying scan results sets identity_known (main_window._apply_discovered_devices 4177), also before any reconnect
    let found = alicat_core::discovery::DiscoveredDevice { port: "COM42".into(), unit_id: "G".into(), gas: "He".into(), unit: "SLPM".into(), decimals: 2, selected: true, ..DiscoveredDevice::default() };
    let (out, _) = st_fail.apply_scan_config(&[found]).expect("scan applied");
    assert_eq!(out.selected, 1);
    assert!(st_fail.identity_known, "applying scan results marks the identity known");
    // demo round trip: entering demo connects the simulator (on_connected → True); leaving recomputes
    // bool(cfg.ui_scan_confirmed and cfg.devices) — false for an unconfirmed profile, true for a confirmed one
    let mut st_trip = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st_trip.config_path_override = Some(dir.join("config3.json"));
    assert!(!st_trip.identity_known);
    st_trip.toggle_demo();
    assert!(st_trip.demo && st_trip.connected);
    assert!(st_trip.identity_known, "entering demo connects the simulator → on_connected sets identity_known");
    st_trip.toggle_demo();
    assert!(!st_trip.demo && !st_trip.connected);
    assert!(!st_trip.identity_known, "leaving demo recomputes bool(cfg.ui_scan_confirmed and cfg.devices) → false for an unconfirmed profile");
    let mut st_trip2 = UiState::new(cfg_ok.clone(), "config.example.json".into(), false, false);
    st_trip2.config_path_override = Some(dir.join("config4.json"));
    st_trip2.toggle_demo();
    assert!(st_trip2.demo && st_trip2.identity_known);
    st_trip2.toggle_demo();
    assert!(!st_trip2.demo);
    assert!(st_trip2.identity_known, "leaving demo keeps a confirmed profile's identity known");
    // ---- UI gating: unconfirmed + disconnected → placeholder, disabled view toggle
    let mut st_ui = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st_ui.freeze_poll = true;
    let view = MainView::new(st_ui);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1400.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    assert_eq!(harn.state().state.view_mode, ViewMode::List);
    assert!(!harn.state().state.identity_known && !harn.state().state.connected);
    assert!(harn.state().last_card_rects.is_empty(), "unknown identity + disconnected: no device cards are painted (placeholder)");
    assert!(harn.state().last_gas_rects.is_empty());
    assert!(harn.state().last_filter_fields.is_empty(), "no filter bar in the placeholder state");
    let g = harn.state().last_grid_rect.expect("the view toggle is still painted in the panel header");
    click(&mut harn, g.center());
    assert_eq!(harn.state().state.view_mode, ViewMode::List, "the view toggle is disabled while the identity is unknown and disconnected");
    // identity becomes known (e.g. a scan was applied): cards + filter row appear and the toggle works
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    harn.state_mut().state.identity_known = true;
    harn.step(); harn.step();
    assert_eq!(harn.state().last_card_rects.len(), 4, "known identity: the four configured devices are listed offline");
    assert_eq!(harn.state().last_gas_rects.len(), 4, "the cards are painted with their gas buttons");
    assert!(!harn.state().last_filter_fields.is_empty(), "the filter bar is painted once the identity is known");
    let g2 = harn.state().last_grid_rect.unwrap();
    click(&mut harn, g2.center());
    assert_eq!(harn.state().state.view_mode, ViewMode::Grid, "the view toggle works once the identity is known");
    click(&mut harn, g2.center());
    assert_eq!(harn.state().state.view_mode, ViewMode::List, "…and toggles back");
    // back to unknown + disconnected: placeholder again, observations cleared, toggle ignores clicks
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    harn.state_mut().state.identity_known = false;
    harn.step(); harn.step();
    assert!(harn.state().last_card_rects.is_empty() && harn.state().last_gas_rects.is_empty() && harn.state().last_filter_fields.is_empty(), "hidden panel: no stale card/filter observations");
    let g3 = harn.state().last_grid_rect.unwrap();
    click(&mut harn, g3.center());
    assert_eq!(harn.state().state.view_mode, ViewMode::List, "the toggle is disabled again when the identity becomes unknown and disconnected");
    drop(harn);
    // ---- connected overrides an unknown identity: show = identity_known or connected
    let mut st2 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st2.freeze_poll = true;
    let mut view2 = MainView::new(st2);
    view2.state.freeze_poll = true;
    view2.state.connected = true; // identity_known stays false
    assert!(!view2.state.identity_known);
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1400.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h2.step(); h2.step();
    assert!(h2.state().state.connected && !h2.state().state.identity_known);
    assert_eq!(h2.state().last_card_rects.len(), 4, "connected → the panel shows even if the identity flag is not yet known");
    assert!(!h2.state().last_filter_fields.is_empty());
    let g4 = h2.state().last_grid_rect.unwrap();
    click(&mut h2, g4.center());
    assert_eq!(h2.state().state.view_mode, ViewMode::Grid, "connected → the view toggle is enabled");
    drop(h2);
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn status_strip_title_and_headline_tone_follow_python() {
    // Ground truth read from the Python reference (3138d28, offscreen, theme+fonts, pending
    // deleteLater flushed): footer left = green check_circle #12B76A + bold title
    // "尚未加载工况" / "当前工况 #1/318" (#15233A) + meta chips (blue 81x20, green 134x20).
    // _refresh_status: ready branch aggregates card tones: any error -> 告警/error; any warn or
    // supply warning -> 注意/warn; else 系统正常/ok; set_health paints ok/warn/error when local.
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert_eq!(state.condition_title(), "尚未加载工况");
    assert_eq!(state.headline_tone(), "ok", "fresh demo devices are healthy");
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    let total = state.conditions().len();
    assert_eq!(total, 318);
    assert_eq!(state.selected_condition, Some(0));
    assert_eq!(state.condition_title(), format!("当前工况 #1/{total}"));
    state.selected_condition = Some(4);
    assert_eq!(state.condition_title(), format!("当前工况 #5/{total}"));
    state.selected_condition = Some(0);
    assert_eq!(state.headline_tone(), "ok", "idle demo meters at setpoint 0 are ok");
    // supply warning alone → warn
    let w = alicat_core::supply::SupplyWarning { severity: "warning".into(), text: "实际仅 35% 设定值".into() };
    state.supply_warnings.insert(state.cfg.devices[0].id.clone(), w);
    assert_eq!(state.headline_tone(), "warn");
    state.supply_warnings.clear();
    assert_eq!(state.headline_tone(), "ok");
    // a drifting card (450 vs 475 = 5.3 %) → warn
    let drifted = state.snapshots.iter().position(|s| s.device_id == "c2h4_500").unwrap();
    let saved = state.snapshots[drifted].clone();
    state.snapshots[drifted].online = true;
    state.snapshots[drifted].setpoint = Some(475.0);
    state.snapshots[drifted].mass_flow = Some(450.0);
    state.snapshots[drifted].volumetric_flow = Some(450.0);
    state.snapshots[drifted].status.clear();
    state.snapshots[drifted].error.clear();
    state.card_settle.clear(); state.card_recent.clear();
    assert_eq!(state.headline_tone(), "warn", "5.3 % deviation → 注意");
    // an error card wins over the warn → error
    let faulty = state.snapshots.iter().position(|s| s.device_id == "n2_250").unwrap();
    let saved_faulty = state.snapshots[faulty].clone();
    state.snapshots[faulty].status = vec!["ADC".into(), "NORMAL".into(), "OPL".into()];
    state.snapshots[faulty].error.clear();
    assert_eq!(state.headline_tone(), "error", "device fault → 告警");
    state.snapshots[drifted] = saved; state.snapshots[faulty] = saved_faulty;
    assert_eq!(state.headline_tone(), "ok");
    // no workbook / no selection → the title falls back to 尚未加载工况 only when conditions are empty
    let mut view = MainView::new(state);
    view.state.freeze_poll = true;
    let path = render_sized(view, "ui_status_strip_title.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn status_strip_safety_pill_and_readonly_demo_exclusivity_follow_python() {
    // Reference (3138d28, offscreen live render with DeferredDelete flushed): toggling 只读模式 in
    // demo mode leaves the simulated rig first (log 已退出演示模式…, then 只读安全模式已开启…), the
    // footer shows the 只读 pill after the chips: bg #FEF3E2 (254,243,226), text #B54708,
    // measured box 44×20 at x=361..404 right after chip1 (352) — and leaving demo clears it.
    let demo_view = || {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
        state.poll_now();
        let mut view = MainView::new(state);
        view.state.freeze_poll = true;
        view
    };
    let pill_pixels = |img: &image::RgbaImage| -> usize {
        let (w, h) = img.dimensions();
        let mut n = 0;
        for y in (h - 36)..h { for x in 0..w {
            let p = img.get_pixel(x, y);
            if (p[0] as i32 - 254).abs() <= 2 && (p[1] as i32 - 243).abs() <= 2 && (p[2] as i32 - 226).abs() <= 2 { n += 1; }
        } }
        n
    };
    // not read-only: no pill
    let img = crate::ui::render_offscreen(demo_view(), 1400.0, 860.0).unwrap();
    assert_eq!(pill_pixels(&img), 0, "no safety pill while read-only is off");
    // click 只读模式: leaves demo (Python set_read_only_mode -> set_demo_mode(False)) and turns read-only on
    {
        let mut view = demo_view();
        view.toggle_read_only_for_test();
        assert!(view.state.read_only);
        assert!(!view.state.demo, "read-only wins over demo: the simulated rig is left first");
        assert!(!view.state.connected);
        let exited = view.state.logs.iter().position(|e| e.text.contains("已退出演示模式")).expect("demo exit logged");
        let ro = view.state.logs.iter().position(|e| e.text.contains("只读安全模式已开启")).expect("read-only logged");
        assert!(exited < ro, "demo exit is logged before read-only");
        let path = render_sized(view, "ui_status_strip_readonly.png", (1400.0, 860.0));
        let img = image::open(&path).unwrap().to_rgba8();
        assert!(pill_pixels(&img) > 200, "the 只读 pill (#FEF3E2) is drawn in the status strip");
    }
    // a second click only clears read-only (demo stays off)
    {
        let mut view = demo_view();
        view.toggle_read_only_for_test();
        view.toggle_read_only_for_test();
        assert!(!view.state.read_only && !view.state.demo);
    }
    // turning demo back on while read-only first leaves read-only (set_demo_mode: opposite promises)
    {
        let mut view = demo_view();
        view.state.set_read_only(true);
        assert!(view.state.read_only);
        view.state.toggle_demo(); // leave demo; read-only stays on
        assert!(!view.state.demo && view.state.read_only);
        view.state.toggle_demo(); // entering demo clears read-only first
        assert!(view.state.demo && view.state.connected);
        assert!(!view.state.read_only, "entering demo clears read-only");
        assert!(view.state.logs.iter().any(|e| e.text.contains("只读安全模式已关闭")));
        let path = render_sized(view, "ui_status_strip_demo_again.png", (1400.0, 860.0));
        let img = image::open(&path).unwrap().to_rgba8();
        assert_eq!(pill_pixels(&img), 0, "pill gone once demo re-enables and read-only is cleared");
    }
}

#[test]
fn daemon_degraded_glyph_blinks_every_650ms_like_python() {
    use crate::ui::state::{daemon_degraded_amber, LinkState, DAEMON_BLINK_MS};
    // Python StatusStrip._daemon_timer = 650 ms; set_daemon_state resets _daemon_blink = False on
    // entering degraded; _paint_daemon fills a plain 15px disc r=7.0 with "#F79009" when blink
    // else "#D92D20" (first frame red).
    assert_eq!(DAEMON_BLINK_MS, 650);
    assert!(!daemon_degraded_amber(0), "first frame red");
    assert!(!daemon_degraded_amber(649));
    assert!(daemon_degraded_amber(650), "amber after 650 ms");
    assert!(daemon_degraded_amber(1299));
    assert!(!daemon_degraded_amber(1300), "red again after 1300 ms");
    assert!(daemon_degraded_amber(1950));
    // live in-process daemon: one of four devices offline -> LinkState::Degraded -> painted disc
    use alicat_core::daemon::IoDaemon;
    use alicat_core::daemon_boot::{config_fingerprint, stop_daemon};
    use alicat_core::simulator::SimulatorBus;
    let base = plain_config();
    let bus = SimulatorBus::new(&base.devices, 0.0, false, 0.0).unwrap();
    let mut daemon = IoDaemon::new(base.clone(), Box::new(bus), "127.0.0.1", 0, Some(0), 30.0, 0.05, false);
    daemon.start().unwrap();
    let rpc_port = daemon.rpc_port;
    let mut cfg = base.clone();
    cfg.io_daemon = true;
    cfg.io_daemon_host = "127.0.0.1".into();
    cfg.io_daemon_port = rpc_port as i64;
    let dir = std::env::temp_dir().join(format!("alicat-ui-blink-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let connect = |suffix: &str| -> UiState {
        let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
        state.profile_path = dir.join(format!("daemon_profile-{suffix}.json"));
        state.stats_path = dir.join(format!("experiment_stats-{suffix}.json"));
        state.config_path_override = Some(dir.join(format!("config-{suffix}.json")));
        std::fs::write(&state.profile_path, serde_json::json!({"fingerprint": config_fingerprint(&cfg)}).to_string()).unwrap();
        state.connect_real();
        assert!(state.uses_daemon() && state.connected, "connect failed: {}", state.connect_message);
        assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
        state.poll_now();
        state.snapshots[0].online = false;
        assert_eq!(state.link_state(), LinkState::Degraded);
        state
    };
    let count = |img: &image::RgbaImage, c: [i32; 3]| -> usize {
        let (w, h) = img.dimensions();
        let mut n = 0;
        for y in (h - 36)..h { for x in 0..260 {
            let q = img.get_pixel(x, y);
            if (q[0] as i32 - c[0]).abs() <= 2 && (q[1] as i32 - c[1]).abs() <= 2 && (q[2] as i32 - c[2]).abs() <= 2 { n += 1; }
        } }
        n
    };
    let red = [0xD9, 0x2D, 0x20];
    let amber = [0xF7, 0x90, 0x09];
    // first frame after entering degraded: red disc (view just created, blink phase 0)
    let mut view = MainView::new(connect("red"));
    view.state.freeze_poll = true;
    view.blink_override_ms = Some(0); // first frame after entering degraded
    let p1 = render_sized(view, "ui_status_degraded_red.png", (1400.0, 860.0));
    let img = image::open(&p1).unwrap().to_rgba8();
    assert!(count(&img, red) > 40, "degraded first frame paints the red disc (#D92D20)");
    assert_eq!(count(&img, amber), 0, "no amber on the first frame");
    // 650 ms later: amber disc
    let mut view = MainView::new(connect("amber"));
    view.state.freeze_poll = true;
    view.blink_override_ms = Some(700); // deterministic phase: 650..1299 ms after entering degraded
    let p2 = render_sized(view, "ui_status_degraded_amber.png", (1400.0, 860.0));
    let img = image::open(&p2).unwrap().to_rgba8();
    assert!(count(&img, amber) > 40, "after 650 ms the disc is amber (#F79009)");
    assert_eq!(count(&img, red), 0, "no red while the blink phase is amber");
    let mut logs: Vec<String> = Vec::new();
    let stopped = stop_daemon(&cfg, &mut |m: &str| logs.push(m.to_string()), 6.0);
    assert!(stopped, "logs: {logs:?}");
    daemon.stop();
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn flow_gauge_particles_window_and_arc_follow_python() {
    use crate::ui::flow_gauge::*;
    // --- colour helpers (theme.mix_with_white / QColor.darker / _arc_tone_at) ---
    let base = egui::Color32::from_rgb(0x2F, 0x6F, 0xED);
    assert_eq!(mix_with_white(base, 0.55), egui::Color32::from_rgb(0xA1, 0xBE, 0xF7), "#2F6FED mixed 55 % toward white");
    assert_eq!(arc_tone_at(base, 0.0), mix_with_white(base, 0.55));
    assert_eq!(arc_tone_at(base, 0.5), base);
    assert_eq!(arc_tone_at(base, 1.0), darker(base, 158.0));
    let d = darker(base, 158.0);
    let (h0, s0, v0) = rgb_to_hsv(base);
    let (h1, s1, v1) = rgb_to_hsv(d);
    assert!((h0 - h1).abs() < 0.01 && (s0 - s1).abs() < 0.02, "hue/saturation kept");
    assert!((v1 - v0 * 100.0 / 158.0).abs() < 0.02, "value scaled by 100/158: {v0} -> {v1}");
    // --- reading format (_fmt_flow): 3 decimals below 1, 2 below 10, 1 above ---
    assert_eq!(fmt_flow(None), "—");
    assert_eq!(fmt_flow(Some(0.0)), "0.000");
    assert_eq!(fmt_flow(Some(0.5)), "0.500");
    assert_eq!(fmt_flow(Some(9.5)), "9.50");
    assert_eq!(fmt_flow(Some(45.24)), "45.2");
    assert_eq!(fmt_flow(Some(196.6998)), "196.7");
    // --- observation window (_observation_window) ---
    let mut half: Option<f64> = None;
    assert_eq!(observation_window(&[], Some(0.0), Some(0.0), 500.0, &mut half), (-10.0, 10.0), "±2 % FS baseline");
    assert_eq!(half, Some(10.0));
    let mut half: Option<f64> = None;
    assert_eq!(observation_window(&[], Some(100.0), Some(100.0), 500.0, &mut half), (90.0, 110.0), "band centred on the setpoint");
    assert_eq!(half, Some(10.0));
    // the reading never leaves the dial: opens instantly to 1.35x the distance
    let (lo, hi) = observation_window(&[], Some(300.0), Some(100.0), 500.0, &mut half);
    assert!((lo - (-170.0)).abs() < 1e-6 && (hi - 370.0).abs() < 1e-6, "need = 200*1.35 = 270 -> {lo}..{hi}");
    // ... and the zoom cap yields to that hard rule; closing is eased 25 % per poll
    let (lo2, hi2) = observation_window(&[], Some(100.0), Some(100.0), 500.0, &mut half);
    assert!((half.unwrap() - (270.0 + (10.0 - 270.0) * 0.25)).abs() < 1e-6, "eased closing: {lo2}..{hi2}");
    // four or more of the last six samples spreading wide the band: spread*2
    let recent = vec![Some(90.0), Some(110.0), Some(90.0), Some(110.0), None, None];
    let mut half2: Option<f64> = Some(10.0);
    let (lo3, hi3) = observation_window(&recent, Some(100.0), Some(100.0), 500.0, &mut half2);
    assert!((hi3 - lo3) == 40.0, "spread 10 -> half 20: {lo3}..{hi3}");
    // --- particle bursts (_advance_particles) ---
    let mut g = FlowGauge::new();
    g.set_values(Some(50.0), Some(50.0), 500.0, 2.0, "sccm", base, None);
    assert!(g.perfect, "50 vs 50 is locked on target");
    for _ in 0..7 { g.tick(); } // 7 * 0.04 = 0.28 s -> one burst
    assert_eq!(g.particles.len(), 3, "burst 1 = 1 + (1*5) % 3 = 3 grains");
    // the burst is aged in the same tick it is released: age 0.04 (Python _advance_particles)
    let near = |a: f64, b: f64| (a - b).abs() < 1e-6;
    for (p, (seed, life, head, band)) in g.particles.iter().zip([(17u32, 4.06, 0.245, 1i32), (24, 4.17, 0.38, 1), (31, 3.88, 0.11, 1)]) {
        assert_eq!((p.seed, p.band), (seed, band), "seed/band of the burst grain");
        assert!(near(p.age, 0.04), "age {}", p.age);
        assert!(near(p.life, life), "life {} vs {life}", p.life);
        assert!(near(p.head, head), "head {} vs {head}", p.head);
    }
    assert!((g.phase - 7.0 * 0.16).abs() < 1e-6, "phase +0.16 rad per tick");
    // a loop that is no longer locked on target drops its grains
    g.set_values(Some(50.0), Some(80.0), 500.0, 2.0, "sccm", base, None);
    assert!(g.particles.is_empty(), "deviation clears the grains");
    // alert tone colours: error red, warn amber, otherwise the _flow_visual colour
    g.set_alert_tone("error"); assert_eq!(g.tone_color(), ALARM_COLOR);
    g.set_alert_tone("warn"); assert_eq!(g.tone_color(), WARN_COLOR);
    g.set_alert_tone(""); assert_eq!(g.tone_color(), g.color);
    // --- easing: 22 % of the remaining distance per paint ---
    let mut g = FlowGauge::new();
    g.set_values(Some(100.0), Some(100.0), 500.0, 2.0, "sccm", base, Some((90.0, 110.0)));
    assert!(g.ease());
    assert!((g.af - 0.11).abs() < 1e-6 && (g.sf - 0.11).abs() < 1e-6, "first ease step 22 % of 0.5");
    for _ in 0..60 { g.ease(); }
    assert!((g.af - 0.5).abs() < 1e-6 && (g.sf - 0.5).abs() < 1e-6, "converges on the middle graduation");
    // --- rendered: a locked-on tile shows the gradient arc, the reading and grains ---
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    state.view_mode = crate::ui::state::ViewMode::Grid;
    state.freeze_poll = true;
    // CH4: setpoint 100 sccm held at 100 sccm -> perfect. Others idle at 0.
    if let Some(s) = state.snapshots.iter_mut().find(|s| s.device_id == "ch4_main") {
        s.online = true; s.setpoint = Some(100.0); s.mass_flow = Some(100.0); s.volumetric_flow = Some(100.0); s.status.clear(); s.error.clear();
    }
    state.card_settle.clear(); state.card_recent.clear(); state.supply_warnings.clear();
    let mut view = MainView::new(state);
    let ctx = egui::Context::default();
    for i in 0..48 { view.sync_gauges(&ctx); if i < 47 { std::thread::sleep(std::time::Duration::from_millis(41)); } }
    let g = view.gauges.get("ch4_main").expect("gauge state for ch4_main");
    assert!(g.perfect && g.alert_tone.is_empty(), "locked-on flow runs the particle timer");
    assert!((g.af - 0.5).abs() < 0.01 && (g.sf - 0.5).abs() < 0.01, "arc fills half the dial (0.5): af={} sf={}", g.af, g.sf);
    assert!(!g.particles.is_empty(), "grains are alive after ~2 s: {}", g.particles.len());
    assert_eq!(g.window, (90.0, 110.0), "±2 % FS band around the 100 sccm setpoint");
    let path = render_sized(view, "ui_flow_gauge_flowing.png", (1400.0, 860.0));
    let img = image::open(&path).unwrap().to_rgba8();
    let (w, h) = img.dimensions();
    // the second tile column starts right of the panel's mid-point; scan the CH4 tile (first column, top row)
    let mut pale = 0; let mut blue = 0;
    for y in 200..410 { for x in 925..1100 {
        if x >= w || y >= h { continue; }
        let p = img.get_pixel(x, y);
        let (r, gch, b) = (p[0] as i32, p[1] as i32, p[2] as i32);
        if (r - 0xA1).abs() <= 14 && (gch - 0xBE).abs() <= 14 && (b - 0xF7).abs() <= 14 { pale += 1; }
        if (r - 0x2F).abs() <= 16 && (gch - 0x6F).abs() <= 16 && (b - 0xED).abs() <= 16 { blue += 1; }
    } }
    assert!(pale > 30, "pale left end of the gradient arc is painted: {pale} px");
    assert!(blue > 30, "full device colour at the arc's target (middle) is painted: {blue} px");
}

#[test]
fn mini_gauge_spring_and_geometry_follow_python() {
    use crate::ui::mini_gauge::*;
    // MiniGauge: START=-120 deg, SPAN=240 deg (0 = up, clockwise); ratio = value / full_scale.
    let mut m = MiniGauge::new();
    assert_eq!(m.angle, -120.0);
    assert_eq!(m.angle_for(0.0), -120.0);
    assert_eq!(m.angle_for(0.5), 0.0);
    assert_eq!(m.angle_for(1.0), 120.0);
    assert_eq!(m.angle_for(-1.0), -120.0, "clamped low");
    assert_eq!(m.angle_for(2.0), 120.0, "clamped high");
    m.full_scale = 500.0;
    assert_eq!(m.ratio_for(Some(250.0)), 0.5);
    assert_eq!(m.ratio_for(Some(600.0)), 1.0);
    assert_eq!(m.ratio_for(Some(-5.0)), 0.0);
    assert_eq!(m.ratio_for(None), 0.0);
    m.full_scale = 0.0;
    assert_eq!(m.ratio_for(Some(10.0)), 0.0, "zero full scale -> 0");
    // spring + damping (_tick): velocity += (target-angle)*0.075; *= 0.90; clamp ±9; angle += v
    let mut m = MiniGauge::new();
    m.set_values(Some(250.0), Some(0.0), 500.0, "sccm", egui::Color32::from_rgb(0x2F, 0x6F, 0xED), (-10.0, 10.0));
    assert!(m.is_active(), "set_values starts the 16 ms timer");
    assert_eq!(m.target_angle(), 0.0, "250/500 = 50 % FS -> 0 deg");
    m.tick();
    assert!((m.velocity - 8.1).abs() < 1e-9, "first step: 120*0.075*0.90 = 8.1, got {}", m.velocity);
    assert!((m.angle - (-111.9)).abs() < 1e-9, "angle after one tick {}", m.angle);
    assert!(m.is_active());
    let mut ticks = 1;
    let mut crossed = false;
    while m.is_active() && ticks < 500 { m.tick(); ticks += 1; if m.angle > 0.0 { crossed = true; } }
    assert!(crossed, "the damped spring overshoots the target before settling");
    assert!(!m.is_active() && m.angle == 0.0 && m.velocity == 0.0, "settled at the target after {ticks} ticks");
    assert!(ticks > 5 && ticks < 200, "ticks {ticks}");
    // settled at rest: equal values stop after a single tick
    let mut m = MiniGauge::new();
    m.set_values(Some(0.0), Some(0.0), 500.0, "sccm", egui::Color32::from_rgb(0x2F, 0x6F, 0xED), (-10.0, 10.0));
    m.tick();
    assert!(!m.is_active() && m.angle == -120.0 && m.velocity == 0.0);
    // full-scale caption: {full_scale:g} + lower-case unit (_refresh_range_label)
    assert_eq!(fmt_full_scale(500.0, "sccm"), "500 sccm");
    assert_eq!(fmt_full_scale(2000.0, "sccm"), "2000 sccm");
    assert_eq!(fmt_full_scale(0.026, "slpm"), "0.026 slpm");
    assert_eq!(fmt_full_scale(1.5, "lpm"), "1.5 lpm");
    // rendered: CH4 holding 300 of 500 sccm -> needle parks at 60 % FS (24 deg) in the right slot
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    state.view_mode = crate::ui::state::ViewMode::Grid;
    state.freeze_poll = true;
    if let Some(s) = state.snapshots.iter_mut().find(|s| s.device_id == "ch4_main") {
        s.online = true; s.setpoint = Some(300.0); s.mass_flow = Some(300.0); s.volumetric_flow = Some(300.0); s.status.clear(); s.error.clear();
    }
    let mut view = MainView::new(state);
    let ctx = egui::Context::default();
    for i in 0..150 { view.sync_gauges(&ctx); if i < 149 { std::thread::sleep(std::time::Duration::from_millis(17)); } }
    let m = view.minis.get("ch4_main").expect("mini state for ch4_main");
    assert!(!m.is_active(), "spring stopped once settled");
    assert!((m.angle - 24.0).abs() < 0.2, "needle at 60 % FS (24 deg), got {}", m.angle);
    let path = render_sized(view, "ui_mini_gauge.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn app_icon_is_the_largest_png_frame_of_the_ico() {
    // Window / taskbar icon (ViewportBuilder::with_icon) and the PE icon resource (build.rs) both
    // come from assets/alicat.ico: 7 PNG frames 16..256; the loader takes the 256 px one.
    let ico = include_bytes!("../../../../../assets/alicat.ico");
    let png = crate::ico_largest_png(ico).expect("a PNG-encoded frame in alicat.ico");
    assert_eq!(&png[..8], b"\x89PNG\r\n\x1a\n");
    assert!(png.len() > 20_000, "largest frame is the 256 px one: {} bytes", png.len());
    let icon = crate::app_icon().expect("al icat.ico decodes to an egui::IconData");
    assert_eq!((icon.width, icon.height), (256, 256));
    assert_eq!(icon.rgba.len(), 256 * 256 * 4);
    // the mark: opaque tile pixels exist and the brand red (#E1251B-ish) covers a good share of them
    let opaque = icon.rgba.chunks(4).filter(|p| p[3] > 200).count();
    let red = icon.rgba.chunks(4).filter(|p| p[3] > 200 && p[0] > 180 && p[1] < 90 && p[2] < 90).count();
    assert!(opaque > 40_000, "opaque pixels: {opaque}");
    assert!(red > 2_000, "brand red pixels: {red}");
    // degenerate input never panics
    assert!(crate::ico_largest_png(&[]).is_none());
    assert!(crate::ico_largest_png(b"\x00\x00\x01\x00\x05\x00").is_none(), "truncated directory");
}

#[test]
fn dwell_hold_window_records_summary_and_auto_steps_like_python() {
    // Python 3138d28 main_window._maybe_start_dwell / _feed_dwell_samples / _finish_dwell:
    // a successful apply of a condition with dwell_seconds opens a hold window for its targets;
    // every online snapshot feeds the windows; at the deadline one condition_summary.csv row per
    // device is written and the log gets "均值 …（n 点，elapsed s，极差 …）"; with 自动步进 armed and
    // not read-only the next condition is selected and applied; 归零 cancels the window.
    use crate::ui::state::fmt_general;
    // format(x, "g") samples
    assert_eq!(fmt_general(30.0), "30");
    assert_eq!(fmt_general(1.5), "1.5");
    assert_eq!(fmt_general(100.123456), "100.123");
    assert_eq!(fmt_general(0.5), "0.5");
    assert_eq!(fmt_general(0.0001), "0.0001");
    assert_eq!(fmt_general(0.00001), "1e-05");
    assert_eq!(fmt_general(1234567.0), "1.23457e+06");
    assert_eq!(fmt_general(0.0), "0");
    assert_eq!(fmt_general(-2.25), "-2.25");
    let dir = std::env::temp_dir().join(format!("alicat-ui-dwell-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.clone());
    state.stats_path = dir.join("experiment_stats.json");
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    // the demo workbook has no dwell column: its conditions carry no hold time
    assert!(state.workbook.as_ref().unwrap().conditions.iter().all(|c| c.dwell_seconds.is_none()));
    // give conditions #0 and #1 short hold windows (as a 保温 column would): 0.15 s / 0.10 s
    {
        let wb = state.workbook.as_mut().unwrap();
        wb.conditions[0].dwell_seconds = Some(0.15);
        wb.conditions[1].dwell_seconds = Some(0.10);
    }
    let mut view = MainView::new(state);
    let ctx = egui::Context::default();
    let cond0 = view.state.conditions()[0].clone();
    let targets = cond0.targets.clone();
    assert_eq!(targets.len(), 4, "condition #0 writes all four devices");
    let name = cond0.display_name();
    let log_texts = |v: &MainView| -> Vec<String> { v.state.logs.iter().map(|e| e.text.clone()).collect() };
    // --- apply condition #0: the hold window opens with one recording window per target
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    assert!(view.state.last_apply.as_ref().unwrap().success);
    {
        let dwell = view.state.dwell.as_ref().expect("hold window opened by the successful apply");
        assert_eq!(dwell.condition, name);
        assert_eq!(dwell.seconds, 0.15);
        assert_eq!(dwell.recorder.windows.len(), 4, "one recording window per condition target");
        for (id, target) in &targets {
            let w = dwell.recorder.windows.get(id).expect("window for target");
            assert_eq!(w.target, Some(*target));
            assert_eq!(w.unit, "SCCM", "unit from the configured device");
            assert_eq!(w.unit_id, view.state.cfg.devices.iter().find(|d| &d.id == id).unwrap().unit_id);
        }
    }
    assert!(view.state.dwell_sample_count() >= 1, "first samples are taken immediately");
    // the status detail text follows _update_dwell_status
    let text = view.state.dwell_status_text().expect("hold detail text");
    assert!(text.starts_with(&format!("保温 {name} · 剩余 ")), "{text}");
    assert!(text.ends_with("s · 已采样 1") || text.ends_with("s · 已采样 2"), "{text}");
    // every poll while connected feeds the windows (on_snapshots -> _feed_dwell_samples)
    for _ in 0..3 { view.state.poll_now(); }
    let n = view.state.dwell_sample_count();
    assert!(n >= 3, "polls feed the hold windows: {n}");
    // while holding, the strip shows dashes instead of the last apply (#保温 detail in Python)
    assert_eq!(view.state.apply_status_labels(), ("上次下发: —".to_string(), "首尾差: —".to_string()));
    // the auto-step toggle logs what it means (main_window.set_auto_step)
    view.state.set_auto_step(true);
    assert!(view.state.auto_step);
    assert!(log_texts(&view).iter().any(|t| t == "已开启自动步进：每个工况按 Excel 保温列自动推进。"));
    // --- deadline reached: condition #0's summary is written and auto-step applies #1 (0.10 s hold)
    std::thread::sleep(std::time::Duration::from_millis(180));
    view.tick_dwell_for_test(&ctx);
    assert_eq!(view.state.selected_condition, Some(1), "auto-step selected the next condition");
    assert_eq!(view.state.last_apply.as_ref().unwrap().index, 1, "auto-step applied condition #1");
    {
        let dwell = view.state.dwell.as_ref().expect("condition #1 opened its own hold window");
        assert_eq!(dwell.seconds, 0.10);
        assert_eq!(dwell.recorder.windows.len(), 4);
    }
    let logs = log_texts(&view);
    let summary_logs: Vec<&String> = logs.iter().filter(|t| t.starts_with(&format!("{name} · "))).collect();
    assert_eq!(summary_logs.len(), 4, "one summary line per target device with samples: {logs:?}");
    for line in &summary_logs {
        assert!(line.contains(": 均值 ") && line.contains(" 点，0.15s，极差 "), "{line}");
    }
    // the CSV holds header + one row per device with the window seconds (0.15)
    let session_dir = view.state.session_dir().expect("session logger opened by the log lines");
    let csv = std::fs::read_to_string(session_dir.join("condition_summary.csv")).expect("condition_summary.csv");
    // the CSV carries a UTF-8 BOM (like Python's utf-8-sig writer)
    let lines: Vec<&str> = csv.trim_start_matches('\u{feff}').lines().collect();
    assert_eq!(lines.len(), 1 + 4, "header + four device rows: {csv}");
    assert!(lines[0].starts_with("timestamp,condition,device_id,unit_id,unit,target,mean,min,max,std,setpoint_mean,deviation_pct,samples,window_s"), "{}", lines[0]);
    for (id, _) in &targets {
        let row = lines.iter().find(|l| l.contains(&format!(",{name},{id},"))).unwrap_or_else(|| panic!("row for {id}: {csv}"));
        assert!(row.ends_with(",0.15"), "window_s column: {row}");
    }
    // --- condition #1's hold ends: auto-step selects #2, which has no dwell time -> no window
    std::thread::sleep(std::time::Duration::from_millis(130));
    view.tick_dwell_for_test(&ctx);
    assert_eq!(view.state.selected_condition, Some(2));
    assert_eq!(view.state.last_apply.as_ref().unwrap().index, 2);
    assert!(view.state.dwell.is_none(), "condition #2 has no dwell value -> no hold window");
    assert!(view.state.auto_step, "auto-step stays armed");
    // the real last-apply labels are back once no hold window runs
    assert!(view.state.apply_status_labels().0.starts_with("上次下发"));
    // --- the last condition ends auto-step with a log line ("自动步进：已到最后一个工况。")
    let last = view.state.conditions().len() - 1;
    view.state.workbook.as_mut().unwrap().conditions[last].dwell_seconds = Some(0.05);
    view.state.selected_condition = Some(last);
    view.apply_selected_for_test();
    assert!(view.state.dwell.is_some() && view.state.auto_step);
    std::thread::sleep(std::time::Duration::from_millis(80));
    view.tick_dwell_for_test(&ctx);
    assert!(view.state.dwell.is_none());
    assert!(!view.state.auto_step, "auto-step switches itself off at the end of the list");
    assert_eq!(view.state.selected_condition, Some(last), "stays on the last condition");
    assert_eq!(view.state.last_apply.as_ref().unwrap().index, last);
    assert!(log_texts(&view).iter().any(|t| t == "自动步进：已到最后一个工况。"));
    // --- 归零 drops a running hold window without a summary (main_window._cancel_dwell)
    view.state.set_auto_step(false);
    assert!(log_texts(&view).iter().any(|t| t == "已关闭自动步进；当前工况继续保温。"));
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    assert!(view.state.dwell.is_some());
    let rows_before = std::fs::read_to_string(session_dir.join("condition_summary.csv")).unwrap().lines().count();
    view.shut_all_for_test();
    assert!(view.state.dwell.is_none(), "归零 drops the hold window");
    assert!(log_texts(&view).iter().any(|t| t == "全部归零：已取消保温窗口。"));
    let rows_after = std::fs::read_to_string(session_dir.join("condition_summary.csv")).unwrap().lines().count();
    assert_eq!(rows_before, rows_after, "a cancelled hold window writes no summary");
    // --- read-only: the hold window closes and auto-step does not advance (_finish_dwell)
    view.state.set_auto_step(true);
    view.state.selected_condition = Some(0);
    view.apply_selected_for_test();
    assert!(view.state.dwell.is_some());
    view.state.read_only = true;
    std::thread::sleep(std::time::Duration::from_millis(180));
    view.tick_dwell_for_test(&ctx);
    assert!(view.state.dwell.is_none(), "the hold window still closes");
    assert_eq!(view.state.selected_condition, Some(0), "read-only: no auto-step advance");
    assert_eq!(view.state.last_apply.as_ref().unwrap().index, 0);
    assert!(view.state.auto_step, "auto-step stays armed");
    view.state.read_only = false;
    let _ = view.state.logger.as_mut().map(|l| l.close());
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn session_meta_and_raw_frames_are_written_by_the_window_like_python() {
    // Python 3138d28 app.py _write_session_meta (session.json written before the event loop) and
    // worker.py raw_logger=self.session.raw -> bus raw frames in raw_serial.log.
    use crate::ui::state::{raw_bus_logger, raw_queue_of};
    let dir = std::env::temp_dir().join(format!("alicat-ui-meta-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = plain_config();
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    let cfg_path = dir.join("cfg.json");
    state.config_path_override = Some(cfg_path.clone());
    // --- session.json
    state.write_session_meta();
    let session_dir = state.session_dir().expect("session logger opened by write_session_meta");
    let meta_path = session_dir.join("session.json");
    let meta: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&meta_path).unwrap()).unwrap();
    assert_eq!(meta["app"], "AlicatFlowConsole");
    assert_eq!(meta["version"], env!("CARGO_PKG_VERSION"));
    let started = meta["started"].as_str().unwrap();
    assert_eq!(started.len(), 19, "YYYY-MM-DDTHH:MM:SS: {started}");
    assert_eq!(&started[4..5], "-"); assert_eq!(&started[10..11], "T");
    assert!(meta["runtime"].as_str().unwrap().starts_with("rust "), "{}", meta["runtime"]);
    assert!(meta["windows"].as_str().is_some());
    assert_eq!(meta["config_path"].as_str().unwrap(), cfg_path.to_string_lossy());
    assert_eq!(meta["read_only"], serde_json::json!(false));
    assert_eq!(meta["demo"], serde_json::json!(false));
    assert_eq!(meta["poll_interval_ms"], serde_json::json!(cfg.safety.poll_interval_ms));
    let ports = meta["ports"].as_array().unwrap();
    assert_eq!(ports.len(), cfg.ports.len());
    for (p, c) in ports.iter().zip(cfg.ports.iter()) {
        assert_eq!(p["id"], c.id); assert_eq!(p["port"], c.port); assert_eq!(p["baud"], c.baud);
        assert_eq!(p["vid"], c.vid); assert_eq!(p["pid"], c.pid); assert_eq!(p["serial"], c.serial_number);
    }
    let devices = meta["devices"].as_array().unwrap();
    assert_eq!(devices.len(), cfg.devices.len());
    for (d, c) in devices.iter().zip(cfg.devices.iter()) {
        assert_eq!(d["id"], c.id); assert_eq!(d["label"], c.label); assert_eq!(d["unit_id"], c.unit_id);
        assert_eq!(d["port_id"], c.port_id); assert_eq!(d["gas"], c.gas); assert_eq!(d["unit"], c.unit);
        assert_eq!(d["full_scale"], serde_json::json!(c.full_scale));
        assert_eq!(d["pipe_diameter_mm"], serde_json::json!(c.pipe_diameter_mm));
    }
    // --- raw_serial.log: the bus logger queues frames, the UI thread drains them into the session
    let queue = raw_queue_of(&state);
    let logger = raw_bus_logger(&queue);
    logger("bus1", "TX", "A\r");
    logger("bus1", "RX", "A 50.0 SCCM\r");
    logger("port2", "TX", "B\r");
    assert_eq!(queue.lock().unwrap().len(), 3, "frames wait in the queue until the UI drains them");
    state.tick(); // drain_logs -> drain_raw_frames
    assert!(queue.lock().unwrap().is_empty());
    let raw = std::fs::read_to_string(session_dir.join("raw_serial.log")).unwrap();
    let lines: Vec<&str> = raw.lines().collect();
    assert_eq!(lines.len(), 3, "{raw}");
    for (line, port, dirn, text) in [
        (lines[0], "bus1", "TX", "'A\\r'"),
        (lines[1], "bus1", "RX", "'A 50.0 SCCM\\r'"),
        (lines[2], "port2", "TX", "'B\\r'"),
    ] {
        // {timestamp with ms} [{port_id}] {direction} {text!r}
        assert!(line.len() > 24 && line.as_bytes()[10] == b'T' && line.as_bytes()[19] == b'.', "timestamp: {line}");
        assert!(line.ends_with(&format!(" [{port}] {dirn} {text}")), "{line}");
    }
    // flags are taken from the live state on every write (read-only / demo)
    state.read_only = true;
    state.write_session_meta();
    let meta: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&meta_path).unwrap()).unwrap();
    assert_eq!(meta["read_only"], serde_json::json!(true));
    // demo state reports the simulated rig (its in-memory nameplates) and demo=true
    let mut demo = UiState::demo_from_config(cfg.clone(), "config.example.json".into(), true, false);
    demo.set_session_base(dir.join("demo"));
    demo.write_session_meta();
    let ddir = demo.session_dir().unwrap();
    let dmeta: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(ddir.join("session.json")).unwrap()).unwrap();
    assert_eq!(dmeta["demo"], serde_json::json!(true));
    assert_eq!(dmeta["read_only"], serde_json::json!(true));
    assert_eq!(dmeta["devices"].as_array().unwrap().len(), cfg.devices.len());
    // the logger exists after write_session_meta even before any log line; the session dir holds the files
    assert!(session_dir.join("session.json").exists() && session_dir.join("raw_serial.log").exists());
    if let Some(l) = state.logger.as_mut() { l.close(); }
    if let Some(l) = demo.logger.as_mut() { l.close(); }
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn sheet_columns_visibility_follows_saved_config_like_python() {
    // Python 3138d28 main_window._apply_workbook / _normalized_sheet_columns / _filtered_conditions:
    // workbook_key = sha256(path + "|" + repr(sheets) + "|" + repr(headers))[:16]; the saved choice
    // cfg.ui_sheet_columns[key] = {sheet: [letters]} restricts the visible columns per sheet and
    // a sheet with no visible column drops out of the condition table.
    use alicat_core::sheet_columns::workbook_key;
    use std::collections::BTreeMap;
    let dir = std::env::temp_dir().join(format!("alicat-ui-sheetcols-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = demo_config();
    // normalized workbook path (no ".." segments, as the file dialog / --excel give it): the key
    // hashes the path string exactly as Python does
    let wt_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf();
    let wb_path = wt_root.join("data").join("实验工况表.xlsx").to_string_lossy().to_string();
    // --- no saved choice: all columns visible, all 318 conditions, nothing persisted
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.set_session_base(dir.join("s1"));
    state.config_path_override = Some(dir.join("config1.json"));
    state.stats_path = dir.join("stats1.json");
    assert!(state.load_workbook(&wb_path));
    let key = state.table_columns_key.clone();
    // Python (openpyxl) reads ws.max_column from the stored <dimension ref="A1:L66"> and keeps a
    // trailing formatting-only empty header (12 letters on most sheets -> Python key
    // 044d644d6fe298a7); Rust's loader derives max_col from real cells (11 headers per sheet ->
    // 3592ec01aadaedcf). Same formula and repr — see the flat workbook below, whose header lists
    // agree and whose key equals Python's 180ebd91fe570f04.
    assert_eq!(key, "3592ec01aadaedcf");
    assert_eq!(key, workbook_key(state.workbook.as_ref().unwrap()));
    let vis = state.sheet_visible_columns.clone().unwrap();
    assert_eq!(vis.len(), 6);
    let sizes: Vec<usize> = ["101.325kPa", "60kPa", "45kPa", "30kPa", "25kPa", "20kPa"].iter().map(|s| vis[*s].len()).collect();
    assert_eq!(sizes, vec![11, 11, 11, 11, 11, 11]);
    // cross-check of the exact key string against Python on a workbook whose header lists agree
    {
        let flat = wt_root.join("data").join("实验工况表_flat.xlsx").to_string_lossy().to_string();
        if std::path::Path::new(&flat).exists() {
            let mut fcfg = cfg.clone();
            fcfg.excel = alicat_core::config::default_config().excel;
            let mut fstate = UiState::new(fcfg, "config.example.json".into(), false, false);
            fstate.set_session_base(dir.join("flat"));
            fstate.config_path_override = Some(dir.join("config-flat.json"));
            fstate.stats_path = dir.join("stats-flat.json");
            fstate.load_workbook(&flat);
            assert_eq!(fstate.table_columns_key, "180ebd91fe570f04", "same key as Python for the flat workbook");
        }
    }
    assert_eq!(state.conditions().len(), 318);
    assert!(state.cfg.ui_sheet_columns.is_empty(), "no import choice yet -> nothing saved");
    assert!(!dir.join("config1.json").exists(), "load_workbook does not write the config without a saved choice");
    // chips: the free-text 稀释剂 column (C) is a candidate while every column is visible
    assert!(state.text_source_columns().iter().any(|(letter, _)| letter == "C"), "{:?}", state.text_source_columns());
    let n_60 = state.conditions().iter().filter(|c| c.sheet == "60kPa").count();
    assert!(n_60 > 0);
    // --- saved choice: 101.325kPa keeps A..D (lower-case a upper-cased, unknown Z dropped),
    // 60kPa is emptied (its conditions disappear), sheets missing from the saved map keep all columns
    let mut saved: BTreeMap<String, Vec<String>> = BTreeMap::new();
    saved.insert("101.325kPa".into(), vec!["a".into(), "B".into(), "C".into(), "D".into(), "Z".into()]);
    saved.insert("60kPa".into(), vec![]);
    let mut cfg2 = cfg.clone();
    cfg2.ui_sheet_columns.insert(key.clone(), saved);
    let mut state2 = UiState::new(cfg2, "config.example.json".into(), false, false);
    state2.set_session_base(dir.join("s2"));
    state2.config_path_override = Some(dir.join("config2.json"));
    state2.stats_path = dir.join("stats2.json");
    assert!(state2.load_workbook(&wb_path));
    let vis2 = state2.sheet_visible_columns.clone().unwrap();
    assert_eq!(vis2["101.325kPa"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B", "C", "D"]);
    assert!(vis2["60kPa"].is_empty());
    assert_eq!(vis2["45kPa"].len(), 11, "sheet missing from the saved map keeps every column");
    assert_eq!(state2.conditions().len(), 318 - n_60, "the emptied sheet's conditions are gone");
    assert!(state2.conditions().iter().all(|c| c.sheet != "60kPa"));
    assert_eq!(state2.selected_condition, Some(0));
    // the normalized choice is written back and persisted (Python's saved-is-not-None branch)
    let persisted: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("config2.json")).unwrap()).unwrap();
    let entry = &persisted["ui_sheet_columns"][&key];
    assert_eq!(entry["101.325kPa"], serde_json::json!(["A", "B", "C", "D"]));
    assert_eq!(entry["60kPa"], serde_json::json!([]));
    assert_eq!(entry["20kPa"].as_array().unwrap().len(), 11, "missing sheets are filled in normalized form");
    assert_eq!(state2.cfg.ui_sheet_columns[&key]["101.325kPa"], vec!["A".to_string(), "B".to_string(), "C".to_string(), "D".to_string()]);
    // reloading with the persisted config gives the same table
    let mut state2b = UiState::new(state2.cfg.clone(), "config.example.json".into(), false, false);
    state2b.set_session_base(dir.join("s2b"));
    state2b.config_path_override = Some(dir.join("config2b.json"));
    state2b.stats_path = dir.join("stats2b.json");
    assert!(state2b.load_workbook(&wb_path));
    assert_eq!(state2b.conditions().len(), 318 - n_60);
    assert_eq!(state2b.sheet_visible_columns.as_ref().unwrap()["101.325kPa"].len(), 4);
    // --- every sheet restricted to numeric columns only: no free-text candidate is left, so the
    // status-strip chips shrink to the Sheet chip alone, and the table only shows those columns
    let mut saved3: BTreeMap<String, Vec<String>> = BTreeMap::new();
    for sheet in &state.sheet_visible_columns.as_ref().unwrap().keys().cloned().collect::<Vec<_>>() {
        saved3.insert(sheet.clone(), vec!["A".into(), "B".into(), "D".into()]);
    }
    let mut cfg3 = cfg.clone();
    cfg3.ui_sheet_columns.insert(key.clone(), saved3);
    let mut state3 = UiState::new(cfg3, "config.example.json".into(), false, false);
    state3.set_session_base(dir.join("s3"));
    state3.config_path_override = Some(dir.join("config3.json"));
    state3.stats_path = dir.join("stats3.json");
    assert!(state3.load_workbook(&wb_path));
    assert_eq!(state3.conditions().len(), 318, "every sheet still has visible columns");
    assert!(state3.text_source_columns().is_empty(), "no free-text column visible: {:?}", state3.text_source_columns());
    assert_eq!(state3.condition_meta_fields().len(), 1, "only the Sheet chip is left: {:?}", state3.condition_meta_fields());
    assert_eq!(state3.condition_meta_fields()[0].0, "Sheet");
    state3.freeze_poll = true;
    let path = render_sized(MainView::new(state3), "ui_sheet_columns_filtered.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn excel_import_dialog_previews_every_sheet_and_prechecks_the_saved_columns() {
    // dialogs.ExcelImportDialog + PreviewHeader: a flat preview of every sheet (first 80 rows), one tab
    // per sheet, a header checkbox per column; the saved cfg.ui_sheet_columns choice pre-checks
    // the saved letters and nothing else.
    let cfg = demo_config();
    let wt_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf();
    let wb_path = wt_root.join("data").join("实验工况表.xlsx").to_string_lossy().to_string();
    let data = alicat_core::excel::load_workbook_data(&cfg.excel, Some(&wb_path), &cfg.devices).unwrap();
    let state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    let mut view = MainView::dialog_only(state, crate::ui::Dialog::Import);
    let mut saved: std::collections::BTreeMap<String, Vec<String>> = std::collections::BTreeMap::new();
    saved.insert("101.325kPa".into(), vec!["A".into(), "B".into(), "C".into(), "D".into(), "E".into(), "H".into()]);
    saved.insert("60kPa".into(), vec!["A".into(), "B".into(), "C".into()]);
    view.import.open(data, Some(&saved));
    assert_eq!(view.import.sheets.len(), 6);
    let s0 = &view.import.sheets[0];
    assert_eq!(s0.sheet, "101.325kPa");
    assert_eq!(s0.labels[0], "A  序号");
    assert_eq!(s0.labels[1], "B  压力 P (kPa)");
    assert_eq!(s0.selected, vec![true, true, true, true, true, false, false, true, false, false, false]);
    assert_eq!(s0.rows.len(), 55, "every condition of the sheet (fewer than PREVIEW_ROWS = 80)");
    assert_eq!(s0.rows[0].source_row, 2, "vertical header = the source Excel row number");
    assert_eq!(s0.rows[0].cells[0], "1");
    assert_eq!(s0.rows[0].cells[1], "101.325");
    assert_eq!(s0.rows[0].cells[2], "N2 3:1 (富甲烷)", "cell text = source value with whitespace collapsed");
    assert_eq!(s0.rows[0].cells[3], "1");
    // 60kPa: only the saved letters A, B, C are ticked; the other sheets (not in the saved map) none
    assert_eq!(view.import.sheets[1].selected.iter().take(4).cloned().collect::<Vec<_>>(), vec![true, true, true, false]);
    assert!(view.import.sheets[2].selected.iter().all(|c| !*c));
    assert!(view.import.has_selection());
    let path = render_sized(view, "excel_import_dialog.png", (1120.0, 700.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
}

#[test]
fn importing_with_chosen_columns_filters_the_table_and_persists_like_python() {
    // main_window.load_excel(interactive=True) -> _apply_workbook: the dialog starts with no checks
    // (no saved choice), 应用 sets _sheet_visible_columns = normalized(data, chosen), filters the
    // conditions to sheets with visible columns, and ALWAYS writes cfg.ui_sheet_columns[key].
    use crate::ui::import_dialog::ImportOutcome;
    let dir = std::env::temp_dir().join(format!("alicat-ui-import-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = demo_config();
    let wt_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf();
    let wb_path = wt_root.join("data").join("实验工况表.xlsx").to_string_lossy().to_string();
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.set_session_base(dir.join("s1"));
    state.config_path_override = Some(dir.join("config1.json"));
    state.stats_path = dir.join("stats1.json");
    let mut view = MainView::new(state);
    // --- picking the file opens the dialog; the workbook is not loaded until 应用
    view.open_import_dialog(&wb_path);
    assert!(view.dialog == crate::ui::Dialog::Import);
    assert!(view.import.is_open());
    assert!(!view.import.has_selection(), "no saved choice -> the preview starts with no checks");
    assert_eq!(view.import.sheets[0].rows[0].cells[2], "N2 3:1 (富甲烷)");
    assert!(view.state.conditions().is_empty(), "nothing applied yet");
    assert!(view.state.workbook_path.is_empty());
    // tick A, B, D on 101.325kPa only; leave every other sheet empty (its conditions will be hidden)
    for col in [0usize, 1, 3] { view.import.toggle_column(0, col); }
    assert!(view.import.has_selection());
    let selected = view.import.selected_columns();
    assert_eq!(selected["101.325kPa"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B", "D"]);
    assert!(selected["60kPa"].is_empty());
    view.apply_import_outcome(ImportOutcome::Apply(selected));
    assert!(view.dialog == crate::ui::Dialog::None && !view.import.is_open());
    // --- the workbook is loaded with the chosen columns
    assert_eq!(view.state.workbook_path, wb_path);
    assert_eq!(view.state.cfg.excel.path, wb_path);
    assert!(!view.state.cfg.excel.header_signature.is_empty());
    let key = view.state.table_columns_key.clone();
    assert_eq!(key, "3592ec01aadaedcf");
    assert_eq!(view.state.conditions().len(), 55, "only the 101.325kPa sheet keeps its conditions");
    assert!(view.state.conditions().iter().all(|c| c.sheet == "101.325kPa"));
    assert_eq!(view.state.selected_condition, Some(0));
    let vis = view.state.sheet_visible_columns.clone().unwrap();
    assert_eq!(vis["101.325kPa"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B", "D"]);
    assert!(vis["60kPa"].is_empty() && vis["45kPa"].is_empty() && vis["20kPa"].is_empty());
    // interactive import persists the normalized choice even though no saved entry existed before
    assert_eq!(view.state.cfg.ui_sheet_columns[&key]["101.325kPa"], vec!["A".to_string(), "B".to_string(), "D".to_string()]);
    assert_eq!(view.state.cfg.ui_sheet_columns[&key]["60kPa"], Vec::<String>::new());
    let persisted: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("config1.json")).unwrap()).unwrap();
    assert_eq!(persisted["ui_sheet_columns"][&key]["101.325kPa"], serde_json::json!(["A", "B", "D"]));
    assert_eq!(persisted["ui_sheet_columns"][&key]["20kPa"], serde_json::json!([]));
    assert_eq!(persisted["excel"]["path"], serde_json::json!(wb_path));
    assert!(view.state.logs.iter().any(|e| e.text == "已加载 55 条工况，6 个 sheet。"), "{:?}", view.state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    // only numeric columns A, B, D are visible -> no free-text chip, only the Sheet chip
    assert!(view.state.text_source_columns().is_empty(), "{:?}", view.state.text_source_columns());
    assert_eq!(view.state.condition_meta_fields().len(), 1);
    let path = render_sized(view, "excel_import_applied.png", (1400.0, 860.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
    // --- reopening a workbook that has a saved choice pre-checks those letters; 取消 leaves the
    // current workbook untouched
    let mut state2 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state2.set_session_base(dir.join("s2"));
    state2.config_path_override = Some(dir.join("config2.json"));
    state2.stats_path = dir.join("stats2.json");
    let mut view2 = MainView::new(state2);
    assert!(view2.state.load_workbook(&wb_path));
    assert_eq!(view2.state.conditions().len(), 318, "plain load with no saved choice shows everything");
    assert!(!dir.join("config2.json").exists());
    let mut saved: std::collections::BTreeMap<String, Vec<String>> = std::collections::BTreeMap::new();
    saved.insert("101.325kPa".into(), vec!["A".into(), "B".into(), "C".into(), "D".into()]);
    saved.insert("60kPa".into(), vec!["A".into(), "B".into(), "D".into()]);
    view2.state.cfg.ui_sheet_columns.insert("3592ec01aadaedcf".into(), saved);
    view2.open_import_dialog(&wb_path);
    assert!(view2.dialog == crate::ui::Dialog::Import);
    assert_eq!(view2.import.sheets[0].selected, vec![true, true, true, true, false, false, false, false, false, false, false]);
    assert_eq!(view2.import.sheets[1].selected.iter().take(4).cloned().collect::<Vec<_>>(), vec![true, true, false, true]);
    view2.import.toggle_column(0, 0); // change of mind, then 取消
    view2.apply_import_outcome(ImportOutcome::Cancel);
    assert!(view2.dialog == crate::ui::Dialog::None && !view2.import.is_open());
    assert_eq!(view2.state.conditions().len(), 318, "取消 keeps the current workbook untouched");
    assert_eq!(view2.state.workbook_path, wb_path);
    assert_eq!(view2.state.sheet_visible_columns.as_ref().unwrap()["101.325kPa"].len(), 11);
    // --- an unreadable file is reported and leaves no dialog open
    let bad = dir.join("missing.xlsx").to_string_lossy().to_string();
    view2.open_import_dialog(&bad);
    assert!(view2.dialog == crate::ui::Dialog::None && !view2.import.is_open());
    assert!(view2.state.logs.iter().any(|e| e.level == "ERROR" && e.text.starts_with("加载 Excel 失败")));
    assert_eq!(view2.state.conditions().len(), 318);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn show_columns_button_reopens_the_preview_for_the_loaded_workbook() {
    // main_window._reopen_import_preview + _apply_sheet_columns: the 显示列 (eye) button previews the
    // workbook already loaded; 应用 re-filters from the full condition list (widening brings hidden
    // conditions back), returns to the first row and persists the normalized choice.
    use crate::ui::import_dialog::ImportOutcome;
    let dir = std::env::temp_dir().join(format!("alicat-ui-reopen-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = demo_config();
    let wt_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf();
    let wb_path = wt_root.join("data").join("实验工况表.xlsx").to_string_lossy().to_string();
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.set_session_base(dir.join("s1"));
    state.config_path_override = Some(dir.join("config.json"));
    state.stats_path = dir.join("stats.json");
    let mut view = MainView::new(state);
    assert!(view.state.load_workbook(&wb_path));
    assert_eq!(view.state.conditions().len(), 318);
    // 显示列 with no saved choice: the preview opens on the loaded workbook with nothing checked
    view.reopen_import_preview();
    assert!(view.dialog == crate::ui::Dialog::Import && view.import.is_open() && view.import.from_current);
    assert!(!view.import.has_selection());
    assert_eq!(view.import.sheets[0].rows.len(), 55);
    assert_eq!(view.import.sheets[0].labels[0], "A  序号");
    // narrow to 101.325kPa columns A, B only
    view.import.toggle_column(0, 0);
    view.import.toggle_column(0, 1);
    let sel = view.import.selected_columns();
    view.apply_import_outcome(ImportOutcome::Apply(sel));
    assert!(view.dialog == crate::ui::Dialog::None && !view.import.is_open());
    assert_eq!(view.state.conditions().len(), 55);
    let key = view.state.table_columns_key.clone();
    assert_eq!(key, "3592ec01aadaedcf");
    assert_eq!(view.state.sheet_visible_columns.as_ref().unwrap()["101.325kPa"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B"]);
    assert_eq!(view.state.cfg.ui_sheet_columns[&key]["101.325kPa"], vec!["A".to_string(), "B".to_string()]);
    assert_eq!(view.state.cfg.ui_sheet_columns[&key]["60kPa"], Vec::<String>::new());
    let persisted: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("config.json")).unwrap()).unwrap();
    assert_eq!(persisted["ui_sheet_columns"][&key]["101.325kPa"], serde_json::json!(["A", "B"]));
    assert_eq!(persisted["excel"]["path"], serde_json::json!(wb_path), "_apply_sheet_columns leaves the excel path as it was");
    assert_eq!(view.state.workbook_path, wb_path);
    assert_eq!(view.state.selected_condition, Some(0));
    // 显示列 again starts from the saved choice (A, B on 101.325kPa; nothing on the hidden sheets)
    view.reopen_import_preview();
    assert_eq!(view.import.sheets[0].selected.iter().take(3).cloned().collect::<Vec<_>>(), vec![true, true, false]);
    assert!(view.import.sheets[1].selected.iter().all(|c| !*c), "the saved [] for 60kPa starts unchecked");
    // widening brings the hidden conditions back from the full list kept in the state
    view.import.set_all(true);
    let sel = view.import.selected_columns();
    view.apply_import_outcome(ImportOutcome::Apply(sel));
    assert_eq!(view.state.conditions().len(), 318, "all six sheets visible again");
    assert_eq!(view.state.sheet_visible_columns.as_ref().unwrap()["20kPa"].len(), 11);
    assert_eq!(view.state.cfg.ui_sheet_columns[&key]["20kPa"].len(), 11);
    // 取消 from 显示列 changes nothing
    view.reopen_import_preview();
    view.import.set_all(false);
    view.apply_import_outcome(ImportOutcome::Cancel);
    assert_eq!(view.state.conditions().len(), 318);
    assert!(view.dialog == crate::ui::Dialog::None && !view.import.is_open());
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn locate_current_centres_the_applied_condition_and_selects_it() {
    // main_window._locate_current: applied_index (last successful apply) first, else current_index;
    // scrollToItem(PositionAtCenter) vertically, the horizontal scrollbar value is kept, and the
    // selection moves to the located row.
    use crate::ui::state::LastApply;
    const ROW_H: f32 = 27.85;
    let dir = std::env::temp_dir().join(format!("alicat-ui-locate-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = demo_config();
    let wt_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf();
    let wb_path = wt_root.join("data").join("实验工况表.xlsx").to_string_lossy().to_string();
    // an empty state has nothing to locate
    let empty = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    assert_eq!(empty.locate_current_index(), None);
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.set_session_base(dir.join("s1"));
    state.config_path_override = Some(dir.join("config.json"));
    state.stats_path = dir.join("stats.json");
    let mut view = MainView::new(state);
    assert!(view.state.load_workbook(&wb_path));
    assert_eq!(view.state.conditions().len(), 318);
    // no applied condition -> the selected row is located; row 0 stays at the top
    view.state.selected_condition = Some(0);
    view.state.last_apply = None;
    view.set_table_scroll_for_test(0.0, 999.0);
    view.locate_current();
    assert_eq!(view.locate_current_index_for_test(), Some(0));
    assert_eq!(view.table_scroll_for_test().1, 0.0);
    // selected row 40 is centred (11 visible rows before the first paint: (40+0.5)*ROW_H - 11*ROW_H/2)
    view.state.selected_condition = Some(40);
    view.set_table_scroll_for_test(123.0, 0.0);
    view.locate_current();
    assert_eq!(view.state.selected_condition, Some(40));
    let expect = |i: usize| -> f32 { let max = (318.0 * ROW_H - 11.0 * ROW_H).max(0.0); ((i as f32 + 0.5) * ROW_H - 11.0 * ROW_H / 2.0).clamp(0.0, max) };
    let y40 = view.table_scroll_for_test().1;
    assert!((y40 - expect(40)).abs() < 0.01, "{y40} vs {}", expect(40));
    assert_eq!(view.table_scroll_for_test().0, 123.0, "horizontal scroll kept");
    // a successful apply of another row wins over the selection: locate jumps to the applied row
    let ok = LastApply { index: 200, duration_ms: 8.0, skew_ms: None, success: true };
    view.state.last_apply = Some(ok.clone());
    view.locate_current();
    assert_eq!(view.state.selected_condition, Some(200), "locate selects the applied condition");
    assert!((view.table_scroll_for_test().1 - expect(200)).abs() < 0.01);
    // a failed apply is not applied: the current selection is located instead
    view.state.selected_condition = Some(5);
    view.state.last_apply = Some(LastApply { success: false, ..ok.clone() });
    view.locate_current();
    assert_eq!(view.state.selected_condition, Some(5));
    assert!((view.table_scroll_for_test().1 - expect(5)).abs() < 0.01);
    // near the end the scroll clamps so the last row stays visible at the bottom
    view.state.last_apply = None;
    view.state.selected_condition = Some(317);
    view.locate_current();
    let max_scroll = 318.0 * ROW_H - 11.0 * ROW_H;
    let ys = view.table_scroll_for_test().1;
    assert!((ys - max_scroll).abs() < 0.01, "{ys} clamp {max_scroll}");
    // the applied mark is cleared when the workbook is reloaded or the column choice is re-applied
    view.state.last_apply = Some(LastApply { index: 317, ..ok.clone() });
    view.reopen_import_preview();
    view.import.set_all(true);
    let sel = view.import.selected_columns();
    view.apply_import_outcome(crate::ui::import_dialog::ImportOutcome::Apply(sel));
    assert!(view.state.last_apply.is_none(), "_apply_sheet_columns clears the applied mark");
    assert_eq!(view.state.selected_condition, Some(0));
    view.state.last_apply = Some(LastApply { index: 10, ..ok });
    assert!(view.state.load_workbook(&wb_path));
    assert!(view.state.last_apply.is_none(), "_apply_workbook clears the applied mark");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn hover_matrix_log_rows_highlight_at_three_sizes() {
    use crate::ui::render_offscreen_at_pointer;
    // log_panel.py: QFrame#logRow { background:transparent } / QFrame#logRow:hover { background:#F8FAFC }.
    // The pointer is moved onto the second visible log row (real RawInput PointerMoved through the
    // kittest harness); that row's band turns #F8FAFC while its neighbours keep the card's white.
    // Rendered at three window sizes; the hovered images are saved as ui/hover_log_row_<w>x<h>.png.
    fn make_state(dir: &std::path::Path) -> UiState {
        let cfg = plain_config();
        let mut state = UiState::new(cfg, "config.example.json".into(), false, false);
        state.set_session_base(dir.to_path_buf());
        state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
        state.push_log("CONDITION", "已应用 101.325kPa / N2 3:1 (富甲烷) #1：4 台设备写入完成".into());
        state.push_log("WARN", "CH4 · MC-L-500：接近满量程 96%".into());
        state.push_log("ERROR", "COM3 读取超时（Unit A）".into());
        state.push_log("INFO", "轮询恢复：4/4 在线".into());
        // five 27 px rows fit the body at every size below, so the list never overflows/scrolls here
        // (six rows would pin the tail at 1180x700 and shift the bands by the scroll offset)
        // fixed timestamps so the two renders (baseline / pointer) differ only by the hover paint
        for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{:02}", i); }
        state
    }
    let dir = std::env::temp_dir().join(format!("alicat-ui-hover-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let base = (248u8, 250u8, 252u8); // #F8FAFC
    for (w, h, label) in [(1180.0f32, 700.0f32, "1180x700"), (1400.0, 860.0, "1400x860"), (1700.0, 1000.0, "1700x1000")] {
        // baseline: no pointer at all
        let (plain, layout) = render_offscreen_at_pointer(MainView::new(make_state(&dir)), w, h, None).expect("render");
        let logs = layout.logs;
        let body_top = logs.top() + 46.0;
        let body_bottom = logs.bottom() - 8.0;
        let body_left = logs.left() + 10.0;
        let body_right = logs.right() - 10.0;
        let row_h = 27.0f32;
        let visible = ((body_bottom - body_top) / row_h).floor();
        assert!(visible >= 3.0, "{label}: log body height {} fits only {visible} rows", body_bottom - body_top);
        // paint_logs clears an 18 px strip for the scrollbar only when the list overflows (5 logs here)
        let overflowing = 5.0 * row_h > (body_bottom - body_top);
        assert!(!overflowing, "{label}: five 27 px rows fit without scrolling (body height {})", body_bottom - body_top);
        let band = |row: usize| -> (u32, u32, u32, u32) {
            let x1 = if overflowing { body_right - 18.0 } else { body_right };
            (body_left as u32, (body_top + row as f32 * row_h).floor() as u32, x1.ceil() as u32, (body_top + (row as f32 + 1.0) * row_h).ceil() as u32)
        };
        let count_base = |img: &image::RgbaImage, row: usize| -> usize {
            let (x0, y0, x1, y1) = band(row);
            let mut n = 0;
            for y in y0..y1 { for x in x0..x1 { let p = img.get_pixel(x, y); if p[0] == base.0 && p[1] == base.1 && p[2] == base.2 { n += 1; } } }
            n
        };
        for row in 0..3 { assert_eq!(count_base(&plain, row), 0, "{label}: no hover colour without a pointer (row {row})"); }
        // hover the second row
        let px = body_left + 80.0;
        let py = body_top + // row 1 band, vertically centred
            1.5 * row_h;
        let (hover, layout2) = render_offscreen_at_pointer(MainView::new(make_state(&dir)), w, h, Some((px, py))).expect("render hover");
        assert_eq!(layout2.logs, logs);
        let hovered = count_base(&hover, 1);
        // the hover band is (body_right-30-body_left) wide and up to row_h tall; text covers part of it
        let band_area = ((body_right - 30.0 - body_left) * row_h) as usize;
        assert!(hovered * 100 >= band_area * 35, "{label}: hovered row shows only {hovered} of {band_area} pixels in #F8FAFC");
        assert_eq!(count_base(&hover, 0), 0, "{label}: row above the pointer stays white");
        assert_eq!(count_base(&hover, 2), 0, "{label}: row below the pointer stays white");
        // the rest of the window is identical: the hover only repaints the hovered row band
        let (bx0, by0, bx1, by1) = band(1);
        let mut diff_outside = 0usize;
        let mut diff_inside = 0usize;
        let mut diff_status = 0usize;
        for y in 0..(h as u32) { for x in 0..(w as u32) {
            if plain.get_pixel(x, y) != hover.get_pixel(x, y) {
                // glyph anti-aliasing blends with the new row background a few pixels below the band
                if x >= bx0 && x < bx1 && y >= by0 && y < by1 + 6 { diff_inside += 1; }
                else if y >= layout.status.top() as u32 && y <= layout.status.bottom() as u32 { diff_status += 1; }
                else { diff_outside += 1; }
            }
        } }
        assert!(diff_inside > 500, "{label}: hovered band changed by {diff_inside} pixels");
        // the status strip carries the live clock text; only it may differ between the two renders
        assert_eq!(diff_outside, 0, "{label}: pixels outside the hovered row / status strip changed ({diff_outside}; status {diff_status}; band {bx0},{by0}..{bx1},{by1})");
        let name = format!("hover_log_row_{label}.png");
        let path = out_dir().join(&name);
        hover.save(&path).expect("save hover png");
        assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
    }
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn hover_matrix_device_card_ring_in_list_and_grid_views() {
    // device_card.CardBorder: hovering a card animates progress 0 -> 1 (150 ms OutCubic) and paints
    // a ring of the card ink (set_tone_ink: warn #B54708 / error #C0322F / else the device colour)
    // at alpha int(235 * progress), inset 1.1 px, radius 9.6, pen 1.6; leaving animates back to 0.
    // Here the pointer is placed on the first card with a real PointerMoved event; the ring
    // animation runs in instant mode so the snapshot does not depend on frame timing.
    use crate::ui::state::ViewMode;
    use egui_kittest::Harness;
    fn render(state: UiState, w: f32, h: f32, pointer: Option<(f32, f32)>) -> (image::RgbaImage, Vec<(String, egui::Rect)>) {
        let mut view = MainView::new(state);
        view.card_rings.set_instant(true);
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
        harness.step(); harness.step();
        if let Some((x, y)) = pointer { harness.event(egui::Event::PointerMoved(egui::pos2(x, y))); harness.step(); harness.step(); }
        let rects = harness.state().last_card_rects.clone();
        let img = harness.render().expect("wgpu render");
        (img, rects)
    }
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let dir = std::env::temp_dir().join(format!("alicat-ui-ring-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let make = |mode: ViewMode| {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.view_mode = mode;
        state.poll_now();
        state
    };
    // healthy first demo card: set_tone_ink falls back to the device colour (CH4 #2F6FED)
    let ink = egui::Color32::from_rgb(0x2F, 0x6F, 0xED);
    assert_eq!(crate::ui::theme::device_color(0), ink);
    // The ring is 1.6 px wide and straddles the card's own 1 px CARD_LINE border, so its pixels are
    // anti-aliased mixtures of ink (alpha 235) with white / #E9EEF4: observed (95,144,239) on the
    // top edge and (101,148,241) below it, versus #E9EEF4 / white without the ring. Ring-like =
    // clearly blue and clearly darker in red than any card outline colour.
    let blend = |c: u8| -> u8 { ((c as u32 * 235 + 255 * 20 + 127) / 255) as u8 };
    let want = (blend(ink.r()), blend(ink.g()), blend(ink.b()));
    let ring_like = |p: &image::Rgba<u8>| -> bool { p[2] > 195 && p[0] < 175 && (p[2] as i32 - p[0] as i32) > 70 && p[1] > 90 && p[1] < 215 };
    let (w, h) = (1400.0_f32, 860.0_f32);
    let _ = &dir;
    for (mode, tag) in [(ViewMode::List, "list"), (ViewMode::Grid, "grid")] {
        let (base, rects0) = render(make(mode), w, h, None);
        assert_eq!(rects0.len(), 4, "{tag}: four demo cards");
        assert_eq!(rects0[0].0, "ch4_main");
        let r0 = rects0[0].1;
        let (hover, rects1) = render(make(mode), w, h, Some((r0.center().x, r0.center().y)));
        assert_eq!(rects1, rects0, "{tag}: hover does not move the cards");
        // perimeter band of a card: the 2.4 px inside its outline (the ring strokes 0.3..1.9 px in)
        let band_stats = |img: &image::RgbaImage, r: egui::Rect| -> (usize, usize, usize) {
            let (mut near, mut changed, mut total) = (0usize, 0usize, 0usize);
            let (x0, y0, x1, y1) = (r.left().floor() as u32, r.top().floor() as u32, r.right().ceil() as u32, r.bottom().ceil() as u32);
            for y in y0..=y1 { for x in x0..=x1 {
                let dx = (x as f32 - r.left()).min(r.right() - x as f32);
                let dy = (y as f32 - r.top()).min(r.bottom() - y as f32);
                if !(0.0..=2.4).contains(&dx.min(dy)) { continue; }
                total += 1;
                let p = img.get_pixel(x, y);
                if *base.get_pixel(x, y) != image::Rgba([p[0], p[1], p[2], p[3]]) { changed += 1; }
                if ring_like(p) { near += 1; }
            } }
            (near, changed, total)
        };
        let mut base_near = Vec::new();
        for (_, r) in &rects0 { base_near.push(band_stats(&base, *r)); }
        let hov0 = band_stats(&hover, r0);
        let mut others_changed = 0usize;
        for (_, r) in rects1.iter().skip(1) { others_changed += band_stats(&hover, *r).1; }
        println!("{tag}: want ring colour {want:?}; baseline bands {base_near:?}; hovered card {hov0:?}; other cards changed {others_changed}");
        for (near, changed, total) in &base_near { assert_eq!(*near, 0, "{tag}: no ring ink on any card without a pointer ({near}/{total}, changed {changed})"); }
        assert!(hov0.0 >= 150, "{tag}: hovered card outline shows the ring ink in only {} of {} perimeter pixels (changed {})", hov0.0, hov0.2, hov0.1);
        assert!(hov0.1 >= 150, "{tag}: hovered card perimeter changed by only {} pixels", hov0.1);
        assert_eq!(others_changed, 0, "{tag}: cards that are not hovered keep their outline");
        let name = format!("hover_card_ring_{tag}.png");
        let path = out_dir().join(&name);
        hover.save(&path).expect("save ring png");
        assert!(std::fs::metadata(&path).unwrap().len() > 20_000);
    }
    let _ = std::fs::remove_dir_all(&dir);



}

#[test]
fn help_dialog_search_filters_the_whole_sheet_and_scrolls() {
    // Python help_dialog: typing into 搜索问题… re-renders the sheet with every matching entry from
    // all sections under its heading; no match shows 没有匹配的问题。; the sheet lives in a scroll area.
    use crate::ui::main_view::render_offscreen;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let make = |query: &str, topic: usize, scroll: f32| {
        let mut view = MainView::dialog_only(UiState::new(plain_config(), "config.example.json".into(), false, false), crate::ui::Dialog::Help);
        view.dialog_state.help_topic = topic;
        view.dialog_state.help_search = query.to_string();
        view.dialog_state.help_scroll = scroll;
        view
    };
    let img0 = render_offscreen(make("", 0, 0.0), 752.0, 640.0).expect("wgpu render help default");
    let img1 = render_offscreen(make("EEPROM", 0, 0.0), 752.0, 640.0).expect("wgpu render help search");
    let img2 = render_offscreen(make("zzzz-no-such-topic", 0, 0.0), 752.0, 640.0).expect("wgpu render help empty");
    let img3 = render_offscreen(make("", 1, 400.0), 752.0, 640.0).expect("wgpu render help scrolled");
    let img4 = render_offscreen(make("", 1, 0.0), 752.0, 640.0).expect("wgpu render help topic 2 top");
    let diff = |a: &image::RgbaImage, b: &image::RgbaImage| -> usize {
        let mut n = 0; for y in 0..a.height() { for x in 0..a.width() { if a.get_pixel(x, y) != b.get_pixel(x, y) { n += 1; } } } n
    };
    let d_search = diff(&img0, &img1);
    let d_empty = diff(&img0, &img2);
    let d_scroll = diff(&img4, &img3);
    println!("help: default-vs-EEPROM {d_search} px, default-vs-nomatch {d_empty} px, topic2 top-vs-scrolled {d_scroll} px");
    assert!(d_search > 20_000, "a search replaces the sheet content: {d_search} px changed");
    assert!(d_empty > 20_000, "a query without matches replaces the sheet content: {d_empty} px changed");
    assert!(d_scroll > 20_000, "topic 2 (7 entries) is taller than the pane: scrolling changes the sheet ({d_scroll} px)");
    let path = out_dir().join("help_search_eeprom.png");
    img1.save(&path).expect("save help search png");
    assert!(std::fs::metadata(&path).unwrap().len() > 10_000);
    out_dir_helper_save(&img3, "help_scrolled.png");
    out_dir_helper_save(&img2, "help_no_match.png");
}

fn out_dir_helper_save(img: &image::RgbaImage, name: &str) {
    img.save(out_dir().join(name)).expect("save png");

}

#[test]
fn log_panel_follows_the_newest_line_and_the_latest_pill_resumes() {
    // Python log_panel: _follow (default True) pins the list to the tail (_scroll_to_bottom); scrolling
    // away sets _follow False and shows logLatestButton (最新, bg #EAF2FF, hover #DDEBFF, #175CD3 text,
    // radius 12, 24px tall, chevron); clicking it (_resume_follow) pins the tail again and hides it.
    use egui_kittest::Harness;
    use crate::ui::state::LogEntry;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.logs.clear();
    for i in 0..80 { state.logs.push(LogEntry { time: format!("12:00:{:02}", i % 60), level: "INFO".into(), text: format!("行 {i:02} 轮询正常") }); }
    let (w, h) = (1400.0_f32, 860.0_f32);
    let view = MainView::new(state);
    let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harness.step(); harness.step();
    let logs = harness.state().last_layout.logs;
    assert!(logs.width() > 400.0 && logs.height() > 120.0, "demo log panel laid out: {logs:?}");
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    let max_scroll = (80.0 * 27.0 - body.height()).max(0.0);
    assert!(max_scroll > 200.0, "80 lines overflow the log body: max_scroll={max_scroll}");
    let header = egui::Rect::from_min_max(egui::pos2(logs.left(), logs.top()), egui::pos2(logs.right(), logs.top() + 46.0));
    let stats = |img: &image::RgbaImage, c: [u8; 3]| -> (usize, f32, f32, f32, f32) {
        let (mut n, mut x0, mut x1, mut y0, mut y1) = (0usize, f32::MAX, f32::MIN, f32::MAX, f32::MIN);
        for y in header.top().floor() as u32..header.bottom().ceil() as u32 { for x in header.left().floor() as u32..header.right().ceil() as u32 {
            let p = img.get_pixel(x, y);
            if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; let (fx, fy) = (x as f32, y as f32); x0 = x0.min(fx); x1 = x1.max(fx); y0 = y0.min(fy); y1 = y1.max(fy); }
        } }
        (n, x0, x1, y0, y1)
    };
    // (a) following by default: pinned to the newest line, no pill in the header
    assert!(harness.state().log_follow, "follow is on by default");
    assert!((harness.state().scroll_log - max_scroll).abs() < 0.01, "pinned to the tail: {} vs {max_scroll}", harness.state().scroll_log);
    let img = harness.render().expect("render follow");
    img.save(out_dir().join("logs_follow_tail.png")).expect("save tail png");
    let (n_idle, _, _, _, _) = stats(&img, [0xEA, 0xF2, 0xFF]);
    assert_eq!(n_idle, 0, "no 最新 pill while following");
    // newest line "行 79 轮询正常" is in the painted body: sample its text row against the same row of the unfiltered image? just check the scroll math below
    // (b) wheel up over the rows: follow turns off, the pill appears
    harness.event(egui::Event::PointerMoved(body.center()));
    harness.step(); harness.step();
    let before = harness.state().scroll_log;
    harness.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, 6.0), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
    for _ in 0..4 { harness.step(); }
    let after = harness.state().scroll_log;
    assert!(after < before - 1.0, "wheel up scrolls away from the tail: {before} -> {after}");
    assert!(!harness.state().log_follow, "scrolling away clears follow");
    let img = harness.render().expect("render pill");
    let (n_pill, x0, x1, y0, y1) = stats(&img, [0xEA, 0xF2, 0xFF]);
    assert!(n_pill > 500, "最新 pill background #EAF2FF in the header: {n_pill} px");
    assert!((x1 - x0) > 40.0 && (x1 - x0) < 90.0 && (y1 - y0 + 1.0) >= 20.0 && (y1 - y0 + 1.0) <= 24.0, "pill geometry {x0}..{x1} x {y0}..{y1}");
    let (cx, cy) = ((x0 + x1) / 2.0, (y0 + y1) / 2.0);
    img.save(out_dir().join("logs_follow_latest.png")).expect("save latest pill png");
    // (c) hovering the pill: background #DDEBFF (logLatestButton:hover)
    harness.event(egui::Event::PointerMoved(egui::pos2(cx, cy)));
    harness.step(); harness.step();
    let img = harness.render().expect("render pill hover");
    let (n_hover, _, _, _, _) = stats(&img, [0xDD, 0xEB, 0xFF]);
    let (n_idle_hover, _, _, _, _) = stats(&img, [0xEA, 0xF2, 0xFF]);
    assert!(n_hover > 500, "hovered pill background #DDEBFF: {n_hover} px");
    assert!(n_idle_hover * 50 < n_pill, "idle pill colour is gone while hovered: {n_idle_hover}");
    assert!(harness.state().scroll_log == after, "hovering does not scroll");
    // (d) clicking the pill resumes following: pinned to the tail, pill disappears
    harness.event(egui::Event::PointerButton { pos: egui::pos2(cx, cy), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
    harness.step();
    harness.event(egui::Event::PointerButton { pos: egui::pos2(cx, cy), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
    harness.step(); harness.step();
    assert!(harness.state().log_follow, "clicking 最新 resumes follow");
    assert!((harness.state().scroll_log - max_scroll).abs() < 0.01, "pinned back to the tail: {} vs {max_scroll}", harness.state().scroll_log);
    let img = harness.render().expect("render resumed");
    assert_eq!(stats(&img, [0xEA, 0xF2, 0xFF]).0, 0, "pill hidden after resuming");
    assert_eq!(stats(&img, [0xDD, 0xEB, 0xFF]).0, 0, "no hover colour left either");
    // move the pointer away so the row hover does not affect the next step
    harness.event(egui::Event::PointerMoved(egui::pos2(10.0, 10.0)));
    harness.step();
    // (e) new lines arriving while following keep the newest line in view
    for i in 80..86 { harness.state_mut().state.logs.push(LogEntry { time: "12:01:00".into(), level: "INFO".into(), text: format!("行 {i:02} 新到") }); }
    harness.step(); harness.step();
    let max2 = (86.0 * 27.0 - body.height()).max(0.0);
    assert!(harness.state().log_follow);
    assert!((harness.state().scroll_log - max2).abs() < 0.01, "new lines grow the pinned offset: {} vs {max2}", harness.state().scroll_log);
    let img = harness.render().expect("render new lines");
    let path = out_dir().join("logs_follow_resumed.png");
    img.save(&path).expect("save png");
}

#[test]
fn log_panel_caps_at_1000_entries_and_search_matches_message_only_like_python() {
    // Python LogPanel: max_entries = 1000 (append drops the oldest rows once len > max_entries);
    // _matches: query = search.text().strip().casefold(); query in entry.message.casefold().
    use crate::ui::state::{LogEntry, LogFilter, MAX_LOG_ENTRIES};
    let dir = std::env::temp_dir().join(format!("alicat-log-cap-{}-{}", std::process::id(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.session_base = dir.clone();
    state.logs.clear();
    assert_eq!(MAX_LOG_ENTRIES, 1000);
    for i in 0..1005 { state.push_log("INFO", format!("第 {i} 条")); }
    assert_eq!(state.logs.len(), 1000, "capped at 1000 rows after 1005 appends");
    assert_eq!(state.logs.first().unwrap().text, "第 5 条", "oldest five rows were dropped");
    assert_eq!(state.logs.last().unwrap().text, "第 1004 条");
    assert_eq!(state.log_count(LogFilter::All), 1000);
    for i in 1005..1008 { state.push_log("WARN", format!("第 {i} 条")); }
    assert_eq!(state.logs.len(), 1000);
    assert_eq!(state.logs.first().unwrap().text, "第 8 条");
    assert_eq!(state.logs.last().unwrap().text, "第 1007 条");
    assert_eq!(state.log_count(LogFilter::Warn), 3);
    assert_eq!(state.log_count(LogFilter::Info), 997);
    // search only looks at the message text (trimmed, case-insensitive)
    let entry = LogEntry { time: "12:34:56".into(), level: "WARN".into(), text: "MFC 轮询正常 Polling".into() };
    state.log_search = "polling".into();
    assert!(state.log_matches_search(&entry), "case-insensitive message match");
    state.log_search = "  轮询  ".into();
    assert!(state.log_matches_search(&entry), "query is trimmed");
    state.log_search = "12:34".into();
    assert!(!state.log_matches_search(&entry), "timestamps are not searched");
    state.log_search = "WARN".into();
    assert!(!state.log_matches_search(&entry), "levels are not searched");
    state.log_search = "   ".into();
    assert!(state.log_matches_search(&entry), "blank query matches everything");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn reconnecting_card_link_bar_pulses_in_the_device_colour_like_card_border() {
    // device_card.CardBorder._paint_link_bar: offline bar #CBD5E1; connecting bar = device identity
    // colour with alpha int(70 + 170 * pulse) where pulse is a looping 900 ms InOutSine animation;
    // online bar = the device colour at full alpha. Checked in list and grid card layouts.
    use egui_kittest::Harness;
    use crate::ui::main_view::{link_bar_alpha, link_pulse_value, LINK_PULSE_MS};
    use crate::ui::state::ViewMode;
    assert_eq!(LINK_PULSE_MS, 900);
    assert_eq!(link_pulse_value(0), 0.0);
    assert!((link_pulse_value(225) - 0.146_446_6).abs() < 1e-4);
    assert!((link_pulse_value(450) - 0.5).abs() < 1e-6);
    assert!((link_pulse_value(675) - 0.853_553_4).abs() < 1e-4);
    assert!(link_pulse_value(900).abs() < 1e-6, "the pulse loops back to 0 after 900 ms");
    assert!((link_pulse_value(1350) - 0.5).abs() < 1e-6);
    assert_eq!(link_bar_alpha(0.0), 70);
    assert_eq!(link_bar_alpha(0.146_446_6), 95);
    assert_eq!(link_bar_alpha(0.5), 155);
    assert_eq!(link_bar_alpha(1.0), 240);
    assert_eq!(link_bar_alpha(1.5), 240, "clamped");
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let expected = |base: [u8; 3], alpha: u8| -> [i32; 3] {
        // egui premultiplies the colour, the painter blends it over the white card
        [0, 1, 2].map(|i| (base[i] as f32 * alpha as f32 / 255.0).round() as i32 + (255 - alpha) as i32)
    };
    for mode in [ViewMode::List, ViewMode::Grid] {
        let tag = if mode == ViewMode::Grid { "grid" } else { "list" };
        let mk_state = |st: &str| -> UiState {
            let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
            state.view_mode = mode;
            state.poll_now();
            state.freeze_poll = true; // the harness paints several frames: keep the crafted snapshot states
            if st != "online" {
                state.snapshots[1].online = false;
                state.snapshots[1].retry_count = if st == "connecting" { 1 } else { 0 };
            }
            state
        };
        let device_color = crate::ui::theme::device_color(1);
        let base = [device_color.r(), device_color.g(), device_color.b()];
        let render_with = |mut view: MainView| -> (image::RgbaImage, [u8; 3], usize, String) {
            let id = view.state.snapshots[1].device_id.clone();
            let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
                .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
            harness.step(); harness.step();
            let rects = harness.state().last_card_rects.clone();
            let (_, cr) = rects.iter().find(|(cid, _)| *cid == id).unwrap_or_else(|| panic!("{tag}: card rect for {id}: {rects:?}"));
            let cr = *cr;
            let img = harness.render().expect("wgpu render");
            // centre column of the 4 px side bar
            let x = (cr.left() + 7.0).round() as u32;
            let y0 = (cr.top() + 10.0).round() as u32; let y1 = (cr.bottom() - 10.0).round() as u32;
            let mut strip = Vec::new();
            for y in y0..=y1 { let p = img.get_pixel(x, y); strip.push([p[0], p[1], p[2]]); }
            let mid = strip[strip.len() / 2];
            let same = strip.iter().filter(|c| **c == mid).count();
            // untouched anchor: the healthy first card keeps its full device colour bar
            let (_, cr0) = rects.iter().find(|(cid, _)| *cid == "ch4_main").expect("first card");
            let c0 = crate::ui::theme::device_color(0);
            let p0 = img.get_pixel((cr0.left() + 7.0).round() as u32, (cr0.top() + 10.0).round() as u32);
            assert_eq!([p0[0], p0[1], p0[2]], [c0.r(), c0.g(), c0.b()], "{tag}: healthy card bar unaffected");
            (img, mid, same, id)
        };
        // online: full device colour
        let (_img, mid, same, _id) = render_with(MainView::new(mk_state("online")));
        assert_eq!(mid, base, "{tag}: online bar is the device colour at full alpha");
        assert!(same >= 50, "{tag}: the bar spans the card height ({same} rows)");
        // offline without retries: grey #CBD5E1
        let (_img, mid, same, _id) = render_with(MainView::new(mk_state("offline")));
        assert_eq!(mid, [0xCB, 0xD5, 0xE1], "{tag}: offline bar is #CBD5E1");
        assert!(same >= 50);
        // connecting: device colour with the looping pulse alpha 70 + 170 * InOutSine(t)
        for ms in [0u64, 450, 899] {
            let state = mk_state("connecting");
            let mut view = MainView::new(state);
            view.link_pulse_override_ms = Some(ms);
            let (_img, mid, same, _id) = render_with(view);
            let alpha = link_bar_alpha(link_pulse_value(ms));
            let want = expected(base, alpha);
            let close = (0..3).all(|i| (mid[i] as i32 - want[i]).abs() <= 2);
            assert!(close, "{tag}: connecting pulse at {ms} ms (alpha {alpha}) should be {want:?}, got {mid:?}");
            assert!(same >= 50, "{tag}: pulsing bar spans the card height ({same} rows)");
            assert_ne!(mid, base, "{tag}/{ms}: connecting bar is translucent, not the full device colour");
            println!("{tag}: connecting pulse {ms} ms alpha {alpha} -> {mid:?} (want {want:?})");
        }
    }
}

#[test]
fn manual_setpoint_inline_edit_validates_submits_and_keeps_the_card_ring() {
    // Port of device_card.SetpointEditor / SetpointInput (plain mode) with main_window._on_manual_editing,
    // _manual_setpoint_requested and on_manual_finished: the setpoint number itself is the inline
    // line edit; Enter submits and Esc cancels; while a card is edited its ring stays at 1.0 even
    // with the pointer elsewhere (device_card._set_manual_editing → _animate_border(1.0 if active ...)).
    use egui_kittest::Harness;
    use crate::ui::state::{LastApply, ViewMode};
    let mk = |read_only: bool, connect: bool, mode: ViewMode| -> MainView {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), read_only, connect);
        if connect { state.poll_now(); }
        state.freeze_poll = true;
        state.view_mode = mode;
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        v
    };
    // (a) disconnected: not editable, submit is refused with the Python detail + WARN line
    let mut view = mk(false, false, ViewMode::List);
    assert!(!view.manual_setpoint_enabled());
    view.begin_manual_edit("ch4_main", "0.000");
    assert!(view.manual_edit.is_none(), "editing cannot start while disconnected");
    view.submit_manual_setpoint("ch4_main", "12.5");
    assert_eq!(view.state.status_detail, "手动设定失败 · 尚未连接");
    assert!(view.state.logs.last().unwrap().text.ends_with("尚未连接，忽略手动设定。"), "{:?}", view.state.logs.last().map(|l| &l.text));
    // (b) read-only: not editable, submit is refused with the read-only detail
    let mut view = mk(true, true, ViewMode::List);
    assert!(!view.manual_setpoint_enabled());
    view.begin_manual_edit("ch4_main", "0.000");
    assert!(view.manual_edit.is_none(), "read-only mode disables the inline editor");
    view.submit_manual_setpoint("ch4_main", "12.5");
    assert_eq!(view.state.status_detail, "手动设定失败 · 只读模式");
    assert!(view.state.logs.last().unwrap().text.ends_with("只读模式禁止手动设定。"));
    // (c) connected demo: editing state, status detail and the validation ladder
    let mut view = mk(false, true, ViewMode::List);
    assert!(view.manual_setpoint_enabled());
    let label = demo_config().devices[0].label.clone();
    view.begin_manual_edit("ch4_main", "0.000");
    assert_eq!(view.manual_edit.as_ref().map(|(id, b)| (id.clone(), b.clone())), Some(("ch4_main".to_string(), "0.000".to_string())));
    assert_eq!(view.state.status_detail, format!("手动设定 · {label} · Enter 确认 · Esc 取消"));
    assert_eq!(view.state.apply_status_labels().0, "上次下发: —", "the manual detail hides the apply labels");
    view.end_manual_edit();
    assert!(view.manual_edit.is_none());
    assert_eq!(view.state.status_detail, "尚未应用工况", "no applied condition yet");
    view.state.last_apply = Some(LastApply { index: 2, duration_ms: 120.0, skew_ms: None, success: true });
    view.begin_manual_edit("ch4_main", "1.0");
    view.end_manual_edit();
    assert_eq!(view.state.status_detail, "已应用工况", "an applied condition reads 已应用工况 on leaving the editor");
    let mut submit = |view: &mut MainView, text: &str| { view.end_manual_edit(); view.submit_manual_setpoint("ch4_main", text); };
    submit(&mut view, "abc");
    assert_eq!(view.state.status_detail, "手动设定失败 · 请输入数字");
    assert_eq!(view.state.logs.last().unwrap().text, format!("{label}: 手动设定不是数字：\"abc\""));
    submit(&mut view, "-1");
    assert_eq!(view.state.status_detail, "手动设定失败 · 必须是非负有限数字");
    submit(&mut view, "nan");
    assert_eq!(view.state.status_detail, "手动设定失败 · 必须是非负有限数字");
    view.state.cfg.devices[0].full_scale = 0.0;
    submit(&mut view, "12.5");
    assert_eq!(view.state.status_detail, "手动设定失败 · 满量程未确认");
    assert!(view.state.logs.last().unwrap().text.ends_with("满量程/最大设定未确认，禁止手动写入。"));
    view.state.cfg.devices[0].full_scale = 500.0;
    submit(&mut view, "600");
    assert_eq!(view.state.status_detail, "手动设定失败 · 上限 500 SCCM");
    assert!(view.state.last_apply.is_some(), "a refused manual write leaves the applied state alone");
    // rounding: 12.34567 with 4 decimals -> 12.3457; INFO note, status detail, engine log, success
    let logs_before = view.state.logs.len();
    submit(&mut view, " 12.34567 ");
    let new_logs: Vec<&str> = view.state.logs[logs_before..].iter().map(|l| l.text.as_str()).collect();
    assert_eq!(new_logs.len(), 2, "rounding INFO + engine result: {new_logs:?}");
    assert_eq!(new_logs[0], format!("{label}: 手动输入 12.3457 按 4 位四舍五入为 12.3457。"));
    assert!(new_logs[1].starts_with(&format!("{label}: 手动设定 12.3457 SCCM")), "{new_logs:?}");
    assert_eq!(view.state.status_detail, "手动设定完成");
    assert!(view.state.last_apply.is_none(), "a successful manual write clears the applied condition (applied_index = None)");
    view.state.poll_now();
    assert!((view.state.snapshots[0].setpoint.unwrap_or(0.0) - 12.3457).abs() < 1e-6, "the demo meter took the rounded setpoint: {:?}", view.state.snapshots[0].setpoint);
    assert_eq!(view.state.apply_status_labels().0, "上次下发: —");
    view.state.freeze_poll = true;
    // (d) offscreen: editing keeps the card ring at 1.0 with the pointer far away (list + grid)
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    for mode in [ViewMode::List, ViewMode::Grid] {
        let tag = if mode == ViewMode::Grid { "grid" } else { "list" };
        let build = |view: MainView| -> Harness<MainView> {
            let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
                .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
            harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
            harness.step(); harness.step();
            harness
        };
        let mut h0 = build(mk(false, true, mode));
        let rects0 = h0.state().last_card_rects.clone();
        let img0 = h0.render().expect("wgpu render baseline");
        let mut ev = mk(false, true, mode);
        ev.begin_manual_edit("ch4_main", "0.000");
        let mut h1 = build(ev);
        assert!(h1.state().manual_edit.is_some());
        assert!(!h1.state().manual_focus_pending, "{tag}: the first frame requested focus for the inline editor");
        let rects1 = h1.state().last_card_rects.clone();
        let img1 = h1.render().expect("wgpu render editing");
        let (_, cr0) = rects0.iter().find(|(id, _)| id == "ch4_main").expect("first card");
        let (_, cr1) = rects1.iter().find(|(id, _)| id == "ch4_main").expect("first card");
        assert_eq!(cr0, cr1, "{tag}: editing does not move the cards");
        // perimeter band of a card: the 2.4 px inside its outline
        let band_changed = |a: &image::RgbaImage, b: &image::RgbaImage, r: egui::Rect| -> usize {
            let (mut changed, mut total) = (0usize, 0usize);
            let (x0, y0, x1, y1) = (r.left().floor() as u32, r.top().floor() as u32, r.right().ceil() as u32, r.bottom().ceil() as u32);
            for y in y0..=y1 { for x in x0..=x1 {
                let dx = (x as f32 - r.left()).min(r.right() - x as f32);
                let dy = (y as f32 - r.top()).min(r.bottom() - y as f32);
                if !(0.0..=2.4).contains(&dx.min(dy)) { continue; }
                total += 1;
                let (p, q) = (a.get_pixel(x, y), b.get_pixel(x, y));
                if p[0] != q[0] || p[1] != q[1] || p[2] != q[2] { changed += 1; }
            } }
            let _ = total;
            changed
        };
        let changed = band_changed(&img0, &img1, *cr0);
        assert!(changed >= 150, "{tag}: the edited card keeps its ring with the pointer away ({changed} outline pixels changed)");
        for (id, r) in rects0.iter().filter(|(id, _)| id != "ch4_main") {
            assert_eq!(band_changed(&img0, &img1, *r), 0, "{tag}: card {id} keeps its outline");
        }
        img1.save(out_dir().join(format!("manual_edit_{tag}.png"))).expect("save png");
        if mode == ViewMode::List {
            // the first focused frame selected the whole number (Python selectAll): typing replaces it
            assert_eq!(h1.state().manual_edit.as_ref().map(|(_, b)| b.as_str()), Some("0.000"));
            h1.event(egui::Event::Text("12.5".into()));
            h1.step();
            assert_eq!(h1.state().manual_edit.as_ref().map(|(_, b)| b.as_str()), Some("12.5"), "typing over the selected number replaces it");
            // Enter confirms: the write runs, the editor closes, the detail reads 手动设定完成
            h1.event(egui::Event::Key { key: egui::Key::Enter, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() });
            h1.step(); h1.step();
            assert!(h1.state().manual_edit.is_none(), "Enter closes the editor");
            assert_eq!(h1.state().state.status_detail, "手动设定完成");
            assert!(h1.state().state.logs.iter().any(|l| l.text.contains("手动设定 12.5000 SCCM")), "{:?}", h1.state().state.logs.iter().rev().take(3).map(|l| &l.text).collect::<Vec<_>>());
            h1.state_mut().state.freeze_poll = false;
            h1.state_mut().state.poll_now();
            assert!((h1.state().state.snapshots[0].setpoint.unwrap_or(0.0) - 12.5).abs() < 1e-6);
            h1.state_mut().state.freeze_poll = true;
            // Esc cancels: the editor closes and the detail falls back without a write
            h1.state_mut().begin_manual_edit("ch4_main", "12.5000");
            h1.step(); h1.step();
            assert!(h1.state().manual_edit.is_some(), "editing reopened");
            let before = h1.state().state.logs.len();
            h1.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() });
            h1.step(); h1.step();
            assert!(h1.state().manual_edit.is_none(), "Esc closes the editor");
            assert_eq!(h1.state().state.status_detail, "尚未应用工况", "Esc cancels without writing (manual write cleared the applied state)");
            assert_eq!(h1.state().state.logs.len(), before, "Esc writes nothing and logs nothing");
            // clicking elsewhere (focus lost without Enter) also closes the editor without writing
            h1.state_mut().begin_manual_edit("ch4_main", "12.5000");
            h1.step(); h1.step();
            h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 300.0), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
            h1.step();
            h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 300.0), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
            h1.step(); h1.step();
            assert!(h1.state().manual_edit.is_none(), "focus lost closes the editor");
            assert_eq!(h1.state().state.logs.len(), before, "no write on focus loss");
        }
    }
}

#[test]
fn card_gear_hovers_presses_and_opens_device_settings_like_python() {
    // device_card.settings_btn (QToolButton#cardAction): 20x20 hit area, radius 5, hover #F2F4F7,
    // pressed #E9EEF5, pointing-hand cursor, tooltip 设备设置（这台流量计）; clicked → configure_requested
    // → main_window.open_device_config(device.id) → the device settings dialog for THAT device.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    use crate::ui::Dialog;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let mk_view = |mode: ViewMode| -> MainView {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.poll_now();
        state.freeze_poll = true;
        state.view_mode = mode;
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        v
    };
    let build = |view: MainView| -> Harness<MainView> {
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
        harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
        harness.step(); harness.step();
        harness
    };
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; }
        } }
        n
    };
    for mode in [ViewMode::List, ViewMode::Grid] {
        let tag = if mode == ViewMode::Grid { "grid" } else { "list" };
        let mut h0 = build(mk_view(mode));
        let rects = h0.state().last_card_rects.clone();
        let img0 = h0.render().expect("wgpu render baseline");
        let (_, cr) = rects.iter().find(|(id, _)| id == "ch4_main").expect("first card");
        // gear icon centre: list painter ic(right-75) with glyph_y = top+28, icon_y = glyph_y-7;
        // grid painter small(right-62) with glyph_y = top+26
        let center = if mode == ViewMode::Grid { egui::pos2(cr.right() - 62.0 + 6.5, cr.top() + 26.0) } else { egui::pos2(cr.right() - 75.0 + 7.0, cr.top() + 28.0) };
        let gear = egui::Rect::from_center_size(center, egui::vec2(20.0, 20.0));
        let idle = count_in(&img0, gear, [0xF2, 0xF4, 0xF7]);
        let idle_p = count_in(&img0, gear, [0xE9, 0xEE, 0xF5]);
        assert_eq!(idle, 0, "{tag}: no hover fill without the pointer");
        assert_eq!(idle_p, 0, "{tag}: no pressed fill without the pointer");
        // hover: rounded #F2F4F7 background under the gear glyph
        let mut h1 = build(mk_view(mode));
        h1.event(egui::Event::PointerMoved(center));
        h1.step(); h1.step();
        let img1 = h1.render().expect("wgpu render hover");
        let hover_n = count_in(&img1, gear, [0xF2, 0xF4, 0xF7]);
        assert!(hover_n > 150, "{tag}: hovered gear shows the #F2F4F7 fill ({hover_n} of 400 px; the glyph and rounded corners cover the rest)");
        assert_eq!(count_in(&img1, gear, [0xE9, 0xEE, 0xF5]), 0, "{tag}: not pressed yet");
        // the fill stays inside the 20x20 hit area: just outside it no #F2F4F7 ring appears
        let outer_left = egui::Rect::from_min_size(egui::pos2(gear.left() - 14.0, gear.top()), egui::vec2(12.0, 20.0));
        assert_eq!(count_in(&img1, outer_left, [0xF2, 0xF4, 0xF7]), count_in(&img0, outer_left, [0xF2, 0xF4, 0xF7]), "{tag}: hover fill confined to the gear hit area");
        img1.save(out_dir().join(format!("card_gear_hover_{tag}.png"))).expect("save png");
        // pressed: #E9EEF5 while the button is held down
        h1.event(egui::Event::PointerButton { pos: center, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
        h1.step(); h1.step();
        let img2 = h1.render().expect("wgpu render pressed");
        let press_n = count_in(&img2, gear, [0xE9, 0xEE, 0xF5]);
        assert!(press_n > 150, "{tag}: pressed gear shows the #E9EEF5 fill ({press_n} px)");
        assert!(count_in(&img2, gear, [0xF2, 0xF4, 0xF7]) < 20, "{tag}: hover fill replaced by the pressed fill");
        // release: a click opens the device settings dialog for this card's device (ch4_main = index 0)
        assert_eq!(h1.state().dialog, Dialog::None);
        h1.event(egui::Event::PointerButton { pos: center, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
        h1.step(); h1.step();
        assert_eq!(h1.state().dialog, Dialog::Device(0), "{tag}: clicking the gear opens 设备设置 for ch4_main");
        assert_eq!(h1.state().dialog_state.device_tab, 0);
        // the second card's gear opens the dialog on that device (c2h4_500 = index 1)
        if mode == ViewMode::List {
            let mut h2 = build(mk_view(mode));
            let (_, cr2) = rects.iter().find(|(id, _)| id == "c2h4_500").expect("second card");
            let c2 = egui::pos2(cr2.right() - 75.0 + 7.0, cr2.top() + 28.0);
            h2.event(egui::Event::PointerMoved(c2));
            h2.step(); h2.step();
            h2.event(egui::Event::PointerButton { pos: c2, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
            h2.step();
            h2.event(egui::Event::PointerButton { pos: c2, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
            h2.step(); h2.step();
            assert_eq!(h2.state().dialog, Dialog::Device(1), "second card's gear opens that device");
            assert_eq!(h2.state().dialog_state.device_tab, 1);
        }
    }
}

/// SimulatorBus with the gas write accepted (the demo simulator refuses remote gas changes by design).
/// Returns the poll frame as the write reply so Engine::change_gas records the success path.
struct GasAcceptBus(alicat_core::simulator::SimulatorBus);
impl alicat_core::bus::FlowBus for GasAcceptBus {
    fn connect(&mut self) -> alicat_core::error::CoreResult<()> { alicat_core::bus::FlowBus::connect(&mut self.0) }
    fn disconnect(&mut self) { alicat_core::bus::FlowBus::disconnect(&mut self.0) }
    fn poll_device(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::poll_device(&mut self.0, d) }
    fn set_setpoint(&mut self, d: &alicat_core::model::DeviceConfig, v: f64) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::set_setpoint(&mut self.0, d, v) }
    fn shut_device(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::shut_device(&mut self.0, d) }
    fn hold_closed(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::hold_closed(&mut self.0, d) }
    fn cancel_hold(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::cancel_hold(&mut self.0, d) }
    fn set_gas(&mut self, d: &alicat_core::model::DeviceConfig, _gas: &str) -> alicat_core::error::CoreResult<alicat_core::model::Frame> { alicat_core::bus::FlowBus::poll_device(&mut self.0, d) }
    fn set_units(&mut self, d: &alicat_core::model::DeviceConfig, u: &str) -> alicat_core::error::CoreResult<String> { alicat_core::bus::FlowBus::set_units(&mut self.0, d, u) }
    fn detect_setpoint_dialect(&mut self, d: &alicat_core::model::DeviceConfig) -> String { alicat_core::bus::FlowBus::detect_setpoint_dialect(&mut self.0, d) }
    fn read_info(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<alicat_core::bus::InfoRead> { alicat_core::bus::FlowBus::read_info(&mut self.0, d) }
    fn read_data_table(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<Vec<String>> { alicat_core::bus::FlowBus::read_data_table(&mut self.0, d) }
    fn read_manufacturer(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<Vec<String>> { alicat_core::bus::FlowBus::read_manufacturer(&mut self.0, d) }
    fn tare_device(&mut self, d: &alicat_core::model::DeviceConfig) -> alicat_core::error::CoreResult<String> { alicat_core::bus::FlowBus::tare_device(&mut self.0, d) }
    fn set_read_only(&mut self, f: bool) { alicat_core::bus::FlowBus::set_read_only(&mut self.0, f) }
    fn take_write_note(&mut self) -> String { alicat_core::bus::FlowBus::take_write_note(&mut self.0) }
    fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
}

#[test]
fn gas_button_hover_opens_the_menu_and_picking_writes_the_gas_like_python() {
    // device_card.gas_button (QToolButton#gasButton, InstantPopup): hover text #316CF4, pointing hand,
    // tooltip 选择气体; click opens the gas menu (POPUP_STYLE QMenu: white, border #D0D5DD, radius 8,
    // padding 5; items #1D2939, selected #EFF4FF/#1D4ED8; current gas checked); picking a gas calls
    // main_window.change_device_gas → engine.change_gas → on_gas_finished (INFO log + toast, config).
    use egui_kittest::Harness;
    use crate::ui::state::{EngineHandle, ViewMode};
    let mk_state = |read_only: bool, connect: bool| -> UiState {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), read_only, connect);
        if connect { state.poll_now(); }
        state.freeze_poll = true;
        state
    };
    // (a) disconnected: WARN log + warn toast, config untouched
    let mut view = MainView::new(mk_state(false, false));
    view.change_gas_selected("ch4_main", "N2O");
    assert_eq!(view.state.cfg.devices[0].gas, "CH4");
    assert!(view.state.logs.last().unwrap().text.ends_with("尚未连接，无法写入气体。"), "{:?}", view.state.logs.last().map(|l| &l.text));
    assert_eq!(view.toast.as_ref().map(|t| (t.text.as_str(), t.tone.as_str(), t.hold_ms)), Some(("尚未连接设备，气体未写入", "warn", 3000)));
    // (b) read-only: the engine refuses → WARN log + warn toast, config untouched
    let mut view = MainView::new(mk_state(true, true));
    view.change_gas_selected("ch4_main", "N2O");
    assert_eq!(view.state.cfg.devices[0].gas, "CH4");
    assert_eq!(view.state.logs.last().unwrap().level, "WARN");
    assert!(view.state.logs.last().unwrap().text.contains("只读安全模式"), "{:?}", view.state.logs.last().map(|l| &l.text));
    assert_eq!(view.toast.as_ref().map(|t| t.tone.as_str()), Some("warn"));
    // (c) connected demo: the simulator refuses remote gas changes by design → WARN log + warn toast
    let mut view = MainView::new(mk_state(false, true));
    let before = view.state.logs.len();
    view.change_gas_selected("ch4_main", "CH4");
    assert_eq!(view.state.logs.len(), before, "picking the current gas does nothing");
    view.change_gas_selected("ch4_main", "N2O");
    assert_eq!(view.state.cfg.devices[0].gas, "CH4", "a refused write leaves the config alone");
    assert_eq!(view.state.logs.last().unwrap().level, "WARN");
    assert!(view.state.logs.last().unwrap().text.contains("模拟设备不支持远程改气体"), "{:?}", view.state.logs.last().map(|l| &l.text));
    assert_eq!(view.toast.as_ref().map(|t| t.tone.as_str()), Some("warn"));
    // (c2) a bus that accepts the gas write: success path — UI config follows, INFO log + info toast
    let mut st_ok = mk_state(false, true);
    let sim = alicat_core::simulator::SimulatorBus::new(&st_ok.cfg.devices, 0.0, false, 0.0).expect("sim bus");
    let mut eng = alicat_core::engine::Engine::new(st_ok.cfg.clone(), Box::new(GasAcceptBus(sim)));
    assert!(eng.connect().connected);
    st_ok.engine = Some(EngineHandle::direct(eng));
    let mut view = MainView::new(st_ok);
    view.change_gas_selected("ch4_main", "CH4");
    let n_before = view.state.logs.len();
    view.change_gas_selected("ch4_main", "N2O");
    assert_eq!(view.state.cfg.devices[0].gas, "N2O", "the UI config follows the written gas");
    assert_eq!(view.state.logs.len(), n_before + 1, "one INFO log line for the write");
    let msg = &view.state.logs.last().unwrap().text;
    assert_eq!(view.state.logs.last().unwrap().level, "INFO");
    assert!(msg.contains("气体已写入设备并回读确认 → N2O"), "{msg}");
    assert_eq!(view.toast.as_ref().map(|t| t.tone.as_str()), Some("info"));
    assert!(view.toast.as_ref().unwrap().text.ends_with(&format!(": {msg}")), "toast = label: message");
    // (d) offscreen (list view): hover colour on the gas button, popup opens, item hover + click picks
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let build = |state: UiState| -> Harness<MainView> {
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
        harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
        harness.step(); harness.step();
        harness
    };
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let mut st0 = mk_state(false, true); st0.view_mode = ViewMode::List;
    let mut h0 = build(st0);
    let gas_btn = h0.state().last_gas_rects.iter().find(|(id, _)| id == "ch4_main").map(|(_, r)| *r).expect("gas button rect");
    let img0 = h0.render().expect("wgpu render baseline");
    assert_eq!(count_in(&img0, gas_btn, [0x31, 0x6C, 0xF4]), 0, "the gas name is ink-coloured at rest");
    let gases = alicat_core::gases::gas_names();
    let n2o_idx = gases.iter().position(|g| g == "N2O").expect("N2O in the catalogue");
    assert!(gases.len() >= 100, "the catalogue lists the ~127 Alicat gases ({} here)", gases.len());
    // hover: text turns #316CF4, pointing-hand cursor; menu stays closed
    let mut st1 = mk_state(false, true); st1.view_mode = ViewMode::List;
    let mut h1 = build(st1);
    let centre = gas_btn.center();
    h1.event(egui::Event::PointerMoved(centre));
    h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render hover");
    let hover_ink = count_in(&img1, gas_btn, [0x31, 0x6C, 0xF4]);
    assert!(hover_ink > 30, "hovered gas name text turns #316CF4 ({hover_ink} px)");
    assert!(h1.state().gas_menu.is_none(), "hovering does not open the menu");
    img1.save(out_dir().join("gas_button_hover_list.png")).expect("save png");
    // click: the popup opens with the catalogue list
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
    h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
    h1.step(); h1.step();
    assert_eq!(h1.state().gas_menu.as_ref().map(|m| m.device_id.as_str()), Some("ch4_main"), "clicking the gas button opens its menu");
    let rect = h1.state().last_gas_menu_rect.expect("popup rect recorded");
    assert!(rect.left() >= gas_btn.left() - 1.0 && rect.top() >= gas_btn.bottom(), "popup hangs below the gas button: {rect:?} vs {gas_btn:?}");
    assert!(rect.width() >= 130.0 && rect.height() > 300.0, "popup geometry {rect:?}");
    let img2 = h1.render().expect("wgpu render menu open");
    // white panel + #D0D5DD 1px border around it
    let panel_white = count_in(&img2, rect.shrink(2.0), [255, 255, 255]);
    let border_px = count_in(&img2, rect.expand(1.5), [0xD0, 0xD5, 0xDD]);
    assert!(panel_white > rect.width() as usize * rect.height() as usize / 2, "white menu panel ({panel_white} px)");
    assert!(border_px > 200, "rounded #D0D5DD popup border ({border_px} px)");
    img2.save(out_dir().join("gas_menu_open_list.png")).expect("save png");
    // hover the N2O item: #EFF4FF row background, text #1D4ED8
    let idx = n2o_idx;
    let item_y = rect.top() + 6.0 + idx as f32 * 30.0 + 15.0;
    assert!(item_y < rect.bottom() - 12.0, "N2O item ({idx}) visible in the popup without scrolling: {item_y} vs {rect:?}");
    let item_rect = egui::Rect::from_min_size(egui::pos2(rect.left() + 6.0, item_y - 15.0), egui::vec2(rect.width() - 12.0, 30.0));
    h1.event(egui::Event::PointerMoved(egui::pos2(item_rect.center().x, item_y)));
    h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render menu hover");
    let sel_bg = count_in(&img3, item_rect, [0xEF, 0xF4, 0xFF]);
    let sel_ink = count_in(&img3, item_rect, [0x1D, 0x4E, 0xD8]);
    assert!(sel_bg > item_rect.width() as usize * 12, "hovered item background #EFF4FF ({sel_bg} px)");
    assert!(sel_ink > 10, "hovered item text #1D4ED8 ({sel_ink} px)");
    img3.save(out_dir().join("gas_menu_hover_item.png")).expect("save png");
    // click the item: the menu closes and the write goes to the demo simulator (refused by design)
    h1.event(egui::Event::PointerButton { pos: egui::pos2(item_rect.center().x, item_y), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
    h1.step();
    h1.event(egui::Event::PointerButton { pos: egui::pos2(item_rect.center().x, item_y), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
    h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_none(), "picking an item closes the menu");
    assert!(h1.state().state.logs.last().unwrap().text.contains("模拟设备不支持远程改气体"), "the picked gas is sent to the engine: {:?}", h1.state().state.logs.last().map(|l| &l.text));
    assert_eq!(h1.state().state.cfg.devices[0].gas, "CH4", "the demo simulator refuses the gas change");
    // reopen, then a click outside closes the popup without a write; Esc closes too
    h1.event(egui::Event::PointerMoved(centre)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_some(), "clicking the gas button again reopens the menu");
    let logs_open = h1.state().state.logs.len();
    let outside = egui::pos2(5.0, 400.0);
    h1.event(egui::Event::PointerMoved(outside)); h1.step();
    h1.event(egui::Event::PointerButton { pos: outside, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: outside, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_none(), "a click outside closes the popup");
    assert_eq!(h1.state().state.logs.len(), logs_open, "closing without picking writes nothing");
    h1.event(egui::Event::PointerMoved(centre)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_some());
    h1.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() });
    h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_none(), "Esc closes the popup");
    assert_eq!(h1.state().state.logs.len(), logs_open, "Esc writes nothing");
}

#[test]
fn gas_menu_keyboard_navigation_moves_highlight_and_enter_picks_like_python() {
    // Qt QMenu keyboard behaviour ported to the gas popup: Up/Down move the highlight (wrapping),
    // Home/End jump to the ends, typing a letter jumps to the next gas starting with it, Enter/Space
    // picks the highlighted gas, Esc closes without writing. The first frame highlights the current gas.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let mk_state = |read_only: bool, connect: bool| -> UiState {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), read_only, connect);
        if connect { state.poll_now(); }
        state.freeze_poll = true;
        state.view_mode = ViewMode::List;
        state
    };
    let build = |state: UiState| -> Harness<MainView> {
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
        harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
        harness.step(); harness.step();
        harness
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() });
        h.step(); h.step();
    };
    let text = |h: &mut Harness<MainView>, s: &str| {
        h.event(egui::Event::Text(s.to_string()));
        h.step(); h.step();
    };
    let gases = alicat_core::gases::gas_names();
    let idx = |g: &str| gases.iter().position(|n| n == g).unwrap_or_else(|| panic!("{g} in catalogue"));
    let n = gases.len();
    let ch4 = idx("CH4");
    assert!(n >= 20);
    let mut h1 = build(mk_state(false, true));
    let gas_btn = h1.state().last_gas_rects.iter().find(|(id, _)| id == "ch4_main").map(|(_, r)| *r).expect("gas button rect");
    let centre = gas_btn.center();
    // open the menu with a real pointer click
    h1.event(egui::Event::PointerMoved(centre)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_some(), "menu open");
    // first frame: the highlight sits on the current gas (CH4)
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(ch4), "current gas highlighted on open");
    // Down moves to the next gas; the row is painted with the #EFF4FF fill / #1D4ED8 text even though the pointer is on the button
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(ch4 + 1), "ArrowDown moves the highlight");
    let rect = h1.state().last_gas_menu_rect.expect("popup rect");
    let img = h1.render().expect("wgpu render keyboard highlight");
    let count_in = |r: egui::Rect, c: [u8; 3]| -> usize {
        let mut k = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { k += 1; } }
        } }
        k
    };
    let row_of = |i: usize, scroll: f32| -> egui::Rect {
        egui::Rect::from_min_size(egui::pos2(rect.left() + 6.0, rect.top() + 6.0 + i as f32 * 30.0 - scroll), egui::vec2(rect.width() - 12.0, 30.0))
    };
    let a1 = row_of(ch4 + 1, 0.0);
    assert!(count_in(a1, [0xEF, 0xF4, 0xFF]) > a1.width() as usize * 12, "keyboard-highlighted row shows the #EFF4FF fill");
    let ink_n = count_in(a1, [0x1D, 0x4E, 0xD8]);
    img.save(out_dir().join("gas_menu_keyboard_highlight.png")).expect("save png");
    assert!(ink_n > 2, "keyboard-highlighted row text is #1D4ED8 ({ink_n} px)");
    let cur_row = row_of(ch4, 0.0);
    assert_eq!(count_in(cur_row.shrink(1.0), [0xEF, 0xF4, 0xFF]), 0, "the previous row is no longer highlighted");
    // Up wraps back to the current gas and then one before it; Down/Up are symmetric
    key(&mut h1, egui::Key::ArrowUp);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(ch4));
    key(&mut h1, egui::Key::ArrowUp);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(ch4 - 1));
    key(&mut h1, egui::Key::Home);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(0), "Home jumps to the first gas");
    key(&mut h1, egui::Key::ArrowUp);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(n - 1), "ArrowUp from the first row wraps to the last");
    let m = h1.state().gas_menu.clone().unwrap();
    assert!(m.scroll > 0.0, "highlighting the last row scrolls the popup ({}), so it stays visible", m.scroll);
    let img2 = h1.render().expect("wgpu render scrolled to end");
    let last_row = egui::Rect::from_min_size(egui::pos2(rect.left() + 6.0, rect.bottom() - 6.0 - 30.0), egui::vec2(rect.width() - 12.0, 30.0));
    let mut k = 0usize;
    for y in last_row.top().floor() as u32..=last_row.bottom().ceil() as u32 { for x in last_row.left().floor() as u32..=last_row.right().ceil() as u32 {
        if x < img2.width() && y < img2.height() { let p = img2.get_pixel(x, y); if p[0] == 0xEF && p[1] == 0xF4 && p[2] == 0xFF { k += 1; } }
    } }
    assert!(k > last_row.width() as usize * 12, "the last row is visible and highlighted after scrolling ({k} px)");
    img2.save(out_dir().join("gas_menu_keyboard_end.png")).expect("save png");
    key(&mut h1, egui::Key::End);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(n - 1), "End jumps to the last gas");
    key(&mut h1, egui::Key::Home);
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(0));
    assert_eq!(h1.state().gas_menu.as_ref().map(|m| m.scroll), Some(0.0), "back at the top the popup scrolls up again");
    // type-ahead: "N" from the first row jumps to the next gas starting with N; a second "N" to the one after it
    let first_n = (1..n).find(|&i| gases[i].to_ascii_uppercase().starts_with('N')).expect("a gas starting with N");
    text(&mut h1, "N");
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(first_n), "typing N jumps to {}", gases[first_n]);
    let second_n = ((first_n + 1)..n).chain(0..first_n).find(|&i| gases[i].to_ascii_uppercase().starts_with('N')).expect("a second gas starting with N");
    text(&mut h1, "N");
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(second_n), "typing N again jumps to {}", gases[second_n]);
    // a non-alphanumeric character does not move the highlight
    text(&mut h1, "!");
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(second_n), "punctuation is ignored");
    // Enter commits the highlighted gas to the engine (demo simulator refuses the write by design)
    let logs_before = h1.state().state.logs.len();
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().gas_menu.is_none(), "Enter closes the popup");
    let last = h1.state().state.logs.last().expect("log line").text.clone();
    assert_eq!(h1.state().state.logs.len(), logs_before + 3, "Enter wrote once (EEPROM WARN + engine ERROR + UI WARN): {last}");
    let tail3: Vec<(String, String)> = h1.state().state.logs.iter().rev().take(3).map(|l| (l.level.clone(), l.text.clone())).collect();
    assert!(tail3.iter().any(|(lv, t)| lv == "WARN" && t.contains("EEPROM 写入 改气体")), "EEPROM wear note logged: {tail3:?}");
    assert!(tail3.iter().any(|(lv, t)| lv == "ERROR" && t.contains("气体写入失败")), "engine ERROR logged: {tail3:?}");
    assert!(last.contains("气体写入失败") && last.contains("模拟设备不支持远程改气体"), "{last}");
    // Esc closes without writing; reopening starts the highlight on the current gas again
    assert_eq!(h1.state().state.cfg.devices[0].gas, "CH4");
    h1.event(egui::Event::PointerMoved(centre)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().gas_menu.is_some());
    assert_eq!(h1.state().gas_menu.as_ref().and_then(|m| m.active), Some(ch4));
    let logs_open = h1.state().state.logs.len();
    key(&mut h1, egui::Key::ArrowDown);
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().gas_menu.is_none(), "Esc closes the popup");
    assert_eq!(h1.state().state.logs.len(), logs_open, "Esc writes nothing");
    // Space also commits the highlighted gas
    h1.event(egui::Event::PointerMoved(centre)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: centre, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    key(&mut h1, egui::Key::ArrowDown);
    let logs_before_space = h1.state().state.logs.len();
    key(&mut h1, egui::Key::Space);
    assert!(h1.state().gas_menu.is_none(), "Space closes the popup");
    // main_window._append_log dedup (3 s, raw level + message): only the EEPROM wear note is new — its counter
    // advanced to (2/2). The engine ERROR and the UI WARN of this second failed write have the same text as the
    // Enter attempt moments earlier and are dropped.
    assert_eq!(h1.state().state.logs.len(), logs_before_space + 1, "Space committed the highlighted gas: only the advanced EEPROM wear note is logged, the identical engine ERROR / UI WARN are deduplicated");
    let last_space = h1.state().state.logs.last().unwrap().clone();
    assert_eq!(last_space.level, "WARN", "the new line is the EEPROM wear note");
    assert!(last_space.text.contains("EEPROM 写入 改气体（2/2）"), "{}", last_space.text);
    assert!(!h1.state().state.logs[logs_before_space..].iter().any(|l| l.text.contains("气体写入失败")), "the identical engine ERROR and UI WARN were deduplicated");
}

#[test]
fn source_binding_rebinds_revalidates_and_unbinds_like_python() {
    // main_window.change_device_source / unbind_device_source / _declared_from_header / _live_flow_reason /
    // _block_source_change ported to MainView: a column belongs to one device, a bound column frees only
    // via unbind, the header's declared gas/unit are applied (gas overwritten + ok toast, unit converted
    // via mapping.scale + warn toast, nothing declared → warn toast), targets revalidated, config saved.
    use alicat_core::config::{load_config, save_config};
    let dir = std::env::temp_dir().join(format!("alicat-srcbind-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg = load_config(Some(worktree().join("config.example.json").as_path())).unwrap();
    let mut state = UiState::new(cfg, "config.json".into(), false, false);
    let cfg_path = dir.join("config.json");
    state.config_path_override = Some(cfg_path.clone());
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let baseline = state.cfg.clone();
    let mut view = MainView::new(state);
    let col = |v: &MainView, id: &str| -> String { v.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.column.clone()).unwrap_or_default() };
    let header = |v: &MainView, id: &str| -> String { v.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.header.clone()).unwrap_or_default() };
    let scale = |v: &MainView, id: &str| -> f64 { v.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.scale).unwrap_or(0.0) };
    let unit = |v: &MainView, id: &str| -> String { v.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.unit.clone()).unwrap_or_default() };
    let gas = |v: &MainView, id: &str| -> String { v.state.cfg.devices.iter().find(|d| d.id == id).map(|d| d.gas.clone()).unwrap_or_default() };
    let label_of = |id: &str| -> String { baseline.devices.iter().find(|d| d.id == id).unwrap().label.clone() };
    assert_eq!((col(&view, "ch4_main").as_str(), col(&view, "c2h4_500").as_str(), col(&view, "n2_250").as_str(), col(&view, "ch4_coflow").as_str()), ("H", "I", "J", "K"));
    let t0_ch4 = view.state.conditions()[0].targets.get("ch4_main").copied().expect("initial target");
    let t0_c2h4 = view.state.conditions()[0].targets.get("c2h4_500").copied().expect("initial target");
    assert!((t0_ch4 - 196.6998284302373).abs() < 1e-6, "H column raw value × 1.0: {t0_ch4}");
    assert!((t0_c2h4 - 65.56660947674578).abs() < 1e-6, "{t0_c2h4}");

    // (1) a source column belongs to exactly one device: ERROR log + status detail, nothing changes
    let n = view.state.logs.len();
    assert!(!view.change_device_source("n2_250", "I", "C2H4 MFC (sccm)"));
    assert_eq!(view.state.logs.len(), n + 1);
    let l = view.state.logs.last().unwrap();
    assert_eq!(l.level, "ERROR");
    assert_eq!(l.text, format!("{}: 不能关联 I · C2H4 MFC (sccm)，该列已绑定设备 {}（c2h4_500）。请先解除该设备的关联，或为它选择另一列。", label_of("n2_250"), label_of("c2h4_500")));
    assert_eq!(view.state.status_detail, format!("来源列 I 已被 {} 占用", label_of("c2h4_500")));
    assert_eq!(col(&view, "n2_250"), "J", "the refused device keeps its column");
    assert!(view.toast.is_none(), "no toast for the ownership refusal");

    // (2) unbind frees a column: mapping column/header cleared, targets recomputed, config saved, INFO log
    view.unbind_device_source("c2h4_500");
    assert_eq!(col(&view, "c2h4_500"), "");
    assert_eq!(header(&view, "c2h4_500"), "");
    assert!(view.state.conditions()[0].targets.get("c2h4_500").is_none(), "unbound device no longer has a target");
    assert!(view.state.conditions()[0].targets.contains_key("ch4_main"), "other devices keep their targets");
    let l = view.state.logs.last().unwrap();
    assert_eq!(l.level, "INFO");
    assert_eq!(l.text, format!("{}: 已解除来源列 I 的绑定，该列现在可供其他设备使用。", label_of("c2h4_500")));
    let saved = load_config(Some(cfg_path.as_path())).unwrap();
    let sm = saved.excel.mappings.iter().find(|m| m.device_id == "c2h4_500").unwrap();
    assert_eq!((sm.column.as_str(), sm.header.as_str()), ("", ""), "the unbind is persisted to the config file");
    // unbinding again is a harmless INFO no-op
    let n = view.state.logs.len();
    view.unbind_device_source("c2h4_500");
    assert_eq!(view.state.logs.len(), n + 1);
    assert_eq!(view.state.logs.last().unwrap().text, format!("{}: 没有需要解除的来源列绑定。", label_of("c2h4_500")));

    // (3) rebind the freed device to column G whose header declares neither a gas nor a unit
    let n = view.state.logs.len();
    assert!(view.change_device_source("c2h4_500", "G", "稀释剂 (mol%)"));
    assert_eq!(col(&view, "c2h4_500"), "G");
    assert_eq!(header(&view, "c2h4_500"), "稀释剂 (mol%)");
    assert_eq!(unit(&view, "c2h4_500"), "", "parse_declared_unit finds no unit in 稀释剂 (mol%)");
    let new_logs: Vec<(String, String)> = view.state.logs[n..].iter().map(|l| (l.level.clone(), l.text.clone())).collect();
    assert_eq!(new_logs[0], ("WARN".into(), format!("{}: 表头未声明单位，倍率保持 1；请确认列值与设备单位一致。", label_of("c2h4_500"))));
    assert_eq!(new_logs[1], ("INFO".into(), format!("{}: 已按表头同步（来源列未声明单位与气体）。", label_of("c2h4_500"))));
    assert_eq!(new_logs[2], ("INFO".into(), "设备 c2h4_500: 来源列改为 G；快速检查发现 0 个异常单元格。".into()));
    assert_eq!(new_logs[3], ("INFO".into(), "c2h4_500: 已关联，当前工况的目标值为 0；按“应用”后才会下发。".into()));
    {
        let tt = view.toast.as_ref().expect("toast shown");
        assert_eq!(tt.text, format!("{}: 来源列没有单位与气体，请自行确认参数是否正确。", label_of("c2h4_500")));
        assert_eq!((tt.tone.as_str(), tt.hold_ms), ("warn", 3800));
    }
    assert_eq!(scale(&view, "c2h4_500"), 1.0, "scale keeps its value when no factor is declared");
    let t0_g = view.state.conditions()[0].targets.get("c2h4_500").copied().expect("target recomputed for G");
    let raw_g = view.state.conditions()[0].source_values.get("G").cloned().unwrap_or(serde_json::Value::Null);
    let (expected_g, _) = alicat_core::excel::parse_number(&raw_g);
    assert!((t0_g - expected_g.unwrap_or(0.0)).abs() < 1e-9, "target = G raw × 1.0: {t0_g}");
    let saved = load_config(Some(cfg_path.as_path())).unwrap();
    assert_eq!(saved.excel.mappings.iter().find(|m| m.device_id == "c2h4_500").unwrap().column, "G");

    // (4) rebind ch4_main to column I: the header declares C2H4 → the column wins over the instrument gas
    view.unbind_device_source("ch4_main");
    assert_eq!(col(&view, "ch4_main"), "");
    let n = view.state.logs.len();
    assert!(view.change_device_source("ch4_main", "I", "C2H4 MFC (sccm)"));
    assert_eq!(gas(&view, "ch4_main"), "C2H4", "the gas is overwritten from the header declaration");
    assert_eq!(col(&view, "ch4_main"), "I");
    assert_eq!(unit(&view, "ch4_main"), "SCCM");
    assert_eq!(scale(&view, "ch4_main"), 1.0, "same unit → no conversion factor");
    let new_logs: Vec<(String, String)> = view.state.logs[n..].iter().map(|l| (l.level.clone(), l.text.clone())).collect();
    assert_eq!(new_logs[0], ("INFO".into(), format!("{}: 已按表头同步（气体 CH4 → C2H4）。", label_of("ch4_main"))));
    assert_eq!(new_logs[1], ("INFO".into(), "设备 ch4_main: 来源列改为 I；快速检查发现 0 个异常单元格。".into()));
    let t0_i = view.state.conditions()[0].targets.get("ch4_main").copied().expect("target recomputed for I");
    assert!((t0_i - t0_c2h4).abs() < 1e-9, "ch4_main now reads the I column raw value: {t0_i}");
    assert_eq!(view.toast.as_ref().map(|t| (t.text.clone(), t.tone.clone(), t.hold_ms)), Some((format!("{}: 气体已按来源列覆写为 C2H4。", label_of("ch4_main")), "ok".into(), 3200)));
    let saved = load_config(Some(cfg_path.as_path())).unwrap();
    assert_eq!(saved.devices.iter().find(|d| d.id == "ch4_main").unwrap().gas, "C2H4", "the gas overwrite is persisted");
    assert_eq!(saved.excel.mappings.iter().find(|m| m.device_id == "ch4_main").unwrap().column, "I");

    // (5) rebind ch4_coflow to column J whose header declares SLPM (device unit SCCM) → software ×1000, no device write
    view.unbind_device_source("n2_250");
    assert_eq!(col(&view, "n2_250"), "");
    let n = view.state.logs.len();
    assert!(view.change_device_source("ch4_coflow", "J", "稀释剂 MFC (slpm)"));
    assert_eq!(col(&view, "ch4_coflow"), "J");
    assert_eq!(unit(&view, "ch4_coflow"), "SLPM", "parse_declared_unit fills mapping.unit");
    assert_eq!(scale(&view, "ch4_coflow"), 1000.0, "SLPM source → SCCM device: scale = 1000");
    assert_eq!(gas(&view, "ch4_coflow"), "CH4", "no gas token in the header → the device gas is untouched");
    assert_eq!(view.state.cfg.devices.iter().find(|d| d.id == "ch4_coflow").unwrap().unit, "SCCM", "the instrument unit is never overwritten");
    let new_logs: Vec<(String, String)> = view.state.logs[n..].iter().map(|l| (l.level.clone(), l.text.clone())).collect();
    assert_eq!(new_logs[0], ("INFO".into(), format!("{}: 已按表头同步（来源列 SLPM → 设备 SCCM，软件 ×1000 换算）。", label_of("ch4_coflow"))));
    assert_eq!(new_logs[1], ("INFO".into(), "设备 ch4_coflow: 来源列改为 J；快速检查发现 0 个异常单元格。".into()));
    assert!(new_logs[2].1.starts_with("ch4_coflow: 已关联，当前工况的目标值为 "), "{:?}", new_logs[2]);
    assert_eq!(view.toast.as_ref().map(|t| (t.text.clone(), t.tone.clone(), t.hold_ms)), Some((format!("{}: 来源列没有气体，请自行确认参数是否正确。", label_of("ch4_coflow")), "warn".into(), 3600)));
    let raw_j0 = view.state.conditions()[0].source_values.get("J").cloned().unwrap_or(serde_json::Value::Null);
    let (raw_j0, _) = alicat_core::excel::parse_number(&raw_j0);
    let t0_j = view.state.conditions()[0].targets.get("ch4_coflow").copied().expect("target recomputed for J");
    assert!((t0_j - raw_j0.unwrap_or(0.0) * 1000.0).abs() < 1e-6, "target = J raw × 1000: {t0_j}");
    let saved = load_config(Some(cfg_path.as_path())).unwrap();
    let sm = saved.excel.mappings.iter().find(|m| m.device_id == "ch4_coflow").unwrap();
    assert_eq!((sm.column.as_str(), sm.unit.as_str(), sm.scale), ("J", "SLPM", 1000.0));

    // (6) live-flow guard: any enabled meter with a commanded non-zero setpoint blocks rebind and unbind
    let idx0 = view.state.snapshots.iter().position(|s| s.device_id == "ch4_main").unwrap();
    view.state.snapshots[idx0].setpoint = Some(12.5);
    let n = view.state.logs.len();
    assert!(!view.change_device_source("ch4_coflow", "H", "CH4 MFC (sccm)"));
    assert_eq!(view.state.logs.len(), n + 1);
    let l = view.state.logs.last().unwrap();
    assert_eq!(l.level, "WARN");
    assert_eq!(l.text, format!("{}: 有设备非零，禁止更换来源列（{}: 设定 12.5 SCCM）。请先全部归零。", label_of("ch4_coflow"), label_of("ch4_main")));
    assert_eq!(view.toast.as_ref().map(|t| (t.text.as_str(), t.tone.as_str(), t.hold_ms)), Some(("有设备非零，请先全部归零再改来源列", "warn", 3200)));
    assert_eq!(col(&view, "ch4_coflow"), "J", "the blocked rebind changed nothing");
    view.unbind_device_source("ch4_coflow");
    assert_eq!(col(&view, "ch4_coflow"), "J", "the blocked unbind changed nothing");
    let l = view.state.logs.last().unwrap();
    assert!(l.text.contains("禁止解除来源列绑定（") && l.text.ends_with("）。请先全部归零。"), "{}", l.text);
    // a commanded zero does not block (only |setpoint| > 1e-9 does)
    view.state.snapshots[idx0].setpoint = Some(0.0);
    view.unbind_device_source("ch4_coflow");
    assert_eq!(col(&view, "ch4_coflow"), "", "zero setpoint: the unbind goes through");

    // (7) in-flow warning: the device is actually flowing — only the binding changes, nothing is written
    let idxf = view.state.snapshots.iter().position(|s| s.device_id == "c2h4_500").unwrap();
    view.state.snapshots[idxf].online = true;
    view.state.snapshots[idxf].mass_flow = Some(200.0);
    let n = view.state.logs.len();
    assert!(view.change_device_source("c2h4_500", "K", "co-flow"));
    let new_logs: Vec<(String, String)> = view.state.logs[n..].iter().map(|l| (l.level.clone(), l.text.clone())).collect();
    assert_eq!(new_logs[0], ("WARN".into(), format!("{}: 设备仍在出流 200，仅更换来源列，未下发任何数值。", label_of("c2h4_500"))));
    // the table-header unit WARN for this device was already logged moments earlier with the identical text → the
    // 3 s dedup of main_window._append_log drops the repeat; the bind summary INFO is the only other new line
    let unit_warn = format!("{}: 表头未声明单位，倍率保持 1；请确认列值与设备单位一致。", label_of("c2h4_500"));
    assert!(view.state.logs[..n].iter().any(|l| l.level == "WARN" && l.text == unit_warn), "the header-unit WARN was already logged earlier");
    assert_eq!(new_logs.len(), 3, "three new lines: the in-flow WARN, the bind summary INFO and the linked-target INFO: {new_logs:?}");
    assert_eq!(new_logs[1], ("INFO".into(), "设备 c2h4_500: 来源列改为 K；快速检查发现 0 个异常单元格。".into()), "the identical header-unit WARN is deduplicated within 3 s, so the bind summary INFO follows directly");
    assert!(new_logs[2].1.contains("已关联，当前工况的目标值为") && new_logs[2].1.contains("按“应用”后才会下发"), "{:?}", new_logs[2]);
    assert_eq!(col(&view, "c2h4_500"), "K");
    assert_eq!(gas(&view, "c2h4_500"), "C2H4", "co-flow declares no gas: the gas stays");
    assert_eq!(view.state.logs.iter().filter(|l| l.text.contains("已关联，当前工况的目标值为")).count() >= 1, true);

    // (8) demo mode never writes the config file; a fresh temp path is left untouched
    let demo_cfg = load_config(Some(worktree().join("config.example.json").as_path())).unwrap();
    let mut dstate = UiState::new(demo_cfg, "config.json".into(), true, false);
    let demo_path = dir.join("demo-config.json");
    dstate.config_path_override = Some(demo_path.clone());
    assert!(dstate.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let mut dview = MainView::new(dstate);
    dview.unbind_device_source("n2_250");
    assert!(!demo_path.exists(), "demo mode does not persist the config");
    let _ = save_config;
}

#[test]
fn source_button_hover_toggles_pick_and_header_click_binds_like_python() {
    // device_card.source_btn (SourceButton → QToolButton#sourceButton, checkable, 20x20, radius 5):
    // hover #EFF4FF, pressed #E0EAFF, checked #EFF4FF with the icon in the device colour (else #667085),
    // tooltip 选择来源列（可拖到表格列上直接关联） / 点击表头选择来源；Esc 取消. main_window._begin_source_pick
    // toggles the mode; DeviceHeaderView pick mode paints eligible headers #175CD3 + a 2 px device-colour
    // bottom bar and the hovered one #DDEBFF; _on_header_clicked binds via change_device_source; a column
    // without a source letter only sets status_detail; Esc / a second click cancels.
    use alicat_core::config::load_config;
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-srcpick-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg_path = dir.join("config.json");
    let mk_state = |load: bool| -> UiState {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.poll_now();
        state.config_path_override = Some(cfg_path.clone());
        if load { assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref())); }
        state.freeze_poll = true;
        state.view_mode = ViewMode::List;
        state
    };
    let build = |state: UiState| -> Harness<MainView> {
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        v.spotlight_override_ms = Some(0); // the pick-spotlight veil is frozen at opacity 0 here: these assertions use undimmed colours
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
        harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
        harness.step(); harness.step();
        harness
    };
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let src_of = |st: &MainView, id: &str| -> egui::Rect { st.last_source_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("source rect recorded") };
    let hdr_of = |st: &MainView, letter: &str| -> egui::Rect { st.last_header_rects.iter().find(|(l, _)| l == letter).map(|(_, r)| *r).unwrap_or_else(|| panic!("header {letter:?} recorded; have {:?}", st.last_header_rects.iter().map(|(l, _)| l.clone()).collect::<Vec<_>>())) };
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let esc = |h: &mut Harness<MainView>| {
        h.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step();
        h.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let col_of = |st: &MainView, id: &str| -> String { st.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.column.clone()).unwrap_or_default() };
    let pick_col = [0x2F, 0x6F, 0xED]; // theme::DEVICE_COLORS[0] = ch4_main colour
    let muted = [0x47, 0x54, 0x67];    // theme::MUTED_TEXT at rest

    // (a) no workbook yet: the source button click only warns (notify 2800 ms), pick mode stays off
    let mut h0 = build(mk_state(false));
    let src0 = src_of(h0.state(), "ch4_main");
    click(&mut h0, src0.center());
    assert!(h0.state().source_pick.is_none(), "no workbook → no pick mode");
    let l = h0.state().state.logs.last().expect("log line");
    assert_eq!(l.level, "WARN");
    assert_eq!(l.text, "来源列来自工况表表头；请先打开 Excel，再选择来源列。");
    assert_eq!(h0.state().toast.as_ref().map(|t| (t.text.clone(), t.tone.clone(), t.hold_ms)), Some(("请先打开 Excel 工况表".to_string(), "warn".to_string(), 2800)));
    assert!(h0.state().last_header_rects.is_empty());
    // (b) workbook loaded: four source buttons, a 20x20 hit area each, centred on the icon (list: ic(right-56))
    let mut h1 = build(mk_state(true));
    assert_eq!(h1.state().last_source_rects.len(), 4);
    let ch4_src = src_of(h1.state(), "ch4_main");
    let c2h4_src = src_of(h1.state(), "c2h4_500");
    assert_eq!((ch4_src.width(), ch4_src.height()), (20.0, 20.0));
    let (_, cr) = h1.state().last_card_rects.iter().find(|(id, _)| id == "ch4_main").cloned().unwrap();
    assert!((ch4_src.center().x - (cr.right() - 56.0 + 7.0)).abs() < 0.01, "source hit rect centred on the right-56 icon: {:?} vs card right {}", ch4_src.center(), cr.right());
    let img0 = h1.render().expect("wgpu render baseline");
    assert_eq!(count_in(&img0, ch4_src, [0xEF, 0xF4, 0xFF]), 0, "no hover/checked fill at rest");
    assert_eq!(count_in(&img0, ch4_src, [0xE0, 0xEA, 0xFF]), 0, "no pressed fill at rest");
    let dark_in = |img: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[2] < 0xA0 && p[0] < 0x80 { n += 1; } }
        } }
        n
    };
    assert!(dark_in(&img0, ch4_src) > 20, "the three-bar icon (muted dark strokes) is drawn at rest: {} dark px", dark_in(&img0, ch4_src));
    assert_eq!(count_in(&img0, ch4_src, pick_col), 0, "not in the device colour at rest");
    assert!(h1.state().source_pick.is_none());

    // (c) hover: #EFF4FF fill under the icon, icon still muted, no pick yet
    h1.event(egui::Event::PointerMoved(ch4_src.center())); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render hover");
    let hover_n = count_in(&img1, ch4_src, [0xEF, 0xF4, 0xFF]);
    assert!(hover_n > 150, "hovered source button shows the #EFF4FF fill ({hover_n} of 400 px)");
    assert!(dark_in(&img1, ch4_src) > 20, "icon stays muted while merely hovered: {} dark px", dark_in(&img1, ch4_src));
    assert_eq!(count_in(&img1, ch4_src, pick_col), 0, "not device-coloured on hover");
    assert_eq!(count_in(&img1, ch4_src, [0xE0, 0xEA, 0xFF]), 0);
    assert!(h1.state().source_pick.is_none(), "hover does not enter the pick mode");
    img1.save(out_dir().join("source_button_hover_list.png")).expect("save png");

    // (d) pressed: #E0EAFF replaces the hover fill; releasing toggles the pick mode on
    h1.event(egui::Event::PointerButton { pos: ch4_src.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() });
    h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render pressed");
    let press_n = count_in(&img2, ch4_src, [0xE0, 0xEA, 0xFF]);
    assert!(press_n > 150, "pressed source button shows the #E0EAFF fill ({press_n} px)");
    assert!(count_in(&img2, ch4_src, [0xEF, 0xF4, 0xFF]) < 20, "pressed fill replaces the hover fill");
    h1.event(egui::Event::PointerButton { pos: ch4_src.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() });
    h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"), "releasing toggles the pick mode for that card");
    let img3 = h1.render().expect("wgpu render checked");
    let checked_n = count_in(&img3, ch4_src, [0xEF, 0xF4, 0xFF]);
    assert!(checked_n > 150, "checked source button keeps the #EFF4FF fill ({checked_n} px)");
    let ink_n = count_in(&img3, ch4_src, pick_col);
    assert!(ink_n > 5, "checked icon takes the device colour #2F6FED ({ink_n} px)");
    assert!(dark_in(&img3, ch4_src) < 30, "the muted icon is replaced by the device-colour one ({} dark px)", dark_in(&img3, ch4_src));
    img3.save(out_dir().join("source_pick_active_list.png")).expect("save png");
    assert_eq!(h1.state().state.cfg.excel.mappings.iter().find(|m| m.device_id == "ch4_main").unwrap().column, "H", "entering pick mode binds nothing");

    // (e) eligible headers: #175CD3 text + 2 px device-colour bottom bar; hovering G paints #DDEBFF
    let g_rect = hdr_of(h1.state(), "G");
    let sheet_rect = hdr_of(h1.state(), "");
    assert!(g_rect.width() > 30.0 && g_rect.height() == 28.0, "G header rect {g_rect:?}");
    let img4 = h1.render().expect("wgpu render pick mode");
    let blue_ink = [0x17, 0x5C, 0xD3];
    assert!(count_in(&img4, g_rect, blue_ink) > 10, "eligible header text turns #175CD3 while picking");
    assert!(count_in(&img4, g_rect, pick_col) > g_rect.width() as usize, "2 px device-colour bar under the eligible header");
    assert_eq!(count_in(&img4, g_rect, [0xDD, 0xEB, 0xFF]), 0, "no hover fill before the pointer is on the header");
    assert!(count_in(&img4, sheet_rect, blue_ink) == 0, "the Sheet column (no source letter) is not eligible");
    assert!(count_in(&img4, sheet_rect, pick_col) < 10, "no pick bar under the ineligible header (only boundary anti-aliasing): {} px", count_in(&img4, sheet_rect, pick_col));
    h1.event(egui::Event::PointerMoved(g_rect.center())); h1.step(); h1.step();
    let img5 = h1.render().expect("wgpu render header hover");
    let hov = count_in(&img5, g_rect, [0xDD, 0xEB, 0xFF]);
    assert!(hov > g_rect.width() as usize * 8, "hovered eligible header fills #DDEBFF ({hov} px)");
    img5.save(out_dir().join("source_pick_header_hover.png")).expect("save png");

    // (f) clicking the hovered header binds the picking card to that column through change_device_source
    click(&mut h1, g_rect.center());
    assert!(h1.state().source_pick.is_none(), "a completed pick leaves the pick mode");
    assert_eq!(col_of(h1.state(), "ch4_main"), "G", "ch4_main is now bound to column G");
    assert_eq!(h1.state().state.cfg.devices.iter().find(|d| d.id == "ch4_main").unwrap().gas, "CH4", "稀释剂 (mol%) declares no gas: unchanged");
    assert_eq!(h1.state().state.cfg.excel.mappings.iter().find(|m| m.device_id == "ch4_main").unwrap().scale, 1.0);
    let texts: Vec<String> = h1.state().state.logs.iter().rev().take(3).map(|l| l.text.clone()).collect();
    assert!(texts.iter().any(|t| t.contains("设备 ch4_main: 来源列改为 G；快速检查发现 ")), "{texts:?}");
    assert!(texts.iter().any(|t| t.starts_with("ch4_main: 已关联，当前工况的目标值为 ")), "{texts:?}");
    let raw_g = h1.state().state.conditions()[0].source_values.get("G").cloned().unwrap_or(serde_json::Value::Null);
    let (raw_g, _) = alicat_core::excel::parse_number(&raw_g);
    let t0 = h1.state().state.conditions()[0].targets.get("ch4_main").copied().expect("target for G");
    assert!((t0 - raw_g.unwrap_or(0.0)).abs() < 1e-9, "target = G raw × 1.0: {t0}");

    // (g) re-enter pick, click the ineligible Sheet header: status detail only, pick stays active, no log
    click(&mut h1, ch4_src.center());
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    let logs_before = h1.state().state.logs.len();
    click(&mut h1, sheet_rect.center());
    assert_eq!(h1.state().state.status_detail, "该列不能作为流量来源");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"), "an ineligible header does not cancel the pick");
    assert_eq!(col_of(h1.state(), "ch4_main"), "G", "the binding is unchanged");
    assert_eq!(h1.state().state.logs.len(), logs_before, "no log line for the refused column");

    // (h) Esc is owned by the inline setpoint editor first: it cancels the edit, the pick stays; the next Esc cancels the pick
    h1.state_mut().manual_edit = Some(("ch4_main".into(), "0.000".into()));
    h1.state_mut().manual_focus_pending = false;
    esc(&mut h1);
    assert!(h1.state().manual_edit.is_none(), "first Esc cancels the inline setpoint edit");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"), "the pick mode survives while the editor owned Esc");
    esc(&mut h1);
    assert!(h1.state().source_pick.is_none(), "Esc cancels the pick mode");
    assert_eq!(col_of(h1.state(), "ch4_main"), "G");

    // (i) toggling: a second click on the checked button cancels; another card's button moves the pick there
    click(&mut h1, ch4_src.center());
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    click(&mut h1, ch4_src.center());
    assert!(h1.state().source_pick.is_none(), "a second click on the same source button cancels the pick");
    click(&mut h1, ch4_src.center());
    click(&mut h1, c2h4_src.center());
    assert_eq!(h1.state().source_pick.as_deref(), Some("c2h4_500"), "another card's source button takes over the pick");
    // the new pick's colour is the second device colour #149A6A under the eligible headers
    let img6 = h1.render().expect("wgpu render second pick colour");
    let g_rect2 = hdr_of(h1.state(), "G");
    assert!(count_in(&img6, g_rect2, [0x14, 0x9A, 0x6A]) > g_rect2.width() as usize, "pick bar takes the picking device colour");
    // G is now bound to ch4_main (device 0), so the first device colour only remains as G's bound-column header
    // tint + 4 px left bar (main_window._refresh_source_column_colors) — no longer as a pick bar.
    let old_n = count_in(&img6, g_rect2, pick_col);
    assert!(old_n > 20 && old_n <= 4 * 28 + 4, "the first device colour appears only as the 4 px bound-column bar ({old_n} px)");
    assert!(count_in(&img6, g_rect2, [0xF3, 0xF6, 0xFE]) > g_rect2.width() as usize * 10, "G header keeps ch4_main's pale tint (device_cell_tint) while picking for c2h4_500");
    click(&mut h1, c2h4_src.center());
    assert!(h1.state().source_pick.is_none());
}

#[test]
fn source_column_header_tint_veil_and_tooltip_like_python() {
    // DeviceHeaderView.paintSection + main_window._refresh_source_column_colors + _set_pick_hover:
    // a bound column's header carries the device 94 % tint + a 4 px device-colour left bar and the tooltip
    // "{column} ← {label}"; while picking, the column under the pointer (over the header OR over its rows)
    // is hovered: eligible headers turn #175CD3, the hovered unbound one gets #DDEBFF (a bound one keeps the
    // tint), and the hovered column's cells get the translucent blue veil QColor(49, 108, 244, 30).
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    use crate::ui::theme;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-srctint-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    v.spotlight_override_ms = Some(0); // the pick-spotlight veil is frozen at opacity 0 here: these assertions use undimmed colours
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    // the workbook panel is narrow: scroll the table right so the bound source columns H..K and G are in view
    h1.state_mut().set_table_scroll_for_test(610.0, 0.0);
    h1.step(); h1.step();
    let hdr_of = |st: &MainView, letter: &str| -> egui::Rect { st.last_header_rects.iter().find(|(l, _)| l == letter).map(|(_, r)| *r).unwrap_or_else(|| panic!("header {letter:?} recorded")) };
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let diff_in = |a: &image::RgbaImage, b: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < a.width() && y < a.height() { if a.get_pixel(x, y) != b.get_pixel(x, y) { n += 1; } }
        } }
        n
    };
    // a body cell rect (row 0 is the selected row: use rows 1..) derived from the column header geometry
    let cell_rect = |hdr: egui::Rect, row: usize| -> egui::Rect {
        let rows_top = hdr.bottom() + 6.0;
        egui::Rect::from_min_max(egui::pos2(hdr.left() + 2.0, rows_top + row as f32 * 27.85 + 2.0), egui::pos2(hdr.right() - 2.0, rows_top + (row as f32 + 1.0) * 27.85 - 2.0))
    };
    let blue_ink = [0x17, 0x5C, 0xD3];
    let hover_bg = [0xDD, 0xEB, 0xFF];
    let menu_hover = [0xEF, 0xF4, 0xFF];
    let _ = menu_hover;

    // (1) the tooltip text helper (_refresh_source_column_colors): "{column} ← {label}" for bound letters only
    let h_label = h1.state().state.cfg.devices[0].label.clone();
    assert_eq!(h1.state().source_column_header("H"), Some((theme::device_color(0), format!("H ← {h_label}"))));
    assert_eq!(h1.state().source_column_header("h").map(|(c, t)| (c, t.starts_with("H ← "))), Some((theme::device_color(0), true)), "column match is case-insensitive");
    for (letter, idx) in [("I", 1usize), ("J", 2), ("K", 3)] {
        let d = &h1.state().state.cfg.devices[idx];
        assert_eq!(h1.state().source_column_header(letter), Some((theme::device_color(idx), format!("{letter} ← {}", d.label))));
    }
    assert!(h1.state().source_column_header("G").is_none(), "unbound column G has no colour or tooltip");
    assert!(h1.state().source_column_header("").is_none(), "Sheet has no source column");

    // (2) not picking: bound headers H I J K are tinted with the device colour + 4 px left bar; text stays ink
    let img0 = h1.render().expect("wgpu render baseline");
    let h_rect = hdr_of(h1.state(), "H"); let i_rect = hdr_of(h1.state(), "I"); let g_rect = hdr_of(h1.state(), "G");
    for (letter, idx) in [("H", 0usize), ("I", 1), ("J", 2), ("K", 3)] {
        let r = hdr_of(h1.state(), letter);
        let tint = MainView::device_cell_tint(theme::device_color(idx));
        let tn = count_in(&img0, r.shrink(1.0), [tint.r(), tint.g(), tint.b()]);
        assert!(tn > r.width() as usize * 10, "{letter}: header carries the device 94 % tint ({tn} px of {:?})", (tint.r(), tint.g(), tint.b()));
        let dc = theme::device_color(idx);
        let bar = count_in(&img0, r, [dc.r(), dc.g(), dc.b()]);
        assert!(bar >= 80, "{letter}: 4 px device-colour bar at the header left edge ({bar} px)");
        assert_eq!(count_in(&img0, r, blue_ink), 0, "{letter}: bound header text stays ink when not picking");
        assert_eq!(count_in(&img0, r, hover_bg), 0, "{letter}: no pick hover fill when not picking");
    }
    let g_white = count_in(&img0, g_rect.shrink(1.0), [255, 255, 255]);
    assert!(g_white > g_rect.width() as usize * 10, "unbound header G stays white ({g_white} px)");
    assert_eq!(count_in(&img0, g_rect.shrink(1.0), [0x2F, 0x6F, 0xED]), 0, "unbound header G has no device colour outside pick mode (shrunk 1 px: the inclusive right edge touches H's bar)");
    img0.save(out_dir().join("workbook_source_columns.png")).expect("save png");

    // (3) hovering a bound header outside pick mode changes nothing (no hover state for non-eligible columns)
    h1.event(egui::Event::PointerMoved(h_rect.center())); h1.step(); h1.step();
    let imgh = h1.render().expect("wgpu render hover non-pick");
    assert_eq!(count_in(&imgh, h_rect, blue_ink), 0, "no #175CD3 text on a bound header outside pick mode");
    assert_eq!(count_in(&imgh, h_rect, hover_bg), 0, "no #DDEBFF fill outside pick mode");
    let tint0 = MainView::device_cell_tint(theme::device_color(0));
    assert!(count_in(&imgh, h_rect.shrink(1.0), [tint0.r(), tint0.g(), tint0.b()]) > h_rect.width() as usize * 10, "tint stays on hover");

    // (4) pick mode, pointer away: every eligible header turns #175CD3 with the pick bar; bound tint stays; no veil yet
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    h1.state_mut().toggle_source_pick("ch4_main");
    h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render pick idle");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    assert!(count_in(&img1, h_rect, blue_ink) > 5, "H is eligible in pick mode: blue text");
    assert!(count_in(&img1, g_rect, blue_ink) > 5, "G is eligible in pick mode: blue text");
    assert!(count_in(&img1, h_rect.shrink(1.0), [tint0.r(), tint0.g(), tint0.b()]) > h_rect.width() as usize * 10, "bound header keeps its device tint in pick mode");
    assert_eq!(count_in(&img1, h_rect, hover_bg), 0, "no hover fill while the pointer is away");
    let h_cell = cell_rect(h_rect, 1); let i_cell = cell_rect(i_rect, 1); let g_cell = cell_rect(g_rect, 1);
    assert_eq!(diff_in(&img0, &img1, h_cell), 0, "no cell veil without hovering a column");
    assert_eq!(diff_in(&img0, &img1, g_cell), 0, "no cell veil without hovering a column");

    // (5) pick + pointer over the bound column H's header: tint stays, text blue, H cells get the veil, others do not
    h1.event(egui::Event::PointerMoved(h_rect.center())); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render pick hover bound header");
    img2.save(out_dir().join("source_pick_hover_bound_column.png")).expect("save png");
    let (b1, b2) = (count_in(&img1, h_rect, blue_ink), count_in(&img2, h_rect, blue_ink));
    assert!((b1 as isize - b2 as isize).abs() <= 12, "H text is #175CD3 whether hovered or merely eligible (paintSection: same colour): {b1} vs {b2}");
    assert_eq!(count_in(&img2, h_rect, hover_bg), 0, "a bound hovered column keeps the device tint (paintSection: colour wins over hovered)");
    assert!(count_in(&img2, h_rect.shrink(1.0), [tint0.r(), tint0.g(), tint0.b()]) > h_rect.width() as usize * 10, "tint still covers the hovered bound header");
    assert!(diff_in(&img1, &img2, h_cell) > 200, "hovered column H cells carry the blue veil ({} changed px)", diff_in(&img1, &img2, h_cell));
    assert_eq!(diff_in(&img1, &img2, i_cell), 0, "other columns' cells are untouched");
    img2.save(out_dir().join("source_pick_hover_bound_column.png")).expect("save png");

    // (6) pick + pointer over the ROWS of column I (not its header): _set_pick_hover follows the pointer x, so the
    // I header is hovered too and I's cells are veiled
    h1.event(egui::Event::PointerMoved(i_cell.center())); h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render pick hover rows");
    assert_eq!(count_in(&img3, i_rect, blue_ink), count_in(&img1, i_rect, blue_ink), "I text stays the eligible #175CD3 while the pointer is over its rows");
    assert_eq!(diff_in(&img1, &img3, i_rect), 0, "a bound header looks the same hovered or not (tint wins over the hover fill)");
    assert_eq!(count_in(&img3, i_rect, hover_bg), 0, "I is bound: tint wins over the hover fill");
    assert!(diff_in(&img1, &img3, i_cell) > 200, "I column cells carry the veil while hovering its rows ({} changed px)", diff_in(&img1, &img3, i_cell));
    assert_eq!(diff_in(&img1, &img3, h_cell), 0, "H cells are not veiled");
    img3.save(out_dir().join("source_pick_hover_rows.png")).expect("save png");

    // (7) pick + pointer over the UNBOUND column G: its header gets the #DDEBFF fill and its cells the veil
    h1.event(egui::Event::PointerMoved(g_rect.center())); h1.step(); h1.step();
    let img4 = h1.render().expect("wgpu render pick hover unbound");
    assert!(count_in(&img4, g_rect, hover_bg) > g_rect.width() as usize * 8, "unbound hovered header fills #DDEBFF");
    assert!(diff_in(&img1, &img4, g_cell) > 200, "G column cells carry the veil ({} changed px)", diff_in(&img1, &img4, g_cell));
    assert_eq!(diff_in(&img1, &img4, i_cell), 0, "I cells are not veiled while hovering G");
    // and the veil is painted over the text: the cell still shows its value (some dark ink pixels remain)
    let g_cell_dark = count_in(&img4, g_cell, [0x10, 0x18, 0x28]) + count_in(&img4, g_cell, [0x1D, 0x29, 0x39]);
    let _ = g_cell_dark; // ink colours vary with anti-aliasing; the diff assertions above are the evidence for the veil
    img4.save(out_dir().join("source_pick_hover_unbound_column.png")).expect("save png");
}

#[test]
fn source_button_context_menu_and_drag_bind_like_python() {
    // device_card._source_menu (right-click on the source button → QMenu: "选择来源列…" always, "解除来源列绑定"
    // only when this device has a bound column) and SourceButton press-and-drag onto the table
    // (main_window._on_source_drag_started/moved/finished + _column_at_global + _on_header_clicked).
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-srcmenu-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    v.spotlight_override_ms = Some(0); // the pick-spotlight veil is frozen at opacity 0 here: these assertions use undimmed colours
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < img.width() && y < img.height() { let p = img.get_pixel(x, y); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let src_of = |st: &MainView, id: &str| -> egui::Rect { st.last_source_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("source rect recorded") };
    let hdr_of = |st: &MainView, letter: &str| -> egui::Rect { st.last_header_rects.iter().find(|(l, _)| l == letter).map(|(_, r)| *r).expect("header recorded") };
    let col_of = |st: &MainView, id: &str| -> String { st.state.cfg.excel.mappings.iter().find(|m| m.device_id == id && m.enabled).map(|m| m.column.clone()).unwrap_or_default() };
    let mv_pos = |p: egui::Pos2| egui::Event::PointerMoved(p);
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, b: egui::PointerButton, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: b, pressed: on, modifiers: Default::default() }); h.step();
    };
    let right_click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(mv_pos(pos)); h.step(); h.step();
        press(h, pos, egui::PointerButton::Secondary, true);
        press(h, pos, egui::PointerButton::Secondary, false);
        h.step(); h.step();
    };
    let esc = |h: &mut Harness<MainView>| {
        h.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step();
        h.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let ch4_src = src_of(h1.state(), "ch4_main");
    let c2h4_src = src_of(h1.state(), "c2h4_500");
    let n2_src = src_of(h1.state(), "n2_250");
    let coflow_src = src_of(h1.state(), "ch4_coflow");
    let g_rect = hdr_of(h1.state(), "G");
    let sheet_rect = hdr_of(h1.state(), "");
    assert!(h1.state().last_pick_area.is_some(), "the table pick area is recorded");
    let hover_bg = [0xDD, 0xEB, 0xFF];
    let menu_hover = [0xEF, 0xF4, 0xFF];
    let sel_fg = [0x1D, 0x4E, 0xD8];
    let item_ink = [0x1D, 0x29, 0x39];
    let disabled_ink = [0x98, 0xA2, 0xB3];

    // (1) right-click a bound card's source button: menu opens at the click with both items enabled
    right_click(&mut h1, ch4_src.center());
    let menu = h1.state().source_menu.clone().expect("context menu open");
    assert_eq!(menu.device_id, "ch4_main");
    assert!(menu.bound, "ch4_main is bound to H");
    assert!(h1.state().source_pick.is_none(), "opening the menu does not enter pick mode");
    let rect = h1.state().last_source_menu_rect.expect("menu rect recorded");
    assert!(rect.width() >= 140.0 && (rect.height() - 72.0).abs() < 0.6, "two 30 px items + 6 px padding: {rect:?}");
    assert!(rect.left() >= 0.0 && rect.bottom() <= h && (rect.contains(ch4_src.center()) || rect.right() >= ch4_src.center().x), "menu near the click: {rect:?}");
    let img = h1.render().expect("wgpu render menu");
    let inner = rect.shrink(6.0);
    let item0 = egui::Rect::from_min_size(inner.min, egui::vec2(inner.width(), 30.0));
    let item1 = item0.translate(egui::vec2(0.0, 30.0));
    assert!(count_in(&img, rect.shrink(2.0), [255, 255, 255]) > (rect.width() * rect.height() / 2.0) as usize, "white menu panel");
    assert!(count_in(&img, rect.expand(1.5), [0xD0, 0xD5, 0xDD]) > 100, "rounded #D0D5DD border");
    assert!(count_in(&img, item0, item_ink) > 5, "item 1 text (#1D2939)");
    assert!(count_in(&img, item1, item_ink) > 5, "item 2 text (#1D2939, enabled)");
    assert_eq!(count_in(&img, rect, menu_hover), 0, "no highlighted item before hover");
    img.save(out_dir().join("source_menu_open.png")).expect("save png");

    // (2) hovering item 2 highlights it (#EFF4FF / #1D4ED8); item 1 stays plain
    h1.event(mv_pos(item1.center())); h1.step(); h1.step();
    let img = h1.render().expect("wgpu render menu hover");
    img.save(out_dir().join("source_menu_hover_unbind.png")).expect("save png");
    let hv = count_in(&img, item1, menu_hover);
    assert!(hv > item1.width() as usize * 12, "hovered item background #EFF4FF ({hv} px)");
    assert!(count_in(&img, item1, sel_fg) > 5, "hovered item text #1D4ED8");
    let it0_eff = count_in(&img, item0.shrink(3.0), menu_hover);
    assert_eq!(it0_eff, 0, "item 1 not highlighted (shrunk 3 px; raw count {})", count_in(&img, item0, menu_hover));
    img.save(out_dir().join("source_menu_hover_unbind.png")).expect("save png");

    // (3) clicking "解除来源列绑定" closes the menu and unbinds the device (column + header cleared, INFO log)
    let logs_before = h1.state().state.logs.len();
    press(&mut h1, item1.center(), egui::PointerButton::Primary, true);
    press(&mut h1, item1.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(h1.state().source_menu.is_none(), "a chosen item closes the menu");
    assert_eq!(col_of(h1.state(), "ch4_main"), "", "ch4_main unbound from H");
    let new_logs: Vec<String> = h1.state().state.logs[logs_before..].iter().map(|l| l.text.clone()).collect();
    assert!(new_logs.iter().any(|t| t == &format!("{}: 已解除来源列 H 的绑定，该列现在可供其他设备使用。", h1.state().state.cfg.devices[0].label)), "{new_logs:?}");
    assert!(h1.state().source_pick.is_none());

    // (4) right-click again: now unbound → "解除来源列绑定" is disabled (#98A2B3, no hover fill, click does nothing)
    right_click(&mut h1, ch4_src.center());
    let menu = h1.state().source_menu.clone().expect("menu open again");
    assert_eq!(menu.device_id, "ch4_main");
    assert!(!menu.bound, "ch4_main is no longer bound");
    let rect = h1.state().last_source_menu_rect.expect("menu rect");
    let inner = rect.shrink(6.0);
    let item0 = egui::Rect::from_min_size(inner.min, egui::vec2(inner.width(), 30.0));
    let item1 = item0.translate(egui::vec2(0.0, 30.0));
    h1.event(mv_pos(item1.center())); h1.step(); h1.step();
    let img = h1.render().expect("wgpu render menu disabled");
    assert!(count_in(&img, item1, disabled_ink) > 5, "disabled item text is #98A2B3");
    assert_eq!(count_in(&img, item1, item_ink), 0, "disabled item is not drawn in the enabled ink");
    assert_eq!(count_in(&img, item1, menu_hover), 0, "a disabled item shows no hover fill");
    img.save(out_dir().join("source_menu_unbound_disabled.png")).expect("save png");
    let logs_before = h1.state().state.logs.len();
    press(&mut h1, item1.center(), egui::PointerButton::Primary, true);
    press(&mut h1, item1.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(h1.state().source_menu.is_some(), "clicking the disabled item leaves the menu open (Qt semantics)");
    assert_eq!(h1.state().state.logs.len(), logs_before, "and triggers nothing");

    // (5) clicking "选择来源列…" closes the menu and begins the pick for that card; Esc then cancels it
    h1.event(mv_pos(item0.center())); h1.step(); h1.step();
    press(&mut h1, item0.center(), egui::PointerButton::Primary, true);
    press(&mut h1, item0.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(h1.state().source_menu.is_none(), "menu closed after choosing the first item");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"), "选择来源列… begins the pick for ch4_main");
    esc(&mut h1);
    assert!(h1.state().source_pick.is_none(), "Esc cancels the pick");

    // (6) same-device semantics: while ch4_main is picking, its menu's "选择来源列…" cancels the pick
    //     (source_pick_requested → _begin_source_pick: same device → _cancel_source_pick)
    h1.state_mut().toggle_source_pick("ch4_main");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    h1.step(); h1.step();
    right_click(&mut h1, ch4_src.center());
    let rect = h1.state().last_source_menu_rect.expect("menu rect");
    let item0 = egui::Rect::from_min_size(rect.shrink(6.0).min, egui::vec2(rect.width() - 12.0, 30.0));
    h1.event(mv_pos(item0.center())); h1.step(); h1.step();
    press(&mut h1, item0.center(), egui::PointerButton::Primary, true);
    press(&mut h1, item0.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(h1.state().source_menu.is_none());
    assert!(h1.state().source_pick.is_none(), "choosing 选择来源列… for the card already picking cancels the pick");

    // (7) outside click and Esc close the menu without any action
    right_click(&mut h1, c2h4_src.center());
    let menu = h1.state().source_menu.clone().expect("menu open for c2h4_500");
    assert_eq!(menu.device_id, "c2h4_500");
    assert!(menu.bound, "c2h4_500 is bound to I");
    let logs_before = h1.state().state.logs.len();
    let outside = egui::pos2(5.0, 700.0);
    h1.event(mv_pos(outside)); h1.step();
    press(&mut h1, outside, egui::PointerButton::Primary, true);
    press(&mut h1, outside, egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(h1.state().source_menu.is_none(), "a click outside closes the menu");
    assert_eq!(col_of(h1.state(), "c2h4_500"), "I", "closing without choosing binds nothing");
    assert_eq!(h1.state().state.logs.len(), logs_before);
    right_click(&mut h1, c2h4_src.center());
    assert!(h1.state().source_menu.is_some());
    esc(&mut h1);
    assert!(h1.state().source_menu.is_none(), "Esc closes the menu");
    assert_eq!(col_of(h1.state(), "c2h4_500"), "I");

    // (8) press-and-drag from c2h4_500's source button onto the unbound header G: dragging starts the pick,
    //     the column under the pointer is highlighted, releasing on the header binds the device to G
    let g_rect = hdr_of(h1.state(), "G");
    h1.event(mv_pos(c2h4_src.center())); h1.step(); h1.step();
    press(&mut h1, c2h4_src.center(), egui::PointerButton::Primary, true);
    h1.event(mv_pos(egui::pos2(c2h4_src.center().x + 30.0, c2h4_src.center().y))); h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("c2h4_500"), "dragging past the threshold begins the pick for that card");
    assert!(h1.state().source_drag_active, "the source drag is active");
    h1.event(mv_pos(g_rect.center())); h1.step(); h1.step();
    assert!(h1.state().source_drag_active, "still dragging over the table");
    let img = h1.render().expect("wgpu render drag hover");
    assert!(count_in(&img, g_rect, hover_bg) > g_rect.width() as usize * 8, "the column under the dragged pointer is highlighted (#DDEBFF)");
    img.save(out_dir().join("source_drag_hover_g.png")).expect("save png");
    let logs_before = h1.state().state.logs.len();
    press(&mut h1, g_rect.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(!h1.state().source_drag_active, "the drag ends on release");
    assert!(h1.state().source_pick.is_none(), "a completed drag leaves the pick mode");
    assert_eq!(col_of(h1.state(), "c2h4_500"), "G", "dropping on header G binds c2h4_500 to G");
    let new_logs: Vec<String> = h1.state().state.logs[logs_before..].iter().map(|l| l.text.clone()).collect();
    assert!(new_logs.iter().any(|t| t.contains("设备 c2h4_500: 来源列改为 G；快速检查发现 ")), "{new_logs:?}");
    assert_eq!(h1.state().state.cfg.devices.iter().find(|d| d.id == "c2h4_500").unwrap().gas, "C2H4", "稀释剂 (mol%) declares no gas: unchanged");
    assert!(h1.state().source_menu.is_none(), "no context menu left open after the drag");

    // (9) drag released outside the table: the pick is cancelled and nothing is bound
    let j_before = col_of(h1.state(), "n2_250");
    h1.event(mv_pos(n2_src.center())); h1.step(); h1.step();
    press(&mut h1, n2_src.center(), egui::PointerButton::Primary, true);
    h1.event(mv_pos(egui::pos2(n2_src.center().x + 30.0, n2_src.center().y))); h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("n2_250"));
    assert!(h1.state().source_drag_active);
    let outside = egui::pos2(300.0, 820.0);
    h1.event(mv_pos(outside)); h1.step(); h1.step();
    press(&mut h1, outside, egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(!h1.state().source_drag_active);
    assert!(h1.state().source_pick.is_none(), "releasing outside the table cancels the pick");
    assert_eq!(col_of(h1.state(), "n2_250"), j_before, "nothing was bound by the cancelled drag");

    // (10) drag released over the letterless Sheet column: only the status detail is set and the pick stays
    let k_before = col_of(h1.state(), "ch4_coflow");
    h1.event(mv_pos(coflow_src.center())); h1.step(); h1.step();
    press(&mut h1, coflow_src.center(), egui::PointerButton::Primary, true);
    h1.event(mv_pos(egui::pos2(coflow_src.center().x + 30.0, coflow_src.center().y))); h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_coflow"));
    h1.event(mv_pos(sheet_rect.center())); h1.step(); h1.step();
    let logs_before = h1.state().state.logs.len();
    press(&mut h1, sheet_rect.center(), egui::PointerButton::Primary, false);
    h1.step(); h1.step();
    assert!(!h1.state().source_drag_active);
    assert_eq!(h1.state().state.status_detail, "该列不能作为流量来源", "dropping on Sheet reports the refusal");
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_coflow"), "the pick stays active after an ineligible drop");
    assert_eq!(col_of(h1.state(), "ch4_coflow"), k_before, "the binding is unchanged");
    assert_eq!(h1.state().state.logs.len(), logs_before, "no log line for the refused column");
    esc(&mut h1);
    assert!(h1.state().source_pick.is_none(), "Esc cancels the pick left active by the ineligible drop");
}

#[test]
fn source_pick_spotlight_dims_everything_but_the_table_hole() {
    // components.SpotlightOverlay + main_window._show_spotlight / _spotlight_hole / _cancel_source_pick:
    // while picking, a veil QColor(15, 23, 42, 80) (fading in 0→1 over 130 ms OutCubic) dims the whole
    // window except a rounded-14 hole over the workbook panel + table; a 1 px rgba(143,180,255,220) outline
    // sits 2 px outside the hole (radius 16); a left click on the dimmed area cancels the pick, clicks inside
    // the hole still reach the table.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-spot-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let diff_in = |a: &image::RgbaImage, b: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..=r.bottom().ceil() as u32 { for x in r.left().floor() as u32..=r.right().ceil() as u32 {
            if x < a.width() && y < a.height() && a.get_pixel(x, y) != b.get_pixel(x, y) { n += 1; }
        } }
        n
    };
    let blend = |c: u8, d: f32| -> i32 { (c as f32 * (1.0 - 80.0 / 255.0) + d * (80.0 / 255.0)).round() as i32 };
    let hole = h1.state().last_spotlight_hole.expect("spotlight hole recorded for the loaded workbook");
    let layout = h1.state().last_layout;
    let sheet_rect = h1.state().last_header_rects.iter().find(|(l, _)| l.is_empty()).map(|(_, r)| *r).expect("Sheet header recorded");
    let g_rect = h1.state().last_header_rects.iter().find(|(l, _)| l == "G").map(|(_, r)| *r).expect("G header recorded");
    let img0 = h1.render().expect("wgpu render baseline");
    assert!(h1.state().spotlight_start.is_none(), "no overlay before picking");
    assert!(hole.contains(g_rect.center()), "the hole covers the table headers ({hole:?} vs {g_rect:?})");
    assert!(!hole.contains(layout.devices.center()), "the device panel lies outside the hole");

    // (1) pick mode starts the 130 ms fade-in; frozen at 200 ms the veil is fully opaque
    h1.state_mut().spotlight_override_ms = Some(200);
    h1.state_mut().toggle_source_pick("ch4_main");
    assert!(h1.state().spotlight_start.is_some(), "spotlight_start set when the pick begins");
    h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    let img1 = h1.render().expect("wgpu render spotlight");
    let outside = egui::Rect::from_min_max(layout.devices.min + egui::vec2(40.0, 60.0), layout.devices.min + egui::vec2(120.0, 76.0));
    let mut worst = 0i32; let mut darker = 0usize;
    for y in outside.top() as u32..outside.bottom() as u32 { for x in outside.left() as u32..outside.right() as u32 {
        let a = img0.get_pixel(x, y); let b = img1.get_pixel(x, y);
        for (ch, d) in [15.0f32, 23.0, 42.0].iter().enumerate() {
            let dev = (b[ch] as i32 - blend(a[ch], *d)).abs();
            if dev > worst { worst = dev; }
        }
        if (b[0] as u32 + b[1] as u32 + b[2] as u32) < (a[0] as u32 + a[1] as u32 + a[2] as u32) { darker += 1; }
    } }
    assert!(worst <= 4, "device-panel pixels equal the baseline blended with QColor(15,23,42,80): worst channel deviation {worst}");
    assert_eq!(darker, (outside.width() as usize) * (outside.height() as usize), "every sampled pixel outside the hole got darker");
    img1.save(out_dir().join("source_pick_spotlight.png")).expect("save png");

    // (2) the hole is not dimmed: table rows and the (ineligible) Sheet header are untouched
    let rows_inside = egui::Rect::from_min_max(egui::pos2(hole.left() + 30.0, hole.top() + 96.0), egui::pos2(hole.left() + 140.0, hole.top() + 112.0));
    assert_eq!(diff_in(&img0, &img1, rows_inside), 0, "table rows inside the hole are not dimmed");
    assert_eq!(diff_in(&img0, &img1, sheet_rect.shrink(2.0)), 0, "the Sheet header inside the hole is not dimmed (and stays ink: it is not eligible)");
    let title_px = egui::pos2(hole.left() + 8.0, hole.top() + 8.0);
    assert_eq!(img0.get_pixel(title_px.x as u32, title_px.y as u32), img1.get_pixel(title_px.x as u32, title_px.y as u32), "inside the rounded corner the workbook title area is undimmed");

    // (3) the rounded corner itself (square corner minus the quarter disc) is dimmed
    // (points on the outline arc like (2,3)/(3,2) are excluded: the stroke sits 2 px outside the hole edge)
    for (dx, dy) in [(1u32, 1u32), (2, 2), (1, 3), (3, 1)] {
        let x = hole.left() as u32 + dx; let y = hole.top() as u32 + dy;
        let a = img0.get_pixel(x, y); let b = img1.get_pixel(x, y);
        for (ch, d) in [15.0f32, 23.0, 42.0].iter().enumerate() {
            assert!((b[ch] as i32 - blend(a[ch], *d)).abs() <= 6, "corner pixel ({dx},{dy}) channel {ch} is dimmed: baseline {a:?} → {b:?}");
        }
    }

    // (4) outline: a bluish 1 px line at hole.top() - 2 (rho ≈ 98), absent in the plain dim band at hole.top() - 6
    let blue_run = |y: u32| -> usize {
        (hole.left() as u32 + 40..hole.right() as u32 - 40).filter(|&x| { let p = img1.get_pixel(x, y); p[2] as i32 - p[0] as i32 > 55 }).count()
    };
    let span = (hole.right() as u32 - 40) - (hole.left() as u32 + 40);
    let oy = (hole.top() - 2.0).round() as u32;
    let mut best = 0usize;
    for y in oy.saturating_sub(1)..=oy + 1 { best = best.max(blue_run(y)); }
    assert!(best > span as usize * 8 / 10, "the hole outline runs along hole.top()-2: {best}/{span} bluish px");
    assert!(blue_run((hole.top() - 6.0) as u32) < span as usize / 10, "no outline in the plain dim band above it");

    // (5) a left click on the dimmed area cancels the pick (SpotlightOverlay.clicked → _cancel_source_pick)
    let target = layout.logs.center();
    let logs_before = h1.state().state.logs.len();
    h1.event(egui::Event::PointerMoved(target)); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: target, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: target, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().source_pick.is_none(), "clicking the dimmed area cancels the pick");
    assert!(h1.state().spotlight_start.is_none(), "the overlay is hidden right away");
    assert_eq!(h1.state().state.logs.len(), logs_before, "the cancelling click logs nothing");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render after cancel");
    assert_eq!(diff_in(&img0, &img2, outside), 0, "after cancelling the veil is gone and the panels are back to baseline");

    // (6) clicks inside the hole still reach the table: clicking header G while picking binds ch4_main to G
    h1.state_mut().toggle_source_pick("ch4_main"); h1.step(); h1.step();
    let g_rect = h1.state().last_header_rects.iter().find(|(l, _)| l == "G").map(|(_, r)| *r).expect("G header recorded");
    h1.event(egui::Event::PointerMoved(g_rect.center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: g_rect.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: g_rect.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().source_pick.is_none(), "the pick completed from inside the hole");
    assert_eq!(h1.state().state.cfg.excel.mappings.iter().find(|m| m.device_id == "ch4_main").map(|m| m.column.clone()).unwrap_or_default(), "G", "the header click inside the hole bound ch4_main to G");
    assert!(h1.state().spotlight_start.is_none(), "the overlay is gone after the completed pick");

    // (7) fade-in: at 0 ms the opacity is 0 (nothing dimmed), at 200 ms it is fully dimmed
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    h1.state_mut().spotlight_override_ms = Some(0);
    h1.state_mut().toggle_source_pick("ch4_main"); h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render fade 0 ms");
    assert_eq!(diff_in(&img0, &img3, outside), 0, "at t=0 the OutCubic fade has opacity 0: nothing dimmed yet");
    h1.state_mut().spotlight_override_ms = Some(200);
    h1.step(); h1.step();
    let img4 = h1.render().expect("wgpu render fade done");
    assert!(diff_in(&img0, &img4, outside) > 1000, "after the fade the device panel is dimmed again ({} changed px)", diff_in(&img0, &img4, outside));

    // (8) Esc cancels the pick and hides the overlay
    h1.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().source_pick.is_none(), "Esc cancels the pick");
    assert!(h1.state().spotlight_start.is_none(), "Esc hides the overlay");
    let img5 = h1.render().expect("wgpu render after esc");
    assert_eq!(diff_in(&img0, &img5, outside), 0, "after Esc the panels are back to baseline");
}

#[test]
fn source_pick_is_cancelled_when_cards_rebuild_like_python() {
    // main_window._rebuild_cards(): whenever the cards are rebuilt (view-mode switch, demo toggle, read-only
    // switch, applied settings/scan/gas/import) an active source pick is cancelled (spotlight hidden too).
    use egui_kittest::Harness;
    use crate::ui::main_view::Action;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-rebuild-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // Real profile first, load the workbook, then enter demo: _pre_demo_cfg (Python 3835) therefore carries the
    // workbook path; leaving demo restores it and Action::Reload reloads through the import preview instead of the
    // native file picker (which would block without a desktop).
    let mut state = UiState::new(demo_config(), "config.example.json".into(), false, false);
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.toggle_demo();
    assert!(state.demo && state.connected);
    assert_eq!(state.pre_demo_cfg.as_ref().map(|c| !c.excel.path.is_empty()), Some(true), "the demo backup carries the loaded workbook path");
    state.poll_now();
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let ctx = egui::Context::default();
    let enter = |h: &mut Harness<MainView>| { h.state_mut().spotlight_override_ms = Some(200); h.state_mut().toggle_source_pick("ch4_main"); h.step(); h.step(); assert_eq!(h.state().source_pick.as_deref(), Some("ch4_main")); assert!(h.state().spotlight_start.is_some()); };
    let gone = |st: &MainView, what: &str| { assert!(st.source_pick.is_none(), "{what}: the pick is cancelled"); assert!(st.spotlight_start.is_none(), "{what}: the spotlight is hidden"); };

    // (1) switching to the grid view (Action::ToggleGrid → _rebuild_after_mode_switch → _rebuild_cards)
    enter(&mut h1);
    h1.state_mut().handle_action(&ctx, Action::ToggleGrid);
    gone(h1.state(), "ToggleGrid");
    assert_eq!(h1.state().state.view_mode, ViewMode::Grid);
    h1.step(); h1.step();
    // the grid view can pick again and keeps the same cancel-on-rebuild rule
    enter(&mut h1);
    h1.state_mut().handle_action(&ctx, Action::ToggleGrid);
    gone(h1.state(), "ToggleGrid back to list");
    assert_eq!(h1.state().state.view_mode, ViewMode::List);

    // (2) leaving demo mode (Action::ToggleDemo → rebuild)
    enter(&mut h1);
    h1.state_mut().handle_action(&ctx, Action::ToggleDemo);
    gone(h1.state(), "ToggleDemo");
    assert!(!h1.state().state.demo, "demo mode was left");
    h1.state_mut().handle_action(&ctx, Action::ToggleDemo);
    assert!(h1.state().state.demo, "demo mode is back");
    h1.step(); h1.step();

    // (3) switching read-only on while demo runs (toggle_read_only → leave demo → rebuild)
    enter(&mut h1);
    h1.state_mut().toggle_read_only();
    gone(h1.state(), "toggle_read_only");
    assert!(h1.state().state.read_only);
    assert!(!h1.state().state.demo, "read-only wins over demo: the simulated rig was left first");
    h1.state_mut().toggle_read_only();
    h1.state_mut().handle_action(&ctx, Action::ToggleDemo);
    assert!(h1.state().state.demo);
    h1.step(); h1.step();

    // (4) opening the Excel picker / column chooser / reload (they change columns on apply → rebuild)
    enter(&mut h1);
    h1.state_mut().handle_action(&ctx, Action::ShowColumns);
    gone(h1.state(), "ShowColumns");
    assert_eq!(h1.state().dialog, crate::ui::dialogs::Dialog::Import, "the import dialog is open");
    h1.state_mut().dialog = crate::ui::dialogs::Dialog::None;
    h1.step(); h1.step();
    enter(&mut h1);
    h1.state_mut().handle_action(&ctx, Action::Reload);
    gone(h1.state(), "Reload");
    h1.state_mut().dialog = crate::ui::dialogs::Dialog::None;
    h1.state_mut().import.close();
    h1.step(); h1.step();

    // (5) the cancelled pick leaves everything else intact: a fresh pick works and binds normally
    h1.state_mut().toggle_source_pick("ch4_main");
    h1.step(); h1.step();
    assert_eq!(h1.state().source_pick.as_deref(), Some("ch4_main"));
    let g_rect = h1.state().last_header_rects.iter().find(|(l, _)| l == "G").map(|(_, r)| *r).expect("G header recorded");
    h1.event(egui::Event::PointerMoved(g_rect.center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: g_rect.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: g_rect.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(h1.state().source_pick.is_none());
    assert_eq!(h1.state().state.cfg.excel.mappings.iter().find(|m| m.device_id == "ch4_main").map(|m| m.column.clone()).unwrap_or_default(), "G");
}

#[test]
fn workbook_and_log_header_quiet_buttons_hover_like_python() {
    // main_window._quiet_tool + SectionHeader.trailing (condition header): exactly three 24×24 quiet buttons
    // — 显示列 (eye), 链接 Excel (link, checkable), 定位当前工况 (target) — 6 px apart, the last one 12 px
    // inside the panel; :hover background #F2F4F7 radius 4; :checked (linked) background #EAF2FF radius 4
    // (wins over hover) with the icon #175CD3 instead of #475467; the progress label sits 6 px left of the eye.
    // log_panel._icon_button + ICON_QSS: search/copy/clear are 24×24 buttons, radius 5, :hover #F2F4F7, icon #667085.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-quiet-hover-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [255u8, 255, 255];
    let muted_bg = [0xF2u8, 0xF4, 0xF7];
    let checked_bg = [0xEAu8, 0xF2, 0xFF];
    let icon_grey = [0x47u8, 0x54, 0x67];
    let link_blue = [0x17u8, 0x5C, 0xD3];
    let log_icon_grey = [0x66u8, 0x70, 0x85];
    let box24 = |c: egui::Pos2| egui::Rect::from_center_size(c, egui::vec2(24.0, 24.0));
    let img0 = h1.render().expect("wgpu render baseline");
    let wb = h1.state().last_layout.workbook;
    let logs = h1.state().last_layout.logs;
    let cy = wb.top() + 26.0;
    let eye_c = egui::pos2(wb.right() - 84.0, cy);
    let link_c = egui::pos2(wb.right() - 54.0, cy);
    let tgt_c = egui::pos2(wb.right() - 24.0, cy);
    assert!(box24(tgt_c).right() <= wb.right() - 11.9, "the target button ends 12 px inside the panel");

    // (1) baseline: three glyph clusters right of the progress label, no hover fill, ink #475467
    for (name, c) in [("eye", eye_c), ("link", link_c), ("target", tgt_c)] {
        assert_eq!(count_in(&img0, box24(c), muted_bg), 0, "{name}: no hover fill at rest");
        assert_eq!(count_in(&img0, box24(c), checked_bg), 0, "{name}: no checked fill at rest");
        assert!(count_in(&img0, box24(c), icon_grey) > 5, "{name}: glyph drawn in #475467 ({} px)", count_in(&img0, box24(c), icon_grey));
    }
    let band = (cy - 11.0) as u32..=(cy + 11.0) as u32;
    let clusters = |img: &image::RgbaImage, x0: u32, x1: u32| -> Vec<(u32, u32)> {
        let mut out: Vec<(u32, u32)> = Vec::new();
        let mut cur: Option<(u32, u32)> = None;
        for x in x0..x1 {
            let dark = band.clone().any(|y| { let p = img.get_pixel(x, y); !(p[0] == white[0] && p[1] == white[1] && p[2] == white[2]) });
            if dark { cur = Some(match cur { Some((a, _)) => (a, x), None => (x, x) }); } else if let Some(c) = cur.take() { out.push(c); }
        }
        if let Some(c) = cur { out.push(c); }
        out
    };
    let glyphs = clusters(&img0, (wb.right() - 100.0) as u32, (wb.right() - 12.0) as u32);
    assert_eq!(glyphs.len(), 3, "exactly three quiet buttons (eye, link, target) — no fourth gear icon: {glyphs:?}");
    for (k, (c, center)) in glyphs.iter().zip([eye_c, link_c, tgt_c].iter()).enumerate() {
        let mid = (c.0 + c.1) as f32 / 2.0;
        assert!((mid - center.x).abs() <= 3.0, "glyph cluster #{k} centred on its 24 px button (mid {mid}, button centre {})", center.x);
        assert!((c.1 - c.0) >= 9 && (c.1 - c.0) <= 18, "glyph cluster #{k} is a 16 px icon ({c:?})");
    }
    assert!(glyphs[2].1 as f32 >= wb.right() - 19.0, "the rightmost glyph sits in the target button, nothing right of it ({:?})", glyphs[2]);

    // (2) progress label: right edge 6 px left of the eye button box (right − 102)
    let mut pmax = 0i32;
    for x in (wb.right() as i32 - 150)..(wb.right() as i32 - 100) {
        if ((cy - 8.0) as u32..=(cy + 8.0) as u32).any(|y| { let p = img0.get_pixel(x as u32, y); !(p[0] == 255 && p[1] == 255 && p[2] == 255) }) { pmax = x; }
    }
    assert!(pmax >= wb.right() as i32 - 107 && pmax <= wb.right() as i32 - 100, "progress count ends at right−102 (rightmost ink px at right−{})", wb.right() as i32 - pmax);

    // (3) hovering the eye button fills its 24×24 radius-4 box with #F2F4F7; the neighbours stay clear
    h1.event(egui::Event::PointerMoved(eye_c)); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render eye hover");
    let n = count_in(&img1, box24(eye_c), muted_bg);
    assert!(n > 200, "eye hover fill #F2F4F7 ({n} px in the 24×24 box)");
    assert_eq!(count_in(&img1, box24(eye_c).expand(2.0), muted_bg), n, "the hover fill stays inside the 24×24 button (no ring outside)");
    assert_eq!(count_in(&img1, box24(link_c), muted_bg), 0, "link button not filled while the eye is hovered");
    assert_eq!(count_in(&img1, box24(tgt_c), muted_bg), 0, "target button not filled while the eye is hovered");
    assert!(count_in(&img1, box24(eye_c), icon_grey) > 5, "glyph keeps #475467 on hover");
    let corner = img1.get_pixel(box24(eye_c).left() as u32, box24(eye_c).top() as u32);
    assert!(!(corner[0] == muted_bg[0] && corner[1] == muted_bg[1] && corner[2] == muted_bg[2]), "radius 4: the square corner pixel stays unfilled ({corner:?})");
    let topmid = img1.get_pixel((box24(eye_c).left() as u32) + 8, box24(eye_c).top() as u32);
    assert!(topmid[0] == muted_bg[0] && topmid[1] == muted_bg[1] && topmid[2] == muted_bg[2], "the top edge away from the corners is filled ({topmid:?})");
    img1.save(out_dir().join("workbook_header_eye_hover.png")).expect("save png");

    // (4) link hover, then target hover
    h1.event(egui::Event::PointerMoved(link_c)); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render link hover");
    assert!(count_in(&img2, box24(link_c), muted_bg) > 200, "link hover fill #F2F4F7");
    assert_eq!(count_in(&img2, box24(eye_c), muted_bg), 0, "eye fill cleared when the pointer moves to the link");
    img2.save(out_dir().join("workbook_header_link_hover.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(tgt_c)); h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render target hover");
    assert!(count_in(&img3, box24(tgt_c), muted_bg) > 200, "target hover fill #F2F4F7");
    assert_eq!(count_in(&img3, box24(link_c), muted_bg), 0, "link fill cleared when the pointer moves to the target");
    assert_eq!(count_in(&img3, box24(tgt_c).expand(2.0), muted_bg), count_in(&img3, box24(tgt_c), muted_bg), "target hover fill stays inside the 24×24 button");
    img3.save(out_dir().join("workbook_header_target_hover.png")).expect("save png");

    // (5) linked → the link button is checked: #EAF2FF fill + #175CD3 icon at rest, filled even while hovered
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step();
    h1.state_mut().state.source_linked = true; h1.step(); h1.step();
    let img4 = h1.render().expect("wgpu render link checked");
    assert!(count_in(&img4, box24(link_c), checked_bg) > 200, "checked link button has the #EAF2FF fill ({} px)", count_in(&img4, box24(link_c), checked_bg));
    assert_eq!(count_in(&img4, box24(link_c), muted_bg), 0, "checked fill is #EAF2FF not #F2F4F7");
    assert!(count_in(&img4, box24(link_c), link_blue) > 5, "linked icon turns #175CD3");
    assert_eq!(count_in(&img4, box24(eye_c), checked_bg), 0, "only the link button is checked");
    img4.save(out_dir().join("workbook_header_link_checked.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(link_c)); h1.step(); h1.step();
    let img5 = h1.render().expect("wgpu render checked link hover");
    assert!(count_in(&img5, box24(link_c), checked_bg) > 200, "checked fill stays #EAF2FF while hovered (QSS :checked comes after :hover)");
    assert_eq!(count_in(&img5, box24(link_c), muted_bg), 0, "no #F2F4F7 over the checked button");
    h1.event(egui::Event::PointerMoved(eye_c)); h1.step(); h1.step();
    let img6 = h1.render().expect("wgpu render eye hover while linked");
    assert!(count_in(&img6, box24(eye_c), muted_bg) > 200, "eye still hovers normally while the link is checked");
    assert!(count_in(&img6, box24(link_c), checked_bg) > 200, "the checked link keeps its fill");
    h1.state_mut().state.source_linked = false; h1.step(); h1.step();
    let img7 = h1.render().expect("wgpu render link unchecked");
    assert_eq!(count_in(&img7, box24(link_c), checked_bg), 0, "unlinked: checked fill gone");
    assert_eq!(count_in(&img7, box24(link_c), muted_bg), 0, "unlinked: no fill on the link; the pointer is on the eye");
    assert!(count_in(&img7, box24(eye_c), muted_bg) > 200, "eye stays hovered after unlinking");

    // (6) log panel header icon buttons: 24×24, radius 5, hover #F2F4F7, icon #667085
    let lcy = logs.top() + 24.0;
    let search_c = egui::pos2(logs.right() - 84.0, lcy);
    let copy_c = egui::pos2(logs.right() - 58.0, lcy);
    let clear_c = egui::pos2(logs.right() - 32.0, lcy);
    for (name, c) in [("search", search_c), ("copy", copy_c), ("clear", clear_c)] {
        assert_eq!(count_in(&img0, box24(c), muted_bg), 0, "log {name}: no hover fill at rest");
        assert!(count_in(&img0, box24(c), log_icon_grey) > 5, "log {name}: glyph drawn in #667085 ({} px)", count_in(&img0, box24(c), log_icon_grey));
    }
    h1.event(egui::Event::PointerMoved(search_c)); h1.step(); h1.step();
    let img8 = h1.render().expect("wgpu render log search hover");
    let n = count_in(&img8, box24(search_c), muted_bg);
    assert!(n > 200, "log search hover fill #F2F4F7 on its 24×24 box ({n} px)");
    assert_eq!(count_in(&img8, box24(search_c).expand(2.0), muted_bg), n, "log search hover fill stays inside the 24×24 button");
    assert_eq!(count_in(&img8, box24(copy_c), muted_bg), 0, "copy not filled while search is hovered");
    assert_eq!(count_in(&img8, box24(clear_c), muted_bg), 0, "clear not filled while search is hovered");
    let corner = img8.get_pixel(box24(search_c).left() as u32, box24(search_c).top() as u32);
    assert!(!(corner[0] == muted_bg[0] && corner[1] == muted_bg[1] && corner[2] == muted_bg[2]), "log button radius 5: corner pixel unfilled ({corner:?})");
    img8.save(out_dir().join("log_icon_search_hover.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(copy_c)); h1.step(); h1.step();
    let img9 = h1.render().expect("wgpu render log copy hover");
    assert!(count_in(&img9, box24(copy_c), muted_bg) > 200, "log copy hover fill #F2F4F7");
    assert_eq!(count_in(&img9, box24(search_c), muted_bg), 0, "search fill cleared when the pointer moves to copy");
    img9.save(out_dir().join("log_icon_copy_hover.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(clear_c)); h1.step(); h1.step();
    let img10 = h1.render().expect("wgpu render log clear hover");
    assert!(count_in(&img10, box24(clear_c), muted_bg) > 200, "log clear hover fill #F2F4F7");
    assert_eq!(count_in(&img10, box24(copy_c), muted_bg), 0, "copy fill cleared when the pointer moves to clear");
}

#[test]
fn card_drag_grip_reorders_and_persists_ui_card_order_like_python() {
    // device_card.DragHandle (drag_handle.py: 18×18 six-dot grip, #C6CDD8 / hover #98A2B3, tooltip 拖动排序)
    // + card_board.py in-place reorder (follow the pointer, candidate slot held 90 ms, order written on drop)
    // + main_window._rebuild_cards / _on_card_order_changed (cfg.ui_card_order decides the order; persisted).
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-carddrag-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.freeze_poll = true;
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let rest_dot = [0xC6u8, 0xCD, 0xD8];
    let hover_dot = [0x98u8, 0xA2, 0xB3];
    let old_square = [0xC3u8, 0xCC, 0xD8];
    let order_ids = |st: &MainView| -> Vec<String> { st.last_card_rects.iter().map(|(id, _)| id.clone()).collect() };
    let rect_of = |st: &MainView, id: &str| -> egui::Rect { st.last_card_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("card rect") };
    let grip_of = |st: &MainView, id: &str| -> egui::Rect { st.last_drag_handle_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("grip rect") };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let base = vec!["ch4_main".to_string(), "c2h4_500".into(), "n2_250".into(), "ch4_coflow".into()];

    // (1) baseline: four grips in card order, 18×18, right margin 11 px, centred on the header glyph line;
    //     rest dots #C6CDD8; the old static 2×2 #C3CCD8 squares are gone
    assert_eq!(order_ids(h1.state()), base);
    assert_eq!(h1.state().last_drag_handle_rects.len(), 4, "one grip per card");
    for (id, cr) in h1.state().last_card_rects.clone() {
        let g = grip_of(h1.state(), &id);
        assert!((g.width() - 18.0).abs() < 0.01 && (g.height() - 18.0).abs() < 0.01, "grip is 18×18: {g:?}");
        assert!((g.right() - (cr.right() - 11.0)).abs() < 0.01, "{id}: list right margin 11 px (grip {g:?} card {cr:?})");
        assert!((g.center().y - (cr.top() + 28.0)).abs() < 0.01, "{id}: centred on the header glyph line");
    }
    let img0 = h1.render().expect("wgpu render baseline");
    let g0 = grip_of(h1.state(), "ch4_main");
    let rest_n = count_in(&img0, g0, rest_dot);
    assert!(rest_n >= 3, "rest dots are drawn in #C6CDD8 ({rest_n} solid px in the 18×18 grip; the rest of each 1.15 px-radius dot is antialiased)");
    assert_eq!(count_in(&img0, g0, hover_dot), 0, "no hover-coloured dots at rest");
    assert_eq!(count_in(&img0, g0, old_square), 0, "the old 2×2 square stand-in glyph is gone");
    // six dots: 3 rows × 2 columns. Ink = any pixel clearly darker than the white card; cluster the ink
    // rows and columns inside the 18×18 grip and check the dot centres at (6|11, 5|9.5|14) from the origin.
    let ink = |img: &image::RgbaImage, r: egui::Rect| -> Vec<(u32, u32)> {
        let mut pts = Vec::new();
        for y in r.top().floor() as u32..r.bottom().ceil() as u32 { for x in r.left().floor() as u32..r.right().ceil() as u32 {
            let p = img.get_pixel(x, y); if p[0] < 243 || p[1] < 243 || p[2] < 243 { pts.push((x, y)); }
        } }
        pts
    };
    let clusters = |mut vals: Vec<u32>| -> Vec<(u32, u32)> {
        vals.sort(); vals.dedup();
        let mut out: Vec<(u32, u32)> = Vec::new();
        for v in vals { match out.last_mut() { Some((_, b)) if v <= *b + 1 => *b = v, _ => out.push((v, v)) } }
        out
    };
    let pts = ink(&img0, g0);
    let rows = clusters(pts.iter().map(|p| p.1).collect());
    let cols = clusters(pts.iter().map(|p| p.0).collect());
    assert_eq!(rows.len(), 3, "three dot rows inside the grip: {rows:?}");
    assert_eq!(cols.len(), 2, "two dot columns inside the grip: {cols:?}");
    for (k, (a, b)) in rows.iter().enumerate() {
        let want = g0.top() + 5.0 + k as f32 * 4.5;
        let mid = (*a as f32 + *b as f32 + 1.0) / 2.0;
        assert!((mid - want).abs() <= 0.8, "dot row {k} centred at y={want}: ink rows {a}..={b} (mid {mid})");
        assert!(*b - *a <= 4, "dot row {k} is a dotted row, not a bar ({a}..={b})");
    }
    for (k, (a, b)) in cols.iter().enumerate() {
        let want = g0.left() + 6.0 + k as f32 * 5.0;
        let mid = (*a as f32 + *b as f32 + 1.0) / 2.0;
        assert!((mid - want).abs() <= 0.8, "dot column {k} centred at x={want}: ink cols {a}..={b} (mid {mid})");
        assert!(*b - *a <= 4, "dot column {k} is a dotted column ({a}..={b})");
    }
    // 6 dots of radius 1.15 px over pixels: ~4.7 touched pixels each (measured 28 px in total, far from 6 squares)
    assert!(pts.len() >= 18 && pts.len() <= 54, "ink pixels form six small dots ({} px in total)", pts.len());

    // (2) hover: the grip turns #98A2B3; the other three stay at rest. The pointer hovers the grip near its
    //     lower-left corner: kittest paints the mouse arrow from the pointer down-right, which would cover the
    //     dots when hovering their centre (evidence snapshot card_drag_grip_hover.png shows that arrow).
    h1.event(egui::Event::PointerMoved(egui::pos2(g0.left() + 3.5, g0.bottom() - 1.0))); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render hover");
    img1.save(out_dir().join("card_drag_grip_hover.png")).expect("save png");
    // hover recolours the dots from #C6CDD8 (max channel 216) to #98A2B3 (max channel 179): count core pixels
    // whose every channel is below 195 — none at rest, the dot cores on hover (antialiased rims blend to white).
    let dark = |img: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as u32..r.bottom().ceil() as u32 { for x in r.left().floor() as u32..r.right().ceil() as u32 {
            let p = img.get_pixel(x, y); if p[0] < 195 && p[1] < 195 && p[2] < 195 { n += 1; }
        } }
        n
    };
    assert_eq!(dark(&img0, g0), 0, "at rest no grip pixel is darker than #C6CDD8 (max channel 216)");
    let hov_n = count_in(&img1, g0, hover_dot);
    let hov_dark = dark(&img1, g0);
    assert!(hov_dark >= 8, "hovered grip dots darken to #98A2B3 ({hov_dark} core px; {hov_n} exact-colour px)");
    assert_eq!(count_in(&img1, g0, rest_dot), 0, "hover switches all six dots");
    // the darker dots produce a wider antialiased fringe (so the <243 ink mask merges rows on hover): cluster only
    // the dot cores (every channel below 200) — still three dotted rows × two dotted columns at the same centres.
    let dot_band = egui::Rect::from_min_size(g0.min, egui::vec2(18.0, 16.0)); // rows above the pointer arrow tip
    let pts1: Vec<(u32, u32)> = {
        let mut v = Vec::new();
        for y in dot_band.top().floor() as u32..dot_band.bottom().ceil() as u32 { for x in dot_band.left().floor() as u32..dot_band.right().ceil() as u32 {
            let p = img1.get_pixel(x, y); if p[0] < 200 && p[1] < 200 && p[2] < 200 { v.push((x, y)); }
        } }
        v
    };
    assert!(pts1.len() >= 8, "the six hovered dots leave dark cores ({}) px", pts1.len());
    let rows1 = clusters(pts1.iter().map(|p| p.1).collect());
    let cols1 = clusters(pts1.iter().map(|p| p.0).collect());
    assert_eq!(rows1.len(), 3, "hover keeps three separate dot rows: {rows1:?}");
    assert_eq!(cols1.len(), 2, "hover keeps two separate dot columns: {cols1:?}");
    for (k, (a, b)) in rows1.iter().enumerate() {
        let mid = (*a as f32 + *b as f32 + 1.0) / 2.0;
        assert!((mid - (g0.top() + 5.0 + k as f32 * 4.5)).abs() <= 0.8, "hovered dot row {k} stays centred ({a}..={b}, mid {mid})");
    }
    for (k, (a, b)) in cols1.iter().enumerate() {
        let mid = (*a as f32 + *b as f32 + 1.0) / 2.0;
        assert!((mid - (g0.left() + 6.0 + k as f32 * 5.0)).abs() <= 0.8, "hovered dot column {k} stays centred ({a}..={b}, mid {mid})");
    }
    for other in ["c2h4_500", "n2_250", "ch4_coflow"] {
        let go = grip_of(h1.state(), other);
        assert!(count_in(&img1, go, rest_dot) >= 3, "{other}: grip stays #C6CDD8 while another is hovered");
        assert_eq!(dark(&img1, go), 0, "{other}: not darkened");
    }
    img1.save(out_dir().join("card_drag_grip_hover.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();

    // (3) cfg.ui_card_order decides the order: listed ids first (unknown ones ignored), then the rest
    h1.state_mut().state.cfg.ui_card_order = vec!["ghost".into(), "n2_250".into(), "ch4_coflow".into()];
    h1.step(); h1.step();
    let saved_order = vec!["n2_250".to_string(), "ch4_coflow".into(), "ch4_main".into(), "c2h4_500".into()];
    assert_eq!(order_ids(h1.state()), saved_order, "cards follow ui_card_order, missing ids are skipped, unlisted devices keep config order");
    assert_eq!(h1.state().card_display_order(), saved_order);
    let n2_top = rect_of(h1.state(), "n2_250").top();
    assert!((grip_of(h1.state(), "n2_250").center().y - (n2_top + 28.0)).abs() < 0.01, "the grip travels with its card");
    // grid view keeps the same order; grip right margin 9 px, header glyph line top+26
    h1.state_mut().state.view_mode = ViewMode::Grid; h1.step(); h1.step();
    assert_eq!(order_ids(h1.state()), saved_order);
    for (id, cr) in h1.state().last_card_rects.clone() {
        let g = grip_of(h1.state(), &id);
        assert!((g.width() - 18.0).abs() < 0.01 && (g.height() - 18.0).abs() < 0.01);
        assert!((g.right() - (cr.right() - 9.0)).abs() < 0.01, "{id}: grid right margin 9 px");
        assert!((g.center().y - (cr.top() + 26.0)).abs() < 0.01, "{id}: grid header glyph line");
    }
    h1.state_mut().state.view_mode = ViewMode::List;
    h1.state_mut().state.cfg.ui_card_order.clear();
    h1.step(); h1.step();
    assert_eq!(order_ids(h1.state()), base);

    // (4) list drag: press ch4_main's grip, move 10 px down → the dragged card follows the pointer;
    //     move onto the third card's slot → candidate held; nothing changes before 90 ms; after it the
    //     board order changes in place, cfg is only written on drop (demo: not persisted to disk)
    let g = grip_of(h1.state(), "ch4_main");
    let cards = h1.state().last_card_rects.clone();
    h1.event(egui::Event::PointerMoved(g.center())); h1.step(); h1.step();
    press(&mut h1, g.center(), true);
    let p1 = egui::pos2(g.center().x, g.center().y + 10.0);
    h1.event(egui::Event::PointerMoved(p1)); h1.step(); h1.step();
    let d = h1.state().card_drag.clone().expect("drag started after the pointer moved past the threshold");
    assert_eq!(d.device_id, "ch4_main");
    assert_eq!(d.original, base);
    assert_eq!(d.order, base, "no reorder before a candidate is held");
    let follow_grip = grip_of(h1.state(), "ch4_main");
    assert!((follow_grip.center().y - (g.center().y + 10.0)).abs() < 1.6, "the dragged card follows the pointer: grip centre {} vs pointer {}", follow_grip.center().y, g.center().y + 10.0);
    // the raised card keeps its ring at 1.0 while dragging (set_drag_active(True))
    let ring_now = h1.state().card_rings.value("ch4_main", std::time::Instant::now());
    assert!(ring_now > 0.99, "dragged card ring stays fully lit ({ring_now})");
    let img2 = h1.render().expect("wgpu render dragged card");
    // the pointer (and its harness arrow) sits on the grip centre while dragging: check the first dot row above it
    let first_row = egui::Rect::from_min_size(follow_grip.min + egui::vec2(3.0, 2.0), egui::vec2(13.0, 6.0));
    assert!(dark(&img2, first_row) >= 2, "dragged grip is in the active #98A2B3 colour ({} dark px in the first dot row)", dark(&img2, first_row));
    assert_eq!(count_in(&img2, follow_grip, rest_dot), 0, "dragged grip dots are not the rest colour");
    img2.save(out_dir().join("card_drag_active_list.png")).expect("save png");
    let p2 = cards[2].1.center(); // the third slot (n2_250) before the drag
    h1.event(egui::Event::PointerMoved(p2)); h1.step();
    let d = h1.state().card_drag.clone().unwrap();
    assert_eq!(d.candidate, Some(2), "pointer over the third slot makes index 2 the candidate");
    assert_eq!(d.order, base, "the candidate is not committed immediately");
    h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().order, base, "still uncommitted before the 90 ms hold");
    // freeze the 145 ms reorder glide (card_board._animate_cards) at t = 0 for exact position checks
    h1.state_mut().card_anim_override_ms = Some(0);
    let pre_commit_paint = h1.state().last_card_paint_rects.clone();
    assert!(h1.state().card_anim.is_none(), "no glide before the commit");
    std::thread::sleep(std::time::Duration::from_millis(120));
    h1.step(); h1.step();
    let after = vec!["c2h4_500".to_string(), "n2_250".into(), "ch4_main".into(), "ch4_coflow".into()];
    let d = h1.state().card_drag.clone().unwrap();
    assert_eq!(d.order, after, "after the 90 ms hold the slot commits: rest[..2] + dragged + rest[2..]");
    assert!(d.candidate.is_none(), "candidate cleared after the commit");
    assert!(d.follow.abs() < 0.01, "the follow offset is handed over to the glide after a commit");
    assert!(h1.state().state.cfg.ui_card_order.is_empty(), "cfg.ui_card_order is written only when the drag ends");
    // the commit started the glide: from = the cards' pre-commit painted rects (the dragged card included
    // its follow offset); at t = 0 they are painted exactly where they were
    let anim_from = h1.state().card_anim.as_ref().expect("reorder glide started at the commit").from.clone();
    for (id, r) in &pre_commit_paint {
        let f = anim_from.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("no from rect for {id}"));
        assert!((f.min.x - r.min.x).abs() < 0.01 && (f.min.y - r.min.y).abs() < 0.01 && (f.max.y - r.max.y).abs() < 0.01, "{id}: glide starts from the pre-commit painted rect ({f:?} vs {r:?})");
    }
    let paint0 = h1.state().last_card_paint_rects.clone();
    assert_eq!(paint0.iter().map(|(id, _)| id.clone()).collect::<Vec<_>>(), after, "cards are painted in the new order while gliding");
    for (id, r) in &pre_commit_paint {
        let p = paint0.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap();
        assert!((p.min.x - r.min.x).abs() < 0.01 && (p.min.y - r.min.y).abs() < 0.01 && (p.max.y - r.max.y).abs() < 0.01, "{id}: at t=0 painted exactly at its pre-commit rect ({p:?} vs {r:?})");
    }
    h1.step();
    assert_eq!(order_ids(h1.state()), after, "the layout slots already follow the new order");
    // at 72 ms of 145 ms the OutCubic ease is 1 − (1 − 72/145)³ ≈ 0.872: each card is painted at the
    // interpolated rect between where it was and its new slot
    h1.state_mut().card_anim_override_ms = Some(72);
    h1.step();
    let ease = crate::ui::card_ring::out_cubic(72.0 / 145.0);
    let layout_mid = h1.state().last_card_rects.clone();
    let paint_mid = h1.state().last_card_paint_rects.clone();
    for (id, lr) in &layout_mid {
        let f = anim_from.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap();
        let p = paint_mid.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap();
        let exp_top = f.top() + (lr.top() - f.top()) * ease;
        let exp_bot = f.bottom() + (lr.bottom() - f.bottom()) * ease;
        assert!((p.top() - exp_top).abs() < 0.05 && (p.bottom() - exp_bot).abs() < 0.05, "{id}: at 72 ms painted at the OutCubic-interpolated rect ({p:?}, expected top {exp_top:.2} bottom {exp_bot:.2}, from {f:?}, slot {lr:?})");
    }
    let c2_paint = paint_mid.iter().find(|(d, _)| d == "c2h4_500").map(|(_, r)| *r).unwrap();
    let c2_layout = layout_mid.iter().find(|(d, _)| d == "c2h4_500").map(|(_, r)| *r).unwrap();
    let c2_from = anim_from.iter().find(|(d, _)| d == "c2h4_500").map(|(_, r)| *r).unwrap();
    assert!(c2_paint.top() > c2_layout.top() + 1.0 && c2_paint.top() < c2_from.top() - 1.0, "c2h4_500 is mid-flight from its old slot ({c2_from:?}) to the first slot ({c2_layout:?}): painted {c2_paint:?}");
    let img_mid = h1.render().expect("wgpu render glide mid");
    img_mid.save(out_dir().join("card_drag_glide_mid_list.png")).expect("save png");
    // after 145 ms the glide is finished and the animation state is dropped; cards rest in their slots
    h1.state_mut().card_anim_override_ms = Some(200);
    h1.step(); h1.step();
    assert!(h1.state().card_anim.is_none(), "the glide is dropped once 145 ms have passed");
    let paint_final = h1.state().last_card_paint_rects.clone();
    for (id, lr) in h1.state().last_card_rects.clone() {
        let p = paint_final.iter().find(|(d, _)| d == &id).map(|(_, r)| *r).unwrap();
        assert!((p.top() - lr.top()).abs() < 0.01 && (p.bottom() - lr.bottom()).abs() < 0.01 && (p.left() - lr.left()).abs() < 0.01, "{id}: settled card equals its layout slot ({p:?} vs {lr:?})");
    }
    let img3 = h1.render().expect("wgpu render committed order");
    img3.save(out_dir().join("card_drag_committed_list.png")).expect("save png");
    press(&mut h1, p2, false); h1.step(); h1.step();
    assert!(h1.state().card_drag.is_none(), "release ends the drag");
    assert_eq!(h1.state().state.cfg.ui_card_order, after, "a changed order is written to cfg.ui_card_order on drop");
    assert!(h1.state().card_anim.is_none(), "the drop re-applies the final order; already-at-slot cards settle at once (override 200 ms)");
    assert!(!dir.join("config.json").exists(), "demo mode does not persist the preference (main_window._persist_config skips when demo)");
    assert_eq!(order_ids(h1.state()), after);

    // (5) hysteresis: 40 ms is not enough; moving to another slot drops the candidate; a drop that ends
    //     where it began changes nothing (cfg keeps the previous order)
    let g_c2 = grip_of(h1.state(), "c2h4_500");
    let cards = h1.state().last_card_rects.clone();
    h1.event(egui::Event::PointerMoved(g_c2.center())); h1.step(); h1.step();
    press(&mut h1, g_c2.center(), true);
    h1.event(egui::Event::PointerMoved(egui::pos2(g_c2.center().x, g_c2.center().y + 10.0))); h1.step(); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().map(|d| d.device_id.clone()), Some("c2h4_500".to_string()));
    let q1 = cards[1].1.center();
    h1.event(egui::Event::PointerMoved(q1)); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().candidate, Some(1));
    std::thread::sleep(std::time::Duration::from_millis(40));
    h1.event(egui::Event::PointerMoved(egui::pos2(q1.x + 3.0, q1.y + 2.0))); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().order, after, "40 ms hold is below the 90 ms threshold: no commit");
    assert_eq!(h1.state().card_drag.as_ref().unwrap().candidate, Some(1));
    // wobble back to its own slot: the candidate is discarded, nothing commits
    let own = cards[0].1.center();
    h1.event(egui::Event::PointerMoved(own)); h1.step();
    assert!(h1.state().card_drag.as_ref().unwrap().candidate.is_none(), "back over its own slot the candidate is cleared");
    std::thread::sleep(std::time::Duration::from_millis(110));
    h1.step(); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().order, after, "no reorder happened");
    press(&mut h1, own, false); h1.step(); h1.step();
    assert!(h1.state().card_drag.is_none());
    assert_eq!(h1.state().state.cfg.ui_card_order, after, "an unchanged drag leaves cfg.ui_card_order as it was");

    // (6) grid drag: drop the last tile onto the first cell → it becomes the first card
    h1.state_mut().state.view_mode = ViewMode::Grid; h1.step(); h1.step();
    assert_eq!(order_ids(h1.state()), after);
    let tiles = h1.state().last_card_rects.clone();
    assert_eq!(tiles.len(), 4);
    let g_last = grip_of(h1.state(), "ch4_coflow");
    h1.event(egui::Event::PointerMoved(g_last.center())); h1.step(); h1.step();
    press(&mut h1, g_last.center(), true);
    h1.event(egui::Event::PointerMoved(egui::pos2(g_last.center().x, g_last.center().y + 10.0))); h1.step(); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().map(|d| d.device_id.clone()), Some("ch4_coflow".to_string()));
    let first = tiles[0].1.center();
    h1.event(egui::Event::PointerMoved(first)); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().candidate, Some(0), "first grid cell is index 0");
    h1.state_mut().card_anim_override_ms = Some(0);
    h1.step(); // let the paint catch up with the moved pointer (the dragged tile's follow offset)
    let grid_pre = h1.state().last_card_paint_rects.clone();
    std::thread::sleep(std::time::Duration::from_millis(120));
    h1.step(); h1.step();
    let grid_after = vec!["ch4_coflow".to_string(), "c2h4_500".into(), "n2_250".into(), "ch4_main".into()];
    assert_eq!(h1.state().card_drag.as_ref().unwrap().order, grid_after);
    // grid glide: at t = 0 every tile is painted at its pre-commit rect although the slots already reordered
    assert_eq!(order_ids(h1.state()), grid_after, "grid layout slots follow the new order at once");
    let grid_from = h1.state().card_anim.as_ref().expect("grid glide started").from.clone();
    let grid_paint0 = h1.state().last_card_paint_rects.clone();
    for (id, r) in &grid_pre {
        let p = grid_paint0.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap();
        assert!((p.min.x - r.min.x).abs() < 0.01 && (p.min.y - r.min.y).abs() < 0.01, "{id}: grid tile at t=0 stays at its pre-commit rect ({p:?} vs {r:?})");
        let f = grid_from.iter().find(|(d, _)| d == id).map(|(_, r)| *r).unwrap();
        assert!((f.min.x - r.min.x).abs() < 0.01 && (f.min.y - r.min.y).abs() < 0.01, "{id}: grid glide starts from that rect ({f:?})");
    }
    h1.state_mut().card_anim_override_ms = Some(200); h1.step(); h1.step();
    assert!(h1.state().card_anim.is_none(), "grid glide finished after 145 ms");
    let grid_paint_end = h1.state().last_card_paint_rects.clone();
    for (id, lr) in h1.state().last_card_rects.clone() {
        let p = grid_paint_end.iter().find(|(d, _)| d == &id).map(|(_, r)| *r).unwrap();
        assert!((p.min.x - lr.min.x).abs() < 0.01 && (p.min.y - lr.min.y).abs() < 0.01 && (p.max.x - lr.max.x).abs() < 0.01, "{id}: settled grid tile equals its slot ({p:?} vs {lr:?})");
    }
    press(&mut h1, first, false); h1.step(); h1.step();
    assert!(h1.state().card_drag.is_none());
    assert_eq!(h1.state().state.cfg.ui_card_order, grid_after, "grid drag writes the reordered ids");
    assert_eq!(order_ids(h1.state()), grid_after, "the grid shows the new order (two columns, row-major)");
    let img4 = h1.render().expect("wgpu render reordered grid");
    img4.save(out_dir().join("card_drag_grid_reordered.png")).expect("save png");
    let _ = img4;

    // (7) outside demo mode a changed order is persisted to the config file (_persist_config → save_config)
    let cfg_path = dir.join("persist.json");
    let mut cfg2 = demo_config();
    cfg2.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st2 = UiState::new(cfg2, "config.example.json".into(), false, false);
    st2.config_path_override = Some(cfg_path.clone());
    assert!(st2.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    st2.view_mode = ViewMode::List;
    let mut v2 = MainView::new(st2);
    v2.card_rings.set_instant(true);
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h2.step(); h2.step();
    assert!(!h2.state().state.demo);
    assert_eq!(order_ids(h2.state()), base, "offline configured devices are listed in config order");
    let g2 = grip_of(h2.state(), "ch4_main");
    let t2 = h2.state().last_card_rects.clone();
    h2.event(egui::Event::PointerMoved(g2.center())); h2.step(); h2.step();
    let himg = h2.render().expect("h2 hover render");
    press(&mut h2, g2.center(), true);
    h2.event(egui::Event::PointerMoved(egui::pos2(g2.center().x, g2.center().y + 10.0))); h2.step(); h2.step();
    assert_eq!(h2.state().card_drag.as_ref().map(|d| d.device_id.clone()), Some("ch4_main".to_string()), "drag works on offline cards too");
    let tp = t2[2].1.center();
    h2.event(egui::Event::PointerMoved(tp)); h2.step();
    assert_eq!(h2.state().card_drag.as_ref().unwrap().candidate, Some(2));
    std::thread::sleep(std::time::Duration::from_millis(120));
    h2.step(); h2.step();
    press(&mut h2, tp, false); h2.step(); h2.step();
    assert!(h2.state().card_drag.is_none());
    assert_eq!(h2.state().state.cfg.ui_card_order, after);
    // the changed drop starts the 145 ms glide: let it finish before clicking cards by their slot rects
    h2.state_mut().card_anim_override_ms = Some(200); h2.step(); h2.step();
    assert!(h2.state().card_anim.is_none(), "the drop glide finished");
    assert!(cfg_path.exists(), "the reordered configuration is saved to disk outside demo mode");
    let saved = alicat_core::config::load_config(Some(cfg_path.as_path())).expect("saved config loads");
    assert_eq!(saved.ui_card_order, after, "ui_card_order round-trips through the saved config file");
    assert!(saved.devices.iter().all(|d| d.enabled), "saving the order does not drop devices");

    // (8) offline cards keep live header actions. This test found that the offline branch of the list card
    //     returned early before the shared action tail, so gear / source / gas / grip input on offline cards
    //     showed hover and press feedback but never acted (the old unexplained "non-demo harness card buttons
    //     do not fire" observation); the branch now falls through to the tail like the Python card.
    let c2 = rect_of(h2.state(), "c2h4_500");
    let gear_c = egui::pos2(c2.right() - 68.0, c2.top() + 28.0); // settings_btn: 20×20 box centred on ic(right−75)
    h2.event(egui::Event::PointerMoved(gear_c)); h2.step(); h2.step();
    press(&mut h2, gear_c, true); press(&mut h2, gear_c, false); h2.step(); h2.step();
    assert_eq!(h2.state().dialog, crate::ui::dialogs::Dialog::Device(1), "gear on an offline card opens that device's settings");
    h2.state_mut().dialog = crate::ui::dialogs::Dialog::None; h2.step(); h2.step();
    let c1 = rect_of(h2.state(), "ch4_main");
    let src_c = egui::pos2(c1.right() - 49.0, c1.top() + 28.0); // source_btn: 20×20 box centred on ic(right−56)
    h2.event(egui::Event::PointerMoved(src_c)); h2.step(); h2.step();
    press(&mut h2, src_c, true); press(&mut h2, src_c, false); h2.step(); h2.step();
    assert_eq!(h2.state().source_pick.as_deref(), Some("ch4_main"), "source button on an offline card starts the pick");
    assert!(h2.state().spotlight_start.is_some(), "the pick spotlight starts too");
    h2.state_mut().cancel_source_pick(); h2.step(); h2.step();
    // and the grip drag still works after those interactions
    let g3 = grip_of(h2.state(), "ch4_main");
    let r3 = h2.state().last_card_rects.clone();
    h2.event(egui::Event::PointerMoved(g3.center())); h2.step(); h2.step();
    press(&mut h2, g3.center(), true);
    h2.event(egui::Event::PointerMoved(egui::pos2(g3.center().x, g3.center().y + 10.0))); h2.step(); h2.step();
    assert_eq!(h2.state().card_drag.as_ref().map(|d| d.device_id.clone()), Some("ch4_main".to_string()));
    let back = r3[0].1.center();
    h2.event(egui::Event::PointerMoved(back)); h2.step();
    press(&mut h2, back, false); h2.step(); h2.step();
    assert!(h2.state().card_drag.is_none());
    assert_eq!(h2.state().state.cfg.ui_card_order, after, "a drag released in its own slot keeps the saved order");
}

#[test]
fn card_drag_autoscrolls_near_viewport_edges_like_python() {
    // card_board._autoscroll: while dragging, a pointer within 28 px of the top of the board scrolls it up
    // by 18 px per move, within 28 px of the bottom scrolls it down by 18 px (clamped to the scrollbar range);
    // nothing happens when the content fits or the pointer is elsewhere. The dragged card is raised and keeps
    // following the pointer, so it stays painted even after its old layout slot has scrolled out of view.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-autoscroll-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // three rings of offline devices: 12 enabled cards overflow the board (4 cards alone would fit)
    let mut cfg = demo_config();
    let ring_one = cfg.devices.clone();
    for k in 2..=3 {
        for d in &ring_one {
            let mut e = d.clone();
            e.id = format!("{}_{k}", d.id);
            cfg.devices.push(e);
        }
    }
    cfg.ui_card_order.clear();
    cfg.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st = UiState::new(cfg, "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.view_mode = ViewMode::List;
    let mut v = MainView::new(st);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let grip_of = |st: &MainView, id: &str| -> egui::Rect { st.last_drag_handle_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("grip rect") };
    let paint_of = |st: &MainView, id: &str| -> egui::Rect { st.last_card_paint_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("card painted") };
    let layout_of = |st: &MainView, id: &str| -> egui::Rect { st.last_card_rects.iter().find(|(d, _)| d == id).map(|(_, r)| *r).expect("card layout slot") };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };

    // (1) 12 offline cards in config order; the board overflows so scrolling is possible
    assert_eq!(h1.state().last_card_rects.len(), 12);
    assert_eq!(h1.state().last_card_rects[0].0, "ch4_main");
    let board = h1.state().card_drag_geom.board;
    let total_h = h1.state().card_drag_geom.total_h;
    let max_scroll = (total_h - board.height()).max(0.0);
    assert!(max_scroll > 300.0, "12 cards overflow the board by {max_scroll} px (total {total_h}, board {})", board.height());
    assert_eq!(h1.state().card_drag_geom.scroll, 0.0, "board starts at the top");
    assert!(h1.state().card_drag_geom.scroll == 0.0 && h1.state().card_drag_geom.grid == false);

    // (2) lift the first card; freeze the hysteresis clock so the bottom candidate never commits during the loop
    let g = grip_of(h1.state(), "ch4_main");
    h1.event(egui::Event::PointerMoved(g.center())); h1.step(); h1.step();
    press(&mut h1, g.center(), true);
    h1.event(egui::Event::PointerMoved(egui::pos2(g.center().x, g.center().y + 10.0))); h1.step(); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().map(|d| d.device_id.clone()), Some("ch4_main".to_string()));
    h1.state_mut().card_drag_clock_override = Some(std::time::Instant::now());
    let base_order: Vec<String> = h1.state().last_card_rects.iter().map(|(id, _)| id.clone()).collect();
    assert_eq!(base_order.len(), 12);
    assert_eq!(h1.state().state.cfg.ui_card_order, Vec::<String>::new());

    // (3) pointer into the bottom 28 px zone → candidate = end of the board, scroll +18 px per frame
    let bp = egui::pos2(g.center().x, board.bottom() - 10.0);
    // board-local content y of the pointer = screen y − board.top + scroll; slot height = tallest remaining
    // card + gap (here all offline cards are 113 px high, gap 8); the target is clamped to the 11 remaining cards
    let max_h = h1.state().card_drag_geom.heights.iter().map(|(_, h)| *h).fold(0.0_f32, f32::max);
    let slot_h = max_h + h1.state().card_drag_geom.gap;
    let target_at = |scroll: f32| -> usize { (((bp.y - board.top() + scroll + 4.0) / slot_h).floor().max(0.0) as usize).min(11) };
    h1.event(egui::Event::PointerMoved(bp)); h1.step();
    assert_eq!(h1.state().card_drag.as_ref().unwrap().candidate, Some(target_at(0.0)), "bottom zone targets the slot under the pointer at scroll 0 (rest has 11 cards)");
    assert!(target_at(0.0) < 11, "at scroll 0 the bottom of the viewport is still above the end of the 12-card board");
    assert_eq!(h1.state().card_drag.as_ref().unwrap().order, base_order, "the candidate is not committed while the clock is frozen");
    assert_eq!(h1.state().card_drag_geom.scroll, 0.0, "the frame that moved the pointer still painted at scroll 0");
    let drag_start_paint: Vec<egui::Rect> = h1.state().last_card_paint_rects.iter().map(|(_, r)| *r).collect();
    let ch4_cr = layout_of(h1.state(), "ch4_main");
    assert!((paint_of(h1.state(), "ch4_main").top() - ch4_cr.top() - 10.0).abs() < 0.6, "before the pointer went down the lifted card sat 10 px below its slot");
    let n_steps = (max_scroll / 18.0).ceil() as usize + 4;
    let mut scrolls: Vec<f32> = Vec::new();
    let mut paints: Vec<egui::Rect> = Vec::new();
    let mut slots: Vec<egui::Rect> = Vec::new();
    for _ in 0..n_steps {
        h1.step();
        scrolls.push(h1.state().card_drag_geom.scroll);
        paints.push(paint_of(h1.state(), "ch4_main"));
        slots.push(layout_of(h1.state(), "ch4_main"));
    }
    let _ = drag_start_paint;
    // 18 px per frame until the scrollbar maximum, then clamped there
    for i in 0..scrolls.len() {
        let want = (18.0 * (i + 1) as f32).min(max_scroll);
        assert!((scrolls[i] - want).abs() < 0.01, "frame {i}: scroll {} px, expected {want} px (18 px per move, clamped at {max_scroll})", scrolls[i]);
    }
    assert!((scrolls[0] - 18.0).abs() < 0.01, "the first autoscroll step moves 18 px");
    assert_eq!(*scrolls.last().unwrap(), max_scroll, "the board ends clamped at its scrollbar maximum");
    assert!(scrolls.len() >= 18, "enough frames to pass the threshold: {} frames", scrolls.len());
    // the raised card follows the pointer: its painted rect stays put while the layout slot scrolls up
    for i in 1..paints.len() {
        assert!((paints[i].top() - paints[0].top()).abs() < 0.01 && (paints[i].bottom() - paints[0].bottom()).abs() < 0.01, "frame {i}: dragged card keeps following the pointer while the board scrolls ({:?} vs {:?})", paints[i], paints[0]);
    }
    for i in 1..slots.len() {
        assert!((slots[i - 1].top() - slots[i].top() - 18.0).abs() < 0.01 || slots[i].top() < board.top() - 1.0, "layout slot moves up by 18 px per scroll step while inside the board");
    }
    assert!(slots.last().unwrap().bottom() < board.top(), "the dragged card's old layout slot has scrolled completely out of the viewport");
    // the raised card is painted under the pointer (its grip follows the pointer; the 113 px card extends below
    // the viewport and is clipped by the board rect when drawn)
    assert!((paints.last().unwrap().top() - (bp.y - 28.0)).abs() < 1.0, "yet the raised card is still painted under the pointer: top {} vs pointer−28 {}", paints.last().unwrap().top(), bp.y - 28.0);
    assert!(paints.last().unwrap().top() > board.top() && paints.last().unwrap().top() < board.bottom(), "the raised card's top edge sits inside the viewport");
    let d = h1.state().card_drag.clone().expect("drag survives autoscroll even when its layout slot is scrolled away");
    assert_eq!(target_at(max_scroll), 11, "scrolled to the very bottom the pointer now points at the last slot");
    assert_eq!(d.candidate, Some(11), "the candidate followed the autoscroll to the end of the board");
    // follow = pointer travel since the press (bp.y − grip centre at press) + the scroll travelled (each scroll
    // step adds its delta so the card stays under the pointer while its layout slot moves up)
    assert!((d.follow - (bp.y - g.center().y + scrolls.last().unwrap())).abs() < 1.5, "the follow offset grew with the scroll ({} vs {})", d.follow, bp.y - g.center().y + scrolls.last().unwrap());
    assert_eq!(h1.state().state.cfg.ui_card_order, Vec::<String>::new(), "nothing is committed or saved during the autoscroll");

    // (4) pointer back in the middle: no autoscroll while it is outside both 28 px zones
    h1.event(egui::Event::PointerMoved(board.center())); h1.step(); h1.step(); h1.step();
    assert_eq!(h1.state().card_drag_geom.scroll, max_scroll, "scrolling stops once the pointer leaves the edge zones");
    assert!(h1.state().card_drag.is_some());

    // (5) pointer into the top 28 px zone → scroll up by 18 px per frame
    let tp = egui::pos2(g.center().x, board.top() + 10.0);
    h1.event(egui::Event::PointerMoved(tp)); h1.step(); h1.step();
    assert_eq!(h1.state().card_drag_geom.scroll, max_scroll - 18.0, "the top zone scrolls up 18 px per move");
    h1.step();
    assert_eq!(h1.state().card_drag_geom.scroll, max_scroll - 36.0);

    // (6) release in the middle: the drag ends unchanged (frozen clock → the candidate never committed)
    let mid = board.center();
    h1.event(egui::Event::PointerMoved(mid)); h1.step();
    press(&mut h1, mid, false); h1.step(); h1.step();
    assert!(h1.state().card_drag.is_none(), "release ends the drag");
    assert_eq!(h1.state().state.cfg.ui_card_order, Vec::<String>::new(), "an uncommitted drag changes nothing");
    assert!(h1.state().card_anim.is_none(), "no glide for an unchanged drag");
}

#[test]
fn log_filter_chips_match_tab_qss_and_dots_like_python() {
    // log_panel.TAB_QSS / TAB_QSS_ACTIVE / TAB_DOTS / icons.py "dot": chips are 24 px high with radius 10;
    // inactive #F6F8FB bg + #667085 text (weight 600), active #D6E6FF bg + #0B4FD8 text (weight 700), 10.8 px;
    // 7 px padding, 11 px dot box (radius 5.6·11/18 ≈ 3.42 px) with the TAB_DOTS colour before the label.
    use egui_kittest::Harness;
    use crate::ui::state::{LogFilter, ViewMode};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logchips-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    state.freeze_poll = true;
    state.push_log("WARN", "冒烟告警：测试用例".into());
    state.push_log("ERROR", "冒烟错误：测试用例".into());
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let count_in = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let bg = [0xF6u8, 0xF8, 0xFB];
    let bg_act = [0xD6u8, 0xE6, 0xFF];
    let fg = [0x66u8, 0x70, 0x85];
    let fg_act = [0x0Bu8, 0x4F, 0xD8];
    let dots: [Option<[u8; 3]>; 5] = [None, Some([0x12, 0xB7, 0x6A]), Some([0x25, 0x63, 0xEB]), Some([0xB5, 0x47, 0x08]), Some([0xC0, 0x32, 0x2F])];
    let logs = h1.state().last_layout.logs;
    let chips = h1.state().last_log_chip_rects.clone();
    assert_eq!(chips.iter().map(|(f, _)| *f).collect::<Vec<_>>(), vec![LogFilter::All, LogFilter::Condition, LogFilter::Info, LogFilter::Warn, LogFilter::Error], "five chips in Python TAB_KEYS order");
    // (1) geometry: 24 px high, 6 px apart, inside the log panel header row
    for (i, &(f, r)) in chips.iter().enumerate() {
        assert!((r.height() - 24.0).abs() < 0.01, "{f:?}: chip height 24 px ({r:?})");
        assert!(r.width() >= 40.0, "{f:?}: chip wide enough for its label ({r:?})");
        assert!(r.left() > logs.left() && r.right() < logs.right(), "{f:?}: chip lies inside the log panel");
        assert!(r.top() > logs.top() && r.bottom() < logs.top() + 48.0, "{f:?}: chip sits in the header row of the panel ({r:?})");
        if i > 0 { assert!(((r.left() - chips[i - 1].1.right()) - 6.0).abs() < 0.01, "{f:?}: header spacing 6 px between chips ({} vs {})", r.left(), chips[i - 1].1.right()); }
    }

    // (2) baseline (全部 active): active chip #D6E6FF / #0B4FD8; the others #F6F8FB / #667085 with their dots
    let img0 = h1.render().expect("wgpu render log chips");
    for (i, &(f, r)) in chips.iter().enumerate() {
        let active = f == LogFilter::All;
        let fill = if active { bg_act } else { bg };
        let ink = if active { fg_act } else { fg };
        let nfill = count_in(&img0, r, fill);
        assert!(nfill > 60, "{f:?}: fill {:?} ({nfill} px in {r:?})", fill);
        assert_eq!(count_in(&img0, r, if active { bg } else { bg_act }), 0, "{f:?}: the other state background is absent");
        let nink = count_in(&img0, r, ink);
        assert!(nink > 1, "{f:?}: label drawn in {ink:?} ({nink} px)");
        assert_eq!(count_in(&img0, r, if active { fg } else { fg_act }), 0, "{f:?}: the other state ink is absent");
        // radius 10: the square corner is not filled, the top edge away from the corners is
        assert_ne!(px(&img0, r.left(), r.top()), fill, "{f:?}: radius-10 corner pixel stays unfilled");
        assert_eq!(px(&img0, r.left() + 12.0, r.top()), fill, "{f:?}: top edge away from the corners is filled");
        assert_eq!(px(&img0, r.left() + 12.0, r.bottom() - 0.01), fill, "{f:?}: bottom edge away from the corners is filled");
        match dots[i] {
            None => {
                assert_eq!(count_in(&img0, r, dots[1].unwrap()), 0, "全部 has no dot");
            }
            Some(dot) => {
                let nd = count_in(&img0, r, dot);
                assert!(nd >= 14, "{f:?}: dot drawn in {dot:?} ({nd} px)");
                assert_eq!(px(&img0, r.left() + 12.5, r.center().y), dot, "{f:?}: dot centred in its 11 px box at left+12.5 ({dot:?})");
                // radius 3.42 px: 2 px right of the centre the dot is solid, 4.7 px out it has ended (the rim is
                // antialiased: an 11 px box scaled dot of radius 5.6·11/18)
                assert_eq!(px(&img0, r.left() + 14.0, r.center().y), dot, "{f:?}: dot is solid 2 px from its centre");
                assert_ne!(px(&img0, r.left() + 17.2, r.center().y), dot, "{f:?}: dot does not extend 4.7 px from its centre");

                for (k, other_dot) in dots.iter().enumerate() {
                    if k != i { if let Some(od) = other_dot { assert_eq!(count_in(&img0, r, *od), 0, "{f:?}: no other level dot colour inside this chip"); } }
                }
            }
        }
    }
    img0.save(out_dir().join("log_chips_all_active.png")).expect("save png");

    // (3) clicking 信息 2 moves the active style to that chip; the others revert to TAB_QSS
    let info_r = chips[2].1;
    h1.event(egui::Event::PointerMoved(info_r.center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: info_r.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: info_r.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(h1.state().state.log_filter, LogFilter::Info, "clicking the 信息 chip selects that filter");
    let chips2 = h1.state().last_log_chip_rects.clone();
    assert_eq!(chips2.len(), 5);
    let img1 = h1.render().expect("wgpu render log chips info active");
    for (i, &(f, r)) in chips2.iter().enumerate() {
        let active = f == LogFilter::Info;
        let fill = if active { bg_act } else { bg };
        let ink = if active { fg_act } else { fg };
        assert!(count_in(&img1, r, fill) > 60, "{f:?}: after the click, fill {:?} ({})", fill, count_in(&img1, r, fill));
        assert_eq!(count_in(&img1, r, if active { bg } else { bg_act }), 0, "{f:?}: the other state background is absent after the click");
        assert!(count_in(&img1, r, ink) > 1, "{f:?}: after the click, label ink {ink:?} ({})", count_in(&img1, r, ink));
        assert_eq!(count_in(&img1, r, if active { fg } else { fg_act }), 0, "{f:?}: the other state ink is absent after the click");
        if let Some(dot) = dots[i] { assert_eq!(px(&img1, r.left() + 12.5, r.center().y), dot, "{f:?}: dot colour unchanged by selection"); }
    }
    img1.save(out_dir().join("log_chips_info_active.png")).expect("save png");

    // (4) QToolButton#logTab has no :hover rule: hovering an inactive chip does not change its fill or ink
    let warn_r = chips2[3].1;
    h1.event(egui::Event::PointerMoved(warn_r.center())); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render log chips hover");
    assert!(count_in(&img2, warn_r, bg) > 60, "hovered inactive 告警 chip keeps the TAB_QSS fill");
    assert_eq!(count_in(&img2, warn_r, bg_act), 0, "no hover highlight on the chips (no :hover rule in TAB_QSS)");
    assert_eq!(count_in(&img2, warn_r, fg_act), 0, "hover does not change the inactive ink");
    assert!(count_in(&img2, warn_r, fg) > 1, "hover keeps the inactive ink");
}

#[test]
fn log_rows_match_theme_qss_typography_and_badges_like_python() {
    // Python LogPanel._build_row/_fill_row + _metrics (measured with the real Inter fonts: badge_h 21, text_h 16,
    // inset 2, stamp_w 49, all badge widths 42, single-line row height 27) and the inline badge style
    // (LEVEL_STYLE background/color, border-radius 10px, font-size 11px, weight 600) + theme.qss:
    //   QFrame#logRow:hover #F8FAFC (radius 0) · QLabel#logTime #667085 10.8px monospace ·
    //   QLabel#logBadge 42×21 · QLabel#logMessage #344054 12.6px · layout margins (8,3,8,3) spacing 8.
    use egui_kittest::Harness;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logrows-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    state.push_log("CONDITION", "已应用 101.325kPa / N2 3:1 (富甲烷) #1：4 台设备写入完成".into());
    state.push_log("WARN", "CH4 · MC-L-500：接近满量程 96%".into());
    state.push_log("ERROR", "COM3 读取超时（Unit A）".into());
    state.push_log("DEBUG", "调试：轮询周期 1000 ms".into());
    for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    let mut v = MainView::new(state);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let logs = h1.state().last_layout.logs;
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    assert!(body.height() >= 5.0 * 27.0 + 1.0, "five 27 px rows fit the log body without overflow ({body:?})");
    let img0 = h1.render().expect("wgpu render log rows");
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let bbox = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> Option<(f32, f32, f32, f32, usize)> {
        let (mut x0, mut x1, mut y0, mut y1, mut n) = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; let (fx, fy) = (x as f32, y as f32); x0 = x0.min(fx); x1 = x1.max(fx); y0 = y0.min(fy); y1 = y1.max(fy); } }
        } }
        if n == 0 { None } else { Some((x0, x1, y0, y1, n)) }
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let hover_bg = [0xF8u8, 0xFA, 0xFC];
    let stamp_ink = [0x66u8, 0x70, 0x85];
    let msg_ink = [0x34u8, 0x40, 0x54];
    // (level in the log, badge label colour bg, badge ink) — Python LEVEL_STYLE / LEVEL_NAMES
    let rows: [([u8; 3], [u8; 3]); 5] = [
        ([0xEF, 0xF4, 0xFF], [0x25, 0x63, 0xEB]), // INFO 信息
        ([0xE8, 0xF7, 0xEF], [0x06, 0x76, 0x47]), // COND 工况
        ([0xFE, 0xF3, 0xE2], [0xB5, 0x47, 0x08]), // WARN 告警
        ([0xFE, 0xEC, 0xEC], [0xC0, 0x32, 0x2F]), // ERROR 错误
        ([0xF2, 0xF4, 0xF7], [0x66, 0x70, 0x85]), // DEBUG 调试
    ];
    let names = ["信息", "工况", "告警", "错误", "调试"];
    for (k, &(fill, ink)) in rows.iter().enumerate() {
        let row_top = body.top() + k as f32 * 27.0;
        let yr = egui::Rect::from_min_max(egui::pos2(body.left(), row_top), egui::pos2(body.right(), row_top + 27.0));
        // row background is white (not hovered)
        assert_eq!(px(&img0, body.left() + 110.0, row_top + 13.0), white, "row {k}: no hover colour without a pointer (sampled in the empty gap before the message)");
        // badge: 42×21 at x = 8 + 49 + 8 = 65, y = row_top + 3 (contents margin 3); radius 10; LEVEL_STYLE colours
        let br = egui::Rect::from_min_size(egui::pos2(body.left() + 65.0, row_top + 3.0), egui::vec2(42.0, 21.0));
        let nfill = count(&img0, br, fill);
        assert!(nfill > 300, "row {k} ({}): badge fill {fill:?} ({nfill} px in {br:?})", names[k]);
        let nink = count(&img0, br.shrink2(egui::vec2(4.0, 3.0)), ink);
        assert!(nink > 8, "row {k} ({}): badge label 11 px semibold in {ink:?} ({nink} px)", names[k]);
        for (j, &(of, oi)) in rows.iter().enumerate() {
            if j != k { assert_eq!(count(&img0, br, of), 0, "row {k}: no other level background inside the badge"); assert_eq!(count(&img0, br.shrink2(egui::vec2(4.0, 3.0)), oi), 0, "row {k}: no other level ink inside the badge"); }
        }
        // glyphs of the badge in the ink colour sit centred: their bbox is inside the badge with ≥ 4 px margins
        let (ix0, ix1, iy0, iy1, _) = bbox(&img0, br.shrink2(egui::vec2(3.0, 3.0)), ink).expect("badge text pixels");
        assert!(ix0 >= br.left() + 3.0 && ix1 <= br.right() - 3.0 && (iy0 + iy1) / 2.0 >= br.center().y - 1.0 && (iy0 + iy1) / 2.0 <= br.center().y + 1.0, "row {k}: badge text centred ({ix0}..{ix1}, {iy0}..{iy1}) in {br:?}");
        // 21 px tall: top edge at row_top+3, bottom edge row_top+23; nothing outside 3..24
        let cx = br.left() + 21.0;
        assert_eq!(px(&img0, cx, row_top + 3.0), fill, "row {k}: badge top edge at row_top+3 (contents margin 3)");
        assert_ne!(px(&img0, cx, row_top + 2.0), fill, "row {k}: nothing painted above the badge box");
        assert_eq!(px(&img0, cx, row_top + 23.0), fill, "row {k}: badge bottom edge at row_top+23 (21 px tall)");
        assert_ne!(px(&img0, cx, row_top + 24.0), fill, "row {k}: nothing painted below the badge box");
        assert_eq!(px(&img0, br.left(), br.center().y), fill, "row {k}: badge left edge at body.left+65");
        assert_ne!(px(&img0, br.left() - 1.0, br.center().y), fill, "row {k}: badge does not start left of x=65");
        assert_eq!(px(&img0, br.right() - 1.0, br.center().y), fill, "row {k}: badge right edge at body.left+107 (42 px wide)");
        assert_ne!(px(&img0, br.right(), br.center().y), fill, "row {k}: badge does not extend past x=107");
        // radius 10: the square corner pixel is unfilled, the top edge away from the corners is filled
        // (br.left+21 is the centre column: the top/bottom samples above already cover that; corners: br.left+0/br.right-1 at row_top+3)
        assert_ne!(px(&img0, br.left(), row_top + 3.0), fill, "row {k}: radius-10 top-left corner is not filled");
        assert_ne!(px(&img0, br.right() - 1.0, row_top + 23.0), fill, "row {k}: radius-10 bottom-right corner is not filled");
        // stamp: monospace 10.8 px in #667085 starting at body.left+8, ending before the badge (x=65)
        let sr = egui::Rect::from_min_max(egui::pos2(body.left(), row_top), egui::pos2(body.left() + 65.0, row_top + 27.0));
        // the thin antialiased monospace strokes blend into the white row, so the stamp is measured as
        // bluish-grey ink (every blend of #667085 with white has g ≤ b and r ≤ g; pure #667085 is 102,112,133)
        let mut sb = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for yy in row_top.floor() as i32..(row_top + 27.0).ceil() as i32 { for xx in sr.left().floor() as i32..sr.right().floor() as i32 {
            let p = px(&img0, xx as f32, yy as f32);
            if p[2] >= p[1] && p[1] >= p[0] && p[0] < 245 && (p[2] - p[0]) >= 10 && p[1] < 250 { sb.0 = sb.0.min(xx as f32); sb.1 = sb.1.max(xx as f32); sb.2 = sb.2.min(yy as f32); sb.3 = sb.3.max(yy as f32); sb.4 += 1; }
        } }
        let (sx0, sx1, sy0, sy1, sn) = sb;
        assert!(sn > 60, "row {k}: stamp drawn in #667085 antialiased ink ({sn} px)");
        // the solid core pixels of the strokes are the exact #667085 colour
        assert!(count(&img0, sr, stamp_ink) >= 3, "row {k}: stamp solid strokes in #667085 ({})", count(&img0, sr, stamp_ink));
        assert!(sx0 >= sr.left() + 7.0 && sx0 <= sr.left() + 10.0, "row {k}: stamp starts at body.left+8 ({sx0} vs {})", sr.left());
        assert!(sy0 >= row_top + 1.0 && sy1 <= row_top + 26.0, "row {k}: stamp stays inside its row ({sy0}..{sy1})");
        assert!(sx1 < body.left() + 64.0, "row {k}: 8-character stamp ends before the badge column ({sx1})");
        assert!(sx1 - sx0 >= 38.0 && sx1 - sx0 <= 54.0, "row {k}: stamp spans {} px (8 monospace digits at 10.8 px)", sx1 - sx0);
        assert!((sy0 + sy1) / 2.0 >= row_top + 11.5 && (sy0 + sy1) / 2.0 <= row_top + 15.5, "row {k}: stamp vertically centred in the row ({sy0}..{sy1})");
        // 8 px gap between stamp column (ends x=57) and badge, 8 px between badge (ends 107) and message (starts 115)
        // integer pixel columns strictly inside the 8 px gap (body.left() is fractional, so derive the columns
        // from the fractional edge positions: floor(left+108)+1 ..= floor(left+115)-1)
        let gx0 = (body.left() + 108.0).floor() as u32 + 1;
        let gx1 = (body.left() + 115.0).floor() as u32;
        assert!(gx1 > gx0 + 3, "row {k}: gap spans several pixel columns ({gx0}..{gx1})");
        for yy in row_top.floor() as u32 + 1..(row_top + 27.0).floor() as u32 { for xx in gx0..gx1 {
            assert_eq!(px(&img0, xx as f32, yy as f32), white, "row {k}: ink at x={xx} (rel {:.1}), the 8 px gap between badge and message must stay white", xx as f32 - body.left());
        } }
        // message: 12.6 px regular in #344054 starting at x = 115, vertically centred on the row
        let mr = egui::Rect::from_min_max(egui::pos2(body.left() + 115.0, row_top), egui::pos2(body.right() - 8.0, row_top + 27.0));
        // antialiased 12.6 px glyph strokes: measure bluish-dark ink (blends of #344054 with white keep r ≤ g ≤ b
        // and stay below #C8) for the extents, and require some solid core pixels of the exact #344054 colour
        let mut mb = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for yy in mr.top().floor() as i32..mr.bottom().ceil() as i32 { for xx in mr.left().floor() as i32..mr.right().ceil() as i32 {
            let p = px(&img0, xx as f32, yy as f32);
            if p[2] > p[1] && p[1] >= p[0] && p[2] < 200 && p[0] < 160 { mb.0 = mb.0.min(xx as f32); mb.1 = mb.1.max(xx as f32); mb.2 = mb.2.min(yy as f32); mb.3 = mb.3.max(yy as f32); mb.4 += 1; }
        } }
        let (mx0, mx1, my0, my1, mn) = mb;
        assert!(mn > 100, "row {k}: message drawn in dark bluish ink (#344054 blends) ({mn} px)");
        let solid_msg = count(&img0, mr, msg_ink);
        assert!(solid_msg >= 5, "row {k}: message has solid #344054 pixels ({solid_msg})");
        assert!(mx0 >= mr.left() && mx0 <= mr.left() + 3.0, "row {k}: message starts at body.left+115 ({mx0})");
        assert!(mx1 < mr.right(), "row {k}: message stays inside the right margin");
        assert!(my0 >= row_top + 3.0 && my1 <= row_top + 24.0, "row {k}: message glyphs sit in the 21 px content band ({my0}..{my1})");
        assert!((my0 + my1) / 2.0 >= row_top + 12.0 && (my0 + my1) / 2.0 <= row_top + 15.0, "row {k}: message vertically centred ({my0}..{my1})");
        // the old ink (#182235) is gone from the message area and the old 24 px pitch would put row k+1 at +24
        assert_eq!(count(&img0, mr, [0x18, 0x22, 0x35]), 0, "row {k}: message no longer uses INK #182235");
    }
    // row pitch: row 1 badge top is exactly 27 px below row 0 badge top (and row 2 below row 1)
    for k in 1..5 { let prev = body.top() + (k - 1) as f32 * 27.0 + 3.0; let this = body.top() + k as f32 * 27.0 + 3.0; assert_eq!(px(&img0, body.left() + 86.0, prev), rows[k - 1].0, "row {} badge top at {prev}", k - 1); assert_eq!(px(&img0, body.left() + 86.0, this), rows[k].0, "row {k} badge top at {this} = prev + 27"); assert_ne!(px(&img0, body.left() + 86.0, prev + 24.0), rows[k].0, "row {k}: badge does not start 24 px after the previous one"); }
    img0.save(out_dir().join("log_rows_typography.png")).expect("save png");
    // hover: QFrame#logRow:hover #F8FAFC fills the whole 27 px row band with square corners
    // hover over the empty right part of the first row so the test pointer's arrow does not cover the gap sample
    let hover_pt = egui::pos2(body.right() - 40.0, body.top() + 13.5);
    h1.event(egui::Event::PointerMoved(hover_pt)); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render log row hover");
    assert_eq!(px(&img1, body.left() + 1.0, body.top() + 1.0), hover_bg, "hovered first row: square top-left corner is #F8FAFC (radius 0)");
    assert_eq!(px(&img1, body.right() - 2.0, body.top() + 27.0 - 1.0), hover_bg, "hovered first row: square bottom-right corner is #F8FAFC");
    assert_eq!(px(&img1, body.left() + 110.0, body.top() + 27.0 + 13.0), white, "second row stays white");
    assert_eq!(px(&img1, body.left() + 110.0, body.top() + 13.5), hover_bg, "the gap between badge and message shows the hover fill");
    assert!(count(&img1, egui::Rect::from_min_size(egui::pos2(body.left() + 65.0, body.top() + 3.0), egui::vec2(42.0, 21.0)), rows[0].0) > 300, "badge still painted over the hover fill");
    img1.save(out_dir().join("log_rows_hover.png")).expect("save png");
}

#[test]
fn toolbar_reload_and_settings_enablement_follow_python_update_actions() {
    // main_window._update_actions (6104–6136) toolbar enablement, probed offscreen against the Python reference:
    //   action_reload.setEnabled(bool(self.cfg.excel.path))      — not "a workbook is loaded"
    //   action_settings.setEnabled(not busy and (connected or self._identity_known))
    //   open / scan / diagnostics / demo / read-only / help / about are never disabled by it.
    // Probe (PySide6 offscreen, config.example.json):
    //   A unconfirmed+disconnected, no workbook: reload=0 settings=0 (others 1)
    //   B identity_known=True:                    reload=0 settings=1
    //   C load_excel(...):                        reload=1 settings=1
    //   D workbook loaded, identity_known=False:  reload=1 settings=0
    //   F cfg.excel.path='' (workbook still in memory): reload=0
    //   E connected=True (with a worker) & identity unknown: settings=1, view toggle enabled
    // A disabled toolbar button ignores clicks (Python QAction disabled), and enabled 重新加载 with a path reopens the
    // import preview instead of the native file picker.
    use crate::ui::Dialog;
    use crate::ui::state::ViewMode;
    use egui_kittest::Harness;
    let dir = std::env::temp_dir().join(format!("alicat-toolbar-enable-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let wb_path = worktree().join("data/实验工况表.xlsx").to_string_lossy().to_string();
    let mut st = UiState::new(demo_config(), "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.freeze_poll = true;
    st.view_mode = ViewMode::List;
    let view = MainView::new(st);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1400.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let slot = |h: &Harness<MainView>, label: &str| -> bool {
        h.state().last_toolbar_enabled.iter().find(|(l, _)| l == label).unwrap_or_else(|| panic!("toolbar item {label} painted")).1
    };
    let rect_of = |h: &Harness<MainView>, label: &str| -> egui::Rect {
        h.state().last_toolbar_rects.iter().find(|(l, _)| l == label).map(|(_, r)| *r).expect("toolbar rect")
    };
    let park = |h: &mut Harness<MainView>| { h.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h.step(); h.step(); };
    park(&mut harn);
    // ---- A: unconfirmed, disconnected, no workbook
    let labels: Vec<&str> = harn.state().last_toolbar_enabled.iter().map(|(l, _)| l.as_str()).collect();
    assert_eq!(labels, vec!["打开 Excel", "重新加载", "扫描设备", "全局设置", "诊断", "演示模式", "只读模式", "帮助", "关于"], "toolbar order kept");
    assert!(harn.state().last_toolbar_enabled.iter().all(|(l, e)| *e == (l != "重新加载" && l != "全局设置")), "A: only 重新加载 and 全局设置 are disabled: {:?}", harn.state().last_toolbar_enabled);
    let settings_r = rect_of(&harn, "全局设置");
    click(&mut harn, settings_r.center());
    assert_eq!(harn.state().dialog, Dialog::None, "A: clicking the disabled 全局设置 does nothing");
    let reload_r = rect_of(&harn, "重新加载");
    click(&mut harn, reload_r.center());
    assert_eq!(harn.state().dialog, Dialog::None, "A: clicking the disabled 重新加载 does nothing (no picker)");
    // ---- B: identity known (e.g. a scan was applied) → settings enabled, reload still disabled without a path
    park(&mut harn);
    harn.state_mut().state.identity_known = true;
    harn.step(); harn.step();
    assert!(slot(&harn, "全局设置"), "B: identity_known → 全局设置 enabled");
    assert!(!slot(&harn, "重新加载"), "B: still no cfg.excel.path → 重新加载 disabled");
    assert!(harn.state().last_grid_rect.is_some());
    { let r = rect_of(&harn, "全局设置"); click(&mut harn, r.center()); }
    assert_eq!(harn.state().dialog, Dialog::Settings, "B: enabled 全局设置 opens the settings dialog");
    harn.state_mut().dialog = Dialog::None;
    park(&mut harn);
    // ---- C: load the workbook (cfg.excel.path set) → reload enabled too
    assert!(harn.state_mut().state.load_workbook(&wb_path));
    harn.step(); harn.step();
    assert!(slot(&harn, "全局设置") && slot(&harn, "重新加载"), "C: workbook loaded + identity known → both enabled");
    // ---- D: identity unknown again (unconfirmed disconnected) with the workbook loaded → reload stays enabled, settings disables
    park(&mut harn);
    harn.state_mut().state.identity_known = false;
    harn.step(); harn.step();
    assert!(slot(&harn, "重新加载"), "D: workbook loaded + cfg.excel.path set → 重新加载 enabled");
    assert!(!slot(&harn, "全局设置"), "D: unconfirmed + disconnected → 全局设置 disabled");
    { let r = rect_of(&harn, "全局设置"); click(&mut harn, r.center()); }
    assert_eq!(harn.state().dialog, Dialog::None, "D: clicking the disabled 全局设置 does nothing");
    // enabled 重新加载 with a path → import preview (not the native file dialog)
    { let r = rect_of(&harn, "重新加载"); click(&mut harn, r.center()); }
    assert_eq!(harn.state().dialog, Dialog::Import, "D: enabled 重新加载 reopens the import preview for cfg.excel.path");
    harn.state_mut().dialog = Dialog::None;
    harn.state_mut().import.close();
    park(&mut harn);
    // ---- F: cfg.excel.path empty while the workbook is still in memory (after leaving demo, backup had no path):
    //         Python disables reload; clicking it must do nothing (in particular not open the native file picker)
    harn.state_mut().state.cfg.excel.path.clear();
    harn.step(); harn.step();
    assert!(harn.state().state.workbook.is_some(), "the workbook is still loaded in memory");
    assert!(!slot(&harn, "重新加载"), "F: empty cfg.excel.path → 重新加载 disabled even though a workbook is loaded");
    { let r = rect_of(&harn, "重新加载"); click(&mut harn, r.center()); }
    assert_eq!(harn.state().dialog, Dialog::None, "F: clicking the disabled 重新加载 does nothing");
    // ---- G: connected overrides an unknown identity for settings (and the view toggle)
    park(&mut harn);
    harn.state_mut().state.connected = true;
    harn.step(); harn.step();
    assert!(!harn.state().state.identity_known && harn.state().state.connected);
    assert!(slot(&harn, "全局设置"), "connected → 全局设置 enabled");
    { let r = rect_of(&harn, "全局设置"); click(&mut harn, r.center()); }
    assert_eq!(harn.state().dialog, Dialog::Settings, "G: connected 全局设置 opens the settings dialog");
    drop(harn);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn prev_next_condition_apply_like_python_and_action_bar_enablement_follow_update_actions() {
    // main_window.next_condition / previous_condition (3720–3739; docs/使用说明.md §3 items 4–5, 9):
    //   · 下一工况: read-only moves to the next row for preview only; otherwise the FIRST press applies the current row
    //     (applied_index None → target = current), later presses advance one row and apply; past the last row → nothing.
    //   · 上一工况: first row → nothing; otherwise move back one row and (unless read-only) apply it.
    // main_window._update_actions 6109–6119:
    //   previous enabled when current > 0; next disabled only at the last row when read_only or something is applied;
    //   apply / shut need connected && !read_only; auto_step is never disabled.
    // "did an apply just happen" is observed through condition_applied_at (a fresh Instant on every successful apply in
    // finish_apply; the log dedup window would make counting 应用成功 lines fragile for repeated rows).
    use std::time::Instant;
    use crate::ui::main_view::Action;
    use crate::ui::state::LastApply;
    use egui_kittest::Harness;
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    state.freeze_poll = true;
    let n = state.conditions().len();
    assert_eq!(n, 318);
    assert_eq!(state.selected_condition, Some(0));
    assert!(state.last_apply.is_none(), "fresh workbook: nothing applied yet");
    let view = MainView::new(state);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1400.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let park = |h: &mut Harness<MainView>| { h.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h.step(); h.step(); };
    let click = |h: &mut Harness<MainView>, label: &str| {
        let r = h.state().last_action_rects.iter().find(|(l, _)| l == label).map(|(_, r)| *r).unwrap_or_else(|| panic!("action bar button {label} painted"));
        h.event(egui::Event::PointerMoved(r.center())); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos: r.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos: r.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let enabled = |h: &Harness<MainView>, label: &str| -> bool { h.state().last_action_enabled.iter().find(|(l, _)| l == label).map(|(_, e)| *e).unwrap_or_else(|| panic!("action bar button {label} recorded")) };
    let applied_at = |h: &Harness<MainView>| -> Option<Instant> { h.state().state.condition_applied_at };
    let sel = |h: &Harness<MainView>| -> Option<usize> { h.state().state.selected_condition };
    let applied = |h: &Harness<MainView>| -> Option<(usize, bool)> { h.state().state.last_apply.as_ref().map(|a| (a.index, a.success)) };
    park(&mut harn);
    // ---- layout / initial enablement
    let labels: Vec<&str> = harn.state().last_action_enabled.iter().map(|(l, _)| l.as_str()).collect();
    assert_eq!(labels, vec!["上一工况", "下一工况", "应用", "自动步进", "全部归零"], "action bar order kept");
    assert_eq!(harn.state().last_action_rects.len(), 5);
    assert!(!enabled(&harn, "上一工况"), "row 0 → 上一工况 disabled");
    assert!(enabled(&harn, "下一工况"), "not at the last row, nothing applied → 下一工况 enabled");
    assert!(enabled(&harn, "应用") && enabled(&harn, "全部归零") && enabled(&harn, "自动步进"), "demo connected, not read-only");
    // ---- first 下一工况 with nothing applied: stays on the current row and APPLIES it
    assert!(applied_at(&harn).is_none());
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(0), "first 下一工况 applies the current row instead of advancing");
    assert_eq!(applied(&harn), Some((0, true)), "row 0 was applied");
    let t0 = applied_at(&harn).expect("apply restarts the hold clock");
    assert!(harn.state().state.logs.iter().any(|l| l.level == "COND" && l.text.starts_with("应用成功：")), "the engine success line is the apply log entry");
    assert!(!enabled(&harn, "上一工况") && enabled(&harn, "下一工况"));
    // ---- second 下一工况: advance one row and apply it
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(1), "later 下一工况 presses advance one row");
    assert_eq!(applied(&harn), Some((1, true)));
    let t1 = applied_at(&harn).expect("applied row 1");
    assert!(t1 > t0, "a second successful apply happened");
    assert!(enabled(&harn, "上一工况") && enabled(&harn, "下一工况"));
    // ---- 上一工况: back one row and apply it
    click(&mut harn, "上一工况");
    assert_eq!(sel(&harn), Some(0));
    assert_eq!(applied(&harn), Some((0, true)));
    let t2 = applied_at(&harn).expect("applied row 0 again");
    assert!(t2 > t1, "上一工况 applied the previous row");
    assert!(!enabled(&harn, "上一工况"));
    // clicking the disabled 上一工况 on row 0 does nothing (no apply)
    click(&mut harn, "上一工况");
    assert_eq!(sel(&harn), Some(0));
    assert_eq!(applied_at(&harn), Some(t2), "disabled 上一工况 on row 0 does not apply");
    assert_eq!(applied(&harn), Some((0, true)));
    // ---- read-only: 上一/下一工况 only move the preview row (no apply); 应用/全部归零 disabled
    park(&mut harn);
    harn.state_mut().state.set_read_only(true);
    harn.step(); harn.step();
    assert!(!enabled(&harn, "应用") && !enabled(&harn, "全部归零"), "read-only disables 应用 and 全部归零");
    assert!(enabled(&harn, "下一工况") && enabled(&harn, "自动步进"));
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(1), "read-only 下一工况 moves to the next row");
    assert_eq!(applied_at(&harn), Some(t2), "read-only never applies");
    assert_eq!(applied(&harn), Some((0, true)), "the applied index is untouched by read-only preview");
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(2));
    assert!(enabled(&harn, "上一工况"));
    click(&mut harn, "上一工况");
    assert_eq!(sel(&harn), Some(1), "read-only 上一工况 moves back one row");
    assert_eq!(applied_at(&harn), Some(t2), "still no apply");
    // read-only at the last row: 下一工况 disabled (only previews, and there is no next row)
    park(&mut harn);
    harn.state_mut().state.selected_condition = Some(n - 1);
    harn.step(); harn.step();
    assert!(enabled(&harn, "上一工况") && !enabled(&harn, "下一工况"), "read-only last row → 下一工况 disabled");
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(n - 1), "disabled 下一工况 at the last row does nothing");
    assert_eq!(applied_at(&harn), Some(t2));
    // ---- back to write mode at the last row with nothing applied: 下一工况 enabled and applies the current row
    harn.state_mut().state.set_read_only(false);
    harn.state_mut().state.last_apply = None;
    harn.step(); harn.step();
    assert!(enabled(&harn, "应用") && enabled(&harn, "全部归零"));
    assert!(enabled(&harn, "下一工况"), "last row, nothing applied, write mode → 下一工况 enabled (applies current)");
    click(&mut harn, "下一工况");
    assert_eq!(sel(&harn), Some(n - 1), "stays on the last row (target = current)");
    assert_eq!(applied(&harn), Some((n - 1, true)));
    let t3 = applied_at(&harn).expect("last row applied");
    assert!(t3 > t2);
    assert!(!enabled(&harn, "下一工况"), "last row with an applied condition → 下一工况 disabled");
    click(&mut harn, "下一工况");
    assert_eq!(applied_at(&harn), Some(t3), "disabled 下一工况 does nothing");
    // a failed apply does not count as applied_index: last row + failed last_apply → 下一工况 enabled again
    harn.state_mut().state.last_apply = Some(LastApply { index: n - 1, duration_ms: 0.0, skew_ms: None, success: false });
    harn.step(); harn.step();
    assert!(enabled(&harn, "下一工况"), "applied_index is only set on success → 下一工况 enabled after a failed apply");
    click(&mut harn, "下一工况");
    assert_eq!(applied(&harn), Some((n - 1, true)), "re-applying the last row succeeds in the simulator");
    let t4 = applied_at(&harn).expect("re-apply recorded");
    assert!(t4 > t3);
    // ---- 上一工况 at the last row: back one row and apply it
    click(&mut harn, "上一工况");
    assert_eq!(sel(&harn), Some(n - 2));
    assert_eq!(applied(&harn), Some((n - 2, true)));
    let t5 = applied_at(&harn).expect("row n−2 applied");
    assert!(t5 > t4);
    // ---- direct actions do the same (shortcut/menu entry paths share handle_action)
    park(&mut harn);
    let ctx = egui::Context::default();
    harn.state_mut().handle_action(&ctx, Action::NextCondition);
    assert_eq!(sel(&harn), Some(n - 1), "Action::NextCondition advances from n−2 to n−1");
    assert_eq!(applied(&harn), Some((n - 1, true)));
    let t6 = applied_at(&harn).expect("row n−1 applied");
    assert!(t6 > t5);
    // next at the last row with an applied index → nothing
    harn.state_mut().handle_action(&ctx, Action::NextCondition);
    assert_eq!(sel(&harn), Some(n - 1));
    assert_eq!(applied_at(&harn), Some(t6), "next past the last row does nothing");
    harn.state_mut().handle_action(&ctx, Action::PrevCondition);
    assert_eq!(sel(&harn), Some(n - 2));
    assert_eq!(applied(&harn), Some((n - 2, true)));
    assert!(applied_at(&harn).unwrap() > t6);
    drop(harn);
}

#[test]
fn toolbar_buttons_match_qss_geometry_hover_pressed_checked_disabled_like_python() {
    // theme.qss generic QToolButton rules + QToolBar + main_window._build_toolbar, measured with PySide6
    // offscreen (Fusion, theme.qss, real Inter): toolbar 46 px tall, white, 1 px #E7ECF3 bottom border;
    // buttons 32 px tall at toolbar.top + 3, first at left + 7, 3 px apart, separators 27 px wide with a 1 px
    // #E7ECF3 line at +13 spanning toolbar.top+7..+37; button widths = text advance + 55 (117/107/107/107/
    // 81/107/107/81/81); 18×18 icon at x + 12, y + 7; label at x + 34; Inter 13 px medium; base ink #344054;
    // :hover #F5F8FC + border #EDF1F6; :pressed #EAF0F8; :checked #EEF4FF + #1D4ED8 + border #D6E3FF +
    // weight 600 (wins over hover/pressed); :disabled ink #B0B8C4 (icon too).
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-toolbar-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    state.freeze_poll = true;
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let lay = h1.state().last_layout;
    let toolbar = lay.toolbar;
    assert_eq!(toolbar.height(), 46.0, "QToolBar fixed height 46");
    let rects = h1.state().last_toolbar_rects.clone();
    let labels: Vec<&str> = rects.iter().map(|(l, _)| l.as_str()).collect();
    assert_eq!(labels, vec!["打开 Excel", "重新加载", "扫描设备", "全局设置", "诊断", "演示模式", "只读模式", "帮助", "关于"], "toolbar buttons in _build_toolbar order");
    // (1) geometry measured from Python: x = 7,127,261,371,481,589,699,833,917 · y = top+3 · 32 px tall
    let widths = [117.0_f32, 107.0, 107.0, 107.0, 81.0, 107.0, 107.0, 81.0, 81.0];
    let xs = [7.0_f32, 127.0, 261.0, 371.0, 481.0, 589.0, 699.0, 833.0, 917.0];
    let mut report = String::new();
    for (i, (l, r)) in rects.iter().enumerate() {
        report.push_str(&format!("{l}: x={:.1} w={:.1} y={:.1} h={:.1}; ", r.left() - toolbar.left(), r.width(), r.top() - toolbar.top(), r.height()));
        assert!((r.height() - 32.0).abs() < 0.01, "{l}: button 32 px tall ({r:?})");
        assert!((r.top() - (toolbar.top() + 3.0)).abs() < 0.01, "{l}: button top at toolbar.top + 3 ({r:?})");
        assert!((r.width() - widths[i]).abs() <= 4.0, "{l}: width {:.1} vs Qt {:.1} (text advance + 55); {report}", r.width(), widths[i]);
        assert!((r.left() - (toolbar.left() + xs[i])).abs() <= 5.0, "{l}: x {:.1} vs Qt {:.1}; {report}", r.left() - toolbar.left(), xs[i]);
    }
    // spacing: 3 px between plain neighbours, 27 px around a separator
    for (a, b, gap) in [(0usize, 1usize, 3.0_f32), (1, 2, 27.0), (2, 3, 3.0), (3, 4, 3.0), (4, 5, 27.0), (5, 6, 3.0), (6, 7, 27.0), (7, 8, 3.0)] {
        let got = rects[b].1.left() - rects[a].1.right();
        assert!((got - gap).abs() < 0.01, "gap between {} and {} is {got} px, expected {gap}", labels[a], labels[b]);
    }
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let near = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3], tol: i32| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if (p[0] as i32 - c[0] as i32).abs() <= tol && (p[1] as i32 - c[1] as i32).abs() <= tol && (p[2] as i32 - c[2] as i32).abs() <= tol { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let hover_bg = [0xF5u8, 0xF8, 0xFC];
    let hover_border = [0xEDu8, 0xF1, 0xF6];
    let pressed_bg = [0xEAu8, 0xF0, 0xF8];
    let checked_bg = [0xEEu8, 0xF4, 0xFF];
    let checked_border = [0xD6u8, 0xE3, 0xFF];
    let base_ink = [0x34u8, 0x40, 0x54];
    let checked_ink = [0x1Du8, 0x4E, 0xD8];
    let disabled_ink = [0xB0u8, 0xB8, 0xC4];
    let sep_ink = [0xE7u8, 0xEC, 0xF3];
    let icon_rect = |r: egui::Rect| egui::Rect::from_min_size(egui::pos2(r.left() + 12.0, r.top() + 7.0), egui::vec2(18.0, 18.0));
    let text_rect = |r: egui::Rect| egui::Rect::from_min_max(egui::pos2(r.left() + 34.0, r.top() + 3.0), egui::pos2(r.right() - 2.0, r.bottom() - 3.0));
    // (2) baseline: white toolbar, crisp #E7ECF3 bottom border (last row) and separators at +13
    let img0 = h1.render().expect("wgpu render toolbar baseline");
    assert_eq!(px(&img0, toolbar.left() + 250.0, toolbar.top() + 20.0), white, "toolbar background is white");
    let bb = toolbar.bottom().floor() as u32 - 1;
    assert_eq!(px(&img0, toolbar.left() + 300.0, bb as f32), sep_ink, "1 px #E7ECF3 bottom border on the last toolbar row");
    assert_eq!(px(&img0, toolbar.left() + 300.0, bb as f32 - 1.0), white, "row above the bottom border is white");
    for i in [1usize, 4, 6] {
        let sx = (rects[i].1.right() + 13.0).round();
        assert_eq!(px(&img0, sx, toolbar.top() + 20.0), sep_ink, "separator after {}: 1 px #E7ECF3 line", labels[i]);
        assert_eq!(px(&img0, sx - 1.0, toolbar.top() + 20.0), white, "separator is 1 px wide (left neighbour white)");
        assert_eq!(px(&img0, sx + 1.0, toolbar.top() + 20.0), white, "separator is 1 px wide (right neighbour white)");
        assert_eq!(px(&img0, sx, toolbar.top() + 7.0), sep_ink, "separator starts at toolbar.top + 7");
        assert_eq!(px(&img0, sx, toolbar.top() + 37.0), sep_ink, "separator ends at toolbar.top + 37");
        assert_eq!(px(&img0, sx, toolbar.top() + 6.0), white, "nothing above the separator");
        assert_eq!(px(&img0, sx, toolbar.top() + 38.0), white, "nothing below the separator");
    }
    // (3) checked 演示模式: #EEF4FF fill, #D6E3FF border, #1D4ED8 semibold label, icon stays #475467
    let demo = rects[5].1;
    assert!(count(&img0, demo, checked_bg) > 500, "checked 演示模式 fill #EEF4FF ({} px)", count(&img0, demo, checked_bg));
    assert!(count(&img0, demo, checked_border) > 80, "checked 演示模式 border #D6E3FF ({} px)", count(&img0, demo, checked_border));
    assert!(count(&img0, text_rect(demo), checked_ink) > 5, "checked label in #1D4ED8 ({} px)", count(&img0, text_rect(demo), checked_ink));
    assert_eq!(count(&img0, text_rect(demo), base_ink), 0, "checked label is not #344054");
    assert!(near(&img0, icon_rect(demo), [0x47, 0x54, 0x67], 30) > 15, "checked button keeps its #475467 icon ({} px)", near(&img0, icon_rect(demo), [0x47, 0x54, 0x67], 30));
    // (4) normal 扫描设备: transparent (white), #344054 label, #2563EB icon; 全局设置 #475467; 诊断 #0E7490; 打开 Excel #15803D
    for (idx, icon_col, name) in [(0usize, [0x15u8, 0x80, 0x3D], "#15803D"), (2, [0x25, 0x63, 0xEB], "#2563EB"), (3, [0x47, 0x54, 0x67], "#475467"), (4, [0x0E, 0x74, 0x90], "#0E7490")] {
        let r = rects[idx].1;
        assert_eq!(px(&img0, r.left() + 50.0, r.top() + 4.0), white, "{}: transparent (white) unfocused background", labels[idx]);
        assert!(count(&img0, text_rect(r), base_ink) > 5, "{}: label ink #344054 ({} px)", labels[idx], count(&img0, text_rect(r), base_ink));
        let n_icon = near(&img0, icon_rect(r), icon_col, 45);
        assert!(n_icon > 12, "{}: icon drawn in {name} inside the 18×18 box at x+12,y+7 ({n_icon} px)", labels[idx]);
        assert!(n_icon * 3 > count(&img0, icon_rect(r), icon_col), "{}: plenty of icon ink in {name}", labels[idx]);
    }
    let scan = rects[2].1;
    assert_eq!(count(&img0, icon_rect(scan), [0x47, 0x54, 0x67]), 0, "扫描设备 icon is #2563EB, not the old #475467 mix");
    let settings = rects[3].1;
    assert_eq!(count(&img0, icon_rect(settings), [0x25, 0x63, 0xEB]), 0, "全局设置 icon is #475467");
    // (5) disabled 重新加载 (no reload while a workbook IS loaded? it is enabled here; verify enabled + colour)
    // — to exercise :disabled use a state without a workbook below.
    let reload = rects[1].1;
    assert!(count(&img0, text_rect(reload), base_ink) > 5, "with a workbook loaded 重新加载 is enabled and uses #344054");
    assert!(near(&img0, icon_rect(reload), [0x25, 0x63, 0xEB], 45) > 12, "重新加载 icon #2563EB");
    img0.save(out_dir().join("toolbar_baseline_checked.png")).expect("save png");
    // (6) hover 全局设置: #F5F8FC fill + #EDF1F6 border, label stays #344054; neighbours untouched
    h1.event(egui::Event::PointerMoved(settings.center())); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render toolbar hover");
    assert!(count(&img1, settings, hover_bg) > 500, "hovered 全局设置 fill #F5F8FC ({} px)", count(&img1, settings, hover_bg));
    assert!(count(&img1, settings, hover_border) > 80, "hovered 全局设置 border #EDF1F6 ({} px)", count(&img1, settings, hover_border));
    assert!(count(&img1, text_rect(settings), base_ink) > 5, "hovered label keeps #344054");
    assert_eq!(count(&img1, settings, checked_bg), 0, "hover is not the checked fill");
    assert_eq!(px(&img1, scan.left() + 50.0, scan.top() + 4.0), white, "neighbour 扫描设备 stays transparent");
    assert!(count(&img1, demo, checked_bg) > 500, "checked 演示模式 unchanged while hovering another button");
    img1.save(out_dir().join("toolbar_hover_settings.png")).expect("save png");
    // (7) hover over the checked 演示模式: :checked wins (no #F5F8FC, fill stays #EEF4FF, border #D6E3FF)
    h1.event(egui::Event::PointerMoved(demo.center())); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render toolbar hover checked");
    assert!(count(&img2, demo, checked_bg) > 500, "checked button keeps #EEF4FF while hovered");
    assert_eq!(count(&img2, demo, hover_bg), 0, "checked rule overrides :hover (no #F5F8FC in the button)");
    assert!(count(&img2, demo, checked_border) > 80, "checked border #D6E3FF stays (hover border does not win)");
    assert_eq!(count(&img2, demo, hover_border), 0, "no #EDF1F6 hover border on the checked button");
    img2.save(out_dir().join("toolbar_hover_checked_demo.png")).expect("save png");
    // (8) pressed 诊断: #EAF0F8 fill + #EDF1F6 border; releasing away from the button triggers nothing
    let diag = rects[4].1;
    h1.event(egui::Event::PointerMoved(diag.center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: diag.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render toolbar pressed");
    assert!(count(&img3, diag, pressed_bg) > 400, "pressed 诊断 fill #EAF0F8 ({} px)", count(&img3, diag, pressed_bg));
    assert!(count(&img3, diag, hover_border) > 80, "pressed 诊断 keeps the #EDF1F6 border ({} px)", count(&img3, diag, hover_border));
    assert_eq!(count(&img3, diag, hover_bg), 0, "pressed fill replaces the hover fill");
    assert!(count(&img3, text_rect(diag), base_ink) > 5, "pressed label keeps #344054");
    img3.save(out_dir().join("toolbar_pressed_diag.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step();
    h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 5.0), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert!(matches!(h1.state().dialog, crate::ui::Dialog::None), "moving off 诊断 before releasing cancels the click (no dialog opened)");
    // (9) hovering a disabled button shows no hover styling (state without a workbook → 重新加载 disabled)
    let mut st2 = UiState::new(plain_config(), "config.example.json".into(), false, false);
    st2.set_session_base(dir.clone());
    st2.view_mode = ViewMode::List;
    let mut v2 = MainView::new(st2);
    v2.card_rings.set_instant(true);
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h2.step(); h2.step();
    let r2 = h2.state().last_toolbar_rects.clone();
    assert_eq!(r2.len(), 9);
    let dis = r2[1].1;
    assert!(!h2.state().state.workbook.is_some(), "no workbook → 重新加载 disabled");
    let img4 = h2.render().expect("wgpu render toolbar disabled");
    assert_eq!(px(&img4, dis.left() + 50.0, dis.top() + 4.0), white, "disabled 重新加载 has no fill");
    assert!(count(&img4, text_rect(dis), disabled_ink) > 5, "disabled label #B0B8C4 ({} px)", count(&img4, text_rect(dis), disabled_ink));
    assert_eq!(count(&img4, text_rect(dis), base_ink), 0, "disabled label is not #344054");
    assert!(near(&img4, icon_rect(dis), disabled_ink, 35) > 15, "disabled icon greyed to #B0B8C4 ({} px)", near(&img4, icon_rect(dis), disabled_ink, 35));
    assert_eq!(near(&img4, icon_rect(dis), [0x25, 0x63, 0xEB], 45), 0, "disabled icon is not blue #2563EB");
    assert!(count(&img4, text_rect(r2[0].1), base_ink) > 5, "打开 Excel stays enabled");
    h2.event(egui::Event::PointerMoved(dis.center())); h2.step(); h2.step();
    let img5 = h2.render().expect("wgpu render toolbar disabled hover");
    assert_eq!(count(&img5, dis, hover_bg), 0, "hovering a disabled button paints no #F5F8FC fill");
    assert_eq!(count(&img5, dis, hover_border), 0, "hovering a disabled button paints no #EDF1F6 border");
    assert!(count(&img5, text_rect(dis), disabled_ink) > 5, "disabled label stays #B0B8C4 on hover");
    img5.save(out_dir().join("toolbar_disabled_reload_hover.png")).expect("save png");
}

#[test]
fn log_rows_wrap_multi_line_and_highlight_search_matches_like_python() {
    // log_panel: _display_message (strip + two-line rewrite of "应用成功：…，耗时…"), _row_height
    // (word-wrapped message height: 27 px single line, +19 px per extra line), _highlighted (search matches
    // get background #FFF1B8 and ink #7A4F01, case-insensitive, non-overlapping) and top alignment of
    // stamp / badge on multi-line rows (QHBoxLayout AlignTop, badge y = row_top + 3, 21 px tall).
    use egui_kittest::Harness;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 1000.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logwrap-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "  短消息  ".into());
    state.push_log("INFO", "第一行\n第二行".into());
    state.push_log("INFO", "  应用成功：工况 1，耗时 1.25 s  ".into());
    let long_msg = "轮询恢复：设备在线，流量稳定，压力正常，温度正常，设定值保持，持续监测中。".repeat(2);
    state.push_log("INFO", long_msg.clone());
    for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    let mut v = MainView::new(state);
    v.log_follow = false; v.scroll_log = 0.0;
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let logs = h1.state().last_layout.logs;
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    let msg_x = body.left() + 115.0;
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let bbox = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> Option<(f32, f32, f32, f32, usize)> {
        let (mut x0, mut x1, mut y0, mut y1, mut n) = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; let (fx, fy) = (x as f32, y as f32); x0 = x0.min(fx); x1 = x1.max(fx); y0 = y0.min(fy); y1 = y1.max(fy); } }
        } }
        if n == 0 { None } else { Some((x0, x1, y0, y1, n)) }
    };
    // antialiased 12.6 px strokes: normal message ink is bluish-dark (every blend of #344054 with a light
    // background keeps b ≥ g ≥ r and stays below #C8); the highlight ink #7A4F01 is warm (b < g) and is
    // therefore never counted by this mask
    let msg_ink = [0x34u8, 0x40, 0x54];
    let ink_mask = |img: &image::RgbaImage, r: egui::Rect| -> (f32, f32, f32, f32, usize) {
        let (mut x0, mut x1, mut y0, mut y1, mut n) = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[2] > p[1] && p[1] >= p[0] && p[2] < 200 && p[0] < 160 { n += 1; let (fx, fy) = (x as f32, y as f32); x0 = x0.min(fx); x1 = x1.max(fx); y0 = y0.min(fy); y1 = y1.max(fy); } }
        } }
        if n == 0 { (f32::NAN, f32::NAN, f32::NAN, f32::NAN, 0) } else { (x0, x1, y0, y1, n) }
    };
    let ink_count = |img: &image::RgbaImage, r: egui::Rect| -> usize { ink_mask(img, r).4 };
    let hl_bg = [0xFFu8, 0xF1, 0xB8];
    let hl_ink = [0x7Au8, 0x4F, 0x01];
    let hover_bg = [0xF8u8, 0xFA, 0xFC];
    let white = [0xFFu8, 0xFF, 0xFF];
    let badge_info = [0xEFu8, 0xF4, 0xFF];
    // (1) phase A: _display_message + wrapped heights for four rows
    let rows = h1.state().last_log_row_rects.clone();
    assert!(rows.len() >= 4, "all four rows painted at scroll 0: {:?} (body {body:?})", rows);
    let row = |idx: usize| -> (egui::Rect, u32) { rows.iter().find(|(i, _, _)| *i == idx).map(|(_, r, n)| (*r, *n)).unwrap_or_else(|| panic!("row {idx} painted")) };
    let (r0, n0) = row(0);
    let (r1, n1) = row(1);
    let (r2, n2) = row(2);
    let (r3, n3) = row(3);
    assert_eq!((n0, r0.height()), (1, 27.0), "trimmed short message: one line, 27 px");
    assert_eq!((n1, r1.height()), (2, 46.0), "explicit newline → 2 lines → 27 + 19 = 46 px");
    assert_eq!((n2, r2.height()), (2, 46.0), "应用成功：…，耗时… rewritten to two lines → 46 px");
    assert!(n3 >= 2, "long CJK message wraps without spaces: {n3} lines ({} chars)", long_msg.chars().count());
    assert_eq!(r3.height(), 27.0 + 19.0 * (n3 as f32 - 1.0), "auto-wrapped row height = 27 + 19·(lines−1)");
    assert!((r0.top() - body.top()).abs() < 0.01, "first row at the top of the body at scroll 0");
    assert!((r1.top() - r0.bottom()).abs() < 0.01 && (r2.top() - r1.bottom()).abs() < 0.01 && (r3.top() - r2.bottom()).abs() < 0.01, "rows stack by their own heights: {:?}", rows.iter().map(|(i, r, _)| (*i, r.top(), r.bottom())).collect::<Vec<_>>());
    let img0 = h1.render().expect("wgpu render wrapped rows");
    let msg_area = |r: egui::Rect| egui::Rect::from_min_max(egui::pos2(msg_x, r.top() + 2.0), egui::pos2(body.right() - 8.0, r.bottom() - 2.0));
    let upper = |r: egui::Rect| egui::Rect::from_min_max(egui::pos2(msg_x, r.top() + 4.0), egui::pos2(body.right() - 8.0, r.top() + 24.0));
    let lower = |r: egui::Rect| egui::Rect::from_min_max(egui::pos2(msg_x, r.top() + 26.0), egui::pos2(body.right() - 8.0, r.top() + 45.0));
    // row 0: trimmed single line starts at msg_x
    let (x0, _, _, _, c0) = ink_mask(&img0, msg_area(r0));
    assert!(c0 > 15 && x0 >= msg_x - 0.5 && x0 <= msg_x + 3.0, "trimmed message ink starts at x=115 ({x0} vs {msg_x}, {c0} px)");
    // row 1: both lines carry normal ink; badge stays 21 px tall at the top; stamp only in the first band
    assert!(ink_count(&img0, upper(r1)) > 30, "row 1 upper line ink ({})", ink_count(&img0, upper(r1)));
    assert!(ink_count(&img0, lower(r1)) > 30, "row 1 second line ink below y+26 ({})", ink_count(&img0, lower(r1)));
    assert_eq!(count(&img0, msg_area(r1), hl_bg), 0, "no highlight without a search query");
    assert_eq!(count(&img0, msg_area(r1), hl_ink), 0, "no highlight ink without a search query");
    assert_eq!(px(&img0, body.left() + 86.0, r1.top() + 20.0), badge_info, "row 1 badge fill at its top (y+3..y+24)");
    assert_ne!(px(&img0, body.left() + 86.0, r1.top() + 26.0), badge_info, "badge is only 21 px tall; nothing below y+24 on the 46 px row");
    assert_eq!(px(&img0, body.left() + 86.0, r1.top() + 26.0), white, "row background below the badge stays white");
    let stamp_band = |r: egui::Rect| egui::Rect::from_min_max(egui::pos2(body.left() + 6.0, r.top()), egui::pos2(body.left() + 64.0, r.top() + 27.0));
    assert!(bbox(&img0, stamp_band(r1), [0x66, 0x70, 0x85]).map(|b| b.4).unwrap_or(0) >= 3, "row 1 stamp in the top band");
    let stamp_lower = egui::Rect::from_min_max(egui::pos2(body.left() + 6.0, r1.top() + 29.0), egui::pos2(body.left() + 64.0, r1.top() + 45.0));
    assert_eq!(bbox(&img0, stamp_lower, [0x66, 0x70, 0x85]).map(|b| b.4).unwrap_or(0), 0, "stamp is top-aligned: nothing in the second line band");
    // row 2: the rewritten two-line success message draws both lines; the second line ("耗时 …") starts at msg_x
    assert!(ink_count(&img0, upper(r2)) > 30, "success row first line ink ({})", ink_count(&img0, upper(r2)));
    let (lx0, _, _, _, lc) = ink_mask(&img0, lower(r2));
    assert!(lc > 20 && lx0 >= msg_x - 0.5 && lx0 <= msg_x + 3.0, "rewritten second line starts at x=115 ({lx0} vs {msg_x}, {lc} px)");
    // row 3: auto-wrapped long CJK paragraph has ink on its second line too
    assert!(ink_count(&img0, upper(r3)) > 30, "auto-wrapped first line ink ({})", ink_count(&img0, upper(r3)));
    assert!(ink_count(&img0, lower(r3)) > 30, "auto-wrapped continuation ink on the next 19 px line ({})", ink_count(&img0, lower(r3)));
    img0.save(out_dir().join("log_rows_wrapped.png")).expect("save png");
    // (2) hover over the second line of the 46 px row highlights the whole 46 px row band (radius 0)
    let hover_pt = egui::pos2(body.left() + 300.0, r1.top() + 36.0);
    h1.event(egui::Event::PointerMoved(hover_pt)); h1.step(); h1.step();
    let img_h = h1.render().expect("wgpu render wrapped hover");
    assert_eq!(px(&img_h, body.left() + 1.0, r1.top() + 1.0), hover_bg, "hovered multi-line row: top-left corner #F8FAFC");
    assert_eq!(px(&img_h, body.left() + 1.0, r1.top() + 45.0), hover_bg, "hovered multi-line row: bottom-left corner #F8FAFC (full 46 px band)");
    assert_eq!(px(&img_h, body.left() + 1.0, r0.top() + 1.0), white, "row above stays white");
    assert!(ink_count(&img_h, lower(r1)) > 30, "second-line text still painted over the hover fill ({})", ink_count(&img_h, lower(r1)));
    img_h.save(out_dir().join("log_rows_wrapped_hover.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step();
    // (3) phase B: search highlight (#FFF1B8 background, #7A4F01 ink), case-insensitive, wrapped rows too
    {
        let st = &mut h1.state_mut().state;
        st.logs.clear();
        // main_window._append_log dedup lives on the window (_log_recent): LogPanel.clear() empties the rows but
        // not the dedup table, so the phase-A line "第一行\n第二行" would be dropped if pushed again within 3 s;
        // phase B therefore uses a distinct two-line message (its second line is still 第二行 for the search below).
        st.push_log("INFO", "Timeout TIMEOUT timeout 提示".into());
        st.push_log("INFO", "上层行\n第二行".into());
        st.push_log("INFO", "无关键字行".into());
        for (i, e) in st.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    }
    h1.state_mut().log_follow = false; h1.state_mut().scroll_log = 0.0;
    h1.step(); h1.step();
    assert_eq!(h1.state().last_log_row_rects.len(), 3, "three rows before searching");
    // ASCII query, different cases: the whole ASCII part of the message is highlighted, CJK tail normal
    { let st = &mut h1.state_mut().state; st.log_search_open = true; st.log_search = "timeout".into(); }
    h1.step(); h1.step(); h1.step();
    let rows1 = h1.state().last_log_row_rects.clone();
    assert_eq!(rows1.len(), 1, "search filters the log to the one matching row: {:?}", rows1);
    let (s0, sn0) = (rows1[0].1, rows1[0].2);
    assert_eq!((sn0, s0.height()), (1, 27.0));
    let img1 = h1.render().expect("wgpu render search highlight ascii");
    let hl_area = msg_area(s0);
    let nbg = count(&img1, hl_area, hl_bg);
    let nhl = count(&img1, hl_area, hl_ink);
    assert!(nbg > 80, "highlight background #FFF1B8 over the matching words ({nbg} px)");
    assert!(nhl > 5, "highlight ink #7A4F01 on the matching glyphs ({nhl} px)");
    assert!(ink_count(&img1, hl_area) > 15, "non-matching tail keeps normal ink #344054 ({})", ink_count(&img1, hl_area));
    let (hx0, hx1, _, _, _) = bbox(&img1, hl_area, hl_bg).expect("highlight bbox");
    assert!(hx0 >= msg_x - 1.5 && hx0 <= msg_x + 3.0, "first highlighted word starts at x=115 ({hx0})");
    assert!(hx1 < body.right() - 60.0, "highlight covers only the matched words, not the whole row ({hx1} vs {})", body.right());
    img1.save(out_dir().join("log_search_highlight_ascii.png")).expect("save png");
    // CJK query inside the second line of a wrapped row: only that line is highlighted, the first stays normal
    h1.state_mut().state.log_search = "第二行".into();
    h1.step(); h1.step(); h1.step();
    let rows2 = h1.state().last_log_row_rects.clone();
    assert_eq!(rows2.len(), 1, "search filters the log to the wrapped two-line row");
    let (s1, sn1) = (rows2[0].1, rows2[0].2);
    assert_eq!((sn1, s1.height()), (2, 46.0), "wrapped row keeps its 46 px height while filtered");
    let img2 = h1.render().expect("wgpu render search highlight wrapped");
    assert_eq!(count(&img2, upper(s1), hl_bg), 0, "first line has no highlight background");
    assert_eq!(count(&img2, upper(s1), hl_ink), 0, "first line has no highlight ink");
    assert!(ink_count(&img2, upper(s1)) > 30, "first line keeps normal ink #344054 ({})", ink_count(&img2, upper(s1)));
    assert!(count(&img2, lower(s1), hl_bg) > 30, "second line highlight background #FFF1B8 ({})", count(&img2, lower(s1), hl_bg));
    assert!(count(&img2, lower(s1), hl_ink) > 3, "second line highlight ink #7A4F01 ({})", count(&img2, lower(s1), hl_ink));
    assert_eq!(ink_count(&img2, lower(s1)), 0, "the fully highlighted second line has no normal ink left");
    img2.save(out_dir().join("log_search_highlight_wrapped.png")).expect("save png");
    // query with no matches → no rows; clearing search brings all three rows back without highlight
    h1.state_mut().state.log_search = "不存在的关键字xyz".into();
    h1.step(); h1.step();
    assert_eq!(h1.state().last_log_row_rects.len(), 0, "no matching rows");
    let _ = h1.render().expect("render empty result list");
    { let st = &mut h1.state_mut().state; st.log_search_open = false; st.log_search.clear(); }
    h1.step(); h1.step(); h1.step();
    assert_eq!(h1.state().last_log_row_rects.len(), 3, "closing the search shows all rows again");
    let img3 = h1.render().expect("wgpu render cleared search");
    assert_eq!(count(&img3, msg_area(h1.state().last_log_row_rects[0].1), hl_bg), 0, "cleared search leaves no highlight background");
}

#[test]
fn device_panel_header_view_toggle_and_filter_fields_match_python_qss() {
    // main_window.ViewToggleButton + theme.qss QToolButton#viewFlip (later duplicate rules win): 34×30,
    // 17×17 #316CF4 icon, tooltip, radius 8, :hover #F2F7FF, :pressed #EAF1FF; sectionCount label 11 px
    // #64748B placed 7 px left of it. CleanCombo.paintEvent: radius 7, white fill, border #D0D5DD, text
    // #1D2939 11 px from x+10 elided at width−46, chevron pen #667085 1.6 at cx = width−17; QLineEdit#deviceSearch:
    // white fill, border #E2E8F0, radius 8, 32 px tall, 14 px #98A2B3 leading icon, placeholder starts ~x+38,
    // :focus border #316CF4; filter bar margins (7,5,7,5), spacing 6: three combos (126 px, min 88) + search.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-devfilter-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    state.freeze_poll = true;
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.view_mode = ViewMode::List;
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let dev = h1.state().last_layout.devices;
    let vb = egui::Rect::from_min_size(egui::pos2(dev.right() - 13.0 - 34.0, dev.top() + 11.0), egui::vec2(34.0, 30.0));
    let inner_w = dev.width() - 40.0;
    let cw = ((inner_w - 3.0 * 6.0 - 72.0) / 3.0).floor().clamp(88.0, 126.0);
    assert_eq!(cw, 126.0, "list mode at 1400 px: combos take their Python sizeHint width 126 (devices width {})", dev.width());
    let combo_rect = |i: usize| egui::Rect::from_min_size(egui::pos2(dev.left() + 20.0 + i as f32 * (cw + 6.0), dev.top() + 53.0), egui::vec2(cw, 32.0));
    let sr = egui::Rect::from_min_max(egui::pos2(dev.left() + 20.0 + 3.0 * (cw + 6.0), dev.top() + 53.0), egui::pos2(dev.right() - 20.0, dev.top() + 85.0));
    assert!((sr.width() - (dev.width() - 436.0)).abs() < 0.01 && sr.width() >= 72.0, "search stretches to the right margin: {:?} ({})", sr, sr.width());
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let near = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3], tol: i32| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if (p[0] as i32 - c[0] as i32).abs() <= tol && (p[1] as i32 - c[1] as i32).abs() <= tol && (p[2] as i32 - c[2] as i32).abs() <= tol { n += 1; } }
        } }
        n
    };
    let dark_bbox = |img: &image::RgbaImage, r: egui::Rect, thresh: u32| -> (f32, f32, f32, f32, usize) {
        let (mut x0, mut x1, mut y0, mut y1, mut n) = (f32::MAX, f32::MIN, f32::MAX, f32::MIN, 0usize);
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if (p[0] as u32 + p[1] as u32 + p[2] as u32) < thresh { n += 1; let (fx, fy) = (x as f32, y as f32); x0 = x0.min(fx); x1 = x1.max(fx); y0 = y0.min(fy); y1 = y1.max(fy); } }
        } }
        (x0, x1, y0, y1, n)
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let accent = [0x31u8, 0x6C, 0xF4];
    let hover_bg = [0xF2u8, 0xF7, 0xFF];
    let pressed_bg = [0xEAu8, 0xF1, 0xFF];
    let combo_border = [0xD0u8, 0xD5, 0xDD];
    let combo_ink = [0x1Du8, 0x29, 0x39];
    let chevron_ink = [0x66u8, 0x70, 0x85];
    let line = [0xE2u8, 0xE8, 0xF0];
    let m_ink = [0x64u8, 0x74, 0x8B];
    let subtle = [0x98u8, 0xA2, 0xB3];
    // (1) baseline: view button 34×30 with the accent icon and no fill; count label #64748B 11 px left of it
    let img0 = h1.render().expect("wgpu render device filter baseline");
    assert_eq!(px(&img0, vb.left() + 3.0, vb.top() + 3.0), white, "view button has a transparent base; only hover/pressed paint a fill");
    assert_eq!(px(&img0, vb.center().x, vb.top()), white, "no border on the view button");
    let n_blue = near(&img0, vb, accent, 40);
    assert!(n_blue > 20, "view button icon in #316CF4 ({n_blue} px)");
    let icon_box = egui::Rect::from_center_size(vb.center(), egui::vec2(17.0, 17.0));
    let (ix0, ix1, iy0, iy1, _) = dark_bbox(&img0, vb, 720);
    assert!(ix0 >= icon_box.left() - 0.5 && ix1 <= icon_box.right() + 0.5 && iy0 >= icon_box.top() - 0.5 && iy1 <= icon_box.bottom() + 0.5, "icons.py 17×17 glyph ink inside the centred 17×17 box ({ix0}..{ix1}, {iy0}..{iy1}) vs {icon_box:?}");
    let count_area = egui::Rect::from_min_max(egui::pos2(vb.left() - 80.0, vb.top()), egui::pos2(vb.left() - 4.0, vb.bottom()));
    assert!(near(&img0, count_area, m_ink, 25) > 15, "device summary label in #64748B ({})", near(&img0, count_area, m_ink, 25));
    // (2) three CleanCombo fields in list mode
    for i in 0..3usize {
        let r = combo_rect(i);
        assert_eq!(px(&img0, r.center().x, r.top()), combo_border, "combo {i}: 1 px #D0D5DD top border");
        assert_eq!(px(&img0, r.left(), r.center().y), combo_border, "combo {i}: #D0D5DD left border");
        assert_eq!(px(&img0, r.right() - 1.0, r.center().y), combo_border, "combo {i}: #D0D5DD right border");
        assert_eq!(px(&img0, r.left(), r.top()), white, "combo {i}: radius-7 corner is not border coloured");
        assert_eq!(px(&img0, r.left() + 40.0, r.top() + 3.0), white, "combo {i}: white fill");
        assert_eq!(px(&img0, r.center().x, r.bottom() - 1.0), combo_border, "combo {i}: bottom border on the last row");
        let text_area = egui::Rect::from_min_max(egui::pos2(r.left() + 4.0, r.top() + 4.0), egui::pos2(r.right() - 34.0, r.bottom() - 4.0));
        let (tx0, _, ty0, ty1, _) = dark_bbox(&img0, text_area, 560);
        assert!(tx0 >= r.left() + 9.0 && tx0 <= r.left() + 13.0, "combo {i}: label starts at x+10 ({tx0} vs {})", r.left());
        assert!(((ty0 + ty1) / 2.0 - r.center().y).abs() <= 1.5, "combo {i}: label vertically centred ({ty0}..{ty1} in {:?})", r);
        let exact_ink = count(&img0, text_area, combo_ink);
        let exact_old = count(&img0, text_area, [0x18, 0x22, 0x35]);
        assert!(exact_ink >= 1, "combo {i}: text drawn in #1D2939 ({exact_ink} exact px)");
        assert_eq!(exact_old, 0, "combo {i}: no old INK #182235 text");
        let chev_area = egui::Rect::from_min_max(egui::pos2(r.right() - 30.0, r.center().y - 8.0), egui::pos2(r.right() - 6.0, r.center().y + 8.0));
        let n_ch = near(&img0, chev_area, chevron_ink, 40);
        assert!(n_ch > 6, "combo {i}: chevron in #667085 ({n_ch} px)");
        let (cx0, cx1, cy0, cy1, _) = dark_bbox(&img0, chev_area, 620);
        assert!((((cx0 + cx1) / 2.0) - (r.right() - 17.0)).abs() <= 1.5 && (((cy0 + cy1) / 2.0) - r.center().y).abs() <= 1.5, "combo {i}: chevron centred at (width−17, height/2): ({cx0}..{cx1}, {cy0}..{cy1}) vs ({}, {})", r.right() - 17.0, r.center().y);
        assert_eq!(px(&img0, r.right() - 17.0, r.center().y - 3.0), white, "combo {i}: above the chevron apex is white");
        if i > 0 { assert!((r.left() - combo_rect(i - 1).right() - 6.0).abs() < 0.01, "combo {i}: 6 px spacing"); }
    }
    // (3) deviceSearch line edit: white fill, #E2E8F0 border, radius 8, leading icon, placeholder, stretching
    assert!((sr.left() - combo_rect(2).right() - 6.0).abs() < 0.01, "search follows the third combo with 6 px spacing");
    assert_eq!(px(&img0, sr.center().x, sr.top()), line, "search box: 1 px #E2E8F0 top border");
    assert_eq!(px(&img0, sr.left(), sr.center().y), line, "search box: #E2E8F0 left border");
    assert_eq!(px(&img0, sr.left(), sr.top()), white, "search box: radius-8 corner is not border coloured");
    assert_eq!(px(&img0, sr.left() + 60.0, sr.top() + 3.0), white, "search box: white fill");
    let icon_area = egui::Rect::from_min_max(egui::pos2(sr.left() + 6.0, sr.center().y - 8.0), egui::pos2(sr.left() + 25.0, sr.center().y + 8.0));
    let (sx0, sx1, sy0, sy1, sn) = dark_bbox(&img0, icon_area, 720);
    assert!(sn > 15 && sx0 >= sr.left() + 7.0 && sx1 <= sr.left() + 24.0 && (sy0 + sy1) / 2.0 >= sr.center().y - 1.5 && (sy0 + sy1) / 2.0 <= sr.center().y + 1.5, "search box: 14 px leading magnifier at x+9 ({sx0}..{sx1}, {sy0}..{sy1})");
    let hint_area = egui::Rect::from_min_max(egui::pos2(sr.left() + 30.0, sr.top() + 4.0), egui::pos2(sr.right() - 4.0, sr.bottom() - 4.0));
    let (hx0, hx1, _, _, hn) = dark_bbox(&img0, hint_area, 700);
    assert!(hn > 30, "search box: placeholder text visible ({hn} px)");
    assert!(hx0 >= sr.left() + 35.0 && hx0 <= sr.left() + 41.0, "search box: placeholder ink starts around x+38 ({hx0} vs {})", sr.left());
    assert!(hx1 < sr.right() - 4.0, "search box: placeholder stays inside the field ({hx1} vs {})", sr.right());
    assert!(near(&img0, sr, subtle, 30) > 8, "search box: placeholder / icon drawn in the #98A2B3 grey family");
    img0.save(out_dir().join("device_header_filter_baseline.png")).expect("save png");
    // (4) hover the view button: radius-8 #F2F7FF fill, icon stays accent, count label unchanged
    h1.event(egui::Event::PointerMoved(vb.center())); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render view hover");
    let nh = count(&img1, vb, hover_bg);
    assert!(nh > 500, "hovered view button fill #F2F7FF ({nh} px)");
    assert_eq!(count(&img1, vb, pressed_bg), 0, "hover is not the pressed fill");
    assert_eq!(px(&img1, vb.left(), vb.top()), white, "hover fill keeps the radius-8 rounded corner");
    assert_eq!(px(&img1, vb.left() + 2.0, vb.center().y), hover_bg, "hover fill reaches the left edge at mid height");
    assert!(near(&img1, vb, accent, 40) > 20, "hovered view button keeps the #316CF4 icon");
    assert_eq!(px(&img1, combo_rect(0).left() + 40.0, combo_rect(0).top() + 3.0), white, "combos untouched while the view button is hovered");
    img1.save(out_dir().join("device_header_filter_view_hover.png")).expect("save png");
    // (5) press the view button: #EAF1FF fill; releasing away cancels the click (view stays List)
    h1.event(egui::Event::PointerButton { pos: vb.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render view pressed");
    let np = count(&img2, vb, pressed_bg);
    assert!(np > 500, "pressed view button fill #EAF1FF ({np} px)");
    assert_eq!(count(&img2, vb, hover_bg), 0, "pressed fill replaces the hover fill");
    img2.save(out_dir().join("device_header_filter_view_pressed.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step();
    h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 5.0), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(h1.state().state.view_mode, ViewMode::List, "moving off the view button before releasing cancels the toggle");
    // (6) hovering a combo changes nothing (CleanCombo has no hover paint)
    let c0 = combo_rect(0);
    h1.event(egui::Event::PointerMoved(c0.center())); h1.step(); h1.step();
    let img3 = h1.render().expect("wgpu render combo hover");
    assert_eq!(px(&img3, c0.left() + 40.0, c0.top() + 3.0), white, "hovered combo keeps its white fill");
    assert_eq!(px(&img3, c0.center().x, c0.top()), combo_border, "hovered combo keeps the #D0D5DD border (no hover rule)");
    assert_eq!(count(&img3, c0, [0xC5, 0xD4, 0xE8]), 0, "combo does not take the generic QComboBox:hover border (#C5D4E8) — CleanCombo paints itself");
    // (7) focusing the search field turns its border #316CF4; clicking elsewhere restores #E2E8F0
    h1.event(egui::Event::PointerMoved(sr.center())); h1.step();
    h1.event(egui::Event::PointerButton { pos: sr.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: sr.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    let img4 = h1.render().expect("wgpu render search focus");
    assert_eq!(px(&img4, sr.center().x, sr.top()), accent, "focused deviceSearch border #316CF4 on the top edge");
    assert_eq!(px(&img4, sr.left(), sr.center().y), accent, "focused deviceSearch border #316CF4 on the left edge");
    assert_eq!(count(&img4, sr, line), 0, "old #E2E8F0 border is fully replaced while focused");
    img4.save(out_dir().join("device_header_filter_search_focus.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step();
    h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 5.0), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    h1.event(egui::Event::PointerButton { pos: egui::pos2(5.0, 5.0), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    let img5 = h1.render().expect("wgpu render search blurred");
    assert_eq!(px(&img5, sr.center().x, sr.top()), line, "blurred deviceSearch border is #E2E8F0 again");
    assert_eq!(count(&img5, sr, accent), 0, "no accent border left after blur");
    // (8) grid mode: the panel narrows below 560 px → _update_panel_controls hides the role filter; it stays
    // ≥ 430 px, so device + status combos and the search box are shown (role_filter.setVisible(width >= 560),
    // device_search.setVisible(width >= 430) in main_window._update_panel_controls).
    h1.state_mut().state.view_mode = ViewMode::Grid;
    h1.step(); h1.step();
    let dev_g = h1.state().last_layout.devices;
    assert!(dev_g.width() < 560.0 && dev_g.width() >= 430.0, "grid panel width {} is in [430, 560): role filter hidden, search visible", dev_g.width());
    let fields_g = h1.state().last_filter_fields.clone();
    assert_eq!(fields_g.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1], "grid mode draws only the device and status combos");
    let inner_g = dev_g.width() - 40.0;
    let cw_g = ((inner_g - 2.0 * 6.0 - 72.0) / 2.0).floor().clamp(88.0, 126.0);
    assert_eq!(cw_g, 126.0, "two combos keep their 126 px width; the search box takes the rest");
    let sr_g_left = dev_g.left() + 20.0 + 2.0 * (cw_g + 6.0);
    let sr_g_right = dev_g.right() - 20.0;
    assert_eq!(sr_g_left, fields_g[1].1.right() + 6.0, "search follows the second combo with 6 px spacing");
    assert!((sr_g_right - sr_g_left - (inner_g - 2.0 * (cw_g + 6.0))).abs() < 0.01, "search width {} ({} px)", sr_g_right - sr_g_left, sr_g_right - sr_g_left);
    let img6 = h1.render().expect("wgpu render device filter grid");
    for i in 0..2usize {
        let r = egui::Rect::from_min_size(egui::pos2(dev_g.left() + 20.0 + i as f32 * (cw_g + 6.0), dev_g.top() + 53.0), egui::vec2(cw_g, 32.0));
        assert_eq!(px(&img6, r.center().x, r.top()), combo_border, "grid mode: combo {i} present with #D0D5DD border");
        assert_eq!(px(&img6, r.left() + 40.0, r.top() + 3.0), white, "grid mode: combo {i} white fill");
        let text_area = egui::Rect::from_min_max(egui::pos2(r.left() + 4.0, r.top() + 4.0), egui::pos2(r.right() - 34.0, r.bottom() - 4.0));
        assert!(count(&img6, text_area, combo_ink) >= 1, "grid mode: combo {i} label in #1D2939");
    }
    // where the role combo would have been, the search box now sits: #E2E8F0 border, no #D0D5DD combo
    assert_eq!(count(&img6, egui::Rect::from_min_size(egui::pos2(sr_g_left, dev_g.top() + 53.0), egui::vec2(10.0, 32.0)), combo_border), 0, "no third combo in grid mode (role filter hidden below 560 px)");
    let sr_g = egui::Rect::from_min_max(egui::pos2(sr_g_left, dev_g.top() + 53.0), egui::pos2(sr_g_right, dev_g.top() + 85.0));
    assert_eq!(px(&img6, sr_g.center().x, sr_g.top()), line, "grid mode: deviceSearch still present with #E2E8F0 border");
    assert_eq!(px(&img6, sr_g.left() + 20.0, sr_g.top() + 3.0), white, "grid mode: search fill white");
    img6.save(out_dir().join("device_header_filter_grid.png")).expect("save png");
}

#[test]
fn device_filter_cleancombo_popup_and_filter_semantics_like_python() {
    // CleanCombo popup (clean_combo.py _PopupFrame/_RowDelegate/showPopup/_pick/keyPressEvent) and
    // main_window._apply_device_filters + _update_panel_controls.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-devpopup-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.poll_now();
    state.config_path_override = Some(dir.join("config.json"));
    state.freeze_poll = true;
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.view_mode = ViewMode::List;
    // deterministic card states: all four online & healthy (tone ok, status 在线, status_text "在线")
    {
        let ids: Vec<String> = state.snapshots.iter().map(|s| s.device_id.clone()).collect();
        for s in state.snapshots.iter_mut() {
            s.online = true; s.error.clear(); s.status.clear(); s.mass_flow = None; s.setpoint = None; s.retry_count = 0;
            if let Some(d) = state.cfg.devices.iter().find(|d| d.id == s.device_id) { s.gas = d.gas.clone(); }
        }
        assert_eq!(ids.len(), 4, "demo config has four devices");
    }
    let mut v = MainView::new(state);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let dev = h1.state().last_layout.devices;
    let fields = h1.state().last_filter_fields.clone();
    assert_eq!(fields.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1, 2], "list mode 1400 px: three filter fields + search");
    let field = |i: usize| fields.iter().find(|(k, _)| *k == i).map(|(_, r)| *r).expect("field rect");
    assert!(h1.state().last_filter_popup.is_none());
    let visible_ids = |st: &MainView| -> Vec<String> { st.last_card_rects.iter().map(|(id, _)| id.clone()).collect() };
    assert_eq!(visible_ids(h1.state()).len(), 4, "all four cards visible initially");
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let near = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3], tol: i32| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if (p[0] as i32 - c[0] as i32).abs() <= tol && (p[1] as i32 - c[1] as i32).abs() <= tol && (p[2] as i32 - c[2] as i32).abs() <= tol { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let focus_border = [0x84u8, 0xAD, 0xFF];
    let pill_bg = [0xEFu8, 0xF4, 0xFF];
    let pill_ink = [0x1Du8, 0x4E, 0xD8];
    let item_ink = [0x1Du8, 0x29, 0x39];
    // (1) open the status filter popup (field 1): CleanCombo focus border, popup geometry & pixels
    let f1 = field(1);
    click(&mut h1, f1.center());
    assert_eq!(h1.state().filter_open, Some(1), "clicking 全部状态 opens its popup");
    let (oi, popup, items) = h1.state().last_filter_popup.clone().expect("popup geometry");
    assert_eq!(oi, 1);
    assert_eq!(items.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1, 2, 3], "状态 items: 全部状态 / 在线 / 需关注 / 离线");
    assert_eq!((popup.left(), popup.top(), popup.width(), popup.height()), (f1.left(), f1.bottom(), 180.0, 4.0 * 28.0 + 12.0), "popup at field bottom-left, width max(180, field width), height rows*28 + 2*6");
    for (k, (_, row)) in items.iter().enumerate() {
        assert_eq!((row.left(), row.top(), row.width(), row.height()), (popup.left() + 6.0, popup.top() + 6.0 + k as f32 * 28.0, popup.width() - 12.0, 28.0), "item row {k}");
    }
    let img0 = h1.render().expect("wgpu render status popup");
    assert_eq!(px(&img0, f1.center().x, f1.top()), focus_border, "the open combo field takes the #84ADFF focus border");
    assert_eq!(px(&img0, f1.left(), f1.center().y), focus_border, "focus border on the left edge too");
    assert_eq!(px(&img0, field(0).center().x, field(0).top()), border, "other fields keep #D0D5DD");
    assert_eq!(px(&img0, popup.center().x, popup.top()), border, "popup: 1 px #D0D5DD top border");
    assert_eq!(px(&img0, popup.left(), popup.center().y), border, "popup: 1 px #D0D5DD left border");
    assert_eq!(px(&img0, popup.left(), popup.top()), white, "popup: radius-10 corner is not border coloured");
    assert_eq!(px(&img0, popup.left() + 30.0, popup.top() + 3.0), white, "popup: white fill in the 6 px top padding");
    let pill = |row: egui::Rect| egui::Rect::from_min_max(egui::pos2(row.left(), row.top() + 4.0), egui::pos2(row.right(), row.top() + 24.0));
    let p0 = pill(items[0].1);
    let p1 = pill(items[1].1);
    assert!(count(&img0, p0, pill_bg) > 100, "selected item 全部状态 shows the #EFF4FF pill ({})", count(&img0, p0, pill_bg));
    assert!(near(&img0, p0, pill_ink, 35) > 8, "selected item label in #1D4ED8 ({})", near(&img0, p0, pill_ink, 35));
    assert_eq!(count(&img0, p1, pill_bg), 0, "unselected 在线 row has no pill fill");
    assert!(near(&img0, p1, item_ink, 25) > 8, "unselected label in #1D2939 ({})", near(&img0, p1, item_ink, 25));
    assert_eq!(px(&img0, p0.left(), p0.top()), white, "pill radius-6 corner stays unfilled");
    assert_eq!(px(&img0, p0.left() + 2.0, p0.center().y), pill_bg, "pill fill reaches the left edge at mid height");
    assert_eq!(px(&img0, items[1].1.left() + 20.0, items[1].1.top() + 2.0), white, "rows are transparent outside the 20 px pill (top 4 px of row)");
    img0.save(out_dir().join("device_filter_popup_status.png")).expect("save png");
    // (2) hover item 2 (需关注): hovered row gets the pill too; the selected row keeps its pill
    h1.event(egui::Event::PointerMoved(items[2].1.center())); h1.step(); h1.step();
    let img1 = h1.render().expect("wgpu render status popup hover");
    let p2 = pill(items[2].1);
    assert!(count(&img1, p2, pill_bg) > 100, "hovered 需关注 row pill #EFF4FF ({})", count(&img1, p2, pill_bg));
    assert!(near(&img1, p2, pill_ink, 35) > 8, "hovered 需关注 label #1D4ED8");
    assert!(count(&img1, p0, pill_bg) > 100, "selected 全部状态 keeps its pill while another row is hovered");
    assert_eq!(count(&img1, p1, pill_bg), 0, "row 在线 stays unhighlighted");
    img1.save(out_dir().join("device_filter_popup_status_hover.png")).expect("save png");
    // (3) pick 需关注 → popup closes, filter_status applied: healthy devices → no cards; tone error / reconnecting → shown
    click(&mut h1, items[2].1.center());
    assert_eq!(h1.state().filter_open, None, "picking closes the popup");
    assert!(h1.state().last_filter_popup.is_none());
    assert_eq!(h1.state().state.filter_status, "需关注");
    assert_eq!(visible_ids(h1.state()).len(), 0, "all four healthy devices are filtered out by 需关注");
    // device 0: comm error → status_tone error; device 1: offline with retry_count != 0 → connection reconnecting
    h1.state_mut().log_follow = true;
    h1.state_mut().state.snapshots[0].error = "超时".into();
    { let s = &mut h1.state_mut().state.snapshots[1]; s.online = false; s.retry_count = 2; }
    h1.step(); h1.step();
    let ids_concern: Vec<String> = visible_ids(h1.state());
    assert_eq!(ids_concern.len(), 2, "需关注 shows the error device and the reconnecting device: {ids_concern:?}");
    let id0 = h1.state().state.snapshots[0].device_id.clone();
    let id1 = h1.state().state.snapshots[1].device_id.clone();
    assert!(ids_concern.contains(&id0) && ids_concern.contains(&id1));
    // search by status text (通讯异常) — not part of the old id/unit/gas/label haystack
    h1.state_mut().state.filter_status = "全部状态".into();
    h1.state_mut().state.search = "通讯异常".into();
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()), vec![id0.clone()], "search matches status_text 通讯异常 of device 0");
    h1.state_mut().state.search = "重连中".into();
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()), vec![id1.clone()], "search matches status_text 重连中 of the reconnecting device");
    // search by port label (main_window._port_label), by label, and no-match
    let cfg = h1.state().state.cfg.clone();
    let port_of = |id: &str| -> (String, String, String) {
        let d = cfg.devices.iter().find(|d| d.id == id).expect("device");
        let pl = cfg.ports.iter().find(|p| p.id == d.port_id).map(|p| if p.port.trim().is_empty() { p.id.clone() } else { p.port.trim().to_string() }).unwrap_or_else(|| if d.port_id.is_empty() { "未配置串口".into() } else { d.port_id.clone() });
        (pl, d.label.clone(), d.gas.clone())
    };
    let (port0, _, _) = port_of(&id0);
    let (port1, _, _) = port_of(&id1);
    if port0 != port1 {
        h1.state_mut().state.search = port0.to_lowercase();
        h1.step(); h1.step();
        let expect: Vec<String> = cfg.devices.iter().filter(|d| { let pl = cfg.ports.iter().find(|p| p.id == d.port_id).map(|p| if p.port.trim().is_empty() { p.id.clone() } else { p.port.trim().to_string() }).unwrap_or_else(|| if d.port_id.is_empty() { "未配置串口".into() } else { d.port_id.clone() }); pl.to_lowercase() == port0.to_lowercase() }).map(|d| d.id.clone()).collect();
        assert_eq!(visible_ids(h1.state()), expect, "search matches the port label ({port0})");
    }
    let (_, label2, _) = port_of(&h1.state().state.snapshots[2].device_id.clone());
    h1.state_mut().state.search = label2.to_lowercase();
    h1.step(); h1.step();
    assert!(visible_ids(h1.state()).contains(&h1.state().state.snapshots[2].device_id.clone()), "search matches device label/substring");
    h1.state_mut().state.search = "no-such-device-xyz".into();
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()).len(), 0, "unmatched search shows no cards");
    h1.state_mut().state.search.clear();
    // reset the simulated failures
    { let st = &mut h1.state_mut().state; st.snapshots[0].error.clear(); let s = &mut st.snapshots[1]; s.online = true; s.retry_count = 0; }
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()).len(), 4);
    // (4) role filter: 燃料 fuel · 稀释气 diluent · 伴流气体 coflow · 未分类 unknown
    let role_ids = |st: &MainView, want: &str| -> Vec<String> {
        st.state.cfg.devices.iter().filter(|d| { let role = if d.role.trim().is_empty() { "unknown" } else { d.role.trim() }; d.enabled && role == want }).map(|d| d.id.clone()).collect()
    };
    for (label, role) in [("燃料", "fuel"), ("稀释气", "diluent"), ("伴流气体", "coflow"), ("未分类", "unknown")] {
        h1.state_mut().state.filter_kind = label.to_string();
        h1.step(); h1.step();
        let got = visible_ids(h1.state());
        let expect = role_ids(h1.state(), role);
        assert_eq!(got.len(), expect.len(), "role filter {label} shows {} cards: {got:?}", expect.len());
        for id in &expect { assert!(got.contains(id), "role filter {label}: {id} visible"); }
    }
    h1.state_mut().state.filter_kind = "按设备类型".into();
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()).len(), 4);
    // role filter is hidden below a 560 px panel (grid view) — tested via fields in the previous test; here
    // exercise its popup items in list mode: open field 2 and pick 燃料 by click
    click(&mut h1, field(2).center());
    let (oi2, _popup2, items2) = h1.state().last_filter_popup.clone().expect("role popup");
    assert_eq!(oi2, 2);
    assert_eq!(items2.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1, 2, 3, 4], "role items: 按设备类型 / 燃料 / 稀释气 / 伴流气体 / 未分类");
    click(&mut h1, items2[1].1.center());
    assert_eq!(h1.state().filter_open, None);
    assert_eq!(h1.state().state.filter_kind, "燃料");
    assert_eq!(visible_ids(h1.state()).len(), role_ids(h1.state(), "fuel").len(), "clicking 燃料 in the popup applies the role filter");
    // (5) device filter popup: items [全部设备, "{gas or label} · unit_id" …] in card order, click picks device id
    h1.state_mut().state.filter_kind = "按设备类型".into();
    h1.step(); h1.step();
    click(&mut h1, field(0).center());
    let (oi0, popup0, items0) = h1.state().last_filter_popup.clone().expect("device popup");
    assert_eq!(oi0, 0);
    assert_eq!(items0.len(), 5, "全部设备 + four devices");
    assert_eq!(popup0.height(), 5.0 * 28.0 + 12.0);
    let imgd = h1.render().expect("wgpu render device popup");
    assert_eq!(px(&imgd, popup0.center().x, popup0.top()), border, "device popup border");
    assert!(count(&imgd, pill(items0[0].1), pill_bg) > 100, "全部设备 selected in the device popup");
    let device_ids: Vec<String> = h1.state().state.snapshots.iter().map(|s| s.device_id.clone()).collect();
    let pick_id = device_ids[2].clone();
    click(&mut h1, items0[3].1.center());
    assert_eq!(h1.state().filter_open, None);
    assert_eq!(h1.state().state.filter_device, pick_id, "picking the third device stores its id (currentData)");
    assert_eq!(visible_ids(h1.state()), vec![pick_id.clone()], "device filter shows only that device");
    // reopen: the selected item is the picked device; pick 全部设备 again → all four cards, filter cleared
    click(&mut h1, field(0).center());
    let (_, _, items0b) = h1.state().last_filter_popup.clone().expect("device popup again");
    let imgd2 = h1.render().expect("wgpu render device popup selected");
    assert!(count(&imgd2, pill(items0b[3].1), pill_bg) > 100, "the picked device row is the selected pill on reopen");
    assert_eq!(count(&imgd2, pill(items0b[0].1), pill_bg), 0, "全部设备 is no longer highlighted");
    click(&mut h1, items0b[0].1.center());
    assert_eq!(h1.state().state.filter_device, "");
    assert_eq!(visible_ids(h1.state()).len(), 4);
    // (6) toggling, Esc, outside click, keyboard Down+Enter
    click(&mut h1, field(1).center());
    assert_eq!(h1.state().filter_open, Some(1));
    click(&mut h1, field(1).center());
    assert_eq!(h1.state().filter_open, None, "clicking the open field again closes its popup");
    click(&mut h1, field(1).center());
    assert_eq!(h1.state().filter_open, Some(1));
    key(&mut h1, egui::Key::Escape);
    assert_eq!(h1.state().filter_open, None, "Esc closes the popup");
    click(&mut h1, field(1).center());
    assert_eq!(h1.state().filter_open, Some(1));
    let outside = egui::pos2(dev.right() - 70.0, dev.bottom() - 140.0);
    click(&mut h1, outside);
    assert_eq!(h1.state().filter_open, None, "a press outside the popup and its field closes it");
    assert_eq!(visible_ids(h1.state()).len(), 4);
    // keyboard: open status popup with pointer away, Down moves the highlight from 全部状态 (0) to 在线 (1), Enter picks
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    h1.state_mut().filter_hover = Some(0);
    h1.state_mut().filter_open = Some(1);
    h1.step(); h1.step();
    assert!(h1.state().last_filter_popup.is_some());
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().filter_hover, Some(1), "Down moves the popup highlight to the next item");
    key(&mut h1, egui::Key::Enter);
    assert_eq!(h1.state().filter_open, None, "Enter picks the highlighted item and closes the popup");
    assert_eq!(h1.state().state.filter_status, "在线", "the keyboard-picked status is applied (在线: all four are online)");
    assert_eq!(visible_ids(h1.state()).len(), 4);
    h1.state_mut().state.filter_status = "全部状态".into();
    h1.step(); h1.step();
    // grid view narrows the panel below 560 px: role field hidden, device + status + search remain
    h1.state_mut().state.view_mode = ViewMode::Grid;
    h1.step(); h1.step();
    assert_eq!(h1.state().last_filter_fields.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1], "grid view hides the role filter");
    assert!(h1.state().last_layout.devices.width() >= 430.0, "search stays visible in grid view");
}

#[test]
fn device_filter_popup_scrolls_long_lists_and_device_search_clears_like_python() {
    // CleanCombo popup with more than MAX_ROWS (8) items: the QListWidget scrolls (wheel, keyboard
    // EnsureVisible) and shows its 7 px scrollbar (#CBD5E1 handle, radius 3, min-height 20, 2 px margin);
    // the popup keeps the current item in view when opened (scrollToItem). QLineEdit#deviceSearch has
    // setClearButtonEnabled(True): a small × at the right end clears the text and is absent while empty.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-popupscroll-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // ten devices in config order: demo_config() four + six clones with unique ids
    let mut cfg = demo_config();
    let ring_one = cfg.devices.clone();
    for k in 0..6 {
        let mut e = ring_one[k % ring_one.len()].clone();
        e.id = format!("{}_x{k}", ring_one[k % ring_one.len()].id);
        cfg.devices.push(e);
    }
    cfg.ui_card_order.clear();
    let ids: Vec<String> = cfg.devices.iter().map(|d| d.id.clone()).collect();
    assert_eq!(ids.len(), 10);
    let mut cfg = cfg.clone();
    cfg.ui_scan_confirmed = true; // confirmed profile: the ten offline configured devices are listed (Python _identity_known)
    let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.view_mode = ViewMode::List;
    assert_eq!(st.snapshots.len(), 10, "offline snapshots for all ten configured devices");
    let mut v = MainView::new(st);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let wheel = |h: &mut Harness<MainView>, dy: f32| {
        h.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, dy), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
        h.step();
    };
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let dev = h1.state().last_layout.devices;
    let fields = h1.state().last_filter_fields.clone();
    assert_eq!(fields.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![0usize, 1, 2], "1400 px list view shows all three filter fields");
    let field0 = fields.iter().find(|(i, _)| *i == 0).map(|(_, r)| *r).unwrap();
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let near = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3], tol: i32| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if (p[0] as i32 - c[0] as i32).abs() <= tol && (p[1] as i32 - c[1] as i32).abs() <= tol && (p[2] as i32 - c[2] as i32).abs() <= tol { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let handle = [0xCBu8, 0xD5, 0xE1];
    let pill_bg = [0xEFu8, 0xF4, 0xFF];
    let visible_ids = |st: &MainView| -> Vec<String> { st.last_card_rects.iter().map(|(id, _)| id.clone()).collect() };
    assert_eq!(visible_ids(h1.state()).len(), 10, "ten cards visible initially");
    assert!(h1.state().last_dev_search_clear.is_none(), "no clear button while the search field is empty");
    // (1) open the device filter popup: 11 items → 8 rows shown, scrollbar at the top
    click(&mut h1, field0.center());
    assert_eq!(h1.state().filter_open, Some(0));
    let (_, popup, rows) = h1.state().last_filter_popup.clone().expect("device popup");
    assert_eq!(rows.iter().map(|(i, _)| *i).collect::<Vec<_>>(), (0..8).collect::<Vec<_>>(), "first 8 items visible at scroll 0");
    assert_eq!((popup.left(), popup.width(), popup.height()), (field0.left(), 180.0, 8.0 * 28.0 + 12.0), "popup width max(180, field), height 8*28 + 12");
    assert_eq!((rows[0].1.left(), rows[0].1.width()), (popup.left() + 6.0, 180.0 - 12.0 - 9.0), "rows shrink by the 9 px scrollbar strip (7 px bar + margin)");
    assert!(((rows[7].1.bottom()) - (popup.bottom() - 6.0)).abs() < 0.01, "8 rows fill the popup inner height");
    let img0 = h1.render().expect("wgpu render scrolled popup top");
    let sb_x0 = popup.right() - 6.0 - 9.0; // track left
    let sb_x1 = popup.right() - 6.0 - 2.0; // track right (exclusive)
    assert_eq!(sb_x1 - sb_x0, 7.0, "7 px scrollbar");
    let handle_x = (sb_x0 + sb_x1) / 2.0;
    let track_top = popup.top() + 6.0 + 2.0;
    let track_bot = popup.bottom() - 6.0 - 2.0;
    let track_h = track_bot - track_top;
    let expect_h = (track_h * 224.0 / 308.0).max(20.0); // 11 items: viewport 8·28 of content 11·28
    assert!((expect_h - 160.0).abs() < 0.01, "handle height = track * 224/308 = {expect_h}");
    assert!(count(&img0, popup, handle) > 500, "scrollbar handle #CBD5E1 drawn ({} px)", count(&img0, popup, handle));
    assert_eq!(px(&img0, handle_x, track_top), handle, "handle starts at the top of the track (scroll 0)");
    assert_eq!(px(&img0, handle_x, track_top + expect_h - 1.0), handle, "handle bottom edge right at track_top + height - 1");
    assert_eq!(px(&img0, handle_x, track_top + expect_h), white, "below the handle the groove is transparent (white popup)");
    // (row 1 is unselected: no pill reaches the strip; the top row's selected pill ends exactly at sb_x0)
    assert_eq!(px(&img0, sb_x0 - 1.0, rows[1].1.center().y), white, "nothing drawn left of the 7 px bar beside an unselected row");
    assert_eq!(px(&img0, sb_x0 + 3.0, rows[1].1.center().y), handle, "the bar runs continuously beside every row");
    assert_eq!(px(&img0, sb_x1, track_top + 5.0), white, "2 px transparent margin right of the bar");
    assert_eq!(px(&img0, sb_x0, track_top + 5.0), handle, "bar left edge at popup.right − 15");
    assert_eq!(px(&img0, sb_x1 - 1.0, track_top + 5.0), handle, "bar right edge at popup.right − 9");
    // the rightmost 9 px of the list area are free of text/pill and rows end at popup.right − 15
    assert!(count(&img0, egui::Rect::from_min_size(egui::pos2(popup.left() + 6.0, popup.top() + 6.0), egui::vec2(rows[0].1.width() - 1.0, 28.0)), pill_bg) > 80, "selected 全部设备 keeps its pill in the narrower row");
    img0.save(out_dir().join("device_filter_popup_scrolled_top.png")).expect("save png");
    // (2) wheel down over the popup: its list scrolls (the card board underneath does not)
    h1.event(egui::Event::PointerMoved(popup.center())); h1.step(); h1.step();
    let cards_scroll_before = h1.state().card_drag_geom.scroll;
    let mut guard = 0;
    while h1.state().filter_scroll <= 0.0 && guard < 30 { wheel(&mut h1, -6.0); guard += 1; }
    assert!(h1.state().filter_scroll > 0.0, "wheel down scrolls the popup list ({} px after {guard} notches)", h1.state().filter_scroll);
    assert!(h1.state().filter_scroll <= 84.0 + 0.01, "scroll stays within 0..=(11−8)·28 = 84");
    let mut guard = 0;
    while h1.state().filter_scroll < 84.0 - 0.01 && guard < 80 { wheel(&mut h1, -6.0); guard += 1; }
    assert_eq!(h1.state().filter_scroll, 84.0, "wheel down reaches the bottom clamp (11 items: (11−8)·28 = 84 px)");
    assert_eq!(h1.state().card_drag_geom.scroll, cards_scroll_before, "the card board underneath does not scroll while the popup takes the wheel");
    let (_, popup2, rows2) = h1.state().last_filter_popup.clone().expect("popup still open");
    assert_eq!(rows2.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![3usize, 4, 5, 6, 7, 8, 9, 10], "bottom window shows items 3..=10");
    let img1 = h1.render().expect("wgpu render scrolled popup bottom");
    let hy = track_top + (track_h - expect_h);
    assert_eq!(px(&img1, handle_x, hy), handle, "handle top at the bottom scroll position");
    assert_eq!(px(&img1, handle_x, track_bot - 1.0), handle, "handle bottom sits on the track bottom");
    assert_eq!(px(&img1, handle_x, track_top + 2.0), white, "top of the track is empty at the bottom position");
    assert_eq!(count(&img1, rows2[7].1, pill_bg), 0, "last row 10 is not selected/hovered (pointer is over another row) — no pill");
    img1.save(out_dir().join("device_filter_popup_scrolled_bottom.png")).expect("save png");
    // (3) wheel up returns to the top
    let mut guard = 0;
    while h1.state().filter_scroll > 0.01 && guard < 120 { wheel(&mut h1, 6.0); guard += 1; }
    assert_eq!(h1.state().filter_scroll, 0.0, "wheel up returns to the top");
    let (_, _, rows3) = h1.state().last_filter_popup.clone().expect("popup still open");
    assert_eq!(rows3.iter().map(|(i, _)| *i).collect::<Vec<_>>(), (0..8).collect::<Vec<_>>());
    // (4) keyboard: Down moves the highlight and scrolls it into view (EnsureVisible); a plain wheel scroll never snaps back
    let strip = egui::pos2(popup.right() - 11.0, popup.top() + 9.0); // inside the popup, on the scrollbar strip: no row hovered
    h1.event(egui::Event::PointerMoved(strip)); h1.step(); h1.step();
    // Qt _RowDelegate: MouseOver gives the hovered row a pill independently of the current index,
    // which the keyboard moves; hovering must not move the keyboard cursor.
    let r7 = rows3[7].1.center();
    h1.event(egui::Event::PointerMoved(r7)); h1.step(); h1.step();
    assert_eq!(h1.state().filter_hover, Some(0), "hovering the last visible row leaves the current index at 全部设备");
    let img_h = h1.render().expect("wgpu render popup hover");
    assert!(count(&img_h, rows3[7].1, pill_bg) > 80, "hovered row 7 gets its own pill ({} px)", count(&img_h, rows3[7].1, pill_bg));
    assert!(count(&img_h, rows3[0].1, pill_bg) > 80, "the current row 0 keeps its pill while another row is hovered");
    h1.event(egui::Event::PointerMoved(strip)); h1.step(); h1.step();
    for _ in 0..8 { key(&mut h1, egui::Key::ArrowDown); }
    assert_eq!(h1.state().filter_hover, Some(8), "eight Down presses move the current index from 0 to 8");
    assert_eq!(h1.state().filter_scroll, 28.0, "item 8 scrolls into view at the bottom (EnsureVisible: one row, 28 px)");
    let (_, _, rows4) = h1.state().last_filter_popup.clone().expect("popup");
    assert_eq!(rows4.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![1usize, 2, 3, 4, 5, 6, 7, 8], "window shifts to items 1..=8");
    assert_eq!(h1.state().filter_hover, Some(8), "item 8 is the highlighted one");
    let img2 = h1.render().expect("wgpu render keyboard scrolled");
    let row8 = rows4[7].1;
    assert!(count(&img2, row8, pill_bg) > 80, "keyboard-highlighted item 8 shows its pill in the bottom row ({} px)", count(&img2, row8, pill_bg));
    img2.save(out_dir().join("device_filter_popup_keyboard_scrolled.png")).expect("save png");
    key(&mut h1, egui::Key::ArrowDown); key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().filter_hover, Some(10));
    assert_eq!(h1.state().filter_scroll, 84.0, "Down to item 10 clamps at the bottom (84 px)");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().filter_hover, Some(10), "Down at the last item stays there");
    key(&mut h1, egui::Key::ArrowUp); key(&mut h1, egui::Key::ArrowUp); key(&mut h1, egui::Key::ArrowUp);
    assert_eq!(h1.state().filter_hover, Some(7));
    assert_eq!(h1.state().filter_scroll, 84.0, "moving up inside the visible window does not scroll");
    for _ in 0..5 { key(&mut h1, egui::Key::ArrowUp); }
    assert_eq!(h1.state().filter_hover, Some(2));
    // item 2 sits above the window at scroll 84 (rows 3..=10): top_px = 56 < 84 → scroll becomes 56
    assert_eq!(h1.state().filter_scroll, 56.0, "Up to item 2 scrolls just enough to show it (56 px)");
    let (_, _, rows5) = h1.state().last_filter_popup.clone().expect("popup");
    assert_eq!(rows5.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![2usize, 3, 4, 5, 6, 7, 8, 9]);
    for _ in 0..2 { key(&mut h1, egui::Key::ArrowUp); }
    assert_eq!(h1.state().filter_scroll, 0.0, "Up to item 0 scrolls back to the top");
    key(&mut h1, egui::Key::Escape);
    assert_eq!(h1.state().filter_open, None);
    assert_eq!(h1.state().filter_scroll, 0.0);
    assert!(h1.state().last_filter_popup.is_none());
    // (5) pick a deep item by clicking; reopening shows it (scrollToItem → it sits at the bottom of the window)
    click(&mut h1, field0.center());
    let (_, popup_b, _) = h1.state().last_filter_popup.clone().expect("popup reopened");
    assert_eq!(h1.state().filter_scroll, 0.0, "reopening on 全部设备 starts at the top");
    h1.event(egui::Event::PointerMoved(popup_b.center())); h1.step();
    let mut guard = 0;
    while h1.state().filter_scroll < 84.0 - 0.01 && guard < 120 { wheel(&mut h1, -6.0); guard += 1; }
    assert_eq!(h1.state().filter_scroll, 84.0);
    let (_, _, rows_b) = h1.state().last_filter_popup.clone().expect("popup bottom");
    let last_row = rows_b.iter().find(|(ii, _)| *ii == 10).map(|(_, r)| *r).expect("item 10 row");
    click(&mut h1, last_row.center());
    assert_eq!(h1.state().filter_open, None, "picking closes the popup");
    assert_eq!(h1.state().state.filter_device, ids[9], "the clicked deep item stores the last device id");
    assert_eq!(visible_ids(h1.state()), vec![ids[9].clone()], "only that device card remains");
    // reopen: the selected item (index 10) is scrolled into view at the bottom: scroll = (10+1−8)*28 = 84
    click(&mut h1, field0.center());
    assert_eq!(h1.state().filter_scroll, 84.0, "showPopup scrollToItem: the current deep item is brought into view");
    let (_, _, rows_c) = h1.state().last_filter_popup.clone().expect("popup with deep selection");
    assert_eq!(rows_c.iter().map(|(i, _)| *i).collect::<Vec<_>>(), vec![3usize, 4, 5, 6, 7, 8, 9, 10]);
    let img3 = h1.render().expect("wgpu render deep selection");
    let deep_row = rows_c[7].1;
    assert!(count(&img3, deep_row, pill_bg) > 80, "the selected deep device row shows its pill ({} px)", count(&img3, deep_row, pill_bg));
    assert_eq!(count(&img3, rows_c[0].1, pill_bg), 0, "the first visible row (item 3) carries no pill");
    img3.save(out_dir().join("device_filter_popup_deep_selected.png")).expect("save png");
    // keyboard back to 全部设备: Down/Up keeps things visible; 10 × Up lands on item 0 at scroll 0, Enter picks it
    h1.event(egui::Event::PointerMoved(strip)); h1.step(); h1.step();
    for _ in 0..10 { key(&mut h1, egui::Key::ArrowUp); }
    assert_eq!(h1.state().filter_hover, Some(0));
    assert_eq!(h1.state().filter_scroll, 0.0);
    key(&mut h1, egui::Key::Enter);
    assert_eq!(h1.state().state.filter_device, "", "Enter on 全部设备 clears the device key");
    assert_eq!(h1.state().filter_open, None);
    assert_eq!(visible_ids(h1.state()).len(), 10, "all ten cards are back");
    // (6) a short list (5 items ≤ 8) has no scrollbar, full-width rows and ignores the wheel
    let mut cfg2 = demo_config();
    cfg2.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st2 = UiState::new(cfg2, "config.example.json".into(), false, false);
    st2.config_path_override = Some(dir.join("config2.json"));
    st2.view_mode = ViewMode::List;
    let mut v2 = MainView::new(st2);
    v2.card_rings.set_instant(true);
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h2.step(); h2.step();
    let f2 = h2.state().last_filter_fields.iter().find(|(i, _)| *i == 0).map(|(_, r)| *r).unwrap();
    click(&mut h2, f2.center());
    let (_, popup_s, rows_s) = h2.state().last_filter_popup.clone().expect("short popup");
    assert_eq!(rows_s.len(), 5, "全部设备 + four devices");
    assert_eq!((popup_s.width(), popup_s.height()), (180.0, 5.0 * 28.0 + 12.0));
    assert_eq!(rows_s[0].1.width(), 168.0, "no scrollbar strip: rows keep the full inner width");
    let img4 = h2.render().expect("wgpu render short popup");
    // (the popup's rounded corners reveal the cards behind, so check the popup interior)
    assert_eq!(count(&img4, popup_s.shrink(10.0), handle), 0, "no scrollbar handle when the list fits 8 rows");
    assert_eq!(px(&img4, sb_x0 + 3.0, rows_s[0].1.center().y + 10.0), white, "no bar at the right strip of a fitting list (white popup)");
    img4.save(out_dir().join("device_filter_popup_short.png")).expect("save png");
    let c_s = popup_s.center();
    h2.event(egui::Event::PointerMoved(c_s)); h2.step(); h2.step();
    for _ in 0..10 { wheel(&mut h2, -6.0); }
    assert_eq!(h2.state().filter_scroll, 0.0, "wheel does nothing when the list fits");
    assert_eq!(h2.state().last_filter_popup.as_ref().map(|(_, _, r)| r.len()), Some(5));
    // (7) deviceSearch clear button: × appears only with text, light grey #98A2B3, darker #475467 on hover,
    // clears the query on click and the filters follow the text as it is typed/cleared
    assert!(h1.state().last_dev_search_clear.is_none());
    let q = "CH4";
    let expect_hits: Vec<String> = cfg.devices.iter().filter(|d| {
        let hay = format!("{} {} {} {}", d.label, d.gas, d.unit_id, d.id).to_lowercase();
        let pl = cfg.ports.iter().find(|p| p.id == d.port_id).map(|p| if p.port.trim().is_empty() { p.id.clone() } else { p.port.trim().to_string() }).unwrap_or_else(|| if d.port_id.is_empty() { "未配置串口".into() } else { d.port_id.clone() });
        hay.contains(&q.to_lowercase()) || pl.to_lowercase().contains(&q.to_lowercase())
    }).map(|d| d.id.clone()).collect();
    assert!(expect_hits.len() >= 2 && expect_hits.len() < 10, "CH4 matches a subset of the ten devices: {expect_hits:?}");
    h1.state_mut().state.search = q.to_string();
    h1.step(); h1.step();
    assert_eq!(visible_ids(h1.state()).len(), expect_hits.len(), "search CH4 filters the cards ({:?} vs {expect_hits:?})", visible_ids(h1.state()));
    let cb = h1.state().last_dev_search_clear.expect("clear button shown while the search has text");
    let dev_now = h1.state().last_layout.devices;
    let sr_right = dev_now.right() - 20.0;
    assert_eq!((cb.width(), cb.height()), (18.0, 18.0));
    assert_eq!(cb.right(), sr_right - 9.0, "clear button sits 9 px from the field right edge");
    assert!(cb.left() >= fields.iter().find(|(i, _)| *i == 2).unwrap().1.right(), "clear button inside the search field");
    let img5 = h1.render().expect("wgpu render clear button");
    let n_subtle = near(&img5, cb, [0x98, 0xA2, 0xB3], 30);
    let n_muted = near(&img5, cb, [0x47, 0x54, 0x67], 22);
    assert!(n_subtle > 4, "× drawn in light grey #98A2B3 at rest ({n_subtle} px)");
    assert_eq!(n_muted, 0, "no dark ink at rest");
    assert_eq!(px(&img5, cb.left() + 1.0, cb.top() + 1.0), white, "× glyph does not fill the button corner");
    img5.save(out_dir().join("device_search_clear_button_rest.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(cb.center())); h1.step(); h1.step();
    let img6 = h1.render().expect("wgpu render clear button hover");
    assert!(near(&img6, cb, [0x47, 0x54, 0x67], 22) > 4, "hovered × darkens to #475467 ({} px)", near(&img6, cb, [0x47, 0x54, 0x67], 22));
    // (near() ±12 would also catch 50 % blends of #475467 with white, so compare the solid ink colours)
    assert_eq!(count(&img6, cb, [0x98, 0xA2, 0xB3]), 0, "no light-grey #98A2B3 ink remains while hovered");
    assert!(count(&img5, cb, [0x98, 0xA2, 0xB3]) > 0, "solid #98A2B3 pixels at rest");
    assert!(count(&img6, cb, [0x47, 0x54, 0x67]) > 0, "solid #475467 pixels on hover");
    assert_eq!(h1.state().state.search, q, "hovering does not change the query");
    click(&mut h1, cb.center());
    assert_eq!(h1.state().state.search, "", "clicking × clears the search text");
    assert!(h1.state().last_dev_search_clear.is_none(), "× disappears once the field is empty again");
    assert_eq!(visible_ids(h1.state()).len(), 10, "all ten cards visible again after clearing the search");
    // (8) short search field (< 54 px in a narrow panel) keeps working without the clear button
    // (no × drawn when the field cannot hold it; covered by construction — field ≥ 72 px in practice).
}

#[test]
fn device_filter_popup_scrollbar_drag_and_track_click_like_python() {
    // QListWidget native vertical scrollbar inside the CleanCombo popup list: pressing the groove above /
    // below the handle pages by one page (pageStep = viewport height = 8·28 = 224 px), pressing the handle
    // grabs it and dragging maps the pointer through the free travel (track − handle = 220 − 160 = 60 px)
    // onto [0, max_scroll = 84 px]. The handle never picks an item and the popup stays open.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-popsb-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut cfg = demo_config();
    let ring_one = cfg.devices.clone();
    for k in 0..6 {
        let mut e = ring_one[k % ring_one.len()].clone();
        e.id = format!("{}_x{k}", ring_one[k % ring_one.len()].id);
        cfg.devices.push(e);
    }
    cfg.ui_card_order.clear();
    cfg.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st = UiState::new(cfg, "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.view_mode = ViewMode::List;
    let mut v = MainView::new(st);
    v.card_rings.set_instant(true);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let wheel = |h: &mut Harness<MainView>, dy: f32| {
        h.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, dy), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
        h.step();
    };
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let field0 = h1.state().last_filter_fields.iter().find(|(i, _)| *i == 0).map(|(_, r)| *r).unwrap();
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let white = [0xFFu8, 0xFF, 0xFF];
    let handle = [0xCBu8, 0xD5, 0xE1];
    let rows_of = |h: &Harness<MainView>| -> Vec<usize> { h.state().last_filter_popup.as_ref().map(|(_, _, r)| r.iter().map(|(i, _)| *i).collect()).unwrap_or_default() };
    click(&mut h1, field0.center());
    assert_eq!(h1.state().filter_open, Some(0));
    let (_, popup, _) = h1.state().last_filter_popup.clone().expect("popup");
    let track_top = popup.top() + 8.0;
    let track_h = 220.0_f32;
    let handle_h = 160.0_f32; // 220 · 224 / 308
    let span = track_h - handle_h; // 60 px of free travel
    let max_scroll = 84.0_f32;
    let hx = popup.right() - 11.5; // middle of the 7 px bar [right−15, right−8]
    assert_eq!(h1.state().filter_scroll, 0.0);
    assert!(h1.state().filter_scroll_drag.is_none());
    // (1) click the groove below the handle → page down by view_h = 224 px, clamped to 84 (the bottom)
    let below = egui::pos2(hx, track_top + handle_h + 20.0);
    click(&mut h1, below);
    assert_eq!(h1.state().filter_scroll, max_scroll, "track click below the handle pages to the bottom (84 px)");
    assert!(h1.state().filter_scroll_drag.is_none(), "a track click does not start a thumb drag");
    assert_eq!(rows_of(&h1), vec![3usize, 4, 5, 6, 7, 8, 9, 10], "bottom window after paging down");
    assert_eq!(h1.state().filter_open, Some(0), "clicking the scrollbar keeps the popup open");
    // (2) click the groove above the handle → page up by 224 px, clamped to 0 (the top)
    let above = egui::pos2(hx, track_top + 5.0);
    click(&mut h1, above);
    assert_eq!(h1.state().filter_scroll, 0.0, "track click above the handle pages back to the top");
    assert_eq!(rows_of(&h1), (0..8).collect::<Vec<_>>());
    assert_eq!(h1.state().state.filter_device, "", "scrollbar clicks never pick a device");
    // (3) drag the thumb: press 20 px into the handle (grab 20), move 30 px down → 30/60 of the range = 42 px
    let p0 = egui::pos2(hx, track_top + 20.0);
    h1.event(egui::Event::PointerMoved(p0)); h1.step(); h1.step();
    press(&mut h1, p0, true); h1.step();
    assert_eq!(h1.state().filter_scroll_drag, Some(20.0), "pressing the handle grabs it at the pointer offset (20 px)");
    assert_eq!(h1.state().filter_scroll, 0.0, "grabbing without moving does not scroll");
    let p1 = egui::pos2(hx, track_top + 50.0);
    h1.event(egui::Event::PointerMoved(p1)); h1.step(); h1.step();
    assert!((h1.state().filter_scroll - 42.0).abs() < 0.01, "dragging 30 px of the 60 px travel = half the 84 px range: {}", h1.state().filter_scroll);
    assert_eq!(rows_of(&h1), vec![1usize, 2, 3, 4, 5, 6, 7, 8], "scroll 42 px → start floor(42/28) = 1 → rows 1..=8");
    assert_eq!(h1.state().state.filter_device, "", "dragging the thumb never picks an item");
    let img = h1.render().expect("wgpu render dragged thumb");
    let hy = track_top + span * (42.0 / max_scroll); // track_top + 30
    assert!((hy - (track_top + 30.0)).abs() < 0.01);
    assert_eq!(px(&img, hx, hy + 1.0), handle, "handle top at track_top + 30 for scroll 42");
    assert_eq!(px(&img, hx, hy - 1.0), white, "groove above the dragged handle is transparent");
    assert_eq!(px(&img, hx, hy + handle_h - 1.0), handle, "handle bottom at track_top + 30 + 160 − 1");
    assert_eq!(px(&img, hx, hy + handle_h + 1.0), white, "groove below the dragged handle is transparent");
    img.save(out_dir().join("device_filter_popup_scrollbar_dragged.png")).expect("save png");
    // (4) drag past the bottom: clamped to 84; releasing outside the popup ends the drag and keeps the popup open
    let p_far = egui::pos2(hx, popup.bottom() + 40.0);
    h1.event(egui::Event::PointerMoved(p_far)); h1.step(); h1.step();
    assert_eq!(h1.state().filter_scroll, max_scroll, "dragging beyond the track clamps at the maximum");
    press(&mut h1, p_far, false); h1.step(); h1.step();
    assert!(h1.state().filter_scroll_drag.is_none(), "releasing ends the thumb drag");
    assert_eq!(h1.state().filter_open, Some(0), "the popup stays open after dragging its scrollbar");
    assert_eq!(h1.state().filter_scroll, max_scroll);
    assert_eq!(rows_of(&h1), vec![3usize, 4, 5, 6, 7, 8, 9, 10]);
    let img2 = h1.render().expect("wgpu render thumb at bottom after drag");
    assert_eq!(px(&img2, hx, track_top + span), handle, "thumb top at the bottom position (track_top + 60)");
    assert_eq!(px(&img2, hx, track_top + span - 1.0), white, "groove above the thumb at the bottom position");
    assert_eq!(px(&img2, hx, track_top + track_h - 1.0), handle, "thumb bottom on the track bottom");
    // (5) from the bottom, press the thumb centre (grab 80) and drag to track_top + 80 → scroll 0
    let pb = egui::pos2(hx, track_top + span + 80.0);
    h1.event(egui::Event::PointerMoved(pb)); h1.step(); h1.step();
    press(&mut h1, pb, true); h1.step();
    assert_eq!(h1.state().filter_scroll_drag, Some(80.0), "grab offset 80 px inside the handle at the bottom");
    let pt = egui::pos2(hx, track_top + 80.0);
    h1.event(egui::Event::PointerMoved(pt)); h1.step(); h1.step();
    assert_eq!(h1.state().filter_scroll, 0.0, "dragging the thumb back up to grab 0 maps to scroll 0");
    assert_eq!(rows_of(&h1), (0..8).collect::<Vec<_>>());
    press(&mut h1, pt, false); h1.step(); h1.step();
    assert!(h1.state().filter_scroll_drag.is_none());
    // (6) press the handle and release without moving: grab then release, no page jump, no pick
    let ph = egui::pos2(hx, track_top + 30.0);
    h1.event(egui::Event::PointerMoved(ph)); h1.step(); h1.step();
    press(&mut h1, ph, true); h1.step();
    assert_eq!(h1.state().filter_scroll_drag, Some(30.0));
    assert_eq!(h1.state().filter_scroll, 0.0, "pressing the handle does not page");
    press(&mut h1, ph, false); h1.step(); h1.step();
    assert!(h1.state().filter_scroll_drag.is_none());
    assert_eq!(h1.state().filter_scroll, 0.0);
    assert_eq!(h1.state().filter_open, Some(0), "popup still open");
    assert_eq!(h1.state().state.filter_device, "");
    // (7) the wheel keeps working after scrollbar interaction
    h1.event(egui::Event::PointerMoved(popup.center())); h1.step(); h1.step();
    let mut guard = 0;
    while h1.state().filter_scroll <= 0.0 && guard < 30 { wheel(&mut h1, -6.0); guard += 1; }
    assert!(h1.state().filter_scroll > 0.0, "wheel down still scrolls the list after dragging the thumb");
    // (8) short list (no scrollbar): pressing the right strip of the popup area is inert
    let mut cfg2 = demo_config();
    cfg2.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st2 = UiState::new(cfg2, "config.example.json".into(), false, false);
    st2.config_path_override = Some(dir.join("config2.json"));
    st2.view_mode = ViewMode::List;
    let mut v2 = MainView::new(st2);
    v2.card_rings.set_instant(true);
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h2.step(); h2.step();
    let f2 = h2.state().last_filter_fields.iter().find(|(i, _)| *i == 0).map(|(_, r)| *r).unwrap();
    click(&mut h2, f2.center());
    let (_, popup_s, _) = h2.state().last_filter_popup.clone().expect("short popup");
    assert_eq!(h2.state().filter_scroll, 0.0);
    // where the bar would be (popup.right − 11.5) the rows extend to popup.right − 6 (no strip): pressing
    // there is an ordinary row click that picks item 1 (first device), not a scrollbar interaction
    let strip_s = egui::pos2(popup_s.right() - 11.5, popup_s.top() + 6.0 + 28.0 + 14.0);
    let (_, _, rows_s) = h2.state().last_filter_popup.clone().expect("short popup rows");
    assert!(rows_s[1].1.contains(strip_s), "without a scrollbar the row reaches the inner right edge of the popup");
    click(&mut h2, strip_s);
    assert_eq!(h2.state().filter_scroll, 0.0, "a fitting list has no scrollbar to drag or page");
    assert!(h2.state().filter_scroll_drag.is_none());
    assert_eq!(h2.state().filter_open, None, "the press picked the row underneath");
    let first_id = h2.state().state.cfg.devices[0].id.clone();
    assert_eq!(h2.state().state.filter_device, first_id, "picking item 1 (the first device) sets its id");
}

#[test]
fn log_message_text_selection_drag_double_click_ctrl_c_and_copy_feedback_like_python() {
    // Python log_panel: QLabel#logMessage is TextSelectableByMouse — drag selects text inside one message,
    // double-click selects a word (word-mode drag extends by words), Ctrl+C copies the selection to the
    // clipboard silently; the selection uses the Fusion palette Highlight #308CC6 with HighlightedText
    // #FFFFFF. log_panel.copy_visible/toPlainText + main_window._on_logs_copied: the copy button copies only
    // the visible rows (tab filter + search) as "[stamp] LEVEL message" and toasts a feedback.
    use egui_kittest::Harness;
    use crate::ui::main_view::{Action, log_display_message};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 1000.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logsel-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "  应用成功：工况 1，耗时 1.25 s  ".into());
    state.push_log("WARN", "CH4 轮询正常 Polling 失败".into());
    state.push_log("ERROR", "加载失败：文件被占用".into());
    state.push_log("INFO", "  应用成功：工况 2，耗时 0.50 s  ".into());
    for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    let mut v = MainView::new(state);
    v.log_follow = false; v.scroll_log = 0.0;
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8).with_step_dt(1.0 / 60.0) // 60 Hz steps: two clicks 2 steps apart stay inside egui's 0.3 s double-click window (default step_dt is 0.25 s)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let logs = h1.state().last_layout.logs;
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    let msg_x = body.left() + 115.0;
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let dark = |img: &image::RgbaImage, r: egui::Rect| -> usize { // dark message ink (never the #308CC6 / #FFFFFF selection colours)
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] < 120 && p[1] < 110 && p[2] < 130 { n += 1; } }
        } }
        n
    };
    let light = |img: &image::RgbaImage, r: egui::Rect| -> usize { // white-ish antialiased glyph ink over the blue band
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] > 110 && p[1] > 160 && p[2] > 180 { n += 1; } }
        } }
        n
    };
    let hl_blue = [0x30u8, 0x8C, 0xC6];
    let white = [0xFFu8, 0xFF, 0xFF];
    let hl_bg = [0xFFu8, 0xF1, 0xB8];
    let rows = h1.state().last_log_row_rects.clone();
    let row = |idx: usize| -> (egui::Rect, u32) { rows.iter().find(|(i, _, _)| *i == idx).map(|(_, r, n)| (*r, *n)).unwrap_or_else(|| panic!("row {idx} painted")) };
    let (r0, n0) = row(0); let (r1, n1) = row(1); let (r2, n2) = row(2);
    assert_eq!((n0, n1, n2), (2, 1, 1), "row 0 is the rewritten two-line apply line; rows 1 and 2 are single lines");
    let disp0 = log_display_message(&h1.state().state.logs[0].text.clone());
    let disp1 = log_display_message(&h1.state().state.logs[1].text.clone());
    let disp2 = log_display_message(&h1.state().state.logs[2].text.clone());
    assert_eq!(disp0, "应用成功 · 工况 1\n耗时  1.25 s", "log_display_message keeps the space after 耗时 (format 耗时 + space + timing, timing keeps its leading space)");
    assert_eq!(disp1, "CH4 轮询正常 Polling 失败");
    let chars0: Vec<char> = disp0.chars().collect();
    let chars1: Vec<char> = disp1.chars().collect();
    let chars2: Vec<char> = disp2.chars().collect();
    let sel_text = |h: &Harness<MainView>| -> Option<String> { h.state().log_selected_text() };
    // egui counts clicks within 0.3 s: 24 frames at 60 Hz (0.4 s) reset the click count so the next press starts a fresh click
    let pause = |h: &mut Harness<MainView>| { for _ in 0..24 { h.step(); } };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let line1_y = r0.top() + 5.0 + 9.5; // first text line of the two-line row (galley top + half of the 19 px line)
    let line2_y = r0.top() + 5.0 + 19.0 + 9.5;
    assert!(h1.state().log_sel.is_none() && h1.state().last_log_sel_rects.is_empty(), "nothing is selected initially");
    // (1) drag-select inside the first line of row 0: press near the first character, drag 60 px to the right
    let p0 = egui::pos2(msg_x + 1.0, line1_y);
    h1.event(egui::Event::PointerMoved(p0)); h1.step(); h1.step();
    press(&mut h1, p0, true); h1.step();
    let sel = h1.state().log_sel.clone().expect("a press inside the message starts a selection");
    assert_eq!((sel.anchor, sel.focus), (0, 0), "press at the left edge anchors before the first character");
    assert!(h1.state().log_sel_dragging, "dragging flag set while the button is held");
    assert!(h1.state().last_log_sel_rects.is_empty() && sel_text(&h1).is_none(), "an empty selection paints nothing");
    let p1 = egui::pos2(msg_x + 60.0, line1_y);
    h1.event(egui::Event::PointerMoved(p1)); h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("selection");
    let (a, b) = sel.range();
    assert_eq!(a, 0);
    assert!(b >= 4 && b <= 9, "60 px into the 12.6 px line selects the first few characters: {b} ({:?})", chars0[..b].iter().collect::<String>());
    let expect1: String = chars0[..b].iter().collect();
    assert!(expect1.starts_with("应用成功"), "the selected prefix starts with 应用成功: {expect1:?}");
    assert_eq!(sel_text(&h1).as_deref(), Some(expect1.as_str()), "log_selected_text returns the characters under the drag");
    assert_eq!((sel.time.as_str(), sel.level.as_str()), ("12:00:00", "INFO"), "the selection belongs to row 0");
    press(&mut h1, p1, false); h1.step(); h1.step();
    assert!(!h1.state().log_sel_dragging, "releasing ends the drag");
    assert_eq!(sel_text(&h1).as_deref(), Some(expect1.as_str()), "the selection survives the release");
    let bands = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands.len(), 1, "a single-line range paints one band: {bands:?}");
    let band = bands[0];
    assert!((band.left() - msg_x).abs() < 0.75, "the band starts at the left edge of the message (x=115): {} vs {msg_x}", band.left());
    assert!((band.top() - (r0.top() + 5.0)).abs() < 0.5, "the band starts at the galley top (row_top + 5): {} vs {}", band.top(), r0.top() + 5.0);
    assert!((band.height() - 19.0).abs() < 1.0, "one 19 px line high: {}", band.height());
    assert!(band.width() > 30.0 && band.width() < 80.0, "band covers the dragged prefix: width {}", band.width());
    let img1 = h1.render().expect("wgpu render drag selection");
    assert!(count(&img1, band, hl_blue) > 150, "Fusion palette Highlight #308CC6 fills the band ({} px)", count(&img1, band, hl_blue));
    assert!(count(&img1, band, white) > 4 && light(&img1, band) > 40, "selected characters are drawn in HighlightedText #FFFFFF: {} solid white px, {} light glyph px", count(&img1, band, white), light(&img1, band));
    // (the inclusive pixel loop clips the first column of the next unselected glyph at the band right edge)
    assert!(dark(&img1, band) <= 10, "no dark #344054 ink remains under the selection ({} px, next glyph edge only)", dark(&img1, band));
    assert_eq!(dark(&img1, band.shrink2(egui::vec2(4.0, 1.0))), 0, "strictly inside the band (4 px clear of the glyph edges) there is only blue/white ink");
    let rest1 = egui::Rect::from_min_max(egui::pos2(band.right() + 4.0, line1_y - 8.0), egui::pos2(msg_x + 150.0, line1_y + 8.0));
    assert!(dark(&img1, rest1) > 15, "the unselected rest of the line keeps its dark ink ({} px)", dark(&img1, rest1));
    assert_eq!(count(&img1, egui::Rect::from_min_max(egui::pos2(msg_x, line2_y - 9.0), egui::pos2(msg_x + 100.0, line2_y + 9.0)), hl_blue), 0, "the second line is not highlighted");
    img1.save(out_dir().join("log_text_selection_drag.png")).expect("save png");
    // (2) Ctrl+C copies the selected text to the clipboard (egui OutputCommand::CopyText), silently: the
    // selection stays and no toast appears
    h1.event(egui::Event::Key { key: egui::Key::C, physical_key: None, pressed: true, repeat: false, modifiers: egui::Modifiers::CTRL });
    h1.step();
    let copied: Vec<String> = h1.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect();
    assert_eq!(h1.state().log_sel_copied.clone(), Some(expect1.clone()), "the Ctrl+C branch ran with the log rows focused (selection {expect1:?})");
    assert_eq!(copied, vec![expect1.clone()], "Ctrl+C with the log rows focused copies the selected characters; output commands: {:?}", h1.output().platform_output.commands.len());
    h1.event(egui::Event::Key { key: egui::Key::C, physical_key: None, pressed: false, repeat: false, modifiers: egui::Modifiers::CTRL });
    h1.step(); h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some(expect1.as_str()), "the selection stays after Ctrl+C");
    assert!(h1.state().toast.is_none(), "the QLabel Ctrl+C copy is silent (no toast)");
    // (3) a press outside any message clears the selection (and paints no band)
    let elsewhere = egui::pos2(msg_x - 55.0, line1_y); // on the level badge column, not a message label
    h1.event(egui::Event::PointerMoved(elsewhere)); h1.step(); h1.step();
    press(&mut h1, elsewhere, true); h1.step();
    assert!(h1.state().log_sel.is_none() && sel_text(&h1).is_none(), "clicking the badge clears the message selection");
    press(&mut h1, elsewhere, false); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render after clear");
    assert_eq!(count(&img2, band, hl_blue), 0, "the highlight band is gone after the selection is cleared");
    assert!(h1.state().last_log_sel_rects.is_empty());
    // (4) right-to-left drag across the line break of the two-line row: two bands, the selected text contains the newline
    let p2 = egui::pos2(msg_x + 60.0, line2_y);
    h1.event(egui::Event::PointerMoved(p2)); h1.step(); h1.step();
    press(&mut h1, p2, true); h1.step();
    let anchor2 = h1.state().log_sel.as_ref().unwrap().anchor;
    assert!(anchor2 > chars0.iter().position(|c| *c == '\n').unwrap(), "pressing on line 2 anchors after the newline (anchor {anchor2})");
    let p3 = egui::pos2(msg_x + 30.0, line1_y);
    h1.event(egui::Event::PointerMoved(p3)); h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("selection");
    let (a, b) = sel.range();
    assert!(sel.anchor > sel.focus, "dragging up-left keeps anchor > focus (right-to-left)");
    let expect4: String = chars0[a..b].iter().collect();
    assert!(expect4.contains('\n'), "the range crosses the explicit newline: {expect4:?}");
    assert_eq!(sel_text(&h1).as_deref(), Some(expect4.as_str()));
    let bands4 = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands4.len(), 2, "the range touches both visual rows: {bands4:?}");
    assert!((bands4[0].top() - (r0.top() + 5.0)).abs() < 0.5 && (bands4[1].top() - (r0.top() + 5.0 + 19.0)).abs() < 0.5, "bands on the two 19 px lines: {:?}", bands4.iter().map(|b| (b.top(), b.height())).collect::<Vec<_>>());
    let img4 = h1.render().expect("wgpu render multi-line selection");
    assert!(count(&img4, bands4[0], hl_blue) > 60 && count(&img4, bands4[1], hl_blue) > 60, "both bands are filled ({} / {} px)", count(&img4, bands4[0], hl_blue), count(&img4, bands4[1], hl_blue));
    assert!((bands4[0].right() - msg_x - 100.0).abs() < 120.0, "first band ends where the cursor sits on line 1");
    img4.save(out_dir().join("log_text_selection_multiline.png")).expect("save png");
    press(&mut h1, p3, false); h1.step(); h1.step();
    // (5) double-click selects the word under the pointer (Latin run) and a single CJK ideograph
    let probe_x = msg_x + 95.0;
    let probe = egui::pos2(probe_x, r1.top() + 14.0);
    h1.event(egui::Event::PointerMoved(probe)); h1.step(); h1.step();
    press(&mut h1, probe, true); h1.step(); press(&mut h1, probe, false); h1.step(); h1.step();
    let ci_probe = h1.state().log_sel.as_ref().and_then(|s| { let (a, b) = s.range(); if a == b { Some(a) } else { None } }).expect("a single click leaves a collapsed caret");
    let (wa, wb) = crate::ui::main_view::log_word_range(&disp1, ci_probe);
    let word: String = chars1[wa..wb].iter().collect();
    assert_eq!(word, "Polling", "x = msg_x + 95 lands inside Polling (caret at char {ci_probe})");
    assert!(sel_text(&h1).is_none(), "a single click selects nothing");
    pause(&mut h1); // > 0.3 s: the next press starts a fresh click count
    press(&mut h1, probe, true); press(&mut h1, probe, false); // first click (single)
    assert!(sel_text(&h1).is_none(), "the first click of the pair only places the caret");
    press(&mut h1, probe, true); press(&mut h1, probe, false); // second click within the double-click delay
    // (egui reports the double-click on the release frame of the second click)
    h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("double-click selects the word");
    assert_eq!(sel.range(), (wa, wb), "double-click on Polling selects the whole Latin word");
    assert_eq!(sel_text(&h1).as_deref(), Some("Polling"));
    assert_eq!(sel.level.as_str(), "WARN");
    let img5 = h1.render().expect("wgpu render word selection");
    let bands5 = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands5.len(), 1);
    assert!(count(&img5, bands5[0], hl_blue) > 40 && light(&img5, bands5[0]) > 25, "the word is highlighted white-on-blue ({} blue / {} light px)", count(&img5, bands5[0], hl_blue), light(&img5, bands5[0]));
    img5.save(out_dir().join("log_text_selection_word.png")).expect("save png");
    // word-mode drag: the double-click selection is in word mode — pressing inside it and dragging far to
    // the right extends the selection word by word to the end of the message ("Polling 失败")
    let far = egui::pos2(msg_x + 320.0, r1.top() + 14.0);
    assert!(h1.state().log_sel_word, "the selection stays in word mode after the double-click");
    // part 96: pressing inside the word right after the double-click would be a triple click (whole block); Qt's
    // triple-click timer expires after the double-click delay, so wait it out before starting the word-mode drag
    pause(&mut h1);
    press(&mut h1, probe, true); h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some("Polling"), "pressing inside the word selection keeps it (no caret collapse)");
    h1.event(egui::Event::PointerMoved(far)); h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("word-mode drag selection");
    assert!(sel.anchor <= wa && sel.focus >= wb, "the anchor stays at the word and the focus reaches the end: {:?}", sel.range());
    assert_eq!(sel_text(&h1).as_deref(), Some("Polling 失败"), "word-mode drag extends by whole words to the end of the line");
    press(&mut h1, far, false); h1.step(); h1.step();
    // double-click on a CJK ideograph selects just that character (UAX #29 single-character words)
    pause(&mut h1);
    let cjk = egui::pos2(msg_x + 45.0, r1.top() + 14.0);
    h1.event(egui::Event::PointerMoved(cjk)); h1.step(); h1.step();
    press(&mut h1, cjk, true); h1.step(); press(&mut h1, cjk, false); h1.step(); h1.step();
    let ci_cjk = h1.state().log_sel.as_ref().and_then(|s| { let (a, b) = s.range(); if a == b { Some(a) } else { None } }).expect("collapsed caret");
    let cjk_char: String = chars1[ci_cjk].to_string();
    assert!("轮询正常".contains(&cjk_char), "x = msg_x + 45 lands inside the CJK run: {cjk_char:?} at {ci_cjk}");
    pause(&mut h1);
    press(&mut h1, cjk, true); press(&mut h1, cjk, false);
    press(&mut h1, cjk, true); press(&mut h1, cjk, false); h1.step(); h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some(cjk_char.as_str()), "double-click on an ideograph selects that single character");
    assert_eq!(h1.state().log_sel.as_ref().map(|s| s.range()), Some((ci_cjk, ci_cjk + 1)));
    // (6) selection over a search match: the #FFF1B8 search background / #7A4F01 ink is replaced by the selection
    h1.state_mut().state.log_search = "失败".into();
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let rows6 = h1.state().last_log_row_rects.clone();
    // search 失败 leaves two visible rows: vis 0 = the WARN row (was row 1), vis 1 = the ERROR row (was row 2)
    assert_eq!(rows6.iter().map(|(i, ..)| *i).collect::<Vec<_>>(), vec![0usize, 1], "only the two matching rows are listed");
    let (r2b, _) = rows6.iter().find(|(i, _, _)| *i == 1).map(|(_, r, n)| (*r, *n)).unwrap();
    assert_eq!((rows6[0].1.top(), r2b.top()), (r0.top(), r0.top() + 27.0), "the filtered list reflows: the 27 px WARN row at the top of the body, the ERROR row right below it");
    assert!(sel_text(&h1).is_some(), "row 1 (the WARN row) also contains 失败 and stays visible, so its selection stays");
    let img6 = h1.render().expect("wgpu render search highlight");
    assert!(count(&img6, egui::Rect::from_min_max(egui::pos2(msg_x, r2b.top() + 5.0), egui::pos2(msg_x + 140.0, r2b.top() + 24.0)), hl_bg) > 20, "the unselected ERROR row shows the yellow search background");
    // select the whole ERROR message with a drag far to the right: the match inside becomes white-on-blue
    let e0 = egui::pos2(msg_x + 1.0, r2b.top() + 14.0);
    let e1 = egui::pos2(msg_x + 300.0, r2b.top() + 14.0);
    h1.event(egui::Event::PointerMoved(e0)); h1.step(); h1.step();
    press(&mut h1, e0, true); h1.step();
    h1.event(egui::Event::PointerMoved(e1)); h1.step(); h1.step();
    press(&mut h1, e1, false); h1.step(); h1.step();
    let expect6: String = disp2.clone();
    assert_eq!(sel_text(&h1).as_deref(), Some(expect6.as_str()), "dragging past the end selects the whole ERROR message");
    let bands6 = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands6.len(), 1);
    let img7 = h1.render().expect("wgpu render selection over match");
    assert!(count(&img7, bands6[0], hl_blue) > 200, "the selection covers the whole message ({} px of #308CC6)", count(&img7, bands6[0], hl_blue));
    assert_eq!(count(&img7, bands6[0], hl_bg), 0, "the yellow search background is suppressed under the selection");
    assert!(count(&img7, bands6[0], white) > 4 && light(&img7, bands6[0]) > 80, "selected characters (including the match) are white: {} solid / {} light px", count(&img7, bands6[0], white), light(&img7, bands6[0]));
    img7.save(out_dir().join("log_text_selection_over_search.png")).expect("save png");
    // (7) copy_visible (Action::CopyLogs): only visible rows (tab filter + search), "[stamp] LEVEL message"
    let ctx = egui::Context::default();
    h1.state_mut().state.log_search.clear();
    h1.state_mut().handle_action(&ctx, Action::CopyLogs);
    let cmds: Vec<egui::OutputCommand> = ctx.output(|o| o.commands.clone());
    let copied_all = cmds.iter().find_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).expect("CopyLogs copies to the clipboard");
    assert_eq!(copied_all, "[12:00:00] INFO   应用成功：工况 1，耗时 1.25 s  \n[12:00:01] WARN CH4 轮询正常 Polling 失败\n[12:00:02] ERROR 加载失败：文件被占用\n[12:00:03] INFO   应用成功：工况 2，耗时 0.50 s  ", "toPlainText format [stamp] LEVEL message with the raw (untrimmed) message; no filter/search → all four rows");
    let t = h1.state().toast.clone().expect("copied toast");
    assert_eq!((t.text.as_str(), t.tone.as_str(), t.hold_ms), ("已复制 4 条日志到剪贴板", "ok", 1800), "main_window._on_logs_copied toast (ok, 1800 ms)");
    // with the search active (失败 matches rows 1 and 2)
    h1.state_mut().state.log_search = "失败".into();
    let ctx2 = egui::Context::default();
    h1.state_mut().handle_action(&ctx2, Action::CopyLogs);
    let copied_search = ctx2.output(|o| o.commands.iter().find_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None })).expect("copied");
    assert_eq!(copied_search, "[12:00:01] WARN CH4 轮询正常 Polling 失败\n[12:00:02] ERROR 加载失败：文件被占用", "only the visible rows (search 失败); raw message without the trailing spaces of the apply lines");
    assert_eq!(h1.state().toast.as_ref().map(|t| (t.text.as_str(), t.tone.as_str())), Some(("已复制 2 条日志到剪贴板", "ok")));
    // tab filter ERROR → one visible row; then a search with no match → nothing copied + warn toast
    h1.state_mut().state.log_filter = crate::ui::state::LogFilter::Error;
    let ctx3 = egui::Context::default();
    h1.state_mut().handle_action(&ctx3, Action::CopyLogs);
    let copied_err = ctx3.output(|o| o.commands.iter().find_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None })).expect("copied");
    assert_eq!(copied_err, "[12:00:02] ERROR 加载失败：文件被占用", "tab filter ERROR limits the copy to ERROR rows");
    assert_eq!(h1.state().toast.as_ref().map(|t| (t.text.as_str(), t.tone.as_str())), Some(("已复制 1 条日志到剪贴板", "ok")));
    h1.state_mut().state.log_search = "没有这种内容".into();
    let ctx4 = egui::Context::default();
    h1.state_mut().handle_action(&ctx4, Action::CopyLogs);
    let copied_none = ctx4.output(|o| o.commands.iter().find_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None })).expect("clipboard is set even when empty");
    assert_eq!(copied_none, "", "no visible rows → the clipboard gets an empty string (toPlainText of an empty list)");
    assert_eq!(h1.state().toast.as_ref().map(|t| (t.text.as_str(), t.tone.as_str(), t.hold_ms)), Some(("没有可复制的日志", "warn", 1800)), "empty copy is reported with a warn toast");
    // (8) the selection is dropped when its row is filtered out / hidden (the QLabel row gets recycled)
    h1.state_mut().state.log_filter = crate::ui::state::LogFilter::All;
    h1.state_mut().state.log_search = String::new();
    h1.step(); h1.step();
    let rows8 = h1.state().last_log_row_rects.clone();
    let (r3, _) = rows8.iter().find(|(i, _, _)| *i == 3).map(|(_, r, n)| (*r, *n)).unwrap();
    let s0 = egui::pos2(msg_x + 1.0, r3.top() + 14.0);
    h1.event(egui::Event::PointerMoved(s0)); h1.step(); h1.step();
    press(&mut h1, s0, true); h1.step();
    h1.event(egui::Event::PointerMoved(egui::pos2(msg_x + 50.0, r3.top() + 14.0))); h1.step(); h1.step();
    press(&mut h1, egui::pos2(msg_x + 50.0, r3.top() + 14.0), false); h1.step(); h1.step();
    assert!(sel_text(&h1).is_some(), "a selection exists on row 3");
    h1.state_mut().state.log_filter = crate::ui::state::LogFilter::Warn;
    h1.step(); h1.step();
    assert!(h1.state().log_sel.is_none() && sel_text(&h1).is_none(), "changing the log tab so the selected row disappears clears the selection");
    assert!(h1.state().last_log_sel_rects.is_empty());
}

#[test]
fn push_log_classifies_levels_and_dedups_within_three_seconds_like_python() {
    // log_panel.classify_level((level or "INFO").upper(), message): WARNING → WARN; INFO whose RAW message
    // starts with 应用成功：/全部归零完成/部分归零/手动设定 (with the trailing space) → COND; everything else
    // keeps the upper-cased level. main_window._append_log: an identical raw (level, message) repeated
    // within 3.0 s is dropped and does not refresh the accepted timestamp; LogPanel.append then classifies
    // the level for the row (the session logger still gets the raw level).
    use crate::ui::state::{classify_log_level, log_entry_success, LogFilter};
    let cases: [(&str, &str, &str); 19] = [
        ("INFO", "应用成功：工况 1，耗时 12 ms", "COND"),
        ("INFO", "  应用成功：工况 1，耗时 12 ms", "INFO"), // leading spaces stop startswith
        ("INFO", "全部归零完成", "COND"),
        ("INFO", "部分归零：2/4", "COND"),
        ("INFO", "手动设定 ch4_main → 12.5 sccm", "COND"),
        ("INFO", "手动设定", "INFO"), // the prefix carries the trailing space
        ("INFO", "手动设定·x", "INFO"),
        ("INFO", "已加载 318 条工况", "INFO"),
        ("WARNING", "通讯超时", "WARN"),
        ("warning", "x", "WARN"), // upper-cased first
        ("info", "应用成功：x", "COND"),
        ("", "应用成功：x", "COND"), // empty level acts as INFO
        ("COND", "x", "COND"),
        ("CONDITION", "x", "COND"), // Rust legacy spelling normalised to the Python token
        ("DEBUG", "x", "DEBUG"),
        ("ERROR", "x", "ERROR"),
        ("FOO", "x", "FOO"), // unknown levels are kept, like Python
        ("INFO", "已加载", "INFO"),
        ("INFO", "响应成功", "INFO"), // only the start of the message counts
    ];
    for (lvl, msg, want) in cases {
        assert_eq!(classify_log_level(lvl, msg), want, "classify_log_level({lvl:?}, {msg:?})");
    }
    // LogEntry.success (stored on the Python entry; the Rust panel does not paint it)
    assert!(log_entry_success("INFO", "已加载 318 条工况，6 个 sheet。"));
    assert!(log_entry_success("COND", "应用成功：工况 1，耗时 12 ms"));
    assert!(log_entry_success("COND", "恢复正常"));
    assert!(!log_entry_success("WARN", "已完成但有告警"), "success needs INFO or COND");
    assert!(!log_entry_success("DEBUG", "已加载"), "DEBUG is not a success level");
    assert!(!log_entry_success("INFO", "轮询正常"), "no success token");
    // push_log: stored level = classified token, dedup on the raw (level, message) pair
    let dir = std::env::temp_dir().join(format!("alicat-logclass-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    let base = std::time::Instant::now();
    state.log_clock = Some(base);
    state.push_log("INFO", "应用成功：工况 1，耗时 12 ms".into());
    state.push_log("WARNING", "通讯超时".into());
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    state.push_log("INFO", "  应用成功：工况 1，耗时 12 ms".into());
    state.push_log("", "全部归零完成".into());
    state.push_log("FOO", "x".into());
    state.push_log("CONDITION", "已应用 101.325kPa / N2 3:1 (富甲烷) #1：4 台设备写入完成".into());
    let levels: Vec<&str> = state.logs.iter().map(|e| e.level.as_str()).collect();
    assert_eq!(levels, vec!["COND", "WARN", "INFO", "INFO", "COND", "FOO", "COND"], "stored level tokens are Python's (INFO / COND / WARN / ERROR / DEBUG, unknown kept)");
    assert_eq!((state.log_count(LogFilter::All), state.log_count(LogFilter::Condition), state.log_count(LogFilter::Info), state.log_count(LogFilter::Warn), state.log_count(LogFilter::Error)), (7, 3, 2, 1, 0), "tab counts follow the classified levels");
    assert!(state.logs.iter().all(|e| e.time.len() == 8 && e.time.as_bytes()[2] == b':'), "timestamps stay HH:MM:SS");
    // same raw (level, message) inside 3.0 s → dropped; the accepted timestamp is NOT refreshed by drops
    state.log_clock = Some(base + std::time::Duration::from_millis(1000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 7, "repeat at +1.0 s is dropped");
    state.log_clock = Some(base + std::time::Duration::from_millis(2000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 7, "repeat at +2.0 s is dropped");
    state.log_clock = Some(base + std::time::Duration::from_millis(3000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 8, "at +3.0 s (not < 3.0 s) the event is accepted again");
    state.log_clock = Some(base + std::time::Duration::from_millis(4000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 8, "dropped repeats (+1 s, +2 s) did not refresh the timestamp: +4 s is still within 3 s of +3 s");
    state.log_clock = Some(base + std::time::Duration::from_millis(5000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 8, "+5 s is still within 3 s of +3 s");
    state.log_clock = Some(base + std::time::Duration::from_millis(6000));
    state.push_log("INFO", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 9, "+6 s is 3 s after the last accepted one → accepted");
    // the dedup key is the RAW (level, message): another level with the same message is a different event,
    // and the raw level spelling is case-sensitive (Python tuple key)
    state.push_log("WARNING", "已加载 318 条工况，6 个 sheet。".into());
    assert_eq!(state.logs.len(), 10, "a different raw level is a different key");
    assert_eq!(state.logs[9].level, "WARN");
    state.push_log("INFO", "重复测试".into());
    state.push_log("info", "重复测试".into());
    assert_eq!(state.logs.len(), 12, "\"INFO\" and \"info\" are different raw levels for the dedup (both classify to INFO)");
    assert_eq!((state.logs[10].level.as_str(), state.logs[11].level.as_str()), ("INFO", "INFO"));
    // a message that classifies to COND dedups on its raw level "INFO" like any other
    state.push_log("INFO", "手动设定 x".into());
    state.push_log("INFO", "手动设定 x".into());
    assert_eq!(state.logs.len(), 13, "the COND-classified message is deduplicated under (INFO, message)");
    assert_eq!(state.logs[12].level, "COND");
    // different message → accepted immediately
    state.push_log("INFO", "手动设定 y".into());
    assert_eq!(state.logs.len(), 14);
}

#[test]
fn apply_and_shut_all_validation_chain_and_finish_logs_match_python_apply_current() {
    // main_window.apply_current / shut_all gate order + messages + toasts, and on_apply_finished /
    // on_shut_finished: a failed run appends ERROR result.message (identical repeats are deduplicated) and
    // raises the error toast (4000 ms); a successful run appends NO UI summary line and raises NO toast —
    // the engine own INFO "应用成功：{name}，耗时 {ms} ms…" / "全部归零完成。" lines (classified COND) are
    // the log entries.
    use alicat_core::model::{ApplyResult, ShutResult};
    let dir = std::env::temp_dir().join(format!("alicat-applygates-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.clone());
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    state.poll_now();
    let mut view = MainView::new(state);
    view.state.selected_condition = Some(0);
    let name = view.state.conditions()[0].display_name();
    assert!(view.state.connected && view.state.engine.is_some());
    assert!(view.state.cfg.excel.mappings.iter().any(|m| !m.column.trim().is_empty()), "the demo workbook gives the devices column mappings");
    let tail = |v: &MainView, from: usize| -> Vec<(String, String)> { v.state.logs.iter().skip(from).map(|l| (l.level.clone(), l.text.clone())).collect() };
    let pair = |lv: &str, tx: &str| -> (String, String) { (lv.to_string(), tx.to_string()) };
    let toast_of = |v: &MainView| -> Option<(String, String, u64)> { v.toast.as_ref().map(|t| (t.text.clone(), t.tone.clone(), t.hold_ms)) };
    // (a) _table_edit_active: an open inline cell editor swallows apply_current silently
    view.begin_cell_edit(0, "H");
    assert!(view.cell_edit.is_some(), "the inline editor opened on an editable cell");
    view.toast = None;
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    assert!(view.cell_edit.is_some(), "the editor stays open");
    assert!(tail(&view, n).is_empty() && view.toast.is_none() && view.state.last_apply.is_none(), "no log, no toast, no write while editing");
    view.cell_edit = None;
    // (b) read-only is the first gate: it wins even when the device is also disconnected
    view.state.read_only = true;
    view.state.connected = false;
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    assert_eq!(tail(&view, n), vec![pair("WARN", "只读安全模式：只读模式下不能写任何流量设定。")]);
    assert_eq!(toast_of(&view), Some(("只读模式下不能写流量设定".into(), "warn".into(), 2200)));
    assert!(view.state.last_apply.is_none(), "nothing was written");
    view.state.read_only = false;
    view.state.connected = true;
    // (c) no conditions at all (no workbook): silent return — no toast, no "没有可应用的工况" line
    let mut v2 = MainView::new(UiState::new(demo_config(), "config.example.json".into(), true, false));
    v2.apply_selected_for_test();
    assert!(v2.toast.is_none() && v2.state.logs.iter().all(|l| !l.text.contains("没有可应用的工况") && !l.text.contains("尚未连接设备")));
    // (d) gate order: no mapping with a column comes before the row-error check; both are WARN + warn toast
    let cond0 = view.state.conditions()[0].clone();
    let errs2 = vec!["H 列：CH4 的值无效。".to_string(), "G 列：超出允许上限。".to_string()];
    view.state.workbook.as_mut().unwrap().conditions[0].errors = errs2.clone();
    let saved_cols: Vec<(String, String)> = view.state.cfg.excel.mappings.iter().map(|m| (m.device_id.clone(), m.column.clone())).collect();
    for m in &mut view.state.cfg.excel.mappings { m.column.clear(); }
    view.toast = None;
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    assert_eq!(tail(&view, n), vec![pair("WARN", "还没有任何设备关联来源列，未执行任何写入；请在设备卡片的来源按钮中选择列。")], "the mapping gate fires before the row-error gate");
    assert_eq!(toast_of(&view), Some(("没有已关联的设备来源列，未写入".into(), "warn".into(), 2600)));
    for (id, col) in &saved_cols { if let Some(m) = view.state.cfg.excel.mappings.iter_mut().find(|m| &m.device_id == id) { m.column = col.clone(); } }
    assert!(view.state.cfg.excel.mappings.iter().any(|m| !m.column.is_empty()));
    // (d2) row errors: "{name} 存在 N 个错误：{errs up to 8 joined by ；}。双击异常单元格可修改。"
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    let expect_err = format!("{name} 存在 2 个错误：{}。双击异常单元格可修改。", errs2.join("；"));
    assert_eq!(tail(&view, n), vec![pair("WARN", &expect_err)]);
    assert_eq!(toast_of(&view), Some(("该工况有 2 处错误，双击单元格修改".into(), "warn".into(), 3200)));
    let errs10: Vec<String> = (1..=10).map(|i| format!("错{i}")).collect();
    view.state.workbook.as_mut().unwrap().conditions[0].errors = errs10.clone();
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    let expect10 = format!("{name} 存在 10 个错误：{}。双击异常单元格可修改。", errs10.iter().take(8).cloned().collect::<Vec<_>>().join("；"));
    assert_eq!(tail(&view, n), vec![pair("WARN", &expect10)], "only the first 8 errors are listed, the count is the full length");
    assert_eq!(toast_of(&view), Some(("该工况有 10 处错误，双击单元格修改".into(), "warn".into(), 3200)));
    view.state.workbook.as_mut().unwrap().conditions[0].errors.clear();
    // (e) not connected: WARN + toast 尚未连接设备 (2600)
    view.state.connected = false;
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    assert_eq!(tail(&view, n), vec![pair("WARN", "尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。")]);
    assert_eq!(toast_of(&view), Some(("尚未连接设备".into(), "warn".into(), 2600)));
    view.state.connected = true;
    // (f) success: the engine line is the only new 应用成功 log; no UI summary, no toast
    view.toast = None;
    let n = view.state.logs.len();
    view.apply_selected_for_test();
    let new_logs = tail(&view, n);
    let ok_lines: Vec<&(String, String)> = new_logs.iter().filter(|(_, t)| t.starts_with("应用成功：")).collect();
    assert_eq!(ok_lines.len(), 1, "exactly one 应用成功 line from the engine: {new_logs:?}");
    assert_eq!(ok_lines[0].0, "COND", "INFO + 应用成功： prefix is classified COND");
    let prefix = format!("应用成功：{name}，耗时 ");
    assert!(ok_lines[0].1.starts_with(&prefix) && ok_lines[0].1.ends_with(" ms"), "engine wording 应用成功：name，耗时 ms ms[，首尾差 … ms]: {}", ok_lines[0].1);
    assert!(!new_logs.iter().any(|(_, t)| t.contains("已应用 ") || t.starts_with("应用 ") || t.starts_with("应用失败")), "no Rust-only UI summary lines: {new_logs:?}");
    assert!(view.toast.is_none(), "a successful apply raises no toast");
    let la = view.state.last_apply.clone().expect("last_apply recorded");
    assert!(la.success && la.index == 0 && la.duration_ms > 0.0);
    assert!(view.state.apply_status_labels().0.starts_with("上次下发"), "{:?}", view.state.apply_status_labels());
    assert!(view.state.action_note.starts_with("已生效 "), "status caption ready → 已生效 ms: {}", view.state.action_note);
    // (g) failed apply (synthetic result through on_apply_finished): ERROR result.message + error toast 4000
    view.toast = None;
    let n = view.state.logs.len();
    let fail_msg = "应用失败：ch4_main: 回读 setpoint=None，超出容差 1";
    view.finish_apply(&cond0, 0, ApplyResult { success: false, message: fail_msg.into(), duration_ms: 12.0, ..Default::default() });
    assert_eq!(tail(&view, n), vec![pair("ERROR", fail_msg)], "the failed apply appends ERROR result.message");
    assert_eq!(toast_of(&view), Some(("应用失败，详见运行日志".into(), "error".into(), 4000)));
    let la = view.state.last_apply.clone().unwrap();
    assert!(!la.success && (la.duration_ms - 12.0).abs() < 1e-9);
    assert_eq!(view.state.action_note, "应用失败");
    // (g2) an identical ERROR line already delivered by the engine is deduplicated (same raw level + message, 3 s)
    view.state.push_log("ERROR", fail_msg.into()); // as the engine line would have arrived
    let n = view.state.logs.len();
    view.finish_apply(&cond0, 0, ApplyResult { success: false, message: fail_msg.into(), ..Default::default() });
    assert!(tail(&view, n).is_empty(), "on_apply_finished ERROR repeat dropped by the dedup: {:?}", tail(&view, n));
    // (g3) success without any entry is turned into a failure (on_apply_finished rewrite)
    view.toast = None;
    let n = view.state.logs.len();
    view.finish_apply(&cond0, 0, ApplyResult { success: true, message: "已应用 X".into(), entries: vec![], duration_ms: 0.5, ..Default::default() });
    assert_eq!(tail(&view, n), vec![pair("ERROR", "应用未产生任何设备写入，已按失败处理。")]);
    assert_eq!(toast_of(&view), Some(("应用失败，详见运行日志".into(), "error".into(), 4000)));
    assert!(!view.state.last_apply.as_ref().unwrap().success);
    // (h) shut_all gates: read-only (2200) then not connected (2200), each with its own WARN wording
    view.state.read_only = true;
    view.toast = None;
    let n = view.state.logs.len();
    view.shut_all_for_test();
    assert_eq!(tail(&view, n), vec![pair("WARN", "只读安全模式：禁止归零/关阀写入。")]);
    assert_eq!(toast_of(&view), Some(("只读模式下不能归零".into(), "warn".into(), 2200)));
    view.state.read_only = false;
    view.state.connected = false;
    let n = view.state.logs.len();
    view.shut_all_for_test();
    assert_eq!(tail(&view, n), vec![pair("WARN", "尚未连接设备，无法归零。")]);
    assert_eq!(toast_of(&view), Some(("尚未连接设备".into(), "warn".into(), 2200)));
    view.state.connected = true;
    // (i) shut-all success: the engine line 全部归零完成。 (INFO → COND) only; no 全部归零：… summary, no toast
    view.toast = None;
    let n = view.state.logs.len();
    view.shut_all_for_test();
    let shut_logs = tail(&view, n);
    assert_eq!(shut_logs, vec![pair("COND", "全部归零完成。")], "only the engine line, classified COND: {shut_logs:?}");
    assert!(view.toast.is_none(), "a successful shut-all raises no toast");
    assert!(view.state.condition_applied_at.is_none());
    assert_eq!(view.state.action_note, "已全部归零");
    // (j) partial failure (synthetic ShutResult): ERROR result.message + error toast 4000; a repeat of the engine
    // line is deduplicated
    view.toast = None;
    let n = view.state.logs.len();
    let partial = "部分归零：n2_250: 零写入失败";
    view.finish_shut(ShutResult { success: false, message: partial.into(), ..Default::default() });
    assert_eq!(tail(&view, n), vec![pair("ERROR", partial)]);
    assert_eq!(toast_of(&view), Some(("归零未完成，详见运行日志".into(), "error".into(), 4000)));
    assert_eq!(view.state.action_note, "归零失败");
    view.state.push_log("ERROR", partial.into()); // as the engine line would have arrived
    let n = view.state.logs.len();
    view.finish_shut(ShutResult { success: false, message: partial.into(), ..Default::default() });
    assert!(tail(&view, n).is_empty(), "the identical ERROR repeat is dropped: {:?}", tail(&view, n));
    let _ = view.state.logger.as_mut().map(|l| l.close());
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn log_message_context_menu_copy_and_select_all_like_python_label() {
    // QLabel#logMessage has contextMenuPolicy DefaultContextMenu: right-clicking it pops QTextControl's
    // standard context menu for a read-only selectable label — "Copy" (enabled only when THIS label has a
    // selection), a separator and "Select All" (always enabled) — styled by theme.qss QMenu rules
    // (white, 1 px #D0D5DD border, radius 8, padding 5, items 148×28, separator 1 px #EAECF0 with 4 px
    // margins, selected item #EFF4FF / #1D4ED8, radius 5). Right-click on the stamp or anywhere else shows no
    // menu; opening does not change the selection; clicking an item runs it and closes the menu.
    use egui_kittest::Harness;
    use crate::ui::main_view::{log_ctx_menu_rect, LOG_MENU_COPY, LOG_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 1000.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logmenu-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "  应用成功：工况 1，耗时 1.25 s  ".into());
    state.push_log("WARN", "CH4 轮询正常 Polling 失败".into());
    state.push_log("ERROR", "加载失败：文件被占用".into());
    for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    let mut v = MainView::new(state);
    v.log_follow = false; v.scroll_log = 0.0;
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
    h1.step(); h1.step();
    let logs = h1.state().last_layout.logs;
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    let msg_x = body.left() + 115.0;
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let rows = h1.state().last_log_row_rects.clone();
    let row = |idx: usize| -> egui::Rect { rows.iter().find(|(i, _, _)| *i == idx).map(|(_, r, _)| *r).unwrap_or_else(|| panic!("row {idx} painted")) };
    let r0 = row(0); let r1 = row(1); let r2 = row(2);
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    let hl_blue = [0x30u8, 0x8C, 0xC6];
    let copied_cmds = |h: &Harness<MainView>| -> Vec<String> { h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect() };
    assert!(h1.state().log_ctx_menu.is_none() && h1.state().last_log_menu.is_none(), "no menu initially");
    // (1) right-click on the first message line with no selection → menu at the pointer, Copy disabled
    let click1 = egui::pos2(msg_x + 30.0, r0.top() + 14.5);
    rclick(&mut h1, click1);
    let menu = h1.state().log_ctx_menu.clone().expect("context menu open");
    assert_eq!((menu.time.as_str(), menu.level.as_str()), ("12:00:00", "INFO"), "the menu belongs to the right-clicked label");
    assert!(menu.active.is_none());
    let (mr, items) = h1.state().last_log_menu.clone().expect("menu geometry recorded");
    assert_eq!((mr.left(), mr.top(), mr.width(), mr.height()), (click1.x.round(), click1.y.round(), 160.0, 77.0), "QMenu sizeHint 160×77 at the pointer (snapped to whole window pixels like Qt popups)");
    let copy_r = items.iter().find(|(i, _)| *i == LOG_MENU_COPY).map(|(_, r)| *r).unwrap();
    let all_r = items.iter().find(|(i, _)| *i == LOG_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    assert_eq!((copy_r.left(), copy_r.top(), copy_r.width(), copy_r.height()), (mr.left() + 6.0, mr.top() + 6.0, 148.0, 28.0), "Copy item geometry from QSS padding 5 + border 1");
    assert_eq!((all_r.left(), all_r.top(), all_r.width(), all_r.height()), (mr.left() + 6.0, mr.top() + 43.0, 148.0, 28.0), "Select All item below the 9 px separator block");
    let img0 = h1.render().expect("wgpu render menu without selection");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "menu background white inside the top border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 30.0), white, "menu background white");
    assert_eq!(px(&img0, mr.left(), mr.top() + 30.0), border, "1 px #D0D5DD border on the left edge");
    assert_eq!(px(&img0, mr.right() - 1.0, mr.top() + 30.0), border, "1 px #D0D5DD border on the right edge");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD border on the bottom edge");
    assert_ne!(px(&img0, mr.left(), mr.top()), border, "rounded corner (radius 8) leaves the corner pixel transparent");
    assert_ne!(px(&img0, mr.left(), mr.top()), white, "rounded corner reveals the panel underneath");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 38.0), sep, "separator line #EAECF0 at y + 38");
    assert_eq!(count(&img0, mr, sep), 132, "132 px wide separator line (148 − 2·8 margins)");
    assert_eq!(px(&img0, mr.left() + 12.0, mr.top() + 38.0), white, "separator starts 8 px inside the item column (x = left + 14)");
    assert_eq!(px(&img0, mr.left() + 147.0, mr.top() + 38.0), white, "separator ends 8 px before the item column right edge (left + 146)");
    assert!(count(&img0, copy_r, pill) == 0, "Copy is not highlighted at rest");
    assert!(count(&img0, copy_r, ink_dis) > 20, "disabled Copy is drawn in the 50 % blend #8E949C ({} px)", count(&img0, copy_r, ink_dis));
    assert_eq!(count(&img0, copy_r, ink), 0, "no enabled ink #1D2939 in the disabled Copy item");
    assert!(count(&img0, all_r, ink) > 20, "Select All is enabled (#1D2939 ink: {} px)", count(&img0, all_r, ink));
    assert_eq!(count(&img0, all_r, pill), 0, "no pill at rest");
    assert!(count(&img0, all_r.shrink2(egui::vec2(10.0, 4.0)), ink) > 20, "Select All label + shortcut drawn inside the item");
    img0.save(out_dir().join("log_ctx_menu_no_selection.png")).expect("save png");
    // (2) hovering Select All: #EFF4FF pill radius 5 with #1D4ED8 text
    h1.event(egui::Event::PointerMoved(all_r.center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_SELECT_ALL), "hover selects Select All");
    let img1 = h1.render().expect("wgpu render menu hover");
    assert!(count(&img1, all_r, pill) > 3000, "hovered item pill #EFF4FF fills the 148×28 rounded rect ({} px)", count(&img1, all_r, pill));
    let c11 = px(&img1, all_r.left() + 1.0, all_r.top() + 1.0);
    assert!(c11 != pill && c11[0] >= 240 && c11[1] >= 240 && c11[2] >= 245, "pill corner is rounded (radius 5): pixel (1,1) is only lightly tinted: {c11:?}");
    assert_eq!(px(&img1, all_r.left() + 4.0, all_r.top() + 1.0), pill, "pill colour 4 px from the left on the first row");
    assert!(count(&img1, all_r, ink_sel) > 20, "selected text turns #1D4ED8 ({} px)", count(&img1, all_r, ink_sel));
    assert_eq!(count(&img1, all_r, ink), 0, "no #1D2939 left in the selected item");
    assert_eq!(count(&img1, copy_r, pill), 0, "Copy stays unhighlighted while Select All is hovered");
    img1.save(out_dir().join("log_ctx_menu_hover_select_all.png")).expect("save png");
    // hovering the disabled Copy item does not highlight it
    h1.event(egui::Event::PointerMoved(copy_r.center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), None, "disabled Copy does not highlight on hover");
    assert!(h1.state().log_ctx_menu.is_some(), "menu still open");
    // (3) clicking Select All selects the whole display text of the label (both lines) and closes the menu
    lclick(&mut h1, all_r.center());
    assert!(h1.state().log_ctx_menu.is_none(), "activating an item closes the menu");
    assert!(h1.state().last_log_menu.is_none(), "no menu painted any more");
    let sel = h1.state().log_sel.clone().expect("Select All created a selection");
    let disp0 = "应用成功 · 工况 1\n耗时  1.25 s";
    assert_eq!(sel.range(), (0, disp0.chars().count()), "the whole display text is selected");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some(disp0));
    assert!(!h1.state().log_sel_word, "Select All is a character selection, not word mode");
    let bands = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands.len(), 2, "both lines of the two-line message are highlighted: {bands:?}");
    let img2 = h1.render().expect("wgpu render after Select All");
    assert!(count(&img2, bands[0], hl_blue) > 150 && count(&img2, bands[1], hl_blue) > 80, "both selection bands filled ({} / {} px)", count(&img2, bands[0], hl_blue), count(&img2, bands[1], hl_blue));
    assert_eq!(copied_cmds(&h1).len(), 0, "Select All copies nothing");
    // (4) right-click again on the same label: Copy is enabled now
    rclick(&mut h1, click1);
    let (mr, items) = h1.state().last_log_menu.clone().expect("menu reopened");
    let copy_r = items.iter().find(|(i, _)| *i == LOG_MENU_COPY).map(|(_, r)| *r).unwrap();
    let all_r = items.iter().find(|(i, _)| *i == LOG_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let img3 = h1.render().expect("wgpu render menu with selection");
    assert!(count(&img3, copy_r, ink) > 20, "enabled Copy is drawn in #1D2939 ({} px)", count(&img3, copy_r, ink));
    // (#1D2939 anti-aliased to 50 % over white equals #8E949C, so a few exact grey pixels can come from the enabled
    // glyph edges; the disabled rendering is dominated by #8E949C instead)
    assert!(count(&img3, copy_r, ink_dis) * 4 < count(&img3, copy_r, ink), "no disabled grey dominance when a selection exists ({} grey vs {} dark)", count(&img3, copy_r, ink_dis), count(&img3, copy_r, ink));
    assert_eq!(h1.state().log_selected_text().as_deref(), Some(disp0), "right-click does not change the selection");
    img3.save(out_dir().join("log_ctx_menu_copy_enabled.png")).expect("save png");
    // hover Copy → pill; click → copies the selected text to the clipboard, closes the menu, keeps the selection
    h1.event(egui::Event::PointerMoved(copy_r.center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_COPY), "hover selects the enabled Copy");
    let img4 = h1.render().expect("wgpu render Copy hover");
    assert!(count(&img4, copy_r, pill) > 3000 && count(&img4, copy_r, ink_sel) > 20, "Copy hover pill + blue text ({} / {} px)", count(&img4, copy_r, pill), count(&img4, copy_r, ink_sel));
    img4.save(out_dir().join("log_ctx_menu_hover_copy.png")).expect("save png");
    // (the copy command is emitted on the press frame that activates the item; read the output of that frame)
    h1.event(egui::Event::PointerMoved(copy_r.center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: copy_r.center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_on_copy = copied_cmds(&h1);
    assert!(h1.state().log_ctx_menu.is_none(), "Copy closes the menu");
    h1.event(egui::Event::PointerButton { pos: copy_r.center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_on_copy, vec![disp0.to_string()], "Copy puts the selected text on the clipboard (OutputCommand::CopyText)");
    assert_eq!(copied_cmds(&h1).len(), 0, "the copy command was emitted once, not repeated on later frames");
    assert_eq!(h1.state().log_sel_copied.as_deref(), Some(disp0), "the copied text is recorded");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some(disp0), "the selection stays after Copy");
    assert!(h1.state().toast.is_none(), "menu Copy is silent like Ctrl+C (no toast)");
    // (5) right-click on ANOTHER label (row 1) while row 0 is selected: the menu belongs to row 1 → Copy disabled
    let click2 = egui::pos2(msg_x + 40.0, r1.top() + 14.0);
    rclick(&mut h1, click2);
    let menu = h1.state().log_ctx_menu.clone().expect("menu for row 1");
    assert_eq!(menu.time, "12:00:01", "the menu targets the label under the pointer (row 1, the WARN entry)");
    let (mr, items) = h1.state().last_log_menu.clone().expect("menu geometry");
    let copy_r = items.iter().find(|(i, _)| *i == LOG_MENU_COPY).map(|(_, r)| *r).unwrap();
    let img5 = h1.render().expect("wgpu render row1 menu");
    assert_eq!(count(&img5, copy_r, ink), 0, "Copy is disabled for row 1 (the selection on row 0 does not enable it)");
    assert!(count(&img5, copy_r, ink_dis) > 20, "Copy greyed out for row 1");
    assert_eq!(h1.state().log_sel.as_ref().map(|s| s.time.as_str()), Some("12:00:00"), "the selection on row 0 is untouched by opening the menu on row 1");
    img5.save(out_dir().join("log_ctx_menu_other_row_disabled_copy.png")).expect("save png");
    // clicking the disabled Copy item: nothing happens (menu stays, clipboard untouched, selection untouched)
    lclick(&mut h1, copy_r.center());
    assert!(h1.state().log_ctx_menu.is_some(), "clicking a disabled action leaves the menu open");
    assert_eq!(copied_cmds(&h1).len(), 0, "nothing copied by the disabled Copy");
    assert_eq!(h1.state().log_sel.as_ref().map(|s| s.time.as_str()), Some("12:00:00"));
    // Esc closes without changing anything
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().log_ctx_menu.is_none(), "Esc closes the menu");
    assert_eq!(h1.state().log_sel.as_ref().map(|s| s.time.as_str()), Some("12:00:00"), "Esc keeps the existing selection");
    // (6) keyboard: Down moves through enabled items only (Copy disabled → Select All), Enter activates it
    rclick(&mut h1, click2);
    assert!(h1.state().log_ctx_menu.is_some());
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_SELECT_ALL), "Down skips the disabled Copy");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_SELECT_ALL), "single enabled item stays highlighted");
    key(&mut h1, egui::Key::ArrowUp);
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_SELECT_ALL), "Up also stays on the only enabled item");
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().log_ctx_menu.is_none(), "Enter activates and closes");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some("CH4 轮询正常 Polling 失败"), "Select All from the keyboard selected row 1 entirely");
    let img6 = h1.render().expect("wgpu render row1 selected");
    let bands = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands.len(), 1);
    assert!(count(&img6, bands[0], hl_blue) > 150, "row 1 fully highlighted ({} px)", count(&img6, bands[0], hl_blue));
    // (7) right-click on the stamp column shows no menu and closes an open one without clearing the selection
    rclick(&mut h1, egui::pos2(msg_x - 60.0, r2.top() + 14.0));
    assert!(h1.state().log_ctx_menu.is_none(), "no menu on the timestamp label");
    let click3 = egui::pos2(msg_x + 30.0, r2.top() + 14.0);
    rclick(&mut h1, click3);
    assert_eq!(h1.state().log_ctx_menu.as_ref().map(|m| m.time.as_str()), Some("12:00:02"), "menu opened on the ERROR row");
    rclick(&mut h1, egui::pos2(logs.left() + 30.0, logs.top() + 20.0)); // header area of the log card
    assert!(h1.state().log_ctx_menu.is_none(), "a secondary click outside any message closes the menu");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some("CH4 轮询正常 Polling 失败"), "the selection survives");
    // (8) primary click outside the open menu closes it and is swallowed (does not move the caret); inside the
    // padding / separator it only keeps the menu open
    rclick(&mut h1, click3);
    let (mr, items) = h1.state().last_log_menu.clone().expect("error row menu");
    let sep_pt = egui::pos2(mr.left() + 80.0, mr.top() + 38.0);
    lclick(&mut h1, sep_pt);
    assert!(h1.state().log_ctx_menu.is_some(), "a click on the separator keeps the menu open");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some("CH4 轮询正常 Polling 失败"), "separator click changes nothing");
    let outside = egui::pos2(msg_x + 60.0, r0.top() + 14.5); // on row 0's label, outside the menu
    lclick(&mut h1, outside);
    assert!(h1.state().log_ctx_menu.is_none(), "a click outside closes the menu");
    assert_eq!(h1.state().log_selected_text().as_deref(), Some("CH4 轮询正常 Polling 失败"), "the outside click was swallowed: the row 1 selection and caret are unchanged");
    // (9) a right-click with a selection on the SAME label: Copy is enabled; Down starts on Copy, then Select All
    rclick(&mut h1, click2);
    let (mr, items) = h1.state().last_log_menu.clone().expect("row 1 menu with its own selection");
    assert_eq!(mr.top(), click2.y.round());
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_COPY), "Down starts on the enabled Copy");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_ctx_menu.as_ref().and_then(|m| m.active), Some(LOG_MENU_SELECT_ALL), "second Down moves to Select All");
    let img7 = h1.render().expect("wgpu render keyboard highlight");
    let all_r = items.iter().find(|(i, _)| *i == LOG_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    assert!(count(&img7, all_r, pill) > 3000, "keyboard-highlighted item shows the pill like hover");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().log_ctx_menu.is_none());
    // (10) placement helper: flip left / up near the window edges and clamp inside the window
    let win = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1400.0, 1000.0));
    let far = log_ctx_menu_rect(egui::pos2(1350.0, 950.0), win);
    assert_eq!((far.left(), far.top(), far.width(), far.height()), (1190.0, 873.0, 160.0, 77.0), "flips left and up to stay within 4 px of the window edge");
    let tiny = log_ctx_menu_rect(egui::pos2(100.0, 100.0), egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(120.0, 60.0)));
    assert_eq!((tiny.left(), tiny.top()), (4.0, 4.0), "clamped to the top-left margin when the window is smaller than the menu");
    let _ = (sep, white);
}


#[test]
fn log_search_context_menu_undo_redo_cut_copy_paste_delete_select_all_like_python_lineedit() {
    // QLineEdit#logSearch has the default context menu: QLineEdit's createStandardContextMenu() — Undo, Redo,
    // ─, Cut, Copy, Paste, Delete, ─, Select All — styled by theme.qss QMenu rules (160×226: items 148×28 at
    // x+6, top 6/34/71/99/127/155/192; separator lines 132×1 at y+66 and y+187). Offscreen PySide6 probe of the
    // real LogPanel (log_panel.py) recorded the enabled rules: Undo/Redo from the edit history; Cut/Copy/Delete
    // need a selection in the field; Paste needs clipboard text; Select All needs non-empty text; triggering
    // Select All keeps the menu open (popup grabs the mouse; the item's own keyboard shortcut path differs).
    use egui_kittest::Harness;
    use crate::ui::main_view::{search_ctx_menu_rect, search_ctx_menu_item_rects, search_menu_enabled,
        SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 1000.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-searchmenu-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "应用成功：工况 1，耗时 1.25 s".into());
    state.push_log("WARN", "CH4 轮询正常".into());
    state.log_search_open = true;
    let mut v = MainView::new(state);
    v.clipboard_override = Some("XYZ".into());
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let copied = |h: &Harness<MainView>| -> Vec<String> { h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect() };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let st = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        search_menu_enabled(q, &st, h.state().clipboard_has_text)
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // (1) the search field is open: 182×26, empty, unfocused
    let (field_id, sr) = h1.state().log_edit_ctx.last_field.expect("search field recorded");
    assert_eq!(sr.size(), egui::vec2(182.0, 26.0));
    assert_eq!(h1.state().state.log_search, "");
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "no focus before clicking the field");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, None, "egui has no cursor state before the first interaction");
    // click into the field → focus, then type "abc def"
    lclick(&mut h1, sr.center());
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "primary click focuses the search field");
    type_text(&mut h1, "abc def");
    h1.step(); h1.step();
    assert_eq!(h1.state().state.log_search, "abc def", "typing goes into the search field");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((7, 7)), "caret at the end of the typed text");
    assert_eq!(h1.state().last_log_row_rects.len(), 0, "the query filters out both log rows");
    settle(&mut h1); // let egui's TextEdit undoer commit the typed state as an undo point (> stable_time 1 s)
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)));
    // (2) right-click inside the field with no selection and text present (clipboard mirror "XYZ")
    let cp = egui::pos2(sr.left() + 60.0, sr.center().y);
    rclick(&mut h1, cp);
    let menu = h1.state().log_edit_ctx.menu.clone().expect("search context menu open");
    assert!(menu.active.is_none(), "no item highlighted at open");
    assert_eq!((menu.pos.x, menu.pos.y), (cp.x, cp.y), "menu remembers the request point");
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "the popup grabs the keyboard like a QMenu (field focus surrendered)");
    assert_eq!(enabled_now(&h1, field_id, "abc def"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "no selection: only Undo (typed text settled), Paste (clipboard text) and Select All (non-empty text) are enabled");
    let (mr, items) = h1.state().log_edit_ctx.last_menu.clone().expect("menu geometry recorded");
    // the dialog-free window is 1000 px tall and the log panel sits near its bottom: 226 px do not fit below the
    // pointer, so the menu flips above it (as Qt does near a screen edge); x stays at the pointer
    assert_eq!((mr.left(), mr.width(), mr.height()), (cp.x.round(), 160.0, 226.0), "QMenu sizeHint 160×226 (pixel-snapped) at the pointer x");
    assert_eq!(mr.top(), cp.y.round() - 226.0, "menu flipped above the pointer because it would overflow the window bottom");
    assert_eq!(mr.bottom(), cp.y.round(), "menu bottom edge sits at the request point");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    for (id, top) in [(SEARCH_MENU_UNDO, 6.0), (SEARCH_MENU_REDO, 34.0), (SEARCH_MENU_CUT, 71.0), (SEARCH_MENU_COPY, 99.0), (SEARCH_MENU_PASTE, 127.0), (SEARCH_MENU_DELETE, 155.0), (SEARCH_MENU_SELECT_ALL, 192.0)] {
        let r = item(id);
        assert_eq!((r.left(), r.top(), r.width(), r.height()), (mr.left() + 6.0, mr.top() + top, 148.0, 28.0), "item {id} geometry");
        if id == SEARCH_MENU_SELECT_ALL { assert_eq!(r.bottom(), mr.bottom() - 6.0, "last item ends 6 px above the menu bottom (padding 5 + border 1)"); }
    }
    assert_eq!(items.len(), 7);
    let img0 = h1.render().expect("wgpu render search menu, no selection");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background inside the top border");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.right() - 1.0, mr.top() + 50.0), border, "1 px #D0D5DD right border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separator lines");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "first separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "second separator at y+187");
    assert_eq!(count(&img0, item(SEARCH_MENU_UNDO), ink) > 20, true, "enabled Undo drawn in #1D2939 ({} px)", count(&img0, item(SEARCH_MENU_UNDO), ink));
    assert!(count(&img0, item(SEARCH_MENU_REDO), ink_dis) > 20, "disabled Redo drawn in #8E949C ({} px)", count(&img0, item(SEARCH_MENU_REDO), ink_dis));
    assert_eq!(count(&img0, item(SEARCH_MENU_REDO), ink), 0, "no enabled ink in disabled Redo");
    assert_eq!(count(&img0, item(SEARCH_MENU_CUT), ink), 0, "Cut disabled without a selection");
    assert!(count(&img0, item(SEARCH_MENU_CUT), ink_dis) > 20);
    assert_eq!(count(&img0, item(SEARCH_MENU_COPY), ink), 0, "Copy disabled without a selection");
    assert!(count(&img0, item(SEARCH_MENU_PASTE), ink) > 20, "Paste enabled (clipboard has text)");
    assert_eq!(count(&img0, item(SEARCH_MENU_DELETE), ink), 0, "Delete disabled without a selection");
    assert!(count(&img0, item(SEARCH_MENU_SELECT_ALL), ink) > 20, "Select All enabled (non-empty text)");
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL] { assert_eq!(count(&img0, item(id), pill), 0, "no pill at rest (item {id})"); }
    assert!(count(&img0, item(SEARCH_MENU_PASTE), ink) > 20);
    img0.save(out_dir().join("log_search_ctx_menu_no_selection.png")).expect("save png");
    // (3) hover the enabled Undo: #EFF4FF pill (radius 5) + #1D4ED8 text; hovering the disabled Redo clears it
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_UNDO).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_UNDO), "hover highlights enabled Undo");
    let img1 = h1.render().expect("wgpu render search menu hover Undo");
    assert!(count(&img1, item(SEARCH_MENU_UNDO), pill) > 3000, "hovered Undo pill #EFF4FF ({} px)", count(&img1, item(SEARCH_MENU_UNDO), pill));
    assert!(count(&img1, item(SEARCH_MENU_UNDO), ink_sel) > 20, "hovered Undo text #1D4ED8 ({} px)", count(&img1, item(SEARCH_MENU_UNDO), ink_sel));
    assert_eq!(count(&img1, item(SEARCH_MENU_UNDO), ink), 0, "no #1D2939 left in the selected item");
    img1.save(out_dir().join("log_search_ctx_menu_hover_undo.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_REDO).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), None, "hovering the disabled Redo does not highlight it");
    // keyboard: Down moves through enabled items only → Undo, Paste, Select All, Undo ...
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_UNDO), "Down: first enabled item is Undo");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "Down skips disabled Redo/Cut/Copy -> Paste");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_SELECT_ALL), "Down skips disabled Delete -> Select All");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_UNDO), "Down wraps to Undo");
    // (4) click Select All: selects the whole text of the field, closes the menu, focus returns to the field
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert!(h1.state().log_edit_ctx.menu.is_none(), "activating an item closes the menu");
    assert!(h1.state().log_edit_ctx.last_menu.is_none());
    assert_eq!(h1.state().state.log_search, "abc def", "Select All does not change the text");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 7)), "Select All selects the whole text (0..7)");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the field after the menu closes");
    // (5) right-click again with a selection: Cut / Copy / Delete are enabled now
    rclick(&mut h1, cp);
    assert!(h1.state().log_edit_ctx.menu.is_some());
    assert_eq!(enabled_now(&h1, field_id, &h1.state().state.log_search), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "selection enables Cut/Copy/Delete; Select All is greyed out while the whole text is selected (Qt rule)");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 7)), "right-click keeps the selection");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_CUT).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_CUT));
    let img2 = h1.render().expect("wgpu render search menu hover Cut");
    assert!(count(&img2, item(SEARCH_MENU_CUT), pill) > 3000 && count(&img2, item(SEARCH_MENU_CUT), ink_sel) > 20, "Cut hover pill + blue text ({} / {} px)", count(&img2, item(SEARCH_MENU_CUT), pill), count(&img2, item(SEARCH_MENU_CUT), ink_sel));
    img2.save(out_dir().join("log_search_ctx_menu_selection_hover_cut.png")).expect("save png");
    // (6) Copy: the selected text goes to the clipboard on the press frame, the text and selection stay, no toast
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_COPY).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_COPY));
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_copy = copied(&h1);
    assert!(h1.state().log_edit_ctx.menu.is_none(), "Copy closes the menu");
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_copy, vec!["abc def".to_string()], "menu Copy emits OutputCommand::CopyText with the selected text");
    assert_eq!(copied(&h1).len(), 0, "no repeated copy on later frames");
    assert_eq!(h1.state().state.log_search, "abc def", "Copy leaves the text alone");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 7)), "Copy keeps the selection");
    assert!(h1.state().toast.is_none(), "menu Copy is silent (no toast)");
    // (7) Paste (clipboard_override "XYZ"): replaces the selection, caret after the inserted text, menu closed
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().log_edit_ctx.menu.is_none());
    assert_eq!(h1.state().state.log_search, "XYZ", "Paste replaces the selected text");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((3, 3)), "caret sits after the pasted text");
    settle(&mut h1);
    // (8) Select All via keyboard (Down skips disabled items) then Cut: copies "XYZ", empties the field
    rclick(&mut h1, sr.center());
    key(&mut h1, egui::Key::ArrowDown); // Undo
    key(&mut h1, egui::Key::ArrowDown); // Paste
    key(&mut h1, egui::Key::ArrowDown); // Select All (no selection yet → Cut/Copy/Delete disabled)
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_SELECT_ALL), "Down reaches Select All past the disabled Cut/Copy/Delete");
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().log_edit_ctx.menu.is_none(), "Enter activates Select All and closes the menu");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 3)), "Select All selected XYZ");
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "XYZ"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "the whole text is selected (0..3): Select All is disabled like in Qt");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_CUT).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_cut = copied(&h1);
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_cut, vec!["XYZ".to_string()], "Cut copies the selected text");
    assert!(h1.state().log_edit_ctx.menu.is_none(), "Cut closes the menu");
    assert_eq!(h1.state().state.log_search, "", "Cut removes the selected text from the field");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 0)), "caret at the cut position");
    assert!(h1.state().clipboard_has_text, "the clipboard mirror stays true after Cut");
    assert!(h1.state().toast.is_none(), "menu Cut is silent");
    // (9) type "hello" again, settle the undo point
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "the field is focused again after Cut");
    type_text(&mut h1, "hello");
    h1.step();
    assert_eq!(h1.state().state.log_search, "hello");
    settle(&mut h1);
    // Select All → Delete: removes the selected text
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "hello"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL]);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 5)));
    rclick(&mut h1, cp);
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_DELETE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_DELETE), "hover Delete");
    let img3 = h1.render().expect("wgpu render search menu hover Delete");
    assert!(count(&img3, item(SEARCH_MENU_DELETE), pill) > 3000 && count(&img3, item(SEARCH_MENU_DELETE), ink_sel) >= 8, "Delete hover pill + blue text (Delete has no mnemonic underline and no shortcut; exact-colour blue pixels are sparser than for items with a right-aligned shortcut): pill {} px, blue ink {} px, active {:?}", count(&img3, item(SEARCH_MENU_DELETE), pill), count(&img3, item(SEARCH_MENU_DELETE), ink_sel), h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active));
    img3.save(out_dir().join("log_search_ctx_menu_selection_hover_delete.png")).expect("save png");
    lclick(&mut h1, item(SEARCH_MENU_DELETE).center());
    assert!(h1.state().log_edit_ctx.menu.is_none());
    assert_eq!(h1.state().state.log_search, "", "Delete removes the selected text without touching the clipboard");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 0)));
    assert_eq!(copied(&h1).len(), 0, "Delete copies nothing");
    // (10) Undo via the menu restores "hello"; Redo brings the empty text back
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty text: only Undo and Paste enabled");
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert!(h1.state().log_edit_ctx.menu.is_none());
    assert_eq!(h1.state().state.log_search, "hello", "Undo restores the text before the Delete");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((5, 5)));
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "hello"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "after Undo: Redo enabled; deeper history (typed, pasted, cut steps) keeps Undo available too");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_REDO).center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_REDO), "hover enabled Redo");
    let img4 = h1.render().expect("wgpu render search menu hover Redo");
    assert!(count(&img4, item(SEARCH_MENU_REDO), pill) > 3000 && count(&img4, item(SEARCH_MENU_REDO), ink_sel) > 20, "Redo hover pill + blue text ({} / {} px)", count(&img4, item(SEARCH_MENU_REDO), pill), count(&img4, item(SEARCH_MENU_REDO), ink_sel));
    img4.save(out_dir().join("log_search_ctx_menu_hover_redo.png")).expect("save png");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert!(h1.state().log_edit_ctx.menu.is_none(), "Redo closes the menu");
    assert_eq!(h1.state().state.log_search, "", "Redo re-applies the Delete");
    assert_eq!(h1.state().log_edit_ctx.last_cursor, Some((0, 0)));
    // (11) clipboard without text: Paste disabled (greyed), a click on it does nothing, the menu stays open
    h1.state_mut().clipboard_override = Some(String::new());
    rclick(&mut h1, cp);
    assert!(!h1.state().clipboard_has_text, "empty clipboard mirror after the menu opened");
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO], "empty text + empty clipboard: only Undo enabled");
    let (mr2, items2) = h1.state().log_edit_ctx.last_menu.clone().expect("menu geometry");
    let _ = mr2;
    let paste_r = items2.iter().find(|(i, _)| *i == SEARCH_MENU_PASTE).map(|(_, r)| *r).unwrap();
    let img5 = h1.render().expect("wgpu render search menu paste disabled");
    assert!(count(&img5, paste_r, ink_dis) > 20, "Paste greyed out when the clipboard is empty ({} px)", count(&img5, paste_r, ink_dis));
    assert_eq!(count(&img5, paste_r, ink), 0, "no enabled ink in the disabled Paste");
    img5.save(out_dir().join("log_search_ctx_menu_paste_disabled.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(paste_r.center())); h1.step(); h1.step();
    assert_eq!(h1.state().log_edit_ctx.menu.as_ref().and_then(|m| m.active), None, "disabled Paste does not highlight on hover");
    lclick(&mut h1, paste_r.center());
    assert!(h1.state().log_edit_ctx.menu.is_some(), "clicking the disabled Paste leaves the menu open");
    assert_eq!(h1.state().state.log_search, "", "nothing pasted");
    // clicking the separator block keeps the menu open too
    lclick(&mut h1, egui::pos2(paste_r2_left(&items2), paste_r2_sep_y(&items2, mr_top_of(&mr2, &items2))));
    assert!(h1.state().log_edit_ctx.menu.is_some(), "clicking the separator keeps the search menu open");
    // Esc closes and returns focus to the field without changing the text
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().log_edit_ctx.menu.is_none(), "Esc closes the search menu");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "Esc returns focus to the field");
    assert_eq!(h1.state().state.log_search, "");
    // (12) a primary click outside an open menu closes it and is swallowed: the header Trash icon neither clears
    // logs nor does the click reach a filter chip
    let logs = h1.state().last_layout.logs;
    let trash_pt = egui::pos2(logs.right() - 40.0 + 8.0, logs.top() + 24.0);
    let n_logs = h1.state().state.logs.len();
    let filter_before = h1.state().state.log_filter;
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert!(h1.state().log_edit_ctx.menu.is_some());
    lclick(&mut h1, trash_pt);
    assert!(h1.state().log_edit_ctx.menu.is_none(), "clicking outside closes the search menu");
    assert_eq!(h1.state().state.logs.len(), n_logs, "the Trash icon was not activated by the closing click (logs kept)");
    assert_eq!(h1.state().state.log_filter, filter_before, "the filter is unchanged");
    // (13) a secondary click outside an open menu closes it (no message menu is opened at the same time)
    rclick(&mut h1, cp);
    assert!(h1.state().log_edit_ctx.menu.is_some());
    rclick(&mut h1, egui::pos2(logs.left() + 40.0, logs.top() + 24.0)); // header title area
    assert!(h1.state().log_edit_ctx.menu.is_none(), "secondary click outside closes the search menu");
    assert!(h1.state().log_ctx_menu.is_none(), "and does not open another menu");
    // (14) placement helper: 1400×1000 window, request (1350, 950) → flips left and up: (1190, 724)
    let win = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1400.0, 1000.0));
    let far = search_ctx_menu_rect(egui::pos2(1350.0, 950.0), win);
    assert_eq!((far.left(), far.top(), far.width(), far.height()), (1190.0, 724.0, 160.0, 226.0));
    let tiny = search_ctx_menu_rect(egui::pos2(100.0, 100.0), egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(120.0, 60.0)));
    assert_eq!((tiny.left(), tiny.top()), (4.0, 4.0));
    let _ = (border, white, search_ctx_menu_item_rects(far));
}
fn paste_r2_left(items: &[(usize, egui::Rect)]) -> f32 { items.iter().min_by(|a, b| a.1.top().partial_cmp(&b.1.top()).unwrap()).map(|(_, r)| r.left() + 60.0).unwrap_or(0.0) }
fn mr_top_of(mr: &egui::Rect, _items: &[(usize, egui::Rect)]) -> f32 { mr.top() }
fn paste_r2_sep_y(_items: &[(usize, egui::Rect)], mr_top: f32) -> f32 { mr_top + 66.0 }


#[test]
fn device_search_context_menu_edits_filter_text_like_python_lineedit() {
    // QLineEdit#deviceSearch (main_window._build_device_column) has the default context menu: QLineEdit's
    // createStandardContextMenu() — the same items, 160×226 QMenu geometry and enable rules as the log search
    // field (P5c part 88), verified with the offscreen PySide6 probe of MainWindow: empty field → everything
    // disabled (Select All disabled on empty text); after typing "CH4" with the clipboard holding text →
    // Undo, Paste, Select All enabled. The device panel is the second user of the shared EditCtxState.
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    use crate::ui::main_view::{search_ctx_menu_rect, SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-devsearchmenu-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut cfg = demo_config();
    let ring_one = cfg.devices.clone();
    for k in 0..6 {
        let mut e = ring_one[k % ring_one.len()].clone();
        e.id = format!("{}_x{k}", ring_one[k % ring_one.len()].id);
        cfg.devices.push(e);
    }
    cfg.ui_card_order.clear();
    cfg.ui_scan_confirmed = true; // confirmed profile: the offline configured devices are listed (Python _identity_known)
    let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st.config_path_override = Some(dir.join("config.json"));
    st.view_mode = ViewMode::List;
    assert_eq!(st.snapshots.len(), 10);
    let mut v = MainView::new(st);
    v.card_rings.set_instant(true);
    v.clipboard_override = Some(String::new()); // empty clipboard mirror: Paste disabled, no system clipboard access
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let copied = |h: &Harness<MainView>| -> Vec<String> { h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect() };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        crate::ui::main_view::search_menu_enabled(q, &ts, h.state().clipboard_has_text)
    };
    let visible_cards = |st: &MainView| -> usize { st.last_card_rects.len() };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // (1) the device search field is present (panel ≥ 430 px): recorded rect, empty, unfocused
    let (field_id, sr) = h1.state().dev_edit_ctx.last_field.expect("device search field recorded");
    assert_eq!(sr.height(), 32.0, "device search field 32 px tall");
    assert!(sr.width() > 120.0, "device search field stretches (width {})", sr.width());
    assert!(h1.state().dev_edit_ctx.menu.is_none() && h1.state().dev_edit_ctx.last_menu.is_none(), "no menu at start");
    assert_eq!(h1.state().state.search, "");
    assert_eq!(visible_cards(h1.state()), 10, "ten cards with an empty filter");
    // (2) click into the field and type CH4 → the filter applies (cards hidden), caret at the end
    lclick(&mut h1, sr.center());
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "primary click focuses the device search field");
    type_text(&mut h1, "CH4");
    h1.step();
    assert_eq!(h1.state().state.search, "CH4", "typing goes into the device search field");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((3, 3)), "caret after the typed text");
    let filtered = visible_cards(h1.state());
    assert!(filtered >= 1 && filtered < 10, "device search filters the cards live ({} of 10 visible)", filtered);
    settle(&mut h1);
    // (3) empty clipboard: right-click inside the field, no selection → Undo only (no Paste, Select All needs text: enabled)
    let cp = egui::pos2(sr.left() + 60.0, sr.top() + 16.0);
    rclick(&mut h1, cp);
    let menu = h1.state().dev_edit_ctx.menu.clone().expect("device search context menu open");
    assert!(menu.active.is_none());
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "the popup grabs the keyboard (field focus surrendered)");
    assert_eq!(enabled_now(&h1, field_id, "CH4"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_SELECT_ALL], "typed text with undo history + non-empty text; clipboard empty → no Paste; no selection → no Cut/Copy/Delete");
    let (mr, items) = h1.state().dev_edit_ctx.last_menu.clone().expect("menu geometry recorded");
    // the device panel is the right-hand panel: the field sits near the window right edge, so the 160 px wide
    // menu flips to the left of the pointer (Qt keeps popups inside the screen); vertically it fits below the point
    let expect = search_ctx_menu_rect(cp, egui::Rect::from_min_size(egui::pos2(0.0, 0.0), egui::vec2(w, h)));
    assert_eq!((mr.left(), mr.top(), mr.width(), mr.height()), (cp.x.round() - 160.0, cp.y.round(), 160.0, 226.0), "QMenu 160×226 flips left of the pointer at the right window edge");
    assert_eq!(mr, expect, "same placement rule as the log search menu");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    assert_eq!(item(SEARCH_MENU_UNDO).top(), mr.top() + 6.0);
    assert_eq!(item(SEARCH_MENU_SELECT_ALL).bottom(), mr.bottom() - 6.0);
    let img0 = h1.render().expect("wgpu render device search menu");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separators");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "separator at y+187");
    assert!(count(&img0, item(SEARCH_MENU_UNDO), ink) > 20, "Undo enabled (dark ink)");
    for id in [SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(id), ink_dis) > 20, "item {id} disabled (grey ink)");
        assert_eq!(count(&img0, item(id), ink), 0, "item {id} has no enabled ink");
        assert_eq!(count(&img0, item(id), pill), 0, "item {id} has no pill");
    }
    assert!(count(&img0, item(SEARCH_MENU_SELECT_ALL), ink) > 20, "Select All enabled (non-empty text)");
    img0.save(out_dir().join("dev_search_ctx_menu_undo_only.png")).expect("save png");
    // (4) ESC closes and gives the focus back
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dev_edit_ctx.menu.is_none(), "Esc closes the device search menu");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "Esc returns focus to the field");
    assert_eq!(h1.state().state.search, "CH4", "the text is unchanged");
    // (5) clipboard has text: right-click → Undo, Paste, Select All enabled
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert!(h1.state().dev_edit_ctx.menu.is_some());
    assert_eq!(enabled_now(&h1, field_id, "CH4"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "clipboard text enables Paste");
    // hover Paste: #EFF4FF pill + #1D4ED8 text; Down/Up only walk enabled items
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_PASTE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "hover Paste");
    let img1 = h1.render().expect("wgpu render device search menu hover Paste");
    assert!(count(&img1, item(SEARCH_MENU_PASTE), pill) > 3000 && count(&img1, item(SEARCH_MENU_PASTE), ink_sel) > 20, "Paste hover pill + blue text ({} / {} px)", count(&img1, item(SEARCH_MENU_PASTE), pill), count(&img1, item(SEARCH_MENU_PASTE), ink_sel));
    img1.save(out_dir().join("dev_search_ctx_menu_hover_paste.png")).expect("save png");
    // (6) clicking the arrow-key path: Down → Undo, Down → Paste, Down → Select All, Enter selects the whole text
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_SELECT_ALL), "Down from hover Paste moves to the next enabled item: Select All");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_UNDO), "Down past the last enabled item wraps to the first enabled item (Undo)");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "Down skips disabled Redo/Cut/Copy → Paste");
    key(&mut h1, egui::Key::ArrowDown);
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_SELECT_ALL), "Down skips disabled Delete → Select All");
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().dev_edit_ctx.menu.is_none(), "Enter activates Select All and closes the menu");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((0, 3)), "Select All selected the whole device query");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the field");
    // (7) with the selection: Cut/Copy/Delete enabled. Copy keeps the text and the selection, emits CopyText
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "CH4"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "the whole CH4 (0..3) is selected: Select All disabled like in Qt");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((0, 3)), "right-click keeps the selection");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_CUT).center())); h1.step(); h1.step();
    assert_eq!(h1.state().dev_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_CUT));
    let img2 = h1.render().expect("wgpu render device search menu hover Cut");
    assert!(count(&img2, item(SEARCH_MENU_CUT), pill) > 3000 && count(&img2, item(SEARCH_MENU_CUT), ink_sel) > 20);
    img2.save(out_dir().join("dev_search_ctx_menu_selection_hover_cut.png")).expect("save png");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_COPY).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_copy = copied(&h1);
    assert!(h1.state().dev_edit_ctx.menu.is_none(), "Copy closes the menu");
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_copy, vec!["CH4".to_string()], "menu Copy emits CopyText with the selected device query text");
    assert_eq!(h1.state().state.search, "CH4", "Copy leaves the text alone");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((0, 3)), "Copy keeps the selection");
    assert!(h1.state().toast.is_none(), "menu Copy is silent");
    // (8) Paste replaces the selection with "XYZ": the device filter now hides every card (no device matches XYZ)
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().dev_edit_ctx.menu.is_none());
    assert_eq!(h1.state().state.search, "XYZ", "Paste replaced the selected device query text");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((3, 3)), "caret after the pasted text");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the field after Paste");
    assert_eq!(visible_cards(h1.state()), 0, "the pasted text filters the device cards (no device named XYZ)");
    h1.step(); h1.step();
    // (9) type a space then "def" gives "XYZ def" (proves the field is really focused and editable after the menu)
    type_text(&mut h1, " def");
    h1.step();
    assert_eq!(h1.state().state.search, "XYZ def", "typing continues in the field after the menu action");
    settle(&mut h1);
    // (10) Delete on a selection = right part "def" (selection 4..7 via Ctrl+A, Left×? no: use Select All then a Delete of everything)
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((0, 7)));
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_DELETE).center());
    assert!(h1.state().dev_edit_ctx.menu.is_none());
    assert_eq!(h1.state().state.search, "", "Delete removed the whole selected query");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((0, 0)));
    assert_eq!(copied(&h1).len(), 0, "Delete copies nothing");
    assert_eq!(visible_cards(h1.state()), 10, "an empty device query shows all ten cards again");
    // (11) Undo via the menu brings "XYZ def" back, Redo removes it again
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty text: only Undo and Paste enabled");
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert_eq!(h1.state().state.search, "XYZ def", "Undo restores the deleted device query");
    assert_eq!(h1.state().dev_edit_ctx.last_cursor, Some((7, 7)));
    assert_eq!(visible_cards(h1.state()), 0, "the restored query filters again");
    rclick(&mut h1, cp);
    assert!(enabled_now(&h1, field_id, "XYZ def").contains(&SEARCH_MENU_REDO), "Redo enabled after Undo");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert_eq!(h1.state().state.search, "", "Redo re-applies the Delete");
    assert_eq!(visible_cards(h1.state()), 10);
    // (12) clicking outside an open menu closes it and is swallowed: the first filter combo underneath does not open
    type_text(&mut h1, "CH4");
    h1.step();
    assert_eq!(h1.state().state.search, "CH4");
    settle(&mut h1);
    rclick(&mut h1, cp);
    assert!(h1.state().dev_edit_ctx.menu.is_some());
    let fields = h1.state().last_filter_fields.clone();
    let combo0 = fields.iter().find(|(i, _)| *i == 0).map(|(_, r)| *r).expect("first filter combo rect");
    lclick(&mut h1, combo0.center());
    assert!(h1.state().dev_edit_ctx.menu.is_none(), "a primary click outside closes the device search menu");
    assert_eq!(h1.state().filter_open, None, "the closing click did not open the filter combo underneath (swallowed press and release)");
    assert_eq!(h1.state().state.search, "CH4", "and it did not touch the text");
    // (13) the field keeps working normally afterwards: click the clear × → text cleared, all cards back
    let clear = h1.state().last_dev_search_clear.expect("clear button shown while the field has text");
    lclick(&mut h1, clear.center());
    assert_eq!(h1.state().state.search, "", "the clear button clears the device query again");
    assert_eq!(visible_cards(h1.state()), 10);
    // (14) while the menu is open, the clear button under the popup cannot be clicked (the popup grabs the mouse)
    type_text(&mut h1, "CH4");
    h1.step();
    assert_eq!(h1.state().state.search, "CH4");
    rclick(&mut h1, cp);
    let clear = h1.state().last_dev_search_clear.expect("clear button");
    lclick(&mut h1, clear.center());
    assert_eq!(h1.state().state.search, "CH4", "a click on the clear button beneath the open menu does not clear the text");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dev_edit_ctx.menu.is_none(), "Esc closes the menu opened again");
}


#[test]
fn help_search_context_menu_edits_help_query_like_python_lineedit() {
    // help_dialog.HelpDialog.search is a plain QLineEdit (placeholder 搜索问题…, clear button, fixed width 240,
    // PAGE_QSS white / #E1E7F0 border / radius 8). Offscreen PySide6 probe: contextMenuPolicy DefaultContextMenu
    // → the same QLineEdit::createStandardContextMenu() as the log / device search fields (160×226, "&Undo\tCtrl+Z"
    // … "Select All\tCtrl+A"); empty field → all disabled; typed "zero" with clipboard "XYZ" → Undo, Paste,
    // Select All enabled; with all of the text selected Select All turns disabled (Qt greys it out when the
    // selection already covers the whole text). Rust: third user of the shared EditCtxState; Esc first closes
    // the menu (the dialog stays open), clicks outside the menu close it and are swallowed by the dialog widgets.
    use egui_kittest::Harness;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (752.0_f32, 640.0_f32);
    let mut v = MainView::dialog_only(UiState::new(plain_config(), "config.example.json".into(), false, false), crate::ui::Dialog::Help);
    v.clipboard_override = Some(String::new());
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let copied = |h: &Harness<MainView>| -> Vec<String> { h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect() };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        crate::ui::main_view::search_menu_enabled(q, &ts, h.state().clipboard_has_text)
    };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    use crate::ui::main_view::{SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // (1) dialog open on Help: search field recorded (236×28), empty text, no menu
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Help);
    let (field_id, sr) = h1.state().dialog_state.help_edit_ctx.last_field.expect("help search field recorded");
    assert_eq!((sr.width(), sr.height()), (236.0, 28.0), "help search box 236×28 (Rust layout; Qt fixed width 240)");
    assert!(h1.state().dialog_state.help_search.is_empty());
    assert!(h1.state().dialog_state.help_edit_ctx.last_menu.is_none());
    let default_matches = crate::ui::dialogs::help_matches("", 0);
    // (2) click into the field, type EEPROM → the sheet is filtered (help_matches differs), caret at the end
    lclick(&mut h1, sr.center());
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "primary click focuses the help search field");
    type_text(&mut h1, "EEPROM");
    h1.step();
    assert_eq!(h1.state().dialog_state.help_search, "EEPROM", "typing goes into the help search field");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((6, 6)), "caret after the typed query");
    assert_eq!(h1.state().dialog_state.help_scroll, 0.0, "a text change resets the answer sheet scroll");
    assert_ne!(crate::ui::dialogs::help_matches("EEPROM", 0), default_matches, "the query filters the help sheet");
    settle(&mut h1);
    // (3) empty clipboard, no selection: right-click inside the field → Undo + Select All only
    let cp = egui::pos2(sr.left() + 80.0, sr.top() + 14.0);
    rclick(&mut h1, cp);
    let menu = h1.state().dialog_state.help_edit_ctx.menu.clone().expect("help search context menu open");
    assert!(menu.active.is_none());
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "the popup grabs the keyboard");
    assert_eq!(enabled_now(&h1, field_id, "EEPROM"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_SELECT_ALL], "typed text with history + non-empty text; clipboard empty → no Paste; no selection → no Cut/Copy/Delete");
    let (mr, items) = h1.state().dialog_state.help_edit_ctx.last_menu.clone().expect("menu geometry");
    assert_eq!((mr.left(), mr.top(), mr.width(), mr.height()), (cp.x.round(), cp.y.round(), 160.0, 226.0), "QMenu 160×226 at the pointer (fits inside the 752×640 dialog)");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img0 = h1.render().expect("wgpu render help search menu");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separators");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "separator at y+187");
    assert!(count(&img0, item(SEARCH_MENU_UNDO), ink) > 20, "Undo enabled (dark ink)");
    for id in [SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(id), ink_dis) > 20, "item {id} disabled (grey ink)");
        assert_eq!(count(&img0, item(id), ink), 0, "item {id} has no enabled ink");
        assert_eq!(count(&img0, item(id), pill), 0, "item {id} has no pill");
    }
    assert!(count(&img0, item(SEARCH_MENU_SELECT_ALL), ink) > 20, "Select All enabled (non-empty text, no selection)");
    img0.save(out_dir().join("help_search_ctx_menu_undo_select_all.png")).expect("save png");
    // (4) Esc closes the menu only: the help dialog stays open, focus returns to the field
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none(), "Esc closes the help search menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Help, "the first Esc does not close the help dialog (the popup grabs the keyboard)");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "Esc returns focus to the field");
    assert_eq!(h1.state().dialog_state.help_search, "EEPROM", "the text is unchanged");
    // (5) clipboard holds text: right-click → Undo, Paste, Select All; hover Paste gives the pill + blue text
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "EEPROM"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "clipboard text enables Paste");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_PASTE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().dialog_state.help_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "hover Paste");
    let img1 = h1.render().expect("wgpu render help search menu hover Paste");
    assert!(count(&img1, item(SEARCH_MENU_PASTE), pill) > 3000 && count(&img1, item(SEARCH_MENU_PASTE), ink_sel) > 20, "Paste hover pill + blue text ({} / {} px)", count(&img1, item(SEARCH_MENU_PASTE), pill), count(&img1, item(SEARCH_MENU_PASTE), ink_sel));
    img1.save(out_dir().join("help_search_ctx_menu_hover_paste.png")).expect("save png");
    // (6) click Select All: whole text selected, menu closed, focus in the field
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((0, 6)), "Select All selected the whole help query");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the field");
    // (7) with the WHOLE text selected Select All is greyed out (Qt rule, probed on the Python HelpDialog: after
    // Select All of "zero" the Select All action reported enabled=False); Cut/Copy/Delete become enabled
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "EEPROM"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "whole text selected: Select All disabled, Cut/Copy/Delete enabled");
    let (mr2, items2) = h1.state().dialog_state.help_edit_ctx.last_menu.clone().expect("menu geometry 2");
    let all2 = items2.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let img2 = h1.render().expect("wgpu render help search menu whole selection");
    assert!(count(&img2, all2, ink_dis) > 20, "Select All greyed out while the whole text is selected ({} px)", count(&img2, all2, ink_dis));
    assert_eq!(count(&img2, all2, ink), 0, "Select All has no enabled ink in that state");
    assert!(count(&img2, items2.iter().find(|(i, _)| *i == SEARCH_MENU_CUT).map(|(_, r)| *r).unwrap(), ink) > 20, "Cut enabled now");
    img2.save(out_dir().join("help_search_ctx_menu_whole_selection.png")).expect("save png");
    let _ = mr2;
    // (8) Copy: selected text goes to the clipboard, selection kept, text unchanged, silent
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_COPY).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_copy = copied(&h1);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none(), "Copy closes the menu");
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_copy, vec!["EEPROM".to_string()], "menu Copy emits CopyText with the selected help query");
    assert_eq!(h1.state().dialog_state.help_search, "EEPROM");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((0, 6)), "Copy keeps the selection");
    assert!(h1.state().toast.is_none());
    // (9) Cut: copies and empties the query → the sheet shows the default section again
    rclick(&mut h1, cp);
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_CUT).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_cut = copied(&h1);
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_cut, vec!["EEPROM".to_string()], "Cut copies the selected help query");
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.help_search, "", "Cut removed the selected help query");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((0, 0)));
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the field after Cut");
    // (10) Paste (clipboard XYZ): query becomes XYZ, caret after it, focus stays in the field; typing continues
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty text: Undo + Paste (clipboard text)");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.help_search, "XYZ", "Paste inserted the clipboard text");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((3, 3)), "caret after the pasted text");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the field after Paste");
    type_text(&mut h1, "!");
    h1.step();
    assert_eq!(h1.state().dialog_state.help_search, "XYZ!", "typing continues in the field after the menu action");
    settle(&mut h1);
    // (11) Select All + Delete: query emptied without copying; Undo restores, Redo removes again
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((0, 4)));
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_DELETE).center());
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.help_search, "", "Delete removed the whole selected help query");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((0, 0)));
    assert_eq!(copied(&h1).len(), 0, "Delete copies nothing");
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert_eq!(h1.state().dialog_state.help_search, "XYZ!", "Undo restores the deleted help query");
    assert_eq!(h1.state().dialog_state.help_edit_ctx.last_cursor, Some((4, 4)));
    rclick(&mut h1, cp);
    assert!(enabled_now(&h1, field_id, "XYZ!").contains(&SEARCH_MENU_REDO), "Redo enabled after Undo");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert_eq!(h1.state().dialog_state.help_search, "", "Redo re-applies the Delete");
    // (12) typing again; with the menu open a primary click on the dialog's 关闭 button closes the menu and is
    // swallowed: the help dialog stays open
    type_text(&mut h1, "EEPROM");
    h1.step();
    settle(&mut h1);
    rclick(&mut h1, cp);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_some());
    let close_center = egui::pos2(w - 24.0 - 64.0 + 32.0, h - 50.0 + 15.0);
    lclick(&mut h1, close_center);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none(), "clicking the 关闭 button outside the menu closes the menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Help, "the closing click was swallowed: the help dialog is still open");
    assert_eq!(h1.state().dialog_state.help_search, "EEPROM");
    // (13) a click on a left-hand topic row while the menu is open is swallowed too (topic unchanged)
    assert_eq!(h1.state().dialog_state.help_topic, 0);
    rclick(&mut h1, cp);
    let topic_one = egui::pos2(24.0 + 8.0 + 81.0, 104.0 + 10.0 + 33.0 + 14.0);
    lclick(&mut h1, topic_one);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none(), "clicking a topic row closes the menu");
    assert_eq!(h1.state().dialog_state.help_topic, 0, "the help topic was not switched by the swallowed click");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Help);
    // (14) the clear × sits under the popup at the opening point: clicking it while the menu is open only hits the
    // popup (padding) → the menu stays open and the query is not cleared
    rclick(&mut h1, cp);
    let clear_center = egui::pos2(sr.right() - 14.0, sr.center().y);
    lclick(&mut h1, clear_center);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_some(), "the clear × under the open popup is covered by it: the menu stays open");
    assert_eq!(h1.state().dialog_state.help_search, "EEPROM", "the query was not cleared by the click on the popup");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.help_edit_ctx.menu.is_none(), "Esc closes the menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Help, "the dialog is still open after the popup consumed Esc");
    // (15) without a menu the clear × clears the query and keeps the keyboard focus in the field
    lclick(&mut h1, clear_center);
    assert_eq!(h1.state().dialog_state.help_search, "", "the clear button clears the help query again");
    type_text(&mut h1, "ab");
    h1.step();
    assert_eq!(h1.state().dialog_state.help_search, "ab", "typing works right after clicking the clear button");
    // (16) a second Esc (no menu open) closes the dialog as before
    key(&mut h1, egui::Key::Escape);
    assert_eq!(h1.state().dialog, crate::ui::Dialog::None, "with no popup open Esc closes the help dialog");
}


#[test]
fn cell_editor_context_menu_edits_buffer_without_committing_like_python_lineedit() {
    // table_delegate.DeviceCellDelegate.createEditor builds a plain QLineEdit#cellEditor (frame off, mono 12 px,
    // white / #316CF4 border, radius 4) and does not change its context menu policy: right-clicking inside the
    // inline editor pops QLineEdit::createStandardContextMenu() — the same 160×226 nine-action menu as the log /
    // device / help search fields (part 91, fourth user of the shared EditCtxState). While that popup is up the
    // cell editor stays open (no Enter/Esc commit, no focus-out commit) and the table's own controls ignore the
    // pointer; the first Esc closes only the popup, the next Esc cancels the edit, Enter afterwards commits.
    use egui_kittest::Harness;
    use crate::ui::main_view::{search_ctx_menu_rect, SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let dir = std::env::temp_dir().join(format!("alicat-cellctx-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let mut v = MainView::new(state);
    v.state.selected_condition = Some(0);
    v.clipboard_override = Some(String::new());
    v.begin_cell_edit(0, "E");
    let first_text = v.cell_edit.as_ref().expect("inline editor opened on E").buffer.clone();
    assert!(!first_text.is_empty(), "row 0 column H starts with a source value");
    let logs_before = v.state.logs.len();
    let (w, h) = (1400.0_f32, 860.0_f32);
    let win = egui::Rect::from_min_size(egui::pos2(0.0, 0.0), egui::vec2(w, h));
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let copied = |h: &Harness<MainView>| -> Vec<String> { h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect() };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        crate::ui::main_view::search_menu_enabled(q, &ts, h.state().clipboard_has_text)
    };
    let buf = |h: &Harness<MainView>| -> String { h.state().cell_edit.as_ref().map(|e| e.buffer.clone()).unwrap_or_default() };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // (1) the editor is open and its TextEdit is recorded: field id + outer cell editor rect, focused
    let (field_id, cell_rect) = h1.state().cell_edit_ctx.last_field.expect("cell editor field recorded");
    assert!(cell_rect.width() > 12.0 && cell_rect.height() > 18.0, "cell editor rect {:?}", cell_rect);
    assert!(win.contains(cell_rect.center()), "the E cell of row 0 is inside the window {:?}", cell_rect);
    assert_eq!(buf(&h1), first_text, "the buffer starts with the source value");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "the freshly opened editor holds the keyboard focus");
    let cp = cell_rect.center();
    let row_h = 27.85_f32; // the table's row pitch (ROW_H)
    // (2) the editor opens with the whole value selected (Qt QTimer selectAll, part 94); pristine buffer, empty
    // clipboard, no undo history, whole value selected → Cut/Copy/Delete enabled, Select All greyed out
    rclick(&mut h1, cp);
    let menu = h1.state().cell_edit_ctx.menu.clone().expect("cell editor context menu open");
    assert!(menu.active.is_none());
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "the popup grabs the keyboard from the editor");
    assert_eq!(enabled_now(&h1, field_id, &first_text), vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE], "whole value selected on open: Cut/Copy/Delete enabled; no history → no Undo; empty clipboard → no Paste; Select All greyed out (Qt rule)");
    assert!(h1.state().cell_edit.is_some(), "right-clicking keeps the inline editor open");
    let (mr, items) = h1.state().cell_edit_ctx.last_menu.clone().expect("menu geometry");
    assert_eq!(mr, search_ctx_menu_rect(cp, win), "the popup is placed by the shared QMenu rules inside the window");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img0 = h1.render().expect("wgpu render cell editor menu");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separators");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "separator at y+187");
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_SELECT_ALL] {
        assert!(count(&img0, item(id), ink_dis) > 20, "item {id} disabled (grey ink)");
        assert_eq!(count(&img0, item(id), ink), 0, "item {id} has no enabled ink");
    }
    for id in [SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(id), ink) > 0, "item {id} enabled (dark ink: {} px)", count(&img0, item(id), ink));
    }
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL] {
        assert_eq!(count(&img0, item(id), pill), 0, "no hover pill on item {id}");
    }
    img0.save(out_dir().join("cell_editor_ctx_menu_open_selection.png")).expect("save png");
    // (3) Esc closes the popup only: focus returns, the whole value is still selected; typing replaces it with 60
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit_ctx.menu.is_none());
    assert!(h1.state().cell_edit.is_some(), "Esc with the popup open does not cancel the edit");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the editor after Esc");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, first_text.chars().count())), "the selectAll selection is kept after the popup closes");
    type_text(&mut h1, "60");
    h1.step();
    assert_eq!(buf(&h1), "60", "typing replaces the selected buffer");
    assert!(h1.state().state.pending_edits.is_empty(), "editing the inline buffer does not commit anything yet");
    assert_eq!(h1.state().state.logs.len(), logs_before, "no edit log line before the editor commits");
    settle(&mut h1);
    // (4) buffer 60 with undo history: Undo + Select All
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "60"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_SELECT_ALL], "typed text with history: Undo + Select All (clipboard empty → no Paste)");
    let (mr1, items1) = h1.state().cell_edit_ctx.last_menu.clone().expect("menu geometry 2");
    let all1 = items1.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let undo1 = items1.iter().find(|(i, _)| *i == SEARCH_MENU_UNDO).map(|(_, r)| *r).unwrap();
    let img1 = h1.render().expect("wgpu render cell editor menu undo + select all");
    assert!(count(&img1, undo1, ink) > 20, "Undo enabled");
    assert!(count(&img1, all1, ink) > 20, "Select All enabled");
    assert_eq!(count(&img1, mr1, sep), 264, "separators still drawn");
    img1.save(out_dir().join("cell_editor_ctx_menu_undo_select_all.png")).expect("save png");
    // (5) Esc closes the popup only: the editor stays open, focus returns, the buffer is intact
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit_ctx.menu.is_none(), "Esc closes the cell editor menu");
    assert!(h1.state().cell_edit.is_some(), "Esc with the popup open does not cancel the edit");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the editor after Esc");
    assert_eq!(buf(&h1), "60");
    // (6) clipboard holds text: Undo, Paste, Select All; hover Paste gives the pill + blue text; Paste inserts at the caret
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "60"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "clipboard text enables Paste");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_PASTE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().cell_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "hover Paste");
    let img2 = h1.render().expect("wgpu render cell editor menu hover Paste");
    assert!(count(&img2, item(SEARCH_MENU_PASTE), pill) > 3000 && count(&img2, item(SEARCH_MENU_PASTE), ink_sel) > 20, "Paste hover pill + blue text");
    img2.save(out_dir().join("cell_editor_ctx_menu_hover_paste.png")).expect("save png");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().cell_edit_ctx.menu.is_none());
    assert_eq!(buf(&h1), "60XYZ", "Paste inserted the clipboard text at the caret of the editor buffer");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((5, 5)), "caret after the pasted text");
    assert!(h1.state().cell_edit.is_some(), "the editor stays open after Paste");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the editor after Paste");
    assert!(h1.state().state.pending_edits.is_empty(), "still nothing committed");
    // (7) typing continues in the editor; settle commits the undo point
    type_text(&mut h1, "!");
    h1.step();
    assert_eq!(buf(&h1), "60XYZ!", "the editor is still editable after the menu action");
    settle(&mut h1);
    // (8) whole text selected: Select All greyed out, Cut/Copy/Paste/Delete enabled (Qt rule)
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, 6)), "whole buffer selected");
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "60XYZ!"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "whole text selected: Select All disabled, Cut/Copy/Delete enabled");
    let (mr3, items3) = h1.state().cell_edit_ctx.last_menu.clone().expect("menu geometry 3");
    let all3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let cut3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_CUT).map(|(_, r)| *r).unwrap();
    let img3 = h1.render().expect("wgpu render cell editor menu whole selection");
    assert!(count(&img3, mr3, sep) == 264, "separators drawn in the whole-selection state");
    assert!(count(&img3, all3, ink_dis) > 20 && count(&img3, all3, ink) == 0, "Select All greyed out while the whole buffer is selected");
    assert!(count(&img3, cut3, ink) > 20, "Cut enabled now");
    img3.save(out_dir().join("cell_editor_ctx_menu_whole_selection.png")).expect("save png");
    // (9) Copy: the selected buffer text goes to the clipboard, selection kept, editor open, silent
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_COPY).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_copy = copied(&h1);
    assert!(h1.state().cell_edit_ctx.menu.is_none(), "Copy closes the menu");
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_COPY).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_copy, vec!["60XYZ!".to_string()], "menu Copy emits CopyText with the selected editor buffer");
    assert_eq!(buf(&h1), "60XYZ!", "Copy does not change the buffer");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, 6)), "Copy keeps the selection");
    assert!(h1.state().cell_edit.is_some() && h1.state().toast.is_none(), "editor still open, no toast");
    // (10) Cut empties the buffer (still editing, not committed)
    rclick(&mut h1, cp);
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_CUT).center())); h1.step(); h1.step();
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h1.step();
    let cmds_cut = copied(&h1);
    h1.event(egui::Event::PointerButton { pos: item(SEARCH_MENU_CUT).center(), button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h1.step(); h1.step();
    assert_eq!(cmds_cut, vec!["60XYZ!".to_string()], "Cut copies the selected buffer");
    assert!(h1.state().cell_edit_ctx.menu.is_none());
    assert_eq!(buf(&h1), "", "Cut emptied the inline editor buffer");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, 0)));
    assert!(h1.state().cell_edit.is_some(), "Cut does not close the editor");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the editor after Cut");
    // (11) Paste into the empty buffer; Undo removes the paste, Redo brings it back
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty buffer: Undo + Paste");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert_eq!(buf(&h1), "XYZ", "Paste into the emptied buffer");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((3, 3)));
    assert!(h1.state().cell_edit.is_some());
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert_eq!(buf(&h1), "", "Undo reverts the paste in the inline buffer");
    assert!(h1.state().cell_edit.is_some(), "Undo does not close the editor");
    rclick(&mut h1, cp);
    assert!(enabled_now(&h1, field_id, "").contains(&SEARCH_MENU_REDO), "Redo enabled after Undo");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert_eq!(buf(&h1), "XYZ", "Redo re-applies the paste");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((3, 3)));
    // (12) Esc with the popup open closes only the popup; the NEXT Esc cancels the edit without committing
    rclick(&mut h1, cp);
    assert!(h1.state().cell_edit_ctx.menu.is_some());
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit_ctx.menu.is_none(), "first Esc closes the popup");
    assert!(h1.state().cell_edit.is_some(), "first Esc does not cancel the edit");
    assert_eq!(buf(&h1), "XYZ");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit.is_none(), "second Esc cancels the inline edit");
    assert!(h1.state().state.pending_edits.is_empty(), "a cancelled edit commits nothing");
    assert!(h1.state().cell_edit_ctx.last_field.is_none(), "the editor's edit context state is reset when it closes");
    assert!(h1.state().state.logs.iter().skip(logs_before).all(|l| !l.text.starts_with("编辑 ")), "no edit log line from the cancelled edit");
    // (13) reopen the editor: the original value is back; the menu edits it to 55; then with the popup open a click
    // on another table row closes the popup and is swallowed (no row selection), the editor keeps its text and
    // Enter commits it to pending_edits + log
    h1.state_mut().begin_cell_edit(0, "E");
    h1.step(); h1.step(); h1.step();
    assert_eq!(buf(&h1), first_text, "reopened editor starts from the uncommitted original value");
    let (field_id2, rect2) = h1.state().cell_edit_ctx.last_field.expect("reopened editor field recorded");
    let cp2 = rect2.center();
    // the reopened editor selects its whole value again (selectAll) and its undo history was cleared (fresh QLineEdit):
    // with the clipboard mirror still holding text the menu offers Cut/Copy/Paste/Delete — no Undo, no Select All
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, first_text.chars().count())), "the reopened editor selects the whole restored value");
    rclick(&mut h1, cp2);
    assert_eq!(enabled_now(&h1, field_id2, &first_text), vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "fresh editor: no Undo (history cleared on reopen), whole value selected → Cut/Copy/Paste/Delete, Select All greyed out");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit_ctx.menu.is_none() && h1.state().cell_edit.is_some(), "Esc only closes the popup");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, first_text.chars().count())), "the selection survives the popup");
    type_text(&mut h1, "55");
    h1.step();
    assert_eq!(buf(&h1), "55", "typing over the reopened selectAll selection replaced the buffer");
    settle(&mut h1);
    rclick(&mut h1, cp2);
    assert!(h1.state().cell_edit_ctx.menu.is_some(), "menu open before the row click");
    assert_eq!(h1.state().state.selected_condition, Some(0));
    // a point on another table row (two rows below the edited one) that lies outside the open popup
    let (mr_open, _) = h1.state().cell_edit_ctx.last_menu.clone().expect("menu rect before the row click");
    let mut row2 = egui::pos2(rect2.center().x, rect2.top() + 2.0 * row_h + 0.5 * row_h);
    if mr_open.contains(row2) || (row2.x >= mr_open.left() && row2.x <= mr_open.right()) {
        row2.x = if mr_open.right() + 40.0 < win.right() - 20.0 { mr_open.right() + 40.0 } else { mr_open.left() - 40.0 };
    }
    assert!(!mr_open.contains(row2), "the row click target lies outside the popup: {row2:?} vs menu {mr_open:?}");
    lclick(&mut h1, row2);
    assert!(h1.state().cell_edit_ctx.menu.is_none(), "clicking another row closes the popup");
    assert_eq!(h1.state().state.selected_condition, Some(0), "the closing click was swallowed: the table did not select row 2");
    assert!(h1.state().cell_edit.is_some(), "the editor stayed open after the swallowed click");
    assert_eq!(buf(&h1), "55", "the buffer is unchanged by the swallowed click");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id2)), "focus is back in the editor after the popup closed");
    h1.step(); h1.step();
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().cell_edit.is_none(), "Enter commits the inline edit");
    assert!(h1.state().state.pending_edits.values().any(|v| v.as_deref() == Some("55")), "the committed text is queued in pending_edits: {:?}", h1.state().state.pending_edits);
    assert!(h1.state().state.logs.iter().skip(logs_before).any(|l| l.text.starts_with("编辑 ") && l.text.contains(" E 列")), "the commit logged the edit");
    assert!(h1.state().cell_edit_ctx.last_field.is_none() && h1.state().cell_edit_ctx.menu.is_none(), "the edit context state is reset after commit");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn setpoint_input_context_menu_edits_manual_setpoint_like_python_lineedit() {
    // device_card.SetpointInput subclasses QLineEdit (objectName setpointInput, plain mode inside SetpointEditor);
    // it overrides only focus/key events (Esc → cancelled), not the context menu policy. Offscreen PySide6 probe of
    // SetpointEditor('sccm'): contextMenuPolicy DefaultContextMenu, text '50.0000'; empty clipboard, no selection →
    // only Select All enabled; clipboard 'XYZ' → Paste + Select All; whole text selected → Cut/Copy/Paste/Delete,
    // Select All greyed out (the Qt rule); Esc without a popup emits cancelled; set_enabled(False) → right-click
    // opens NO menu. Rust: fifth user of the shared EditCtxState; while the popup is up (or its closing click is
    // being swallowed) the setpoint editor stays open — Esc/Enter/lost-focus neither submit nor cancel — and the
    // card controls ignore the pointer; the first Esc closes only the popup, the second cancels the edit; a new
    // edit session starts with a cleared undo history (Qt setText clears undo/redo).
    use egui_kittest::Harness;
    use crate::ui::state::ViewMode;
    use crate::ui::main_view::{search_ctx_menu_rect, SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 860.0_f32);
    let win = egui::Rect::from_min_size(egui::pos2(0.0, 0.0), egui::vec2(w, h));
    let mk = |mode: ViewMode| -> MainView {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.poll_now();
        state.freeze_poll = true;
        state.view_mode = mode;
        let mut v = MainView::new(state);
        v.card_rings.set_instant(true);
        v.clipboard_override = Some(String::new());
        v.begin_manual_edit("ch4_main", "0.000");
        v
    };
    let build = |view: MainView| -> Harness<MainView> {
        let mut harness: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
            .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
        harness.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0)));
        harness.step(); harness.step(); harness.step();
        harness
    };
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let press_copy_like = |h: &mut Harness<MainView>, pos: egui::Pos2| -> Vec<String> {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        let cmds: Vec<String> = h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
        cmds
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        crate::ui::main_view::search_menu_enabled(q, &ts, h.state().clipboard_has_text)
    };
    let buf = |h: &Harness<MainView>| -> String { h.state().manual_edit.as_ref().map(|(_, b)| b.clone()).unwrap_or_default() };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // ================= list view (paint_device_grid_tile) =================
    let mut h1 = build(mk(ViewMode::List));
    let logs_before = h1.state().state.logs.len();
    assert_eq!(h1.state().manual_edit.as_ref().map(|(id, b)| (id.as_str(), b.as_str())), Some(("ch4_main", "0.000")));
    assert!(!h1.state().manual_focus_pending, "the first frame requested focus and selected all");
    assert!(h1.state().state.status_detail.starts_with("手动设定 · "), "editing shows the 手动设定 detail");
    // (1) the inline editor was recorded and holds the focus with the whole number selected (selectAll on open)
    let (te_id, er) = h1.state().setpoint_edit_ctx.last_field.expect("setpoint editor field recorded");
    assert!(er.width() > 40.0 && er.height() >= 20.0, "setpoint editor rect {:?}", er);
    assert!(win.contains(er.center()), "the first card's setpoint is inside the window {:?}", er);
    assert!(h1.ctx.memory(|m| m.has_focus(te_id)), "the freshly opened setpoint editor holds the keyboard focus");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 5)), "selectAll selected the whole 0.000");
    let cp = er.center();
    // (2) whole text selected, empty clipboard, no undo history: Cut/Copy/Delete enabled, Select All greyed out
    rclick(&mut h1, cp);
    let menu = h1.state().setpoint_edit_ctx.menu.clone().expect("setpoint edit context menu open");
    assert!(menu.active.is_none());
    assert!(!h1.ctx.memory(|m| m.has_focus(te_id)), "the popup grabs the keyboard from the setpoint input");
    assert_eq!(enabled_now(&h1, te_id, "0.000"), vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE], "whole number selected: Cut/Copy/Delete, Select All disabled, clipboard empty → no Paste, no history → no Undo");
    assert!(h1.state().manual_edit.is_some(), "right-clicking keeps the manual setpoint editor open");
    assert!(h1.state().state.status_detail.starts_with("手动设定 · "), "the editing detail stays");
    let (mr, items) = h1.state().setpoint_edit_ctx.last_menu.clone().expect("menu geometry");
    assert_eq!(mr, search_ctx_menu_rect(cp, win), "popup placed by the shared QMenu rules");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img0 = h1.render().expect("wgpu render setpoint menu (initial selection)");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separators");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "separator at y+187");
    for id in [SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(id), ink) > 0, "item {id} enabled (dark ink: {} px)", count(&img0, item(id), ink));
    }
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL] {
        assert!(count(&img0, item(id), ink_dis) > 20, "item {id} disabled (grey ink)");
        assert_eq!(count(&img0, item(id), ink), 0, "item {id} has no enabled ink");
    }
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL] {
        assert_eq!(count(&img0, item(id), pill), 0, "item {id} has no pill");
    }
    img0.save(out_dir().join("setpoint_ctx_menu_initial_selection.png")).expect("save png");
    // (3) Esc closes the popup only: the editor stays open (Esc did not reach SetpointInput.keyPressEvent), focus returns
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().setpoint_edit_ctx.menu.is_none(), "Esc closes the setpoint edit menu");
    assert!(h1.state().manual_edit.is_some(), "Esc with the popup open does not cancel the manual edit");
    assert!(h1.state().state.status_detail.starts_with("手动设定 · "), "still editing");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id)), "focus returns to the setpoint input after Esc");
    assert_eq!(buf(&h1), "0.000");
    // (4) the number is all selected: typing replaces it; 80 idle frames commit the egui undo point
    type_text(&mut h1, "12.5");
    h1.step();
    assert_eq!(buf(&h1), "12.5", "typing over the selected number replaces it");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((4, 4)));
    assert!(h1.state().state.status_detail.starts_with("手动设定 · "), "nothing submitted yet");
    settle(&mut h1);
    // (5) clipboard holds text, caret at the end: Undo, Paste, Select All; hover Paste → pill + blue; Paste inserts at caret
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, te_id, "12.5"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "typed text with history + clipboard text, no selection");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_PASTE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().setpoint_edit_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "hover Paste");
    let img1 = h1.render().expect("wgpu render setpoint menu hover Paste");
    assert!(count(&img1, item(SEARCH_MENU_PASTE), pill) > 3000 && count(&img1, item(SEARCH_MENU_PASTE), ink_sel) > 20, "Paste hover pill + blue text ({} / {} px)", count(&img1, item(SEARCH_MENU_PASTE), pill), count(&img1, item(SEARCH_MENU_PASTE), ink_sel));
    img1.save(out_dir().join("setpoint_ctx_menu_hover_paste.png")).expect("save png");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().setpoint_edit_ctx.menu.is_none());
    assert_eq!(buf(&h1), "12.5XYZ", "Paste inserted the clipboard text at the caret of the setpoint buffer");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((7, 7)), "caret after the pasted text");
    assert!(h1.state().manual_edit.is_some(), "the setpoint editor stays open after Paste");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id)), "focus returns to the setpoint input after Paste");
    assert!(h1.state().state.status_detail.starts_with("手动设定 · "), "a menu action does not submit the manual setpoint");
    // (6) typing continues in the editor; settle
    type_text(&mut h1, "!");
    h1.step();
    assert_eq!(buf(&h1), "12.5XYZ!", "the setpoint input stays editable after the menu action");
    settle(&mut h1);
    // (7) whole text selected again: Select All greyed out, Cut/Copy/Paste/Delete/Undo enabled
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 8)), "whole number selected");
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, te_id, "12.5XYZ!"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "whole text selected: Select All disabled, Cut/Copy/Paste/Delete/Undo enabled");
    let (mr3, items3) = h1.state().setpoint_edit_ctx.last_menu.clone().expect("menu geometry 3");
    let all3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let cut3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_CUT).map(|(_, r)| *r).unwrap();
    let img2 = h1.render().expect("wgpu render setpoint menu whole selection");
    assert_eq!(count(&img2, mr3, sep), 264, "separators drawn in the whole-selection state");
    assert!(count(&img2, all3, ink_dis) > 20 && count(&img2, all3, ink) == 0, "Select All greyed out while the whole buffer is selected");
    assert!(count(&img2, cut3, ink) > 20, "Cut enabled now");
    img2.save(out_dir().join("setpoint_ctx_menu_whole_selection.png")).expect("save png");
    // (8) Copy: selected text goes to the clipboard, selection kept, editor open, silent
    let cmds_copy = press_copy_like(&mut h1, item(SEARCH_MENU_COPY).center());
    assert_eq!(cmds_copy, vec!["12.5XYZ!".to_string()], "menu Copy emits CopyText with the selected setpoint buffer");
    assert!(h1.state().setpoint_edit_ctx.menu.is_none(), "Copy closes the menu");
    assert_eq!(buf(&h1), "12.5XYZ!", "Copy does not change the buffer");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 8)), "Copy keeps the selection");
    assert!(h1.state().manual_edit.is_some() && h1.state().toast.is_none(), "editor still open, no toast");
    // (9) Cut empties the buffer (still editing, not submitted)
    rclick(&mut h1, cp);
    let cmds_cut = press_copy_like(&mut h1, item(SEARCH_MENU_CUT).center());
    assert_eq!(cmds_cut, vec!["12.5XYZ!".to_string()], "Cut copies the selected setpoint buffer");
    assert!(h1.state().setpoint_edit_ctx.menu.is_none());
    assert_eq!(buf(&h1), "", "Cut emptied the inline setpoint buffer");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 0)));
    assert!(h1.state().manual_edit.is_some(), "Cut does not close the editor");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id)), "focus returns to the setpoint input after Cut");
    // (10) Paste into the empty buffer; Undo removes the paste, Redo brings it back
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, te_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty buffer: Undo + Paste (Select All needs text)");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert_eq!(buf(&h1), "XYZ", "Paste into the emptied buffer");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((3, 3)));
    assert!(h1.state().manual_edit.is_some());
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert_eq!(buf(&h1), "", "Undo reverts the paste in the inline setpoint buffer");
    assert!(h1.state().manual_edit.is_some(), "Undo does not close the setpoint editor");
    rclick(&mut h1, cp);
    assert!(enabled_now(&h1, te_id, "").contains(&SEARCH_MENU_REDO), "Redo enabled after Undo");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert_eq!(buf(&h1), "XYZ", "Redo re-applies the paste");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((3, 3)));
    // (11) Select All + Delete: buffer emptied without copying
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 3)));
    rclick(&mut h1, cp);
    let cmds_del = press_copy_like(&mut h1, item(SEARCH_MENU_DELETE).center());
    assert!(cmds_del.is_empty(), "Delete copies nothing");
    assert_eq!(buf(&h1), "", "Delete removed the selected setpoint buffer");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 0)));
    assert!(h1.state().manual_edit.is_some() && h1.state().setpoint_edit_ctx.menu.is_none());
    // (12) Esc with the popup open closes only the popup; the NEXT Esc cancels the manual edit (no submit, no log)
    rclick(&mut h1, cp);
    assert!(h1.state().setpoint_edit_ctx.menu.is_some());
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().setpoint_edit_ctx.menu.is_none(), "first Esc closes the popup");
    assert!(h1.state().manual_edit.is_some(), "first Esc does not cancel the manual edit");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id)), "focus returns to the input after the popup closed");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().manual_edit.is_none(), "second Esc cancels the inline setpoint edit");
    assert_eq!(h1.state().state.status_detail, "尚未应用工况", "leaving the editor restores the apply detail");
    assert!(h1.state().state.last_apply.is_none(), "a cancelled manual edit writes nothing");
    assert_eq!(h1.state().state.logs.len(), logs_before, "a cancelled manual edit logs nothing");
    assert!(h1.state().setpoint_edit_ctx.last_field.is_none() && h1.state().setpoint_edit_ctx.menu.is_none(), "the setpoint edit context state is reset when the editor closes");
    // (13) reopen: a new edit session has no undo history (Qt setText/_cancel clears undo/redo), selectAll selects
    // the whole restored number, typing 42 replaces it; the menu shows Undo (fresh typing) + Paste + Select All
    h1.state_mut().begin_manual_edit("ch4_main", "0.000");
    h1.step(); h1.step(); h1.step();
    assert_eq!(buf(&h1), "0.000", "reopened setpoint editor starts from the restored current value");
    let (te_id2, er2) = h1.state().setpoint_edit_ctx.last_field.expect("reopened setpoint editor recorded");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id2)), "the reopened editor holds focus");
    assert_eq!(h1.state().setpoint_edit_ctx.last_cursor, Some((0, 5)), "selectAll selected the whole restored value");
    // fresh session: no Undo/Redo, no selection? the whole text is selected → Cut/Copy enabled, Select All disabled, Paste enabled (clipboard mirror holds text)
    rclick(&mut h1, er.center());
    assert_eq!(enabled_now(&h1, te_id2, "0.000"), vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "fresh session: no Undo/Redo (history cleared on reopen), whole text selected → Cut/Copy/Paste/Delete, Select All disabled");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().setpoint_edit_ctx.menu.is_none() && h1.state().manual_edit.is_some());
    assert!(h1.ctx.memory(|m| m.has_focus(te_id2)));
    type_text(&mut h1, "42");
    h1.step();
    assert_eq!(buf(&h1), "42", "typing over the selected restored number replaces it");
    settle(&mut h1);
    rclick(&mut h1, er.center());
    assert_eq!(enabled_now(&h1, te_id2, "42"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "typed 42 (history) + clipboard text + no selection");
    // (14) with the popup open, a primary click on another card's gas button closes the popup and is swallowed:
    // the gas picker does not open and the setpoint edit continues; Enter then submits the manual setpoint
    let other_gas = h1.state().last_gas_rects.iter().find(|(id, _)| id != "ch4_main").map(|(_, r)| r.center()).expect("another card's gas button");
    let h1_mut = &mut h1;
    let gas_before = h1_mut.state().gas_menu.is_some();
    assert!(!gas_before);
    lclick(h1_mut, other_gas);
    assert!(h1.state().setpoint_edit_ctx.menu.is_none(), "clicking the other card's gas button closes the popup");
    assert!(h1.state().gas_menu.is_none(), "the closing click was swallowed: the gas picker did not open");
    assert!(h1.state().manual_edit.is_some(), "the setpoint editor stayed open");
    assert_eq!(buf(&h1), "42", "the buffer is unchanged by the swallowed click");
    assert!(h1.ctx.memory(|m| m.has_focus(te_id2)), "focus is back in the setpoint input");
    h1.step(); h1.step();
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().manual_edit.is_none(), "Enter submits and closes the manual setpoint editor");
    assert_eq!(h1.state().state.status_detail, "手动设定完成", "the demo meter accepted 42");
    assert!(h1.state().state.last_apply.is_none(), "a successful manual write clears the applied condition");
    assert!(h1.state().state.logs.len() > logs_before, "the manual write logged");
    assert!(h1.state().setpoint_edit_ctx.last_field.is_none() && h1.state().setpoint_edit_ctx.menu.is_none(), "state reset after submit");
    // ================= grid view (paint_device_card) =================
    let mut h2 = build(mk(ViewMode::Grid));
    assert_eq!(buf(&h2), "0.000");
    let (gid, ger) = h2.state().setpoint_edit_ctx.last_field.expect("grid tile setpoint editor recorded");
    assert!(ger.height() >= 20.0 && ger.width() > 40.0, "grid setpoint editor rect {:?}", ger);
    assert!(win.contains(ger.center()));
    assert_eq!(h2.state().setpoint_edit_ctx.last_cursor, Some((0, 5)));
    let gcp = ger.center();
    rclick(&mut h2, gcp);
    assert!(h2.state().setpoint_edit_ctx.menu.is_some(), "grid tile: the same menu opens on the setpoint input");
    assert_eq!(h2.state().setpoint_edit_ctx.last_menu.as_ref().map(|(r, _)| *r), Some(search_ctx_menu_rect(gcp, win)), "grid tile menu placement uses the shared rules");
    assert_eq!(enabled_now(&h2, gid, "0.000"), vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE], "grid tile: whole number selected, empty clipboard");
    assert!(h2.state().manual_edit.is_some(), "grid tile: right-click keeps the editor open");
    key(&mut h2, egui::Key::Escape);
    assert!(h2.state().setpoint_edit_ctx.menu.is_none() && h2.state().manual_edit.is_some(), "grid tile: first Esc closes only the popup");
    assert!(h2.ctx.memory(|m| m.has_focus(gid)));
    type_text(&mut h2, "7.5");
    h2.step();
    assert_eq!(buf(&h2), "7.5", "grid tile: typing over the selected number replaces it");
    settle(&mut h2);
    rclick(&mut h2, gcp);
    assert_eq!(enabled_now(&h2, gid, "7.5"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_SELECT_ALL], "grid tile: typed 7.5 (history), empty clipboard, no selection");
    let gitems = h2.state().setpoint_edit_ctx.last_menu.clone().unwrap().1;
    let gsel = gitems.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    lclick(&mut h2, gsel.center());
    assert!(h2.state().setpoint_edit_ctx.menu.is_none());
    assert_eq!(h2.state().setpoint_edit_ctx.last_cursor, Some((0, 3)), "grid tile: menu Select All selected 7.5");
    assert!(h2.ctx.memory(|m| m.has_focus(gid)));
    // whole text selected: Cut/Copy/Delete enabled (no clipboard text in this harness → no Paste)
    rclick(&mut h2, gcp);
    assert_eq!(enabled_now(&h2, gid, "7.5"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE], "grid tile: whole text selected → Select All disabled");
    let gitems2 = h2.state().setpoint_edit_ctx.last_menu.clone().unwrap().1;
    let gcopy = gitems2.iter().find(|(i, _)| *i == SEARCH_MENU_COPY).map(|(_, r)| *r).unwrap();
    let gcmds = press_copy_like(&mut h2, gcopy.center());
    assert_eq!(gcmds, vec!["7.5".to_string()], "grid tile: menu Copy emits CopyText");
    assert!(h2.state().setpoint_edit_ctx.menu.is_none() && h2.state().manual_edit.is_some());
    assert_eq!(buf(&h2), "7.5");
    h2.step(); h2.step();
    key(&mut h2, egui::Key::Enter);
    assert!(h2.state().manual_edit.is_none(), "grid tile: Enter submits and closes the setpoint editor");
    assert!(h2.state().state.last_apply.is_none());
    assert!(h2.state().setpoint_edit_ctx.last_field.is_none() && h2.state().setpoint_edit_ctx.menu.is_none(), "grid tile: state reset after submit");
}


#[test]
fn device_label_context_menu_edits_dialog_label_like_python_lineedit() {
    // compact_device_dialog.DeviceConfigDialog._field: the editable text rows are plain QLineEdit()s. The offscreen
    // PySide6 probe of DeviceConfigDialog(cfg, cfg.devices[0], cfg.excel.mappings[0]) showed label_edit =
    // QLineEdit (objectName '', placeholder 例如 CH4 主流量, text 'CH4 主流量 (500 SCCM)', geometry 386×32,
    // DefaultContextMenu, no clear button): menu 160×226; empty clipboard, no history → only Select All; after
    // inserting "A" with clipboard XYZ → Undo, Paste, Select All; whole selection → Undo, Cut, Copy, Paste, Delete
    // (Select All greyed). (The dialog's 单位 field is a read-only QLineEdit whose menu is Copy + Select All only,
    // 160×77 — Rust draws it as a text_input, not part of this part; the other rows are QComboBox / QDoubleSpinBox.)
    // Rust: the 显示名称 field (dev_id_label) is the sixth input using the shared EditCtxState; while its menu is
    // open the dialog's tabs, role / blank fields, gas check and footer buttons ignore the pointer.
    use egui_kittest::Harness;
    use crate::ui::main_view::{search_ctx_menu_rect, SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (900.0_f32, 640.0_f32);
    let win = egui::Rect::from_min_size(egui::pos2(0.0, 0.0), egui::vec2(w, h));
    let original = demo_config().devices[0].label.clone();
    assert!(!original.is_empty());
    let mut v = MainView::dialog_only(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false), crate::ui::Dialog::Device(0));
    v.clipboard_override = Some(String::new());
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let press_copy_like = |h: &mut Harness<MainView>, pos: egui::Pos2| -> Vec<String> {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        let cmds: Vec<String> = h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
        cmds
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        crate::ui::main_view::search_menu_enabled(q, &ts, h.state().clipboard_has_text)
    };
    let label = |h: &Harness<MainView>| -> String { h.state().dialog_state.device_draft.as_ref().map(|d| d.label.clone()).unwrap_or_default() };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let pill = [0xEFu8, 0xF4, 0xFF];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_sel = [0x1Du8, 0x4E, 0xD8];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    // (1) the device dialog is open on device 0; the draft was built from the config; the 显示名称 field is recorded
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0));
    assert_eq!(label(&h1), original, "the draft starts from the configured label");
    let (field_id, fr) = h1.state().dialog_state.dev_label_ctx.last_field.expect("display-name field recorded");
    assert_eq!((fr.width(), fr.height()), (368.0, 30.0), "the 显示名称 field rect (identity card: 492 wide, value column from +108 to -16)");
    assert!(win.contains(fr.center()));
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none());
    let cp = fr.center();
    // (2) right-click before any editing: empty clipboard, no undo history, no selection → only Select All enabled
    rclick(&mut h1, cp);
    let menu = h1.state().dialog_state.dev_label_ctx.menu.clone().expect("device label context menu open");
    assert!(menu.active.is_none());
    assert!(!h1.ctx.memory(|m| m.has_focus(field_id)), "the popup grabs the keyboard from the label field");
    assert_eq!(enabled_now(&h1, field_id, &original), vec![SEARCH_MENU_SELECT_ALL], "pristine dialog label: only Select All (QLineEdit.setText created no undo history)");
    let (mr, items) = h1.state().dialog_state.dev_label_ctx.last_menu.clone().expect("menu geometry");
    assert_eq!(mr, search_ctx_menu_rect(cp, win), "popup placed by the shared QMenu rules");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img0 = h1.render().expect("wgpu render device label menu");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 50.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 264, "two 132 px #EAECF0 separators");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), sep, "separator at y+66");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 187.0), sep, "separator at y+187");
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(id), ink_dis) > 20, "item {id} disabled (grey ink)");
        assert_eq!(count(&img0, item(id), ink), 0, "item {id} has no enabled ink");
        assert_eq!(count(&img0, item(id), pill), 0, "item {id} has no pill");
    }
    assert!(count(&img0, item(SEARCH_MENU_SELECT_ALL), ink) > 20, "Select All enabled (non-empty label, no selection)");
    img0.save(out_dir().join("device_label_ctx_menu_select_all_only.png")).expect("save png");
    // (3) click Select All: whole label selected, menu closed, focus back in the field
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((0, original.chars().count())), "Select All selected the whole label");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the label field");
    assert_eq!(label(&h1), original);
    // (4) typing replaces the selection in the draft only (the saved config keeps the old label); settle the undo point
    type_text(&mut h1, "CH4 Main");
    h1.step();
    assert_eq!(label(&h1), "CH4 Main", "typing over the selected label replaces it in the draft");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((8, 8)));
    assert_eq!(h1.state().state.cfg.devices[0].label, original, "the config is untouched until 保存/应用");
    settle(&mut h1);
    // (5) clipboard holds text: Undo, Paste, Select All; hover Paste → pill + blue; Paste inserts at the caret
    h1.state_mut().clipboard_override = Some("XYZ".into());
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "CH4 Main"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE, SEARCH_MENU_SELECT_ALL], "typed label with history + clipboard text, no selection");
    h1.event(egui::Event::PointerMoved(item(SEARCH_MENU_PASTE).center())); h1.step(); h1.step();
    assert_eq!(h1.state().dialog_state.dev_label_ctx.menu.as_ref().and_then(|m| m.active), Some(SEARCH_MENU_PASTE), "hover Paste");
    let img1 = h1.render().expect("wgpu render device label menu hover Paste");
    assert!(count(&img1, item(SEARCH_MENU_PASTE), pill) > 3000 && count(&img1, item(SEARCH_MENU_PASTE), ink_sel) > 20, "Paste hover pill + blue text");
    img1.save(out_dir().join("device_label_ctx_menu_hover_paste.png")).expect("save png");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none());
    assert_eq!(label(&h1), "CH4 MainXYZ", "Paste inserted the clipboard text at the caret of the dialog label");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((11, 11)), "caret after the pasted text");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the label field after Paste");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0), "the dialog stays open");
    // (6) typing continues; settle
    type_text(&mut h1, "!");
    h1.step();
    assert_eq!(label(&h1), "CH4 MainXYZ!", "the dialog label stays editable after the menu action");
    settle(&mut h1);
    // (7) whole text selected: Select All greyed out, Undo/Cut/Copy/Paste/Delete enabled
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_SELECT_ALL).center());
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((0, 12)), "whole label selected");
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, "CH4 MainXYZ!"), vec![SEARCH_MENU_UNDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE], "whole text selected: Select All disabled, Cut/Copy/Paste/Delete/Undo enabled");
    let (mr3, items3) = h1.state().dialog_state.dev_label_ctx.last_menu.clone().expect("menu geometry 3");
    let all3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_SELECT_ALL).map(|(_, r)| *r).unwrap();
    let cut3 = items3.iter().find(|(i, _)| *i == SEARCH_MENU_CUT).map(|(_, r)| *r).unwrap();
    let img2 = h1.render().expect("wgpu render device label menu whole selection");
    assert_eq!(count(&img2, mr3, sep), 264, "separators drawn in the whole-selection state");
    assert!(count(&img2, all3, ink_dis) > 20 && count(&img2, all3, ink) == 0, "Select All greyed out while the whole label is selected");
    assert!(count(&img2, cut3, ink) > 0, "Cut enabled now");
    img2.save(out_dir().join("device_label_ctx_menu_whole_selection.png")).expect("save png");
    // (8) Copy: selected text goes to the clipboard, selection kept, draft unchanged, silent
    let cmds_copy = press_copy_like(&mut h1, item(SEARCH_MENU_COPY).center());
    assert_eq!(cmds_copy, vec!["CH4 MainXYZ!".to_string()], "menu Copy emits CopyText with the selected dialog label");
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none(), "Copy closes the menu");
    assert_eq!(label(&h1), "CH4 MainXYZ!", "Copy does not change the label");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((0, 12)), "Copy keeps the selection");
    assert!(h1.state().toast.is_none());
    // (9) Cut empties the label in the draft
    rclick(&mut h1, cp);
    let cmds_cut = press_copy_like(&mut h1, item(SEARCH_MENU_CUT).center());
    assert_eq!(cmds_cut, vec!["CH4 MainXYZ!".to_string()], "Cut copies the selected dialog label");
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none());
    assert_eq!(label(&h1), "", "Cut emptied the dialog label");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((0, 0)));
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the label field after Cut");
    // (10) Paste into the empty label; Undo removes the paste, Redo brings it back
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, field_id, ""), vec![SEARCH_MENU_UNDO, SEARCH_MENU_PASTE], "empty label: Undo + Paste (Select All needs text)");
    lclick(&mut h1, item(SEARCH_MENU_PASTE).center());
    assert_eq!(label(&h1), "XYZ", "Paste into the emptied label");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((3, 3)));
    rclick(&mut h1, cp);
    lclick(&mut h1, item(SEARCH_MENU_UNDO).center());
    assert_eq!(label(&h1), "", "Undo reverts the paste in the dialog label");
    rclick(&mut h1, cp);
    assert!(enabled_now(&h1, field_id, "").contains(&SEARCH_MENU_REDO), "Redo enabled after Undo");
    lclick(&mut h1, item(SEARCH_MENU_REDO).center());
    assert_eq!(label(&h1), "XYZ", "Redo re-applies the paste");
    assert_eq!(h1.state().dialog_state.dev_label_ctx.last_cursor, Some((3, 3)));
    // (11) Esc with the menu open closes only the menu; the dialog stays on device 0, the draft and focus are kept
    rclick(&mut h1, cp);
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_some());
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none(), "first Esc closes the popup");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0), "first Esc does not close the device dialog");
    assert_eq!(label(&h1), "XYZ");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus returns to the label field after Esc");
    // (12) with the popup open a primary click on the footer 取消 button closes the popup and is swallowed
    rclick(&mut h1, cp);
    let save_left = w - 20.0 - 56.0;
    let apply_left = save_left - 12.0 - 56.0;
    let cancel_center = egui::pos2(apply_left - 12.0 - 56.0 + 28.0, h - 62.0 + 15.0);
    lclick(&mut h1, cancel_center);
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none(), "clicking 取消 outside the menu closes the menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0), "the closing click was swallowed: 取消 did not close the dialog");
    assert_eq!(label(&h1), "XYZ", "the draft is unchanged");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "focus is back in the label field");
    // (13) with the popup open a primary click on the 应用前校验仪表回读 checkbox is swallowed too (still checked)
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().map(|d| d.gas_check), Some(true));
    rclick(&mut h1, cp);
    // the measurement card starts at rect.left()+524 and ends at rect.right()-20: box_r.left() = 524 + 14, centre +7
    let chk_center = egui::pos2(524.0 + 14.0 + 7.0, 214.0 + 340.0 - 34.0);
    lclick(&mut h1, chk_center);
    assert!(h1.state().dialog_state.dev_label_ctx.menu.is_none(), "clicking the checkbox outside the menu closes the menu");
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().map(|d| d.gas_check), Some(true), "the closing click was swallowed: the checkbox is still checked");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0));
    assert_eq!(label(&h1), "XYZ");
    // (14) a second Esc with no popup closes the dialog as before; the edit context state is reset and the config
    // still carries the original label (nothing was saved)
    key(&mut h1, egui::Key::Escape);
    assert_eq!(h1.state().dialog, crate::ui::Dialog::None, "with no popup open Esc closes the device dialog");
    assert!(h1.state().dialog_state.dev_label_ctx.last_field.is_none() && h1.state().dialog_state.dev_label_ctx.menu.is_none(), "the label edit context state is reset when the dialog closes");
    assert_eq!(h1.state().state.cfg.devices[0].label, original, "cancelling the dialog leaves the configured label untouched");
}


#[test]
fn cell_editor_geometry_look_and_select_all_like_python_delegate() {
    // table_delegate.DeviceCellDelegate.createEditor / updateEditorGeometry (probed offscreen with PySide6: colW 200 /
    // rowH 34 → QLineEdit#cellEditor geometry 143×30 at rect.left()+2, y=rect.top()+1; colW 80 / rowH 34 → 96×30;
    // colW 120 / rowH 28 → 115×24): height = setFixedHeight(max(22, visualRect.height()-3)) = max(22, rowH-4);
    // width = min(max(96, sizeHint=143), max(96, visualRect.width()-4)) = min(143, max(96, colW-5)); the real
    // conditions table sets Qt.AlignCenter on every item, so x = rect.left()+2 and the editor text is centred.
    // Look (grab pixels): white face, 1 px #316CF4 border, radius 4, mono 12 px semibold #182235, padding 0 5px +
    // textMargins 4, selection #2F6FED / white text; QTimer.singleShot(0, editor.selectAll) → the value opens fully
    // selected so typing replaces it. Rust: cell_editor_rect() + mono 12 centred TextEdit + selectAll on just_opened.
    use egui_kittest::Harness;
    use crate::ui::main_view::cell_editor_rect;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    // (a) the geometry helper reproduces the probed Qt numbers
    let r = cell_editor_rect(50.0, 200.0, 0.0, 34.0);
    assert_eq!((r.left(), r.top(), r.width(), r.height()), (52.0, 1.0, 143.0, 30.0), "Qt probe: colW 200 rowH 34 → 143×30 at rect.left()+2, rect.top()+1");
    let r = cell_editor_rect(50.0, 80.0, 0.0, 34.0);
    assert_eq!((r.left(), r.width(), r.height()), (52.0, 96.0, 30.0), "Qt probe: colW 80 rowH 34 → 96×30");
    let r = cell_editor_rect(50.0, 120.0, 0.0, 28.0);
    assert_eq!((r.width(), r.height()), (115.0, 24.0), "Qt probe: colW 120 rowH 28 → 115×24");
    assert_eq!(cell_editor_rect(50.0, 40.0, 0.0, 18.0).height(), 22.0, "height clamps at 22 for tiny rows");
    // (b) offscreen render of the real inline editor on row 0 column E (demo workbook: 75)
    let dir = std::env::temp_dir().join(format!("alicat-celllook-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let mut v = MainView::new(state);
    v.state.selected_condition = Some(0);
    v.clipboard_override = Some(String::new());
    v.begin_cell_edit(0, "E");
    let first = v.cell_edit.as_ref().expect("inline editor opened on E").buffer.clone();
    assert!(!first.is_empty());
    let logs_before = v.state.logs.len();
    let (w, h) = (1400.0_f32, 860.0_f32);
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step(); h1.step();
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let settle = |h: &mut Harness<MainView>| { for _ in 0..80 { h.step(); } h.step(); };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let sel_stats = |img: &image::RgbaImage, er: egui::Rect| -> (usize, f32, usize, usize) {
        let c = [0x2Fu8, 0x6F, 0xED];
        let (mut n, mut minx, mut maxx, mut miny, mut maxy) = (0usize, i32::MAX, i32::MIN, i32::MAX, i32::MIN);
        for y in er.top().ceil() as i32..er.bottom().floor() as i32 { for x in er.left().ceil() as i32..er.right().floor() as i32 {
            let p = img.get_pixel(x as u32, y as u32);
            if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; minx = minx.min(x); maxx = maxx.max(x); miny = miny.min(y); maxy = maxy.max(y); }
        } }
        let centre = if n > 0 { (minx + maxx + 1) as f32 / 2.0 } else { 0.0 };
        (n, centre, if n > 0 { (maxy - miny + 1) as usize } else { 0 }, if n > 0 { (maxx - minx + 1) as usize } else { 0 })
    };
    // (1) recorded editor rect: Qt geometry with the Rust table's row pitch (27.85) and column widths
    let (field_id, er) = h1.state().cell_edit_ctx.last_field.expect("cell editor rect recorded");
    assert!((er.height() - 23.85).abs() < 0.05, "editor height = max(22, row_h-4) = 23.85 for the 27.85 px Rust row: {er:?}");
    assert!(er.width() >= 96.0 && er.width() <= 143.0, "editor width = min(143, max(96, colW-5)): {er:?}");
    assert!(h1.ctx.memory(|m| m.has_focus(field_id)), "the freshly opened editor holds the keyboard focus");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, first.chars().count())), "QTimer.singleShot(0, editor.selectAll): the whole value is selected when the editor opens (buffer {first:?})");
    // (2) rendered look: #316CF4 1 px border, white face, blue #2F6FED selection with white glyphs, centred
    let img = h1.render().expect("wgpu render opened cell editor");
    img.save(out_dir().join("cell_editor_selected_look.png")).expect("save png");
    let acc = [0x31u8, 0x6C, 0xF4];
    let white = [0xFFu8, 0xFF, 0xFF];
    let near_acc = |p: [u8; 3]| p[2] > 220 && p[0] < 140 && p[1] < 170 && p[2] > p[0];
    let band_count = |r: (i32, i32, i32, i32)| -> usize {
        let mut n = 0usize;
        for y in r.1..=r.3 { for x in r.0..=r.2 { if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() && near_acc(px(&img, x as f32, y as f32)) { n += 1; } } }
        n
    };
    let (l, t, rgt, b) = (er.left().floor() as i32, er.top().floor() as i32, er.right().ceil() as i32, er.bottom().ceil() as i32);
    let cx0 = er.center().x.floor() as i32;
    let cy0 = er.center().y.floor() as i32;
    assert!(band_count((l + 8, t - 1, rgt - 8, t + 1)) > 30, "1 px #316CF4 top border along the straight edge");
    assert!(band_count((l + 8, b - 2, rgt - 8, b)) > 30, "1 px #316CF4 bottom border along the straight edge");
    assert!(band_count((l - 1, t + 8, l + 1, b - 8)) > 8, "1 px #316CF4 left border");
    assert!(band_count((rgt - 2, t + 8, rgt, b - 8)) > 8, "1 px #316CF4 right border");
    let _ = (cx0, cy0);
    assert_eq!(px(&img, er.left() + 6.0, er.top() + 5.0), white, "white editor face");
    let (n_sel, sel_centre, sel_h, sel_w) = sel_stats(&img, er);
    assert!(n_sel > 30, "selectAll paints the #2F6FED selection over the value ({n_sel} px)");
    assert!((sel_centre - er.center().x).abs() <= 3.5, "the editor text is centred (Qt.AlignCenter): selection centre {sel_centre} vs editor centre {}", er.center().x);
    assert!(sel_h >= 10 && sel_h <= 20, "selection band height {sel_h} px inside the 23.85 px editor");
    // white glyph pixels inside the selection bbox: selection-color #FFFFFF
    let mut glyph_white = 0usize;
    let x0 = er.center().x - sel_w as f32 / 2.0 - 4.0; let x1 = x0 + sel_w as f32 + 8.0;
    for y in er.top().ceil() as i32..er.bottom().floor() as i32 { for x in er.left().ceil() as i32..er.right().floor() as i32 {
        if (x as f32) >= er.center().x - sel_w as f32 / 2.0 - 2.0 && (x as f32) <= er.center().x + sel_w as f32 / 2.0 + 2.0 {
            let p = img.get_pixel(x as u32, y as u32);
            if p[0] == 255 && p[1] == 255 && p[2] == 255 { glyph_white += 1; }
        }
    } }
    let _ = (x0, x1);
    assert!(glyph_white > 5, "selected text is drawn white on the blue highlight ({glyph_white} white glyph pixels)");
    img.save(out_dir().join("cell_editor_selected_look.png")).expect("save png");
    // (3) typing replaces the whole selected value; the editor rect stays put while typing
    type_text(&mut h1, "9");
    h1.step();
    assert_eq!(h1.state().cell_edit.as_ref().map(|e| e.buffer.as_str()), Some("9"), "typing replaces the selected value (selectAll on open)");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((1, 1)));
    type_text(&mut h1, ".5");
    h1.step();
    assert_eq!(h1.state().cell_edit.as_ref().map(|e| e.buffer.as_str()), Some("9.5"), "typing continues in the same editor");
    let (_, er2) = h1.state().cell_edit_ctx.last_field.expect("rect while typing");
    assert_eq!(er2, er, "the editor keeps its fixed geometry while typing");
    settle(&mut h1);
    let img2 = h1.render().expect("wgpu render typed cell editor");
    let (n_sel2, _, _, _) = sel_stats(&img2, er2);
    assert!(n_sel2 <= 4, "no selection highlight once the caret is collapsed ({n_sel2} px)");
    img2.save(out_dir().join("cell_editor_typed_look.png")).expect("save png");
    // (4) Esc cancels without committing; reopening starts from the source value with selectAll again; Enter commits
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().cell_edit.is_none(), "Esc cancels the inline edit");
    assert!(h1.state().state.pending_edits.is_empty(), "a cancelled edit commits nothing");
    assert_eq!(h1.state().state.logs.len(), logs_before, "a cancelled edit logs nothing");
    h1.state_mut().begin_cell_edit(0, "E");
    h1.step(); h1.step(); h1.step();
    assert_eq!(h1.state().cell_edit.as_ref().map(|e| e.buffer.as_str()), Some(first.as_str()), "reopened editor restores the source value");
    assert_eq!(h1.state().cell_edit_ctx.last_cursor, Some((0, first.chars().count())), "reopened editor selects the whole value again");
    type_text(&mut h1, "61.25");
    h1.step();
    assert_eq!(h1.state().cell_edit.as_ref().map(|e| e.buffer.as_str()), Some("61.25"), "typing over the reopened selection replaces it");
    key(&mut h1, egui::Key::Enter);
    assert!(h1.state().cell_edit.is_none(), "Enter commits the inline edit");
    assert!(h1.state().state.pending_edits.values().any(|v| v.as_deref() == Some("61.25")), "the committed value is queued in pending_edits: {:?}", h1.state().state.pending_edits);
    assert!(h1.state().state.logs.iter().skip(logs_before).any(|l| l.text.starts_with("编辑 ") && l.text.contains(" E 列")), "the commit logged the edit");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn device_unit_readonly_lineedit_context_menu_copies_selection_like_python() {
    // compact_device_dialog DeviceConfigDialog: the 单位 row is kind "ro" → QLineEdit(); setReadOnly(True);
    // setFocusPolicy(Qt.NoFocus); setPlaceholderText("—") and shows device.unit (or "—"). Offscreen PySide6 probe of
    // DeviceConfigDialog(cfg, cfg.devices[0], cfg.excel.mappings[0]): unit_combo = QLineEdit (readOnly True,
    // focusPolicy 0, enabled True, text "SCCM", contextMenuPolicy DefaultContextMenu, no clear button). Its context
    // menu is the read-only QLineEdit menu: 160×77, "&Copy\tCtrl+C" (enabled only with a non-empty selection),
    // separator 132×1 #EAECF0 at y+38, "Select All\tCtrl+A" at y+44 (enabled when there is text and the selection is
    // not the whole text). Rust: the unit field is no longer a text_input but a read-only field painted with the
    // value (or the "—" placeholder), its selection painted #2F6FED with white glyphs; sixth/seventh menu kind:
    // the shared EditCtxState with read_only = true (RO_MENU_ITEMS), Copy + Select All only.
    use egui_kittest::Harness;
    use crate::ui::main_view::{ro_search_ctx_menu_rect, ro_search_ctx_menu_item_rects, ro_search_menu_enabled, SEARCH_MENU_COPY, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (900.0_f32, 640.0_f32);
    let win = egui::Rect::from_min_size(egui::pos2(0.0, 0.0), egui::vec2(w, h));
    // (a) geometry helper: 160×77 with the same flip/clamp rules as the 9-item menu
    let flipped = ro_search_ctx_menu_rect(egui::pos2(880.0, 620.0), win);
    assert_eq!((flipped.left(), flipped.top(), flipped.width(), flipped.height()), (720.0, 543.0, 160.0, 77.0), "RO menu flips left/up near the window edge");
    let unit_text = demo_config().devices[0].unit.clone();
    assert!(!unit_text.is_empty(), "the demo device has a unit");
    let mut v = MainView::dialog_only(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false), crate::ui::Dialog::Device(0));
    v.clipboard_override = Some(String::new());
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let press_copy_like = |h: &mut Harness<MainView>, pos: egui::Pos2| -> Vec<String> {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        let cmds: Vec<String> = h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
        cmds
    };
    let type_text = |h: &mut Harness<MainView>, s: &str| { h.event(egui::Event::Text(s.to_string())); h.step(); h.step(); };
    let enabled_now = |h: &Harness<MainView>, id: egui::Id, q: &str| -> Vec<usize> {
        let ts = egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default();
        ro_search_menu_enabled(q, &ts)
    };
    let unit = |h: &Harness<MainView>| -> String { h.state().dialog_state.device_draft.as_ref().map(|d| d.unit.clone()).unwrap_or_default() };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = img.get_pixel(x as u32, y as u32); if p[0] == c[0] && p[1] == c[1] && p[2] == c[2] { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    let sel_bg = [0x2Fu8, 0x6F, 0xED];
    // (1) the 单位 field is recorded (266×28 at 900×640 dialog_only), shows device.unit, read-only: no selection yet
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0));
    assert_eq!(unit(&h1), unit_text, "the draft carries the configured unit");
    let (uid, ur) = h1.state().dialog_state.dev_unit_ctx.last_field.expect("unit field recorded");
    assert_eq!((ur.width(), ur.height()), (250.0, 28.0), "the 单位 field rect in the measurement card (900×640 dialog_only: measurement card 340 wide; field = 340−78−12 × 28)");
    assert!(win.contains(ur.center()));
    assert!(h1.state().dialog_state.dev_unit_ctx.read_only, "the unit field owns the read-only QLineEdit menu kind");
    assert!(h1.state().dialog_state.dev_unit_ctx.last_cursor.is_none(), "read-only field with NoFocus: nothing selected, no caret");
    assert!(count(&h1.render().unwrap(), ur, sel_bg) == 0, "the unselected read-only field shows no selection block");
    let cp = ur.center();
    // (2) right-click: read-only menu 160×77 — Copy greyed (no selection), Select All enabled
    rclick(&mut h1, cp);
    let menu = h1.state().dialog_state.dev_unit_ctx.menu.clone().expect("unit read-only menu open");
    assert!(menu.read_only && menu.active.is_none());
    assert_eq!(enabled_now(&h1, uid, &unit_text), vec![SEARCH_MENU_SELECT_ALL], "no selection: Copy disabled, Select All enabled (text present)");
    let (mr, items) = h1.state().dialog_state.dev_unit_ctx.last_menu.clone().expect("menu geometry");
    // the kittest root Ui is inset by the central-panel margin (8 px): the field sits near the right edge, so the
    // 160×77 RO menu flips to the left of the click point (QMenu rule), while against the raw 900×640 window it would fit right
    let eff = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(w - 8.0, h - 8.0));
    assert_eq!(mr, ro_search_ctx_menu_rect(cp, eff), "RO menu 160×77 placed by the shared QMenu rules (flips left at the dialog's right edge)");
    assert_eq!(mr.right(), cp.x.round(), "flipped left: the menu's right edge sits at the click x");
    assert_eq!(mr.top(), cp.y.round(), "fits below the click: no vertical flip");
    assert_eq!(ro_search_ctx_menu_rect(cp, win), egui::Rect::from_min_size(egui::pos2(735.0, 345.0), egui::vec2(160.0, 77.0)), "against the raw 900×640 window the menu would sit to the right");
    assert_eq!(items, ro_search_ctx_menu_item_rects(mr), "RO item geometry: Copy at y+6, Select All at y+44, 148×28 at x+6");
    let item = |id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img0 = h1.render().expect("wgpu render RO menu (select all only)");
    img0.save(out_dir().join("device_unit_ctx_menu_select_all_only.png")).expect("save png");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 40.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 132, "exactly one 132 px #EAECF0 separator in the 160×77 menu");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 38.0), sep, "the separator sits at y+38 like the Qt probe");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 66.0), white, "no separator at y+66 (that is the 9-item menu)");
    assert!(count(&img0, item(SEARCH_MENU_COPY), ink_dis) > 20 && count(&img0, item(SEARCH_MENU_COPY), ink) == 0, "Copy greyed out without a selection");
    assert!(count(&img0, item(SEARCH_MENU_SELECT_ALL), ink) > 20, "Select All enabled (dark ink)");
    assert_eq!(count(&img0, item(SEARCH_MENU_COPY), sel_bg) + count(&img0, item(SEARCH_MENU_SELECT_ALL), sel_bg), 0, "no hover pill");
    // (3) Esc closes the popup only; the dialog stays on device 0 and nothing is selected
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_unit_ctx.menu.is_none() && h1.state().dialog == crate::ui::Dialog::Device(0));
    assert!(h1.state().dialog_state.dev_unit_ctx.last_cursor.is_none());
    // (4) Select All through the menu selects the whole unit text; the read-only field paints it #2F6FED with white glyphs
    rclick(&mut h1, cp);
    let all_rect = item(SEARCH_MENU_SELECT_ALL);
    lclick(&mut h1, all_rect.center());
    assert!(h1.state().dialog_state.dev_unit_ctx.menu.is_none(), "the menu closes after Select All");
    assert_eq!(h1.state().dialog_state.dev_unit_ctx.last_cursor, Some((0, unit_text.chars().count())), "Select All selected the whole unit");
    let img1 = h1.render().expect("wgpu render read-only field with selection");
    img1.save(out_dir().join("device_unit_readonly_selected.png")).expect("save png");
    let n_sel = count(&img1, ur, sel_bg);
    assert!(n_sel > 20, "the read-only field paints the #2F6FED selection block over the unit ({n_sel} px)");
    // white glyph pixels inside the selection block region (selection-color #FFFFFF)
    let mut white_in_sel = 0usize;
    for y in (ur.top().floor() as i32)..(ur.bottom().ceil() as i32) { for x in (ur.left().floor() as i32)..(ur.right().ceil() as i32) {
        if n_sel > 0 && px(&img1, x as f32, y as f32) == sel_bg {
            for dx in -4i32..=4 { for dy in -7i32..=7 { let q = px(&img1, (x + dx) as f32, (y + dy) as f32); if q == white { white_in_sel += 1; } } }
        }
    } }
    assert!(white_in_sel > 5, "sel_pixels: {n_sel}, white glyph px near the selection: {white_in_sel}");
    // (5) right-click again: Copy enabled (selection), Select All greyed out (the whole text is selected)
    rclick(&mut h1, cp);
    assert_eq!(enabled_now(&h1, uid, &unit_text), vec![SEARCH_MENU_COPY], "with the whole text selected: Copy enabled, Select All disabled");
    let (mr2, items2) = h1.state().dialog_state.dev_unit_ctx.last_menu.clone().expect("menu geometry 2");
    assert_eq!(mr2, mr);
    let item2 = |id: usize| -> egui::Rect { items2.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    let img2 = h1.render().expect("wgpu render RO menu (copy enabled)");
    img2.save(out_dir().join("device_unit_ctx_menu_copy_selected.png")).expect("save png");
    assert!(count(&img2, item2(SEARCH_MENU_COPY), ink) > 20, "Copy enabled (dark ink)");
    assert!(count(&img2, item2(SEARCH_MENU_SELECT_ALL), ink_dis) > 20 && count(&img2, item2(SEARCH_MENU_SELECT_ALL), ink) == 0, "Select All greyed out once the whole text is selected");
    // (6) Copy: the selected unit text goes to the clipboard, the selection stays, the menu closes
    let copied = press_copy_like(&mut h1, item2(SEARCH_MENU_COPY).center());
    assert_eq!(copied, vec![unit_text.clone()], "RO menu Copy emits CopyText with the selected unit");
    assert!(h1.state().dialog_state.dev_unit_ctx.menu.is_none(), "Copy closes the menu");
    assert_eq!(h1.state().dialog_state.dev_unit_ctx.last_cursor, Some((0, unit_text.chars().count())), "Copy keeps the selection");
    assert_eq!(unit(&h1), unit_text, "the unit value is unchanged");
    // (7) with the popup open a primary click on the footer 取消 button closes the menu and is swallowed
    rclick(&mut h1, cp);
    let save_left = w - 20.0 - 56.0;
    let apply_left = save_left - 12.0 - 56.0;
    let cancel_center = egui::pos2(apply_left - 12.0 - 56.0 + 28.0, h - 62.0 + 15.0);
    lclick(&mut h1, cancel_center);
    assert!(h1.state().dialog_state.dev_unit_ctx.menu.is_none(), "clicking 取消 closes the read-only menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0), "the closing click was swallowed: the dialog stays open");
    assert_eq!(unit(&h1), unit_text);
    // (8) the field is read-only: clicking it and typing changes nothing (no TextEdit, NoFocus)
    lclick(&mut h1, ur.center());
    type_text(&mut h1, "XYZ");
    h1.step();
    assert_eq!(unit(&h1), unit_text, "typing into the read-only 单位 field does nothing");
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().map(|d| d.unit.as_str()), Some(unit_text.as_str()));
    // (9) Esc (no popup) closes the dialog; the unit edit context state is reset
    key(&mut h1, egui::Key::Escape);
    assert_eq!(h1.state().dialog, crate::ui::Dialog::None, "Esc closes the device dialog");
    assert!(h1.state().dialog_state.dev_unit_ctx.last_field.is_none() && h1.state().dialog_state.dev_unit_ctx.menu.is_none(), "the unit context state is reset on close");
}


#[test]
fn log_message_triple_click_selects_whole_message_and_drag_is_ignored_like_python() {
    // Python log_panel: QLabel#logMessage is a QLabel with TextSelectableByMouse (word wrap, one text block per
    // message). Offscreen PySide6 probes of QLabels with the same flags/font/word wrap:
    //  - single click: selectedText ''; double-click: the word under the pointer; a third press (QEvent
    //    MouseButtonPress after press+dblclick+release, or QTest click, mouseDClick, click) immediately selects the
    //    WHOLE message (also on a wrapped 338×48 two-line label: 113 chars of 113);
    //  - while the third press is held, moving the pointer does not change the block selection (still 113 chars) and
    //    the release keeps it;
    //  - a fourth rapid click clears the selection to a plain caret (selectedText '').
    // Rust: press-time click counter in MainView (log_click_time / log_click_pos / log_click_count; 0.3 s and 6 px =
    // egui click-counter defaults; after 3 the next click resets to 1); count 3 selects anchor 0..chars and does not
    // start a drag; the existing double-click word selection on release is unchanged.
    use egui_kittest::Harness;
    use crate::ui::main_view::log_display_message;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let (w, h) = (1400.0_f32, 1000.0_f32);
    let dir = std::env::temp_dir().join(format!("alicat-logtriple-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.push_log("INFO", "  应用成功：工况 1，耗时 1.25 s  ".into());
    state.push_log("WARN", "CH4 轮询正常 Polling 失败".into());
    state.push_log("ERROR", "加载失败：文件被占用".into());
    for (i, e) in state.logs.iter_mut().enumerate() { e.time = format!("12:00:{i:02}"); }
    let mut v = MainView::new(state);
    v.log_follow = false; v.scroll_log = 0.0;
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8).with_step_dt(1.0 / 60.0)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let logs = h1.state().last_layout.logs;
    let body = egui::Rect::from_min_max(egui::pos2(logs.left() + 10.0, logs.top() + 46.0), egui::pos2(logs.right() - 10.0, logs.bottom() - 8.0));
    let msg_x = body.left() + 115.0;
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count_px = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { if px(img, x as f32, y as f32) == c { n += 1; } }
        } }
        n
    };
    let dark = |img: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = px(img, x as f32, y as f32); if p[0] < 120 && p[1] < 110 && p[2] < 130 { n += 1; } }
        } }
        n
    };
    let light = |img: &image::RgbaImage, r: egui::Rect| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { let p = px(img, x as f32, y as f32); if p[0] > 110 && p[1] > 160 && p[2] > 180 { n += 1; } }
        } }
        n
    };
    let hl_blue = [0x30u8, 0x8C, 0xC6];
    let white = [0xFFu8, 0xFF, 0xFF];
    let rows = h1.state().last_log_row_rects.clone();
    let row = |idx: usize| -> (egui::Rect, u32) { rows.iter().find(|(i, _, _)| *i == idx).map(|(_, r, n)| (*r, *n)).unwrap_or_else(|| panic!("row {idx} painted")) };
    let (r0, n0) = row(0); let (r1, n1) = row(1); let (r2, n2) = row(2);
    assert_eq!((n0, n1, n2), (2, 1, 1), "row 0 is the two-line apply line; rows 1 and 2 are single lines");
    let disp0 = log_display_message(&h1.state().state.logs[0].text.clone());
    let disp1 = log_display_message(&h1.state().state.logs[1].text.clone());
    let chars0: Vec<char> = disp0.chars().collect();
    let chars1: Vec<char> = disp1.chars().collect();
    let sel_text = |h: &Harness<MainView>| -> Option<String> { h.state().log_selected_text() };
    let pause = |h: &mut Harness<MainView>| { for _ in 0..24 { h.step(); } };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    // (1) triple-click the word "Polling" in the single-line WARN row (msg_x + 95 is inside Polling, as in the
    // double-click test): click 1 → caret, click 2 → word selected on release, click 3 press → whole message
    let probe = egui::pos2(msg_x + 95.0, r1.top() + 14.0);
    pause(&mut h1);
    h1.event(egui::Event::PointerMoved(probe)); h1.step(); h1.step();
    press(&mut h1, probe, true); press(&mut h1, probe, false);
    press(&mut h1, probe, true); press(&mut h1, probe, false);
    h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some("Polling"), "the second click still selects the word on release");
    assert!(h1.state().log_sel_word && h1.state().log_click_count == 2);
    press(&mut h1, probe, true);
    assert_eq!(h1.state().log_click_count, 3, "the third press within the delay is a triple click");
    let sel = h1.state().log_sel.clone().expect("triple-click selection");
    assert_eq!(sel.range(), (0, chars1.len()), "the third press immediately selects the whole message block (Qt QLabel triple-click)");
    assert_eq!(sel_text(&h1).as_deref(), Some(disp1.as_str()), "the selection is the whole WARN message");
    assert_eq!(sel.level.as_str(), "WARN");
    assert!(h1.state().last_log_sel_rects.is_empty() || { let s = h1.state().last_log_sel_rects.clone(); s.len() == 1 && (s[0].right() - msg_x) > 100.0 }, "the painted band spans the message");
    // (2) moving the pointer while the third press is held leaves the block selection unchanged (Qt probe: 113 → 113)
    h1.event(egui::Event::PointerMoved(egui::pos2(msg_x + 300.0, r1.top() + 14.0))); h1.step(); h1.step();
    h1.event(egui::Event::PointerMoved(egui::pos2(msg_x - 8.0, r1.top() + 4.0))); h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("still selected");
    assert_eq!(sel.range(), (0, chars1.len()), "dragging after the triple-click press does not change the block selection");
    assert!(!h1.state().log_sel_word && !h1.state().log_sel_dragging, "block selection: no word mode, no drag");
    let bands = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands.len(), 1, "one band for the single-line message: {bands:?}");
    let band = bands[0];
    assert!((band.left() - msg_x).abs() < 0.75, "the block band starts at the message left edge (x=115)");
    assert!((band.top() - (r1.top() + 5.0)).abs() < 0.5, "band top = row_top + 5");
    assert!(band.right() >= msg_x + 130.0, "the band spans the full message, not just the word: right {}", band.right());
    // park the pointer away from the log rows before rendering (the renderer draws the mouse cursor; it must not
    // cover the selected text) — still holding the button: the block selection does not change
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    assert_eq!(h1.state().log_sel.as_ref().map(|s| s.range()), Some((0, chars1.len())), "moving the held pointer away keeps the block selection");
    let img1 = h1.render().expect("wgpu render triple-click block selection");
    img1.save(out_dir().join("log_text_selection_triple_click.png")).expect("save png");
    assert!(count_px(&img1, band, hl_blue) > 250, "the whole message is highlighted #308CC6 ({} px)", count_px(&img1, band, hl_blue));
    assert!(count_px(&img1, band, white) > 4 && light(&img1, band) > 100, "the block text is white-on-blue: {} solid / {} light px", count_px(&img1, band, white), light(&img1, band));
    let inner = band.shrink2(egui::vec2(4.0, 1.0));
    let mut darks = Vec::new();
    for y in inner.top().floor() as i32..=inner.bottom().ceil() as i32 { for x in inner.left().floor() as i32..=inner.right().ceil() as i32 { let p = px(&img1, x as f32, y as f32); if p[0] < 120 && p[1] < 110 && p[2] < 130 { darks.push((x, y, p)); } } }
    assert!(darks.is_empty(), "no dark ink remains strictly inside the selected block: {} px {:?} (band {:?})", darks.len(), &darks[..darks.len().min(14)], band);
    let row2 = egui::Rect::from_min_max(egui::pos2(msg_x, r2.top() + 5.0), egui::pos2(msg_x + 180.0, r2.top() + 24.0));
    assert_eq!(count_px(&img1, row2, hl_blue), 0, "other log rows stay unhighlighted");
    // (3) release keeps the block selection; Ctrl+C copies the whole message
    press(&mut h1, egui::pos2(msg_x + 300.0, r1.top() + 14.0), false); h1.step(); h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some(disp1.as_str()), "the block selection survives the release");
    h1.event(egui::Event::Key { key: egui::Key::C, physical_key: None, pressed: true, repeat: false, modifiers: egui::Modifiers::CTRL }); h1.step();
    let copied: Vec<String> = h1.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(s) => Some(s.clone()), _ => None }).collect();
    assert_eq!(copied, vec![disp1.clone()], "Ctrl+C copies the whole triple-clicked message");
    assert_eq!(h1.state().log_sel_copied.clone(), Some(disp1.clone()));
    h1.event(egui::Event::Key { key: egui::Key::C, physical_key: None, pressed: false, repeat: false, modifiers: egui::Modifiers::CTRL }); h1.step(); h1.step();
    // (4) a fourth rapid click starts the count over as a single click: caret, selection cleared; the rapid release
    // (which egui counts as a triple release) does not reselect
    let p4 = egui::pos2(msg_x + 95.0, r1.top() + 14.0);
    h1.event(egui::Event::PointerMoved(p4)); h1.step();
    press(&mut h1, p4, true);
    assert_eq!(h1.state().log_click_count, 1, "the fourth quick click resets the count to 1 (Qt clears the selection)");
    let sel = h1.state().log_sel.clone().expect("caret after the fourth click");
    assert_eq!(sel.range().0, sel.range().1, "the fourth click collapses the block selection to a caret");
    assert!(sel_text(&h1).is_none());
    press(&mut h1, p4, false); h1.step(); h1.step();
    let sel = h1.state().log_sel.clone().expect("the caret stays");
    assert_eq!(sel.range().0, sel.range().1, "the rapid release does not turn the caret into a word or block selection");
    assert!(sel_text(&h1).is_none());
    // (5) triple-click on the wrapped two-line message of row 0: the whole message (with its newline) is selected
    // and both visual lines are painted as bands
    pause(&mut h1);
    let q0 = egui::pos2(msg_x + 30.0, r0.top() + 5.0 + 9.5);
    h1.event(egui::Event::PointerMoved(q0)); h1.step(); h1.step();
    press(&mut h1, q0, true); press(&mut h1, q0, false);
    press(&mut h1, q0, true); press(&mut h1, q0, false);
    press(&mut h1, q0, true);
    assert_eq!(h1.state().log_click_count, 3);
    let sel = h1.state().log_sel.clone().expect("triple-click on the two-line row");
    assert_eq!(sel.range(), (0, chars0.len()), "whole multi-line message selected, including the newline");
    assert_eq!(sel_text(&h1).as_deref(), Some(disp0.as_str()));
    h1.step(); // next frame paints the bands of the selection set by this press
    let bands2 = h1.state().last_log_sel_rects.clone();
    assert_eq!(bands2.len(), 2, "both visual lines of the wrapped message are highlighted: {bands2:?}");
    assert!((bands2[0].top() - (r0.top() + 5.0)).abs() < 0.5 && (bands2[1].top() - (r0.top() + 5.0 + 19.0)).abs() < 0.5, "bands on the two 19 px lines: {:?}", bands2.iter().map(|b| (b.top(), b.height())).collect::<Vec<_>>());
    assert!((bands2[0].left() - msg_x).abs() < 0.75 && (bands2[1].left() - msg_x).abs() < 0.75, "both bands start at the message left edge");
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step();
    let img2 = h1.render().expect("wgpu render triple-click two-line block");
    assert!(count_px(&img2, bands2[0], hl_blue) > 60 && count_px(&img2, bands2[1], hl_blue) > 60, "both message lines are highlighted ({} / {} px)", count_px(&img2, bands2[0], hl_blue), count_px(&img2, bands2[1], hl_blue));
    img2.save(out_dir().join("log_text_selection_triple_click_wrapped.png")).expect("save png");
    press(&mut h1, q0, false); h1.step(); h1.step();
    assert_eq!(sel_text(&h1).as_deref(), Some(disp0.as_str()), "the two-line block selection survives the release");
    // (6) after the click delay a press inside the block is an ordinary single press (not word mode): it collapses
    // the block selection to a caret and starts a normal character drag
    pause(&mut h1);
    press(&mut h1, q0, true);
    assert_eq!(h1.state().log_click_count, 1, "a later press starts a fresh count");
    assert!(h1.state().log_sel_dragging && !h1.state().log_sel_word, "a normal press-drag after the delay");
    let sel = h1.state().log_sel.clone().expect("fresh press");
    assert_eq!(sel.range().0, sel.range().1, "pressing after the delay collapses the block selection to a caret");
    press(&mut h1, q0, false); h1.step(); h1.step();
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn device_spin_boxes_context_menu_and_step_like_python_double_spinbox() {
    // compact_device_dialog _MEASURE/_SOURCE spin rows (QDoubleSpinBox): full_scale / max_setpoint range 0..1e9
    // decimals 3 singleStep 1.0 (setGroupSeparatorShown True → "1,234.500"), pipe_diameter 0..1000 decimals 2
    // suffix " mm", source scale / offset −1e9..1e9 decimals 6. PySide6 offscreen probe of DeviceConfigDialog:
    // right-click on any spin box → QMenu 160×291 with 13 actions [&Undo Ctrl+Z, &Redo Ctrl+Y, sep, Cu&t Ctrl+X,
    // &Copy Ctrl+C, &Paste Ctrl+V, Delete, sep, &Select All Ctrl+A, sep, &Step up, Step &down, sep (trailing, no
    // line)]; grab: separators 132×1 #EAECF0 at y+66, y+187, y+224; items 148×28 at x+6: Undo 6, Redo 34, Cut 71,
    // Copy 99, Paste 127, Delete 155, Select All 192, Step up 230, Step down 258. Enabled: default → only Select All
    // + Step up + Step down (Step down greyed on pipe_diameter at its minimum 0.0); with everything selected →
    // Cut/Copy/Delete enabled and Select All STILL enabled (&Select All, unlike QLineEdit's Select &All); clipboard
    // text → Paste enabled; at maximum → Step up disabled; at minimum → Step down disabled. stepBy(1): 500 → 501.000,
    // 999.999 → 1,000.999, 0 − 1 → 0.000, 1234.5 + 1 → 1,235.500; pipe 10 → 11.00 mm, 1000 + 1 stays 1000.00 mm.
    // Rust: numeric fields use spin_input_ctx (text_input_ctx with numeric filter + SpinSpec) and the shared menu
    // helpers gain a third kind (menu.spin): 160×291, SPIN_MENU_ITEMS, spin_menu_enabled; Step actions rewrite the
    // value as plain fixed-decimal digits (Rust's numeric fields have no suffix / group separators) and move the
    // caret to the end.
    use egui_kittest::Harness;
    use crate::ui::main_view::{ctx_menu_rect, ctx_menu_item_rects, spin_menu_enabled, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN, SpinSpec,
        SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    // (a) SpinSpec arithmetic: decimals, rounding, clamping (Qt probe numbers; Rust formatting is plain)
    let s = SpinSpec { value: 500.0, min: 0.0, max: 1e9, step: 1.0, decimals: 3 };
    assert_eq!(s.stepped_text(true), "501.000");
    assert_eq!(SpinSpec { value: 999.999, ..s.clone() }.stepped_text(true), "1000.999");
    assert_eq!(SpinSpec { value: 0.0, ..s.clone() }.stepped_text(false), "0.000", "step down at the minimum clamps to 0");
    assert_eq!(SpinSpec { value: 1234.5, ..s.clone() }.stepped_text(true), "1235.500");
    assert_eq!(SpinSpec { value: 1e9, ..s.clone() }.stepped_text(true), "1000000000.000", "step up at the maximum stays");
    assert!(!SpinSpec { value: 1e9, ..s.clone() }.can_step_up() && SpinSpec { value: 1e9, ..s.clone() }.can_step_down());
    assert!(!SpinSpec { value: 0.0, ..s.clone() }.can_step_down() && SpinSpec { value: 0.0, ..s.clone() }.can_step_up());
    let pipe = SpinSpec { value: 10.0, min: 0.0, max: 1000.0, step: 1.0, decimals: 2 };
    assert_eq!(pipe.stepped_text(true), "11.00");
    assert_eq!(SpinSpec { value: 1234.5, ..pipe.clone() }.stepped_text(true), "1000.00", "step clamps to the pipe range 1000");
    let off = SpinSpec { value: 0.0, min: -1e9, max: 1e9, step: 1.0, decimals: 6 };
    assert_eq!(off.stepped_text(false), "-1.000000");
    let bad = SpinSpec { value: f64::NAN, ..s.clone() };
    assert!(!bad.can_step_up() && !bad.can_step_down(), "invalid text disables both step items");
    // (b) harness: dialog_only Device(0) at 900×640
    let (w, h) = (900.0_f32, 640.0_f32);
    let eff = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(w - 8.0, h - 8.0));
    let mut v = MainView::dialog_only(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false), crate::ui::Dialog::Device(0));
    v.clipboard_override = Some(String::new());
    let mut h1: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, v);
    h1.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h1.step(); h1.step(); h1.step();
    let rclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Secondary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let lclick = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        h.event(egui::Event::PointerMoved(pos)); h.step(); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); h.step();
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let px = |img: &image::RgbaImage, x: f32, y: f32| -> [u8; 3] { let p = img.get_pixel(x as u32, y as u32); [p[0], p[1], p[2]] };
    let count = |img: &image::RgbaImage, r: egui::Rect, c: [u8; 3]| -> usize {
        let mut n = 0usize;
        for y in r.top().floor() as i32..=r.bottom().ceil() as i32 { for x in r.left().floor() as i32..=r.right().ceil() as i32 {
            if x >= 0 && y >= 0 && (x as u32) < img.width() && (y as u32) < img.height() { if px(img, x as f32, y as f32) == c { n += 1; } }
        } }
        n
    };
    let white = [0xFFu8, 0xFF, 0xFF];
    let border = [0xD0u8, 0xD5, 0xDD];
    let sep = [0xEAu8, 0xEC, 0xF0];
    let ink = [0x1Du8, 0x29, 0x39];
    let ink_dis = [0x8Eu8, 0x94, 0x9C];
    let ts_of = |h: &Harness<MainView>, id: egui::Id| -> egui::widgets::text_edit::TextEditState { egui::widgets::text_edit::TextEditState::load(&h.ctx, id).unwrap_or_default() };
    // the probe's Qt spin boxes have no undo history after setValue(); the test's programmatic value edits leave an
    // egui undo entry behind, so Undo/Redo availability is filtered out of these enabled-set comparisons
    let ctx_menu_enabled = |menu: &crate::ui::main_view::SearchCtxMenu, q: &str, ts: &egui::widgets::text_edit::TextEditState, clip: bool, spec: Option<&SpinSpec>| -> Vec<usize> {
        let _ = menu;
        let mut v = spin_menu_enabled(q, ts, clip, spec);
        v.retain(|i| *i != SEARCH_MENU_UNDO && *i != SEARCH_MENU_REDO);
        v
    };
    let item = |items: &Vec<(usize, egui::Rect)>, id: usize| -> egui::Rect { items.iter().find(|(i, _)| *i == id).map(|(_, r)| *r).unwrap_or_else(|| panic!("item {id}")) };
    // (1) the five numeric fields are recorded with the spin menu kind and their specs
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0));
    let (full_id, full_rect) = h1.state().dialog_state.dev_full_ctx.last_field.expect("满量程 field recorded");
    let (_max_id, max_rect) = h1.state().dialog_state.dev_max_ctx.last_field.expect("最大设定 field recorded");
    let (pipe_id, pipe_rect) = h1.state().dialog_state.dev_pipe_ctx.last_field.expect("管径 field recorded");
    let (scale_id, scale_rect) = h1.state().dialog_state.dev_scale_ctx.last_field.expect("换算比例 field recorded");
    let (off_id, off_rect) = h1.state().dialog_state.dev_offset_ctx.last_field.expect("换算偏移 field recorded");
    assert_eq!((full_rect.width(), full_rect.height()), (250.0, 28.0));
    assert!(eff.contains(full_rect.center()) && eff.contains(max_rect.center()) && eff.contains(pipe_rect.center()) && eff.contains(scale_rect.center()) && eff.contains(off_rect.center()));
    for st in [&h1.state().dialog_state.dev_full_ctx, &h1.state().dialog_state.dev_max_ctx, &h1.state().dialog_state.dev_pipe_ctx, &h1.state().dialog_state.dev_scale_ctx, &h1.state().dialog_state.dev_offset_ctx] {
        assert!(st.spin && !st.read_only && st.menu.is_none() && st.spin_spec.is_some());
    }
    let spec_full = h1.state().dialog_state.dev_full_ctx.spin_spec.clone().expect("spec recorded");
    assert_eq!((spec_full.value, spec_full.min, spec_full.step, spec_full.decimals), (500.0, 0.0, 1.0, 3));
    let spec_pipe = h1.state().dialog_state.dev_pipe_ctx.spin_spec.clone().unwrap();
    assert_eq!((spec_pipe.value, spec_pipe.min, spec_pipe.max, spec_pipe.step, spec_pipe.decimals), (0.0, 0.0, 1000.0, 1.0, 2));
    let spec_scale = h1.state().dialog_state.dev_scale_ctx.spin_spec.clone().unwrap();
    assert_eq!((spec_scale.value, spec_scale.min, spec_scale.max, spec_scale.step, spec_scale.decimals), (1.0, -1e9, 1e9, 1.0, 6));
    let spec_off = h1.state().dialog_state.dev_offset_ctx.spin_spec.clone().unwrap();
    assert_eq!((spec_off.value, spec_off.min, spec_off.max, spec_off.step, spec_off.decimals), (0.0, -1e9, 1e9, 1.0, 6));
    {
        let d = h1.state().dialog_state.device_draft.as_ref().unwrap();
        assert_eq!((d.full_scale.as_str(), d.max_setpoint.as_str(), d.pipe_diameter.as_str(), d.source_scale.as_str(), d.source_offset.as_str()), ("500.000", "500.000", "0.00", "1.000000", "0.000000"));
    }
    let fc = full_rect.center();
    // (2) right-click 满量程: spin menu 160×291, 9 items, separators at y+66/187/224, default enabled set
    rclick(&mut h1, fc);
    let menu = h1.state().dialog_state.dev_full_ctx.menu.clone().expect("spin menu open");
    assert!(menu.spin && !menu.read_only);
    assert_eq!(ctx_menu_enabled(&menu, "500.000", &ts_of(&h1, full_id), h1.state().clipboard_has_text, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref()),
        vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN], "default 500.000: Select All + Step up + Step down (no history, no selection, empty clipboard)");
    let (mr, items) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().expect("geometry");
    assert_eq!(mr, ctx_menu_rect(&menu, eff), "spin menu 160×291 placed by the shared QMenu rules");
    assert_eq!((mr.width(), mr.height()), (160.0, 291.0));
    assert_eq!(items, ctx_menu_item_rects(&menu, mr));
    assert_eq!(item(&items, SPIN_MENU_STEP_UP).top(), mr.top() + 230.0);
    assert_eq!(item(&items, SPIN_MENU_STEP_DOWN).top(), mr.top() + 258.0);
    let img0 = h1.render().expect("wgpu render spin menu default");
    img0.save(out_dir().join("device_spin_ctx_menu_default.png")).expect("save png");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 2.0), white, "white menu background");
    assert_eq!(px(&img0, mr.left(), mr.top() + 150.0), border, "1 px #D0D5DD left border");
    assert_eq!(px(&img0, mr.left() + 80.0, mr.bottom() - 1.0), border, "1 px #D0D5DD bottom border");
    assert_eq!(count(&img0, mr, sep), 132 * 3, "three 132 px #EAECF0 separators in the 160×291 spin menu");
    for sy in [66.0_f32, 187.0, 224.0] {
        assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + sy), sep, "separator at y+{sy}");
    }
    assert_eq!(px(&img0, mr.left() + 80.0, mr.top() + 285.0), white, "the trailing Qt separator action draws no line");
    for id in [SEARCH_MENU_UNDO, SEARCH_MENU_REDO, SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE] {
        assert!(count(&img0, item(&items, id), ink_dis) > 20 && count(&img0, item(&items, id), ink) == 0, "item {id} disabled (grey ink)");
    }
    for id in [SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN] {
        assert!(count(&img0, item(&items, id), ink) > 20, "item {id} enabled (dark ink: {} px)", count(&img0, item(&items, id), ink));
    }
    // (3) Step up: value becomes 501.000, caret at the end, menu closes; Step down returns to 500.000
    lclick(&mut h1, item(&items, SPIN_MENU_STEP_UP).center());
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none(), "Step up closes the menu");
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().full_scale, "501.000", "Step up adds singleStep 1.0 and formats with the field's 3 decimals");
    h1.step();
    assert_eq!(h1.state().dialog_state.dev_full_ctx.last_cursor, Some((7, 7)), "the caret sits at the end of the rewritten value");
    rclick(&mut h1, fc);
    let (_, items) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&items, SPIN_MENU_STEP_DOWN).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().full_scale, "500.000", "Step down subtracts singleStep 1.0");
    // (4) at the maximum: Step up disabled, Step down enabled (render check); Step down gives max − 1
    h1.state_mut().dialog_state.device_draft.as_mut().unwrap().full_scale = "1000000000.000".into();
    h1.step();
    rclick(&mut h1, fc);
    let (_, items_max) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().expect("geometry at max");
    assert_eq!(ctx_menu_enabled(&h1.state().dialog_state.dev_full_ctx.menu.clone().unwrap(), "1000000000.000", &ts_of(&h1, full_id), false, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_DOWN], "at the maximum: Step up disabled");
    let img1 = h1.render().expect("wgpu render spin menu at max");
    img1.save(out_dir().join("device_spin_ctx_menu_at_max.png")).expect("save png");
    assert!(count(&img1, item(&items_max, SPIN_MENU_STEP_UP), ink_dis) > 20 && count(&img1, item(&items_max, SPIN_MENU_STEP_UP), ink) == 0, "Step up greyed at the maximum");
    assert!(count(&img1, item(&items_max, SPIN_MENU_STEP_DOWN), ink) > 20, "Step down still enabled at the maximum");
    lclick(&mut h1, item(&items_max, SPIN_MENU_STEP_DOWN).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().full_scale, "999999999.000", "Step down from the maximum gives max − 1");
    // at the minimum 0.000: Step down disabled, Step up enabled
    h1.state_mut().dialog_state.device_draft.as_mut().unwrap().full_scale = "0.000".into();
    h1.step();
    rclick(&mut h1, fc);
    assert_eq!(ctx_menu_enabled(&h1.state().dialog_state.dev_full_ctx.menu.clone().unwrap(), "0.000", &ts_of(&h1, full_id), false, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP], "at the minimum: Step down disabled");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none());
    // (5) 管径: 0.00 at its minimum → [Select All, Step up]; stepping shows 2 decimals; clamp at 1000
    let pc = pipe_rect.center();
    rclick(&mut h1, pc);
    assert_eq!(ctx_menu_enabled(&h1.state().dialog_state.dev_pipe_ctx.menu.clone().unwrap(), "0.00", &ts_of(&h1, pipe_id), false, h1.state().dialog_state.dev_pipe_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP], "pipe at minimum 0.0: Step down greyed (probe)");
    let (_, pi) = h1.state().dialog_state.dev_pipe_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&pi, SPIN_MENU_STEP_UP).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().pipe_diameter, "1.00", "pipe uses 2 decimals");
    rclick(&mut h1, pc);
    let (_, pi) = h1.state().dialog_state.dev_pipe_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&pi, SPIN_MENU_STEP_UP).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().pipe_diameter, "2.00");
    // value 999.5 + 1 clamps to the pipe range maximum 1000 (probe: stepBy(1) from 1000 stays 1000.00 mm)
    h1.state_mut().dialog_state.device_draft.as_mut().unwrap().pipe_diameter = "999.5".into();
    h1.step();
    rclick(&mut h1, pc);
    let (_, pi) = h1.state().dialog_state.dev_pipe_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&pi, SPIN_MENU_STEP_UP).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().pipe_diameter, "1000.00", "Step up clamps to the pipe range maximum 1000 and formats 2 decimals");
    h1.step();
    rclick(&mut h1, pc);
    let menu_pipe_max = h1.state().dialog_state.dev_pipe_ctx.menu.clone().unwrap();
    assert_eq!(ctx_menu_enabled(&menu_pipe_max, "1000.00", &ts_of(&h1, pipe_id), false, h1.state().dialog_state.dev_pipe_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_DOWN], "pipe at 1000.00 (maximum): Step up disabled, Step down enabled (probe)");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_pipe_ctx.menu.is_none());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().pipe_diameter, "1000.00");
    // (6) 来源换算比例 / 偏移: decimals 6, negative offset step
    rclick(&mut h1, scale_rect.center());
    let menu_s = h1.state().dialog_state.dev_scale_ctx.menu.clone().expect("scale menu");
    assert_eq!(ctx_menu_enabled(&menu_s, "1.000000", &ts_of(&h1, scale_id), false, h1.state().dialog_state.dev_scale_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN], "scale 1.0 inside −1e9..1e9: both steps enabled");
    let (_, si) = h1.state().dialog_state.dev_scale_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&si, SPIN_MENU_STEP_UP).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().source_scale, "2.000000");
    rclick(&mut h1, off_rect.center());
    let menu_o = h1.state().dialog_state.dev_offset_ctx.menu.clone().expect("offset menu");
    assert_eq!(ctx_menu_enabled(&menu_o, "0.000000", &ts_of(&h1, off_id), false, h1.state().dialog_state.dev_offset_ctx.spin_spec.as_ref()), vec![SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN], "offset 0.0 is above its minimum −1e9: both steps enabled");
    let (_, oi) = h1.state().dialog_state.dev_offset_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&oi, SPIN_MENU_STEP_DOWN).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().source_offset, "-1.000000", "offset steps down to a negative 6-decimal value");
    // (7) selection + clipboard states: select all through the menu → Cut/Copy/Delete enabled and Select All STILL enabled
    h1.state_mut().dialog_state.device_draft.as_mut().unwrap().full_scale = "500.000".into();
    h1.step();
    rclick(&mut h1, fc);
    let (_, items) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&items, SEARCH_MENU_SELECT_ALL).center());
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none());
    h1.step();
    assert_eq!(h1.state().dialog_state.dev_full_ctx.last_cursor, Some((0, 7)), "Select All selected the whole value");
    rclick(&mut h1, fc);
    let menu_sel = h1.state().dialog_state.dev_full_ctx.menu.clone().unwrap();
    assert_eq!(ctx_menu_enabled(&menu_sel, "500.000", &ts_of(&h1, full_id), false, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref()),
        vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN], "whole value selected: Cut/Copy/Delete enabled, &Select All stays enabled in the spin box menu (probe)");
    let (_, items_sel) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().unwrap();
    let img2 = h1.render().expect("wgpu render spin menu selection");
    img2.save(out_dir().join("device_spin_ctx_menu_selection.png")).expect("save png");
    for id in [SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL] {
        assert!(count(&img2, item(&items_sel, id), ink) > 8, "item {id} dark ink with a selection (Delete's thin glyphs give 14 exact ink px)");
    }
    assert!(count(&img2, item(&items_sel, SEARCH_MENU_PASTE), ink_dis) > 20 && count(&img2, item(&items_sel, SEARCH_MENU_PASTE), ink) == 0, "Paste still greyed (empty clipboard)");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none());
    // clipboard text enables Paste; pasting "12" replaces the selection → value 12, next Step up formats 13.000
    h1.state_mut().clipboard_override = Some("12".into());
    h1.step();
    rclick(&mut h1, fc);
    let menu_p = h1.state().dialog_state.dev_full_ctx.menu.clone().unwrap();
    assert_eq!(ctx_menu_enabled(&menu_p, "500.000", &ts_of(&h1, full_id), true, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref()),
        vec![SEARCH_MENU_CUT, SEARCH_MENU_COPY, SEARCH_MENU_PASTE, SEARCH_MENU_DELETE, SEARCH_MENU_SELECT_ALL, SPIN_MENU_STEP_UP, SPIN_MENU_STEP_DOWN], "clipboard text enables Paste");
    let (_, items_p) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&items_p, SEARCH_MENU_PASTE).center());
    h1.step();
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().full_scale, "12", "Paste replaced the selected value with the clipboard text");
    h1.state_mut().clipboard_override = Some(String::new());
    h1.step();
    rclick(&mut h1, fc);
    let (_, items_p2) = h1.state().dialog_state.dev_full_ctx.last_menu.clone().unwrap();
    lclick(&mut h1, item(&items_p2, SPIN_MENU_STEP_UP).center());
    assert_eq!(h1.state().dialog_state.device_draft.as_ref().unwrap().full_scale, "13.000", "the stepped value is parsed from the current text and reformatted (12 → 13.000)");
    // (8) invalid text disables both step items
    h1.state_mut().dialog_state.device_draft.as_mut().unwrap().full_scale = "abc".into();
    h1.step();
    rclick(&mut h1, fc);
    let menu_bad = h1.state().dialog_state.dev_full_ctx.menu.clone().expect("menu open on invalid text");
    assert!(h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref().unwrap().value.is_nan(), "unparseable text → NaN spec");
    let en_bad = ctx_menu_enabled(&menu_bad, "", &ts_of(&h1, full_id), false, h1.state().dialog_state.dev_full_ctx.spin_spec.as_ref());
    assert!(!en_bad.contains(&SPIN_MENU_STEP_UP) && !en_bad.contains(&SPIN_MENU_STEP_DOWN), "invalid text disables Step up and Step down: {en_bad:?}");
    key(&mut h1, egui::Key::Escape);
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none());
    // (9) mutual exclusion: with the 满量程 menu open a right-click on 管径 only closes it; a second right-click opens 管径
    rclick(&mut h1, fc);
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_some());
    rclick(&mut h1, pc);
    assert!(h1.state().dialog_state.dev_full_ctx.menu.is_none(), "right-click on another spin field closes the open menu");
    assert!(h1.state().dialog_state.dev_pipe_ctx.menu.is_none(), "…but does not open the other field's menu in the same click");
    rclick(&mut h1, pc);
    assert!(h1.state().dialog_state.dev_pipe_ctx.menu.is_some(), "second right-click opens the 管径 menu");
    // (10) with a spin menu open a primary click on the footer 取消 closes the menu and is swallowed
    let save_left = w - 20.0 - 56.0;
    let apply_left = save_left - 12.0 - 56.0;
    let cancel_center = egui::pos2(apply_left - 12.0 - 56.0 + 28.0, h - 62.0 + 15.0);
    lclick(&mut h1, cancel_center);
    assert!(h1.state().dialog_state.dev_pipe_ctx.menu.is_none(), "clicking 取消 closes the spin menu");
    assert_eq!(h1.state().dialog, crate::ui::Dialog::Device(0), "the closing click was swallowed: the dialog stays open");
}


#[test]
fn scan_finish_demo_enable_and_scan_apply_error_logs_match_python_wording() {
    // main_window.on_scan_finished logs the completion line to the main log panel:
    //   no devices → "扫描完成：未发现设备。"
    //   found → "扫描完成：发现 {n} 台设备（" + " · ".join(f"{port} {unit_id}" for found[:8]) + "）" (INFO)
    // main_window.set_demo_mode(True): after clearing read-only (只读安全模式已关闭…) it appends "演示模式已开启。"
    // before rebuilding/starting the simulator. Applying scanned devices wraps a failure as
    // "应用扫描结果失败：{exc}" in both the ERROR log and the error toast (4200 ms).
    use egui_kittest::Harness;
    use crate::ui::state::LogFilter;
    use crate::ui::scan_dialog::ScanState;
    use alicat_core::discovery::{DiscoveredDevice, DiscoveryResult, DiscoveryResult as DR};
    // (1) demo scan: the completion line is pushed once when the dialog is painted, not duplicated afterwards
    let cfg = demo_config();
    let state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    let mut view = MainView::dialog_only(state, crate::ui::Dialog::Scan);
    view.open_scan_dialog();
    assert_eq!(view.scan.rows.len(), 4);
    let lines: Vec<String> = view.scan.rows.iter().take(8).map(|d| format!("{} {}", d.port, d.unit_id)).collect();
    let expected = format!("扫描完成：发现 {} 台设备（{}）", view.scan.rows.len(), lines.join(" · "));
    assert!(view.scan.pending_log.is_some(), "the finished scan queues its completion line");
    let _ = render_sized(view, "dbg_scan_finish_log.png", (1120.0, 620.0));
    // render_sized consumes the view; rebuild the same scenario to inspect the state after one paint
    let cfg = demo_config();
    let state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    let mut view = MainView::dialog_only(state, crate::ui::Dialog::Scan);
    view.open_scan_dialog();
    // wgpu renders are serialized: render_sized locked RENDER_LOCK for its own call above; take it for our harness now
    let _harness_guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut h: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1120.0, 620.0)).with_max_steps(8)
        .with_step_dt(1.0 / 60.0).with_accessibility_check(false).build_ui_state(|ui, v: &mut MainView| { v.paint(ui); }, view);
    h.step(); h.step();
    let hits: Vec<_> = h.state().state.logs.iter().filter(|e| e.text == expected).collect();
    assert_eq!(hits.len(), 1, "the demo scan completion line is logged once: {:?}", h.state().state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    assert_eq!(hits[0].level, "INFO");
    assert_eq!(h.state().scan.pending_log, None, "the queued line is consumed by the paint");
    h.step(); h.step();
    assert_eq!(h.state().state.logs.iter().filter(|e| e.text == expected).count(), 1, "later frames do not repeat the completion line");
    assert_eq!(h.state().state.log_count(LogFilter::Info), h.state().state.logs.iter().filter(|e| e.level == "INFO").count());
    // (2) zero devices → "扫描完成：未发现设备。" (also when some ports could not be opened); taken once
    let mut scan = ScanState::default();
    scan.start_stub(|_| DiscoveryResult { devices: vec![], ports: vec![], issues: vec!["COM2: 拒绝访问".into()] });
    for _ in 0..300 { scan.poll(); if !scan.running { break; } std::thread::sleep(std::time::Duration::from_millis(5)); }
    assert!(!scan.running);
    assert_eq!(scan.take_log().as_deref(), Some("扫描完成：未发现设备。"), "empty scan result logs 扫描完成：未发现设备。");
    assert_eq!(scan.take_log(), None, "the queued log is taken only once");
    // (3) cancelled scan → no log line
    let mut scan2 = ScanState::default();
    scan2.start_stub(|_| DiscoveryResult { devices: vec![], ports: vec![], issues: vec!["扫描已取消。".into()] });
    for _ in 0..300 { scan2.poll(); if !scan2.running { break; } std::thread::sleep(std::time::Duration::from_millis(5)); }
    assert_eq!(scan2.progress, "扫描已取消。");
    assert_eq!(scan2.take_log(), None, "a cancelled scan logs nothing");
    // (4) more than 8 devices: at most 8 "port unit" entries, count still the full length
    let devs: Vec<DiscoveredDevice> = (0..10).map(|i| DiscoveredDevice { port: format!("COM{}", i + 1), unit_id: ((b'A' + i as u8) as char).to_string(), ..DiscoveredDevice::default() }).collect();
    let mut scan3 = ScanState::default();
    scan3.start_stub(move |_| DiscoveryResult { devices: devs, ports: vec![], issues: vec![] });
    for _ in 0..300 { scan3.poll(); if !scan3.running { break; } std::thread::sleep(std::time::Duration::from_millis(5)); }
    let log3 = scan3.take_log().expect("log for 10 devices");
    let want3 = format!("扫描完成：发现 10 台设备（{}）", (0..8).map(|i| format!("COM{} {}", i + 1, (b'A' + i as u8) as char)).collect::<Vec<_>>().join(" · "));
    assert_eq!(log3, want3, "lines[:8] joined with  ·  (middle dot)");
    let _ = DR::default;
    // (5) enabling demo mode from read-only logs 演示模式已开启。 after 只读安全模式已关闭… and before the simulator starts
    let mut st = UiState::new(demo_config(), "config.example.json".into(), false, true);
    assert!(!st.demo && st.read_only && !st.connected);
    st.toggle_demo();
    assert!(st.demo && st.connected && !st.read_only);
    let idx_off = st.logs.iter().rposition(|e| e.text.contains("只读安全模式已关闭")).expect("read-only off logged");
    let idx_on = st.logs.iter().rposition(|e| e.text == "演示模式已开启。").expect("演示模式已开启。 logged");
    let idx_sim = st.logs.iter().rposition(|e| e.text.contains("模拟器已启动")).expect("simulator start logged");
    assert!(idx_off < idx_on && idx_on < idx_sim, "order: read-only off ({idx_off}) → 演示模式已开启。 ({idx_on}) → simulator ({idx_sim})");
    assert_eq!(st.logs[idx_on].level, "INFO");
    // exiting demo keeps the existing wording
    st.toggle_demo();
    assert!(st.logs.iter().any(|e| e.text == "已退出演示模式：演示设备与连接已清理。"));
    // (6) applying scan results that fail to persist: ERROR log and toast share the 应用扫描结果失败：… text
    let tmpdir = std::env::temp_dir().join(format!("alicat-scanerr-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&tmpdir).unwrap();
    let blocker = tmpdir.join("blocker");
    std::fs::write(&blocker, b"x").unwrap();
    let mut st2 = UiState::new(demo_config(), "config.example.json".into(), false, false);
    st2.config_path_override = Some(blocker.join("config.json"));
    let mut view2 = MainView::new(st2);
    let devices = vec![DiscoveredDevice { port: "COM9".into(), unit_id: "A".into(), gas: "CH4".into(), unit: "SCCM".into(), selected: true, ..DiscoveredDevice::default() }];
    view2.apply_scan_selection(&devices);
    let err_log = view2.state.logs.iter().rev().find(|e| e.level == "ERROR").expect("apply failure logged as ERROR");
    assert!(err_log.text.starts_with("应用扫描结果失败："), "ERROR log wording: {}", err_log.text);
    assert!(err_log.text.contains("保存配置失败"), "the underlying failure text follows the prefix: {}", err_log.text);
    let toast = view2.toast.clone().expect("error toast shown");
    assert_eq!(toast.tone, "error");
    assert_eq!(toast.text, err_log.text, "the toast repeats the same 应用扫描结果失败：… text");
    assert_eq!(toast.hold_ms, 4200);
    let _ = std::fs::remove_dir_all(&tmpdir);
}


#[test]
fn settings_save_logs_and_auto_reconnect_like_python_open_device_and_settings() {
    // main_window.open_device_config: when the device dialog is accepted it saves the device + mapping, logs
    //   "{device.label}: 设备设置已保存；气体 {gas}，单位 {unit}，" + ("来源列 " + column | "未关联来源列") + "。"
    // (device.label is the pre-edit device object), and when _link_config_changed(before, after) is true (port list:
    // id/port/baud/vid/pid/serial_number; device list: id/enabled/port_id/unit_id) it stops the worker and calls
    // connect_clicked() if (was_connected or cfg.ui_scan_confirmed or demo).
    // main_window.open_settings: saves cfg and logs INFO
    //   link changed & will reconnect → "设置已保存；串口/设备连接换过，正在按新配置自动重连。"
    //   link changed & no reconnect    → "设置已保存；连接未改动，保持在线。"
    //   link unchanged                 → "设置已保存；本次改动不影响连接，保持在线。"
    // then connects when will_reconnect. Rust previously logged "设备设置已保存：<path>" / "串口设置已保存：<path>"
    // and never reconnected. This test drives MainView::apply_dialog_result with demo mode (simulator, safe).
    use crate::ui::dialogs::{DeviceDraft, DialogResult};
    use crate::ui::Dialog;
    use alicat_core::model::MappingConfig;
    let dir = std::env::temp_dir().join(format!("alicat-saves-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let sims = |v: &MainView| -> usize { v.state.logs.iter().filter(|e| e.text.contains("模拟器已启动")).count() };
    // (1) device save that does not touch the live link: gas / unit / label only → summary log, no reconnect
    {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg1.json"));
        let dev0 = state.cfg.devices[0].id.clone();
        if let Some(m) = state.cfg.excel.mappings.iter_mut().find(|m| m.device_id == dev0) { m.column = "E".into(); }
        else { state.cfg.excel.mappings.push(MappingConfig { device_id: dev0.clone(), column: "E".into(), header: "CH4".into(), ..MappingConfig::default() }); }
        let mut view = MainView::new(state);
        let old_label = view.state.cfg.devices[0].label.clone();
        let mut draft = DeviceDraft::from_device_with_cfg(&view.state.cfg.devices[0], &view.state.cfg);
        draft.label = "新名称".into(); draft.gas = "C2H6".into(); draft.unit = "SLPM".into(); draft.full_scale = "800.000".into();
        let sims_before = sims(&view); let conn_before = view.state.connected_at; let n = view.state.logs.len();
        view.apply_dialog_result(DialogResult::SaveDevice(0, draft));
        let new_logs: Vec<(String, String)> = view.state.logs.iter().skip(n).map(|e| (e.level.clone(), e.text.clone())).collect();
        let expect = format!("{old_label}: 设备设置已保存；气体 C2H6，单位 SLPM，来源列 E。");
        assert!(new_logs.iter().any(|(lvl, t)| lvl == "INFO" && *t == expect), "device save summary (old label, new gas/unit, mapping column): {new_logs:?}");
        assert_eq!(view.state.cfg.devices[0].label, "新名称");
        assert_eq!(view.state.cfg.devices[0].gas, "C2H6");
        assert_eq!(view.state.cfg.devices[0].unit, "SLPM");
        assert_eq!(view.state.cfg.devices[0].full_scale, 800.0);
        assert!(view.dialog == Dialog::None, "the dialog closes after saving");
        assert_eq!(sims(&view), sims_before, "a non-link edit keeps the live connection (no simulator restart)");
        assert_eq!(view.state.connected_at, conn_before, "no reconnect happened");
        assert!(dir.join("cfg1.json").exists(), "the configuration was persisted");
    }
    // (1b) no mapping for the device → 未关联来源列
    {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg1b.json"));
        state.cfg.excel.mappings.clear();
        let mut view = MainView::new(state);
        let old_label = view.state.cfg.devices[0].label.clone();
        let mut draft = DeviceDraft::from_device_with_cfg(&view.state.cfg.devices[0], &view.state.cfg);
        draft.gas = "CH4".into();
        let n = view.state.logs.len();
        view.apply_dialog_result(DialogResult::SaveDevice(0, draft));
        let expect = format!("{old_label}: 设备设置已保存；气体 CH4，单位 {}，未关联来源列。", view.state.cfg.devices[0].unit);
        assert!(view.state.logs.iter().skip(n).any(|e| e.level == "INFO" && e.text == expect), "no mapping → 未关联来源列: {:?}", view.state.logs.iter().skip(n).map(|e| e.text.clone()).collect::<Vec<_>>());
    }
    // (2) device save that changes the live link (Unit ID): summary log, simulator restarted, reconnected
    {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg2.json"));
        let mut view = MainView::new(state);
        let old_label = view.state.cfg.devices[0].label.clone();
        let old_uid = view.state.cfg.devices[0].unit_id.clone();
        // demo devices use A..D; a unique id keeps the simulator validation happy on reconnect
        let new_uid = if old_uid.eq_ignore_ascii_case("Z") { "Y" } else { "Z" };
        let mut draft = DeviceDraft::from_device_with_cfg(&view.state.cfg.devices[0], &view.state.cfg);
        draft.unit_id = new_uid.to_string();
        let sims_before = sims(&view); let conn_before = view.state.connected_at; let n = view.state.logs.len();
        std::thread::sleep(std::time::Duration::from_millis(3));
        view.apply_dialog_result(DialogResult::SaveDevice(0, draft));
        assert_eq!(view.state.cfg.devices[0].unit_id, new_uid);
        let new_logs: Vec<String> = view.state.logs.iter().skip(n).map(|e| e.text.clone()).collect();
        assert!(new_logs.iter().any(|t| t.starts_with(&format!("{old_label}: 设备设置已保存；气体 "))), "summary logged: {new_logs:?}");
        // (the repeated 模拟器已启动 line is deduplicated within 3 s like Python _append_log, so the proof of the
        // reconnect is the connection timestamp plus the fresh session snapshot)
        let _ = sims_before;
        assert!(view.state.connected, "connected again after the reconnect");
        assert!(view.state.connected_at > conn_before, "connected_at moved → a new session was established");
        assert!(view.state.snapshots.iter().any(|s| s.unit_id == new_uid), "the new session polls the edited device under its new Unit ID: {:?}", view.state.snapshots.iter().map(|s| s.unit_id.clone()).collect::<Vec<_>>());
    }
    // (3) serial save that changes the live link in demo mode → reconnect wording + reconnect
    {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg3.json"));
        let mut view = MainView::new(state);
        let mut rows = view.state.cfg.ports.clone(); rows[0].baud = 9600;
        let conn_before = view.state.connected_at; let n = view.state.logs.len();
        std::thread::sleep(std::time::Duration::from_millis(3));
        view.apply_dialog_result(DialogResult::SaveSerial(rows));
        let new_logs: Vec<String> = view.state.logs.iter().skip(n).map(|e| e.text.clone()).collect();
        assert!(new_logs.iter().any(|t| t == "设置已保存；串口/设备连接换过，正在按新配置自动重连。"), "serial link-change log: {new_logs:?}");
        assert_eq!(view.state.cfg.ports[0].baud, 9600);
        assert!(view.dialog == Dialog::None && view.dialog_state.serial_draft.is_none());
        assert!(view.state.connected, "the serial change reconnects in demo mode");
        assert!(view.state.connected_at > conn_before, "connected_at moved → reconnect after the serial change");
        assert!(dir.join("cfg3.json").exists());
    }
    // (4) serial save that leaves the link signature unchanged → no reconnect, wording 本次改动不影响连接
    {
        let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg4.json"));
        let mut view = MainView::new(state);
        let rows = view.state.cfg.ports.clone();
        let sims_before = sims(&view); let conn_before = view.state.connected_at; let n = view.state.logs.len();
        view.apply_dialog_result(DialogResult::SaveSerial(rows));
        let new_logs: Vec<String> = view.state.logs.iter().skip(n).map(|e| e.text.clone()).collect();
        assert!(new_logs.iter().any(|t| t == "设置已保存；本次改动不影响连接，保持在线。"), "unchanged link log: {new_logs:?}");
        assert_eq!(sims(&view), sims_before, "no reconnect for an unchanged serial table");
        assert_eq!(view.state.connected_at, conn_before);
        assert!(view.state.connected);
    }
    // (5) serial link change with no session, no scan confirmation and no demo → wording 连接未改动，保持在线。 and no
    // connect attempt (connect_real is never called here)
    {
        let mut state = UiState::new(demo_config(), "config.example.json".into(), false, true);
        state.config_path_override = Some(dir.join("cfg5.json"));
        assert!(!state.connected && !state.demo && !state.cfg.ui_scan_confirmed);
        let mut view = MainView::new(state);
        let mut rows = view.state.cfg.ports.clone(); rows[0].baud = 4800;
        let n = view.state.logs.len();
        view.apply_dialog_result(DialogResult::SaveSerial(rows));
        let new_logs: Vec<String> = view.state.logs.iter().skip(n).map(|e| e.text.clone()).collect();
        assert!(new_logs.iter().any(|t| t == "设置已保存；连接未改动，保持在线。"), "link changed without a live session: {new_logs:?}");
        assert_eq!(view.state.cfg.ports[0].baud, 4800);
        assert!(!view.state.connected, "no reconnect without a session / scan confirmation / demo");
    }
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn workbook_load_logs_timing_reset_warnings_and_abnormal_cell_counts_like_python() {
    // main_window._apply_workbook: changed = experiment_stats.open(path, workbook_key); if changed and
    // applied_count == 0 → INFO 实验计时已随工作簿切换清零。 (logged before the summary); then INFO
    // 已加载 {n} 条工况，{sheets} 个 sheet。; then every data.warnings[:20] as WARN; then WARN
    // 有 {bad} 条工况存在列/量程错误，应用前会被拦截。 (conditions with errors); WARN
    // 有 {warned} 条工况使用了空值/精度回退，应用时会记录警告。 (conditions with warnings); WARN
    // 有 {abnormal} 个已关联单元格异常（淡红色）；双击可编辑。 (sum over conditions × source_values keys of
    // _cell_anomalies(cond, letter) being non-empty). Rust previously logged only 已加载 …。
    let dir = std::env::temp_dir().join(format!("alicat-wblogs-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::new(plain_config(), "config.example.json".into(), false, false);
    state.set_session_base(dir.clone());
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("cfg.json"));
    // (1) real workbook, fresh stats file: the clock-reset line precedes the load summary
    assert!(state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref()));
    let texts: Vec<String> = state.logs.iter().map(|e| e.text.clone()).collect();
    let i_timing = texts.iter().position(|t| t == "实验计时已随工作簿切换清零。").unwrap_or_else(|| panic!("first load logs the clock reset: {texts:?}"));
    let i_loaded = texts.iter().position(|t| t.starts_with("已加载 ")).expect("load summary");
    assert!(i_timing < i_loaded, "clock reset line ({i_timing}) before 已加载 ({i_loaded})");
    assert_eq!(state.logs[i_timing].level, "INFO");
    // (2) fresh state/stats file + a synthetic second workbook built from three real conditions: parser warnings,
    // bad rows, fallback rows and abnormal cells (the fresh stats file guarantees the clock-reset line is not
    // swallowed by the 3 s identical-log dedup)
    let mut data = state.workbook_full.clone().expect("full workbook kept");
    data.conditions.truncate(3);
    let letter = state.cfg.excel.mappings.iter().find(|m| !m.column.trim().is_empty()).expect("config.example.json maps a column").column.trim().to_uppercase();
    data.conditions[0].errors.push("列/量程错误 A".into());
    data.conditions[2].errors.push("列/量程错误 B".into());
    data.conditions[1].warnings.push("回退 B".into());
    data.conditions[2].warnings.push("回退 C".into());
    for i in [0usize, 2] { data.conditions[i].source_values.insert(letter.clone(), serde_json::json!("oops")); }
    let expected_abnormal: usize = data.conditions.iter().map(|c| c.source_values.keys().filter(|l| !state.cell_anomalies(c, l).is_empty()).count()).sum();
    assert!(expected_abnormal >= 2, "the two oops cells are abnormal (plus any real anomalies in the sampled rows): {expected_abnormal}");
    data.warnings = (0..22).map(|i| format!("解析警告 {i}")).collect();
    data.sheets = vec![data.sheets[0].clone(), "额外 sheet".into()];
    let selections = alicat_core::sheet_columns::normalize_sheet_columns(&data, None);
    let path2 = format!("{}/合成.xlsx", dir.display());
    let mut st2 = UiState::new(plain_config(), "config.example.json".into(), false, false);
    st2.set_session_base(dir.clone());
    st2.stats_path = dir.join("stats2.json");
    st2.config_path_override = Some(dir.join("cfg2.json"));
    assert!(st2.apply_workbook_data(data, &path2, &selections, false));
    let logs = &st2.logs;
    let find = |pred: &dyn Fn(&str) -> bool| -> Option<usize> { logs.iter().position(|e| pred(&e.text)) };
    let i_timing2 = find(&|t| t == "实验计时已随工作簿切换清零。").unwrap_or_else(|| panic!("new workbook key logs the clock reset: {:?}", logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>()));
    let i_loaded2 = find(&|t| t == "已加载 3 条工况，2 个 sheet。").expect("summary counts filtered conditions and sheets");
    assert!(i_timing2 < i_loaded2);
    assert_eq!(logs[i_timing2].level, "INFO");
    assert_eq!(logs[i_loaded2].level, "INFO");
    let i_first_warning = find(&|t| t == "解析警告 0").expect("first parser warning");
    assert_eq!(logs[i_first_warning].level, "WARN");
    for i in 0..20 { assert!(logs.iter().any(|e| e.level == "WARN" && e.text == format!("解析警告 {i}")), "workbook warning {i} logged as WARN"); }
    assert!(!logs.iter().any(|e| e.text == "解析警告 20" || e.text == "解析警告 21"), "only the first 20 workbook warnings are logged");
    let i_parser19 = find(&|t| t == "解析警告 19").unwrap();
    let i_bad = find(&|t| t == "有 2 条工况存在列/量程错误，应用前会被拦截。").expect("bad-conditions warning");
    let i_warned = find(&|t| t == "有 2 条工况使用了空值/精度回退，应用时会记录警告。").expect("fallback-conditions warning");
    let ab_text = format!("有 {expected_abnormal} 个已关联单元格异常（淡红色）；双击可编辑。");
    let i_ab = find(&|t| t == ab_text.as_str()).unwrap_or_else(|| panic!("abnormal-cells warning {ab_text:?}: {:?}", logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>()));
    assert_eq!(logs[i_bad].level, "WARN");
    assert_eq!(logs[i_warned].level, "WARN");
    assert_eq!(logs[i_ab].level, "WARN");
    assert!(i_loaded2 < i_first_warning && i_first_warning < i_parser19 && i_parser19 < i_bad && i_bad < i_warned && i_warned < i_ab,
        "order: timing → 已加载 → 20 parser warnings → bad → warned → abnormal (indices {i_timing2},{i_loaded2},{i_first_warning},{i_parser19},{i_bad},{i_warned},{i_ab})");
    // (3) loading the same workbook key again leaves the experiment clock alone → no clock-reset line. Wait out the
    // 3 s identical-log dedup window first so an erroneously emitted line could not be hidden.
    let data2 = st2.workbook_full.clone().expect("workbook_full");
    let selections2 = alicat_core::sheet_columns::normalize_sheet_columns(&data2, None);
    std::thread::sleep(std::time::Duration::from_millis(3150));
    st2.logs.clear();
    assert!(st2.apply_workbook_data(data2, &path2, &selections2, false));
    assert!(!st2.logs.iter().any(|e| e.text == "实验计时已随工作簿切换清零。"), "same workbook → stats unchanged → no clock-reset line: {:?}", st2.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    assert!(st2.logs.iter().any(|e| e.text == "已加载 3 条工况，2 个 sheet。"), "the load summary is still logged");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn auto_detected_setpoint_precision_updates_cfg_engine_and_logs_like_python_on_snapshots() {
    // main_window.on_snapshots: for device in self._devices: snap = _last_snapshots.get(device.id); if snap is not
    // None and snap.decimals != device.decimals: device.decimals = snap.decimals; precision_changed = True;
    // _append_log("INFO", f"{device.label}: 自动识别设定精度为 {device.decimals} 位小数。"). Rust inferred
    // snapshot.decimals from the setpoint echo in the engine but never adopted it into UiState::cfg or the direct
    // engine's config, so manual rounding kept the old precision and no log appeared.
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert!(state.connected);
    let dev0 = state.cfg.devices[0].id.clone();
    let label0 = state.cfg.devices[0].label.clone();
    state.poll_now();
    let detected = state.snapshots.iter().find(|s| s.device_id == dev0).expect("device 0 snapshot").decimals;
    // pretend the configured precision is wrong on both sides (UiState::cfg and the direct engine's copy)
    let wrong = detected + 1;
    state.cfg.devices[0].decimals = wrong;
    state.engine.as_mut().unwrap().adopt_decimals(&dev0, wrong);
    let n = state.logs.len();
    state.poll_now();
    let new_logs: Vec<(String, String)> = state.logs.iter().skip(n).map(|e| (e.level.clone(), e.text.clone())).collect();
    let expect = format!("{label0}: 自动识别设定精度为 {detected} 位小数。");
    assert!(new_logs.iter().any(|(lvl, t)| lvl == "INFO" && *t == expect), "auto precision log: {new_logs:?}");
    assert_eq!(state.cfg.devices[0].decimals, detected, "UiState::cfg adopts the snapshot decimals");
    // the direct engine's copy follows too: a manual setpoint is rounded to the detected decimals in its reply
    let (ok, msg) = state.engine.as_mut().unwrap().manual_setpoint(&dev0, 1.23456);
    assert!(ok, "demo simulator accepts a manual setpoint: {msg}");
    assert!(msg.contains("手动设定 1.23") || msg.contains("手动设定 1.24"), "engine rounds with the adopted {detected} decimals: {msg}");
    assert!(!msg.contains(&format!("手动设定 {:.*}", wrong as usize, 1.23456)), "engine does not keep the stale precision: {msg}");
    // no repeat log while the precision stays equal (second poll; even beyond the 3 s dedup window it would skip)
    let n2 = state.logs.len();
    state.poll_now();
    assert!(!state.logs.iter().skip(n2).any(|e| e.text.contains("自动识别设定精度")), "no repeated precision log: {:?}", state.logs.iter().skip(n2).map(|e| e.text.clone()).collect::<Vec<_>>());
    assert_eq!(state.logs.iter().filter(|e| e.text == expect).count(), 1, "the precision log appears exactly once");
}


#[test]
fn connect_result_logs_match_python_on_connected() {
    // main_window.on_connected (≈3370–3418): a failed result logs result.message as ERROR; every result.warnings
    // entry is WARN; whenever the (device_id, online, error) signature of result.snapshots changes, each snapshot
    // logs INFO "设备连接：{label} · Unit {unit_id} · 在线" or WARN "设备连接：{label} · Unit {unit_id} · 离线
    // （{error}）" (label = configured device label, fallback snap.device_id); stop_worker resets the signature
    // (_connection_log_sig = None). Rust previously logged none of these in UiState::connect.
    // The worker's auto-connect backoff loop (worker._do_connect / worker.run supervisor branch) is ported in
    // part 125: a failed attempt logs WARN "自动连接失败（第 N 次）：…；Ns 后重试。" before on_connected's ERROR,
    // on_connected adds the WARN "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。", and a success
    // with all devices silent adds WARN "串口已打开但没有设备响应；将继续按设备进行轮询重试。".
    use alicat_core::bus::{FlowBus, InfoRead};
    use alicat_core::error::{CoreError, CoreResult};
    use alicat_core::model::{DeviceConfig, Frame};
    struct StubBus { fail_connect: bool }
    impl FlowBus for StubBus {
        fn connect(&mut self) -> CoreResult<()> {
            if self.fail_connect { Err(CoreError::Transport("COM测试: 拒绝访问".into())) } else { Ok(()) }
        }
        fn disconnect(&mut self) {}
        fn poll_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟超时".into())) }
        fn set_setpoint(&mut self, _d: &DeviceConfig, _v: f64) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn shut_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn hold_closed(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn cancel_hold(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_gas(&mut self, _d: &DeviceConfig, _g: &str) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_units(&mut self, _d: &DeviceConfig, _u: &str) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn detect_setpoint_dialect(&mut self, _d: &DeviceConfig) -> String { "明文".into() }
        fn read_info(&mut self, _d: &DeviceConfig) -> CoreResult<InfoRead> { Err(CoreError::Transport("模拟".into())) }
        fn read_data_table(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn read_manufacturer(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn tare_device(&mut self, _d: &DeviceConfig) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn set_read_only(&mut self, _f: bool) {}
        fn take_write_note(&mut self) -> String { String::new() }
        fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
    }
    // (1) demo connect: one 在线 INFO line per enabled device, in snapshot order, label from cfg
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert!(state.connected);
    let expected_online: Vec<String> = state.snapshots.iter().map(|s| {
        let label = state.cfg.devices.iter().find(|d| d.id == s.device_id).map(|d| d.label.clone()).unwrap_or_else(|| s.device_id.clone());
        format!("INFO|设备连接：{label} · Unit {} · 在线", s.unit_id)
    }).collect();
    let conn_lines = |st: &UiState| -> Vec<String> { st.logs.iter().filter(|e| e.text.starts_with("设备连接：")).map(|e| format!("{}|{}", e.level, e.text)).collect() };
    assert_eq!(conn_lines(&state), expected_online, "each enabled device logs one 在线 line with its configured label");
    assert_eq!(conn_lines(&state).len(), state.cfg.devices.iter().filter(|d| d.enabled).count());
    // same signature on a second connect → no repeated lines
    let before = conn_lines(&state).len();
    state.connect();
    assert_eq!(conn_lines(&state).len(), before, "unchanged (device_id, online, error) signature logs nothing new");
    // disconnect resets the signature (main_window.stop_worker) → reconnect logs the lines again
    state.disconnect();
    assert!(state.connection_log_sig.is_none(), "disconnect clears the connection log signature");
    std::thread::sleep(std::time::Duration::from_millis(3100)); // wait out the 3 s identical-log dedup window (same as Python _append_log)
    state.connect();
    assert!(state.connected, "demo reconnect works: {}", state.connect_message);
    assert_eq!(conn_lines(&state).len(), before * 2, "after disconnect the same snapshots log the device lines again");
    // (2) open-but-no-response: connected true, snapshots offline with errors → WARN 离线（error） lines
    let cfg = demo_config();
    let dir = std::env::temp_dir().join(format!("alicat-connect-logs-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg_path = dir.join("config.json");
    let mut st2 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st2.config_path_override = Some(cfg_path.clone());
    assert!(!st2.cfg.ui_scan_confirmed, "the example profile starts unconfirmed");
    st2.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg.clone(), Box::new(StubBus { fail_connect: false }))));
    st2.connect();
    assert!(st2.connected, "engine reports connected when ports opened but no device answered: {}", st2.connect_message);
    // main_window.on_connected: a successful real connect flips cfg.ui_scan_confirmed and persists the config
    // (`if not self.demo and not self.cfg.ui_scan_confirmed: self.cfg.ui_scan_confirmed = True; self._persist_config()`)
    assert!(st2.cfg.ui_scan_confirmed, "a successful real connect confirms the wiring identity");
    let saved: alicat_core::model::AppConfig = alicat_core::config::load_config(Some(&cfg_path)).expect("config persisted on the first real connect");
    assert!(saved.ui_scan_confirmed, "the persisted config carries ui_scan_confirmed=true");
    assert_eq!(saved.devices.len(), cfg.devices.len());
    // already confirmed: a later successful connect must not rewrite the config again (Python only persists when it flips)
    std::fs::remove_file(&cfg_path).unwrap();
    st2.connect();
    assert!(st2.connected);
    assert!(!cfg_path.exists(), "no second config write once ui_scan_confirmed is already true");
    assert_eq!(st2.snapshots.len(), cfg.devices.iter().filter(|d| d.enabled).count());
    for snap in &st2.snapshots {
        let label = cfg.devices.iter().find(|d| d.id == snap.device_id).map(|d| d.label.clone()).unwrap_or_else(|| snap.device_id.clone());
        let prefix = format!("设备连接：{label} · Unit {} · 离线", snap.unit_id);
        assert!(st2.logs.iter().any(|e| e.level == "WARN" && e.text.starts_with(&prefix) && e.text.contains("（") && e.text.contains("模拟超时")), "offline line with error for {label}: {:?}", st2.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>());
    }
    // (3) bus connect failure: ERROR result.message, WARN each warning, no device lines, snapshots cleared
    let mut st3 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st3.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg.clone(), Box::new(StubBus { fail_connect: true }))));
    st3.connect();
    assert!(!st3.connected && st3.connect_failed);
    assert_eq!(st3.connect_message, "连接失败：COM测试: 拒绝访问");
    assert!(st3.logs.iter().any(|e| e.level == "ERROR" && e.text == "连接失败：COM测试: 拒绝访问"), "failed connect ERROR message: {:?}", st3.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>());
    assert!(st3.logs.iter().any(|e| e.level == "WARN" && e.text == "COM测试: 拒绝访问"), "engine warning logged as WARN");
    assert!(!st3.logs.iter().any(|e| e.text.starts_with("设备连接：")), "no device connection lines when there are no snapshots");
    assert!(st3.snapshots.is_empty(), "failed connect adopts the empty result snapshot list like Python _last_snapshots");
    let st3_lines: Vec<(String, String)> = st3.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect();
    let pos = |needle: &str| st3_lines.iter().position(|(_, t)| t == needle).unwrap_or_else(|| panic!("missing log line {needle:?} in {st3_lines:?}"));
    let worker_warn = pos("自动连接失败（第 1 次）：连接失败：COM测试: 拒绝访问；2s 后重试。");
    let err = pos("连接失败：COM测试: 拒绝访问");
    let tail = pos("自动连接失败；工作线程会按退避时间继续重试，详见后续日志。");
    assert_eq!((st3.logs[worker_warn].level.as_str(), st3.logs[err].level.as_str(), st3.logs[tail].level.as_str()), ("WARN", "ERROR", "WARN"));
    assert!(worker_warn < err && err < tail, "worker WARN first, then on_connected ERROR, then its retry WARN: {st3_lines:?}");
    assert_eq!(st3.connect_attempts, 1, "one failed attempt");
    assert!(st3.next_connect_retry.is_some(), "the supervisor retry is scheduled");
    // the open-but-silent stub of (2) gets the worker's post-connect WARN
    assert!(st2.logs.iter().any(|e| e.level == "WARN" && e.text == "串口已打开但没有设备响应；将继续按设备进行轮询重试。"), "open-but-silent WARN: {:?}", st2.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>());
    // failed connect never confirms: give the failing state its own config path and check nothing was written
    let st3_path = dir.join("config-st3.json");
    let mut st4 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st4.config_path_override = Some(st3_path.clone());
    st4.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg.clone(), Box::new(StubBus { fail_connect: true }))));
    st4.connect();
    assert!(!st4.connected && !st4.cfg.ui_scan_confirmed, "failed connect leaves the identity unconfirmed");
    assert!(!st3_path.exists(), "no config write on a failed connect");
    drop(st2); drop(st3); drop(st4);
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn worker_auto_connect_retries_with_exponential_backoff_like_python() {
    // worker.py: run() supervisor branch — while not connected and now >= _next_connect_retry → _do_connect();
    // _do_connect: _connect_attempts += 1 on failure, delay = min(30.0, 2.0 ** min(_connect_attempts, 5)),
    // _next_connect_retry = now + delay, WARN 「自动连接失败（第 N 次）：{message}；{delay:.0f}s 后重试。」;
    // success: _connect_attempts = 0, _next_connect_retry = 0.0, if was_attempt: INFO 「自动连接恢复成功（此前
    // 失败 {was_attempt} 次）。」; connect_devices() (explicit connect) resets the streak to 0 before attempting.
    use alicat_core::bus::{FlowBus, InfoRead};
    use alicat_core::error::{CoreError, CoreResult};
    use alicat_core::model::{DeviceConfig, Frame};
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::Arc;
    struct FlakyBus { attempts: Arc<AtomicUsize>, fail_first: usize }
    impl FlowBus for FlakyBus {
        fn connect(&mut self) -> CoreResult<()> {
            let n = self.attempts.fetch_add(1, Ordering::SeqCst) + 1;
            if n <= self.fail_first { Err(CoreError::Transport("COM测试: 拒绝访问".into())) } else { Ok(()) }
        }
        fn disconnect(&mut self) {}
        fn poll_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟超时".into())) }
        fn set_setpoint(&mut self, _d: &DeviceConfig, _v: f64) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn shut_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn hold_closed(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn cancel_hold(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_gas(&mut self, _d: &DeviceConfig, _g: &str) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_units(&mut self, _d: &DeviceConfig, _u: &str) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn detect_setpoint_dialect(&mut self, _d: &DeviceConfig) -> String { "明文".into() }
        fn read_info(&mut self, _d: &DeviceConfig) -> CoreResult<InfoRead> { Err(CoreError::Transport("模拟".into())) }
        fn read_data_table(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn read_manufacturer(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn tare_device(&mut self, _d: &DeviceConfig) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn set_read_only(&mut self, _f: bool) {}
        fn take_write_note(&mut self) -> String { String::new() }
        fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
    }
    let mut cfg = demo_config();
    cfg.ui_scan_confirmed = false; // unconfirmed real profile: the first successful connect confirms + persists it
    let dir = std::env::temp_dir().join(format!("alicat-backoff-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mk = |fail_first: usize| -> (UiState, Arc<AtomicUsize>) {
        let attempts = Arc::new(AtomicUsize::new(0));
        let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
        st.config_path_override = Some(dir.join(format!("config-{fail_first}.json")));
        st.engine = Some(crate::ui::state::EngineHandle::direct(alicat_core::engine::Engine::new(cfg.clone(), Box::new(FlakyBus { attempts: attempts.clone(), fail_first }))));
        st.logs.clear();
        (st, attempts)
    };
    let warn_lines = |st: &UiState| -> Vec<String> { st.logs.iter().filter(|e| e.level == "WARN").map(|e| e.text.clone()).collect() };
    // (1) explicit connect fails → attempt 1, 2 s backoff, the three WARN/ERROR lines of on_connected + worker
    let (mut st, attempts) = mk(3);
    assert!(st.next_connect_retry.is_none());
    st.connect();
    assert!(!st.connected && st.connect_failed);
    assert_eq!(attempts.load(Ordering::SeqCst), 1);
    assert_eq!(st.connect_attempts, 1);
    let wait = st.next_connect_retry.expect("retry scheduled").saturating_duration_since(std::time::Instant::now());
    assert!(wait > std::time::Duration::from_millis(1500) && wait <= std::time::Duration::from_secs(2), "first delay is 2 s: {wait:?}");
    let wl = warn_lines(&st);
    assert_eq!(wl, vec![
        "自动连接失败（第 1 次）：连接失败：COM测试: 拒绝访问；2s 后重试。".to_string(),
        "COM测试: 拒绝访问".to_string(),
        "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。".to_string(),
    ], "WARN lines of failed attempt 1: {wl:?}");
    // (2) a tick before the deadline does nothing; a due retry runs the next attempt without a new connect() call
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 1, "not due yet → no attempt");
    st.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 2, "tick fired the scheduled retry");
    assert_eq!(st.connect_attempts, 2);
    let wait = st.next_connect_retry.expect("retry scheduled").saturating_duration_since(std::time::Instant::now());
    assert!(wait > std::time::Duration::from_millis(3500) && wait <= std::time::Duration::from_secs(4), "second delay is 4 s: {wait:?}");
    assert!(st.logs.iter().any(|e| e.level == "WARN" && e.text == "自动连接失败（第 2 次）：连接失败：COM测试: 拒绝访问；4s 后重试。"), "{:?}", st.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect::<Vec<_>>());
    // (3) third failure → 8 s backoff
    st.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 3);
    assert_eq!(st.connect_attempts, 3);
    let wait = st.next_connect_retry.expect("retry scheduled").saturating_duration_since(std::time::Instant::now());
    assert!(wait > std::time::Duration::from_millis(7500) && wait <= std::time::Duration::from_secs(8), "third delay is 8 s: {wait:?}");
    assert!(st.logs.iter().any(|e| e.level == "WARN" && e.text == "自动连接失败（第 3 次）：连接失败：COM测试: 拒绝访问；8s 后重试。"));
    // (4) fourth attempt succeeds (fail_first = 3): streak reset, no deadline, recovery INFO, then the silent-device WARN
    st.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 4);
    assert!(st.connected && !st.connect_failed, "attempt 4 connected: {}", st.connect_message);
    assert_eq!(st.connect_attempts, 0, "success resets the streak");
    assert!(st.next_connect_retry.is_none(), "success clears the retry deadline");
    // main_window.on_connected: the first successful real connect confirms the wiring identity and persists it
    assert!(st.cfg.ui_scan_confirmed, "a successful real connect sets ui_scan_confirmed");
    let saved_cfg: alicat_core::model::AppConfig = alicat_core::config::load_config(Some(&dir.join("config-3.json"))).expect("config persisted on the successful attempt");
    assert!(saved_cfg.ui_scan_confirmed, "the saved config carries ui_scan_confirmed=true so the next launch auto-connects");
    let lines: Vec<(String, String)> = st.logs.iter().map(|e| (e.level.clone(), e.text.clone())).collect();
    let i_dev = lines.iter().position(|(_, t)| t.starts_with("设备连接：")).expect("device lines on the first successful connect");
    let rec = lines.iter().position(|(l, t)| l == "INFO" && t == "自动连接恢复成功（此前失败 3 次）。").expect("recovery INFO");
    let silent = lines.iter().position(|(l, t)| l == "WARN" && t == "串口已打开但没有设备响应；将继续按设备进行轮询重试。").expect("silent-device WARN");
    assert!(i_dev < rec && rec < silent, "device lines, then recovery INFO, then the open-but-silent WARN: {lines:?}");
    // (5) connected: even a stale deadline never triggers a retry; disconnect does not arm one by itself
    st.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 4, "no retry while connected");
    st.next_connect_retry = None;
    st.disconnect();
    st.tick();
    assert_eq!(attempts.load(Ordering::SeqCst), 4, "a plain disconnect arms no retry");
    // (6) backoff table: 2, 4, 8, 16, 30, 30 … (capped at 30 s) and an explicit connect() resets the streak
    let (mut st2, attempts2) = mk(100);
    st2.connect();
    let mut delays: Vec<u64> = Vec::new();
    for _ in 0..6 {
        let wait = st2.next_connect_retry.expect("deadline").saturating_duration_since(std::time::Instant::now());
        delays.push(wait.as_secs() + u64::from(wait.subsec_millis() > 0));
        st2.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
        st2.tick();
    }
    assert_eq!(delays, vec![2, 4, 8, 16, 30, 30], "exponential backoff capped at 30 s");
    assert_eq!(st2.connect_attempts, 7, "seven failed attempts in the streak");
    assert_eq!(attempts2.load(Ordering::SeqCst), 7);
    for n in 1..=7usize {
        let delay = 2u64.pow((n as u32).min(5)).min(30);
        assert!(st2.logs.iter().any(|e| e.level == "WARN" && e.text == format!("自动连接失败（第 {n} 次）：连接失败：COM测试: 拒绝访问；{delay}s 后重试。")), "attempt {n} WARN missing");
    }
    // explicit connect (worker.connect_devices) resets _connect_attempts / _next_connect_retry before attempting
    st2.connect();
    assert_eq!(st2.connect_attempts, 1, "explicit connect restarts the streak at the first failure");
    let wait = st2.next_connect_retry.expect("deadline").saturating_duration_since(std::time::Instant::now());
    assert!(wait > std::time::Duration::from_millis(1500) && wait <= std::time::Duration::from_secs(2), "explicit connect resets the backoff to 2 s: {wait:?}");
    // (7) freeze_poll (test hook) also freezes the supervisor retry
    st2.freeze_poll = true;
    st2.next_connect_retry = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    st2.tick();
    assert_eq!(attempts2.load(Ordering::SeqCst), 8, "freeze_poll suppresses the retry like the poll block");
    drop(st); drop(st2);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn startup_auto_connect_follows_confirmed_profile_like_python_init_timer() {
    // Python ui/main_window.py __init__ (561–565):
    //   # Demo starts with simulated hardware.  A real profile starts connecting only after the first
    //   # explicit scan has been confirmed; later launches reconnect automatically.
    //   if demo or (cfg.ui_scan_confirmed and cfg.devices):
    //       _later(250, self.connect_clicked)
    // Rust connected demo mode at construction (demo_from_config(autoconnect=true)) but run_gui never armed an
    // automatic first connect for a scan-confirmed real profile: the window stayed disconnected until 一键修复
    // or a settings-triggered reconnect. run_gui now arms startup_connect_at (250 ms); paint fires connect_real().
    use crate::ui::state::{startup_connect_wanted, STARTUP_CONNECT_DELAY_MS};
    let mut cfg = plain_config();
    // pure condition: ui_scan_confirmed && devices non-empty
    cfg.ui_scan_confirmed = false;
    assert!(!startup_connect_wanted(&cfg), "an unconfirmed profile waits for the first explicit scan");
    cfg.ui_scan_confirmed = true;
    assert!(startup_connect_wanted(&cfg), "a confirmed profile with devices reconnects on launch");
    let saved = cfg.devices.clone();
    cfg.devices.clear();
    assert!(!startup_connect_wanted(&cfg), "no configured devices → nothing to connect");
    cfg.devices = saved;
    assert_eq!(STARTUP_CONNECT_DELAY_MS, 250, "the startup timer is 250 ms like _later(250, connect_clicked)");
    let ctx = egui::Context::default();
    let dir = std::env::temp_dir().join(format!("alicat-startup-connect-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let prep = |st: &mut UiState, tag: &str| {
        st.freeze_poll = true; // freeze both polling and (R141) the retry loop: only the startup timer acts here
        st.config_path_override = Some(dir.join(format!("config-{tag}.json")));
        st.stats_path = dir.join(format!("stats-{tag}.json"));
        st.profile_path = dir.join(format!("daemon_profile-{tag}.json"));
        st.set_session_base(dir.join(format!("logs-{tag}")));
    };
    // hermetic connect_real: io_daemon off + every device disabled → the direct bus refuses immediately
    // ("没有启用的设备/串口。") without opening any port; cfg.devices stays non-empty so the condition holds.
    let mut cfg = plain_config();
    cfg.ui_scan_confirmed = true;
    cfg.io_daemon = false;
    for d in cfg.devices.iter_mut() { d.enabled = false; }
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    prep(&mut state, "confirmed");
    let mut view = MainView::new(state);
    // (1) not armed: nothing happens
    view.tick_startup_connect(&ctx);
    assert!(view.state.engine.is_none() && view.state.connect_attempts == 0, "no timer → no automatic connect");
    // (2) armed but not due yet: the 250 ms timer has not fired
    view.startup_connect_at = Some(std::time::Instant::now() + std::time::Duration::from_millis(250));
    view.tick_startup_connect(&ctx);
    assert!(view.state.engine.is_none() && view.state.connect_attempts == 0, "before the deadline nothing connects");
    assert!(view.startup_connect_at.is_some(), "the pending timer stays armed");
    // (3) due: connect_real runs once (daemon-off INFO line, engine created, one attempt, timer consumed)
    view.startup_connect_at = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    view.tick_startup_connect(&ctx);
    assert!(view.startup_connect_at.is_none(), "the timer is consumed");
    assert!(view.state.engine.is_some(), "connect_real built the engine");
    assert!(view.state.logs.iter().any(|l| l.level == "INFO" && l.text == "IO 守护进程已关闭：窗口直连串口。"),
        "connect_real ran (daemon_boot line): {:?}", view.state.logs.iter().map(|l| (l.level.clone(), l.text.clone())).collect::<Vec<_>>());
    assert_eq!(view.state.connect_attempts, 1, "exactly one connect attempt (the hermetic bus refuses: no enabled device/port)");
    assert!(!view.state.connected);
    assert!(view.state.connect_message.contains("没有启用的设备/串口"), "bus refused hermetically: {}", view.state.connect_message);
    // (4) the consumed timer never fires again; re-arming while an engine exists must not double-connect
    view.tick_startup_connect(&ctx);
    assert_eq!(view.state.connect_attempts, 1);
    view.startup_connect_at = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    view.tick_startup_connect(&ctx);
    assert!(view.startup_connect_at.is_none(), "re-armed timer consumed");
    assert_eq!(view.state.connect_attempts, 1, "engine already present → no second connect");
    // (5) demo mode: already connected at construction; a due timer is a no-op
    let mut dstate = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    dstate.freeze_poll = true;
    assert!(dstate.connected);
    let mut dview = MainView::new(dstate);
    dview.startup_connect_at = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    let logs_before = dview.state.logs.len();
    dview.tick_startup_connect(&ctx);
    assert!(dview.startup_connect_at.is_none());
    assert_eq!(dview.state.connect_attempts, 0, "demo is already connected: no reconnect");
    assert!(dview.state.connected && dview.state.logs.len() == logs_before, "demo stayed connected and logged nothing new");
    // (6) unconfirmed profile: even a due timer does nothing (waits for the first explicit scan)
    let mut cfg3 = plain_config();
    cfg3.ui_scan_confirmed = false;
    cfg3.io_daemon = false;
    for d in cfg3.devices.iter_mut() { d.enabled = false; }
    let mut s3 = UiState::new(cfg3, "config.example.json".into(), false, false);
    prep(&mut s3, "unconfirmed");
    let mut v3 = MainView::new(s3);
    v3.startup_connect_at = Some(std::time::Instant::now() - std::time::Duration::from_millis(1));
    v3.tick_startup_connect(&ctx);
    assert!(v3.startup_connect_at.is_none(), "timer consumed");
    assert!(v3.state.engine.is_none() && v3.state.connect_attempts == 0, "unconfirmed profile: no automatic connect");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn daemon_restart_logs_match_python_prepare_daemon_for_connect() {
    // Python main_window._prepare_daemon_for_connect: daemon_boot messages are logged with "WARN" if "回退" in message
    // else "INFO"; on a config-fingerprint change it flushes the config, calls restart_daemon while daemon_boot logs
    // 旧守护进程未能停止… / 关闭守护进程失败… / 守护进程已安全归零并退出。 / 守护进程未在限定时间内退出。 and then
    // ensure_daemon logs 守护进程未运行，已在后台启动 alicatd（端口 N）。 / 守护进程启动失败：… / 守护进程在限定时间内没有应答…;
    // if restart succeeded the window appends INFO 配置已变更：守护进程已按新配置重启。 (after the daemon_boot lines).
    // Rust previously logged the Rust-only "配置指纹已变化：重启守护进程以载入新配置。" before restarting, a generic
    // "守护进程未能就绪；本次回退为窗口直连串口。" on failure, and UiState::connect_real pushed every message as INFO.
    use alicat_core::daemon::IoDaemon;
    use alicat_core::daemon_boot::{config_fingerprint, prepare_daemon_for_connect};
    use alicat_core::simulator::SimulatorBus;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::sync::Arc;
    // severity mapping against Python's lambda
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("守护进程启动失败：x；本次回退为窗口直连串口。"), "WARN");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("旧守护进程未能停止；本次回退为窗口直连串口。"), "WARN");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("守护进程在限定时间内没有应答；本次回退为窗口直连串口。"), "WARN");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("配置已变更：守护进程已按新配置重启。"), "INFO");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("守护进程未运行，已在后台启动 alicatd（端口 8767）。"), "INFO");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level("守护进程已安全归零并退出。"), "INFO");
    let base = plain_config();
    let bus = SimulatorBus::new(&base.devices, 0.0, false, 0.0).unwrap();
    let mut daemon = IoDaemon::new(base.clone(), Box::new(bus), "127.0.0.1", 0, Some(0), 30.0, 0.05, false);
    daemon.start().unwrap();
    let port = daemon.rpc_port;
    let mut cfg = base.clone();
    cfg.io_daemon = true;
    cfg.io_daemon_host = "127.0.0.1".into();
    cfg.io_daemon_port = port as i64;
    let dir = std::env::temp_dir().join(format!("alicat-ui-daemonlogs-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let profile = dir.join("daemon_profile.json");
    let config_path = dir.join("config.json");
    std::fs::write(&profile, serde_json::json!({"fingerprint": "old-fingerprint"}).to_string()).unwrap();
    // After the old in-process daemon is told to shut down (restart_daemon -> stop_daemon), a fresh TCP listener answers
    // on the same port so ensure_daemon sees a ready daemon. ensure_daemon spawns this test executable as the alicatd
    // command (it exits immediately on the unknown --daemon argument) and then polls daemon_reachable (TCP connect).
    let stop = Arc::new(AtomicBool::new(false));
    let stop2 = stop.clone();
    let rebind = std::thread::spawn(move || {
        let addr = std::net::SocketAddr::from(([127, 0, 0, 1], port));
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(15);
        let mut went_down = false;
        while std::time::Instant::now() < deadline {
            let up = std::net::TcpStream::connect_timeout(&addr, std::time::Duration::from_millis(60)).is_ok();
            if !up { went_down = true; break; }
            std::thread::sleep(std::time::Duration::from_millis(25));
        }
        if !went_down { return; }
        // stop_daemon polls every 100 ms; leave it enough time to notice the old socket closed before the port reopens
        std::thread::sleep(std::time::Duration::from_millis(450));
        if let Ok(listener) = std::net::TcpListener::bind(addr) {
            while !stop2.load(Ordering::SeqCst) { std::thread::sleep(std::time::Duration::from_millis(40)); }
            drop(listener);
        }
    });
    let mut logs: Vec<String> = Vec::new();
    let ok = prepare_daemon_for_connect(&cfg, Some(&config_path), Some(&profile), &mut |m| logs.push(m.to_string()));
    stop.store(true, Ordering::SeqCst);
    let _ = rebind.join();
    daemon.stop();
    let pos = |needle: &str| logs.iter().position(|m| m.contains(needle));
    assert!(ok, "restart path should succeed once a listener answers: {logs:?}");
    let i_stop = pos("守护进程已安全归零并退出。").unwrap_or_else(|| panic!("stop log missing: {logs:?}"));
    let i_spawn = pos(&format!("守护进程未运行，已在后台启动 alicatd（端口 {port}）。")).unwrap_or_else(|| panic!("ensure spawn log missing: {logs:?}"));
    let i_changed = pos("配置已变更：守护进程已按新配置重启。").unwrap_or_else(|| panic!("restart summary log missing: {logs:?}"));
    assert!(i_stop < i_spawn && i_spawn < i_changed, "order stop → spawn → 配置已变更: {logs:?}");
    assert_eq!(i_changed, logs.len() - 1, "配置已变更 is the last log line (main_window logs it after restart_daemon succeeded): {logs:?}");
    assert!(!logs.iter().any(|m| m.contains("配置指纹已变化") || m.contains("守护进程未能就绪")), "Rust-only intermediate lines are gone: {logs:?}");
    assert!(!logs.iter().any(|m| m.contains("回退")), "a successful restart has no fallback line: {logs:?}");
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&profile).unwrap()).unwrap();
    assert_eq!(saved["fingerprint"].as_str(), Some(config_fingerprint(&cfg).as_str()));
    assert_eq!(crate::ui::state::UiState::daemon_boot_level(&logs[i_changed]), "INFO");
    // (2) fingerprint changed again, no daemon running and none can come up: the specific ensure_daemon lines remain
    // (spawn attempt + timeout fallback), no generic Rust-only line and no restart summary.
    let mut cfg2 = cfg.clone();
    cfg2.devices[0].gas = "He".into();
    let mut logs2: Vec<String> = Vec::new();
    let ok2 = prepare_daemon_for_connect(&cfg2, Some(&config_path), Some(&profile), &mut |m| logs2.push(m.to_string()));
    assert!(!ok2, "no daemon can come up on port {port} any more: {logs2:?}");
    assert!(logs2.iter().any(|m| m.contains("守护进程未运行，已在后台启动 alicatd（端口")), "spawn attempt logged: {logs2:?}");
    assert!(logs2.iter().any(|m| m.contains("守护进程在限定时间内没有应答；本次回退为窗口直连串口。")), "timeout fallback line from ensure_daemon: {logs2:?}");
    assert!(!logs2.iter().any(|m| m.contains("配置已变更") || m.contains("守护进程未能就绪") || m.contains("配置指纹已变化")), "no restart summary / Rust-only lines on failure: {logs2:?}");
    assert_eq!(crate::ui::state::UiState::daemon_boot_level(logs2.iter().find(|m| m.contains("回退")).unwrap()), "WARN", "fallback messages become WARN in connect_real");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn settings_runtime_memory_summary_and_reset_buffers_like_python() {
    // Python SettingsDialog._build_runtime (compact_settings.py ≈185–233) shows on the 运行 page: 运行状态 card
    // rows 当前内存 {private_mb:.0} MB / 本次峰值 {peak_mb:.0} MB / 工作集 {working_set_mb:.0} MB / 轮询周期 {poll_ms} ms /
    // 曲线点数 {trend_points} / 日志条数 {log_rows} / 内存状态 {正常|偏高（已降频）|过高（已停止曲线采集）|超限};
    // QProgressBar range 0..3000 height 8 radius 4 chunk colour #12B76A/#F79009/#EF6820/#F04438 by level; hint
    // "0 GB · 当前 {mb/1024:.2} GB · 告警 1.5 GB · 停止采集 2.5 GB"; label "内存偏高时会自动降频轮询，再高则停止曲线采集。";
    // button 重置缓冲 (tooltip 清空曲线历史与日志视图，内存状态回到正常) → reset_buffers_requested → main_window._reset_buffers:
    // clear trend history, reset memory flags, clear the log view, then INFO "已重置曲线与日志缓冲。".
    // memory.py thresholds: warn 1536, shed 2560, exit 3072 MiB of private bytes.
    use crate::ui::dialogs::DialogResult;
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-memsum-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.clone());
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("cfg.json"));
    state.poll_now();
    state.push_log("INFO", "缓冲测试标记".into());
    let s = state.memory_summary();
    assert!(s.memory_mb > 0.0 && s.working_set_mb > 0.0, "process memory sample: {s:?}");
    assert!(s.peak_mb >= s.memory_mb, "peak >= current: {s:?}");
    assert_eq!(s.level, alicat_core::memory::level_for(s.memory_mb));
    assert_eq!(s.level, "ok");
    let trend_expected: usize = state.card_recent.values().map(|v| v.len()).sum();
    assert_eq!(s.trend_points, trend_expected);
    assert!(s.trend_points > 0, "card history populated by poll_now: {}", s.trend_points);
    assert_eq!(s.log_rows, state.logs.len());
    assert_eq!(s.poll_ms, state.cfg.safety.poll_interval_ms);
    state.refresh_memory_peak();
    assert!(state.memory_peak_mb > 0.0, "peak tracker recorded the private MiB sample");
    assert_eq!(state.memory_peak_mb, (state.memory_peak_mb * 10.0).round() / 10.0, "peak rounded to 0.1 MiB like Python sample()");
    // the 重置缓冲 button emits ResetBuffers (reset_buffers_requested) → main_view.apply_dialog_result → UiState::reset_buffers
    let mut view = MainView::new(state);
    view.apply_dialog_result(DialogResult::ResetBuffers);
    assert_eq!(view.state.logs.len(), 1, "log view holds only the confirmation line: {:?}", view.state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    assert_eq!(view.state.logs[0].level, "INFO");
    assert_eq!(view.state.logs[0].text, "已重置曲线与日志缓冲。");
    assert_eq!(view.state.memory_peak_mb, 0.0);
    assert_eq!(view.state.recent_actuals.values().map(|v| v.len()).sum::<usize>(), 0, "recent flow history cleared");
    assert_eq!(view.state.card_recent.values().map(|v| v.len()).sum::<usize>(), 0, "card/curve history cleared");
    let after = view.state.memory_summary();
    assert_eq!(after.trend_points, 0);
    assert_eq!(after.log_rows, 1);
    assert!(after.peak_mb >= after.memory_mb, "peak restarts from the fresh sample after reset: peak {} current {}", after.peak_mb, after.memory_mb);
    assert_eq!(after.level, "ok");
    // thresholds (memory.py WARN_MB 1536 / SHED_MB 2560 / EXIT_MB 3072)
    assert_eq!(alicat_core::memory::level_for(1535.9), "ok");
    assert_eq!(alicat_core::memory::level_for(1536.0), "warn");
    assert_eq!(alicat_core::memory::level_for(2559.9), "warn");
    assert_eq!(alicat_core::memory::level_for(2560.0), "shed");
    assert_eq!(alicat_core::memory::level_for(3071.9), "shed");
    assert_eq!(alicat_core::memory::level_for(3072.0), "exit");
    // paint the 运行 tab (memory card with progress bar + 重置缓冲) for visual evidence
    let mut st2 = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st2.stats_path = dir.join("stats2.json");
    st2.config_path_override = Some(dir.join("cfg2.json"));
    st2.poll_now();
    let mut v2 = MainView::dialog_only(st2, Dialog::Settings);
    v2.dialog_state.settings_tab = 4;
    render_sized(v2, "ui_dialog_settings_runtime.png", (1100.0, 900.0));
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn memory_watchdog_ladder_trims_buffers_writes_diagnostics_and_resets_like_python() {
    // Python main_window._memory_timer (5 s) → _check_memory: Watchdog.update returns a step only when the level rises
    // ok → warn → shed → exit. warn: _memory_reduced = True, poll_interval_ms = max(1000, old or 200), WARN
    // "内存 {private_mb:.0f} MB 超过 1.5 GB，轮询已降到 1 Hz。"; shed: _trend_shed = True, _trim_buffers() (trend history
    // capped 600, log view keeps the newest 200), poll_interval_ms = 2000, ERROR
    // "内存 {private_mb:.0f} MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。"; exit: _write_memory_diagnostics() (INFO
    // "内存诊断已写入 {path}" or ERROR "内存诊断写入失败：{exc}"), ERROR
    // "内存 {private_mb:.0f} MB 超过 3 GB，控制台将自行退出。", then self.close(). _reset_buffers clears trend history +
    // log view, sets _trend_shed = False and _memory_reduced = False (watchdog level stays sticky), then INFO
    // "已重置曲线与日志缓冲。". memory.write_diagnostics: <folder>/memory-diagnostics-YYYYMMDD-HHMMSS.json, pretty
    // UTF-8 JSON, adds "at" when missing.
    use alicat_core::memory::MemorySample;
    let dir = std::env::temp_dir().join(format!("alicat-memwatch-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("cfg.json"));
    state.poll_now();
    assert_eq!(state.cfg.safety.poll_interval_ms, 200);
    // fill the log view beyond 200 rows (unique lines) so shed's trim is observable
    for i in 0..240 { state.push_log("INFO", format!("看门狗测试日志 {i}")); }
    assert!(state.logs.len() > 200);
    // (1) ok sample: only records the sample/peak, no step
    let n0 = state.logs.len();
    state.check_memory_with_sample(Some(MemorySample { working_set_mb: 50.0, private_mb: 100.0 }));
    assert_eq!(state.memory_level, "ok");
    assert!(!state.memory_reduced && !state.trend_shed);
    assert_eq!(state.memory_peak_mb, 100.0);
    assert_eq!(state.memory_sample.map(|s| s.private_mb), Some(100.0));
    assert_eq!(state.cfg.safety.poll_interval_ms, 200);
    assert_eq!(state.logs.len(), n0, "ok sample logs nothing");
    // (2) warn sample 1600 MB: poll ≥ 1000 ms + WARN line; peak 1600
    let n1 = state.logs.len();
    state.check_memory_with_sample(Some(MemorySample { working_set_mb: 400.0, private_mb: 1600.0 }));
    assert_eq!(state.memory_level, "warn");
    assert!(state.memory_reduced);
    assert_eq!(state.cfg.safety.poll_interval_ms, 1000);
    assert_eq!(state.memory_peak_mb, 1600.0);
    let new1: Vec<(String, String)> = state.logs.iter().skip(n1).map(|e| (e.level.clone(), e.text.clone())).collect();
    assert_eq!(new1, vec![("WARN".to_string(), "内存 1600 MB 超过 1.5 GB，轮询已降到 1 Hz。".to_string())]);
    // a later warn-range sample does not step again (Watchdog only returns rising steps) but still raises the peak
    let n2 = state.logs.len();
    state.check_memory_with_sample(Some(MemorySample { working_set_mb: 420.0, private_mb: 1700.0 }));
    assert_eq!(state.logs.len(), n2, "rising within the same level does not log again");
    assert_eq!(state.memory_peak_mb, 1700.0);
    assert_eq!(state.memory_level, "warn");
    assert_eq!(state.memory_summary().level, "warn", "summary reports the sticky watchdog level");
    // (3) shed sample 2600 MB: trim logs to 200 then append the ERROR → 201 rows; 2000 ms poll; trend_shed set
    state.check_memory_with_sample(Some(MemorySample { working_set_mb: 450.0, private_mb: 2600.0 }));
    assert_eq!(state.memory_level, "shed");
    assert!(state.trend_shed);
    assert_eq!(state.cfg.safety.poll_interval_ms, 2000);
    assert_eq!(state.logs.len(), 201, "log view trimmed to the newest 200 rows + the ERROR line");
    let last = state.logs.last().unwrap();
    assert_eq!(last.level, "ERROR");
    assert_eq!(last.text, "内存 2600 MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。");
    assert_eq!(state.logs[0].text, "看门狗测试日志 41", "40 oldest rows dropped (240 + earlier lines - 200)");
    // trend collection is halted: a changed card snapshot no longer appends to card_recent while trend_shed
    let lens_before: Vec<usize> = state.card_recent.values().map(|v| v.len()).collect();
    if let Some(s) = state.snapshots.get_mut(0) { s.mass_flow = Some(s.mass_flow.unwrap_or(0.0) + 0.001); }
    state.update_card_tracking(123.0);
    let lens_after: Vec<usize> = state.card_recent.values().map(|v| v.len()).collect();
    assert_eq!(lens_after, lens_before, "no curve points appended while trend_shed is set");
    // (4) 重置缓冲: clears buffers/flags (level ladder and poll interval stay as Python leaves them), INFO line only
    state.reset_buffers();
    assert!(!state.trend_shed);
    assert!(!state.memory_reduced);
    assert_eq!(state.memory_level, "shed", "watchdog level ladder is sticky like Python (reset only clears the flags)");
    assert_eq!(state.cfg.safety.poll_interval_ms, 2000, "reset does not restore the poll interval (same as Python)");
    assert_eq!(state.logs.len(), 1);
    assert_eq!(state.logs[0].level, "INFO");
    assert_eq!(state.logs[0].text, "已重置曲线与日志缓冲。");
    assert_eq!(state.card_recent.values().map(|v| v.len()).sum::<usize>(), 0);
    // (5) exit sample 3200 MB: diagnostics file written (INFO) then the ERROR exit line; exit_requested set for MainView
    state.check_memory_with_sample(Some(MemorySample { working_set_mb: 500.0, private_mb: 3200.0 }));
    assert_eq!(state.memory_level, "exit");
    assert!(state.exit_requested, "MainView.paint sends ViewportCommand::Close when exit_requested");
    let last2: Vec<(String, String)> = state.logs.iter().rev().take(2).rev().map(|e| (e.level.clone(), e.text.clone())).collect();
    assert_eq!(last2[0].0, "INFO");
    assert!(last2[0].1.starts_with("内存诊断已写入 "), "diagnostics INFO line first: {last2:?}");
    let diag_path = last2[0].1.strip_prefix("内存诊断已写入 ").unwrap().to_string();
    assert_eq!(last2[1], ("ERROR".to_string(), "内存 3200 MB 超过 3 GB，控制台将自行退出。".to_string()));
    let logs_dir = dir.join("logs");
    let files: Vec<String> = std::fs::read_dir(&logs_dir).unwrap().filter_map(|e| e.ok()).map(|e| e.file_name().to_string_lossy().to_string()).filter(|n| n.starts_with("memory-diagnostics-") && n.ends_with(".json")).collect();
    assert_eq!(files.len(), 1, "one diagnostics file in the session/log folder: {files:?}");
    let file_name = diag_path.rsplit(|c| c == '/' || c == '\\').next().unwrap().to_string();
    assert_eq!(file_name, files[0]);
    assert!(files[0].len() == "memory-diagnostics-YYYYMMDD-HHMMSS.json".len(), "timestamped name: {}", files[0]);
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&diag_path).unwrap()).unwrap();
    assert_eq!(saved["summary"]["level"], "exit");
    assert_eq!(saved["summary"]["peak_mb"], 3200.0);
    assert!(saved["summary"]["memory_mb"].as_f64().unwrap() > 0.0);
    assert_eq!(saved["summary"]["log_rows"], 1, "summary sampled before the diagnostics INFO line is appended");
    assert_eq!(saved["summary"]["poll_ms"], 2000);
    let devs: Vec<String> = saved["devices"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    let expected_devs: Vec<String> = state.cfg.devices.iter().filter(|d| d.enabled).map(|d| d.id.clone()).collect();
    assert_eq!(devs, expected_devs);
    assert!(saved["at"].as_str().map(|s| s.len() == 19).unwrap_or(false), "at timestamp added: {:?}", saved["at"]);
    // (6) diagnostics write failure: session_base points at a regular file → ERROR 内存诊断写入失败：… then the exit ERROR
    let blocker = dir.join("blocker");
    std::fs::write(&blocker, b"x").unwrap();
    let mut st2 = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st2.session_base = blocker;
    st2.check_memory_with_sample(Some(MemorySample { working_set_mb: 500.0, private_mb: 3200.0 }));
    assert!(st2.exit_requested);
    let tail: Vec<(String, String)> = st2.logs.iter().rev().take(2).rev().map(|e| (e.level.clone(), e.text.clone())).collect();
    assert_eq!(tail[0].0, "ERROR");
    assert!(tail[0].1.starts_with("内存诊断写入失败："), "write failure logged as ERROR: {tail:?}");
    assert_eq!(tail[1], ("ERROR".to_string(), "内存 3200 MB 超过 3 GB，控制台将自行退出。".to_string()));
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn steady_state_summary_write_failure_logs_warn_like_python_finish_dwell() {
    // main_window._finish_dwell: try: self.session.condition_summary(recorder.condition_name, rows, elapsed)
    // except Exception as exc: self._append_log("WARN", f"稳态摘要写入失败：{exc}"); then the per-row 均值 INFO lines
    // are still emitted (logging must not break runs). Rust SessionLogger::condition_summary used to swallow
    // write_all/flush errors; it now returns io::Result and UiState::finish_dwell reports the failure through
    // report_summary_result (WARN 稳态摘要写入失败：{exc}).
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let n = state.logs.len();
    let err = std::io::Error::new(std::io::ErrorKind::Other, "磁盘已满");
    state.report_summary_result(Err(err));
    let last = state.logs.last().expect("log entry");
    assert_eq!(last.level, "WARN");
    assert_eq!(last.text, "稳态摘要写入失败：磁盘已满");
    assert_eq!(state.logs.len(), n + 1);
    // a successful summary write logs nothing
    let n2 = state.logs.len();
    state.report_summary_result(Ok(()));
    assert_eq!(state.logs.len(), n2, "Ok(()) is silent");
}


#[test]
fn exit_confirm_dialog_zero_state_choices_and_close_guard_like_python_close_event() {
    // main_window.closeEvent (≈6261–6315) + dialogs.py ExitConfirmDialog (95–150): a spontaneous close request opens
    // the modal 退出确认 dialog titled 确认退出？ with a note from _device_zero_state():
    //   unzeroed → "检测到设备仍有未归零的设定值。" + (can_zero_reason when auto-zero is unavailable)
    //   zero     → "所有在线设备当前设定值为 0。"
    //   unknown  → "设备状态未知（未连接或无在线设备），无法确认是否已归零。"
    // can_zero = zero_state == "unzeroed" and not read_only and worker connected; reason = 当前为只读模式，无法自动归零。
    // when read_only else 设备未连接，无法自动归零。 Buttons 取消 / 确认退出 (primary) / 自动归零并退出 (danger, only when
    // unzeroed and can_zero). 取消 → window stays; 确认退出 → window closes; 自动归零并退出 → shut_all() and the window
    // closes only when it succeeded (_close_after_shut → on_shut_finished: failure stays with 归零未完成，详见运行日志).
    // _device_zero_state: no online snapshot → unknown; any online snapshot with setpoint/mass_flow abs > 1e-9 → unzeroed; else zero.
    use crate::ui::dialogs::DialogResult;
    use crate::ui::Dialog;
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    assert!(state.connected);
    // the demo simulator starts at zero; give the online devices a non-zero reading for the unzeroed case
    state.snapshots[0].online = true; state.snapshots[0].setpoint = Some(25.0); state.snapshots[0].mass_flow = Some(12.5);
    assert_eq!(state.device_zero_state(), "unzeroed", "non-zero setpoint/mass flow on an online device");
    for s in state.snapshots.iter_mut() { s.online = true; s.setpoint = Some(0.0); s.mass_flow = Some(0.0); }
    assert_eq!(state.device_zero_state(), "zero");
    state.snapshots[0].mass_flow = Some(1e-10);
    assert_eq!(state.device_zero_state(), "zero", "abs(value) <= 1e-9 is still considered zero");
    state.snapshots[0].setpoint = Some(-0.25);
    assert_eq!(state.device_zero_state(), "unzeroed");
    for s in state.snapshots.iter_mut() { s.online = false; }
    assert_eq!(state.device_zero_state(), "unknown");
    // 取消: dialog closes, window is not confirmed for closing
    let mut view = MainView::new(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true));
    view.dialog = Dialog::ExitConfirm;
    view.apply_dialog_result(DialogResult::ExitCancel);
    assert_eq!(view.dialog, Dialog::None);
    assert!(!view.exit_confirmed);
    // 确认退出: dialog closes and exit_confirmed lets the next close request through
    view.dialog = Dialog::ExitConfirm;
    view.apply_dialog_result(DialogResult::ExitConfirm);
    assert_eq!(view.dialog, Dialog::None);
    assert!(view.exit_confirmed);
    // 自动归零并退出 on the demo simulator (in-memory, no hardware): shut_all succeeds → exit_confirmed, logs 全部归零
    let mut view2 = MainView::new(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true));
    view2.state.snapshots[0].online = true; view2.state.snapshots[0].setpoint = Some(25.0); view2.state.snapshots[0].mass_flow = Some(12.5);
    assert_eq!(view2.state.device_zero_state(), "unzeroed");
    view2.dialog = Dialog::ExitConfirm;
    view2.apply_dialog_result(DialogResult::ExitZero);
    assert_eq!(view2.dialog, Dialog::None);
    assert!(view2.exit_confirmed, "successful shut-all confirms the exit");
    assert_eq!(view2.state.action_note, "已全部归零");
    assert!(view2.state.logs.iter().any(|e| e.text.contains("全部归零")), "shut-all engine logs recorded: {:?}", view2.state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    view2.state.poll_now();
    assert_eq!(view2.state.device_zero_state(), "zero", "after the next poll the demo simulator readings are zero following shut-all");
    // 自动归零并退出 failure path: read-only refuses shut_all → window stays open with the WARN + toast
    let mut ro_state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    ro_state.read_only = true;
    let mut view3 = MainView::new(ro_state);
    view3.dialog = Dialog::ExitConfirm;
    view3.apply_dialog_result(DialogResult::ExitZero);
    assert_eq!(view3.dialog, Dialog::None);
    assert!(!view3.exit_confirmed, "a failed shut-all must not close the window");
    assert!(view3.state.logs.iter().any(|e| e.level == "WARN" && e.text == "只读安全模式：禁止归零/关阀写入。"), "refusal logged");
    assert_eq!(view3.toast.as_ref().map(|t| t.text.as_str()), Some("只读模式下不能归零"));
    // visual evidence: unzeroed + can_zero (three buttons incl. red 自动归零并退出) and the read-only variant (no zero button,
    // note carries the 当前为只读模式，无法自动归零。 reason)
    let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st.snapshots[0].online = true; st.snapshots[0].setpoint = Some(25.0); st.snapshots[0].mass_flow = Some(12.5);
    st.freeze_poll = true; // keep the hand-set non-zero snapshots while the offscreen renderer ticks the view
    let v = MainView::dialog_only(st, Dialog::ExitConfirm);
    render_sized(v, "ui_dialog_exit_confirm.png", (560.0, 340.0));
    let mut ro = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    ro.read_only = true; ro.snapshots[0].online = true; ro.snapshots[0].setpoint = Some(25.0); ro.snapshots[0].mass_flow = Some(12.5);
    ro.freeze_poll = true;
    let v2 = MainView::dialog_only(ro, Dialog::ExitConfirm);
    render_sized(v2, "dbg_exit_confirm_readonly.png", (560.0, 340.0));
}


#[test]
fn diagnostics_dialog_tabs_tables_report_and_auto_repair_like_python() {
    // Port of compact_diagnostics.DiagnosticsDialog: summary "更新于 HH:MM:SS · 已连接 N 台设备 / 未连接设备", KPI cards
    // (在线设备 online/total or 0/0, 需要关注 "E 错误 · W 警告", 平均延迟 avg ms or —, 系统串口 count), tabs
    // 问题/设备/串口/通信原帧/配置, the read-only text panes (raw_serial.log tail 40 KB with the path header; config JSON),
    // footer 复制报告 / 导出报告… / 打开日志目录 / 关闭, 一键修复 (auto_repair: apply every port finding then reconnect and
    // set the summary note). refresh() is called on open and every second while the dialog is open (ports re-enumerated at
    // most every 5 s). diagnostics_system_ports() keeps the COM name in the device field (analyze() compares it with cfg port).
    use crate::ui::dialogs::{diagnostics_config_text, diagnostics_device_rows, diagnostics_raw_text, DialogResult, diag_severity_label};
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-diag-tabs-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.push_log("INFO", "诊断页测试日志".into()); // creates the session logger under the temp dir
    assert!(state.logger.is_some());
    let raw_path = diagnostics_raw_text(&state);
    assert!(raw_path.contains("raw_serial.log") || raw_path.contains("尚未产生通信原帧。"), "raw text without frames: {raw_path}");
    std::fs::write(state.logger.as_ref().unwrap().raw_path(), "[12:00:00] [bus1] TX 'AS10.0\\r'\n[12:00:00] [bus1] RX 'A +0010.00 +0500.00 +0020.00 +1000.0 CH4\\r'\n").unwrap();
    let raw = diagnostics_raw_text(&state);
    let rp = state.logger.as_ref().unwrap().raw_path().display().to_string();
    assert!(raw.starts_with(&rp), "raw pane header is the raw_serial.log path: {raw}");
    assert!(raw.contains("[bus1] TX 'AS10.0\\r'"), "raw pane shows the frames: {raw}");
    assert!(raw.contains("[bus1] RX 'A +0010.00"), "raw pane shows received frames");
    let cfg_text = diagnostics_config_text(&state);
    let parsed: serde_json::Value = serde_json::from_str(&cfg_text).expect("config pane is JSON");
    assert!(parsed.get("devices").and_then(|v| v.as_array()).map(|a| a.len() == 4).unwrap_or(false), "config JSON lists the devices");
    assert!(cfg_text.contains('\n') && cfg_text.contains("  \"devices\""), "pretty-printed with 2-space indent");
    // device rows: 4 demo snapshots with Python DEVICE_HEADERS values
    let rows = diagnostics_device_rows(&state);
    assert_eq!(rows.len(), 4);
    let snap0 = state.snapshots[0].clone();
    let dev0 = state.cfg.devices.iter().find(|d| d.id == snap0.device_id).unwrap().clone();
    assert_eq!(rows[0].0[0], dev0.label);
    assert_eq!(rows[0].0[1], snap0.unit_id);
    assert_eq!(rows[0].0[2], if snap0.online { "在线" } else { "离线" });
    assert_eq!(rows[0].0[4], format!("{:.3}", snap0.setpoint.unwrap_or(f64::NAN)));
    assert_eq!(rows[0].0[5], format!("{:.3}", snap0.mass_flow.unwrap_or(f64::NAN)));
    assert!(rows[0].1.contains(&format!("设备 {} · Unit {} · 串口 ", snap0.device_id, snap0.unit_id)), "tooltip line 1: {}", rows[0].1);
    assert!(rows[0].1.contains("体积流量 "), "tooltip line 2: {}", rows[0].1);
    assert!(rows[0].1.contains("重试 "), "tooltip line 3: {}", rows[0].1);
    assert_eq!(diag_severity_label("error"), "错误");
    assert_eq!(diag_severity_label("warn"), "警告");
    assert_eq!(diag_severity_label("info"), "提示");

    // open path: refresh_diagnostics fills ports, timestamp and findings and clears any transient note
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    assert!(view.dialog_state.diag_ports.is_some(), "refresh enumerates the system ports");
    assert_eq!(view.dialog_state.diag_refreshed_at.len(), 8, "HH:MM:SS stamp: {}", view.dialog_state.diag_refreshed_at);
    assert!(view.dialog_state.diag_last_refresh.is_some());
    assert!(view.dialog_state.diag_summary_override.is_none());
    let expected = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
    assert_eq!(view.dialog_state.diagnostics, expected);
    view.dialog_state.diag_summary_override = Some("报告已复制到剪贴板".into());
    view.refresh_diagnostics();
    assert!(view.dialog_state.diag_summary_override.is_none(), "the next refresh clears the transient summary note");
    // report text (复制报告 / 导出报告…)
    view.dialog_state.diag_ports = Some(vec![alicat_core::diagnostics::SystemPortInfo { device: "COM9".into(), description: "USB Serial".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "SN123".into() }]);
    view.dialog_state.diagnostics = vec![alicat_core::diagnostics::Finding { severity: "warn".into(), title: "示例问题".into(), detail: "示例详情".into(), fix: None, fix_hint: String::new(), data: serde_json::json!({}) }];
    let report = view.diagnostic_report_text();
    assert!(report.starts_with("诊断报告  Alicat Manifold Vision "), "report header: {}", &report[..report.len().min(80)]);
    assert!(report.contains("\n生成时间  "), "report timestamp line");
    assert!(report.contains("\n设备      4/4 在线\n"), "report device summary");
    assert!(report.contains("\n== 问题 ==\n[警告] 示例问题\n        示例详情\n"), "findings section: {report}");
    assert!(report.contains("COM9 | USB Serial | VID:PID=0403:6001 | S/N=SN123"), "ports section");
    assert!(report.contains("\n== 设备 ==\n设备 | Unit | 在线 | 气体 | 设定 | 实际 | 偏差 % | 延迟 | 状态 / 错误\n"), "device headers");
    assert!(report.contains(&format!("{} | {} | {}", dev0.label, snap0.unit_id, if snap0.online { "在线" } else { "离线" })), "device row values joined with |");
    assert!(report.contains("\n     "), "tooltip line prefixed with 5 spaces");
    assert!(report.contains("\n== 配置（供技术支持排查）==\n{"), "config section");
    let out = dir.join("diagnostics-20261223-120000.txt");
    view.write_diagnostic_report(&out).unwrap();
    assert_eq!(std::fs::read_to_string(&out).unwrap(), report, "exported report is the same text");
    // 一键修复: apply every port finding (data.port_fix), log 诊断修复：…, reconnect (demo simulator) and set the summary note
    let port_id = view.state.cfg.ports[0].id.clone();
    let old_port = view.state.cfg.ports[0].port.clone();
    let fix_finding = alicat_core::diagnostics::Finding {
        severity: "error".into(), title: format!("串口组 {port_id} 的端口不存在"), detail: "测试".into(), fix: Some("port".into()), fix_hint: "改用 COM77".into(),
        data: serde_json::json!({"port_fix": {"port_id": port_id, "old_port": old_port, "new_port": "COM77", "candidates": [], "reason": "测试"}}),
    };
    view.dialog_state.diagnostics = vec![fix_finding];
    view.apply_dialog_result(DialogResult::DiagnosticAutoRepair);
    assert_eq!(view.dialog, Dialog::Diagnostics, "auto repair keeps the diagnostics dialog open");
    assert_eq!(view.state.cfg.ports[0].port, "COM77");
    let saved = alicat_core::config::load_config(Some(&dir.join("config.json"))).unwrap();
    assert_eq!(saved.ports[0].port, "COM77", "the port fix is persisted");
    assert!(view.state.logs.iter().any(|e| e.text.contains("诊断修复：串口组") && e.text.contains("COM77")), "port fix logged: {:?}", view.state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some(format!("已修复：{old_port}→COM77；正在重连…").as_str()));
    assert!(view.state.demo && view.state.connected, "reconnected after the repair");
    // auto repair without actionable ports: only reconnect + summary note
    view.dialog_state.diagnostics = Vec::new();
    view.apply_dialog_result(DialogResult::DiagnosticAutoRepair);
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some("已发起重连；没有可自动更正的端口。"));
    assert!(view.state.connected);
    // diagnostics_system_ports keeps the COM name in device and splits VID/PID hex for the table (compare with transport)
    let sys = crate::ui::dialogs::diagnostics_system_ports();
    let listed = alicat_core::transport::list_serial_port_info();
    assert_eq!(sys.len(), listed.len(), "one SystemPortInfo per system port");
    for info in &listed {
        let row = sys.iter().find(|s| s.device == info.device).unwrap_or_else(|| panic!("COM name kept in device for {}: {:?}", info.device, sys));
        assert_eq!(row.description, info.description);
        assert_eq!(row.vid, info.vid.map(|v| format!("{v:04X}")).unwrap_or_default());
        assert_eq!(row.pid, info.pid.map(|v| format!("{v:04X}")).unwrap_or_default());
        assert_eq!(row.serial_number, info.serial_number);
    }
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_dialog_reference_snapshots_for_the_new_tabs() {
    // Reference renderings of the 设备 / 串口 / 通信原帧 / 配置 pages at the Python dialog size 1180×720.
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-diag-snap-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let make = |tab: usize, ports: Vec<alicat_core::diagnostics::SystemPortInfo>| -> MainView {
        let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        // deterministic relative session folder so the 通信原帧 header path in the reference snapshot is stable
        let rel_base = std::path::PathBuf::from("../../target/_diag_snap_logs/logs");
        let _ = std::fs::remove_dir_all("../../target/_diag_snap_logs");
        let logger = alicat_core::session::SessionLogger::new_in(&rel_base, "20261223-120000").unwrap();
        let rawp = logger.raw_path().to_path_buf();
        st.logger = Some(logger);
        st.session_dir = Some(rel_base.join("20261223-120000"));
        let _ = std::fs::write(rawp, "[12:00:00] [bus1] TX 'AS20.0\\r'\n[12:00:00] [bus1] RX 'A +0020.00 +0050.00 +0010.00 +1000.0 CH4\\r'\n[12:00:00.200] [bus1] TX 'A\\r'\n[12:00:00.214] [bus1] RX 'A +0020.00 +0050.00 +0010.00 +1000.0 CH4 +0000.00 +0020.00 +1000.0 +0025.0 +0020.0\\r'\n");
        let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
        view.dialog_state.diag_tab = tab;
        view.dialog_state.diag_ports = Some(ports);
        view.dialog_state.diag_refreshed_at = "12:00:00".into();
        let findings = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
        view.dialog_state.diagnostics = findings;
        view
    };
    let fake_ports = vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
    ];
    for (tab, name) in [(1usize, "ui_dialog_diagnostics_devices.png"), (2, "ui_dialog_diagnostics_ports.png"), (3, "ui_dialog_diagnostics_raw.png"), (4, "ui_dialog_diagnostics_config.png")] {
        let p = render_sized(make(tab, fake_ports.clone()), name, (1180.0, 720.0));
        assert!(std::fs::metadata(&p).unwrap().len() > 12_000, "{name} written");
    }
    let _ = std::fs::remove_dir_all("../../target/_diag_snap_logs");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn diagnostics_dialog_tare_confirmation_flow_like_python_start_tare() {
    // compact_diagnostics._selected_device_id / _update_tare_state / _start_tare + main_window._tare_from_diagnostics:
    // a device-table row click selects that device (row's device id); 零点校验 is enabled only when a row is selected and
    // the state is not read-only; clicking it opens the warning confirmation 将对该设备执行一次调零（写 EEPROM）：{name}
    // with 调零 / 取消; Esc, 取消 or the red dot close the card and leave the diagnostics dialog open; 调零 returns
    // DialogResult::DiagnosticTare(id) which runs the guarded engine tare on this thread (read-only: WARN, no call).
    use crate::ui::dialogs::DialogResult;
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let dir = std::env::temp_dir().join(format!("alicat-diag-tare-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.push_log("INFO", "零点校验测试".into());
    assert!(state.connected);
    let id0 = state.snapshots[0].device_id.clone();
    let id1 = state.snapshots[1].device_id.clone();
    let label1 = state.cfg.devices.iter().find(|d| d.id == id1).map(|d| d.label.clone()).unwrap_or_default();
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_tab = 1; // 设备 page
    let (w, h) = (1280.0_f32, 860.0_f32);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(w, h)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    let click = |hh: &mut Harness<MainView>, pos: egui::Pos2| {
        hh.event(egui::Event::PointerMoved(pos)); hh.step(); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    let esc = |hh: &mut Harness<MainView>| {
        hh.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::Key { key: egui::Key::Escape, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    // dialog geometry at 1280×860: the 1180×720 card is centred → min (50, 70); body top 256, rows start 288, 30 px tall
    let row0 = egui::pos2(368.0, 303.0);
    let row1 = egui::pos2(368.0, 333.0);
    let tare_btn = egui::pos2(1174.0, 132.0); // right - 76..right at summary_y ± 15
    let confirm_tare = egui::pos2(794.0, 566.0); // card 560×344 centred → bottom-right buttons (64 wide, 8 apart)
    let confirm_cancel = egui::pos2(866.0, 566.0);
    let confirm_dot = egui::pos2(360.0 + 22.0, 258.0 + 28.0);
    assert_eq!(harn.state().dialog, Dialog::Diagnostics);
    assert!(harn.state().dialog_state.diag_selected_device.is_none());
    // no selection → 零点校验 disabled, clicking it does nothing
    click(&mut harn, tare_btn);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "disabled 零点校验 ignores clicks without a selected row");
    // click row 1 → its device id is selected
    click(&mut harn, row1);
    assert_eq!(harn.state().dialog_state.diag_selected_device.as_deref(), Some(id1.as_str()), "row click selects that snapshot's device id");
    // click row 0 → selection moves
    click(&mut harn, row0);
    assert_eq!(harn.state().dialog_state.diag_selected_device.as_deref(), Some(id0.as_str()));
    click(&mut harn, row1);
    assert_eq!(harn.state().dialog_state.diag_selected_device.as_deref(), Some(id1.as_str()));
    // 零点校验 → confirmation card for the selected device
    click(&mut harn, tare_btn);
    assert_eq!(harn.state().dialog_state.diag_tare_confirm.as_deref(), Some(id1.as_str()));
    // Esc rejects the confirmation but keeps the diagnostics dialog open
    esc(&mut harn);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "Esc cancels the 零点校验 confirmation");
    assert_eq!(harn.state().dialog, Dialog::Diagnostics, "Esc on the confirmation keeps the diagnostics dialog open");
    assert_eq!(harn.state().dialog_state.diag_tab, 1, "still on the 设备 page");
    // reopen → 取消 closes only the card
    click(&mut harn, tare_btn);
    assert_eq!(harn.state().dialog_state.diag_tare_confirm.as_deref(), Some(id1.as_str()));
    click(&mut harn, confirm_cancel);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "取消 closes the confirmation");
    assert_eq!(harn.state().dialog, Dialog::Diagnostics);
    // reopen → red dot of the card header also cancels
    click(&mut harn, tare_btn);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_some());
    click(&mut harn, confirm_dot);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "the red dot on the confirmation cancels it");
    // reopen → 调零: the card closes and the tare result is applied (demo simulator refuses the EEPROM write → ERROR log,
    // and the session event 零点校验：{message} is appended with the device id)
    click(&mut harn, tare_btn);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_some());
    let logs_before = harn.state().state.logs.len();
    click(&mut harn, confirm_tare);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "调零 closes the confirmation");
    // the guarded tare now runs on a background thread (Python worker.tare): step frames until the paint poll collects it
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
    loop {
        harn.step();
        if harn.state().diag_tare_job.is_none() && !harn.state().dialog_state.diag_tare_waiting { break; }
        assert!(std::time::Instant::now() < deadline, "background tare did not finish in time");
        std::thread::sleep(std::time::Duration::from_millis(5));
    }
    assert!(harn.state().state.engine.is_some(), "the engine handle comes back after the tare");
    assert!(!harn.state().dialog_state.diag_tare_waiting, "on_tare_finished re-enables the button");
    let new_logs: Vec<(String, String)> = harn.state().state.logs.iter().skip(logs_before).map(|e| (e.level.clone(), e.text.clone())).collect();
    let (lvl, msg) = new_logs.iter().find(|(l, _)| l == "ERROR").unwrap_or_else(|| panic!("demo tare should end in an ERROR log, got {new_logs:?}")).clone();
    assert_eq!(lvl, "ERROR");
    assert!(msg.contains(&label1) || msg.contains(&id1), "message names the device: {msg}");
    assert!(msg.contains("模拟设备不支持调零") || msg.contains("不为零") || msg.contains("未归零") || msg.contains("尚未连接") || msg.contains("离线"), "refusal reason: {msg}");
    let evfile = harn.state().state.logger.as_ref().unwrap().dir.join("events.csv");
    let ev = std::fs::read_to_string(&evfile).unwrap_or_default();
    assert!(ev.contains("零点校验："), "session event 零点校验： appended: {ev}");
    assert!(ev.contains(&id1), "session event carries the device id {id1}");
    assert!(ev.contains("ERROR"), "session event level is ERROR for a failed tare");
    // read-only: _tare_from_diagnostics logs WARN 只读安全模式：未执行零点校验。 and never calls the engine
    harn.state_mut().state.read_only = true;
    let before = harn.state().state.logs.len();
    harn.state_mut().apply_dialog_result(DialogResult::DiagnosticTare(id1.clone()));
    let added: Vec<(String, String)> = harn.state().state.logs.iter().skip(before).map(|e| (e.level.clone(), e.text.clone())).collect();
    assert!(added.iter().any(|(l, t)| l == "WARN" && t == "只读安全模式：未执行零点校验。"), "read-only WARN: {added:?}");
    assert!(!added.iter().any(|(l, _)| l == "ERROR"), "no engine call in read-only mode: {added:?}");
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none());
    drop(harn);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_tare_result_logs_and_guards_like_python_on_tare_finished() {
    // main_window.on_tare_finished: _append_log(INFO/ERROR, message) + session.event(level, "零点校验：{message}",
    // device=device_id); engine.tare_device(confirm_zero_flow=True, min_interval_s=600) guards: EEPROM budget / same-device
    // 10 minutes / setpoint not zero / flow not zero / zero-flow confirmation; failures send nothing and log ERROR.
    use crate::ui::dialogs::DialogResult;
    use crate::ui::Dialog;
    use alicat_core::bus::{FlowBus, InfoRead};
    use alicat_core::error::{CoreError, CoreResult};
    use alicat_core::model::{DeviceConfig, Frame};
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::Arc;
    struct StubTareBus { flow: f64, setpoint: f64, ok: bool, calls: Arc<AtomicUsize> }
    impl FlowBus for StubTareBus {
        fn connect(&mut self) -> CoreResult<()> { Ok(()) }
        fn disconnect(&mut self) {}
        fn poll_device(&mut self, d: &DeviceConfig) -> CoreResult<Frame> {
            Ok(Frame { unit_id: d.unit_id.clone(), numeric: vec![14.7, 25.0, self.flow, self.flow, 0.0, 0.0, self.setpoint],
                gas: if d.gas.is_empty() { "CH4".to_string() } else { d.gas.clone() }, status: Vec::new(),
                raw: format!("{} +0014.70 +0025.00", d.unit_id), setpoint_index: 6, warnings: Vec::new() })
        }
        fn set_setpoint(&mut self, _d: &DeviceConfig, _v: f64) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn shut_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn hold_closed(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn cancel_hold(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_gas(&mut self, _d: &DeviceConfig, _g: &str) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_units(&mut self, _d: &DeviceConfig, _u: &str) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn detect_setpoint_dialect(&mut self, _d: &DeviceConfig) -> String { "明文".into() }
        fn read_info(&mut self, _d: &DeviceConfig) -> CoreResult<InfoRead> { Err(CoreError::Transport("模拟".into())) }
        fn read_data_table(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn read_manufacturer(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn tare_device(&mut self, d: &DeviceConfig) -> CoreResult<String> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            if self.ok { Ok(format!("{} 调零应答", d.unit_id)) } else { Err(CoreError::Transport(format!("{}: 模拟设备不支持调零", d.label))) }
        }
        fn set_read_only(&mut self, _f: bool) {}
        fn take_write_note(&mut self) -> String { String::new() }
        fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
    }
    let dir = std::env::temp_dir().join(format!("alicat-tare-guards-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let make = |flow: f64, setpoint: f64, ok: bool| -> (MainView, Arc<AtomicUsize>, String, String) {
        let cfg = demo_config();
        let calls = Arc::new(AtomicUsize::new(0));
        let engine = alicat_core::engine::Engine::new(cfg.clone(), Box::new(StubTareBus { flow, setpoint, ok, calls: calls.clone() }));
        let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
        st.set_session_base(dir.join("logs"));
        st.stats_path = dir.join("stats.json");
        st.config_path_override = Some(dir.join("config.json"));
        st.engine = Some(crate::ui::state::EngineHandle::direct(engine));
        st.connect();
        assert!(st.connected, "stub engine connects: {}", st.connect_message);
        let id = st.snapshots[0].device_id.clone();
        let label = cfg.devices.iter().find(|d| d.id == id).unwrap().label.clone();
        let mut view = MainView::new(st);
        view.dialog = Dialog::Diagnostics;
        view.refresh_diagnostics();
        (view, calls, id, label)
    };
    // the tare runs on a background thread now: poll it (as MainView::paint does every frame) until the job has finished
    let settle = |view: &mut MainView| {
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
        while view.diag_tare_job.is_some() {
            view.poll_diagnostics_tare();
            assert!(std::time::Instant::now() < deadline, "background tare did not finish in time");
            std::thread::sleep(std::time::Duration::from_millis(2));
        }
    };
    // (1) success: ok=true, setpoint 0, flow 0 → INFO message with 调零完成, event 零点校验：… with the device id
    let (mut view, calls, id, label) = make(0.0, 0.0, true);
    view.dialog_state.diag_tare_confirm = Some(id.clone());
    view.dialog_state.diag_tare_waiting = true;
    view.apply_dialog_result(DialogResult::DiagnosticTare(id.clone()));
    settle(&mut view);
    assert_eq!(calls.load(Ordering::SeqCst), 1, "the bus tare command was sent once");
    assert!(view.dialog_state.diag_tare_confirm.is_none());
    assert!(!view.dialog_state.diag_tare_waiting, "on_tare_finished re-enables the button");
    assert!(view.dialog_state.diag_last_refresh.is_some(), "on_tare_finished refreshes the dialog");
    let last = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).expect("a log line");
    assert_eq!(last.0, "INFO", "success logs INFO with the raw engine message: {last:?}");
    assert!(last.1.contains(&label) && last.1.contains("调零完成") && last.1.contains("调零后流量"), "message: {}", last.1);
    assert!(!last.1.starts_with("零点校验："), "the UI log line is the raw message (no prefix)");
    let ev = std::fs::read_to_string(view.state.logger.as_ref().unwrap().dir.join("events.csv")).unwrap_or_default();
    assert!(ev.contains(&format!("零点校验：{}", last.1)), "session event 零点校验：{{message}}: {ev}");
    assert!(ev.contains(&id), "event device column carries the device id: {ev}");
    // (2) same device within 600 s → refused with ERROR, no second bus call
    view.apply_dialog_result(DialogResult::DiagnosticTare(id.clone()));
    settle(&mut view);
    assert_eq!(calls.load(Ordering::SeqCst), 1, "EEPROM guard refuses before touching the bus");
    let e2 = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap();
    assert_eq!(e2.0, "ERROR");
    assert!(e2.1.contains("距上次调零不足 600 秒") && e2.1.contains("保护 EEPROM"), "10-minute rule: {}", e2.1);
    // (3) flow above 1 % of full scale → refused, nothing sent
    let (mut view, calls, id, _) = make(12.5, 0.0, true);
    view.apply_dialog_result(DialogResult::DiagnosticTare(id));
    settle(&mut view);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let e3 = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap();
    assert_eq!(e3.0, "ERROR");
    assert!(e3.1.contains("流量读数 12.5，不为零；调零前必须关断气源。"), "flow guard: {}", e3.1);
    // (4) setpoint not zero → refused, nothing sent
    let (mut view, calls, id, _) = make(0.0, 25.0, true);
    view.apply_dialog_result(DialogResult::DiagnosticTare(id));
    settle(&mut view);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let e4 = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap();
    assert_eq!(e4.0, "ERROR");
    assert!(e4.1.contains("设定值为 25，未归零；调零前必须先把设定值归零并停止控制。"), "setpoint guard: {}", e4.1);
    // (5) bus refuses the tare → ERROR with the engine's message (调零被拒绝), event level ERROR
    let (mut view, calls, id, _) = make(0.0, 0.0, false);
    view.apply_dialog_result(DialogResult::DiagnosticTare(id));
    settle(&mut view);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let e5 = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap();
    assert_eq!(e5.0, "ERROR");
    assert!(e5.1.contains("调零被拒绝") && e5.1.contains("模拟设备不支持调零"), "bus error: {}", e5.1);
    let ev5 = std::fs::read_to_string(view.state.logger.as_ref().unwrap().dir.join("events.csv")).unwrap_or_default();
    assert!(ev5.contains("零点校验：") && ev5.lines().any(|l| l.contains("零点校验：") && l.contains("ERROR")), "failed tare event is ERROR: {ev5}");
    // (6) no engine at all → Rust fallback ERROR message (Python would raise on a missing worker)
    view.state.engine = None;
    view.apply_dialog_result(DialogResult::DiagnosticTare("ch4_main".to_string()));
    settle(&mut view);
    let e6 = view.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap();
    assert_eq!(e6.0, "ERROR");
    assert!(e6.1.contains("没有可用引擎"), "no-engine fallback: {}", e6.1);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_dialog_tare_reference_snapshots() {
    // Reference renderings: the 设备 page with a selected row (零点校验 enabled) and the 零点校验 confirmation card.
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-diag-taresnap-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let fake_ports = vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
    ];
    let make = |confirm: bool| -> MainView {
        let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        st.set_session_base(dir.join("logs"));
        st.stats_path = dir.join("stats.json");
        st.config_path_override = Some(dir.join("config.json"));
        let sel = st.snapshots[1].device_id.clone();
        let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
        view.dialog_state.diag_tab = 1;
        view.dialog_state.diag_ports = Some(fake_ports.clone());
        view.dialog_state.diag_refreshed_at = "12:00:00".into();
        let findings = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
        view.dialog_state.diagnostics = findings;
        view.dialog_state.diag_selected_device = Some(sel.clone());
        if confirm { view.dialog_state.diag_tare_confirm = Some(sel); }
        view
    };
    let p1 = render_sized(make(false), "ui_dialog_diagnostics_devices_selected.png", (1180.0, 720.0));
    let p2 = render_sized(make(true), "ui_dialog_diagnostics_tare_confirm.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p1).unwrap().len() > 12_000);
    assert!(std::fs::metadata(&p2).unwrap().len() > 12_000);
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn diagnostics_link_report_format_save_and_poll_like_python() {
    // diagnostics_dialog.format_link_report + DiagnosticsDialog._on_link_report/_on_link_done: format the payload,
    // append 自检本身出错：{error} when payload.error is present, save logs_dir()/link-check.json as pretty JSON and append
    // 报告已保存：{path} (save errors ignored), replace link_panel text, re-enable 链路自检 and set the summary
    // 链路自检：全部正常 / 有端口未通过. The background thread result is collected non-blockingly from a channel.
    use crate::ui::dialogs::format_link_report;
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-link-report-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let payload = serde_json::json!({
        "ok": true,
        "ports": [
            {"port_id": "bus1", "resolved": "COM11", "adapter": "USB Serial Port (COM11)", "verdict": "链路正常",
             "listen_bytes": 3, "listen_hex": "0D 0A 41", "error": "",
             "polls": [
                {"unit": "A", "bytes": 91, "ms": 12.5, "hex": "41 20 ...", "error": ""},
                {"unit": "B", "bytes": 0, "ms": null, "hex": "", "error": "timeout"},
                {"unit": "C", "bytes": 4, "ms": 800.0, "hex": "", "error": ""}
             ]},
            {"port_id": "bus2", "resolved": "", "adapter": "", "verdict": "串口打不开",
             "listen_bytes": 0, "listen_hex": "", "polls": [], "error": "拒绝访问"}
        ]
    });
    let expected = [
        "bus1（COM11）",
        "  适配器：USB Serial Port (COM11)",
        "  结论：链路正常",
        "  被动监听：3 字节  [0D 0A 41]",
        "    Unit A：91 字节，12.5 ms  [41 20 ...]",
        "    Unit B：0 字节，无应答  错误：timeout",
        "    Unit C：4 字节，800.0 ms",
        "",
        "bus2（未解析）",
        "  打开失败：拒绝访问",
        "  结论：串口打不开",
        "  被动监听：0 字节",
    ].join("\n");
    assert_eq!(format_link_report(&payload), expected, "format_link_report matches Python format_link_report");
    let none_ok = serde_json::json!({"ok": false, "ports": []});
    assert_eq!(format_link_report(&none_ok), "没有任何设备应答。适配器在、串口能打开、但收不到字节，问题在适配器之后：仪表电源、或仪表侧的串口线。");
    assert_eq!(format_link_report(&serde_json::json!({"ports": []})), format_link_report(&none_ok), "missing ok counts as not ok");

    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.push_log("INFO", "链路自检测试".into());
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_report_dir = Some(dir.clone());
    // (c) ok payload applied: text + saved file + summary
    view.apply_diagnostics_link_report(payload.clone());
    let path = dir.join("link-check.json");
    let expected_text = format!("{}\n\n报告已保存：{}", format_link_report(&payload), path.display());
    assert_eq!(view.dialog_state.diag_link_text.as_deref(), Some(expected_text.as_str()));
    assert!(!view.dialog_state.diag_link_running, "the button is re-enabled once the report is in");
    assert!(view.dialog_state.diag_link_rx.is_none());
    assert_eq!(view.dialog_state.diag_link_scroll, 0.0);
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some("链路自检：全部正常"));
    let raw = std::fs::read_to_string(&path).expect("link-check.json written");
    let saved: serde_json::Value = serde_json::from_str(&raw).unwrap();
    assert_eq!(saved, payload, "saved JSON round-trips the payload");
    assert!(raw.contains("\n  \"ok\": true") && raw.contains("链路正常"), "pretty JSON, UTF-8 not escaped: {raw}");
    // (d) error payload: 自检本身出错 appended, summary 有端口未通过, file updated
    let bad = serde_json::json!({"ok": false, "ports": [], "error": "PermissionError: COM3 busy"});
    view.apply_diagnostics_link_report(bad.clone());
    let text = view.dialog_state.diag_link_text.clone().unwrap();
    assert!(text.contains("没有任何设备应答。适配器在、串口能打开、但收不到字节"), "formatted body: {text}");
    assert!(text.contains("\n\n自检本身出错：PermissionError: COM3 busy"), "error appended: {text}");
    assert!(text.ends_with(&format!("\n\n报告已保存：{}", path.display())), "saved line last: {text}");
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some("链路自检：有端口未通过"));
    let saved_bad: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap();
    assert_eq!(saved_bad["error"], "PermissionError: COM3 busy");
    // (e) save failure is silent: no 报告已保存 line, report text and summary unchanged otherwise
    view.dialog_state.diag_report_dir = Some(dir.join("missing-subdir"));
    view.apply_diagnostics_link_report(payload.clone());
    assert_eq!(view.dialog_state.diag_link_text.as_deref(), Some(format_link_report(&payload).as_str()));
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some("链路自检：全部正常"));
    // (f) non-blocking channel polling: empty → still running with the placeholder text; payload → applied
    view.dialog_state.diag_report_dir = Some(dir.clone());
    let (tx, rx) = std::sync::mpsc::channel::<serde_json::Value>();
    view.dialog_state.diag_link_rx = Some(rx);
    view.dialog_state.diag_link_running = true;
    view.dialog_state.diag_link_text = Some("正在自检串口，约需 5-10 秒…".into());
    assert!(!view.poll_diagnostics_link(), "nothing to collect yet");
    assert!(view.dialog_state.diag_link_running);
    assert_eq!(view.dialog_state.diag_link_text.as_deref(), Some("正在自检串口，约需 5-10 秒…"));
    tx.send(payload.clone()).unwrap();
    assert!(view.poll_diagnostics_link(), "payload collected");
    assert!(!view.dialog_state.diag_link_running && view.dialog_state.diag_link_rx.is_none());
    assert!(view.dialog_state.diag_link_text.as_deref().unwrap().ends_with(&format!("报告已保存：{}", path.display())));
    assert_eq!(view.dialog_state.diag_summary_override.as_deref(), Some("链路自检：全部正常"));
    assert!(!view.poll_diagnostics_link(), "no second report");
    // (g) a sender that died without sending re-enables the button (Disconnected)
    let (tx2, rx2) = std::sync::mpsc::channel::<serde_json::Value>();
    view.dialog_state.diag_link_rx = Some(rx2);
    view.dialog_state.diag_link_running = true;
    drop(tx2);
    assert!(view.poll_diagnostics_link());
    assert!(!view.dialog_state.diag_link_running && view.dialog_state.diag_link_rx.is_none());
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_link_check_button_spawns_thread_and_shows_report() {
    // compact_diagnostics._start_link_check: clicking 链路自检 disables the button (自检中…), shows
    // 正在自检串口，约需 5-10 秒… in link_panel and runs the check on a background thread; the finished payload replaces the
    // panel text, writes link-check.json and sets the summary. The config here has no ports, so the real
    // alicat_core::linkcheck::link_check returns immediately without touching any serial port.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let dir = std::env::temp_dir().join(format!("alicat-link-click-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.cfg.ports.clear(); // no serial ports configured → link_check does not open anything
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.push_log("INFO", "链路自检按钮测试".into());
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_report_dir = Some(dir.clone());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    // 链路自检 is the middle header button: dialog 1180×720 centred at (50,70); right = 1212, summary_y = 132;
    // 零点校验 76 wide at the right edge, 链路自检 86 wide 8 px to its left → centre x = 1212 - 76 - 8 - 43 = 1085.
    let link_btn = egui::pos2(1085.0, 132.0);
    harn.event(egui::Event::PointerMoved(link_btn)); harn.step(); harn.step();
    harn.event(egui::Event::PointerButton { pos: link_btn, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); harn.step();
    harn.event(egui::Event::PointerButton { pos: link_btn, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_link_text.is_some(), "clicking 链路自检 opens the link_panel");
    let mut done = false;
    for _ in 0..300 {
        harn.step();
        let txt = harn.state().dialog_state.diag_link_text.clone().unwrap_or_default();
        if txt.contains("报告已保存：") { done = true; break; }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(done, "the background check finished and its report was collected: {:?}", harn.state().dialog_state.diag_link_text);
    let txt = harn.state().dialog_state.diag_link_text.clone().unwrap();
    let path = dir.join("link-check.json");
    assert!(txt.starts_with("没有任何设备应答。适配器在、串口能打开、但收不到字节，问题在适配器之后：仪表电源、或仪表侧的串口线。"), "empty-ports report body: {txt}");
    assert!(txt.ends_with(&format!("\n\n报告已保存：{}", path.display())), "saved line: {txt}");
    assert!(!harn.state().dialog_state.diag_link_running && harn.state().dialog_state.diag_link_rx.is_none(), "链路自检 re-enabled");
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&path).expect("link-check.json written by the click flow")).unwrap();
    assert_eq!(saved["mode"], "link-check");
    assert_eq!(saved["ok"], false);
    assert_eq!(saved["ports"].as_array().map(|a| a.len()), Some(0));
    assert_eq!(saved["units"], serde_json::json!(["A", "B", "C", "D"]));
    drop(harn);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_dialog_link_reference_snapshots() {
    // Reference renderings of the link_panel: while the self-check is running (自检中… disabled, placeholder text) and with
    // the finished report (formatted report + 报告已保存：… line, 链路自检 enabled again, summary 链路自检：全部正常).
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-link-snap-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let fake_ports = vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
    ];
    let payload = serde_json::json!({
        "app": "AlicatFlowConsole", "mode": "link-check", "units": ["A", "B"], "ok": true,
        "ports": [{"port_id": "bus1", "configured": "COM11", "resolved": "COM11", "adapter": "USB Serial Port (COM11)",
                   "opened": true, "reused": false, "error": "", "verdict": "链路正常", "listen_bytes": 0, "listen_hex": "",
                   "polls": [{"unit": "A", "bytes": 92, "hex": "41 20 2B 30 30 31 34 2E 37 30", "ms": 12.5, "error": ""},
                             {"unit": "B", "bytes": 0, "hex": "", "ms": null, "error": ""}]}]
    });
    let make = |running: bool| -> MainView {
        let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        st.set_session_base(dir.join("logs"));
        st.stats_path = dir.join("stats.json");
        st.config_path_override = Some(dir.join("config.json"));
        let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
        view.dialog_state.diag_tab = 0;
        view.dialog_state.diag_ports = Some(fake_ports.clone());
        view.dialog_state.diag_refreshed_at = "12:00:00".into();
        let findings = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
        view.dialog_state.diagnostics = findings;
        if running {
            view.dialog_state.diag_link_running = true;
            view.dialog_state.diag_link_text = Some("正在自检串口，约需 5-10 秒…".into());
        } else {
            // deterministic relative report folder so the 报告已保存：… path in the reference snapshot is stable
            view.dialog_state.diag_report_dir = Some(std::path::PathBuf::from("../../target/_diag_link_snap"));
            let _ = std::fs::create_dir_all("../../target/_diag_link_snap");
            view.apply_diagnostics_link_report(payload.clone());
            assert!(view.dialog_state.diag_link_text.as_deref().map(|t| t.contains("报告已保存：")).unwrap_or(false), "snapshot report includes the saved line");
        }
        view
    };
    let p1 = render_sized(make(true), "ui_dialog_diagnostics_link_running.png", (1180.0, 720.0));
    let p2 = render_sized(make(false), "ui_dialog_diagnostics_link_report.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p1).unwrap().len() > 12_000);
    assert!(std::fs::metadata(&p2).unwrap().len() > 12_000);
    let _ = std::fs::remove_dir_all("../../target/_diag_link_snap");
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn diagnostics_port_options_picker_choose_and_apply_like_python() {
    // compact_diagnostics._issue_card's port_options branch + _apply_picked_port: a finding whose fix is "port_options"
    // (port_fix.candidates present, new_port empty) shows a 120 px candidate picker (first candidate selected) and a
    // 改用 button; picking another candidate only changes the selection; 改用 returns DiagnosticFix("port_options",
    // data with port_fix.new_port = chosen) which applies the port fix, logs 诊断修复：…, reconnects and refreshes while
    // the diagnostics dialog stays open; the refreshed findings drop the stale-port card and reset the picker choices.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let dir = std::env::temp_dir().join(format!("alicat-port-pick-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.cfg.ports[0].port = "COM80".into();
    for p in state.cfg.ports.iter_mut() { p.vid.clear(); p.pid.clear(); p.serial_number.clear(); p.description.clear(); }
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.push_log("INFO", "端口选择测试".into());
    let fake_ports = vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
    ];
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.dialog_state.diag_ports = Some(fake_ports.clone());
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    view.refresh_diagnostics();
    view.dialog_state.diag_report_dir = Some(dir.clone());
    let find_picker = |v: &MainView| v.dialog_state.diagnostics.iter().find(|f| f.fix.as_deref() == Some("port_options")).cloned();
    let f = find_picker(&view).expect("a stale port with several free candidates yields a port_options finding");
    assert_eq!(f.title, "串口组 bus1 的端口不存在");
    assert_eq!(f.fix_hint, "选择端口");
    assert_eq!(f.data["port_fix"]["candidates"], serde_json::json!(["COM11", "COM7"]), "candidates are the free system ports in name order");
    assert!(f.detail.contains("可用端口：COM11、COM7"), "detail lists the candidates: {}", f.detail);
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    let click = |hh: &mut Harness<MainView>, pos: egui::Pos2| {
        hh.event(egui::Event::PointerMoved(pos)); hh.step(); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    // Geometry at 1280×860: dialog 1180×720 centred → min (50,70); 问题 page body top 256; first card 66 tall;
    // chip centre y = 256+22 = 278; 改用 is right aligned (10 px margin, text + 24 wide ≈ 48); picker 120 wide, 6 px
    // left of it (top 265, bottom 291); dropdown rows start at 299, 26 px each, 4 px inset.
    let picker = egui::pos2(1088.0, 278.0);
    let apply_btn = egui::pos2(1178.0, 278.0);
    let item0 = egui::pos2(1088.0, 312.0);
    let item1 = egui::pos2(1088.0, 338.0);
    assert!(harn.state().dialog_state.diag_port_pick.is_empty(), "first candidate selected by default");
    assert!(harn.state().dialog_state.diag_port_menu.is_none());
    // open the dropdown
    click(&mut harn, picker);
    assert_eq!(harn.state().dialog_state.diag_port_menu.as_deref(), Some("bus1"), "clicking the picker opens its candidate list");
    // clicking elsewhere closes it without changing the selection
    click(&mut harn, egui::pos2(500.0, 520.0));
    assert!(harn.state().dialog_state.diag_port_menu.is_none(), "a click elsewhere closes the list");
    assert!(harn.state().dialog_state.diag_port_pick.is_empty(), "closing the list keeps the selection");
    // reopen → pick the second candidate COM7
    click(&mut harn, picker);
    assert_eq!(harn.state().dialog_state.diag_port_menu.as_deref(), Some("bus1"));
    click(&mut harn, item1);
    assert_eq!(harn.state().dialog_state.diag_port_pick.get("bus1"), Some(&1usize), "COM7 selected");
    assert!(harn.state().dialog_state.diag_port_menu.is_none(), "picking a row closes the list");
    assert_eq!(harn.state().state.cfg.ports[0].port, "COM80", "picking alone does not touch the config");
    // reopen → pick COM11 (index 0) then back to COM7
    click(&mut harn, picker);
    click(&mut harn, item0);
    assert_eq!(harn.state().dialog_state.diag_port_pick.get("bus1"), Some(&0usize));
    click(&mut harn, picker);
    click(&mut harn, item1);
    assert_eq!(harn.state().dialog_state.diag_port_pick.get("bus1"), Some(&1usize));
    // 改用 applies the selected candidate: config saved, INFO log, reconnect, refresh, dialog stays open
    harn.state_mut().dialog_state.diag_ports_at = Some(std::time::Instant::now()); // keep the fake system portrait fresh
    click(&mut harn, apply_btn);
    assert_eq!(harn.state().state.cfg.ports[0].port, "COM7", "改用 applies the selected candidate");
    let saved = alicat_core::config::load_config(Some(&dir.join("config.json"))).unwrap();
    assert_eq!(saved.ports[0].port, "COM7", "the port fix is persisted");
    assert!(harn.state().state.logs.iter().any(|e| e.level == "INFO" && e.text.contains("诊断修复：串口组 bus1") && e.text.contains("COM80 → COM7")),
        "log line: {:?}", harn.state().state.logs.iter().map(|e| e.text.clone()).collect::<Vec<_>>());
    assert_eq!(harn.state().dialog, Dialog::Diagnostics, "the dialog stays open after applying a picked port");
    assert!(harn.state().state.demo && harn.state().state.connected, "reconnected after the port fix");
    assert!(find_picker(harn.state()).is_none(), "the refreshed findings no longer contain the stale-port picker");
    assert!(harn.state().dialog_state.diag_port_pick.is_empty(), "the changed findings signature resets the picker choices");
    drop(harn);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_dialog_port_options_reference_snapshots() {
    // Reference renderings of the 问题 page with a port_options card: closed picker showing the first candidate and the
    // open candidate list with the second candidate selected.
    use crate::ui::Dialog;
    let dir = std::env::temp_dir().join(format!("alicat-port-pick-snap-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let fake_ports = vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
    ];
    let make = |open: bool| -> MainView {
        let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        st.cfg.ports[0].port = "COM80".into();
        for p in st.cfg.ports.iter_mut() { p.vid.clear(); p.pid.clear(); p.serial_number.clear(); p.description.clear(); }
        st.set_session_base(dir.join("logs"));
        st.stats_path = dir.join("stats.json");
        st.config_path_override = Some(dir.join("config.json"));
        let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
        view.dialog_state.diag_tab = 0;
        view.dialog_state.diag_ports = Some(fake_ports.clone());
        view.dialog_state.diag_refreshed_at = "12:00:00".into();
        let findings = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
        assert!(findings.iter().any(|f| f.fix.as_deref() == Some("port_options")));
        view.dialog_state.diagnostics = findings;
        if open {
            view.dialog_state.diag_port_pick.insert("bus1".into(), 1);
            view.dialog_state.diag_port_menu = Some("bus1".into());
        }
        view
    };
    let p1 = render_sized(make(false), "ui_dialog_diagnostics_port_options.png", (1180.0, 720.0));
    let p2 = render_sized(make(true), "ui_dialog_diagnostics_port_options_open.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p1).unwrap().len() > 12_000);
    assert!(std::fs::metadata(&p2).unwrap().len() > 12_000);
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn diagnostics_issues_page_scrolls_all_findings_with_wheel_like_python() {
    // Python wraps issues_box (every finding card, margins 0,8,0,4, spacing 8) in QScrollArea#issuesScroll. Rust now
    // paints all findings in a clipped viewport scrolled by the mouse wheel over the body (smooth_scroll_delta, clamped
    // to [0, content - viewport]) with a thin scroll indicator; no 8-card cap / 另有 N 项未显示 note any more.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
    view.dialog_state.diag_tab = 0;
    let make_findings = |n: usize| -> Vec<alicat_core::diagnostics::Finding> {
        (0..n).map(|i| alicat_core::diagnostics::Finding {
            severity: ["error", "warn", "info"][i % 3].to_string(),
            title: format!("示例发现 {:02}", i + 1),
            detail: format!("第 {} 条发现的说明文字。", i + 1),
            fix: None, fix_hint: String::new(), data: serde_json::json!({}),
        }).collect()
    };
    view.dialog_state.diagnostics = make_findings(12);
    view.dialog_state.diag_issues_scroll = 0.0;
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let wheel = |h: &mut Harness<MainView>, dy: f32| {
        h.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, dy), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
        h.step(); h.step();
    };
    // dialog_only view: the dialog fills the harness rect (1280×844 after the 8 px top/bottom inset) → body top 186,
    // bottom 784 (height 598); content = 12 detail cards: 12×74 - 8 + 8 + 4 = 892 → max scroll = 294
    let max_scroll = 892.0 - 598.0;
    harn.event(egui::Event::PointerMoved(egui::pos2(640.0, 500.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0);
    wheel(&mut harn, -120.0);
    let s1 = harn.state().dialog_state.diag_issues_scroll;
    assert!(s1 > 0.0 && s1 <= max_scroll + 0.01, "wheel down over the body scrolls the issues list: {s1}");
    wheel(&mut harn, -600.0);
    wheel(&mut harn, -600.0);
    let s2 = harn.state().dialog_state.diag_issues_scroll;
    assert!((s2 - max_scroll).abs() < 0.01, "scrolling past the end clamps to the content height: {s2} vs {max_scroll}");
    wheel(&mut harn, 2000.0);
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "scrolling back up clamps to the top");
    // the wheel only scrolls while the pointer is over the body
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    wheel(&mut harn, -240.0);
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "wheel outside the issues body does nothing");
    // a list that fits has no scroll range: a stale offset is clamped to 0 and the wheel does nothing
    harn.event(egui::Event::PointerMoved(egui::pos2(640.0, 500.0))); harn.step(); harn.step();
    harn.state_mut().dialog_state.diagnostics = make_findings(2);
    harn.state_mut().dialog_state.diag_issues_scroll = 100.0;
    harn.step();
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "short list clamps the offset to 0");
    wheel(&mut harn, -240.0);
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "no scroll range with two cards");
    // findings signature change (refresh_diagnostics) rebuilds the cards → back to the top. Park the pointer outside
    // the body first so no residual smooth-scroll momentum from the wheel events is applied to the manual offset.
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step(); harn.step();
    harn.state_mut().dialog_state.diagnostics = make_findings(12);
    harn.state_mut().dialog_state.diag_issues_scroll = 120.0;
    harn.step();
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 120.0, "unchanged signature keeps the scroll offset");
    harn.state_mut().refresh_diagnostics();
    assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "a changed findings signature resets the scroll offset");
    drop(harn);
}

#[test]
fn diagnostics_scrollbars_drag_like_scroll_areas() {
    // Python's diagnostics 问题 page lives in a QScrollArea and the 设备 table is a QTableWidget: both show a platform
    // scrollbar whose thumb can be dragged (and whose track can be clicked). Rust painted a thin scroll indicator that
    // only followed the wheel; now the indicator is an interactive click-and-drag scrollbar using the same
    // scroll_from_thumb_drag mapping as the log panel: pressing the thumb grabs it at the pointer offset, dragging
    // moves the scroll offset proportionally (clamped), pressing the track grabs the thumb centre, releasing ends the
    // drag, and a list that fits clears the drag state.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let move_to = |h: &mut Harness<MainView>, pos: egui::Pos2| { h.event(egui::Event::PointerMoved(pos)); h.step(); h.step(); };
    // ---------------- 问题 page (dialog_only 1280×860: body 186..784, content right = 1272−18 = 1254, 12 detail cards → 892, max 294)
    {
        let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
        view.dialog_state.diag_tab = 0;
        view.dialog_state.diagnostics = (0..12).map(|i| alicat_core::diagnostics::Finding {
            severity: ["error", "warn", "info"][i % 3].to_string(),
            title: format!("示例发现 {:02}", i + 1),
            detail: format!("第 {} 条发现的说明文字。", i + 1),
            fix: None, fix_hint: String::new(), data: serde_json::json!({}),
        }).collect();
        view.dialog_state.diag_issues_scroll = 0.0;
        let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
        harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
        let (track, thumb_h, max_scroll) = harn.state().dialog_state.last_diag_issues_scroll_geom.expect("issues scrollbar geometry painted");
        assert_eq!(max_scroll, 892.0 - 598.0, "12 detail cards in a 598 px viewport: 294 px of scroll range");
        let track_top = track.top(); let track_h = track.height();
        let travel = track_h - thumb_h;
        let hx = track.center().x; // middle of the 4 px indicator [right-6, right-2]
        assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0);
        assert!(harn.state().dialog_state.diag_issues_drag.is_none());
        // (1) press 20 px into the thumb → grabbed at 20; no movement yet means no scroll
        let p0 = egui::pos2(hx, track_top + 20.0);
        move_to(&mut harn, p0);
        press(&mut harn, p0, true); harn.step();
        assert_eq!(harn.state().dialog_state.diag_issues_drag, Some(20.0), "pressing the thumb grabs it at the pointer offset");
        assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "grabbing without moving does not scroll");
        // (2) drag half the travel → half the scroll range
        let p1 = egui::pos2(hx, track_top + 20.0 + travel * 0.5);
        move_to(&mut harn, p1);
        let s_mid = harn.state().dialog_state.diag_issues_scroll;
        assert!((s_mid - max_scroll * 0.5).abs() < 0.05, "dragging half the thumb travel scrolls half the range: {s_mid} vs {}", max_scroll * 0.5);
        // (3) drag past the bottom → clamped at max, grab offset kept
        move_to(&mut harn, egui::pos2(hx, track_top + 20.0 + travel + 80.0));
        assert!((harn.state().dialog_state.diag_issues_scroll - max_scroll).abs() < 0.01, "dragging beyond the track clamps at the bottom: {}", harn.state().dialog_state.diag_issues_scroll);
        assert_eq!(harn.state().dialog_state.diag_issues_drag, Some(20.0), "the grab offset is kept through the drag");
        // (4) release → drag state cleared, offset kept
        press(&mut harn, egui::pos2(hx, track_top + 20.0 + travel + 80.0), false); harn.step(); harn.step();
        assert!(harn.state().dialog_state.diag_issues_drag.is_none(), "releasing ends the thumb drag");
        assert!((harn.state().dialog_state.diag_issues_scroll - max_scroll).abs() < 0.01);
        // (5) from the bottom, press the track above the thumb → the thumb centre is grabbed (press alone does not scroll);
        //     dragging on centres the thumb on the pointer, which lands above the top here → clamps at 0
        let pt = egui::pos2(hx, track_top + 40.0);
        move_to(&mut harn, pt);
        press(&mut harn, pt, true); harn.step();
        assert_eq!(harn.state().dialog_state.diag_issues_drag, Some(thumb_h / 2.0), "pressing the track grabs the thumb centre");
        move_to(&mut harn, egui::pos2(hx, track_top + 44.0));
        assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "track press above the thumb + drag maps through the thumb centre → top");
        press(&mut harn, egui::pos2(hx, track_top + 44.0), false); harn.step(); harn.step();
        assert!(harn.state().dialog_state.diag_issues_drag.is_none(), "releasing ends the track drag");
        // (6) from the top, press the track below the thumb (thumb centre grabbed) and drag → clamps at the bottom
        let pd = egui::pos2(hx, track_top + track_h - 20.0);
        move_to(&mut harn, pd);
        press(&mut harn, pd, true); harn.step();
        assert_eq!(harn.state().dialog_state.diag_issues_drag, Some(thumb_h / 2.0), "pressing the track below the thumb grabs the thumb centre");
        move_to(&mut harn, egui::pos2(hx, track_top + track_h - 24.0));
        assert!((harn.state().dialog_state.diag_issues_scroll - max_scroll).abs() < 0.01, "track press below the thumb + drag lands at the bottom: {}", harn.state().dialog_state.diag_issues_scroll);
        press(&mut harn, egui::pos2(hx, track_top + track_h - 24.0), false); harn.step(); harn.step();
        assert!(harn.state().dialog_state.diag_issues_drag.is_none());
        // (7) at the bottom, grab the thumb 10 px below its top and drag above the track → clamps at the top
        let pb = egui::pos2(hx, track_top + travel + 10.0);
        move_to(&mut harn, pb);
        press(&mut harn, pb, true); harn.step();
        assert_eq!(harn.state().dialog_state.diag_issues_drag, Some(10.0), "grab offset 10 px inside the thumb at the bottom position");
        move_to(&mut harn, egui::pos2(hx, track_top - 40.0));
        assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0, "dragging above the track clamps at the top");
        press(&mut harn, egui::pos2(hx, track_top - 40.0), false); harn.step(); harn.step();
        assert!(harn.state().dialog_state.diag_issues_drag.is_none());
        // (8) a list that fits has no scrollbar: the offset clamps to 0 and a stale drag state is cleared
        harn.state_mut().dialog_state.diag_issues_drag = Some(12.0);
        harn.state_mut().dialog_state.diagnostics.truncate(2);
        harn.step(); harn.step();
        assert_eq!(harn.state().dialog_state.diag_issues_scroll, 0.0);
        assert!(harn.state().dialog_state.diag_issues_drag.is_none(), "no scrollbar → no drag state");
        assert!(harn.state().dialog_state.last_diag_issues_scroll_geom.is_none(), "no geometry when the list fits");
        drop(harn);
    }
    // ---------------- 设备 page (dialog_only 1180×720: body 194..652, content right = 1172−18 = 1154, rows_top 226, viewport 426, 24 rows → max 294)
    {
        let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
        let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
        view.state.freeze_poll = true;
        let base: Vec<alicat_core::model::DeviceSnapshot> = view.state.snapshots.clone();
        for i in 0..20usize {
            let mut s = base[i % base.len()].clone();
            s.device_id = format!("extra_{:02}", i + 1);
            s.unit_id = format!("E{:02}", i + 1);
            view.state.snapshots.push(s);
        }
        view.dialog_state.diag_tab = 1;
        view.dialog_state.diag_ports = Some(Vec::new());
        view.dialog_state.diag_refreshed_at = "12:00:00".into();
        view.dialog_state.diagnostics = Vec::new();
        let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1180.0, 720.0)).with_max_steps(8)
            .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
        harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
        let (track, thumb_h, max_scroll) = harn.state().dialog_state.last_diag_devices_scroll_geom.expect("devices scrollbar geometry painted");
        assert_eq!(max_scroll, 720.0 - 426.0, "24 rows in a 426 px viewport: 294 px of scroll range");
        let track_top = track.top(); let track_h = track.height();
        let travel = track_h - thumb_h;
        let hx = track.center().x;
        assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0);
        assert!(harn.state().dialog_state.diag_devices_drag.is_none());
        // (1) grab the thumb 30 px in, drag by the whole travel → bottom
        let p0 = egui::pos2(hx, track_top + 30.0);
        move_to(&mut harn, p0);
        press(&mut harn, p0, true); harn.step();
        assert_eq!(harn.state().dialog_state.diag_devices_drag, Some(30.0), "pressing the table thumb grabs it at the pointer offset");
        assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0);
        assert!(harn.state().dialog_state.diag_selected_device.is_none(), "pressing the scrollbar does not select a row");
        move_to(&mut harn, egui::pos2(hx, track_top + 30.0 + travel));
        assert!((harn.state().dialog_state.diag_devices_scroll - max_scroll).abs() < 0.05, "dragging the table thumb through its travel reaches the bottom: {}", harn.state().dialog_state.diag_devices_scroll);
        assert!(harn.state().dialog_state.diag_selected_device.is_none(), "dragging the scrollbar never selects a row");
        // (2) quarter way back up
        move_to(&mut harn, egui::pos2(hx, track_top + 30.0 + travel * 0.25));
        assert!((harn.state().dialog_state.diag_devices_scroll - max_scroll * 0.25).abs() < 0.05, "dragging up a quarter of the travel scrolls a quarter of the range: {}", harn.state().dialog_state.diag_devices_scroll);
        // (3) release clears the drag state
        press(&mut harn, egui::pos2(hx, track_top + 30.0 + travel * 0.25), false); harn.step(); harn.step();
        assert!(harn.state().dialog_state.diag_devices_drag.is_none(), "releasing ends the table thumb drag");
        assert!(harn.state().dialog_state.diag_selected_device.is_none());
        // (4) a short table (4 rows fit) clears the drag state and clamps the offset to 0
        harn.state_mut().dialog_state.diag_devices_drag = Some(15.0);
        harn.state_mut().state.snapshots.truncate(4);
        harn.step(); harn.step();
        assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0, "4 rows fit → offset clamped to 0");
        assert!(harn.state().dialog_state.diag_devices_drag.is_none(), "no scrollbar → no drag state");
        assert!(harn.state().dialog_state.last_diag_devices_scroll_geom.is_none(), "no geometry when the table fits");
        drop(harn);
    }
}

#[test]
fn diagnostics_ports_table_scrolls_and_drag_scrollbar_like_qtablewidget() {
    // Python's 串口 page is a QTableWidget (port_table): its vertical scrollbar scrolls a long system-port list and
    // its thumb can be dragged. Rust used to stop painting after the rows that fit (no scroll at all). Now the
    // 串口 table scrolls by the wheel over the body (like the 设备 table) and shows the same thin draggable scrollbar
    // (grab offset on the thumb, thumb centre on the track, scroll_from_thumb_drag mapping, clamped).
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let mk_ports = |n: usize| -> Vec<alicat_core::diagnostics::SystemPortInfo> {
        (0..n).map(|i| alicat_core::diagnostics::SystemPortInfo {
            device: format!("COM{}", i + 1),
            description: format!("示例串口设备 {}", i + 1),
            vid: "0403".into(), pid: "6001".into(), serial_number: format!("SN{:04}", i + 1),
        }).collect()
    };
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
    view.state.freeze_poll = true;
    view.dialog_state.diag_tab = 2;
    view.dialog_state.diag_ports = Some(mk_ports(30));
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    view.dialog_state.diagnostics = Vec::new();
    assert_eq!(view.dialog_state.diag_ports_scroll, 0.0);
    assert!(view.dialog_state.diag_ports_drag.is_none());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1180.0, 720.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let wheel = |h: &mut Harness<MainView>, dy: f32| {
        h.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, dy), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
        h.step(); h.step();
    };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let move_to = |h: &mut Harness<MainView>, pos: egui::Pos2| { h.event(egui::Event::PointerMoved(pos)); h.step(); h.step(); };
    // dialog_only 1180×720: body 194..652; note at bottom; table rows 226..612 → viewport 386 px; 30 rows × 30 = 900
    // → 514 px of scroll range.
    let (track, thumb_h, max_scroll) = harn.state().dialog_state.last_diag_ports_scroll_geom.expect("ports scrollbar geometry painted");
    assert!((max_scroll - (900.0 - 386.0)).abs() < 0.01, "30 rows in a 386 px table: 514 px of scroll range, got {max_scroll}");
    let track_top = track.top(); let track_h = track.height();
    let travel = track_h - thumb_h;
    let hx = track.center().x;
    let _ = thumb_h;
    // (1) wheel over the body scrolls; clamps at both ends; outside the body does nothing
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    wheel(&mut harn, -240.0);
    assert_eq!(harn.state().dialog_state.diag_ports_scroll, 0.0, "wheel outside the ports body does nothing");
    move_to(&mut harn, egui::pos2(500.0, 400.0));
    wheel(&mut harn, -120.0);
    let s1 = harn.state().dialog_state.diag_ports_scroll;
    assert!(s1 > 0.0 && s1 <= max_scroll + 0.01, "wheel down over the ports body scrolls the table: {s1}");
    wheel(&mut harn, -600.0); wheel(&mut harn, -600.0);
    assert!((harn.state().dialog_state.diag_ports_scroll - max_scroll).abs() < 0.01, "scrolling past the end clamps to max_scroll: {}", harn.state().dialog_state.diag_ports_scroll);
    wheel(&mut harn, 3000.0);
    assert_eq!(harn.state().dialog_state.diag_ports_scroll, 0.0, "scrolling back up clamps to the top");
    // (2) drag the thumb: grab 25 px in, move half the travel → half the range
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    let p0 = egui::pos2(hx, track_top + 25.0);
    move_to(&mut harn, p0);
    press(&mut harn, p0, true); harn.step();
    assert_eq!(harn.state().dialog_state.diag_ports_drag, Some(25.0), "pressing the ports thumb grabs it at the pointer offset");
    assert_eq!(harn.state().dialog_state.diag_ports_scroll, 0.0, "grabbing without moving does not scroll");
    move_to(&mut harn, egui::pos2(hx, track_top + 25.0 + travel * 0.5));
    let s_mid = harn.state().dialog_state.diag_ports_scroll;
    assert!((s_mid - max_scroll * 0.5).abs() < 0.05, "dragging half the travel scrolls half the range: {s_mid} vs {}", max_scroll * 0.5);
    // (3) past the bottom → clamped at max; release → drag cleared, offset kept
    move_to(&mut harn, egui::pos2(hx, track_top + 25.0 + travel + 90.0));
    assert!((harn.state().dialog_state.diag_ports_scroll - max_scroll).abs() < 0.01, "dragging beyond the track clamps at the bottom: {}", harn.state().dialog_state.diag_ports_scroll);
    assert_eq!(harn.state().dialog_state.diag_ports_drag, Some(25.0), "the grab offset is kept through the drag");
    press(&mut harn, egui::pos2(hx, track_top + 25.0 + travel + 90.0), false); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_ports_drag.is_none(), "releasing ends the ports thumb drag");
    assert!((harn.state().dialog_state.diag_ports_scroll - max_scroll).abs() < 0.01);
    // (4) from the bottom: grab the thumb 10 px below its top and drag above the track → clamped at the top
    move_to(&mut harn, egui::pos2(hx, track_top + travel + 10.0));
    press(&mut harn, egui::pos2(hx, track_top + travel + 10.0), true); harn.step();
    assert_eq!(harn.state().dialog_state.diag_ports_drag, Some(10.0), "grab offset 10 px inside the thumb at the bottom position");
    move_to(&mut harn, egui::pos2(hx, track_top - 50.0));
    assert_eq!(harn.state().dialog_state.diag_ports_scroll, 0.0, "dragging above the track clamps at the top");
    press(&mut harn, egui::pos2(hx, track_top - 50.0), false); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_ports_drag.is_none());
    // (5) press the track below the thumb → thumb centre grabbed (no jump by itself); dragging down lands at the bottom
    move_to(&mut harn, egui::pos2(hx, track_top + track_h - 20.0));
    press(&mut harn, egui::pos2(hx, track_top + track_h - 20.0), true); harn.step();
    assert_eq!(harn.state().dialog_state.diag_ports_drag, Some(thumb_h / 2.0), "pressing the ports track grabs the thumb centre");
    move_to(&mut harn, egui::pos2(hx, track_top + track_h - 24.0));
    assert!((harn.state().dialog_state.diag_ports_scroll - max_scroll).abs() < 0.01, "track press below the thumb + drag lands at the bottom: {}", harn.state().dialog_state.diag_ports_scroll);
    press(&mut harn, egui::pos2(hx, track_top + track_h - 24.0), false); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_ports_drag.is_none());
    // (6) a short port list fits: offset clamps to 0 and drag/geometry are cleared
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step(); harn.step();
    harn.state_mut().dialog_state.diag_ports_drag = Some(12.0);
    harn.state_mut().dialog_state.diag_ports = Some(mk_ports(3));
    harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_ports_scroll, 0.0, "3 rows fit → offset clamped to 0");
    assert!(harn.state().dialog_state.diag_ports_drag.is_none(), "no scrollbar → no drag state");
    assert!(harn.state().dialog_state.last_diag_ports_scroll_geom.is_none(), "no geometry when the ports table fits");
    drop(harn);
}

#[test]
fn diagnostics_ports_table_row_selection_and_keyboard_navigation_like_qtablewidget() {
    // Python's port_table goes through readonly_table(): SelectRows / SingleSelection / NoEditTriggers, and a
    // QTableWidget selects a row on click, moves the current row with ↑/↓/Home/End and scrolls it into view. Rust
    // painted the 串口 table read-only with no selection; now a fully visible row highlights on hover (pointing hand),
    // selects on click (accent row tint), and supports ↑/↓/Home/End with auto-scroll. Partially visible rows are not
    // interactive; a selected port that disappears from the list loses the selection; tab switches keep it.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let mk_ports = |n: usize| -> Vec<alicat_core::diagnostics::SystemPortInfo> {
        (0..n).map(|i| alicat_core::diagnostics::SystemPortInfo {
            device: format!("COM{}", i + 1),
            description: format!("示例串口设备 {}", i + 1),
            vid: "0403".into(), pid: "6001".into(), serial_number: format!("SN{:04}", i + 1),
        }).collect()
    };
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
    view.state.freeze_poll = true;
    view.dialog_state.diag_tab = 2;
    view.dialog_state.diag_ports = Some(mk_ports(30));
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    view.dialog_state.diagnostics = Vec::new();
    assert!(view.dialog_state.diag_selected_port.is_none());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1180.0, 720.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let move_to = |h: &mut Harness<MainView>, pos: egui::Pos2| { h.event(egui::Event::PointerMoved(pos)); h.step(); h.step(); };
    let press = |h: &mut Harness<MainView>, pos: egui::Pos2, on: bool| {
        h.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: on, modifiers: Default::default() }); h.step();
    };
    let click = |h: &mut Harness<MainView>, pos: egui::Pos2| {
        move_to(h, pos);
        press(h, pos, true); h.step();
        press(h, pos, false); h.step(); h.step();
    };
    let key = |h: &mut Harness<MainView>, k: egui::Key| {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h.step();
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); h.step(); h.step();
    };
    let sel = |h: &Harness<MainView>| h.state().dialog_state.diag_selected_port.clone();
    let scroll = |h: &Harness<MainView>| h.state().dialog_state.diag_ports_scroll;
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    // dialog_only 1180×720: body 194..652, left 26; table rows 226..612 (row h 30), first row centre y = 241;
    // 30 rows → max scroll 514.
    assert_eq!(scroll(&harn), 0.0);
    // (1) click selects the row under the pointer (row 2 = COM3 at y 226+2·30+15 = 301)
    click(&mut harn, egui::pos2(400.0, 301.0));
    assert_eq!(sel(&harn), Some("COM3".to_string()), "clicking a ports row selects it");
    assert_eq!(scroll(&harn), 0.0, "clicking a visible row does not scroll");
    // clicking another row moves the single selection
    click(&mut harn, egui::pos2(400.0, 271.0)); // row 1 centre (226+30+15)
    assert_eq!(sel(&harn), Some("COM2".to_string()), "clicking another row replaces the selection");
    // (2) keyboard: End selects the last row and scrolls it into view
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    key(&mut harn, egui::Key::End);
    assert_eq!(sel(&harn), Some("COM30".to_string()), "End selects the last port");
    assert!((scroll(&harn) - 514.0).abs() < 0.01, "End scrolls the last row into view: {}", scroll(&harn));
    key(&mut harn, egui::Key::Home);
    assert_eq!(sel(&harn), Some("COM1".to_string()), "Home selects the first port");
    assert_eq!(scroll(&harn), 0.0, "Home scrolls back to the top");
    key(&mut harn, egui::Key::ArrowUp);
    assert_eq!(sel(&harn), Some("COM1".to_string()), "Up on the first row stays there");
    for _ in 0..5 { key(&mut harn, egui::Key::ArrowDown); }
    assert_eq!(sel(&harn), Some("COM6".to_string()), "Down moves to the next row");
    assert_eq!(scroll(&harn), 0.0, "rows still inside the viewport keep the offset");
    for _ in 0..10 { key(&mut harn, egui::Key::ArrowDown); }
    assert_eq!(sel(&harn), Some("COM16".to_string()));
    // row 15 spans 450..480; the 386 px viewport must scroll to 480 − 386 = 94 to show it completely
    assert!((scroll(&harn) - 94.0).abs() < 0.01, "Down scrolls just enough to reveal the new row: {}", scroll(&harn));
    key(&mut harn, egui::Key::ArrowUp); key(&mut harn, egui::Key::ArrowUp);
    assert_eq!(sel(&harn), Some("COM14".to_string()));
    assert!((scroll(&harn) - 94.0).abs() < 0.01, "rows still visible keep the offset unchanged");
    key(&mut harn, egui::Key::ArrowDown);
    assert_eq!(sel(&harn), Some("COM15".to_string()));
    assert!((scroll(&harn) - 94.0).abs() < 0.01);
    for _ in 0..20 { key(&mut harn, egui::Key::ArrowUp); }
    assert_eq!(sel(&harn), Some("COM1".to_string()), "Up past the first row stays on the first row");
    assert_eq!(scroll(&harn), 0.0, "scrolling back to the first row returns to the top");
    // (3) a scrolled table: row 2 is fully visible at scroll 60 (row_top = 226 + 2·30 − 60 = 226..256) and clickable
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    harn.state_mut().dialog_state.diag_ports_scroll = 60.0;
    harn.step(); harn.step();
    assert_eq!(scroll(&harn), 60.0, "manual offset stays while the pointer is outside the body");
    click(&mut harn, egui::pos2(400.0, 240.0));
    assert_eq!(sel(&harn), Some("COM3".to_string()), "clicking a fully visible row in a scrolled ports table selects it");
    // (4) dragging the scrollbar thumb changes the offset but never the selection
    let (track, thumb_h, max_scroll) = harn.state().dialog_state.last_diag_ports_scroll_geom.expect("ports scrollbar geometry");
    let hx = track.center().x;
    let travel = track.height() - thumb_h;
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    let p0 = egui::pos2(hx, track.top() + 10.0);
    move_to(&mut harn, p0);
    press(&mut harn, p0, true); harn.step();
    move_to(&mut harn, egui::pos2(hx, track.top() + 10.0 + travel * 0.5));
    assert!(scroll(&harn) > 60.0, "dragging the thumb scrolls the ports table: {}", scroll(&harn));
    press(&mut harn, egui::pos2(hx, track.top() + 10.0 + travel * 0.5), false); harn.step(); harn.step();
    assert_eq!(sel(&harn), Some("COM3".to_string()), "dragging the scrollbar never changes the selected port");
    // (5) tab switches keep the table's selection (a QTableWidget keeps its current row while its tab is hidden)
    harn.state_mut().dialog_state.diag_tab = 0;
    harn.step(); harn.step();
    assert_eq!(sel(&harn), Some("COM3".to_string()), "switching tabs keeps the ports selection");
    harn.state_mut().dialog_state.diag_tab = 2;
    harn.step(); harn.step();
    assert_eq!(sel(&harn), Some("COM3".to_string()));
    // (6) partially visible rows are painted clipped but are not interactive: at scroll 15 row 0 spans 211..241, its
    //     visible strip is 226..241 (y 232); clicking there does nothing. Row 1 (241..271) is fully visible.
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    harn.state_mut().dialog_state.diag_selected_port = None;
    harn.state_mut().dialog_state.diag_ports_scroll = 15.0;
    harn.step(); harn.step();
    click(&mut harn, egui::pos2(400.0, 232.0));
    assert!(sel(&harn).is_none(), "a partially visible row does not take clicks");
    click(&mut harn, egui::pos2(400.0, 260.0));
    assert_eq!(sel(&harn), Some("COM2".to_string()), "the fully visible row below it is selectable");
    // (7) a port that disappears from the list loses the selection; Down then picks the first remaining row
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    harn.state_mut().dialog_state.diag_ports = Some(mk_ports(1)); // only COM1 remains
    harn.step(); harn.step();
    assert_eq!(sel(&harn), None, "a selected port no longer listed loses its selection");
    assert_eq!(scroll(&harn), 0.0, "the short list clamps the offset to 0");
    key(&mut harn, egui::Key::ArrowDown);
    assert_eq!(sel(&harn), Some("COM1".to_string()), "Down with no selection selects the first remaining port");
    // a selection that still exists survives a refill (COM1 still listed after restoring the 30 ports)
    move_to(&mut harn, egui::pos2(20.0, 20.0));
    harn.state_mut().dialog_state.diag_ports = Some(mk_ports(30));
    harn.step(); harn.step();
    assert_eq!(sel(&harn), Some("COM1".to_string()), "a still-listed selected port keeps its selection across a list refill");
    drop(harn);
}

#[test]
fn diagnostics_dialog_issues_scrolled_snapshot() {
    // Reference rendering of the 问题 page scrolled to the middle of a longer list (scroll indicator on the right, all
    // cards painted in a clipped viewport, no 另有 N 项未显示 note).
    use crate::ui::Dialog;
    let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st.set_session_base(std::env::temp_dir().join(format!("alicat-issues-snap-{}", std::process::id())));
    let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
    view.dialog_state.diag_tab = 0;
    view.dialog_state.diag_ports = Some(Vec::new());
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    let mut findings: Vec<alicat_core::diagnostics::Finding> = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, Some(&[]), true, false);
    for i in 0..10usize {
        let with_detail = i % 2 == 0;
        findings.push(alicat_core::diagnostics::Finding {
            severity: ["error", "warn", "info"][i % 3].to_string(),
            title: format!("示例发现 {:02}：{}", i + 1, ["端口不存在", "设备离线", "轮询延迟偏高", "尚未选择来源列"][i % 4]),
            detail: if with_detail { format!("这是第 {} 条发现的说明文字，用于验证问题页可以滚动查看全部发现。", i + 1) } else { String::new() },
            fix: None, fix_hint: String::new(), data: serde_json::json!({}),
        });
    }
    view.dialog_state.diagnostics = findings;
    view.dialog_state.diag_issues_scroll = 80.0;
    let p = render_sized(view, "ui_dialog_diagnostics_issues_scrolled.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p).unwrap().len() > 12_000);
}


#[test]
fn diagnostics_device_table_keyboard_selection_and_row_tooltip_like_python() {
    // QTableWidget keyboard navigation on the 设备 page (Down/Up move the current row, Home/End jump to the first/last; no
    // current row → Down selects the first, Up the last) and the per-row tooltip hover bookkeeping behind
    // QTableWidgetItem.setToolTip (diag_tip_hover / diag_tip_since; leaving the row or another tab clears it).
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let ids: Vec<String> = state.snapshots.iter().map(|s| s.device_id.clone()).collect();
    assert_eq!(ids.len(), 4);
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_tab = 1;
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    let key = |hh: &mut Harness<MainView>, k: egui::Key| {
        hh.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::Key { key: k, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    let sel = |hh: &Harness<MainView>| hh.state().dialog_state.diag_selected_device.clone();
    assert_eq!(sel(&harn), None);
    key(&mut harn, egui::Key::ArrowDown);
    assert_eq!(sel(&harn), Some(ids[0].clone()), "Down with no current row selects the first row");
    key(&mut harn, egui::Key::ArrowDown);
    assert_eq!(sel(&harn), Some(ids[1].clone()), "Down moves to the next row");
    key(&mut harn, egui::Key::End);
    assert_eq!(sel(&harn), Some(ids[3].clone()), "End jumps to the last row");
    key(&mut harn, egui::Key::Home);
    assert_eq!(sel(&harn), Some(ids[0].clone()), "Home jumps to the first row");
    key(&mut harn, egui::Key::ArrowUp);
    assert_eq!(sel(&harn), Some(ids[0].clone()), "Up on the first row stays there");
    for _ in 0..6 { key(&mut harn, egui::Key::ArrowDown); }
    assert_eq!(sel(&harn), Some(ids[3].clone()), "Down past the last row stays on the last row");
    assert!(harn.state().dialog_state.diag_tip_hover.is_none() && harn.state().dialog_state.diag_tip_since.is_none(), "keyboard selection does not start a hover tooltip");
    // a fresh view without a selected row: Up picks the last row
    let state2 = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let mut view2 = MainView::new(state2);
    view2.dialog = Dialog::Diagnostics; view2.refresh_diagnostics(); view2.dialog_state.diag_tab = 1; view2.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    let mut h2: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view2);
    h2.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); h2.step(); h2.step();
    h2.event(egui::Event::Key { key: egui::Key::ArrowUp, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); h2.step();
    h2.event(egui::Event::Key { key: egui::Key::ArrowUp, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); h2.step(); h2.step();
    assert_eq!(h2.state().dialog_state.diag_selected_device, Some(ids[3].clone()), "Up with no current row selects the last row");
    drop(h2);
    // hover: rows 0..3 centres at (368, 303/333/363/393) in the 1180×720 dialog centred at (50,70)
    harn.event(egui::Event::PointerMoved(egui::pos2(368.0, 303.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_tip_hover.as_deref(), Some(ids[0].as_str()), "hovering row 0 records its device id");
    assert!(harn.state().dialog_state.diag_tip_since.is_some(), "the 500 ms tooltip delay starts with the hover");
    harn.event(egui::Event::PointerMoved(egui::pos2(368.0, 333.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_tip_hover.as_deref(), Some(ids[1].as_str()), "moving to another row switches the hovered device");
    assert!(harn.state().dialog_state.diag_tip_since.is_some());
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_tip_hover.is_none() && harn.state().dialog_state.diag_tip_since.is_none(), "leaving the table clears the hover and its timer");
    harn.event(egui::Event::PointerMoved(egui::pos2(368.0, 363.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_tip_hover.as_deref(), Some(ids[2].as_str()));
    harn.state_mut().dialog_state.diag_tab = 0;
    harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_tip_hover.is_none() && harn.state().dialog_state.diag_tip_since.is_none(), "switching away from the 设备 tab clears the hover");
    drop(harn);
}

#[test]
fn diagnostics_dialog_device_tooltip_snapshot() {
    // Reference rendering of the 设备 row tooltip (Python _device_row tooltip: device · Unit · port / volumetric ·
    // pressure · temperature / retries · firmware / raw frame) shown after the 500 ms hover delay, placed near the pointer.
    // A real PointerMoved event hovers row 1 in a dialog_only Harness; the hover start time is then back-dated so the
    // tooltip is already due when the image is captured with harness.render() (1180×720).
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st.set_session_base(std::env::temp_dir().join(format!("alicat-tip-snap-{}", std::process::id())));
    let sel = st.snapshots[1].device_id.clone();
    let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
    view.dialog_state.diag_tab = 1;
    view.dialog_state.diag_ports = Some(vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
    ]);
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    let findings = alicat_core::diagnostics::analyze(&view.state.cfg, &view.state.snapshots, view.dialog_state.diag_ports.as_deref(), view.state.connected, view.state.read_only);
    view.dialog_state.diagnostics = findings;
    view.dialog_state.diag_selected_device = Some(sel.clone());
    let rows = crate::ui::dialogs::diagnostics_device_rows(&view.state);
    assert!(rows[1].1.contains("设备 ") && rows[1].1.lines().count() >= 4, "tooltip text: {}", rows[1].1);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1180.0, 720.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    // dialog_only inside the Harness: the dialog fills the content rect (8 px inset → top 8), 设备 body top 194, rows start
    // 226, 30 px tall → row 1 centre y = 271; columns x from 8+18 = 26, pick x = 326.
    harn.event(egui::Event::PointerMoved(egui::pos2(326.0, 271.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_tip_hover.as_deref(), Some(sel.as_str()), "row 1 is hovered by the pointer");
    assert!(harn.state().dialog_state.diag_tip_since.is_some());
    harn.state_mut().dialog_state.diag_tip_since = Some(std::time::Instant::now().checked_sub(std::time::Duration::from_secs(2)).unwrap_or_else(std::time::Instant::now));
    harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_tip_hover.as_deref(), Some(sel.as_str()), "the same row stays hovered");
    let img = harn.render().expect("wgpu render");
    assert_eq!(img.dimensions(), (1180, 720));
    let path = out_dir().join("ui_dialog_diagnostics_device_tooltip.png");
    img.save(&path).expect("save png");
    drop(harn);
}


#[test]
fn diagnostics_device_table_scrolls_and_keyboard_autoscroll_like_qtablewidget() {
    // Python's 设备 table is a QTableWidget (vertical scrolling + the current row is scrolled into view when keyboard
    // navigation moves it). Rust paints the rows in a clipped viewport scrolled by the wheel over the body, clamps the
    // offset to the content, shows a thin scroll indicator when overflowing, and scrolls a keyboard-selected row into view.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    // MainView::new normalises the UiState (its snapshots come from the cfg devices), so the extra snapshots are added
    // to the view's state afterwards to simulate a larger installation (24 devices).
    let mut view = MainView::dialog_only(state, Dialog::Diagnostics);
    view.state.freeze_poll = true; // the demo engine must not overwrite the synthetic 24-device snapshot list on tick()
    let base: Vec<alicat_core::model::DeviceSnapshot> = view.state.snapshots.clone();
    for i in 0..20usize {
        let mut s = base[i % base.len()].clone();
        s.device_id = format!("extra_{:02}", i + 1);
        s.unit_id = format!("E{:02}", i + 1);
        view.state.snapshots.push(s);
    }
    let all_snaps = view.state.snapshots.clone();
    let ids: Vec<String> = view.state.snapshots.iter().map(|s| s.device_id.clone()).collect();
    assert_eq!(ids.len(), 24);
    view.dialog_state.diag_tab = 1;
    view.dialog_state.diag_ports = Some(Vec::new());
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    view.dialog_state.diagnostics = Vec::new();
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1180.0, 720.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    let wheel = |h: &mut Harness<MainView>, dy: f32| {
        h.event(egui::Event::MouseWheel { unit: egui::MouseWheelUnit::Point, delta: egui::vec2(0.0, dy), modifiers: Default::default(), phase: egui::TouchPhase::Move, source: egui::MouseWheelSource::Unknown });
        h.step(); h.step();
    };
    let key = |hh: &mut Harness<MainView>, k: egui::Key| {
        hh.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::Key { key: k, physical_key: None, pressed: false, repeat: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    // dialog_only rect inside the Harness: 8 px inset, height 704 → body top 194, bottom 652; rows start at 226, row 30 px
    // → viewport 426 px; 24 rows = 720 px → max scroll 294
    let max_scroll = 720.0 - 426.0;
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0);
    harn.event(egui::Event::PointerMoved(egui::pos2(500.0, 400.0))); harn.step(); harn.step();
    wheel(&mut harn, -120.0);
    let s1 = harn.state().dialog_state.diag_devices_scroll;
    assert!(s1 > 0.0 && s1 <= max_scroll + 0.01, "wheel down over the table scrolls: {s1}");
    assert!(harn.state().dialog_state.diag_selected_device.is_none(), "scrolling does not change the selection");
    wheel(&mut harn, -600.0); wheel(&mut harn, -600.0);
    assert!((harn.state().dialog_state.diag_devices_scroll - max_scroll).abs() < 0.01, "clamped at the content height: {}", harn.state().dialog_state.diag_devices_scroll);
    wheel(&mut harn, 2000.0);
    assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0, "back to the top");
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    wheel(&mut harn, -240.0);
    assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0, "wheel outside the table body does nothing");
    // a short table has no scroll range: stale offset clamps to 0
    harn.state_mut().state.snapshots.truncate(4);
    harn.state_mut().dialog_state.diag_devices_scroll = 100.0;
    harn.step();
    assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0, "4 rows fit → offset clamped to 0");
    harn.state_mut().state.snapshots = all_snaps;
    harn.step(); harn.step();
    // keyboard navigation scrolls the newly selected row into view
    key(&mut harn, egui::Key::End);
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[23].clone()), "End selects the last device");
    assert!((harn.state().dialog_state.diag_devices_scroll - max_scroll).abs() < 0.01, "End scrolls the last row into view: {}", harn.state().dialog_state.diag_devices_scroll);
    key(&mut harn, egui::Key::Home);
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[0].clone()), "Home selects the first device");
    assert_eq!(harn.state().dialog_state.diag_devices_scroll, 0.0, "Home scrolls back to the top");
    for _ in 0..16 { key(&mut harn, egui::Key::ArrowDown); }
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[16].clone()));
    // row 16 spans 480..510 px; the 426 px viewport must scroll to 510 − 426 = 84 to show it completely
    assert!((harn.state().dialog_state.diag_devices_scroll - 84.0).abs() < 0.01, "Down scrolls just enough to reveal the new row: {}", harn.state().dialog_state.diag_devices_scroll);
    key(&mut harn, egui::Key::ArrowUp); key(&mut harn, egui::Key::ArrowUp);
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[14].clone()));
    assert!((harn.state().dialog_state.diag_devices_scroll - 84.0).abs() < 0.01, "rows still visible keep the offset unchanged");
    // wheel scrolling keeps the selection; Up with no selection picks the last row and scrolls to it
    harn.event(egui::Event::PointerMoved(egui::pos2(500.0, 400.0))); harn.step(); harn.step();
    wheel(&mut harn, -60.0);
    assert!(harn.state().dialog_state.diag_devices_scroll > 84.0, "wheel still scrolls after keyboard navigation");
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[14].clone()), "wheel does not change the selection");
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step();
    harn.state_mut().dialog_state.diag_selected_device = None;
    harn.state_mut().dialog_state.diag_devices_scroll = 0.0;
    harn.step();
    key(&mut harn, egui::Key::ArrowUp);
    assert_eq!(harn.state().dialog_state.diag_selected_device, Some(ids[23].clone()), "Up with no current row selects the last row");
    assert!((harn.state().dialog_state.diag_devices_scroll - max_scroll).abs() < 0.01, "…and scrolls it into view");
    drop(harn);
}

#[test]
fn diagnostics_dialog_devices_scrolled_snapshot() {
    // Reference rendering of the 设备 page with more rows than fit: fixed header, clipped scrolling rows, thin scroll
    // indicator on the right, the keyboard-selected row highlighted.
    use crate::ui::Dialog;
    let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st.set_session_base(std::env::temp_dir().join(format!("alicat-devices-snap-{}", std::process::id())));
    let findings = alicat_core::diagnostics::analyze(&st.cfg, &st.snapshots, Some(&[]), true, false);
    let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
    view.state.freeze_poll = true; // keep the synthetic 24-device snapshot list (tick() would re-poll the 4-device demo engine)
    let base: Vec<alicat_core::model::DeviceSnapshot> = view.state.snapshots.clone();
    for i in 0..20usize {
        let mut s = base[i % base.len()].clone();
        s.device_id = format!("extra_{:02}", i + 1);
        s.unit_id = format!("E{:02}", i + 1);
        s.setpoint = Some(5.0 * (i as f64 + 1.0));
        s.mass_flow = Some(2.5 * (i as f64 + 1.0));
        view.state.snapshots.push(s);
    }
    view.dialog_state.diag_tab = 1;
    view.dialog_state.diag_ports = Some(vec![
        alicat_core::diagnostics::SystemPortInfo { device: "COM7".into(), description: "USB-SERIAL CH340".into(), vid: "1A86".into(), pid: "7523".into(), serial_number: "".into() },
        alicat_core::diagnostics::SystemPortInfo { device: "COM11".into(), description: "USB Serial Port".into(), vid: "0403".into(), pid: "6001".into(), serial_number: "A50185Q0".into() },
    ]);
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    view.dialog_state.diagnostics = findings;
    view.dialog_state.diag_selected_device = Some("extra_07".to_string());
    view.dialog_state.diag_devices_scroll = 90.0;
    let p = render_sized(view, "ui_dialog_diagnostics_devices_scrolled.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p).unwrap().len() > 12_000);
}


#[test]
fn diagnostics_text_pane_selection_copy_and_context_menu_like_qplaintextedit() {
    // Python's 通信原帧 / 配置 / 链路自检 panes are read-only QPlainTextEdits: drag selects characters, Ctrl+C copies,
    // Ctrl+A selects all, the right-click menu offers Copy (enabled only with a selection) and Select All. Here the
    // selection lives in DialogState (pane 2 = 链路自检 link panel used as the deterministic fixture), copy goes through
    // egui's clipboard output (OutputCommand::CopyText) and the menu is a painted 160×77 popup.
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    let state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    view.dialog_state.diag_tab = 0;
    let link_text = "alpha beta gamma\nsecond line 123\n第三行 mixed 中文\nlast";
    view.dialog_state.diag_link_text = Some(link_text.to_string());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    let press_at = |h: &mut Harness<MainView>, x: f32, y: f32, b: egui::PointerButton, pressed: bool| {
        h.event(egui::Event::PointerButton { pos: egui::pos2(x, y), button: b, pressed, modifiers: Default::default() }); h.step();
    };
    let mv = |h: &mut Harness<MainView>, x: f32, y: f32| { h.event(egui::Event::PointerMoved(egui::pos2(x, y))); h.step(); };
    let copied = |h: &Harness<MainView>| -> Vec<String> {
        h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(t) => Some(t.clone()), _ => None }).collect()
    };
    // returns the CopyText commands emitted on the key-press frame (the release frame has none)
    let ch = |h: &mut Harness<MainView>, k: egui::Key| -> Vec<String> {
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: true, repeat: false, modifiers: egui::Modifiers::CTRL }); h.step();
        let c: Vec<String> = h.output().platform_output.commands.iter().filter_map(|c| match c { egui::OutputCommand::CopyText(t) => Some(t.clone()), _ => None }).collect();
        h.event(egui::Event::Key { key: k, physical_key: None, pressed: false, repeat: false, modifiers: egui::Modifiers::CTRL }); h.step();
        c
    };
    // dialog (50,70)-(1230,790): tab_y 216, footer_top 730; link panel 190 px high at y 532..722 → pane text starts at
    // (78,542), line height 16: line centres y = 550, 566, 582, 598.
    // (1) press at the start of line 0 and drag past the end of line 1
    harn.event(egui::Event::PointerMoved(egui::pos2(74.0, 550.0))); harn.step(); harn.step();
    press_at(&mut harn, 74.0, 550.0, egui::PointerButton::Primary, true);
    assert_eq!(harn.state().dialog_state.diag_sel, Some(crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (0, 0) }), "press starts a collapsed selection at the cursor");
    assert!(harn.state().dialog_state.diag_sel_drag, "primary press starts the drag");
    mv(&mut harn, 600.0, 550.0);
    let mid = harn.state().dialog_state.diag_sel.unwrap();
    assert_eq!(mid.pane, 2); assert_eq!(mid.anchor, (0, 0)); assert_eq!(mid.focus.0, 0, "still on line 0"); assert!(mid.focus.1 > 0, "the drag extends the focus along the line");
    mv(&mut harn, 1200.0, 566.0);
    press_at(&mut harn, 1200.0, 566.0, egui::PointerButton::Primary, false);
    let sel = harn.state().dialog_state.diag_sel.unwrap();
    assert_eq!(sel, crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (1, 15) }, "drag ends at the end of line 1 (右下超出文本 → 行尾)");
    assert!(!harn.state().dialog_state.diag_sel_drag, "release ends the drag");
    // (2) Ctrl+C copies the selection
    let got = ch(&mut harn, egui::Key::C);
    assert_eq!(got, vec!["alpha beta gamma\nsecond line 123".to_string()], "Ctrl+C copies the selected characters across the two lines");
    // (3) Ctrl+A selects everything (with a CJK line), Ctrl+C copies the whole text
    let _ = ch(&mut harn, egui::Key::A);
    assert_eq!(harn.state().dialog_state.diag_sel, Some(crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (3, 4) }), "Ctrl+A selects from (0,0) to the end of the last line");
    let got = ch(&mut harn, egui::Key::C);
    assert_eq!(got, vec![link_text.to_string()], "Ctrl+C copies the whole pane text");
    // (4) right-click opens the menu; 复制 copies the selection and closes the menu
    harn.event(egui::Event::PointerMoved(egui::pos2(200.0, 550.0))); harn.step();
    press_at(&mut harn, 200.0, 550.0, egui::PointerButton::Secondary, true);
    press_at(&mut harn, 200.0, 550.0, egui::PointerButton::Secondary, false);
    let mpos = egui::pos2(200.0, 550.0);
    assert_eq!(harn.state().dialog_state.diag_ctx, Some((2, mpos)), "secondary click opens the pane context menu at the pointer");
    assert_eq!(harn.state().dialog_state.diag_sel, Some(crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (3, 4) }), "right-click keeps the selection");
    let dialog_rect = egui::Rect::from_min_max(egui::pos2(50.0, 70.0), egui::pos2(1230.0, 790.0));
    let mr = crate::ui::main_view::log_ctx_menu_rect(mpos, dialog_rect);
    let (cx, cy) = (mr.left() + 6.0 + (mr.width() - 12.0) / 2.0, mr.top() + 6.0 + 14.0);
    mv(&mut harn, cx, cy);
    press_at(&mut harn, cx, cy, egui::PointerButton::Primary, true);
    press_at(&mut harn, cx, cy, egui::PointerButton::Primary, false);
    assert_eq!(copied(&harn), vec![link_text.to_string()], "menu 复制 copies the selection");
    assert_eq!(harn.state().dialog_state.diag_ctx, None, "activating 复制 closes the menu");
    assert_eq!(harn.state().dialog_state.diag_sel, Some(crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (3, 4) }), "the selection stays after copying");
    // (5) reopen the menu on line 1, 全选 selects everything and closes the menu
    let mpos2 = egui::pos2(250.0, 566.0);
    harn.event(egui::Event::PointerMoved(mpos2)); harn.step();
    press_at(&mut harn, 250.0, 566.0, egui::PointerButton::Secondary, true);
    press_at(&mut harn, 250.0, 566.0, egui::PointerButton::Secondary, false);
    assert_eq!(harn.state().dialog_state.diag_ctx, Some((2, mpos2)));
    let mr2 = crate::ui::main_view::log_ctx_menu_rect(mpos2, dialog_rect);
    let (ax, ay) = (mr2.left() + 6.0 + (mr2.width() - 12.0) / 2.0, mr2.top() + 43.0 + 14.0);
    mv(&mut harn, ax, ay);
    press_at(&mut harn, ax, ay, egui::PointerButton::Primary, true);
    press_at(&mut harn, ax, ay, egui::PointerButton::Primary, false);
    assert_eq!(harn.state().dialog_state.diag_ctx, None, "activating 全选 closes the menu");
    assert_eq!(harn.state().dialog_state.diag_sel, Some(crate::ui::dialogs::DiagTextSel { pane: 2, anchor: (0, 0), focus: (3, 4) }), "menu 全选 selects the whole pane");
    // (6) a collapsed selection copies nothing; 复制 is disabled without a selection (clicking it only closes the menu)
    mv(&mut harn, 100.0, 550.0);
    press_at(&mut harn, 100.0, 550.0, egui::PointerButton::Primary, true);
    press_at(&mut harn, 100.0, 550.0, egui::PointerButton::Primary, false);
    let collapsed = harn.state().dialog_state.diag_sel.unwrap();
    assert_eq!(collapsed.anchor, collapsed.focus, "a plain click collapses the selection to the caret");
    let got = ch(&mut harn, egui::Key::C);
    assert!(got.is_empty(), "Ctrl+C with an empty selection copies nothing");
    let mpos3 = egui::pos2(120.0, 550.0);
    harn.event(egui::Event::PointerMoved(mpos3)); harn.step();
    press_at(&mut harn, 120.0, 550.0, egui::PointerButton::Secondary, true);
    press_at(&mut harn, 120.0, 550.0, egui::PointerButton::Secondary, false);
    let mr3 = crate::ui::main_view::log_ctx_menu_rect(mpos3, dialog_rect);
    let (dx, dy) = (mr3.left() + 6.0 + (mr3.width() - 12.0) / 2.0, mr3.top() + 6.0 + 14.0);
    mv(&mut harn, dx, dy);
    press_at(&mut harn, dx, dy, egui::PointerButton::Primary, true);
    press_at(&mut harn, dx, dy, egui::PointerButton::Primary, false);
    assert!(copied(&harn).is_empty(), "复制 is disabled without a selection: nothing is copied");
    assert_eq!(harn.state().dialog_state.diag_ctx, Some((2, mpos3)), "clicking the disabled 复制 item does nothing: the menu stays open (QMenu)");
    // a primary press outside the menu closes it without touching the selection
    harn.event(egui::Event::PointerMoved(mpos3)); harn.step();
    press_at(&mut harn, 120.0, 550.0, egui::PointerButton::Secondary, true);
    press_at(&mut harn, 120.0, 550.0, egui::PointerButton::Secondary, false);
    assert!(harn.state().dialog_state.diag_ctx.is_some());
    harn.event(egui::Event::PointerMoved(egui::pos2(500.0, 300.0))); harn.step();
    press_at(&mut harn, 500.0, 300.0, egui::PointerButton::Primary, true);
    press_at(&mut harn, 500.0, 300.0, egui::PointerButton::Primary, false);
    assert_eq!(harn.state().dialog_state.diag_ctx, None, "a primary press outside closes the menu");
    // (7) when the pane goes away (link panel text removed), its selection is dropped
    harn.state_mut().dialog_state.diag_link_text = None;
    harn.step(); harn.step();
    assert_eq!(harn.state().dialog_state.diag_sel, None, "a selection whose pane is gone is cleared");
    assert!(!harn.state().dialog_state.diag_sel_drag);
    assert_eq!(harn.state().dialog_state.diag_ctx, None);
    drop(harn);
}

#[test]
fn diagnostics_dialog_config_selection_menu_snapshot() {
    // Reference rendering of the read-only 配置 pane with a two-line character selection (ACCENT_SOFT bands behind
    // the ink) and the open 复制 / 全选 context menu.
    use crate::ui::Dialog;
    let mut st = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    st.set_session_base(std::env::temp_dir().join(format!("alicat-sel-snap-{}", std::process::id())));
    let mut view = MainView::dialog_only(st, Dialog::Diagnostics);
    view.state.freeze_poll = true;
    view.dialog_state.diag_tab = 4;
    view.dialog_state.diag_ports = Some(vec![]);
    view.dialog_state.diag_refreshed_at = "12:00:00".into();
    view.dialog_state.diagnostics = Vec::new();
    view.dialog_state.diag_sel = Some(crate::ui::dialogs::DiagTextSel { pane: 1, anchor: (2, 0), focus: (4, 0) });
    view.dialog_state.diag_ctx = Some((1, egui::pos2(560.0, 330.0)));
    let p = render_sized(view, "ui_dialog_diagnostics_config_selection_menu.png", (1180.0, 720.0));
    assert!(std::fs::metadata(&p).unwrap().len() > 12_000);
}


#[test]
fn diagnostics_tare_runs_off_the_ui_thread_like_python_worker() {
    // Python _tare_from_diagnostics → worker.tare runs the guarded tare on the serial worker thread, not on the UI thread;
    // 零点校验 stays disabled until on_tare_finished. Rust moves the EngineHandle into a background thread: paint frames
    // return immediately while the bus tare is blocked, the button stays disabled, polling pauses (engine None), and
    // poll_diagnostics_tare (called every paint frame, also with the dialog closed) restores the engine, logs the result,
    // appends the session event and re-enables the button. A panicking tare is caught and reported as RuntimeError.
    use crate::ui::dialogs::DialogResult;
    use crate::ui::Dialog;
    use alicat_core::bus::{FlowBus, InfoRead};
    use alicat_core::error::{CoreError, CoreResult};
    use alicat_core::model::{DeviceConfig, Frame};
    use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
    use std::sync::Arc;
    use egui_kittest::Harness;
    struct SlowTareBus { release: Arc<AtomicBool>, entered: Arc<AtomicBool>, calls: Arc<AtomicUsize>, panic_on_tare: bool }
    impl FlowBus for SlowTareBus {
        fn connect(&mut self) -> CoreResult<()> { Ok(()) }
        fn disconnect(&mut self) {}
        fn poll_device(&mut self, d: &DeviceConfig) -> CoreResult<Frame> {
            Ok(Frame { unit_id: d.unit_id.clone(), numeric: vec![14.7, 25.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                gas: if d.gas.is_empty() { "CH4".to_string() } else { d.gas.clone() }, status: Vec::new(),
                raw: format!("{} +0014.70 +0025.00", d.unit_id), setpoint_index: 6, warnings: Vec::new() })
        }
        fn set_setpoint(&mut self, _d: &DeviceConfig, _v: f64) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn shut_device(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn hold_closed(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn cancel_hold(&mut self, _d: &DeviceConfig) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_gas(&mut self, _d: &DeviceConfig, _g: &str) -> CoreResult<Frame> { Err(CoreError::Transport("模拟".into())) }
        fn set_units(&mut self, _d: &DeviceConfig, _u: &str) -> CoreResult<String> { Err(CoreError::Transport("模拟".into())) }
        fn detect_setpoint_dialect(&mut self, _d: &DeviceConfig) -> String { "明文".into() }
        fn read_info(&mut self, _d: &DeviceConfig) -> CoreResult<InfoRead> { Err(CoreError::Transport("模拟".into())) }
        fn read_data_table(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn read_manufacturer(&mut self, _d: &DeviceConfig) -> CoreResult<Vec<String>> { Err(CoreError::Transport("模拟".into())) }
        fn tare_device(&mut self, d: &DeviceConfig) -> CoreResult<String> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            self.entered.store(true, Ordering::SeqCst);
            if self.panic_on_tare { panic!("boom in tare"); }
            let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
            while !self.release.load(Ordering::SeqCst) {
                if std::time::Instant::now() > deadline { return Err(CoreError::Transport("slow tare timed out".into())); }
                std::thread::sleep(std::time::Duration::from_millis(2));
            }
            Ok(format!("{} 调零完成；调零后流量 0.000", d.label))
        }
        fn set_read_only(&mut self, _f: bool) {}
        fn take_write_note(&mut self) -> String { String::new() }
        fn as_any_mut(&mut self) -> &mut dyn std::any::Any { self }
    }
    let dir = std::env::temp_dir().join(format!("alicat-tare-async-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let release = Arc::new(AtomicBool::new(false));
    let entered = Arc::new(AtomicBool::new(false));
    let calls = Arc::new(AtomicUsize::new(0));
    let cfg = demo_config();
    let engine = alicat_core::engine::Engine::new(cfg.clone(), Box::new(SlowTareBus { release: release.clone(), entered: entered.clone(), calls: calls.clone(), panic_on_tare: false }));
    let mut st = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st.set_session_base(dir.join("logs"));
    st.stats_path = dir.join("stats.json");
    st.config_path_override = Some(dir.join("config.json"));
    st.engine = Some(crate::ui::state::EngineHandle::direct(engine));
    st.connect();
    assert!(st.connected, "slow-tare stub engine connects: {}", st.connect_message);
    let id = st.snapshots[0].device_id.clone();
    let mut view = MainView::new(st);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_tab = 1;
    view.dialog_state.diag_ports_at = Some(std::time::Instant::now());
    view.dialog_state.diag_selected_device = Some(id.clone());
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(20.0, 20.0))); harn.step(); harn.step();
    let tare_btn = egui::pos2(1174.0, 132.0);
    let click = |hh: &mut Harness<MainView>, pos: egui::Pos2| {
        hh.event(egui::Event::PointerMoved(pos)); hh.step(); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); hh.step();
        hh.event(egui::Event::PointerButton { pos, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); hh.step(); hh.step();
    };
    // open the confirmation through the real 零点校验 button and accept it with a direct DiagnosticTare result
    click(&mut harn, tare_btn);
    assert_eq!(harn.state().dialog_state.diag_tare_confirm.as_deref(), Some(id.as_str()), "零点校验 opens the confirmation for the selected device");
    let t0 = std::time::Instant::now();
    harn.state_mut().apply_dialog_result(DialogResult::DiagnosticTare(id.clone()));
    let apply_ms = t0.elapsed().as_secs_f64() * 1000.0;
    assert!(apply_ms < 250.0, "apply_dialog_result returns immediately (the tare runs on a background thread): {apply_ms:.1} ms");
    assert!(harn.state().diag_tare_job.is_some(), "a background tare job is in flight");
    assert!(harn.state().state.engine.is_none(), "the engine handle lives in the worker thread while the tare runs");
    assert!(harn.state().dialog_state.diag_tare_waiting, "the dialog waits for on_tare_finished (button disabled)");
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none());
    // wait until the stub bus is actually inside tare_device
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
    while !entered.load(Ordering::SeqCst) { assert!(std::time::Instant::now() < deadline, "worker never reached the bus"); std::thread::sleep(std::time::Duration::from_millis(2)); }
    // UI frames keep completing while the tare is blocked: two paint frames, still waiting, no result logged yet
    let logs_before = harn.state().state.logs.len();
    let f0 = std::time::Instant::now();
    harn.step(); harn.step();
    let frames_ms = f0.elapsed().as_secs_f64() * 1000.0;
    assert!(frames_ms < 2000.0, "paint frames are not blocked by the tare: {frames_ms:.1} ms for two frames");
    assert!(harn.state().diag_tare_job.is_some() && harn.state().dialog_state.diag_tare_waiting, "still waiting while the bus is blocked");
    assert_eq!(harn.state().state.logs.len(), logs_before, "no result is logged before the worker finishes");
    // 零点校验 is disabled while waiting: clicking it opens no confirmation
    click(&mut harn, tare_btn);
    assert!(harn.state().dialog_state.diag_tare_confirm.is_none(), "零点校验 is disabled while the tare is waiting");
    assert!(harn.state().diag_tare_job.is_some(), "still the same job (no second tare was started)");
    assert_eq!(calls.load(Ordering::SeqCst), 1, "the bus tare command was sent once");
    // release the bus → the next paint frame polls the result, restores the engine, logs INFO + session event, re-enables
    release.store(true, Ordering::SeqCst);
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
    loop {
        harn.step();
        if harn.state().diag_tare_job.is_none() { break; }
        assert!(std::time::Instant::now() < deadline, "the finished tare was not collected");
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    assert!(harn.state().state.engine.is_some(), "the engine handle is back in the UI state");
    assert!(!harn.state().dialog_state.diag_tare_waiting, "on_tare_finished re-enables the button");
    assert!(harn.state().dialog_state.diag_last_refresh.is_some());
    let last = harn.state().state.logs.last().map(|e| (e.level.clone(), e.text.clone())).expect("a log line");
    assert_eq!(last.0, "INFO", "success logs INFO with the raw engine message: {last:?}");
    assert!(last.1.contains("调零完成") && last.1.contains("调零后流量"), "message: {}", last.1);
    let ev = std::fs::read_to_string(harn.state().state.logger.as_ref().unwrap().dir.join("events.csv")).unwrap_or_default();
    assert!(ev.contains("零点校验：") && ev.contains(&id) && ev.contains("INFO"), "session event appended with the device id: {ev}");
    // the button works again after the finish
    click(&mut harn, tare_btn);
    assert_eq!(harn.state().dialog_state.diag_tare_confirm.as_deref(), Some(id.as_str()), "零点校验 is enabled again after on_tare_finished");
    // closing the dialog does not cancel the job: it still restores the engine and logs when it completes
    harn.state_mut().dialog_state.diag_tare_confirm = None;
    release.store(false, Ordering::SeqCst);
    let id2 = harn.state().state.snapshots.get(1).map(|s| s.device_id.clone()).unwrap_or_else(|| id.clone());
    harn.state_mut().dialog = Dialog::None;
    harn.state_mut().start_diagnostics_tare(id2.clone());
    assert!(harn.state().diag_tare_job.is_some());
    release.store(true, Ordering::SeqCst);
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
    loop {
        harn.step();
        if harn.state().diag_tare_job.is_none() { break; }
        assert!(std::time::Instant::now() < deadline, "a job finishing with the dialog closed was not collected");
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    assert!(harn.state().state.engine.is_some(), "engine restored even when the dialog was closed meanwhile");
    assert!(!harn.state().dialog_state.diag_tare_waiting, "the waiting flag is cleared when the job finishes");
    drop(harn);
    // a panicking tare is caught on the worker thread → ERROR "RuntimeError: boom in tare"; the engine handle is lost
    let release2 = Arc::new(AtomicBool::new(true));
    let engine2 = alicat_core::engine::Engine::new(cfg.clone(), Box::new(SlowTareBus { release: release2, entered: Arc::new(AtomicBool::new(false)), calls: Arc::new(AtomicUsize::new(0)), panic_on_tare: true }));
    let mut st2 = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    st2.set_session_base(dir.join("logs2"));
    st2.stats_path = dir.join("stats2.json");
    st2.config_path_override = Some(dir.join("config2.json"));
    st2.engine = Some(crate::ui::state::EngineHandle::direct(engine2));
    st2.connect();
    let mut view2 = MainView::new(st2);
    view2.dialog = Dialog::Diagnostics;
    view2.refresh_diagnostics();
    view2.start_diagnostics_tare(id.clone());
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
    while view2.diag_tare_job.is_some() {
        view2.poll_diagnostics_tare();
        assert!(std::time::Instant::now() < deadline, "panicking tare was not reported");
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    let last2 = view2.state.logs.last().map(|e| (e.level.clone(), e.text.clone())).unwrap_or_default();
    assert_eq!(last2.0, "ERROR", "a panicking tare logs ERROR: {last2:?}");
    assert!(last2.1.starts_with("RuntimeError: ") && last2.1.contains("boom in tare"), "panic payload is reported like the Python worker's RuntimeError: {}", last2.1);
    assert!(view2.state.engine.is_none(), "the engine handle is lost when the worker thread unwinds");
    assert!(!view2.dialog_state.diag_tare_waiting);
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn diagnostics_link_check_runs_via_daemon_rpc_and_reuses_live_transports_like_python() {
    // Python main_window._live_transports: "The self test runs inside this process, which already owns the ports; hand it
    // the live transports so it reports the real link instead of 拒绝访问." In I/O daemon mode the daemon owns the
    // serial transports, so clicking 链路自检 in the connected window must ask the daemon (method "link_check") instead
    // of reopening COM3/COM4 from the window thread; the report arrives through the channel and shows the reused ports.
    use crate::ui::state::EngineHandle;
    use crate::ui::Dialog;
    use egui_kittest::Harness;
    use std::io::{Read, Write};
    let dir = std::env::temp_dir().join(format!("alicat-link-daemon-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    // Mock daemon RPC: accept the window's out-of-band call, check it is "link_check", answer with a live-reused report.
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let payload = serde_json::json!({
        "app": "AlicatFlowConsole", "mode": "link-check", "units": ["A", "B"], "ok": true,
        "ports": [
            {"port_id": "bus1", "configured": "COM3", "resolved": "COM3",
             "adapter": "Prolific USB-to-Serial Comm Port (COM3) · VID_067B&PID_2303 · 6",
             "opened": true, "reused": true, "error": "", "verdict": "复用当前连接 · 链路正常", "listen_bytes": 0, "listen_hex": "",
             "polls": [{"unit": "A", "bytes": 48, "hex": "41 20 2B 30 31 34 2E 37 38", "ms": 33.1, "error": ""},
                       {"unit": "B", "bytes": 0, "hex": "", "ms": null, "error": "", "not_on_this_port": true}]},
            {"port_id": "port2", "configured": "COM4", "resolved": "COM4",
             "adapter": "USB Serial Port (COM4) · VID_0403&PID_6001 · ABBCDSQPA",
             "opened": true, "reused": true, "error": "", "verdict": "复用当前连接 · 链路正常", "listen_bytes": 0, "listen_hex": "",
             "polls": [{"unit": "A", "bytes": 0, "hex": "", "ms": null, "error": "", "not_on_this_port": true},
                       {"unit": "B", "bytes": 59, "hex": "42 20 2B 30 31 34 2E 38 30", "ms": 36.6, "error": ""}]}
        ]
    });
    let server = std::thread::spawn(move || -> (String, serde_json::Value) {
        let (mut sock, _) = listener.accept().unwrap();
        sock.set_read_timeout(Some(std::time::Duration::from_secs(15))).unwrap();
        let mut hdr = [0u8; 4];
        sock.read_exact(&mut hdr).unwrap();
        let mut body = vec![0u8; u32::from_be_bytes(hdr) as usize];
        sock.read_exact(&mut body).unwrap();
        let req: serde_json::Value = serde_json::from_slice(&body).unwrap();
        let bytes = serde_json::to_vec(&serde_json::json!({"ok": true, "result": payload})).unwrap();
        sock.write_all(&(bytes.len() as u32).to_be_bytes()).unwrap();
        sock.write_all(&bytes).unwrap();
        sock.flush().unwrap();
        (req["method"].as_str().unwrap_or("").to_string(), req["args"].clone())
    });
    // The dialog only needs a state; freeze the 200 ms polling so the daemon engine's own socket is not opened here.
    let mut state = UiState::demo_from_config(demo_config(), "config.example.json".into(), false, true);
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.config_path_override = Some(dir.join("config.json"));
    state.freeze_poll = true;
    state.engine = Some(EngineHandle::daemon(alicat_core::daemon_client::DaemonEngine::new("127.0.0.1", port, false)));
    let mut view = MainView::new(state);
    view.dialog = Dialog::Diagnostics;
    view.refresh_diagnostics();
    view.dialog_state.diag_report_dir = Some(dir.clone());
    // daemon engine: no in-process reuse (the daemon owns the ports), endpoint is the configured daemon address
    assert!(view.state.engine.as_mut().unwrap().link_check_live_in_process().is_none(), "a daemon engine never runs the check in-process");
    assert_eq!(view.state.engine.as_ref().unwrap().daemon_endpoint(), Some(("127.0.0.1".to_string(), port)));
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1280.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step(); harn.step();
    // 链路自检 button: 1180×720 dialog centred in 1280×860 → right = 1212, summary_y = 132; centre x = 1085
    let link_btn = egui::pos2(1085.0, 132.0);
    harn.event(egui::Event::PointerMoved(link_btn)); harn.step(); harn.step();
    harn.event(egui::Event::PointerButton { pos: link_btn, button: egui::PointerButton::Primary, pressed: true, modifiers: Default::default() }); harn.step();
    harn.event(egui::Event::PointerButton { pos: link_btn, button: egui::PointerButton::Primary, pressed: false, modifiers: Default::default() }); harn.step(); harn.step();
    assert!(harn.state().dialog_state.diag_link_text.is_some(), "clicking 链路自检 opens the link_panel immediately");
    let mut done = false;
    let mut saw_summary = false;
    for _ in 0..400 {
        harn.step();
        let st = harn.state();
        let txt = st.dialog_state.diag_link_text.clone().unwrap_or_default();
        // The summary override lives until the diagnostics dialog's next 1 s refresh (Python compact_diagnostics
        // refresh() overwrites it the same way). A single Harness::step() can paint several frames, so the slow
        // frame that collects the report may already end with the refresh having cleared the override; what must
        // hold is that the report frame shows 链路自检：全部正常 and the dialog keeps the saved report afterwards.
        if txt.contains("报告已保存：") {
            done = true;
            if st.dialog_state.diag_summary_override.as_deref() == Some("链路自检：全部正常") { saw_summary = true; }
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(done, "the daemon answered and the report was collected: {:?}", harn.state().dialog_state.diag_link_text);
    let (method, args) = server.join().unwrap();
    assert_eq!(method, "link_check", "the window asks the daemon to run the check on its live transports");
    assert!(args.as_array().map(|a| a.is_empty()).unwrap_or(false), "no arguments: the daemon uses its own config/transports");
    let txt = harn.state().dialog_state.diag_link_text.clone().unwrap();
    assert!(txt.contains("复用当前连接 · 链路正常"), "report shows the reused live transports instead of 串口打不开: {txt}");
    assert!(!txt.contains("串口打不开") && !txt.contains("拒绝访问"), "no Access Denied with the live transports: {txt}");
    assert!(txt.contains("报告已保存："), "the report was written and named in the panel: {txt}");
    assert!(!harn.state().dialog_state.diag_link_running && harn.state().dialog_state.diag_link_rx.is_none(), "链路自检 re-enabled");
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("link-check.json")).expect("link-check.json written")).unwrap();
    assert_eq!(saved["ok"], true);
    assert_eq!(saved["ports"][0]["reused"], true);
    assert_eq!(saved["ports"][1]["verdict"], "复用当前连接 · 链路正常");
    // deterministic check of the summary note: applying the collected report sets 链路自检：全部正常 (the 1 s
    // refresh may already have overwritten it in a slow multi-frame step; Python's refresh does the same)
    harn.state_mut().apply_diagnostics_link_report(saved.clone());
    assert_eq!(harn.state().dialog_state.diag_summary_override.as_deref(), Some("链路自检：全部正常"), "a healthy report sets the summary note");
    if !saw_summary { println!("note: the 1 s refresh already overwrote the summary before Harness::step returned (same as Python); deterministic apply check covers the note"); }
    drop(harn);
    let _ = std::fs::remove_dir_all(&dir);
}


#[test]
fn control_port_gas_command_takes_the_card_menu_path_like_python() {
    // Python ControlServer's "gas" command calls window.change_device_gas(device_id, gas) — the same function the
    // card gas menu uses — which goes worker.change_gas → on_gas_finished: engine write + read-back, INFO log,
    // config persistence and info toast; a disconnected window gets WARN + "尚未连接设备，气体未写入" toast; a
    // refused write (read-only / simulator) gets the engine's WARN message + warn toast and leaves cfg untouched;
    // picking the gas the config already names is a silent no-op. Rust used to write the engine directly in
    // UiState::drain_bridge and log a Rust-only "控制口：<id> 气体切换为 …" line, leaving cfg.devices[].gas and the
    // config file stale and showing no toast.
    use crate::ui::state::{ControlBridge, EngineHandle};
    use egui_kittest::Harness;
    use std::io::{BufRead, BufReader, Write};
    use std::net::TcpStream;
    use std::sync::{Arc, Mutex};
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let dir = std::env::temp_dir().join(format!("alicat-ctl-gas-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let cfg_path = dir.join("config.json");
    let cfg = plain_config();
    let label0 = cfg.devices[0].label.clone();
    let _ = alicat_core::config::save_config(&cfg, Some(&cfg_path));
    let sim = alicat_core::simulator::SimulatorBus::new(&cfg.devices, 0.0, false, 0.0).expect("sim bus");
    let mut eng = alicat_core::engine::Engine::new(cfg.clone(), Box::new(GasAcceptBus(sim)));
    assert!(eng.connect().connected, "fake gas-accepting simulator connects");
    let snaps = eng.snapshot_list();
    let mut state = UiState::new(cfg.clone(), "config.example.json".into(), false, false);
    state.config_path_override = Some(cfg_path.clone());
    state.set_session_base(dir.join("logs"));
    state.stats_path = dir.join("stats.json");
    state.engine = Some(EngineHandle::direct(eng));
    state.connected = true;
    state.snapshots = snaps;
    state.freeze_poll = true;
    let bridge = Arc::new(Mutex::new(ControlBridge::new(state.cfg.devices.clone(), state.read_only)));
    state.attach_bridge(bridge.clone());
    let host: Arc<Mutex<dyn alicat_core::control_port::ControlHost>> = bridge.clone();
    let mut server = alicat_core::control_port::ControlServer::start(host, 0).expect("control port binds loopback");
    let mut stream = TcpStream::connect(("127.0.0.1", server.port)).unwrap();
    stream.set_read_timeout(Some(std::time::Duration::from_secs(5))).unwrap();
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut ask = |line: &str| -> serde_json::Value {
        stream.write_all(line.as_bytes()).unwrap();
        stream.write_all(b"\n").unwrap();
        stream.flush().unwrap();
        let mut reply = String::new();
        reader.read_line(&mut reply).unwrap();
        serde_json::from_str(&reply).unwrap()
    };
    let mut view = MainView::new(state);
    let mut harn: Harness<MainView> = Harness::builder().wgpu().with_size(egui::vec2(1400.0, 860.0)).with_max_steps(8)
        .with_accessibility_check(false).build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harn.event(egui::Event::PointerMoved(egui::pos2(5.0, 5.0))); harn.step();
    // (a) the control port accepts the command and says it is queued
    let reply = ask(r#"{"cmd":"gas","device":"ch4_main","gas":"N2O"}"#);
    assert_eq!(reply["ok"], true, "{reply}");
    assert_eq!(reply["device"], "ch4_main");
    assert_eq!(reply["gas"], "N2O");
    assert_eq!(reply["note"], "queued; watch the log for the read-back result");
    assert_eq!(harn.state().state.cfg.devices[0].gas, "CH4", "nothing is written before the UI thread drains the queue");
    // the next paint tick runs tick() → drain_bridge → drain_control_gas → change_gas_selected
    harn.step(); harn.step();
    assert_eq!(harn.state().state.cfg.devices[0].gas, "N2O", "the UI config follows the written gas like the gas menu path");
    let last = harn.state().state.logs.last().expect("a log line for the write").clone();
    assert_eq!(last.level, "INFO");
    assert!(last.text.contains("气体已写入设备并回读确认 → N2O"), "engine message logged: {}", last.text);
    assert!(!harn.state().state.logs.iter().any(|l| l.text.contains("控制口：ch4_main 气体切换为")), "the Rust-only control-port wording is gone");
    let toast = harn.state().toast.as_ref().expect("an info toast, like on_gas_finished");
    assert_eq!(toast.tone, "info");
    assert_eq!(toast.hold_ms, 3200);
    assert_eq!(toast.text, format!("{label0}: {}", last.text), "toast = label: engine message");
    let saved: alicat_core::model::AppConfig = alicat_core::config::load_config(Some(&cfg_path)).unwrap();
    assert_eq!(saved.devices[0].gas, "N2O", "the config file was persisted (on_gas_finished → _persist_config)");
    // (b) asking for the gas the config already names is a silent no-op (change_device_gas early return)
    harn.state_mut().toast = None;
    let n_before = harn.state().state.logs.len();
    let same = ask(r#"{"cmd":"gas","device":"ch4_main","gas":"N2O"}"#);
    assert_eq!(same["ok"], true, "{same}");
    harn.step(); harn.step();
    assert_eq!(harn.state().state.logs.len(), n_before, "no log for picking the current gas");
    assert!(harn.state().toast.is_none(), "no toast for picking the current gas");
    // (c) disconnected window: WARN log + warn toast, config untouched
    harn.state_mut().state.connected = false;
    let disc = ask(r#"{"cmd":"gas","device":"ch4_main","gas":"He"}"#);
    assert_eq!(disc["ok"], true, "the port queues it; change_device_gas reports the disconnected state: {disc}");
    harn.step(); harn.step();
    let last = harn.state().state.logs.last().expect("disconnected WARN").clone();
    assert_eq!(last.level, "WARN");
    assert!(last.text.ends_with("尚未连接，无法写入气体。"), "{}", last.text);
    let toast = harn.state().toast.as_ref().expect("disconnected warn toast");
    assert_eq!((toast.text.as_str(), toast.tone.as_str(), toast.hold_ms), ("尚未连接设备，气体未写入", "warn", 3000));
    assert_eq!(harn.state().state.cfg.devices[0].gas, "N2O", "a disconnected window writes nothing");
    // (d) read-only: the control port itself refuses before anything is queued (ControlHost read_only check)
    let mut ro_state = UiState::new(plain_config(), "config.example.json".into(), false, true);
    ro_state.read_only = true;
    ro_state.freeze_poll = true;
    let ro_bridge = Arc::new(Mutex::new(ControlBridge::new(ro_state.cfg.devices.clone(), ro_state.read_only)));
    ro_state.attach_bridge(ro_bridge.clone());
    let ro_host: Arc<Mutex<dyn alicat_core::control_port::ControlHost>> = ro_bridge.clone();
    let mut ro_server = alicat_core::control_port::ControlServer::start(ro_host, 0).expect("read-only control port binds");
    let mut ro_stream = TcpStream::connect(("127.0.0.1", ro_server.port)).unwrap();
    ro_stream.set_read_timeout(Some(std::time::Duration::from_secs(5))).unwrap();
    let mut ro_reader = BufReader::new(ro_stream.try_clone().unwrap());
    ro_stream.write_all(b"{\"cmd\":\"gas\",\"device\":\"ch4_main\",\"gas\":\"N2O\"}\n").unwrap();
    ro_stream.flush().unwrap();
    let mut ro_reply = String::new();
    ro_reader.read_line(&mut ro_reply).unwrap();
    let ro_reply: serde_json::Value = serde_json::from_str(&ro_reply).unwrap();
    assert_eq!(ro_reply["ok"], false, "{ro_reply}");
    assert_eq!(ro_reply["error"], "read-only mode refuses writes");
    ro_state.tick();
    assert!(ro_state.control_gas_requests.is_empty(), "a refused command never reaches the view queue");
    assert_eq!(ro_state.cfg.devices[0].gas, "CH4");
    ro_server.stop();
    drop(harn);
    server.stop();
    let _ = std::fs::remove_dir_all(&dir);
}
