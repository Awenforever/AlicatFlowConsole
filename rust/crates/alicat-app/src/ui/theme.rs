//! Visual tokens ported from alicat_console/ui/theme.py + theme.qss.

use egui::{Color32, FontFamily, FontId, Stroke, TextStyle, Visuals};

pub const BG: Color32 = Color32::from_rgb(0xF5, 0xF7, 0xFA);
pub const SURFACE: Color32 = Color32::WHITE;
pub const INK: Color32 = Color32::from_rgb(0x18, 0x22, 0x35);
pub const MUTED: Color32 = Color32::from_rgb(0x64, 0x74, 0x8B);
pub const SUBTLE: Color32 = Color32::from_rgb(0x98, 0xA2, 0xB3);
pub const LINE: Color32 = Color32::from_rgb(0xE2, 0xE8, 0xF0);
pub const CARD_LINE: Color32 = Color32::from_rgb(0xE9, 0xEE, 0xF4);
pub const ACCENT: Color32 = Color32::from_rgb(0x31, 0x6C, 0xF4);
pub const ACCENT_SOFT: Color32 = Color32::from_rgb(0xEA, 0xF1, 0xFF);
pub const ACCENT_TEXT: Color32 = Color32::from_rgb(0x1D, 0x4E, 0xD8);
pub const SUCCESS: Color32 = Color32::from_rgb(0x16, 0xA3, 0x4A);
pub const SUCCESS_TEXT: Color32 = Color32::from_rgb(0x06, 0x76, 0x47);
pub const SUCCESS_BG: Color32 = Color32::from_rgb(0xEC, 0xFD, 0xF3);
pub const WARNING: Color32 = Color32::from_rgb(0xB5, 0x47, 0x08);
pub const WARN_BG: Color32 = Color32::from_rgb(0xFE, 0xF3, 0xE2);
pub const ERROR: Color32 = Color32::from_rgb(0xC0, 0x32, 0x2F);
pub const ERROR_BG: Color32 = Color32::from_rgb(0xFE, 0xEC, 0xEC);
pub const INFO_BG: Color32 = Color32::from_rgb(0xEF, 0xF4, 0xFF);
pub const MUTED_BG: Color32 = Color32::from_rgb(0xF2, 0xF4, 0xF7);
pub const MUTED_TEXT: Color32 = Color32::from_rgb(0x47, 0x54, 0x67);
pub const CHIP_BG: Color32 = Color32::from_rgb(0xF1, 0xF5, 0xF9);
pub const SELECTED_BG: Color32 = Color32::from_rgb(0xE8, 0xF0, 0xFF);
pub const TOOLBAR_BG: Color32 = Color32::from_rgb(0xF8, 0xFA, 0xFC);
pub const INPUT_LINE: Color32 = Color32::from_rgb(0xE4, 0xE9, 0xF0);

pub const DEVICE_COLORS: [Color32; 8] = [
    Color32::from_rgb(0x2F, 0x6F, 0xED),
    Color32::from_rgb(0x14, 0x9A, 0x6A),
    Color32::from_rgb(0xE5, 0x8A, 0x2B),
    Color32::from_rgb(0x8B, 0x5C, 0xF6),
    Color32::from_rgb(0x0E, 0x93, 0x84),
    Color32::from_rgb(0x0E, 0xA5, 0xE9),
    Color32::from_rgb(0xCA, 0x8A, 0x04),
    Color32::from_rgb(0x64, 0x74, 0x8B),
];

pub fn device_color(index: usize) -> Color32 { DEVICE_COLORS[index % DEVICE_COLORS.len()] }

pub fn semibold(size: f32) -> FontId { FontId::new(size, FontFamily::Name("semibold".into())) }
pub fn medium(size: f32) -> FontId { FontId::new(size, FontFamily::Name("medium".into())) }
pub fn regular(size: f32) -> FontId { FontId::new(size, FontFamily::Proportional) }
pub fn mono(size: f32) -> FontId { FontId::new(size, FontFamily::Name("mono".into())) }

/// Install the light instrument theme (applied once per Context).
pub fn apply(ctx: &egui::Context) {
    let mut visuals = Visuals::light();
    visuals.panel_fill = BG;
    visuals.window_fill = SURFACE;
    visuals.extreme_bg_color = SURFACE;
    visuals.faint_bg_color = Color32::from_rgb(0xF8, 0xFA, 0xFC);
    visuals.override_text_color = Some(INK);
    visuals.selection.bg_fill = ACCENT_SOFT;
    visuals.selection.stroke = Stroke::new(1.0, ACCENT);
    visuals.widgets.noninteractive.bg_stroke = Stroke::new(1.0, LINE);
    visuals.widgets.inactive.bg_fill = SURFACE;
    visuals.widgets.hovered.bg_fill = Color32::from_rgb(0xF3, 0xF6, 0xFB);
    visuals.widgets.active.bg_fill = ACCENT_SOFT;
    visuals.window_stroke = Stroke::new(1.0, LINE);
    visuals.window_corner_radius = egui::CornerRadius::same(12);
    let theme_kind = egui::Theme::Light;
    ctx.set_visuals_of(theme_kind, visuals);
    let mut style = (*ctx.style_of(theme_kind)).clone();
    style.spacing.item_spacing = egui::vec2(8.0, 6.0);
    style.spacing.button_padding = egui::vec2(10.0, 5.0);
    style.spacing.scroll.bar_width = 6.0;
    style.text_styles.insert(TextStyle::Body, regular(13.0));
    style.text_styles.insert(TextStyle::Button, regular(13.0));
    style.text_styles.insert(TextStyle::Small, regular(11.0));
    style.text_styles.insert(TextStyle::Heading, semibold(15.0));
    style.text_styles.insert(TextStyle::Monospace, regular(12.0));
    ctx.set_style_of(theme_kind, style);
}
