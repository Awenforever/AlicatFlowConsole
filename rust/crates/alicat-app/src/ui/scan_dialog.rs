//! Scan devices dialog (port of dialogs.DeviceScanDialog): read-only discovery of Alicat units
//! on every serial port with a checkable result table; ticking a meter means "connect it".

use crate::ui::state::UiState;
use crate::ui::theme::{self, *};
use crate::ui::widgets::{self, Icon};
use alicat_core::discovery::{scan_ports, scan_ports_inner, DiscoveredDevice, DiscoveryResult};
use alicat_core::model::AppConfig;
use egui::{Align2, Color32, CornerRadius, CursorIcon, Rect, Sense, Stroke, Ui, pos2, vec2};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// Column titles of the result table (dialogs.DeviceScanDialog.HEADERS).
pub const HEADERS: [&str; 14] = ["连接", "串口", "描述", "Unit", "气体", "压力", "温度", "流量", "设定", "精度", "固件", "控制", "型号/序列", "状态"];
/// Fixed column widths in logical pixels; the last column takes the remaining width.
const COL_W: [f32; 13] = [54.0, 64.0, 130.0, 42.0, 56.0, 68.0, 66.0, 70.0, 70.0, 50.0, 64.0, 82.0, 120.0];
const ROW_H: f32 = 28.0;
const HEADER_H: f32 = 30.0;
const FIELD_LINE: Color32 = Color32::from_rgb(0xD5, 0xDC, 0xE6);
const RED_DOT: Color32 = Color32::from_rgb(0xF0, 0x4F, 0x45);

#[derive(Default)]
struct Shared { progress: String, done: Option<DiscoveryResult> }

/// Handle given to the worker closure: report progress text and check for cancellation.
pub struct WorkerHandle { shared: Arc<Mutex<Shared>>, cancel: Arc<AtomicBool> }
impl WorkerHandle {
    pub fn report(&self, message: &str) {
        if let Ok(mut g) = self.shared.lock() { g.progress = message.trim_end_matches(['…', '.']).to_string(); }
    }
    pub fn cancelled(&self) -> bool { self.cancel.load(Ordering::Relaxed) }
}

pub struct ScanState {
    pub running: bool,
    /// Top status line (without the animated trailing dots while running).
    pub progress: String,
    pub result: Option<DiscoveryResult>,
    pub rows: Vec<DiscoveredDevice>,
    pub selected: Vec<bool>,
    pub error: Option<String>,
    pub scroll: f32,
    pub started: bool,
    pub pulse_started: Instant,
    /// Live-session devices (main_window._scan_context): merged into every scan result so
    /// connected meters show as connected and are kept while their ports are skipped.
    pub known_devices: Vec<DiscoveredDevice>,
    pub connected_ports: std::collections::BTreeSet<String>,
    /// main_window.on_scan_finished log line produced by the finished scan (taken once by the main view;
    /// None while running, after a cancel, or once consumed).
    pub pending_log: Option<String>,
    shared: Option<Arc<Mutex<Shared>>>,
    cancel: Option<Arc<AtomicBool>>,
    handle: Option<std::thread::JoinHandle<()>>,
}
impl Default for ScanState {
    fn default() -> Self {
        Self { running: false, progress: "准备扫描…".into(), result: None, rows: Vec::new(), selected: Vec::new(), error: None, scroll: 0.0, started: false, pulse_started: Instant::now(), known_devices: Vec::new(), connected_ports: std::collections::BTreeSet::new(), pending_log: None, shared: None, cancel: None, handle: None }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum ScanOutcome { Close, Apply(Vec<DiscoveredDevice>) }

impl ScanState {
    /// Begin a scan. Demo mode completes synchronously with the built-in simulator devices;
    /// real hardware runs read-only in a worker thread and is drained by poll().
    pub fn start(&mut self, cfg: &AppConfig, demo: bool) {
        self.cancel();
        self.running = true;
        self.started = true;
        self.progress = "正在扫描串口与 Unit A–Z".into();
        self.error = None;
        self.rows.clear(); self.selected.clear(); self.result = None; self.scroll = 0.0;
        self.pulse_started = Instant::now();
        if demo {
            let result = scan_ports(cfg, true);
            self.finish(result);
        } else {
            let cfg = cfg.clone();
            // ports held by the live session are skipped: probing them would fight the running poller
            let skip = self.connected_ports.clone();
            self.spawn_worker(move |h| {
                let mut cb = |m: &str| h.report(m);
                scan_ports_inner(&cfg, false, &mut cb, &|| h.cancelled(), if skip.is_empty() { None } else { Some(&skip) })
            });
        }
    }

    /// Run work in a worker thread; poll() collects progress and the result.
    pub fn spawn_worker<F>(&mut self, work: F) where F: FnOnce(&WorkerHandle) -> DiscoveryResult + Send + 'static {
        let shared = Arc::new(Mutex::new(Shared::default()));
        let cancel = Arc::new(AtomicBool::new(false));
        let s2 = shared.clone(); let c2 = cancel.clone();
        let handle = std::thread::spawn(move || {
            let h = WorkerHandle { shared: s2.clone(), cancel: c2 };
            let result = work(&h);
            if let Ok(mut g) = s2.lock() { g.done = Some(result); }
        });
        self.shared = Some(shared); self.cancel = Some(cancel); self.handle = Some(handle);
    }

    /// Test/worker entry: start from a fresh state and let the worker closure produce the result.
    pub fn start_stub<F>(&mut self, work: F) where F: FnOnce(&WorkerHandle) -> DiscoveryResult + Send + 'static {
        self.cancel();
        self.running = true; self.started = true;
        self.progress = "正在扫描串口与 Unit A–Z".into();
        self.error = None;
        self.rows.clear(); self.selected.clear(); self.result = None; self.scroll = 0.0;
        self.pulse_started = Instant::now();
        self.spawn_worker(work);
    }

    /// Drain progress and the finished result from the worker; returns true when anything changed.
    pub fn poll(&mut self) -> bool {
        if !self.running { return false; }
        let Some(shared) = self.shared.clone() else { return false; };
        let (progress, done) = {
            let mut g = shared.lock().unwrap_or_else(|e| e.into_inner());
            let p = g.progress.clone();
            let d = g.done.take();
            (p, d)
        };
        let mut changed = false;
        if !progress.is_empty() && progress != self.progress { self.progress = progress; changed = true; }
        if let Some(result) = done {
            if let Some(h) = self.handle.take() { let _ = h.join(); }
            self.shared = None; self.cancel = None;
            self.finish(result);
            changed = true;
        }
        changed
    }

    fn finish(&mut self, mut result: DiscoveryResult) {
        self.running = false;
        // devices of the live session ride along: connected rows stay ticked, skipped ones are listed
        if !self.known_devices.is_empty() { alicat_core::scan_apply::merge_known(&mut result, &self.known_devices); }
        let cancelled = result.issues.iter().any(|i| i.contains("取消"));
        let base = if cancelled { "扫描已取消。".to_string() }
            else { format!("扫描完成：{} 个串口，发现 {} 台 Alicat", result.ports.len(), result.devices.len()) };
        let summary = if !cancelled && !result.issues.is_empty() { format!("{base}；{} 个串口无法打开", result.issues.len()) } else { base };
        self.progress = summary;
        // main_window.on_scan_finished (INFO): empty → 扫描完成：未发现设备。; otherwise
        // 扫描完成：发现 N 台设备（<port> <unit_id> · …） with at most 8 entries; a cancelled scan logs nothing.
        self.pending_log = if cancelled { None } else if result.devices.is_empty() { Some("扫描完成：未发现设备。".to_string()) } else {
            let lines: Vec<String> = result.devices.iter().take(8).map(|d| format!("{} {}", d.port, d.unit_id)).collect();
            Some(format!("扫描完成：发现 {} 台设备（{}）", result.devices.len(), lines.join(" · ")))
        };
        self.rows = result.devices.clone();
        self.selected = self.rows.iter().map(|d| d.selected).collect();
        self.result = Some(result);
    }

    /// Ask the worker to stop (it returns its partial result marked 扫描已取消。).
    pub fn cancel(&mut self) {
        if let Some(c) = &self.cancel { c.store(true, Ordering::Relaxed); }
    }

    /// Close: stop a running scan and drop its worker handle (the thread ends on its own).
    pub fn close(&mut self) {
        self.cancel();
        self.handle = None; self.shared = None; self.cancel = None;
        self.running = false;
    }

    /// Take the completion log line of a finished scan (main view pushes it into the log panel once).
    pub fn take_log(&mut self) -> Option<String> { self.pending_log.take() }

    pub fn toggle_row(&mut self, i: usize) {
        if let Some(s) = self.selected.get_mut(i) { *s = !*s; }
    }
    pub fn all_checked(&self) -> bool { !self.selected.is_empty() && self.selected.iter().all(|s| *s) }
    pub fn toggle_all(&mut self) {
        let target = !self.all_checked();
        for s in self.selected.iter_mut() { *s = target; }
    }
    /// The rows with a tick, marked selected=true.
    pub fn selected_devices(&self) -> Vec<DiscoveredDevice> {
        self.rows.iter().zip(self.selected.iter()).filter(|(_, s)| **s).map(|(d, _)| { let mut d = d.clone(); d.selected = true; d }).collect()
    }
}

/// 3 significant digits like Python's f"{value:.3g}", or an em dash for None.
pub fn num3(value: Option<f64>) -> String {
    let Some(x) = value else { return "—".into(); };
    if x == 0.0 { return "0".into(); }
    let exp = x.abs().log10().floor() as i32;
    if exp < -4 || exp >= 3 {
        format!("{:.2}e{}{:02}", x / 10f64.powi(exp), if exp < 0 { '-' } else { '+' }, exp.abs())
    } else {
        let dec = (2 - exp).max(0) as usize;
        let s = format!("{:.*}", dec, x);
        let s = if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.').to_string() } else { s };
        s
    }
}

/// One row's cell texts (columns 1..13 of HEADERS).
pub fn row_cells(d: &DiscoveredDevice) -> Vec<String> {
    let mut state = if d.connected { "已连接".to_string() } else { "未连接".to_string() };
    if !d.status.is_empty() { state.push_str(" · "); state.push_str(&d.status.join(", ")); }
    vec![
        d.port.clone(), d.description.clone(), d.unit_id.clone(), d.gas.clone(),
        num3(d.pressure), num3(d.temperature), num3(d.mass_flow), num3(d.setpoint),
        format!("{} 位", d.decimals), d.firmware.clone(), d.control.clone(), d.manufacturer.clone(), state,
    ]
}

fn scan_button(ui: &Ui, p: &egui::Painter, rect: Rect, label: &str, id: egui::Id) -> bool {
    let resp = ui.interact(rect, id, Sense::click());
    if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let fill = if resp.hovered() { Color32::from_rgb(0xF3, 0xF6, 0xFB) } else { SURFACE };
    widgets::rounded(p, rect, 8, fill, Some(FIELD_LINE));
    widgets::text(p, rect.center(), Align2::CENTER_CENTER, label, theme::regular(12.5), INK);
    resp.clicked()
}

/// Paint the dialog inside rect. Returns an outcome for the caller to apply.
pub fn paint(ui: &mut Ui, rect: Rect, state: &UiState, scan: &mut ScanState) -> Option<ScanOutcome> {
    let p = ui.painter_at(rect);
    p.rect_filled(rect, CornerRadius::same(12), BG);
    p.rect_stroke(rect, CornerRadius::same(12), Stroke::new(1.0, LINE), egui::StrokeKind::Inside);
    // ---- header (red dot closes, like the other Rust dialogs) ----
    let cy = rect.top() + 28.0;
    p.circle_filled(pos2(rect.left() + 22.0, cy), 5.0, RED_DOT);
    let dot = Rect::from_center_size(pos2(rect.left() + 22.0, cy), vec2(18.0, 18.0));
    let dresp = ui.interact(dot, ui.id().with("scan_dlg_dot"), Sense::click());
    if dresp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    widgets::text(&p, pos2(rect.left() + 38.0, cy), Align2::LEFT_CENTER, "扫描设备 — 串口 / Alicat 流量计", theme::semibold(13.5), INK);
    if dresp.clicked() { return Some(ScanOutcome::Close); }

    let left = rect.left() + 24.0;
    let right = rect.right() - 24.0;
    // ---- top row: status line, demo badge, rescan / cancel button ----
    let top_y = rect.top() + 66.0;
    let running = scan.running;
    let dots = if running { let n = ((scan.pulse_started.elapsed().as_millis() / 420) % 3 + 1) as usize; ".".repeat(n) } else { String::new() };
    let status = if let Some(err) = &scan.error { format!("扫描失败：{err}") } else if running { format!("{}{}", scan.progress, dots) } else { scan.progress.clone() };
    let status_color = if scan.error.is_some() { Color32::from_rgb(0xC0, 0x32, 0x2F) } else if running { Color32::from_rgb(0x17, 0x5C, 0xD3) } else { Color32::from_rgb(0x47, 0x54, 0x67) };
    let status_max = (right - 140.0 - (if state.demo { 72.0 } else { 0.0 })) - left;
    let status_text = widgets::elide(ui, &status, &theme::medium(12.5), status_max.max(120.0));
    widgets::text(&p, pos2(left, top_y), Align2::LEFT_CENTER, &status_text, theme::medium(12.5), status_color);
    let btn = Rect::from_min_size(pos2(right - 116.0, top_y - 15.0), vec2(116.0, 30.0));
    if scan_button(ui, &p, btn, if running { "取消扫描" } else { "重新扫描" }, ui.id().with("scan_rescan")) {
        if running { scan.cancel(); } else { scan.start(&state.cfg, state.demo); }
    }
    if state.demo {
        let label = "演示模式";
        let w = widgets::text_width(ui, label, &theme::regular(10.5)) + 16.0;
        let b = Rect::from_min_size(pos2(btn.left() - 10.0 - w, top_y - 11.0), vec2(w, 22.0));
        widgets::rounded(&p, b, 7, Color32::from_rgb(0xEF, 0xF8, 0xFF), None);
        widgets::text(&p, b.center(), Align2::CENTER_CENTER, label, theme::regular(10.5), Color32::from_rgb(0x17, 0x5C, 0xD3));
    }

    // ---- help text: two lines, with "应用连接" highlighted ----
    let help_font = theme::regular(11.5);
    let help_color = Color32::from_rgb(0x47, 0x54, 0x67);
    let hy = top_y + 36.0;
    let h1 = widgets::elide(ui, "扫描所有串口的 Unit A–Z，读取气体、P/T、流量、固件与控制变量。", &help_font, right - left);
    widgets::text(&p, pos2(left, hy), Align2::LEFT_CENTER, &h1, help_font.clone(), help_color);
    let pre = "勾选需要连接的设备，取消勾选需要断开的设备；点击“";
    let mid = "应用连接";
    let post = "”会自动连接已勾选的、断开未勾选的。";
    let mut x = left;
    let pre_t = widgets::elide(ui, pre, &help_font, (right - left).max(60.0));
    widgets::text(&p, pos2(x, hy + 18.0), Align2::LEFT_CENTER, &pre_t, help_font.clone(), help_color);
    x += widgets::text_width(ui, &pre_t, &help_font);
    let mid_font = theme::semibold(11.5);
    widgets::text(&p, pos2(x, hy + 18.0), Align2::LEFT_CENTER, mid, mid_font.clone(), ACCENT_TEXT);
    x += widgets::text_width(ui, mid, &mid_font);
    widgets::text(&p, pos2(x, hy + 18.0), Align2::LEFT_CENTER, post, help_font.clone(), help_color);

    // ---- indeterminate progress bar while scanning ----
    let mut table_top = hy + 44.0;
    if running {
        let bar = Rect::from_min_size(pos2(left, table_top - 4.0), vec2(right - left, 6.0));
        widgets::rounded(&p, bar, 3, Color32::from_rgb(0xEA, 0xEC, 0xF0), None);
        let seg_w = (bar.width() * 0.28).max(40.0);
        let phase = (scan.pulse_started.elapsed().as_secs_f32() / 1.1).fract();
        let pos = phase * 2.0; let travel = if pos <= 1.0 { pos } else { 2.0 - pos };
        let sx = bar.left() + (bar.width() - seg_w) * travel;
        widgets::rounded(&p, Rect::from_min_size(pos2(sx, bar.top()), vec2(seg_w, 6.0)), 3, Color32::from_rgb(0x17, 0x5C, 0xD3), None);
        table_top += 14.0;
        ui.ctx().request_repaint_after(Duration::from_millis(80));
    }
    let footer_y = rect.bottom() - 44.0;
    let table = Rect::from_min_max(pos2(left, table_top), pos2(right, footer_y - 14.0));
    let tp = ui.painter_at(table);
    // column x positions
    let widths: Vec<f32> = {
        let mut w: Vec<f32> = COL_W.to_vec();
        let used: f32 = w.iter().sum();
        w.push((table.width() - used).max(60.0));
        w
    };
    let col_x = |i: usize| -> f32 { table.left() + widths[..i].iter().sum::<f32>() };
    tp.rect_filled(Rect::from_min_size(table.min, vec2(table.width(), HEADER_H)), CornerRadius::same(6), Color32::from_rgb(0xF8, 0xFA, 0xFC));
    let hf = theme::medium(11.0);
    for (i, title) in HEADERS.iter().enumerate() {
        let cx = col_x(i) + widths[i] / 2.0;
        if i == 0 {
            // header checkbox: toggles every row (checked / partial / empty)
            let box_r = Rect::from_center_size(pos2(cx, table.top() + HEADER_H / 2.0), vec2(16.0, 16.0));
            let hit = Rect::from_min_size(pos2(col_x(0), table.top()), vec2(widths[0], HEADER_H));
            let resp = ui.interact(hit, ui.id().with("scan_check_all"), Sense::click());
            if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            draw_checkbox(&tp, box_r, if scan.all_checked() { CheckState::On } else if scan.selected.iter().any(|s| *s) { CheckState::Partial } else { CheckState::Off });
            if resp.clicked() && !scan.rows.is_empty() { scan.toggle_all(); }
            continue;
        }
        widgets::text(&tp, pos2(cx, table.top() + HEADER_H / 2.0), Align2::CENTER_CENTER, title, hf.clone(), MUTED_TEXT);
    }
    tp.line_segment([pos2(table.left(), table.top() + HEADER_H), pos2(table.right(), table.top() + HEADER_H)], Stroke::new(1.0, LINE));
    // rows (scrollable)
    let body = Rect::from_min_max(pos2(table.left(), table.top() + HEADER_H + 1.0), table.max);
    let bp = tp.with_clip_rect(body);
    let total_h = scan.rows.len() as f32 * ROW_H;
    let max_scroll = (total_h - body.height()).max(0.0);
    scan.scroll = scan.scroll.clamp(0.0, max_scroll);
    if max_scroll > 0.0 {
        let hover = ui.rect_contains_pointer(table);
        if hover { let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y); if dy != 0.0 { scan.scroll = (scan.scroll - dy).clamp(0.0, max_scroll); } }
    }
    if scan.rows.is_empty() {
        let msg = if running { "正在扫描…" } else if !scan.started { "准备扫描…" } else { "未发现任何 Alicat 设备" };
        widgets::text(&bp, body.center(), Align2::CENTER_CENTER, msg, theme::regular(13.0), MUTED);
        if !running && scan.started {
            if let Some(result) = &scan.result {
                let ff = theme::regular(11.5);
                let issues: Vec<String> = result.issues.iter().take(5).map(|s| widgets::elide(ui, s, &ff, body.width() - 40.0)).collect();
                let mut y = body.center().y + 24.0;
                for line in issues { widgets::text(&bp, pos2(body.center().x, y), Align2::CENTER_CENTER, &line, ff.clone(), SUBTLE); y += 18.0; }
            }
        }
    }
    let rf = theme::regular(11.5);
    let mut clicked_row: Option<usize> = None;
    for (ri, row) in scan.rows.iter().enumerate() {
        let ry = body.top() + ri as f32 * ROW_H - scan.scroll;
        let rr = Rect::from_min_size(pos2(body.left(), ry), vec2(body.width(), ROW_H));
        if rr.bottom() < body.top() || rr.top() > body.bottom() { continue; }
        if ri % 2 == 1 { bp.rect_filled(rr, CornerRadius::ZERO, Color32::from_rgb(0xFC, 0xFD, 0xFE)); }
        // checkbox cell
        let cb = Rect::from_min_size(pos2(col_x(0), ry), vec2(widths[0], ROW_H));
        let cbr = ui.interact(cb, ui.id().with(("scan_row", ri)), Sense::click());
        if cbr.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let box_r = Rect::from_center_size(cb.center(), vec2(16.0, 16.0));
        let checked = scan.selected.get(ri).copied().unwrap_or(false);
        draw_checkbox(&bp, box_r, if checked { CheckState::On } else { CheckState::Off });
        if cbr.clicked() { clicked_row = Some(ri); }
        let cells = row_cells(row);
        for (ci, text) in cells.iter().enumerate() {
            let col = ci + 1;
            let cx = col_x(col) + widths[col] / 2.0;
            let font = if col == 13 && !row.status.is_empty() { theme::medium(11.5) } else { rf.clone() };
            let elided = widgets::elide(ui, text, &font, widths[col] - 6.0);
            widgets::text(&bp, pos2(cx, ry + ROW_H / 2.0), Align2::CENTER_CENTER, &elided, font, INK);
        }
        bp.line_segment([pos2(rr.left(), rr.bottom() - 0.5), pos2(rr.right(), rr.bottom() - 0.5)], Stroke::new(1.0, Color32::from_rgb(0xEE, 0xF1, 0xF5)));
    }
    if let Some(i) = clicked_row { scan.toggle_row(i); }
    // thin scroll indicator when the list overflows
    if max_scroll > 0.0 {
        let track_x = body.right() - 3.0;
        let th = (body.height() * body.height() / total_h).max(24.0);
        let frac = (scan.scroll / max_scroll).clamp(0.0, 1.0);
        let ty = body.top() + (body.height() - th) * frac;
        tp.rect_filled(Rect::from_min_size(pos2(track_x, ty), vec2(4.0, th)), CornerRadius::same(2), Color32::from_rgb(0xD5, 0xDC, 0xE6));
    }
    // ---- footer: error line + primary "应用连接" button ----
    let can_apply = !scan.rows.is_empty() && !running && scan.error.is_none();
    let ab = Rect::from_min_size(pos2(right - 116.0, footer_y), vec2(116.0, 32.0));
    let aresp = ui.interact(ab, ui.id().with("scan_apply"), Sense::click());
    if aresp.hovered() && can_apply { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let fill = if !can_apply { Color32::from_rgb(0xB9, 0xCB, 0xF5) } else if aresp.hovered() { Color32::from_rgb(0x25, 0x5F, 0xE6) } else { ACCENT };
    widgets::rounded(&p, ab, 8, fill, None);
    widgets::text(&p, ab.center(), Align2::CENTER_CENTER, "应用连接", theme::medium(12.5), Color32::WHITE);
    if let Some(err) = &scan.error {
        let t = widgets::elide(ui, err, &theme::regular(12.0), (ab.left() - left - 16.0).max(100.0));
        widgets::text(&p, pos2(left, footer_y + 16.0), Align2::LEFT_CENTER, &t, theme::regular(12.0), Color32::from_rgb(0xC0, 0x32, 0x2F));
    } else if can_apply {
        let n = scan.selected.iter().filter(|s| **s).count();
        widgets::text(&p, pos2(left, footer_y + 16.0), Align2::LEFT_CENTER, &format!("已勾选 {n} / {} 台设备；点“应用连接”后将连接已勾选设备，并断开未勾选的设备。", scan.rows.len()), theme::regular(11.5), MUTED);
    }
    if aresp.clicked() && can_apply { return Some(ScanOutcome::Apply(scan.selected_devices())); }
    None
}

#[derive(Clone, Copy, PartialEq)]
enum CheckState { Off, On, Partial }

fn draw_checkbox(p: &egui::Painter, r: Rect, state: CheckState) {
    match state {
        CheckState::Off => { widgets::rounded(p, r, 4, SURFACE, Some(Color32::from_rgb(0x98, 0xA2, 0xB3))); }
        CheckState::On => {
            widgets::rounded(p, r, 4, ACCENT, None);
            let c = r.center();
            p.line_segment([pos2(c.x - 4.2, c.y + 0.2), pos2(c.x - 1.0, c.y + 3.4)], Stroke::new(1.8, Color32::WHITE));
            p.line_segment([pos2(c.x - 1.0, c.y + 3.4), pos2(c.x + 4.4, c.y - 3.2)], Stroke::new(1.8, Color32::WHITE));
        }
        CheckState::Partial => {
            widgets::rounded(p, r, 4, ACCENT, None);
            let c = r.center();
            p.line_segment([pos2(c.x - 4.0, c.y), pos2(c.x + 4.0, c.y)], Stroke::new(1.8, Color32::WHITE));
        }
    }
}
