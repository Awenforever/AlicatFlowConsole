pub mod card_ring;
pub mod dialogs;
pub mod flow_gauge;
pub mod fonts;
pub mod help_content;
pub mod import_dialog;
pub mod layout_rules;
pub mod main_view;
pub mod mini_gauge;
pub mod scan_dialog;
pub mod state;
pub mod taskbar_icon;
pub mod theme;
pub mod trend;
pub mod widgets;

pub use dialogs::Dialog;
pub use main_view::{render_offscreen, render_offscreen_at_pointer, MainView};
pub use state::UiState;

#[cfg(test)]
mod snapshot_tests;


// ---------------------------------------------------------------------------------------------- UI scale (app.py 116–155)
/// Python app.resolve_ui_scale's allowed rasteriser-friendly factors (1.33 blurs text/hairlines;
/// auto may pick 1.25 or 1.5 and the edges stay reachable).
pub const UI_SCALE_CHOICES: [f64; 5] = [0.9, 1.0, 1.25, 1.5, 1.6];
pub const UI_DEFAULT_DESKTOP_WIDTH: f64 = 1920.0;

/// app.resolve_ui_scale(cfg): manual → cfg.ui_scale (0 / non-finite behaves like 1.0);
/// anything else → logical desktop width / 1920. The value snaps to the nearest entry of
/// UI_SCALE_CHOICES, ties going to the earlier (smaller) entry like Python's min(key=abs(step-value)).
pub fn resolve_ui_scale(cfg: &alicat_core::model::AppConfig, logical_desktop_width: f64) -> f32 {
    let manual = cfg.ui_scale_mode == "manual";
    let raw = if manual {
        let v = cfg.ui_scale;
        if v.is_finite() && v != 0.0 { v } else { 1.0 }
    } else {
        let width = if logical_desktop_width.is_finite() && logical_desktop_width > 0.0 { logical_desktop_width } else { UI_DEFAULT_DESKTOP_WIDTH };
        width / UI_DEFAULT_DESKTOP_WIDTH
    };
    let mut best = UI_SCALE_CHOICES[0];
    let mut best_dist = (best - raw).abs();
    for &step in &UI_SCALE_CHOICES[1..] {
        let dist = (step - raw).abs();
        if dist < best_dist { best = step; best_dist = dist; }
    }
    best as f32
}

/// The effective startup zoom: an explicit Rust-only --ui-scale flag wins (same validity rule as
/// before: finite and > 0), otherwise the saved ui_scale_mode / ui_scale is resolved like Python's
/// _apply_configured_scale before QApplication. Qt's QT_SCALE_FACTOR is replaced by egui's zoom
/// factor applied once in MainView::ensure_boot.
pub fn effective_ui_scale(cli: Option<f32>, cfg: &alicat_core::model::AppConfig, logical_desktop_width: f64) -> f32 {
    match cli {
        Some(s) if s.is_finite() && s > 0.0 => s,
        _ => resolve_ui_scale(cfg, logical_desktop_width),
    }
}


/// relaunch.restart_application re-runs the same command line: sys.argv[1:] (program name dropped). Rust passes
/// std::env::args_os() minus argv[0], so flags such as --config / --demo / --read-only / --ui-scale / --control-port
/// survive the restart; the working directory is carried over separately by the caller.
pub fn relaunch_args_from<I, S>(argv: I) -> Vec<std::ffi::OsString>
where
    I: IntoIterator<Item = S>,
    S: Into<std::ffi::OsString>,
{
    argv.into_iter().map(Into::into).skip(1).collect()
}
