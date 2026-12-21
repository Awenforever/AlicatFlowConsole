//! Installer / uninstaller wizard window (egui replica of installer/ui.py + chrome.py).
//! 580x392 frameless rounded card: Welcome -> Progress -> Done (and a confirm page for removing).

use crate::installer::{self, DryRun, InstallPlan, RealEffects, Scope, ScopeKind, SideEffects, UninstallPlan, DISPLAY_NAME};
use egui::{Align2, Color32, CornerRadius, CursorIcon, FontFamily, FontId, Pos2, Rect, Sense, Stroke, TextureHandle, Ui, pos2, vec2};
use std::path::PathBuf;
use std::sync::mpsc::{self, Receiver};

pub const WIN_W: f32 = 580.0;
pub const WIN_H: f32 = 392.0;
pub const UNINSTALL_H: f32 = 320.0;

const INK: Color32 = Color32::from_rgb(0x10, 0x18, 0x28);
const TEXT: Color32 = Color32::from_rgb(0x34, 0x40, 0x54);
const BODY_TXT: Color32 = Color32::from_rgb(0x47, 0x54, 0x67);
const SECTION: Color32 = Color32::from_rgb(0x66, 0x70, 0x85);
const SUBTLE: Color32 = Color32::from_rgb(0x98, 0xA2, 0xB3);
const ACCENT: Color32 = Color32::from_rgb(0x31, 0x6C, 0xF4);
const ACCENT_HOVER: Color32 = Color32::from_rgb(0x24, 0x5F, 0xD8);
const ACCENT_DISABLED: Color32 = Color32::from_rgb(0xC7, 0xD7, 0xFB);
const CARD_BG: Color32 = Color32::from_rgb(0xF8, 0xFA, 0xFC);
const CARD_LINE: Color32 = Color32::from_rgb(0xEE, 0xF2, 0xF6);
const RED_DOT: Color32 = Color32::from_rgb(0xFF, 0x5F, 0x57);

const INTER_REGULAR: &[u8] = include_bytes!("../../../../assets/fonts-subset/Inter-Regular.ttf");
const INTER_MEDIUM: &[u8] = include_bytes!("../../../../assets/fonts-subset/Inter-Medium.ttf");
const INTER_SEMIBOLD: &[u8] = include_bytes!("../../../../assets/fonts-subset/Inter-SemiBold.ttf");
const SC_REGULAR: &[u8] = include_bytes!("../../../../assets/fonts-subset/InvictusSansSC-Regular.ttf");
const SC_MEDIUM: &[u8] = include_bytes!("../../../../assets/fonts-subset/InvictusSansSC-Medium.ttf");
const SC_SEMIBOLD: &[u8] = include_bytes!("../../../../assets/fonts-subset/InvictusSansSC-Semibold.ttf");
const MARK_PNG: &[u8] = include_bytes!("../../../../assets/alicat_mark.png");

fn install_fonts(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::default();
    for (name, bytes) in [("inter-regular", INTER_REGULAR), ("inter-medium", INTER_MEDIUM), ("inter-semibold", INTER_SEMIBOLD),
        ("sc-regular", SC_REGULAR), ("sc-medium", SC_MEDIUM), ("sc-semibold", SC_SEMIBOLD)] {
        fonts.font_data.insert(name.to_string(), std::sync::Arc::new(egui::FontData::from_static(bytes)));
    }
    let prop = fonts.families.entry(FontFamily::Proportional).or_default();
    prop.insert(0, "inter-regular".into());
    prop.push("sc-regular".into());
    fonts.families.insert(FontFamily::Name("semibold".into()), vec!["inter-semibold".into(), "sc-semibold".into(), "inter-regular".into(), "sc-regular".into()]);
    fonts.families.insert(FontFamily::Name("medium".into()), vec!["inter-medium".into(), "sc-medium".into(), "inter-regular".into(), "sc-regular".into()]);
    ctx.set_fonts(fonts);
}

fn semi(size: f32) -> FontId { FontId::new(size, FontFamily::Name("semibold".into())) }
fn medium(size: f32) -> FontId { FontId::new(size, FontFamily::Name("medium".into())) }
fn regular(size: f32) -> FontId { FontId::new(size, FontFamily::Proportional) }

fn text_w(ui: &Ui, s: &str, font: &FontId) -> f32 { ui.painter().layout_no_wrap(s.to_string(), font.clone(), Color32::BLACK).size().x }

fn elide(ui: &Ui, s: &str, font: &FontId, max_w: f32) -> String {
    if text_w(ui, s, font) <= max_w { return s.to_string(); }
    let chars: Vec<char> = s.chars().collect();
    let (mut lo, mut hi) = (0usize, chars.len());
    while lo < hi {
        let mid = (lo + hi + 1) / 2;
        let cand: String = chars[..mid].iter().collect::<String>() + "…";
        if text_w(ui, &cand, font) <= max_w { lo = mid; } else { hi = mid - 1; }
    }
    chars[..lo].iter().collect::<String>() + "…"
}

fn rounded(p: &egui::Painter, rect: Rect, radius: u8, fill: Color32, stroke: Option<Color32>) {
    p.rect_filled(rect, CornerRadius::same(radius), fill);
    if let Some(c) = stroke { p.rect_stroke(rect, CornerRadius::same(radius), Stroke::new(1.0, c), egui::StrokeKind::Inside); }
}

fn star(center: Pos2, outer: f32, inner: f32) -> Vec<Pos2> {
    (0..8).map(|i| {
        let a = (-90.0 + i as f32 * 45.0).to_radians();
        let r = if i % 2 == 0 { outer } else { inner };
        pos2(center.x + r * a.cos(), center.y + r * a.sin())
    }).collect()
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Step { Welcome, Progress, Done, Failed }

#[derive(Clone, Debug)]
pub enum Mode {
    Install,
    Uninstall { install_dir: PathBuf },
}

enum WorkerMsg { Progress(u32, String), Done(Result<serde_json::Value, String>) }

/// The wizard state machine (independent of eframe so tests can pump it).
pub struct Wizard {
    pub mode: Mode,
    pub step: Step,
    pub scope: Scope,
    pub target: String,
    pub shortcut: bool,
    pub launch: bool,
    pub remove_data: bool,
    pub progress: u32,
    pub progress_text: String,
    pub result: Option<serde_json::Value>,
    pub notes: Vec<String>,
    pub error: Option<String>,
    pub version: String,
    pub dry_run: bool,
    pub payload: Option<PathBuf>,
    pub editing_target: bool,
    rx: Option<Receiver<WorkerMsg>>,
    started: bool,
    /// Set when a real (non dry-run) install finished with the 立即启动 box ticked: the app to
    /// start when 完成 closes the wizard (Python InstallerWindow._finish).
    pub pending_launch: Option<PathBuf>,
    /// Outcome of the last launch attempt (None = not attempted).
    pub launch_result: Option<Result<u32, String>>,
    mark: Option<TextureHandle>,
    booted: bool,
}

impl Wizard {
    pub fn new(mode: Mode, version: &str, dry_run: bool) -> Self {
        let install_dir = match &mode { Mode::Uninstall { install_dir } => Some(install_dir.clone()), _ => None };
        let kind = install_dir.as_ref().map(|d| installer::installed_scope(d)).unwrap_or(ScopeKind::Machine);
        let scope = Scope::detect(kind);
        let target = install_dir.unwrap_or_else(|| scope.default_dir());
        Self {
            mode, step: Step::Welcome, scope, target: target.to_string_lossy().to_string(), shortcut: true, launch: true,
            remove_data: false, progress: 0, progress_text: "准备中…".into(), result: None, notes: Vec::new(), error: None,
            version: version.to_string(), dry_run, payload: None, editing_target: false, rx: None, started: false, pending_launch: None, launch_result: None, mark: None, booted: false,
        }
    }

    /// Custom scope/target for tests (avoids touching the real profile).
    pub fn with_scope(mut self, scope: Scope, target: PathBuf, payload: Option<PathBuf>) -> Self {
        self.target = target.to_string_lossy().to_string();
        self.scope = scope;
        self.payload = payload;
        self
    }

    pub fn is_uninstall(&self) -> bool { matches!(self.mode, Mode::Uninstall { .. }) }

    /// Primary button on the first page: start installing or uninstalling.
    pub fn advance(&mut self) {
        if self.step == Step::Welcome {
            if self.is_uninstall() { self.start_uninstall(); } else { self.start_install(); }
        }
    }

    fn start_install(&mut self) {
        if self.started { return; }
        self.started = true;
        self.step = Step::Progress;
        self.progress = 0;
        self.progress_text = "准备中…".into();
        let scope = self.scope.clone();
        let mut plan = InstallPlan::new(scope).with_target(Some(PathBuf::from(&self.target)));
        plan.desktop_shortcut = self.shortcut; plan.start_menu_shortcut = self.shortcut; plan.trust_certificate = false;
        plan.launch_after = self.launch;
        let payload = self.payload.clone();
        let dry = self.dry_run;
        let (tx, rx) = mpsc::channel::<WorkerMsg>();
        self.rx = Some(rx);
        std::thread::spawn(move || {
            let zip = match payload.or_else(|| {
                std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.to_path_buf())).and_then(|d| installer::payload_zip(&d).ok())
            }) {
                Some(z) => z,
                None => { let _ = tx.send(WorkerMsg::Done(Err("payload.zip is missing from the installer".into()))); return; }
            };
            let mut dry_effects = DryRun::default();
            let mut real_effects = RealEffects;
            let effects: &mut dyn SideEffects = if dry { &mut dry_effects } else { &mut real_effects };
            let progress_tx = tx.clone();
            let result = installer::install(&plan, &zip, effects, &mut |v, t| { let _ = progress_tx.send(WorkerMsg::Progress(v, t.to_string())); });
            let _ = tx.send(WorkerMsg::Done(result));
        });
    }

    fn start_uninstall(&mut self) {
        if self.started { return; }
        self.started = true;
        self.step = Step::Progress;
        self.progress = 0;
        self.progress_text = "正在卸载…".into();
        let Mode::Uninstall { install_dir } = self.mode.clone() else { return; };
        let scope = self.scope.clone();
        let mut plan = UninstallPlan::new(install_dir, scope);
        plan.remove_data = self.remove_data; plan.trust_certificate = false;
        let dry = self.dry_run;
        let (tx, rx) = mpsc::channel::<WorkerMsg>();
        self.rx = Some(rx);
        std::thread::spawn(move || {
            let mut dry_effects = DryRun::default();
            let mut real_effects = RealEffects;
            let effects: &mut dyn SideEffects = if dry { &mut dry_effects } else { &mut real_effects };
            let progress_tx = tx.clone();
            let result = installer::uninstall(&mut plan, effects, &mut |v, t| { let _ = progress_tx.send(WorkerMsg::Progress(v, t.to_string())); });
            let notes = plan.notes.clone();
            let mut value = result;
            value["notes"] = serde_json::json!(notes);
            let _ = tx.send(WorkerMsg::Done(Ok(value)));
        });
    }

    /// Called when a worker reports success (pump, Done arm): remember the directory to launch when
    /// 完成 is pressed, if this is a real install with 立即启动 ticked whose target exists.
    /// Python _finish: launch only when the checkbox is ticked, the install succeeded and the
    /// target directory exists; dry runs never start a process.
    pub fn note_finished(&mut self, result: &serde_json::Value) {
        if self.install_done(result) {
            if let Some(target) = result.get("target").and_then(|v| v.as_str()) {
                let dir = PathBuf::from(target);
                if dir.exists() && self.launch { self.pending_launch = Some(dir); }
            }
        }
    }

    /// True for a finished install in a real (non dry-run) run. Uninstall completions and dry runs
    /// never trigger a launch.
    pub fn install_done(&self, result: &serde_json::Value) -> bool {
        !self.dry_run && !self.is_uninstall() && self.step == Step::Done && result.get("target").and_then(|v| v.as_str()).is_some()
    }

    /// 完成 clicked on the Done page: start the installed app when pending (Python _finish does this
    /// after closing the window). Returns the spawned child id, an error text, or None when nothing
    /// was requested. The launch attempt is taken once, so repeated calls do not spawn twice.
    pub fn take_launch(&mut self) -> Option<std::io::Result<u32>> {
        let dir = self.pending_launch.take()?;
        let exe = dir.join(installer::EXE_NAME);
        let outcome = installer::launch_installed(&exe, &dir);
        match outcome {
            Ok(child) => { self.launch_result = Some(Ok(child.id())); Some(Ok(child.id())) }
            Err(e) => { self.launch_result = Some(Err(e.to_string())); Some(Err(e)) }
        }
    }

    /// Drain worker messages (call every frame; tests call it in a loop).
    pub fn pump(&mut self) {
        let mut messages: Vec<WorkerMsg> = Vec::new();
        if let Some(rx) = &self.rx {
            while let Ok(msg) = rx.try_recv() { messages.push(msg); }
        }
        for msg in messages {
            match msg {
                WorkerMsg::Progress(value, text) => { self.progress = value; self.progress_text = text; }
                WorkerMsg::Done(Ok(result)) => {
                    self.progress = 100;
                    self.step = Step::Done;
                    self.notes = result.get("notes").and_then(|n| n.as_array()).map(|a| a.iter().filter_map(|v| v.as_str().map(|s| s.to_string())).collect()).unwrap_or_default();
                    self.note_finished(&result);
                    self.result = Some(result);
                    self.rx = None;
                }
                WorkerMsg::Done(Err(message)) => { self.step = Step::Failed; self.error = Some(message); self.progress = 0; self.rx = None; }
            }
        }
    }

    pub fn is_busy(&self) -> bool { matches!(self.step, Step::Progress) && self.rx.is_some() }

    fn paint(&mut self, ui: &mut Ui) {
        let ctx = ui.ctx().clone();
        if !self.booted {
            install_fonts(&ctx);
            self.mark = image::load_from_memory(MARK_PNG).ok().map(|img| {
                let rgba = img.to_rgba8();
                let size = [rgba.width() as usize, rgba.height() as usize];
                let pixels = rgba.into_raw().chunks_exact(4).map(|p| Color32::from_rgba_premultiplied(p[0], p[1], p[2], p[3])).collect();
                ctx.load_texture("setup-mark", egui::ColorImage::new(size, pixels), egui::TextureOptions::LINEAR)
            });
            self.booted = true;
        }
        self.pump();
        if self.is_busy() { ctx.request_repaint_after(std::time::Duration::from_millis(50)); }
        let rect = ui.max_rect();
        let p = ui.painter_at(rect);
        p.rect_filled(rect, CornerRadius::ZERO, Color32::from_rgb(0xEC, 0xF0, 0xF6));
        let card = rect.shrink(14.0);
        rounded(&p, card, 13, Color32::WHITE, None);
        // header: one red dot + draggable area
        let dot = Rect::from_center_size(pos2(card.left() + 23.5, card.top() + 20.0), vec2(18.0, 18.0));
        p.circle_filled(dot.center(), 5.5, RED_DOT);
        let dot_resp = ui.interact(dot, ui.id().with("wiz_close"), Sense::click());
        if dot_resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let head = Rect::from_min_max(pos2(card.left(), card.top()), pos2(card.right(), card.top() + 40.0));
        let drag = ui.interact(head, ui.id().with("wiz_drag"), Sense::click_and_drag());
        if drag.drag_started() { ctx.send_viewport_cmd(egui::ViewportCommand::StartDrag); }
        let mut close = dot_resp.clicked();
        let mut finish_clicked = false;
        let body = Rect::from_min_max(pos2(card.left() + 32.0, card.top() + 40.0), pos2(card.right() - 32.0, card.bottom() - 24.0));
        match self.step {
            Step::Welcome => close |= self.paint_welcome(ui, &p, body),
            Step::Progress | Step::Failed => close |= self.paint_progress(ui, &p, body),
            Step::Done => { let (c, finished) = self.paint_done(ui, &p, body); close |= c; finish_clicked = finished; }
        }
        if close {
            // Only the 完成 button triggers the launch (Python InstallerWindow._finish is connected to
            // that button; closing the window with the red dot or Alt+F4 does not start the app).
            if self.step == Step::Done && finish_clicked { let _ = self.take_launch(); }
            ctx.send_viewport_cmd(egui::ViewportCommand::Close);
        }
    }

    fn checkbox(&self, ui: &Ui, p: &egui::Painter, x: f32, cy: f32, label: &str, checked: bool, id: egui::Id) -> bool {
        let box_r = Rect::from_center_size(pos2(x + 8.0, cy), vec2(16.0, 16.0));
        rounded(p, box_r, 4, if checked { ACCENT } else { Color32::WHITE }, Some(if checked { ACCENT } else { Color32::from_rgb(0xC7, 0xCE, 0xD9) }));
        if checked {
            let pts = vec![pos2(box_r.left() + 3.5, cy), pos2(box_r.left() + 6.8, cy + 3.4), pos2(box_r.right() - 3.4, cy - 3.6)];
            p.add(egui::Shape::line(pts, Stroke::new(1.8, Color32::WHITE)));
        }
        p.text(pos2(x + 26.0, cy), Align2::LEFT_CENTER, label, regular(13.0), TEXT);
        let row = Rect::from_min_size(pos2(x - 2.0, cy - 12.0), vec2(26.0 + text_w(ui, label, &regular(13.0)) + 4.0, 24.0));
        let resp = ui.interact(row, id, Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        resp.clicked()
    }

    /// Welcome page (install) or confirm page (uninstall). Returns true to close.
    fn paint_welcome(&mut self, ui: &mut Ui, p: &egui::Painter, body: Rect) -> bool {
        let mut close = false;
        let mut primary_clicked = false;
        let mut cancel_clicked = false;
        let uninstall = self.is_uninstall();
        if !uninstall {
            // hero: mark + name + version
            let mut y = body.top() + 2.0;
            if let Some(mark) = &self.mark {
                let r = Rect::from_center_size(pos2(body.center().x, y + 38.0), vec2(72.0, 40.0));
                p.image(mark.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE);
                y += 76.0 + 10.0;
            }
            let name = DISPLAY_NAME; let ver = format!("v{}", self.version);
            let nf = semi(22.0); let vf = regular(12.0);
            let nw = text_w(ui, name, &nf); let vw = text_w(ui, &ver, &vf);
            let total = nw + 6.0 + vw;
            let sx = body.center().x - total / 2.0;
            p.text(pos2(sx, y + 14.0), Align2::LEFT_CENTER, name, nf, INK);
            p.text(pos2(sx + nw + 6.0, y + 20.0), Align2::LEFT_CENTER, &ver, vf, SUBTLE);
            y += 28.0 + 20.0;
            // install location card
            let c = Rect::from_min_size(pos2(body.left(), y), vec2(body.width(), if self.editing_target { 132.0 } else { 98.0 }));
            rounded(p, c, 10, CARD_BG, Some(CARD_LINE));
            let row_y = c.top() + 24.0;
            p.text(pos2(c.left() + 16.0, row_y), Align2::LEFT_CENTER, "安装位置", regular(13.0), SECTION);
            let change_w = 34.0;
            let change = Rect::from_min_size(pos2(c.right() - 16.0 - change_w, row_y - 14.0), vec2(change_w, 28.0));
            let cr = ui.interact(change, ui.id().with("wiz_change"), Sense::click());
            if cr.hovered() { rounded(p, change, 6, Color32::from_rgb(0xF2, 0xF4, 0xF7), None); ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            p.text(change.center(), Align2::CENTER_CENTER, "更改", medium(13.0), ACCENT);
            if cr.clicked() { self.editing_target = !self.editing_target; }
            let path_right = change.left() - 8.0;
            let path_left = c.left() + 16.0 + 60.0;
            if self.editing_target {
                let mut value = self.target.clone();
                let edit_rect = Rect::from_min_max(pos2(path_left, row_y - 13.0), pos2(path_right, row_y + 13.0));
                rounded(p, edit_rect, 6, Color32::WHITE, Some(Color32::from_rgb(0xC7, 0xCE, 0xD9)));
                let r = ui.put(edit_rect.shrink2(vec2(6.0, 2.0)), egui::TextEdit::singleline(&mut value).frame(egui::Frame::new().fill(Color32::TRANSPARENT)).font(regular(13.0)).text_color(TEXT).margin(egui::Margin::symmetric(0, 3)));
                self.target = value;
                if r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter)) { self.editing_target = false; }
            } else {
                let t = elide(ui, &self.target, &regular(13.0), (path_right - path_left).max(20.0));
                p.text(pos2(path_right, row_y), Align2::RIGHT_CENTER, t, regular(13.0), TEXT);
            }
            let rule_y = c.top() + (if self.editing_target { 74.0 } else { 48.0 });
            p.line_segment([pos2(c.left() + 16.0, rule_y), pos2(c.right() - 16.0, rule_y)], Stroke::new(1.0, CARD_LINE));
            if self.checkbox(ui, p, c.left() + 16.0, rule_y + 24.0, "创建桌面与开始菜单快捷方式", self.shortcut, ui.id().with("wiz_shortcut")) { self.shortcut = !self.shortcut; }
        } else {
            let mut y = body.top() + 22.0;
            p.text(pos2(body.left(), y), Align2::LEFT_CENTER, "卸载 Alicat Manifold Vision", semi(22.0), INK);
            y += 30.0;
            for line in ["确定要卸载 Alicat Manifold Vision 吗？", "程序文件、快捷方式、发行者证书和「应用和功能」条目都会被移除。", "配置与日志默认保留。"] {
                p.text(pos2(body.left(), y), Align2::LEFT_CENTER, line, regular(13.0), BODY_TXT);
                y += 22.0;
            }
            y += 6.0;
            let c = Rect::from_min_size(pos2(body.left(), y), vec2(body.width(), 74.0));
            rounded(p, c, 10, CARD_BG, Some(CARD_LINE));
            p.text(pos2(c.left() + 16.0, c.top() + 20.0), Align2::LEFT_CENTER, "安装位置", regular(13.0), SECTION);
            let t = elide(ui, &self.target, &regular(13.0), c.width() - 110.0);
            p.text(pos2(c.right() - 16.0, c.top() + 20.0), Align2::RIGHT_CENTER, t, regular(13.0), TEXT);
            p.line_segment([pos2(c.left() + 16.0, c.top() + 38.0), pos2(c.right() - 16.0, c.top() + 38.0)], Stroke::new(1.0, CARD_LINE));
            if self.checkbox(ui, p, c.left() + 16.0, c.top() + 56.0, "同时删除配置与日志（数据目录）", self.remove_data, ui.id().with("wiz_remove_data")) { self.remove_data = !self.remove_data; }
        }
        // footer
        let footer_y = body.bottom() - 17.0;
        let primary_label = if uninstall { "卸载" } else { "安装" };
        let pf = semi(13.0);
        let bw = text_w(ui, primary_label, &pf) + 52.0;
        let primary = Rect::from_min_size(pos2(body.right() - bw, footer_y - 17.0), vec2(bw, 34.0));
        let pr = ui.interact(primary, ui.id().with("wiz_primary"), Sense::click());
        if pr.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        rounded(p, primary, 8, if pr.hovered() { ACCENT_HOVER } else { ACCENT }, None);
        p.text(primary.center(), Align2::CENTER_CENTER, primary_label, pf, Color32::WHITE);
        if pr.clicked() { primary_clicked = true; }
        let cf = regular(13.0);
        let cw = text_w(ui, "取消", &cf) + 28.0;
        let cancel = Rect::from_min_size(pos2(primary.left() - 8.0 - cw, footer_y - 16.0), vec2(cw, 32.0));
        let cr = ui.interact(cancel, ui.id().with("wiz_cancel"), Sense::click());
        if cr.hovered() { rounded(p, cancel, 7, Color32::from_rgb(0xF2, 0xF4, 0xF7), None); ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        p.text(cancel.center(), Align2::CENTER_CENTER, "取消", cf, SECTION);
        if cr.clicked() { cancel_clicked = true; }
        if primary_clicked { if uninstall { self.start_uninstall(); } else { self.start_install(); } }
        close || cancel_clicked
    }

    /// Progress or Failed page. Returns true to close.
    fn paint_progress(&mut self, ui: &mut Ui, p: &egui::Painter, body: Rect) -> bool {
        let uninstall = self.is_uninstall();
        let failed = self.step == Step::Failed;
        let title = if failed { if uninstall { "卸载未完成" } else { "安装未完成" } } else if uninstall { "正在卸载" } else { "正在安装" };
        let mid_x = body.center().x;
        let mut y = body.top() + 58.0;
        p.text(pos2(mid_x, y), Align2::CENTER_CENTER, title, semi(22.0), INK);
        y += 30.0;
        let detail = if failed { self.error.clone().unwrap_or_default() } else { self.progress_text.clone() };
        let detail = elide(ui, &detail, &regular(12.0), body.width() - 20.0);
        p.text(pos2(mid_x, y), Align2::CENTER_CENTER, detail, regular(12.0), SUBTLE);
        y += 30.0;
        let bar = Rect::from_center_size(pos2(mid_x, y), vec2(300.0, 6.0));
        rounded(p, bar, 3, CARD_LINE, None);
        let pct = if failed { 0 } else { self.progress.min(100) };
        if pct > 0 { rounded(p, Rect::from_min_size(bar.min, vec2(300.0 * pct as f32 / 100.0, 6.0)), 3, ACCENT, None); }
        if failed {
            let label = "关闭";
            let f = regular(13.0);
            let cw = text_w(ui, label, &f) + 28.0;
            let r = Rect::from_min_size(pos2(body.right() - cw, body.bottom() - 33.0), vec2(cw, 32.0));
            let resp = ui.interact(r, ui.id().with("wiz_fail_close"), Sense::click());
            if resp.hovered() { rounded(p, r, 7, Color32::from_rgb(0xF2, 0xF4, 0xF7), None); }
            p.text(r.center(), Align2::CENTER_CENTER, label, f, SECTION);
            return resp.clicked();
        }
        false
    }

    /// Done page. Returns (close the window, 完成 was clicked).
    fn paint_done(&mut self, ui: &mut Ui, p: &egui::Painter, body: Rect) -> (bool, bool) {
        let uninstall = self.is_uninstall();
        let mid_x = body.center().x;
        let mut y = body.top() + 18.0;
        // blue sparkle badge (vertical gradient #5B8CFF -> #316CF4, 8-point star)
        let badge = Rect::from_center_size(pos2(mid_x, y + 32.0), vec2(64.0, 64.0));
        rounded(p, badge, 18, Color32::from_rgb(0x3F, 0x7B, 0xFB), None);
        p.add(egui::Shape::convex_polygon(star(pos2(badge.left() + 64.0 * 0.47, badge.top() + 64.0 * 0.54), 64.0 * 0.27, 64.0 * 0.095), Color32::WHITE, Stroke::NONE));
        p.add(egui::Shape::convex_polygon(star(pos2(badge.left() + 64.0 * 0.76, badge.top() + 64.0 * 0.24), 64.0 * 0.095, 64.0 * 0.036), Color32::from_white_alpha(230), Stroke::NONE));
        y += 64.0 + 16.0;
        let title = if uninstall { "已卸载 Alicat Manifold Vision" } else { "一切就绪" };
        p.text(pos2(mid_x, y + 12.0), Align2::CENTER_CENTER, title, semi(22.0), INK);
        y += 32.0;
        let mut lines: Vec<String> = Vec::new();
        if uninstall {
            lines.extend(self.notes.iter().cloned());
            if let Some(result) = &self.result {
                if let Some(problems) = result.get("problems").and_then(|v| v.as_array()) {
                    if !problems.is_empty() { lines.push("需要注意：".into()); lines.extend(problems.iter().filter_map(|v| v.as_str().map(|s| s.to_string()))); }
                }
            }
        } else if let Some(result) = &self.result {
            if let Some(warnings) = result.get("warnings").and_then(|v| v.as_array()) {
                lines.extend(warnings.iter().filter_map(|v| v.as_str().map(|s| s.to_string())));
            }
        }
        for line in lines.iter().take(3) {
            let t = elide(ui, line, &regular(12.0), body.width() - 40.0);
            p.text(pos2(mid_x, y), Align2::CENTER_CENTER, t, regular(12.0), SUBTLE);
            y += 18.0;
        }
        if !uninstall {
            y += 6.0;
            let label = "立即启动 Alicat Manifold Vision";
            let lw = text_w(ui, label, &regular(13.0)) + 26.0;
            if self.checkbox(ui, p, mid_x - lw / 2.0, y + 8.0, label, self.launch, ui.id().with("wiz_launch")) { self.launch = !self.launch; }
        }
        // footer: 完成
        let label = "完成";
        let f = semi(13.0);
        let bw = text_w(ui, label, &f) + 52.0;
        let r = Rect::from_min_size(pos2(body.right() - bw, body.bottom() - 33.0), vec2(bw, 34.0));
        let resp = ui.interact(r, ui.id().with("wiz_finish"), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        rounded(p, r, 8, if resp.hovered() { ACCENT_HOVER } else { ACCENT }, None);
        p.text(r.center(), Align2::CENTER_CENTER, label, f, Color32::WHITE);
        let clicked = resp.clicked();
        (clicked, clicked)
    }
}

impl eframe::App for Wizard {
    fn ui(&mut self, ui: &mut Ui, _frame: &mut eframe::Frame) { self.paint(ui); }
    fn clear_color(&self, _visuals: &egui::Visuals) -> [f32; 4] { [0.0, 0.0, 0.0, 0.0] }
}

/// Run the wizard window natively.
pub fn launch(mode: Mode, version: &str, dry_run: bool, payload: Option<PathBuf>) -> i32 {
    let mut wizard = Wizard::new(mode, version, dry_run);
    if payload.is_some() { let t = PathBuf::from(&wizard.target); wizard = wizard.with_payload(payload, t); }
    let height = if wizard.is_uninstall() { UNINSTALL_H } else { WIN_H };
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default().with_title(if wizard.is_uninstall() { "卸载 Alicat Manifold Vision" } else { "安装 Alicat Manifold Vision" })
            .with_inner_size([WIN_W, height]).with_resizable(false).with_decorations(false).with_transparent(true),
        ..Default::default()
    };
    match eframe::run_native("Alicat Manifold Vision Setup", options, Box::new(move |_cc| Ok(Box::new(wizard)))) {
        Ok(()) => 0,
        Err(e) => { eprintln!("向导启动失败：{e}"); 1 }
    }
}

impl Wizard {
    fn with_payload(mut self, payload: Option<PathBuf>, _target: PathBuf) -> Self { self.payload = payload; self }
}

/// Render the wizard offscreen (same egui paint code) for snapshots and --ui-smoke.
pub fn render_offscreen(wizard: Wizard, width: f32, height: f32) -> Result<image::RgbaImage, String> {
    let mut harness: egui_kittest::Harness<Wizard> = egui_kittest::Harness::builder()
        .wgpu().with_size(egui::vec2(width, height)).with_max_steps(8).with_accessibility_check(false)
        .build_ui_state(|ui, w: &mut Wizard| w.paint(ui), wizard);
    harness.step(); harness.step();
    harness.render()
}
