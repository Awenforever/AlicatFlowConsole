//! Bundled fonts (Inter + Invictus Sans SC subsets) and the Alicat mark texture.

use egui::{ColorImage, Context, FontData, FontDefinitions, FontFamily, TextureHandle, TextureOptions};
use std::sync::Arc;

pub const INTER_REGULAR: &[u8] = include_bytes!("../../../../../assets/fonts-subset/Inter-Regular.ttf");
pub const INTER_MEDIUM: &[u8] = include_bytes!("../../../../../assets/fonts-subset/Inter-Medium.ttf");
pub const INTER_SEMIBOLD: &[u8] = include_bytes!("../../../../../assets/fonts-subset/Inter-SemiBold.ttf");
pub const SC_REGULAR: &[u8] = include_bytes!("../../../../../assets/fonts-subset/InvictusSansSC-Regular.ttf");
pub const SC_MEDIUM: &[u8] = include_bytes!("../../../../../assets/fonts-subset/InvictusSansSC-Medium.ttf");
pub const SC_SEMIBOLD: &[u8] = include_bytes!("../../../../../assets/fonts-subset/InvictusSansSC-Semibold.ttf");
pub const MARK_PNG: &[u8] = include_bytes!("../../../../../assets/alicat_mark.png");

/// Load bundled fonts into the context (idempotent).
pub fn install(ctx: &Context) {
    let mut fonts = FontDefinitions::default();
    let mut add = |name: &str, bytes: &'static [u8]| {
        fonts.font_data.insert(name.to_string(), Arc::new(FontData::from_static(bytes)));
    };
    add("inter-regular", INTER_REGULAR);
    add("inter-medium", INTER_MEDIUM);
    add("inter-semibold", INTER_SEMIBOLD);
    add("sc-regular", SC_REGULAR);
    add("sc-medium", SC_MEDIUM);
    add("sc-semibold", SC_SEMIBOLD);
    let prop = fonts.families.entry(FontFamily::Proportional).or_default();
    prop.insert(0, "inter-regular".into());
    prop.push("sc-regular".into());
    // keep egui's bundled monospace face (Hack) as a named family for tabular timestamps
    // Hack stays first for aligned ASCII; the bundled Chinese subset is the fallback so CJK text in the diagnostics
    // 链路自检 report / 通信原帧 / 配置 panes renders (Qt's monospace font falls back to a CJK face the same way).
    let mut default_mono = fonts.families.get(&FontFamily::Monospace).cloned().unwrap_or_default();
    default_mono.push("sc-regular".into());
    fonts.families.insert(FontFamily::Name("mono".into()), default_mono);
    let mono = fonts.families.entry(FontFamily::Monospace).or_default();
    mono.insert(0, "inter-regular".into());
    mono.push("sc-regular".into());
    fonts.families.insert(FontFamily::Name("semibold".into()), vec![
        "inter-semibold".into(), "sc-semibold".into(), "inter-regular".into(), "sc-regular".into(),
    ]);
    fonts.families.insert(FontFamily::Name("medium".into()), vec![
        "inter-medium".into(), "sc-medium".into(), "inter-regular".into(), "sc-regular".into(),
    ]);
    ctx.set_fonts(fonts);
}

/// Decode the embedded PNG mark into an egui texture.
pub fn load_mark(ctx: &Context) -> Option<TextureHandle> {
    let image = image::load_from_memory(MARK_PNG).ok()?.to_rgba8();
    let size = [image.width() as usize, image.height() as usize];
    let pixels = image.into_raw().chunks_exact(4).map(|p| egui::Color32::from_rgba_premultiplied(p[0], p[1], p[2], p[3])).collect();
    Some(ctx.load_texture("alicat-mark", ColorImage::new(size, pixels), TextureOptions::LINEAR))
}
