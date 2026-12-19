//! Offscreen (wgpu) snapshot tests for the egui view.

use crate::ui::state::UiState;
use crate::ui::MainView;
use alicat_core::config::load_config;
use alicat_core::model::AppConfig;
use egui_kittest::Harness;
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

fn render_sized(view: MainView, name: &str, size: (f32, f32)) -> PathBuf {
    let mut harness: Harness<MainView> = Harness::builder()
        .wgpu()
        .with_size(egui::vec2(size.0, size.1))
        .with_max_steps(8)
        .build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harness.step();
    harness.step();
    let image = harness.render().expect("wgpu render");
    assert_eq!(image.dimensions(), (size.0 as u32, size.1 as u32));
    let path = out_dir().join(name);
    image.save(&path).expect("save png");
    path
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
    let _ = Path::new(&path);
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
fn snapshot_small_window_layout() {
    let cfg = demo_config();
    let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
    state.load_workbook(worktree().join("data/实验工况表.xlsx").to_string_lossy().as_ref());
    state.poll_now();
    let path = render_sized(MainView::new(state), "ui_main_small_1120x720.png", (1120.0, 720.0));
    assert!(std::fs::metadata(&path).unwrap().len() > 15_000);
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