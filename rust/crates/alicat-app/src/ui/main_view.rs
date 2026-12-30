//! Main window view: titlebar, toolbar, workbook table, log panel, device cards, status strip.

use crate::ui::state::{LogEntry, LogFilter, UiState, ViewMode};
use crate::ui::dialogs::{self, Dialog, DialogResult, DialogState};
use crate::ui::theme::{self, *};
use crate::ui::widgets::{self, Icon};
use alicat_core::model::{ApplyResult, Condition, DeviceSnapshot, ShutResult};
use egui::{Align2, Color32, CornerRadius, CursorIcon, Pos2, Rect, Sense, Stroke, Ui, Vec2, pos2, vec2};
use serde_json::Value;

/// Extra height a flowing list card gets for the physics strip line.
const STRIP_EXTRA_H: f32 = 24.0;

#[derive(Clone, Copy, PartialEq, Debug)]
pub(crate) enum Action { OpenExcel, Reload, ShowColumns, LocateCurrent, ToggleSourceLink, Scan, Settings, Diagnostics, ToggleDemo, ToggleReadOnly, Help, About, PrevCondition, NextCondition, Apply, AutoStep, ShutAll, ClearLogs, CopyLogs, LogFilter(LogFilter), SelectCondition(usize), ToggleGrid, OpenDevice(usize), ToggleLogSearch }

/// main_window._slide_row_indicator: three sequential geometry phases over 430 ms — squeeze the
/// marker on the old row (120 ms InCubic), travel as a hairline (170 ms InOutCubic), grow on the
/// new row (140 ms OutBack); recoloured to the new row's marker colour when the travel starts.
#[derive(Clone, Debug)]
// R296 (#7): `fast` = Python _sync_row_indicator's 80/50/60 ms selection-change slide (any select_index);
// false = the longer 120/170/140 ms double-click apply slide (_slide_row_indicator).
pub struct RowIndicatorSlide { pub from_row: usize, pub to_row: usize, pub from_color: Color32, pub to_color: Color32, pub t0: std::time::Instant, pub fast: bool }

/// main_window._pulse_row_indicator / IndicatorRipple: a fading ring growing out of the marker.
#[derive(Clone, Debug)]
pub struct RowIndicatorRipple { pub row: usize, pub color: Color32, pub t0: std::time::Instant }

/// SLIDE_MS phases: squeeze, travel, grow.
pub const SLIDE_SQUEEZE_MS: f32 = 120.0;
pub const SLIDE_TRAVEL_MS: f32 = 170.0;
pub const SLIDE_GROW_MS: f32 = 140.0;
pub const SLIDE_TOTAL_MS: f32 = 430.0;
pub const RIPPLE_MS: f32 = 520.0;

/// QEasingCurve.InCubic.
pub fn ease_in_cubic(t: f32) -> f32 { let t = t.clamp(0.0, 1.0); t * t * t }
/// QEasingCurve.InOutCubic.
pub fn ease_in_out_cubic(t: f32) -> f32 { let t = t.clamp(0.0, 1.0); if t < 0.5 { 4.0 * t * t * t } else { 1.0 - (-2.0 * t + 2.0).powi(3) / 2.0 } }
/// QEasingCurve.OutCubic.
pub fn ease_out_cubic(t: f32) -> f32 { let t = t.clamp(0.0, 1.0); 1.0 - (1.0 - t).powi(3) }
/// QEasingCurve.OutBack with the default overshoot 1.70158.
pub fn ease_out_back(t: f32) -> f32 {
    let s = 1.70158_f32;
    let u = t.clamp(0.0, 1.0) - 1.0;
    1.0 + (s + 1.0) * u * u * u + s * u * u
}
/// Milliseconds since an animation started (egui frame time is not used; the animations are driven
/// by wall-clock milliseconds like Qt's QPropertyAnimation).
pub fn animate_now_ms(t0: std::time::Instant) -> f32 { std::time::Instant::now().saturating_duration_since(t0).as_millis() as f32 }

/// IndicatorRipple: grow = 6 + 34 * progress; alpha = int(150 * (1 - progress)^1.5).
pub fn ripple_radius(progress: f32) -> f32 { 6.0 + 34.0 * progress.clamp(0.0, 1.0) }
pub fn ripple_alpha(progress: f32) -> u8 {
    let p = progress.clamp(0.0, 1.0);
    if p <= 0.004 { 0 } else { (150.0 * (1.0 - p).powf(1.5)).clamp(0.0, 255.0) as u8 }
}

/// One open inline cell editor (main_window: QTableWidget.editItem on a double-clicked source cell).
#[derive(Clone, Debug)]
pub struct CellEditor {
    /// Index into state.workbook.conditions.
    pub index: usize,
    pub sheet: String,
    pub source_row: i64,
    pub letter: String,
    pub buffer: String,
    pub just_opened: bool,
}

/// Pending write-back waiting for the answer to “该列是公式” (write original / write copy / cancel).
#[derive(Clone, Debug)]
pub struct FormulaPrompt {
    pub cells: Vec<String>,
    pub edits: Vec<alicat_core::excel_write::CellEdit>,
    pub source: std::path::PathBuf,
}

/// Gas picker popup opened from a card's gas button (device_card._gas_menu → main_window.change_device_gas).
#[derive(Clone, Debug)]
pub struct GasMenu {
    pub device_id: String,
    pub scroll: f32,
    /// Keyboard-highlighted row (Qt QMenu activeAction); None until the first frame defaults to the current gas.
    pub active: Option<usize>,
    /// The click that opened the popup lands in the same frame: ignore outside clicks on that frame.
    pub just_opened: bool,
}

/// Right-click context menu of a card's source button (device_card._source_menu):
/// "选择来源列…" (enabled) and "解除来源列绑定" (only when this device has a bound column).
#[derive(Clone, Debug)]
pub struct SourceMenu {
    pub device_id: String,
    /// Click position (global / window coordinates): the popup's top-left, clamped to the screen.
    pub pos: Pos2,
    pub bound: bool,
    /// The right-click that opened the popup lands in the same frame: ignore outside clicks on that frame.
    pub just_opened: bool,
}

/// card_board in-place drag reorder (card_board.py `_pending_drag_id`/`_dragging_id`/`_drag_candidate`/
/// `_drag_candidate_at`/`_drag_original_order`): the dragged card follows the pointer vertically, the
/// slot under the pointer is a candidate that commits after it is held for 90 ms (`_HOLD`), and the
/// new order is written to cfg.ui_card_order (and persisted) when the drag ends changed.
#[derive(Clone, Debug)]
pub struct CardDrag {
    pub device_id: String,
    /// Live board order while dragging (_order); written to cfg.ui_card_order on drop.
    pub order: Vec<String>,
    /// Order when the drag began (_drag_original_order) — no config write when unchanged.
    pub original: Vec<String>,
    /// Candidate target index and when it was first seen (hysteresis).
    pub candidate: Option<usize>,
    pub candidate_since: Option<std::time::Instant>,
    /// Pointer y at the previous move (board-local) and the vertical follow offset of the dragged card.
    pub last_y: f32,
    pub follow: f32,
}

/// Geometry `card_board._target_index` needs: board viewport, scroll, mode and card sizes per device id.
#[derive(Clone, Debug)]
pub struct CardDragGeom {
    pub board: Rect,
    pub scroll: f32,
    pub grid: bool,
    pub heights: Vec<(String, f32)>,
    pub widths: Vec<(String, f32)>,
    pub default_h: f32,
    pub default_w: f32,
    pub gap: f32,
    /// Total content height of the board in its current layout (QScrollArea vertical scrollbar range).
    pub total_h: f32,
}
impl Default for CardDragGeom {
    fn default() -> Self { Self { board: Rect::NOTHING, scroll: 0.0, grid: false, heights: Vec::new(), widths: Vec::new(), default_h: 0.0, default_w: 0.0, gap: 0.0, total_h: 0.0 } }
}

/// card_board._animate_cards: after a reorder commit (and when a changed drag is dropped) every card glides
/// from the rect it had at that moment (`from`, keyed by device id) to its new layout slot rect over 145 ms
/// with an OutCubic ease. The dragged card does not follow the pointer while this animation runs.
#[derive(Clone, Debug)]
pub struct CardAnim {
    pub start: std::time::Instant,
    pub from: Vec<(String, Rect)>,
}

/// Linear blend of two rects (card_board's QPropertyAnimation on geometry: start/end rect, OutCubic progress).
fn lerp_rect(a: Rect, b: Rect, t: f32) -> Rect {
    let l = |x: f32, y: f32| x + (y - x) * t;
    Rect::from_min_max(pos2(l(a.min.x, b.min.x), l(a.min.y, b.min.y)), pos2(l(a.max.x, b.max.x), l(a.max.y, b.max.y)))
}

/// log_panel._display_message: strip the message; a success line "应用成功：<cond>，耗时 <t>" is rewritten
/// into the two-line form "应用成功 · <cond>\n耗时 <t>" (split on the first "，耗时").
pub fn log_display_message(raw: &str) -> String {
    let text = raw.trim();
    if let Some(rest) = text.strip_prefix("应用成功：") {
        if let Some((condition, timing)) = rest.split_once("，耗时") {
            return format!("应用成功 · {condition}\n耗时 {timing}");
        }
    }
    text.to_string()
}

/// Stable content hash for the wrapped-line cache (DefaultHasher over the whole display text).
fn log_text_hash(s: &str) -> u64 {
    use std::hash::{Hash, Hasher};
    let mut h = std::collections::hash_map::DefaultHasher::new();
    s.hash(&mut h);
    h.finish()
}

/// log_panel._highlighted: non-overlapping occurrences of the trimmed search query, case-insensitive
/// like re.finditer(re.escape(query), text, re.IGNORECASE); returns byte ranges into `text`.
fn log_highlight_ranges(text: &str, query: &str) -> Vec<(usize, usize)> {
    let q = query.trim();
    if q.is_empty() || text.is_empty() { return Vec::new(); }
    let ql = q.to_lowercase();
    let mut out = Vec::new();
    let mut i = 0usize;
    while i < text.len() {
        let mut low = String::new();
        let mut end: Option<usize> = None;
        for (off, ch) in text[i..].char_indices() {
            low.extend(ch.to_lowercase());
            if low.len() >= ql.len() {
                if low == ql { end = Some(i + off + ch.len_utf8()); }
                break;
            }
        }
        match end {
            Some(e) => { out.push((i, e)); i = e; }
            None => { i += text[i..].chars().next().map(|c| c.len_utf8()).unwrap_or(1); }
        }
    }
    out
}

/// Character index → byte offset in a UTF-8 string (clamped to the end).
fn char_to_byte(s: &str, ci: usize) -> usize { s.char_indices().nth(ci).map(|(b, _)| b).unwrap_or(s.len()) }

/// Word range around character index `ci` for double-click selection (QLabel / QTextControl word mode):
/// a run of non-CJK alphanumeric characters or underscore is a word; a CJK ideograph is a word by itself
/// (UAX #29 word boundaries treat ideographs as single-character words); any other character (space,
/// punctuation, arrow) is a single-character word. An offset at the end of the text selects nothing.
pub fn log_word_range(text: &str, ci: usize) -> (usize, usize) {
    let chars: Vec<char> = text.chars().collect();
    if ci >= chars.len() { return (ci, ci); }
    let is_cjk = |c: char| matches!(c as u32, 0x3400..=0x4DBF | 0x4E00..=0x9FFF | 0xF900..=0xFAFF | 0x20000..=0x2A6DF | 0x2A700..=0x2EBEF | 0x30000..=0x3134F);
    let is_word = |c: char| !is_cjk(c) && (c.is_alphanumeric() || c == '_');
    if !is_word(chars[ci]) { return (ci, ci + 1); }
    let mut a = ci;
    while a > 0 && is_word(chars[a - 1]) { a -= 1; }
    let mut b = ci + 1;
    while b < chars.len() && is_word(chars[b]) { b += 1; }
    (a, b)
}

/// The level token Python's LogPanel stores in LogEntry.level (log_panel.classify_level output: INFO / COND /
/// WARN / ERROR / DEBUG; unknown levels keep their upper-cased spelling). UiState::push_log already stores
/// the classified token; this mapping also covers legacy spellings pushed straight into the list
/// ("CONDITION", "WARNING", 告警 …) and leaves anything else untouched, like Python's toPlainText.
fn log_level_token(level: &str) -> String {
    match level {
        "CONDITION" | "COND" | "工况" => "COND".to_string(),
        "WARN" | "WARNING" | "告警" => "WARN".to_string(),
        "ERROR" | "错误" => "ERROR".to_string(),
        "DEBUG" | "调试" => "DEBUG".to_string(),
        "INFO" | "信息" => "INFO".to_string(),
        other => other.to_string(),
    }
}

/// Selection bands of the character range [a, b) inside a laid-out galley, in galley coordinates: one band
/// per visual row the range touches, from the cursor position of its first character to that of its last
/// one. A range running past a row's visible characters reaches that row's right text edge.
pub fn log_selection_bands(galley: &egui::Galley, a: usize, b: usize) -> Vec<Rect> {
    let mut out = Vec::new();
    if a >= b || galley.rows.is_empty() { return out; }
    let mut base = 0usize;
    for row in &galley.rows {
        let n = row.char_count_excluding_newline().0; // glyphs on this visual row (no implicit newline)
        let full = row.char_count_including_newline().0;
        let row_start = base;
        let row_excl_end = row_start + n;
        let row_full_end = row_start + full;
        base = row_full_end;
        if b <= row_start { break; }
        if a >= row_full_end { continue; }
        let s_local = if a <= row_start { 0 } else { (a - row_start).min(n) };
        let e_local = if b >= row_excl_end { n } else { b - row_start };
        if e_local <= s_local { continue; }
        let r0 = galley.pos_from_cursor(egui::text::CCursor::new(row_start + s_local));
        let r1 = galley.pos_from_cursor(egui::text::CCursor::new(row_start + e_local));
        let (x0, x1) = (r0.min.x, r1.min.x);
        if x1 <= x0 { continue; }
        out.push(Rect::from_min_max(pos2(x0, r0.min.y), pos2(x1, r0.max.y)));
    }
    out
}

/// Lay out one log message as a word-wrapped galley: QLabel#logMessage 12.6 px regular #344054 with
/// 19 px line pitch (Qt boundingRect line spacing), search matches in background #FFF1B8 / ink #7A4F01.
/// `sel` (character range): the selected characters are drawn white (QLabel palette HighlightedText
/// #FFFFFF) with no background — the caller paints the palette Highlight #308CC6 bands underneath; the
/// search-match background/ink is suppressed on selected characters, as Qt paints selection over rich text.
fn log_message_layout(text: &str, query: &str, font: egui::FontId, max_w: f32, sel: Option<(usize, usize)>) -> egui::text::LayoutJob {
    let mut job = egui::text::LayoutJob::default();
    job.halign = egui::Align::LEFT;
    job.wrap.max_width = max_w;
    let normal = egui::TextFormat { font_id: font.clone(), color: Color32::from_rgb(0x34, 0x40, 0x54), line_height: Some(19.0), ..Default::default() };
    let hl = egui::TextFormat { font_id: font.clone(), color: Color32::from_rgb(0x7A, 0x4F, 0x01), background: Color32::from_rgb(0xFF, 0xF1, 0xB8), line_height: Some(19.0), ..Default::default() };
    let selected = egui::TextFormat { font_id: font, color: Color32::WHITE, background: Color32::TRANSPARENT, line_height: Some(19.0), ..Default::default() };
    let ranges = log_highlight_ranges(text, query);
    let sel_bytes = sel.and_then(|(a, b)| { let (s, e) = (char_to_byte(text, a), char_to_byte(text, b)); if s < e { Some((s, e)) } else { None } });
    if ranges.is_empty() && sel_bytes.is_none() { job.append(text, 0.0, normal); return job; }
    let mut bounds: Vec<usize> = vec![0, text.len()];
    for &(s, e) in &ranges { bounds.push(s); bounds.push(e); }
    if let Some((s, e)) = sel_bytes { bounds.push(s); bounds.push(e); }
    bounds.sort_unstable();
    bounds.dedup();
    for pair in bounds.windows(2) {
        let (s, e) = (pair[0], pair[1]);
        if s >= e { continue; }
        let in_sel = sel_bytes.map(|(ss, se)| s >= ss && e <= se).unwrap_or(false);
        let in_hl = ranges.iter().any(|&(ms, me)| s >= ms && e <= me);
        let fmt = if in_sel { selected.clone() } else if in_hl { hl.clone() } else { normal.clone() };
        job.append(&text[s..e], 0.0, fmt);
    }
    job
}

/// main_window._port_label: the serial port name of the configured port (port.port trimmed) or its id;
/// "未配置串口" when the device has no port_id.
fn port_label_for(cfg: &alicat_core::model::AppConfig, d: &alicat_core::model::DeviceConfig) -> String {
    for port in &cfg.ports {
        if port.id == d.port_id { return if port.port.trim().is_empty() { port.id.clone() } else { port.port.trim().to_string() }; }
    }
    if d.port_id.is_empty() { "未配置串口".to_string() } else { d.port_id.clone() }
}

/// Outcome of the per-frame grip widget (device_card.DragHandle) for the card being painted.
pub(crate) struct CardGripEvent { pub rect: Rect, pub drag_started: bool, pub dragged: bool, pub drag_stopped: bool }

/// Selected text inside one log message (log_panel.py: QLabel#logMessage with Qt.TextSelectableByMouse).
/// The row it belongs to is identified by its entry (stamp, raw level, raw message); anchor/focus are
/// character offsets (NOT bytes) into that row's display text (log_display_message). Selection is confined
/// to one message, like the QLabel; anchor > focus when the drag went right-to-left.
#[derive(Clone, Debug, PartialEq)]
pub struct LogSelection { pub time: String, pub level: String, pub text: String, pub anchor: usize, pub focus: usize }
impl LogSelection {
    pub fn range(&self) -> (usize, usize) { (self.anchor.min(self.focus), self.anchor.max(self.focus)) }
    pub fn same_row(&self, e: &crate::ui::state::LogEntry) -> bool { self.time == e.time && self.level == e.level && self.text == e.text }
}

/// Context-menu item ids of the log message menu (QLabel DefaultContextMenu → QTextControl's standard
/// context menu for a read-only selectable label: Copy, separator, Select All).
pub const LOG_MENU_COPY: usize = 0;
pub const LOG_MENU_SELECT_ALL: usize = 1;

/// Open context menu of a log message label. `pos` is the window position where it was requested;
/// `active` is the highlighted (hovered or keyboard-moved) item id. The menu acts on the label it was
/// opened on (identified by its entry triple), like each QLabel having its own text control.
#[derive(Clone, Debug, PartialEq)]
pub struct LogCtxMenu { pub time: String, pub level: String, pub text: String, pub pos: Pos2, pub active: Option<usize> }

/// QMenu geometry from theme.qss: border 1 + padding 5 → item x+6; items 148×28 at y+6 and y+43; a 9 px
/// separator block between them (1 px line #EAECF0 at y+38); total 160×77. Placed at the requested point
/// and kept inside the window (margin 4 px): flips to the left / above when it would overflow.
pub fn log_ctx_menu_rect(pos: Pos2, window: Rect) -> Rect {
    let (w, h) = (160.0_f32, 77.0_f32);
    // like Qt popups, the menu sits on whole window pixels so its 1 px border stays crisp
    let (px, py) = (pos.x.round(), pos.y.round());
    let mut x = px;
    let mut y = py;
    if x + w > window.right() - 4.0 { x = (px - w).max(window.left() + 4.0); }
    if x + w > window.right() - 4.0 { x = (window.right() - 4.0 - w).max(window.left() + 4.0); }
    if y + h > window.bottom() - 4.0 { y = (py - h).max(window.top() + 4.0); }
    if y + h > window.bottom() - 4.0 { y = (window.bottom() - 4.0 - h).max(window.top() + 4.0); }
    Rect::from_min_size(pos2(x, y), vec2(w, h))
}

/// One QMenu::item text with a Qt mnemonic: `&Copy` → Copy with the C underlined, `Select &All` → Select All
/// with the A underlined. Drawn as a single-line galley; the underline is a 1 px stroke under the glyph.
fn log_menu_item_text(painter: &egui::Painter, left_x: f32, cy: f32, text: &str, mnemonic: usize, ink: Color32) {
    let galley = painter.layout_no_wrap(text.to_string(), theme::regular(13.3), ink);
    let top = cy - galley.size().y / 2.0;
    if mnemonic == usize::MAX { painter.galley(pos2(left_x, top), galley, ink); return; }
    if let Some(row) = galley.rows.first() {
        if let Some(g) = row.glyphs.get(mnemonic) {
            let x0 = left_x + row.pos.x + g.pos.x;
            // Glyph::pos.y is the BASELINE relative to the row (epaint Glyph docs): underline just below it
            let uy = top + row.pos.y + g.pos.y + 1.5;
            painter.rect_filled(Rect::from_min_size(pos2(x0, uy), vec2(g.size().x, 1.0)), CornerRadius::ZERO, ink);
        }
    }
    painter.galley(pos2(left_x, top), galley, ink);
}

/// Standard edit-menu items of the log search box (QLineEdit#logSearch, DefaultContextMenu → QLineEdit's
/// createStandardContextMenu): Undo, Redo, ─, Cut, Copy, Paste, Delete, ─, Select All. Offsets are relative
/// to the menu top-left: items 148×28 at x+6; separator lines 132×1 at y+66 and y+187 (9 px blocks with the
/// line centred); total 160×226 (theme.qss QMenu rules).
pub const SEARCH_MENU_UNDO: usize = 0;
pub const SEARCH_MENU_REDO: usize = 1;
pub const SEARCH_MENU_CUT: usize = 2;
pub const SEARCH_MENU_COPY: usize = 3;
pub const SEARCH_MENU_PASTE: usize = 4;
pub const SEARCH_MENU_DELETE: usize = 5;
pub const SEARCH_MENU_SELECT_ALL: usize = 6;
pub const SEARCH_MENU_ITEMS: [(usize, f32, &str, usize, &str); 7] = [
    (SEARCH_MENU_UNDO, 6.0, "Undo", 0, "Ctrl+Z"),
    (SEARCH_MENU_REDO, 34.0, "Redo", 0, "Ctrl+Y"),
    (SEARCH_MENU_CUT, 71.0, "Cut", 2, "Ctrl+X"),
    (SEARCH_MENU_COPY, 99.0, "Copy", 0, "Ctrl+C"),
    (SEARCH_MENU_PASTE, 127.0, "Paste", 0, "Ctrl+V"),
    (SEARCH_MENU_DELETE, 155.0, "Delete", usize::MAX, ""),
    (SEARCH_MENU_SELECT_ALL, 192.0, "Select All", 7, "Ctrl+A"),
];
pub const SEARCH_MENU_SEPARATORS: [f32; 2] = [66.0, 187.0];

/// Read-only QLineEdit context menu (QLineEdit::createStandardContextMenu on a setReadOnly(True) field, e.g.
/// DeviceConfigDialog.unit_combo): only "&Copy\tCtrl+C", one separator and "Select All\tCtrl+A". PySide6 offscreen
/// probe of the read-only 单位 field: menu 160×77, separator 132×1 #EAECF0 at y+38, Copy item at y+6 and
/// Select All item at y+44 (148×28 at x+6); Copy enabled only with a non-empty selection of this field;
/// Select All enabled when there is text and the selection is not already the whole text; focusPolicy NoFocus.
pub const RO_MENU_ITEMS: [(usize, f32, &str, usize, &str); 2] = [
    (SEARCH_MENU_COPY, 6.0, "Copy", 0, "Ctrl+C"),
    (SEARCH_MENU_SELECT_ALL, 44.0, "Select All", 7, "Ctrl+A"),
];
pub const RO_MENU_SEPARATOR: f32 = 38.0;

/// QDoubleSpinBox context menu (QAbstractSpinBox::contextMenuEvent + Step up / Step down, probed offscreen on
/// DeviceConfigDialog's five spin boxes): 160×291, 13 actions in the Qt list (Undo, Redo, sep, Cut, Copy, Paste,
/// Delete, sep, Select All, sep, Step up, Step down, trailing sep — the trailing separator draws no line).
/// Grab pixels: separators 132×1 #EAECF0 at y+66, y+187 and y+224; item ink bands y 15..27, 43..55, 80..92,
/// 108..120, 136..148, 164..174, 201..213, 238..250, 266..278 ⇒ items (148×28 at x+6): Undo 6, Redo 34, Cut 71,
/// Copy 99, Paste 127, Delete 155, Select All 192, Step up 230, Step down 258. Underlines: U, R, Cu&t, C, P, S, S, d.
/// This menu's Select All is "&Select All" (underline S, unlike the QLineEdit menu's "Select &All") and stays
/// enabled even when the whole text is selected; Step up/down are enabled while value < maximum / value > minimum.
pub const SPIN_MENU_STEP_UP: usize = 7;
pub const SPIN_MENU_STEP_DOWN: usize = 8;
pub const SPIN_MENU_ITEMS: [(usize, f32, &str, usize, &str); 9] = [
    (SEARCH_MENU_UNDO, 6.0, "Undo", 0, "Ctrl+Z"),
    (SEARCH_MENU_REDO, 34.0, "Redo", 0, "Ctrl+Y"),
    (SEARCH_MENU_CUT, 71.0, "Cut", 2, "Ctrl+X"),
    (SEARCH_MENU_COPY, 99.0, "Copy", 0, "Ctrl+C"),
    (SEARCH_MENU_PASTE, 127.0, "Paste", 0, "Ctrl+V"),
    (SEARCH_MENU_DELETE, 155.0, "Delete", usize::MAX, ""),
    (SEARCH_MENU_SELECT_ALL, 192.0, "Select All", 0, "Ctrl+A"),
    (SPIN_MENU_STEP_UP, 230.0, "Step up", 0, ""),
    (SPIN_MENU_STEP_DOWN, 258.0, "Step down", 5, ""),
];
pub const SPIN_MENU_SEPARATORS: [f32; 3] = [66.0, 187.0, 224.0];

/// Current numeric state of a spin-box-like field for its context menu (Step up / Step down). `value` is NaN
/// while the text is not a valid number (both step items disabled then). Step = value ± step clamped to
/// [min, max]; the text is rewritten with the field's fixed decimals (Rust's numeric fields show plain numbers
/// without the Qt spin box's suffix / group separators).
#[derive(Clone, Debug, PartialEq)]
pub struct SpinSpec { pub value: f64, pub min: f64, pub max: f64, pub step: f64, pub decimals: usize }
impl SpinSpec {
    pub fn can_step_up(&self) -> bool { self.value.is_finite() && self.value < self.max }
    pub fn can_step_down(&self) -> bool { self.value.is_finite() && self.value > self.min }
    pub fn stepped_text(&self, up: bool) -> String {
        let mut v = if up { (self.value + self.step).min(self.max) } else { (self.value - self.step).max(self.min) };
        let scale = 10f64.powi(self.decimals as i32);
        if !v.is_finite() || (v * scale).round() == 0.0 { v = 0.0; }
        format!("{:.*}", self.decimals, v)
    }
}

/// Open context menu of the log search field: popup point + highlighted item (None at rest).
#[derive(Clone, Debug, PartialEq)]
pub struct SearchCtxMenu { pub pos: Pos2, pub active: Option<usize>, /// true = read-only QLineEdit menu (160×77, Copy + Select All only)
    pub read_only: bool, /// true = QDoubleSpinBox menu (160×291, with Step up / Step down)
    pub spin: bool }

/// QMenu geometry for the search field menu: 160×226, pixel-snapped, kept inside the window (4 px margin)
/// by flipping left / up.
fn ctx_menu_rect_sized(pos: Pos2, window: Rect, w: f32, h: f32) -> Rect {
    let (px, py) = (pos.x.round(), pos.y.round());
    let mut x = px;
    let mut y = py;
    if x + w > window.right() - 4.0 { x = (px - w).max(window.left() + 4.0); }
    if x + w > window.right() - 4.0 { x = (window.right() - 4.0 - w).max(window.left() + 4.0); }
    if y + h > window.bottom() - 4.0 { y = (py - h).max(window.top() + 4.0); }
    if y + h > window.bottom() - 4.0 { y = (window.bottom() - 4.0 - h).max(window.top() + 4.0); }
    Rect::from_min_size(pos2(x, y), vec2(w, h))
}
pub fn search_ctx_menu_rect(pos: Pos2, window: Rect) -> Rect { ctx_menu_rect_sized(pos, window, 160.0, 226.0) }
/// Read-only QLineEdit menu geometry: 160×77, same flip-left/up keep-inside-window rules.
pub fn ro_search_ctx_menu_rect(pos: Pos2, window: Rect) -> Rect { ctx_menu_rect_sized(pos, window, 160.0, 77.0) }
/// Menu rectangle of an open popup according to its kind.
pub fn ctx_menu_rect(menu: &SearchCtxMenu, window: Rect) -> Rect { if menu.read_only { ro_search_ctx_menu_rect(menu.pos, window) } else if menu.spin { ctx_menu_rect_sized(menu.pos, window, 160.0, 291.0) } else { search_ctx_menu_rect(menu.pos, window) } }
/// Item rectangles (id, rect) of the QDoubleSpinBox menu: 9 items 148×28 at x+6 (Undo 6 … Step down 258).
pub fn spin_ctx_menu_item_rects(mr: Rect) -> Vec<(usize, Rect)> {
    SPIN_MENU_ITEMS.iter().map(|&(id, top, _, _, _)| (id, Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + top), vec2(148.0, 28.0)))).collect()
}
/// Enabled items of the QDoubleSpinBox menu (probed on DeviceConfigDialog's five spin boxes): Undo/Redo from the
/// edit history; Cut/Copy/Delete need a selection of this field; Paste needs clipboard text; "&Select All" stays
/// enabled whenever there is text (also with the whole text selected — unlike the QLineEdit menu); Step up /
/// Step down follow the parsed value against the spin range (max / min; invalid text disables both).
pub fn spin_menu_enabled(query: &str, state: &egui::widgets::text_edit::TextEditState, clipboard_has_text: bool, spec: Option<&SpinSpec>) -> Vec<usize> {
    let n = query.chars().count();
    let range = state.cursor.char_range();
    let (lo, hi) = range.map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n), r.end.0.min(n)) }).unwrap_or((0, 0));
    let has_sel = lo < hi;
    let cur = (range.unwrap_or_else(|| egui::text_selection::CCursorRange::one(egui::text::CCursor::new(0))), query.to_string());
    let undoer = state.undoer();
    let mut v = Vec::new();
    if undoer.has_undo(&cur) { v.push(SEARCH_MENU_UNDO); }
    if undoer.has_redo(&cur) { v.push(SEARCH_MENU_REDO); }
    if has_sel { v.push(SEARCH_MENU_CUT); v.push(SEARCH_MENU_COPY); }
    if clipboard_has_text { v.push(SEARCH_MENU_PASTE); }
    if has_sel { v.push(SEARCH_MENU_DELETE); }
    if n > 0 { v.push(SEARCH_MENU_SELECT_ALL); }
    if let Some(s) = spec {
        if s.can_step_up() { v.push(SPIN_MENU_STEP_UP); }
        if s.can_step_down() { v.push(SPIN_MENU_STEP_DOWN); }
    }
    v
}
/// Item rectangles (id, rect) of the read-only QLineEdit menu.
pub fn ro_search_ctx_menu_item_rects(mr: Rect) -> Vec<(usize, Rect)> {
    RO_MENU_ITEMS.iter().map(|&(id, top, _, _, _)| (id, Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + top), vec2(148.0, 28.0)))).collect()
}
pub fn ctx_menu_item_rects(menu: &SearchCtxMenu, mr: Rect) -> Vec<(usize, Rect)> {
    if menu.read_only { ro_search_ctx_menu_item_rects(mr) } else if menu.spin { spin_ctx_menu_item_rects(mr) } else { search_ctx_menu_item_rects(mr) }
}
/// Enabled items of the read-only QLineEdit menu: Copy needs a non-empty selection of this field; Select All is
/// enabled only when there is text and the selection is not already the whole text (probed on the read-only field).
pub fn ro_search_menu_enabled(query: &str, state: &egui::widgets::text_edit::TextEditState) -> Vec<usize> {
    let n = query.chars().count();
    let range = state.cursor.char_range();
    let (lo, hi) = range.map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n), r.end.0.min(n)) }).unwrap_or((0, 0));
    let has_sel = lo < hi;
    let mut v = Vec::new();
    if has_sel { v.push(SEARCH_MENU_COPY); }
    if n > 0 && !(has_sel && lo == 0 && hi == n) { v.push(SEARCH_MENU_SELECT_ALL); }
    v
}
pub fn ctx_menu_enabled(menu: &SearchCtxMenu, query: &str, state: &egui::widgets::text_edit::TextEditState, clipboard_has_text: bool, spec: Option<&SpinSpec>) -> Vec<usize> {
    if menu.read_only { ro_search_menu_enabled(query, state) } else if menu.spin { spin_menu_enabled(query, state, clipboard_has_text, spec) } else { search_menu_enabled(query, state, clipboard_has_text) }
}

/// Item rectangles (id, rect) of the search field menu for a menu rectangle.
pub fn search_ctx_menu_item_rects(mr: Rect) -> Vec<(usize, Rect)> {
    SEARCH_MENU_ITEMS.iter().map(|&(id, top, _, _, _)| (id, Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + top), vec2(148.0, 28.0)))).collect()
}

/// Enabled items of the search field menu, like QLineEdit::createStandardContextMenu: Undo / Redo from the
/// edit history; Cut / Copy / Delete need a non-empty selection of this field; Paste needs clipboard text
/// (tracked mirror — see MainView::clipboard_has_text); Select All needs non-empty text.
pub fn search_menu_enabled(query: &str, state: &egui::widgets::text_edit::TextEditState, clipboard_has_text: bool) -> Vec<usize> {
    let n = query.chars().count();
    let range = state.cursor.char_range();
    let (lo, hi) = range.map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n), r.end.0.min(n)) }).unwrap_or((0, 0));
    let has_sel = lo < hi;
    let cur = (range.unwrap_or_else(|| egui::text_selection::CCursorRange::one(egui::text::CCursor::new(0))), query.to_string());
    let undoer = state.undoer();
    let mut v = Vec::new();
    if undoer.has_undo(&cur) { v.push(SEARCH_MENU_UNDO); }
    if undoer.has_redo(&cur) { v.push(SEARCH_MENU_REDO); }
    if has_sel { v.push(SEARCH_MENU_CUT); v.push(SEARCH_MENU_COPY); }
    if clipboard_has_text { v.push(SEARCH_MENU_PASTE); }
    if has_sel { v.push(SEARCH_MENU_DELETE); }
    // Qt: Select All is enabled only when there is text and the selection is not already the whole text
    // (probed on a bare QLineEdit and on the help dialog search: with all of "abcdef" selected it is greyed out)
    if n > 0 && !(has_sel && lo == 0 && hi == n) { v.push(SEARCH_MENU_SELECT_ALL); }
    v
}

fn search_slice_chars(s: &str, a: usize, b: usize) -> String { s.chars().skip(a).take(b.saturating_sub(a)).collect() }
fn search_replace_chars(s: &str, a: usize, b: usize, ins: &str) -> String {
    let pre: String = s.chars().take(a).collect();
    let post: String = s.chars().skip(b).collect();
    format!("{pre}{ins}{post}")
}

/// Per-field state of the standard edit context menu (QLineEdit::createStandardContextMenu) shared by the
/// application's single-line text fields (log search, device search): the open popup, its painted geometry,
/// the cursor held across unfocused-TextEdit frames / the activating click, the selection saved at a secondary
/// press, and the swallowed release of a popup-closing press.
#[derive(Clone, Default)]
pub struct EditCtxState {
    pub menu: Option<SearchCtxMenu>,
    pub last_menu: Option<(Rect, Vec<(usize, Rect)>)>,
    pub cursor_hold: Option<egui::text_selection::CCursorRange>,
    pub press_cursor: Option<egui::text_selection::CCursorRange>,
    pub press_saved: bool,
    pub swallow_click: bool,
    pub last_field: Option<(egui::Id, Rect)>,
    pub last_cursor: Option<(usize, usize)>,
    /// The field owns a read-only QLineEdit menu (160×77, Copy + Select All only). Not reset by Default: the
    /// read-only callers set it on every frame before running the helpers.
    pub read_only: bool,
    /// The field owns a QDoubleSpinBox menu (160×291 with Step up / Step down). Also set on every frame by the
    /// numeric callers (spin_input_ctx) together with the current SpinSpec.
    pub spin: bool,
    pub spin_spec: Option<SpinSpec>,
    /// Part 190: was the field focused on the previous frame? Used by the grouped QDoubleSpinBox fields (满量程 / 最大设定)
    /// to reformat their text (thousands separators, fixed decimals) when the field loses focus to another widget.
    pub last_focused: bool,
    /// Part 199: the spin box's stored value (QAbstractSpinBox's value; keyboardTracking updates it whenever the typed
    /// text is Acceptable, it keeps the last accepted value otherwise). Non-acceptable text reverts to this value on
    /// interpret (focus lost / Enter), like Qt's interpretText. None until a spin field is first painted with a value.
    pub spin_value: Option<f64>,
    /// Part 199: the text the line edit showed while focused on the previous frame. An Invalid edit (Qt's validator
    /// refuses the keystroke) is ignored and the text falls back to this, like QLineEdit with a spin-box validator.
    pub spin_last_text: Option<String>,
}

impl EditCtxState {
    /// True while the popup is open or the release of the press that closed it is still pending: other widgets
    /// in the same panel ignore pointer input for that time (a QMenu grabs press and release).
    pub fn blocked(&self) -> bool { self.menu.is_some() || self.swallow_click }
    /// The field is gone (search closed): drop everything.
    pub fn reset(&mut self) { *self = Self::default(); }
}

/// Result of the before-TextEdit phase of the edit context menu.
pub struct EditCtxFrame {
    pub pending_cursor: Option<egui::text_selection::CCursorRange>,
    pub refocus: bool,
    /// A spin-box Step up (true) / Step down (false) item was activated: the caller rewrites the field value.
    pub step: Option<bool>,
}

/// "Does the clipboard hold text" for the Paste item: the override in tests; otherwise one read of the system
/// clipboard. None = leave the mirror as it is (unreadable clipboard, or no text seen: only ever turns Paste on).
fn edit_ctx_clipboard_has_text(clipboard_override: Option<&str>) -> Option<bool> {
    if let Some(t) = clipboard_override { return Some(!t.is_empty()); }
    let has = arboard::Clipboard::new().ok().and_then(|mut c| c.get_text().ok()).map(|t| !t.is_empty()).unwrap_or(false);
    if has { Some(true) } else { None }
}

/// Phase 1 of the edit context menu, run BEFORE the TextEdit of the field: opening on a secondary click inside
/// the field, and while open: keyboard (Esc, arrow keys through enabled items, Enter), hover on real pointer
/// movement, primary press (activate / disabled stays open / outside closes and swallows the release),
/// secondary click outside. others_blocking = another popup menu is open (the click then only closes that one).
/// Actions edit query directly (Cut/Copy/Paste/Delete/Select All/Undo/Redo on the field's own TextEditState).
pub fn edit_ctx_before_text(
    ui: &mut Ui,
    st: &mut EditCtxState,
    field_id: egui::Id,
    sr: Rect,
    query: &mut String,
    clipboard_has_text: &mut bool,
    clipboard_override: Option<&str>,
    others_blocking: bool,
) -> EditCtxFrame {
    let pointer_pos = ui.ctx().pointer_latest_pos();
    let primary_pressed = ui.ctx().input(|i| i.pointer.primary_pressed());
    // A right-click on a QLineEdit leaves its selection/caret alone. egui's TextEdit however moves the caret to
    // the pointer on the secondary press itself, so remember the range when the secondary button goes down
    // inside the field and use it when the click (release) opens the menu below.
    if ui.ctx().input(|i| i.pointer.button_pressed(egui::PointerButton::Secondary)) && pointer_pos.map(|p| sr.contains(p)).unwrap_or(false) {
        st.press_cursor = egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default().cursor.char_range();
        st.press_saved = true;
    }
    let secondary_clicked = ui.ctx().input(|i| i.pointer.button_clicked(egui::PointerButton::Secondary));
    let mut opened_now = false;
    if secondary_clicked && st.menu.is_none() && !others_blocking {
        if let Some(pos) = pointer_pos {
            if sr.contains(pos) {
                let keep = if st.press_saved { st.press_cursor } else { egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default().cursor.char_range() };
                st.press_saved = false; st.press_cursor = None;
                if let Some(has) = edit_ctx_clipboard_has_text(clipboard_override) { *clipboard_has_text = has; }
                st.menu = Some(SearchCtxMenu { pos, active: None, read_only: st.read_only, spin: st.spin });
                st.cursor_hold = keep;
                ui.memory_mut(|m| m.surrender_focus(field_id));
                opened_now = true;
            }
        }
    }
    let mut refocus = false;
    // cursor to restore AFTER the TextEdit ran this frame: the activating press/release of a menu item can
    // reach the field's Response (pointer far outside it) and would otherwise collapse/reposition the caret
    let mut pending_cursor: Option<egui::text_selection::CCursorRange> = None;
    // spin box Step up (true) / Step down (false) chosen this frame (returned to the field wrapper)
    let mut step: Option<bool> = None;
    let menu_now = if opened_now { None } else { st.menu.clone() };
    if let Some(menu) = menu_now {
        let mr = ctx_menu_rect(&menu, ui.max_rect());
        let items = ctx_menu_item_rects(&menu, mr);
        let mut ts = egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default();
        let enabled = ctx_menu_enabled(&menu, query, &ts, *clipboard_has_text, st.spin_spec.as_ref());
        let n_chars = query.chars().count();
        let range0 = ts.cursor.char_range();
        let (sel_lo, sel_hi) = range0.map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n_chars), r.end.0.min(n_chars)) }).unwrap_or((0, 0));
        let cur_state = (range0.unwrap_or_else(|| egui::text_selection::CCursorRange::one(egui::text::CCursor::new(0))), query.clone());
        let mut active = menu.active;
        let mut close = false;
        let (up, down, enter, esc, secondary) = ui.ctx().input(|i| (i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown), i.key_pressed(egui::Key::Enter), i.key_pressed(egui::Key::Escape), i.pointer.button_clicked(egui::PointerButton::Secondary)));
        if secondary && !pointer_pos.map(|p| mr.contains(p)).unwrap_or(false) { close = true; }
        if (down || up) && !enabled.is_empty() {
            // QMenu keyboard navigation moves only through enabled items (wrap-around)
            let cur = active.and_then(|a| enabled.iter().position(|x| *x == a));
            active = Some(match (cur, up) {
                (None, false) => enabled[0],
                (None, true) => enabled[enabled.len() - 1],
                (Some(i), false) => enabled[(i + 1) % enabled.len()],
                (Some(i), true) => enabled[(i + enabled.len() - 1) % enabled.len()],
            });
        }
        // hover updates only when the pointer really moves: a resting pointer (for example on the padding at
        // the opening click point) must not wipe the keyboard highlight; a pointer outside leaves it alone
        let pointer_moved = ui.ctx().input(|i| i.events.iter().any(|e| matches!(e, egui::Event::PointerMoved(_))));
        if pointer_moved { if let Some(p) = pointer_pos {
            if let Some((id, _)) = items.iter().find(|(_, r)| r.contains(p)) {
                active = if enabled.contains(id) { Some(*id) } else { None };
            } else if mr.contains(p) { active = None; }
        } }
        let mut activate: Option<usize> = None;
        if primary_pressed {
            // the popup grabs press and release: swallow the release of this press the way QMenu does
            st.swallow_click = true;
            match pointer_pos {
                Some(p) if mr.contains(p) => { if let Some((id, _)) = items.iter().find(|(_, r)| r.contains(p)) { if enabled.contains(id) { activate = Some(*id); } } }
                _ => { close = true; }
            }
        }
        if enter { if let Some(a) = active { if enabled.contains(&a) { activate = Some(a); } } }
        if esc { close = true; }
        if let Some(a) = activate {
            close = true;
            match a {
                SEARCH_MENU_UNDO | SEARCH_MENU_REDO => {
                    // egui's TextEdit history (the undoer the field itself uses for Ctrl+Z / Ctrl+Y)
                    let mut u = ts.undoer();
                    let res = if a == SEARCH_MENU_UNDO { u.undo(&cur_state).cloned() } else { u.redo(&cur_state).cloned() };
                    if let Some((rng, txt)) = res { *query = txt; ts.cursor.set_char_range(Some(rng)); pending_cursor = Some(rng); }
                    ts.set_undoer(u);
                }
                SEARCH_MENU_CUT => {
                    let sel = search_slice_chars(query, sel_lo, sel_hi);
                    if !sel.is_empty() {
                        ui.ctx().copy_text(sel);
                        *clipboard_has_text = true;
                        *query = search_replace_chars(query, sel_lo, sel_hi, "");
                        let new_range = egui::text_selection::CCursorRange::one(egui::text::CCursor::new(sel_lo));
                        ts.cursor.set_char_range(Some(new_range));
                        pending_cursor = Some(new_range);
                        // an edit command closes the current undo step (Qt: one undo per cut/paste/delete)
                        let mut u = ts.undoer();
                        u.feed_state(ui.input(|i| i.time), &(new_range, query.clone()));
                        u.add_undo(&(new_range, query.clone()));
                        ts.set_undoer(u);
                    }
                }
                SEARCH_MENU_COPY => {
                    let sel = search_slice_chars(query, sel_lo, sel_hi);
                    if !sel.is_empty() { ui.ctx().copy_text(sel); *clipboard_has_text = true; }
                }
                SEARCH_MENU_PASTE => {
                    let clip: Option<String> = if let Some(t) = clipboard_override { Some(t.to_string()) } else { arboard::Clipboard::new().ok().and_then(|mut c| c.get_text().ok()) };
                    if let Some(t) = clip {
                        let t: String = t.chars().map(|c| if c == '\n' || c == '\r' { ' ' } else { c }).collect();
                        if !t.is_empty() {
                            *query = search_replace_chars(query, sel_lo, sel_hi, &t);
                            let pos = sel_lo + t.chars().count();
                            let new_range = egui::text_selection::CCursorRange::one(egui::text::CCursor::new(pos));
                            ts.cursor.set_char_range(Some(new_range));
                            pending_cursor = Some(new_range);
                            let mut u = ts.undoer();
                            u.feed_state(ui.input(|i| i.time), &(new_range, query.clone()));
                            u.add_undo(&(new_range, query.clone()));
                            ts.set_undoer(u);
                            *clipboard_has_text = true;
                        }
                    }
                }
                SPIN_MENU_STEP_UP => { step = Some(true); }
                SPIN_MENU_STEP_DOWN => { step = Some(false); }
                SEARCH_MENU_DELETE => {
                    if sel_lo < sel_hi {
                        *query = search_replace_chars(query, sel_lo, sel_hi, "");
                        let new_range = egui::text_selection::CCursorRange::one(egui::text::CCursor::new(sel_lo));
                        ts.cursor.set_char_range(Some(new_range));
                        pending_cursor = Some(new_range);
                        let mut u = ts.undoer();
                        u.feed_state(ui.input(|i| i.time), &(new_range, query.clone()));
                        u.add_undo(&(new_range, query.clone()));
                        ts.set_undoer(u);
                    }
                }
                _ => {
                    let all = egui::text_selection::CCursorRange::two(egui::text::CCursor::new(0), egui::text::CCursor::new(n_chars));
                    ts.cursor.set_char_range(Some(all));
                    pending_cursor = Some(all);
                }
            }
            ts.store(ui.ctx(), field_id);
        }
        if let Some(rng) = pending_cursor { st.cursor_hold = Some(rng); }
        if close { st.menu = None; refocus = true; } else if let Some(m) = st.menu.as_mut() { m.active = active; }
    }
    EditCtxFrame { pending_cursor, refocus, step }
}

/// Phase 2, run AFTER the field's TextEdit: re-apply the held / menu-chosen cursor range to the TextEditState
/// and keep the field focused on the frames around an activating click (egui surrenders focus on the release
/// of a click outside the field — SurrenderFocusOn::Clicks — and an unfocused TextEdit collapses the selection
/// every frame and moves the caret on the next click). Records the field rect and its selection for tests.
pub fn edit_ctx_after_text_input(
    ui: &mut Ui,
    st: &mut EditCtxState,
    field_id: egui::Id,
    sr: Rect,
    query: &str,
    pending_cursor: Option<egui::text_selection::CCursorRange>,
    refocus: bool,
) {
    if let Some(rng) = pending_cursor.or(st.cursor_hold) {
        let mut ts = egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default();
        ts.cursor.set_char_range(Some(rng));
        ts.store(ui.ctx(), field_id);
        // after an activation (menu closed) re-assert focus on every held frame, including the release of the
        // activating click where egui surrendered it; a hold from opening the menu keeps focus off while open
        if pending_cursor.is_some() || refocus || st.menu.is_none() { ui.memory_mut(|m| m.request_focus(field_id)); }
        // while the menu is open the unfocused TextEdit collapses the selection every frame: keep re-applying
        // the held range until the menu has closed and the pointer is up
        if st.menu.is_none() && !ui.ctx().input(|i| i.pointer.any_down()) { st.cursor_hold = None; }
    }
    if refocus { ui.memory_mut(|m| m.request_focus(field_id)); }
    st.last_field = Some((field_id, sr));
    let ts_now = egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default();
    let n_now = query.chars().count();
    st.last_cursor = ts_now.cursor.char_range().map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n_now), r.end.0.min(n_now)) });
}

/// Phase 3: paint the popup. One foreground Area covers the whole window with a click-sensing transparent rect
/// (the QMenu mouse grab: widgets underneath neither hover nor get clicked while the menu is open) and the menu
/// itself is drawn at absolute window coordinates in the same Area.
pub fn edit_ctx_paint(ui: &mut Ui, st: &mut EditCtxState, field_id: egui::Id, query: &str, clipboard_has_text: bool) {
    if let Some(menu) = st.menu.clone() {
        let mr = ctx_menu_rect(&menu, ui.max_rect());
        let items = ctx_menu_item_rects(&menu, mr);
        let ts = egui::widgets::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default();
        let enabled = ctx_menu_enabled(&menu, query, &ts, clipboard_has_text, st.spin_spec.as_ref());
        let defs: &[(usize, f32, &str, usize, &str)] = if menu.read_only { &RO_MENU_ITEMS } else if menu.spin { &SPIN_MENU_ITEMS } else { &SEARCH_MENU_ITEMS };
        let seps: &[f32] = if menu.read_only { &[RO_MENU_SEPARATOR] } else if menu.spin { &SPIN_MENU_SEPARATORS } else { &SEARCH_MENU_SEPARATORS };
        let screen = ui.ctx().content_rect();
        egui::Area::new(field_id.with("edit_ctx_popup")).order(egui::Order::Foreground).fixed_pos(screen.min).show(ui.ctx(), |ui| {
            let _grab = ui.allocate_exact_size(screen.size(), egui::Sense::click());
            let wp = ui.painter();
            wp.rect_filled(mr, CornerRadius::same(8), SURFACE);
            wp.rect_stroke(mr, CornerRadius::same(8), Stroke::new(1.0, Color32::from_rgb(0xD0, 0xD5, 0xDD)), egui::StrokeKind::Inside);
            for &sy in seps.iter() {
                wp.rect_filled(Rect::from_min_size(pos2(mr.left() + 14.0, mr.top() + sy), vec2(132.0, 1.0)), CornerRadius::ZERO, Color32::from_rgb(0xEA, 0xEC, 0xF0));
            }
            for &(id, top, label, mnemonic, shortcut) in defs.iter() {
                let r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + top), vec2(148.0, 28.0));
                let is_enabled = enabled.contains(&id);
                let selected = menu.active == Some(id) && is_enabled;
                if selected { wp.rect_filled(r, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
                let ink = if !is_enabled { Color32::from_rgb(0x8E, 0x94, 0x9C) } else if selected { Color32::from_rgb(0x1D, 0x4E, 0xD8) } else { Color32::from_rgb(0x1D, 0x29, 0x39) };
                log_menu_item_text(wp, r.left() + 12.0, r.center().y, label, mnemonic, ink);
                if !shortcut.is_empty() { widgets::text(wp, pos2(r.right() - 28.0, r.center().y), Align2::RIGHT_CENTER, shortcut, theme::regular(13.3), ink); }
            }
        });
        st.last_menu = Some((mr, items));
    } else { st.last_menu = None; }
}


/// Track "the clipboard holds text" from the text-editing events egui emits for the focused field.
pub fn clipboard_mirror_scan(ui: &Ui, clipboard_has_text: &mut bool) {
    let mut seen = *clipboard_has_text;
    ui.ctx().input(|i| { for e in &i.events {
        match e {
            egui::Event::Paste(t) if !t.is_empty() => seen = true,
            egui::Event::Copy | egui::Event::Cut => seen = true,
            _ => {}
        }
    }});
    *clipboard_has_text = seen;
}

/// A running background 零点校验 (Python worker.tare on the serial thread): the device id and the channel on which
/// the thread sends back the moved EngineHandle together with the (ok, message) result of engine.tare_device.
pub struct DiagTareJob { pub device_id: String, pub rx: std::sync::mpsc::Receiver<(Option<crate::ui::state::EngineHandle>, (bool, String))> }

pub struct MainView {
    pub state: UiState,
    /// Background 零点校验 job in flight (None when idle); polled every frame by poll_diagnostics_tare.
    pub diag_tare_job: Option<DiagTareJob>,
    mark: Option<egui::TextureHandle>,
    booted: bool,
    icons_tex: Option<egui::TextureHandle>,
    scroll_table_y: f32,
    scroll_table_x: f32,
    pub(crate) scroll_log: f32,
    /// Log panel follow mode (Python LogPanel._follow, default true): pinned to the newest line until
    /// the user scrolls away from the tail; the 最新 pill resumes it.
    pub(crate) log_follow: bool,
    /// Log message text selection (QLabel#logMessage TextSelectableByMouse); None when nothing is selected.
    pub log_sel: Option<LogSelection>,
    /// True while the primary button is held after a press inside a log message (drag-select).
    pub log_sel_dragging: bool,
    /// Word-granular drag: the selection was started by a double-click (Qt word mode).
    pub log_sel_word: bool,
    /// Click counting of the last primary press inside a log message for the Qt triple-click block selection
    /// (press-time counter: 1 → 2 → 3 → 1 again; limits = egui InputOptions defaults 0.3 s / 6 px).
    pub log_click_time: f64,
    pub log_click_pos: Option<egui::Pos2>,
    pub log_click_count: u32,
    /// Selection bands painted on the last frame (tests).
    pub last_log_sel_rects: Vec<Rect>,
    /// Last text copied out of a message selection by Ctrl+C (test hook; the selection copy is silent).
    pub log_sel_copied: Option<String>,
    /// Open context menu of a log message label (None when closed).
    pub log_ctx_menu: Option<LogCtxMenu>,
    /// Menu rect + item pill rects painted on the last frame (tests).
    pub last_log_menu: Option<(Rect, Vec<(usize, Rect)>)>,
    /// Standard edit context menus (QLineEdit::createStandardContextMenu) of the log search field and the
    /// device search field: open popup, painted geometry, held cursor, saved press selection, click swallow.
    pub log_edit_ctx: EditCtxState,
    pub dev_edit_ctx: EditCtxState,
    /// Standard edit context menu state of the inline table cell editor (QLineEdit#cellEditor).
    pub cell_edit_ctx: EditCtxState,
    /// Standard edit context menu state of the inline manual setpoint input (QLineEdit#setpointInput, plain mode).
    pub setpoint_edit_ctx: EditCtxState,
    /// Mirror of "the clipboard holds text": updated when this app copies text, when a paste event arrives,
    /// and read from the system clipboard when an edit menu opens. Drives the Paste item's enabled state.
    pub clipboard_has_text: bool,
    /// Test hook: when set, Paste inserts this text (and enables the item) instead of touching the system clipboard.
    pub clipboard_override: Option<String>,
    scroll_cards: f32,
    /// Grab offset inside the log scrollbar thumb while dragging (None when idle).
    log_drag_offset: Option<f32>,
    /// Last painted geometry of the log scrollbar track (for tests).
    pub last_log_scroll_geom: Option<(Rect, f32, f32, f32)>,
    pub dialog: Dialog,
    pub dialog_state: DialogState,
    dialog_only: bool,
    /// main_window closeEvent: set after the user chose 确认退出 or a successful 自动归零并退出; the window close request
    /// is then allowed through (otherwise it is cancelled and the ExitConfirm dialog opens).
    pub exit_confirmed: bool,
    /// main_window._shutdown_daemon already ran for this window (the exit branch may paint more than once before
    /// the viewport closes; Python runs it once in closeEvent).
    pub daemon_shutdown_done: bool,
    /// UI zoom factor (high-DPI screens: 1.25 / 1.5); applied once in ensure_boot.
    pub ui_scale: f32,
    /// compact_settings.SettingsDialog._save 687–695: after a successful 显示 save that changed the UI scale the
    /// 「需要重启」 message box is shown on top of the still-open settings dialog (重启 / 稍后). While true the
    /// message box is modal: the scrim swallows every click outside its two buttons and Esc means 稍后.
    pub restart_prompt: bool,
    /// True once the user chose 重启 in that message box: run_gui spawns a fresh copy of this executable with the
    /// same arguments after the window closed and the instance lock was released (Python QProcess.startDetached).
    pub relaunch_requested: bool,
    /// Shared flag handed in by run_gui (None in tests / snapshot views): set to true together with
    /// relaunch_requested so the GUI entry point learns about the request after eframe::run_native returns.
    pub relaunch_signal: Option<std::sync::Arc<std::sync::atomic::AtomicBool>>,
    /// Last painted window rectangle: inner (width, height) and outer top-left (x, y) in logical points, read
    /// from egui's ViewportInfo every frame. save_layout_on_exit records it in cfg.ui_window_geometry.
    pub last_window_geometry: Option<(f32, f32, f32, f32)>,
    /// save_layout_on_exit already ran for this view (Python's _save_layout runs once from closeEvent).
    pub layout_saved_on_exit: bool,
    /// Explicit width of the right device column in logical px from the splitter (dragged, restored from a
    /// "rust:<px>" ui_splitter_state record, or set by a view toggle). None keeps the legacy right_frac layout.
    pub split_right_width: Option<f32>,
    /// True while the pointer hovers or drags the main splitter handle (painted #DBEAFE like the QSS :hover).
    pub splitter_hovered: bool,
    /// main_window._auto_list_for_height: the grid fell back to the list because two grid rows cannot fit;
    /// cleared by the automatic height recovery or by any deliberate view change (_set_view_mode(auto=False)).
    pub auto_list_for_height: bool,
    /// main_window._panel_view_timer (single-shot 140 ms → _check_panel_view_mode): when the next automatic view
    /// check is due. Armed by a view toggle (_adjust_panel_for_view → _schedule_panel_view_check), by the end of a
    /// splitter drag (_end_splitter_drag → _schedule_panel_view_check after the 120 ms settle) and by a window
    /// size change (resizeEvent). The first painted frame never arms it, so the measured first-launch layout
    /// (grid view + 52/48 balance) is kept — Python's first check sees the pre-balance 544 px panel.
    pub panel_view_check_at: Option<std::time::Instant>,
    /// main_window._splitter_settle (__init__ 881; 120 ms after the last splitter movement → _end_splitter_drag).
    pub splitter_settle_at: Option<std::time::Instant>,
    /// Window size of the previous painted frame; a later change schedules the automatic view check (resizeEvent).
    pub(crate) auto_view_window: Option<(f32, f32)>,
    /// When the main layout was painted for the first time: window-size changes within the first 600 ms are the
    /// startup settle (egui applies the configured zoom factor on the frame after the first paint, which changes
    /// the point-size of the same window) and are recorded without arming the view check.
    pub(crate) auto_view_first_paint_at: Option<std::time::Instant>,
    /// Windows chrome pass state (taskbar icon + DWM transitions; see apply_platform_chrome).
    platform_chrome_at: Option<std::time::Instant>,
    platform_chrome_passes: u8,
    platform_chrome_done: bool,
    /// main_window.__init__'s `_later(250, self.connect_clicked)` for a real profile whose wiring was confirmed
    /// by a scan (cfg.ui_scan_confirmed with devices): run_gui arms this deadline; paint fires connect_real()
    /// when it passes, even while the splash is still on screen.
    pub startup_connect_at: Option<std::time::Instant>,
    /// app.py 530–537 → main_window._recovered_run: the previous run left session.running behind. run_gui sets
    /// this from mark_session_running(); the first visible paint schedules main_window._announce_recovery
    /// (800–809, showEvent's _later(1200, self._announce_recovery)): WARN + 8 s warn toast, exactly once.
    pub recovered_run: bool,
    /// Deadline of the delayed recovery announcement (None before the first visible frame / after it fired).
    pub recovery_announce_at: Option<std::time::Instant>,
    /// Startup splash (600x400 surface, painted until this instant).
    pub splash_until: Option<std::time::Instant>,
    pub splash_total_ms: u64,
    pub splash_progress_override: Option<u32>,
    pub splash_status_override: Option<String>,
    /// Transient confirmation card docked above the status strip (see components.py Toast).
    pub toast: Option<ToastState>,
    /// Deadlines of control-port small-step auto-zeros (Python QTimer.singleShot in _run_control_step).
    /// When a deadline passes, control_auto_zero logs 「控制口：{label} 自动归零。」 and submits "0" through the
    /// same manual-setpoint path the card editor uses.
    pub control_zero_at: Vec<(String, std::time::Instant)>,
    /// State of the scan-devices dialog (worker, rows, ticks).
    pub scan: crate::ui::scan_dialog::ScanState,
    /// Excel import preview dialog working state (dialogs.ExcelImportDialog).
    pub import: crate::ui::import_dialog::ImportState,
    /// Inline editor of one source-table cell (double-click on the cell).
    pub cell_edit: Option<CellEditor>,
    /// Pending 'apply current condition' scheduled by a double-click on a non-editable cell
    /// (main_window._later(470|220, self.apply_current)).
    pub pending_apply_at: Option<std::time::Instant>,
    /// Running row-marker slide animation (main_window._slide_row_indicator, 120+170+140 ms).
    pub row_indicator_slide: Option<RowIndicatorSlide>,
    /// Running re-apply ripple in the marker gutter (main_window._pulse_row_indicator / IndicatorRipple, 520 ms).
    pub row_indicator_ripple: Option<RowIndicatorRipple>,
    /// Selection before the latest click moved it (Python _indicator_prev_row: the marker's origin).
    pub select_prev: Option<usize>,
    /// “该列是公式” prompt shown when pending edits hit formula cells while linked.
    pub formula_prompt: Option<FormulaPrompt>,
    /// Hover ring progress of every device card (device_card.CardBorder hover animation).
    pub card_rings: crate::ui::card_ring::CardRings,
    /// Device id + rect of every card rect computed on the last frame (layout / hover tests).
    pub last_card_rects: Vec<(String, Rect)>,
    /// Painted geometry of the main regions (updated on every paint; read by layout tests).
    pub last_layout: MainLayout,
    /// Degraded daemon glyph blink (port of StatusStrip._daemon_timer): the instant the link
    /// became degraded (blink phase starts red) and the link state seen on the previous paint.
    pub(crate) blink_start: std::time::Instant,
    pub(crate) blink_link: Option<crate::ui::state::LinkState>,
    /// Test hook: pins the degraded-blink phase (milliseconds since entering degraded).
    pub(crate) blink_override_ms: Option<u64>,
    /// Test override for the card link-bar pulse clock (elapsed ms since the card started connecting).
    pub(crate) link_pulse_override_ms: Option<u64>,
    /// When each device card entered the connecting state (CardBorder._pulse animation start).
    pub(crate) link_pulse_start: std::collections::BTreeMap<String, std::time::Instant>,
    /// Open gas picker popup of a card header (None when closed).
    pub gas_menu: Option<GasMenu>,
    /// Device id + gas button rect painted on the last frame (popup anchor / tests).
    pub last_gas_rects: Vec<(String, Rect)>,
    /// View-toggle button rect painted on the last frame in the device-panel header (tests: enabled/disabled clicks).
    pub last_grid_rect: Option<Rect>,
    /// Toolbar items painted on the last frame: (label, enabled) in `_build_toolbar` order (tests for _update_actions
    /// enablement without painting pixel probes).
    pub last_toolbar_enabled: Vec<(String, bool)>,
    /// Action-bar buttons (上一工况/下一工况/应用/自动步进/全部归零) painted on the last frame: rect and enabled flag
    /// (tests for _update_actions enablement and real pointer clicks on the buttons).
    pub last_action_rects: Vec<(String, Rect)>,
    pub last_action_enabled: Vec<(String, bool)>,
    /// Geometry of the gas popup painted on the last frame (tests).
    pub last_gas_menu_rect: Option<Rect>,
    /// Source-column pick mode (main_window._source_pick_device_id): the card whose source_btn is checked,
    /// or None. Esc / a second click on the checked button / a completed pick leave the mode.
    pub source_pick: Option<String>,
    /// Device id + 20x20 source-button hit rect painted on the last frame (tests).
    pub last_source_rects: Vec<(String, Rect)>,
    /// Column letter + clipped header rect painted on the last frame of the workbook table (tests).
    pub last_header_rects: Vec<(String, Rect)>,
    /// Header label of each column recorded in last_header_rects (same order; _on_header_clicked uses it as header).
    pub last_header_labels: Vec<String>,
    /// Table area of the condition table on the last frame (header band top .. rows bottom, band left .. body right):
    /// the region where a source-button drag is dropped (_column_at_global).
    pub last_pick_area: Option<Rect>,
    /// A drag from a card's source button is in progress (_source_drag_active): pick mode began on drag start.
    pub source_drag_active: bool,
    /// Open right-click menu of a source button (device_card._source_menu).
    pub source_menu: Option<SourceMenu>,
    /// Geometry of the source context menu painted on the last frame (tests).
    pub last_source_menu_rect: Option<Rect>,
    /// SpotlightOverlay (main_window._show_spotlight): when the 130 ms fade-in started (None = overlay hidden).
    pub spotlight_start: Option<std::time::Instant>,
    /// Test hook: freeze the spotlight fade at this many ms (like link_pulse_override_ms).
    pub spotlight_override_ms: Option<u64>,
    /// The hole the spotlight leaves undimmed on the last frame: the workbook panel + table (tests).
    pub last_spotlight_hole: Option<Rect>,
    /// Active card reorder drag (device_card.DragHandle → card_board.eventFilter), None at rest.
    pub card_drag: Option<CardDrag>,
    /// Geometry of the board recorded each frame while painting the cards (used by update_card_drag).
    pub card_drag_geom: CardDragGeom,
    /// 18×18 drag-grip rects painted on the last frame (tests: hover / press positions).
    pub last_drag_handle_rects: Vec<(String, Rect)>,
    /// Running reorder glide (card_board._animate_cards), None when cards rest in their layout slots.
    pub card_anim: Option<CardAnim>,
    /// Test hook: freezes the reorder glide at this many ms after it started (145 ms = finished).
    pub card_anim_override_ms: Option<u64>,
    /// Test hook: fixes the clock the reorder hysteresis reads (None = Instant::now()).
    pub card_drag_clock_override: Option<std::time::Instant>,
    /// Rect each card was painted at on the last frame (layout slot + reorder glide + drag follow), tests.
    pub last_card_paint_rects: Vec<(String, Rect)>,
    /// Filter chip rects of the log panel header on the last frame (tests: chip colours / click targets).
    pub last_log_chip_rects: Vec<(LogFilter, Rect)>,
    /// Toolbar button rects on the last frame in paint order (tests: geometry / hover / pressed states).
    pub last_toolbar_rects: Vec<(String, Rect)>,
    /// Open CleanCombo dropdown: Some(combo index 0..=2) while a filter popup is shown.
    pub filter_open: Option<usize>,
    /// Scroll offset (px) of the open filter popup list (0 ..= (items−8)·28 when more than 8 items).
    pub filter_scroll: f32,
    /// While the popup scrollbar handle is being dragged: grab offset (px) inside the handle; None otherwise.
    pub filter_scroll_drag: Option<f32>,
    /// Clear (×) button rect of the device search field on the last frame; None while the field is empty.
    pub last_dev_search_clear: Option<Rect>,
    /// Highlighted item inside the open filter popup (pointer hover or keyboard Up/Down).
    pub filter_hover: Option<usize>,
    /// Filter field rects drawn on the last frame: (combo index, rect); hidden combos are absent.
    pub last_filter_fields: Vec<(usize, Rect)>,
    /// Open filter popup on the last frame: (combo index, popup rect, [(item index, row rect)]).
    pub last_filter_popup: Option<(usize, Rect, Vec<(usize, Rect)>)>,
    /// Wrapped-line cache for log rows: (hash of display text, wrap width bits) → line count.
    log_wrap_cache: std::collections::HashMap<(u64, u32), u32>,
    /// Log row rects painted on the last frame: (filtered entry index, rect, wrapped line count), tests.
    pub last_log_row_rects: Vec<(usize, Rect, u32)>,
    /// Inline manual-setpoint editor on a device card (device_card.SetpointEditor in plain mode):
    /// Some((device id, text buffer)) while the operator is typing a new setpoint into a card.
    pub manual_edit: Option<(String, String)>,
    /// Focus the inline setpoint editor on its first painted frame.
    pub(crate) manual_focus_pending: bool,
    /// Grid-tile observation dials (port of device_card.FlowGauge), keyed by device id.
    pub gauges: std::collections::BTreeMap<String, crate::ui::flow_gauge::FlowGauge>,
    /// Observation-window half width per device (port of DeviceCard._window_half).
    pub gauge_window_half: std::collections::BTreeMap<String, f64>,
    /// Last time the 40 ms dial ticks were applied.
    gauge_tick_at: Option<std::time::Instant>,
    /// Full-scale manometers at the right of the grid tiles (port of device_card.MiniGauge).
    pub minis: std::collections::BTreeMap<String, crate::ui::mini_gauge::MiniGauge>,
    /// Last time the 16 ms spring ticks were applied.
    mini_tick_at: Option<std::time::Instant>,
}

/// Painted geometry of the main regions of the window.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MainLayout { pub window: Rect, pub toolbar: Rect, pub workbook: Rect, pub logs: Rect, pub devices: Rect, pub status: Rect }
impl Default for MainLayout {
    fn default() -> Self { Self { window: Rect::NOTHING, toolbar: Rect::NOTHING, workbook: Rect::NOTHING, logs: Rect::NOTHING, devices: Rect::NOTHING, status: Rect::NOTHING } }
}

/// Outcome error of the settings save arms (SaveSerial / SaveSafety / SaveDisplay / SaveExcel / SaveSettings): the
/// message for the WARN log and the footer (unchanged wording — validate_config errors joined by 「；」) plus, for
/// validate_config, the individual errors so the modal message box can list the first 10 one per line.
#[derive(Clone, Debug)]
pub(crate) struct SettingsSaveError {
    pub msg: String,
    pub validate_errors: Option<Vec<String>>,
}
impl SettingsSaveError {
    /// A refusal raised before validate_config: a draft range check or a collect-time parse failure.
    pub fn input(msg: impl Into<String>) -> Self { Self { msg: msg.into(), validate_errors: None } }
    /// validate_config errors (compact_settings 679 joins the first 10 with newlines for QMessageBox.critical).
    pub fn from_validate(errors: Vec<String>) -> Self { let msg = errors.join("；"); Self { msg, validate_errors: Some(errors) } }
    /// compact_settings.SettingsDialog._save 672–680: the QMessageBox.critical title + body lines.
    ///   try: new = self._collect()
    ///   except Exception as exc: QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}"); return False
    ///   errors, _ = validate_config(new)
    ///   if errors: QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10])); return False
    pub fn prompt(&self) -> (String, Vec<String>) { settings_failure_prompt(&self.msg, self.validate_errors.as_deref()) }
}
impl From<String> for SettingsSaveError { fn from(s: String) -> Self { Self::input(s) } }
impl From<&str> for SettingsSaveError { fn from(s: &str) -> Self { Self::input(s) } }
/// Title + body lines of the QMessageBox.critical a refused settings save opens: draft errors whose text says a typed
/// value is not a readable number (「…不是有效数字…」) play the _collect exception (「设置错误」 / 「无法读取输入：…」);
/// validate_config errors become 「设置校验失败」 with the first 10 errors as separate lines; every other refusal
/// (range checks) is the validation box with the single message as its only line.
pub(crate) fn settings_failure_prompt(msg: &str, validate_errors: Option<&[String]>) -> (String, Vec<String>) {
    if let Some(errs) = validate_errors {
        ("设置校验失败".into(), errs.iter().take(10).cloned().collect())
    } else if msg.contains("不是有效数字") {
        ("设置错误".into(), vec![format!("无法读取输入：{msg}")])
    } else {
        ("设置校验失败".into(), vec![msg.to_string()])
    }
}

/// Port of theme.py dim_color: desaturate (s × (1 − amount·0.55)) and darken (v × (1 − amount·0.28)) in HSV.
pub fn dim_color(c: Color32, amount: f32) -> Color32 {
    let (r, g, b) = (c.r() as f32 / 255.0, c.g() as f32 / 255.0, c.b() as f32 / 255.0);
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    let v = max;
    let d = max - min;
    let s = if max <= 0.0 { 0.0 } else { d / max };
    let mut h = if d <= 0.0 { 0.0 } else if max == r { ((g - b) / d).rem_euclid(6.0) } else if max == g { (b - r) / d + 2.0 } else { (r - g) / d + 4.0 };
    if h < 0.0 { h += 6.0; }
    let h6 = h; // 0..6
    let s2 = (s * (1.0 - amount * 0.55)).clamp(0.0, 1.0);
    let v2 = (v * (1.0 - amount * 0.28)).clamp(0.0, 1.0);
    let sector = h6.floor();
    let f = h6 - sector;
    let p = v2 * (1.0 - s2);
    let q = v2 * (1.0 - s2 * f);
    let t = v2 * (1.0 - s2 * (1.0 - f));
    let (rr, gg, bb) = match (sector as i32).rem_euclid(6) {
        0 => (v2, t, p), 1 => (q, v2, p), 2 => (p, v2, t), 3 => (p, q, v2), 4 => (t, p, v2), _ => (v2, p, q),
    };
    Color32::from_rgb((rr * 255.0).round() as u8, (gg * 255.0).round() as u8, (bb * 255.0).round() as u8)
}

/// Grid tile alert line (device_card._update_grid): one short line only. A deviation line
/// wins; other alarms may show; a supply-only warning never fits a tile and stays in tooltip/log.
pub fn grid_alert(st: &alicat_core::view_state::CardState) -> Option<(String, StripTone)> {
    if st.alarms.is_empty() { return None; }
    let deviation = st.alarms.iter().find(|a| a.starts_with("流量偏差"));
    let others = st.alarms.iter().find(|a| !a.starts_with("流量偏差") && !a.starts_with("疑似供气异常"));
    let line = deviation.or(others)?.clone();
    let tone = if st.status_tone == "error" { StripTone::Error } else { StripTone::Warn };
    Some((line, tone))
}

/// Grid tile status badge: like online_badge, but an offline tile shows its muted status too
/// (the list layout keeps its own 离线/只读 pill instead).
pub fn grid_badge(st: &alicat_core::view_state::CardState) -> Option<(String, Color32, Color32)> {
    if st.online { return online_badge(st); }
    let text = if st.status_text.is_empty() { "离线".to_string() } else { st.status_text.clone() };
    Some((text, Color32::from_rgb(0xF2, 0xF4, 0xF7), Color32::from_rgb(0x47, 0x54, 0x67)))
}

/// Gauge ink of a grid tile (device_card.FlowGauge.tone_color): error -> red, warn -> amber,
/// otherwise the device colour.
pub fn gauge_tone_color(tone: &str, device_color: Color32) -> Color32 {
    match tone {
        "error" => Color32::from_rgb(0xC0, 0x32, 0x2F),
        "warn" => Color32::from_rgb(0xB5, 0x47, 0x08),
        _ => device_color,
    }
}

/// Colour and position of the reading against its set-point (port of device_card._flow_visual).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct FlowVisual { pub color: Color32, pub af: f32, pub sf: f32, pub label: &'static str, pub perfect: bool, pub alarm: bool }

/// Perfect -> device colour; deviating -> dimmed device colour; alarm / over range -> red; no data -> grey.
pub fn flow_visual(actual: Option<f64>, setpoint: Option<f64>, full_scale: f64, tolerance_pct: f64, device_color: Color32) -> FlowVisual {
    let gray = Color32::from_rgb(0x98, 0xA2, 0xB3);
    let red = Color32::from_rgb(0xC0, 0x32, 0x2F);
    let (Some(actual), Some(setpoint)) = (actual, setpoint) else { return FlowVisual { color: gray, af: 0.0, sf: 0.0, label: "无数据", perfect: false, alarm: false } };
    if full_scale <= 0.0 { return FlowVisual { color: gray, af: 0.0, sf: 0.0, label: "无数据", perfect: false, alarm: false } };
    let af = (actual / full_scale).clamp(0.0, 1.0) as f32;
    let sf = (setpoint / full_scale).clamp(0.0, 1.0) as f32;
    let error = (actual - setpoint).abs();
    let band = (setpoint.abs() * tolerance_pct / 100.0).max(full_scale * 0.005);
    let wide = (setpoint.abs() * (tolerance_pct * 2.0).max(8.0) / 100.0).max(full_scale * 0.02);
    if actual > full_scale { return FlowVisual { color: red, af, sf, label: "超出满量程", perfect: false, alarm: true }; }
    if error <= band { return FlowVisual { color: device_color, af, sf, label: "完美", perfect: true, alarm: false }; }
    if error <= wide { return FlowVisual { color: dim_color(device_color, 0.42), af, sf, label: "有偏差", perfect: false, alarm: false }; }
    FlowVisual { color: red, af, sf, label: "告警", perfect: false, alarm: true }
}

/// Tone of the list card's reserved bottom strip.
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum StripTone { Info, Warn, Error }

/// Runtime inputs for a card's view state: settle phase, recent flow samples and the supply warning.
#[derive(Clone, Copy, Default)]
pub struct CardInputs<'a> { pub settle: &'a str, pub recent: &'a [Option<f64>], pub supply_warning: Option<&'a alicat_core::supply::SupplyWarning> }

fn card_view_state(snap: &DeviceSnapshot, device: &alicat_core::model::DeviceConfig, inp: &CardInputs, tolerance_pct: f64) -> alicat_core::view_state::CardState {
    // device_card.DeviceCard.update_snapshot passes self.tolerance_pct (built from cfg.ui_gauge_tolerance_pct by
    // main_window._make_card) to build_device_view_state: the tolerance decides deviation alarms, status tone,
    // settle convergence and the 流量偏差 text, so it must come from the config, not the 2.0 default.
    alicat_core::view_state::build_card_state(device, Some(snap), tolerance_pct, inp.settle, inp.recent, inp.supply_warning)
}

/// The list card's bottom strip: alarms (device fault, comm error, flow deviation) win; when
/// there is no alarm the derived physics line of a flowing meter (with running-point warnings
/// prefixed) goes there, like device_card.py's reserved alert strip.
pub fn card_strip_with_tolerance(snap: &DeviceSnapshot, device: &alicat_core::model::DeviceConfig, inp: &CardInputs, tolerance_pct: f64) -> Option<(String, StripTone)> {
    let st = card_view_state(snap, device, inp, tolerance_pct);
    if !st.alarms.is_empty() {
        let tone = if st.status_tone == "error" { StripTone::Error } else { StripTone::Warn };
        return Some((st.alarms.join(" · "), tone));
    }
    if st.physics_hint.is_empty() { return None; }
    Some((st.physics_hint, if st.physics_warning { StripTone::Warn } else { StripTone::Info }))
}

/// Legacy default-tolerance wrapper (tests / idle callers without a config); the painted cards call
/// card_strip_with_tolerance with cfg.ui_gauge_tolerance_pct.
pub fn card_strip_with(snap: &DeviceSnapshot, device: &alicat_core::model::DeviceConfig, inp: &CardInputs) -> Option<(String, StripTone)> {
    card_strip_with_tolerance(snap, device, inp, alicat_core::view_state::DEFAULT_TOLERANCE_PCT)
}

/// Strip with no runtime inputs (idle tracker, no history, no supply warning).
pub fn card_strip(snap: &DeviceSnapshot, device: Option<&alicat_core::model::DeviceConfig>) -> Option<(String, StripTone)> {
    let device = device?;
    card_strip_with(snap, device, &CardInputs::default())
}

/// Text only part of the strip when no alarm is present: the physics hint of a flowing meter.
/// Returns (text, is_warning); None when the device is offline or not flowing.
pub fn card_strip_hint(snap: &DeviceSnapshot, device: Option<&alicat_core::model::DeviceConfig>) -> Option<(String, bool)> {
    let device = device?;
    let st = card_view_state(snap, device, &CardInputs::default(), alicat_core::view_state::DEFAULT_TOLERANCE_PCT);
    if st.physics_hint.is_empty() { None } else { Some((st.physics_hint, st.physics_warning)) }
}

/// Text of the status pill shown on an online list card, with its (background, foreground) colours:
/// error -> 告警 (red), warn -> 异常 (amber, hidden while 调整中), muted/connecting -> status_text.
/// Returns None for the healthy "ok" tone (no pill is shown then).
pub fn online_badge(st: &alicat_core::view_state::CardState) -> Option<(String, Color32, Color32)> {
    if !st.online { return None; }
    match st.status_tone {
        "error" => Some(("告警".into(), Color32::from_rgb(0xFE, 0xEC, 0xEC), Color32::from_rgb(0xC0, 0x32, 0x2F))),
        "warn" => {
            if st.status_text.starts_with("调整中") { None }
            else { Some(("异常".into(), Color32::from_rgb(0xFE, 0xF3, 0xE2), Color32::from_rgb(0xB5, 0x47, 0x08))) }
        }
        "connecting" => Some((if st.status_text.is_empty() { "重连中".into() } else { st.status_text.clone() }, Color32::from_rgb(0xEF, 0xF4, 0xFF), Color32::from_rgb(0x1D, 0x4E, 0xD8))),
        "muted" => Some((if st.status_text.is_empty() { "离线".into() } else { st.status_text.clone() }, Color32::from_rgb(0xF2, 0xF4, 0xF7), Color32::from_rgb(0x47, 0x54, 0x67))),
        _ => None,
    }
}

/// A transient toast message: dark pill above the status strip with a tone-coloured icon.
#[derive(Clone, Debug)]
pub struct ToastState { pub text: String, pub tone: String, pub until: std::time::Instant, pub hold_ms: u64 }

/// Geometry of the toast card: centred horizontally (min 22px from the edges) and docked
/// 68px above the bottom edge, exactly like components.py Toast._reposition (margin 22, bottom 68).
pub fn toast_rect(window_w: f32, window_h: f32, toast_w: f32, toast_h: f32) -> Rect {
    let x = ((window_w - toast_w) / 2.0).max(22.0);
    let y = (window_h - toast_h - 68.0).max(22.0);
    Rect::from_min_size(pos2(x, y), vec2(toast_w, toast_h))
}

/// Consecutive runs of conditions that share a sheet: (sheet name, first index, last index).
pub fn sheet_groups(conditions: &[alicat_core::model::Condition]) -> Vec<(String, usize, usize)> {
    let mut groups: Vec<(String, usize, usize)> = Vec::new();
    for (i, c) in conditions.iter().enumerate() {
        match groups.last_mut() {
            Some(last) if last.0 == c.sheet => { last.2 = i; }
            _ => groups.push((c.sheet.clone(), i, i)),
        }
    }
    groups
}

/// device_card.CardBorder link bar pulse (QPropertyAnimation b"pulse", 900 ms, InOutSine, loop -1):
/// while a card is connecting the side bar is the device colour with alpha int(70 + 170 * pulse);
/// offline cards use #CBD5E1 and online cards the device colour at full alpha.
pub const LINK_PULSE_MS: u64 = 900;

/// Pulse value 0..1 of the loop at `elapsed_ms` since the card entered the connecting state
/// (Qt InOutSine easing of t = (elapsed mod 900) / 900: (1 - cos(pi t)) / 2).
pub fn link_pulse_value(elapsed_ms: u64) -> f32 {
    let t = (elapsed_ms % LINK_PULSE_MS) as f32 / LINK_PULSE_MS as f32;
    0.5 * (1.0 - (std::f32::consts::PI * t).cos())
}

/// CardBorder._paint_link_bar alpha while connecting: int(70 + 170 * pulse).
pub fn link_bar_alpha(pulse: f32) -> u8 { (70.0 + 170.0 * pulse.clamp(0.0, 1.0)).round() as u8 }

/// The sheet rail (mini-map) only appears when the workbook has more than one distinct sheet.
pub fn sheet_rail_visible(conditions: &[alicat_core::model::Condition]) -> bool {
    let mut first: Option<&str> = None;
    for c in conditions {
        match first { None => first = Some(c.sheet.as_str()), Some(s) if s != c.sheet => return true, _ => {} }
    }
    false
}

/// Vertical centre offsets (relative to the rail top) of the short bars, one per group.
/// Mirrors ui/sheet_rail.py: gap 9, bar height 3, step 12, whole stack centred in the rail.
pub fn rail_bar_centers(height: f32, count: usize) -> Vec<f32> {
    if count == 0 { return Vec::new(); }
    let gap = 9.0_f32; let step = 3.0 + gap;
    let total = count as f32 * step - gap;
    let top = (height - total) / 2.0;
    (0..count).map(|order| top + order as f32 * step + 1.5).collect()
}

/// Which bar is under a y coordinate (relative to the rail top)? Within 7px of a bar centre.
pub fn rail_hit_index(y_rel: f32, height: f32, count: usize) -> Option<usize> {
    rail_bar_centers(height, count).iter().position(|c| (y_rel - *c).abs() <= 7.0)
}

/// Map a pointer drag on the log scrollbar to a scroll offset (0..=max_scroll).
/// pointer_y is the current pointer position, track_top/body_h define the track, thumb_h the thumb,
/// grab the offset inside the thumb where the drag started.
pub fn scroll_from_thumb_drag(pointer_y: f32, track_top: f32, body_h: f32, thumb_h: f32, grab: f32, max_scroll: f32) -> f32 {
    let travel = (body_h - thumb_h).max(1.0);
    let top = pointer_y - grab;
    let frac = ((top - track_top) / travel).clamp(0.0, 1.0);
    (frac * max_scroll.max(0.0)).clamp(0.0, max_scroll.max(0.0))
}

fn fmt_value(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::String(s) => s.split_whitespace().collect::<Vec<_>>().join(" "),
        Value::Number(n) => {
            if let Some(i) = n.as_i64() { return i.to_string(); }
            let f = n.as_f64().unwrap_or(0.0);
            if (f - f.round()).abs() < 1e-9 { return format!("{}", f.round() as i64); }
            let s = format!("{f:.6}");
            s.trim_end_matches('0').trim_end_matches('.').to_string()
        }
        Value::Bool(b) => if *b { "TRUE".into() } else { "FALSE".into() },
        other => other.to_string(),
    }
}

fn fmt_num(v: Option<f64>, decimals: usize) -> String {
    match v { Some(x) if x.is_finite() => format!("{x:.decimals$}"), _ => "—".to_string() }
}

fn nameplate_detail(label: &str, gas: &str) -> String {
    let label = label.trim();
    if label.is_empty() { return String::new(); }
    if !gas.is_empty() {
        if label.to_lowercase().starts_with(&gas.to_lowercase()) {
            let rest = label[gas.len()..].trim_start_matches(|c: char| c == ' ' || c == '·' || c == '-' || c == '–' || c == '—' || c == ':' || c == ' ').trim_matches(|c: char| c == ' ' || c == '·');
            if !rest.is_empty() { return rest.to_string(); }
        }
    }
    label.to_string()
}

/// Qt DeviceCellDelegate.createEditor / updateEditorGeometry for the inline table cell editor (table_delegate.py):
/// the real conditions table centres every column (main_window: item.setTextAlignment(Qt.AlignCenter)), so the
/// editor sits at rect.left()+2; height = setFixedHeight(max(22, visualRect.height()-3)) = max(22, row_h-4) with
/// y = rect.top()+1; width = min(max(96, sizeHint=143), max(96, visualRect.width()-4)) = min(143, max(96, col_w-5)).
/// Numbers verified with an offscreen PySide6 probe of the real delegate: colW 200 / rowH 34 → 143×30, colW 80 /
/// rowH 34 → 96×30, colW 120 / rowH 28 → 115×24 (the right-aligned probe case sits at rect.right()-width-2; the
/// real table never right-aligns cells).
pub fn cell_editor_rect(col_left: f32, col_w: f32, row_top: f32, row_h: f32) -> Rect {
    let w = (col_w - 5.0).max(96.0).min(143.0);
    let h = (row_h - 4.0).max(22.0);
    Rect::from_min_size(pos2(col_left + 2.0, row_top + 1.0), vec2(w, h))
}

/// main_window._link_config_changed: true when a configuration edit touches the live serial link — the port
/// list (id, port, baud, vid, pid, serial number) or the device list (id, enabled, port_id, unit_id). Display
/// labels, gases, units, safety limits, scale/offset/blank mappings can change without dropping a connection.
fn link_config_changed(before: &alicat_core::model::AppConfig, after: &alicat_core::model::AppConfig) -> bool {
    let ports = |cfg: &alicat_core::model::AppConfig| -> Vec<(String, String, i64, String, String, String)> {
        let mut v: Vec<_> = cfg.ports.iter().map(|p| (p.id.clone(), p.port.clone(), p.baud, p.vid.clone(), p.pid.clone(), p.serial_number.clone())).collect();
        v.sort(); v
    };
    let devices = |cfg: &alicat_core::model::AppConfig| -> Vec<(String, bool, String, String)> {
        let mut v: Vec<_> = cfg.devices.iter().map(|d| (d.id.clone(), d.enabled, d.port_id.clone(), d.unit_id.clone())).collect();
        v.sort(); v
    };
    ports(before) != ports(after) || devices(before) != devices(after)
}
impl MainView {
    pub fn new(mut state: UiState) -> Self {
        // main_window._build_ui 894: self._rebuild_cards() → _make_card logs the unit declaration lines once at
        // window construction (the mappings come from the loaded config).
        state.log_card_unit_declarations();
        Self { startup_connect_at: None, recovered_run: false, recovery_announce_at: None, control_zero_at: Vec::new(), diag_tare_job: None, last_grid_rect: None, last_toolbar_enabled: Vec::new(), last_action_rects: Vec::new(), last_action_enabled: Vec::new(), state, exit_confirmed: false, daemon_shutdown_done: false, mark: None, booted: false, icons_tex: None, scroll_table_y: 0.0, scroll_table_x: 0.0, scroll_log: 0.0, log_follow: true, log_sel: None, log_sel_dragging: false, log_sel_word: false, log_click_time: 0.0, log_click_pos: None, log_click_count: 0, last_log_sel_rects: Vec::new(), log_sel_copied: None, log_ctx_menu: None, last_log_menu: None, log_edit_ctx: EditCtxState::default(), dev_edit_ctx: EditCtxState::default(), cell_edit_ctx: EditCtxState::default(), setpoint_edit_ctx: EditCtxState::default(), clipboard_has_text: false, clipboard_override: None, link_pulse_override_ms: None, link_pulse_start: std::collections::BTreeMap::new(), gas_menu: None, last_gas_rects: Vec::new(), last_gas_menu_rect: None, source_pick: None, last_source_rects: Vec::new(), last_header_rects: Vec::new(), last_header_labels: Vec::new(), last_pick_area: None, source_drag_active: false, source_menu: None, last_source_menu_rect: None, spotlight_start: None, spotlight_override_ms: None, last_spotlight_hole: None, card_drag: None, card_drag_geom: CardDragGeom::default(), last_drag_handle_rects: Vec::new(), card_anim: None, card_anim_override_ms: None, card_drag_clock_override: None, last_card_paint_rects: Vec::new(), last_log_chip_rects: Vec::new(), last_toolbar_rects: Vec::new(), filter_open: None, filter_hover: None, filter_scroll: 0.0, filter_scroll_drag: None, last_dev_search_clear: None, last_filter_fields: Vec::new(), last_filter_popup: None, log_wrap_cache: std::collections::HashMap::new(), last_log_row_rects: Vec::new(), manual_edit: None, manual_focus_pending: false, scroll_cards: 0.0, log_drag_offset: None, last_log_scroll_geom: None, toast: None, scan: crate::ui::scan_dialog::ScanState::default(), import: crate::ui::import_dialog::ImportState::default(), last_layout: MainLayout::default(), cell_edit: None, formula_prompt: None, pending_apply_at: None, select_prev: None, row_indicator_slide: None, row_indicator_ripple: None, card_rings: Default::default(), last_card_rects: Vec::new(), dialog: Dialog::None, dialog_state: DialogState::default(), dialog_only: false, ui_scale: 1.0, restart_prompt: false, relaunch_requested: false, relaunch_signal: None, last_window_geometry: None, layout_saved_on_exit: false, split_right_width: None, splitter_hovered: false, auto_list_for_height: false, panel_view_check_at: None, splitter_settle_at: None, auto_view_window: None, auto_view_first_paint_at: None, platform_chrome_at: None, platform_chrome_passes: 0, platform_chrome_done: false, splash_until: None, splash_total_ms: 1300, splash_progress_override: None, splash_status_override: None, blink_start: std::time::Instant::now(), blink_link: None, blink_override_ms: None, gauges: Default::default(), gauge_window_half: Default::default(), gauge_tick_at: None, minis: Default::default(), mini_tick_at: None }
    }

    /// View holding only one dialog at full window size (used for reference-sized snapshots).
    pub fn dialog_only(state: UiState, dialog: Dialog) -> Self {
        let mut view = Self::new(state);
        view.dialog = dialog;
        view.dialog_only = true;
        if let Dialog::Device(i) = dialog { view.dialog_state.device_tab = i; }
        view
    }

    /// Native Windows file picker (rfd / IFileOpenDialog) for 打开 Excel / 重新加载 without a path: the
    /// chosen file goes straight into the import preview dialog (dialogs.ExcelImportDialog).
    pub(crate) fn pick_excel(&mut self) {
        let current = if !self.state.workbook_path.is_empty() { self.state.workbook_path.clone() } else { self.state.cfg.excel.path.clone() };
        let start_dir = {
            let p = std::path::Path::new(&current);
            let dir = if p.is_dir() { Some(p.to_path_buf()) } else { p.parent().map(|d| d.to_path_buf()) };
            dir.filter(|d| d.is_dir())
        };
        let mut dialog = rfd::FileDialog::new()
            .set_title("选择 Excel 工况表")
            .add_filter("Excel 工况表", &["xlsx", "xlsm", "xls"])
            .add_filter("所有文件", &["*" ]);
        if let Some(dir) = start_dir { dialog = dialog.set_directory(dir); }
        match dialog.pick_file() {
            Some(path) => { let text = path.to_string_lossy().to_string(); self.open_import_dialog(&text); }
            None => { self.state.push_log("INFO", "打开 Excel：已取消选择".into()); }
        }
    }

    /// 打开 Excel → read the picked file into the import preview dialog (dialogs.ExcelImportDialog).
    /// Nothing is applied until the dialog's 应用; 取消 leaves the current workbook untouched.
    pub(crate) fn open_import_dialog(&mut self, path: &str) {
        match alicat_core::excel::load_workbook_data(&self.state.cfg.excel, Some(path), &self.state.cfg.devices) {
            Ok(data) => {
                let key = alicat_core::sheet_columns::workbook_key(&data);
                let saved = self.state.cfg.ui_sheet_columns.get(&key).cloned();
                self.import.open(data, saved.as_ref());
                self.dialog = Dialog::Import;
            }
            Err(e) => {
                self.state.push_log("ERROR", format!("加载 Excel 失败：{e}"));
                self.state.action_note = "加载 Excel 失败".into();
            }
        }
    }

    /// _reopen_import_preview (显示列 eye button in the workbook header): show the preview for the
    /// workbook already loaded, starting from its saved column choice; without a workbook it falls
    /// back to picking a file (choose_excel). 应用 then only re-filters the loaded workbook.
    pub(crate) fn reopen_import_preview(&mut self) {
        let Some(full) = self.state.workbook_full.clone() else { self.pick_excel(); return; };
        let key = self.state.table_columns_key.clone();
        let saved = self.state.cfg.ui_sheet_columns.get(&key).cloned();
        self.import.open(full, saved.as_ref());
        self.import.from_current = true;
        self.dialog = Dialog::Import;
    }

    /// Resolve the import dialog: 取消 / red dot / Esc just closes it. 应用 from a freshly picked file
    /// loads that workbook with the chosen columns (main_window._apply_workbook interactive=True);
    /// 应用 from the 显示列 button re-applies the choice to the loaded workbook
    /// (_apply_sheet_columns). Both filter the table, restrict its columns and persist the choice.
    pub(crate) fn apply_import_outcome(&mut self, outcome: crate::ui::import_dialog::ImportOutcome) {
        match outcome {
            crate::ui::import_dialog::ImportOutcome::Cancel => { self.import.close(); self.dialog = Dialog::None; }
            crate::ui::import_dialog::ImportOutcome::Apply(selected) => {
                // main_window._rebuild_cards(): the cards are rebuilt when the columns/workbook change → cancel a source pick.
                self.cancel_source_pick();
                if self.import.from_current {
                    self.state.apply_sheet_columns(&selected);
                } else if let Some(data) = self.import.data.take() {
                    let path = data.path.clone();
                    self.state.apply_workbook_data(data, &path, &selected, true);
                }
                self.import.close();
                self.dialog = Dialog::None;
            }
        }
    }


    /// Open the scan dialog and start a read-only discovery run (demo answers from the simulator).
    pub(crate) fn open_scan_dialog(&mut self) {
        self.dialog = Dialog::Scan;
        self.dialog_state.error = None; self.dialog_state.error_prompt = None;
        // describe the live session without touching its transports (main_window._scan_context)
        let live = self.state.connected && self.state.engine.is_some();
        let (known, ports) = alicat_core::scan_apply::scan_context(&self.state.cfg, &self.state.snapshots, live);
        self.scan.known_devices = known;
        self.scan.connected_ports = ports;
        self.scan.start(&self.state.cfg, self.state.demo);
        if self.scan.running { self.state.push_log("INFO", "正在扫描串口与 Unit A–Z（只读，不写入设备）…".into()); }
    }

    fn apply_scan_outcome(&mut self, outcome: crate::ui::scan_dialog::ScanOutcome) {
        match outcome {
            crate::ui::scan_dialog::ScanOutcome::Close => { self.scan.close(); self.dialog = Dialog::None; }
            crate::ui::scan_dialog::ScanOutcome::Apply(devices) => {
                self.scan.close();
                self.dialog = Dialog::None;
                self.apply_scan_selection(&devices);
            }
        }
    }

    /// main_window._disconnect_everything (4034–4051): close every port on request — the operator needs them
    /// elsewhere. Reached from the scan dialog when 应用连接 is accepted with nothing ticked
    /// (dialogs.py DeviceScanDialog.accept 1399–1406: disconnect_all = not selected_devices → main_window
    /// 4024–4026 with the reason 「扫描窗口未勾选任何设备」): a live engine is stopped (stop_worker → worker None:
    /// daemon 'disconnect' RPC or the direct transports close, releasing the serial ports), the last snapshots
    /// are dropped (the cards show the offline state again), an INFO line records the release and a 3.2 s info
    /// toast says whether anything had been connected.
    pub(crate) fn disconnect_everything(&mut self, reason: &str) {
        let was_connected = self.state.connected || self.state.engine.is_some();
        if self.state.connected || self.state.engine.is_some() {
            self.state.disconnect();
            self.state.engine = None;
            self.state.connected = false;
        }
        self.state.snapshots.clear();
        self.state.push_log("INFO", format!("{reason}：已断开全部设备并释放串口。"));
        self.show_toast(if was_connected { "已断开全部设备，串口已释放" } else { "当前没有连接，串口本来就空闲" }, "info", 3200);
    }

    /// Apply the ticked scan results exactly as the "应用连接" button would.
    pub(crate) fn apply_scan_selection(&mut self, devices: &[alicat_core::discovery::DiscoveredDevice]) {
        self.scan.close();
        self.dialog = Dialog::None;
        // main_window._rebuild_cards(): applying scan results rebuilds the cards → cancel a source pick.
        self.cancel_source_pick();
        if devices.is_empty() {
            // dialogs.py DeviceScanDialog.accept 1399–1406: ticking nothing is a real request — disconnect every
            // device and give the serial ports back (main_window 4024–4026 → _disconnect_everything).
            self.disconnect_everything("扫描窗口未勾选任何设备");
            return;
        }
        match self.state.apply_scan_result(devices) {
            Ok(out) => {
                if out.selected == 0 { return; }
                // main_window._apply_discovered_devices 4205: self._rebuild_cards() → the unit declaration lines are
                // logged again for the (unchanged or new) enabled devices/mappings; a workbook reload below logs
                // them once more through apply_workbook_data, like Python's background reload → _apply_workbook.
                self.state.log_card_unit_declarations();
                if !out.unchanged {
                    // reload the workbook with the new device set/mappings (main_window: _reload_workbook_in_background)
                    let wb = self.state.workbook_path.clone();
                    if !wb.is_empty() {
                        if self.state.load_workbook(&wb) { self.state.push_log("INFO", "扫描结果已应用：已按新的设备与列映射重新加载工作簿".into()); }
                    }
                }
                if out.unchanged {
                    self.show_toast("设备未变化，已保持现有连接", "info", 2600);
                } else if self.state.connected {
                    self.show_toast(format!("已应用扫描结果：{} 台设备已就绪", out.selected), "ok", 2600);
                } else {
                    self.state.push_log("WARN", format!("连接失败：{}", self.state.connect_message));
                    self.show_toast("扫描结果已应用，但设备未连接", "warn", 3600);
                }
            }
            Err(e) => {
                // main_window: _append_log("ERROR", f"应用扫描结果失败：{exc}") + show_toast(same, "error", 4200)
                let msg = format!("应用扫描结果失败：{e}");
                self.state.push_log("ERROR", msg.clone());
                self.show_toast(msg, "error", 4200);
            }
        }
    }

    /// compact_settings.SettingsDialog._add_device / _remove_device edit the dialog's cfg copy eagerly (device
    /// list + mapping table). Rust keeps them as drafts (devices_draft + the mapping rows in excel_draft) until a
    /// save: every settings save arm builds its cfg from state.cfg, so this applies the device list and its kept-in-
    /// step mapping rows to that copy when 添加设备/删除设备 changed the list. Untouched dialogs keep the legacy
    /// per-arm behaviour (only that page's draft is applied).
    fn apply_settings_device_draft(&self, cfg: &mut alicat_core::model::AppConfig) -> Result<(), SettingsSaveError> {
        if let Some(devs) = &self.dialog_state.devices_draft {
            cfg.devices = devs.clone();
            if let Some(excel) = &self.dialog_state.excel_draft {
                let available = dialogs::available_columns(&self.state.cfg, self.state.workbook.as_ref());
                excel.apply_to(cfg, &available)?;
            }
        }
        Ok(())
    }

    /// compact_settings.apply_changes 697–702 vs accept 703–705: the 应用 button keeps the settings dialog open
    /// after a successful save and flashes「已应用」for 1200 ms, while 保存 closes it. dialogs.rs records which
    /// footer button produced the pending result; take_settings_apply consumes that flag once per handled result.
    fn take_settings_apply(&mut self) -> bool {
        let was_apply = self.dialog_state.settings_apply_requested;
        self.dialog_state.settings_apply_requested = false;
        was_apply
    }
    /// Tail of a successful settings save without a restart prompt: 保存 closes the dialog, 应用 keeps it open
    /// (Dialog::Settings) and starts the 「已应用」flash window.
    fn finish_settings_save(&mut self, was_apply: bool) {
        if was_apply {
            self.dialog_state.settings_applied_at = Some(std::time::Instant::now());
            self.dialog = Dialog::Settings;
        } else {
            self.dialog = Dialog::None;
        }
    }

    /// compact_settings.SettingsDialog._edit_device (373–392): a device dialog opened from a dashboard row edits the
    /// settings working copy (devices_draft + excel_draft). A successful 保存/应用 replaces the device with the
    /// validated draft, updates every working mapping row of that device (scale / offset / blank policy) — or appends
    /// a row (未关联) when the device had none, like Python's append of result_mapping — and returns to the Settings
    /// dialog. Nothing is written to state.cfg / disk and the live link is untouched; the settings dialog's own
    /// 应用/保存 later commits the working copy through apply_settings_device_draft.
    fn commit_settings_device_edit(&mut self, idx: usize, draft: dialogs::DeviceDraft) {
        let cfg = self.state.cfg.clone();
        let available = dialogs::available_columns(&cfg, self.state.workbook.as_ref());
        let mut devices = self.dialog_state.devices_draft.clone().unwrap_or_else(|| cfg.devices.clone());
        let Some(device) = devices.get_mut(idx) else { self.dialog_state.error = Some("设备不存在".into()); return; };
        let mut edited = device.clone();
        // Part 202 (R218): 保存 (accept) runs accept()'s five checks first (accept_error); apply_to is _collect only.
        if let Some(msg) = draft.accept_error() { self.dialog_state.error = Some(msg); return; }
        if let Err(msg) = draft.apply_to(&mut edited) { self.dialog_state.error = Some(msg); return; }
        let Ok(scale) = draft.source_scale.trim().parse::<f64>() else { self.dialog_state.error = Some(format!("换算比例不是有效数字：{}", draft.source_scale.trim())); return; };
        let Ok(offset) = draft.source_offset.trim().parse::<f64>() else { self.dialog_state.error = Some(format!("换算偏移不是有效数字：{}", draft.source_offset.trim())); return; };
        let blank = if draft.blank.trim().is_empty() { "error".to_string() } else { draft.blank.trim().to_string() };
        let mut excel = self.dialog_state.excel_draft.clone().unwrap_or_else(|| dialogs::ExcelDraft::from_cfg(&cfg, &available));
        let device_id = edited.id.clone();
        // _collect 413–425: 来源列/表头文字 follow the dialog's combo data — an available key brings its header,
        // otherwise the kept header or the column itself; 未关联 ("") keeps the old header.
        let column = draft.column.trim().to_string();
        let avail_header = available.iter().find(|(k, _)| *k == column).map(|(_, h)| h.clone());
        let header_for = |old_header: &str| -> String {
            match &avail_header {
                Some(h) => h.clone(),
                None => { if !old_header.is_empty() { old_header.to_string() } else if !draft.header.is_empty() { draft.header.clone() } else { column.clone() } }
            }
        };
        let mut replaced = false;
        for row in excel.rows.iter_mut().filter(|r| r.device_id == device_id) {
            row.scale = format!("{scale}"); row.offset = format!("{offset}"); row.blank = blank.clone();
            let old_header = row.header.clone();
            row.column = column.clone();
            row.header = header_for(&old_header);
            replaced = true;
        }
        if !replaced {
            let header = match &avail_header {
                Some(h) => h.clone(),
                None => { let h = header_for(""); if h.is_empty() && available.is_empty() { "—".to_string() } else { h } }
            };
            excel.rows.push(dialogs::MappingDraft { device_id: device_id.clone(), column, header, scale: format!("{scale}"), offset: format!("{offset}"), blank });
        }
        *device = edited;
        self.dialog_state.devices_draft = Some(devices);
        self.dialog_state.excel_draft = Some(excel);
        self.dialog_state.device_draft = None;
        self.dialog_state.error = None;
        self.dialog_state.error_prompt = None;
        self.dialog_state.device_from_settings = false;
        // compact_settings._edit_device 380–391 commits only dialog.result_device / result_mapping (the page that was
        // on screen at 保存); drafts stashed with 应用 / chip switches are dropped with the dialog.
        self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None;
        self.dialog_state.reset_device_edit_ctxs();
        self.dialog = Dialog::Settings;
    }

    pub(crate) fn apply_dialog_result(&mut self, result: DialogResult) {
        match result {
            DialogResult::Close => {
                if matches!(self.dialog, Dialog::Device(_)) && self.dialog_state.device_from_settings {
                    // compact_settings._edit_device: rejecting the embedded device dialog returns to the settings
                    // dialog with the working copy untouched (取消 / header close / Esc).
                    self.dialog = Dialog::Settings;
                    self.dialog_state.device_draft = None;
                    self.dialog_state.error = None;
                    self.dialog_state.error_prompt = None;
                    self.dialog_state.device_from_settings = false;
                    self.dialog_state.reset_device_edit_ctxs();
                } else {
                    self.dialog = Dialog::None; self.dialog_state.help_edit_ctx.reset(); self.dialog_state.reset_device_edit_ctxs();
                }
                // compact_device_dialog.reject: 取消/Esc throws every stashed page away (the working copy is untouched).
                self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None;
            }
            DialogResult::OpenDevice(i) => {
                // Clicking another device chip inside an open device dialog keeps the stashed pages (Python _select_device
                // 451–456: _stash_current then load _drafts.get(id, device)); a fresh open (settings-dashboard row 设置)
                // starts with no drafts. The feedback text is cleared on every switch (_select_device 488).
                if !matches!(self.dialog, Dialog::Device(_)) { self.dialog_state.device_drafts.clear(); }
                self.dialog = Dialog::Device(i); self.dialog_state.device_tab = i; self.dialog_state.device_draft = None; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog_state.reset_device_edit_ctxs();
            }
            DialogResult::Notify(msg) => { self.state.push_log("INFO", msg); self.dialog = Dialog::None; self.dialog_state.reset_device_edit_ctxs(); }
            // main_window._reset_buffers (wired to SettingsDialog.reset_buffers_requested): clear curves/log view, keep the dialog open
            DialogResult::ResetBuffers => { self.state.reset_buffers(); }
            // ExitConfirmDialog choices: 取消 keeps the window open; 确认退出 lets the next close request through;
            // 自动归零并退出 runs shut_all (demo simulator or connected engine) and closes only when it succeeded
            // (main_window _close_after_shut → on_shut_finished: on failure the window stays open with the error toast).
            DialogResult::ExitCancel => { self.dialog = Dialog::None; }
            DialogResult::ExitConfirm => { self.dialog = Dialog::None; self.exit_confirmed = true; }
            DialogResult::ExitZero => {
                self.dialog = Dialog::None;
                if self.shut_all() { self.exit_confirmed = true; }
            }
            DialogResult::SaveDevice(i, draft) => {
                if self.dialog_state.device_from_settings {
                    self.commit_settings_device_edit(i, draft);
                } else {
                // main_window.open_device_config: save the edited device, log the summary, and reconnect when the edit
                // touched the live link (ports / device list / port_id / unit_id) while a session was running, a real
                // scan had confirmed the wiring, or demo mode is on.
                let before_cfg = self.state.cfg.clone();
                let old_label = before_cfg.devices.get(i).map(|d| d.label.clone()).unwrap_or_default();
                // main_window.open_device_config 5160–5165: a save that moves a source column is a rebinding, and a
                // rebinding waits for zero. old_column is self._mappings.get(device_id).column — the last enabled mapping
                // of the device in cfg — compared with the chosen column of the page on screen (result_mapping.column);
                // when they differ and _live_flow_reason() is non-empty (any meter with a commanded non-zero setpoint,
                // |setpoint| > 1e-9) the save is refused before anything is applied: _block_source_change("更换来源列",
                // device_id) logs the WARN and shows the toast, and open_device_config returns without persisting —
                // the dialog had already closed on accept(), so it closes here too and every draft is dropped (not even
                // a non-column edit on this page or on a stashed page is written). A commanded zero does not block.
                let refused_rebind = match before_cfg.devices.get(i) {
                    Some(d) => {
                        let old_column = before_cfg.excel.mappings.iter().filter(|m| m.enabled && m.device_id == d.id).last().map(|m| m.column.clone()).unwrap_or_default();
                        draft.column.trim() != old_column && !self.live_flow_reason().is_empty()
                    }
                    None => false,
                };
                if refused_rebind {
                    let device_id_now = before_cfg.devices[i].id.clone();
                    self.block_source_change("更换来源列", &device_id_now);
                    self.dialog = Dialog::None;
                    self.dialog_state.device_draft = None;
                    self.dialog_state.device_drafts.clear();
                    self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None;
                    self.dialog_state.error = None;
                    self.dialog_state.error_prompt = None;
                    self.dialog_state.reset_device_edit_ctxs();
                    return;
                }
                let mut cfg = self.state.cfg.clone();
                let outcome: Result<(String, String, String), String> = (|| {
                    // Part 202 (R218): 保存 (accept) runs accept()'s five checks first (accept_error); apply_to is _collect only.
                    // Stashed pages stay _collect outputs (no accept checks), like Python's kept _drafts.
                    if let Some(msg) = draft.accept_error() { return Err(msg); }
                    let (gas, unit, device_id) = {
                        let device = cfg.devices.get_mut(i).ok_or_else(|| "设备不存在".to_string())?;
                        draft.apply_to(device)?;
                        (device.gas.clone(), device.unit.clone(), device.id.clone())
                    };
                    // compact_device_dialog._collect: the 来源列 combo's chosen column/header are written into the
                    // mapping too; an available column brings its header, otherwise the kept header or the column.
                    let available = dialogs::available_columns(&cfg, self.state.workbook.as_ref());
                    draft.apply_mappings(&mut cfg, &device_id, &available)?;
                    let column = cfg.excel.mappings.iter().find(|m| m.device_id == device_id).map(|m| m.column.clone()).unwrap_or_default();
                    // accept 573–583 + open_device_config 5166–5185: every page edited in the dialog is written, not only
                    // the last one. The current page replaces its own stash; the other stashed pages (first-edit order)
                    // apply their device fields to cfg.devices by id and their mapping to cfg.excel.mappings via
                    // apply_mappings (an appended mapping when the device had none). A stashed draft that no longer
                    // validates aborts the whole save before anything is written.
                    for (stashed_id, stashed) in &self.dialog_state.device_drafts {
                        if *stashed_id == device_id { continue; }
                        let Some(k) = cfg.devices.iter().position(|d| d.id == *stashed_id) else { continue; };
                        stashed.apply_to(&mut cfg.devices[k])?;
                        stashed.apply_mappings(&mut cfg, stashed_id, &available)?;
                    }
                    Ok((gas, unit, column))
                })();
                match outcome {
                    Ok((gas, unit, column)) => {
                        let link_changed = link_config_changed(&before_cfg, &cfg);
                        let was_connected = self.state.connected;
                        let will_reconnect = link_changed && (was_connected || cfg.ui_scan_confirmed || self.state.demo);
                        match self.state.apply_config_and_save(cfg) {
                            Ok(_path) => {
                                // main_window._rebuild_cards(): a saved device config rebuilds the cards → cancel a source pick.
                                self.cancel_source_pick();
                                // main_window.open_device_config 5199: self._rebuild_cards() → _make_card logs the unit
                                // declarations before the 「设备设置已保存…」 line.
                                self.state.log_card_unit_declarations();
                                // main_window.open_device_config: f"{device.label}: 设备设置已保存；气体 {gas}，单位 {unit}，" +
                                // ("来源列 " + mapping.column if column else "未关联来源列") + "。" (device.label is the
                                // pre-edit device object, as in Python).
                                let src = if column.is_empty() { "未关联来源列".to_string() } else { format!("来源列 {column}") };
                                self.state.push_log("INFO", format!("{old_label}: 设备设置已保存；气体 {gas}，单位 {unit}，{src}。"));
                                self.dialog = Dialog::None; self.dialog_state.device_draft = None; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog_state.reset_device_edit_ctxs();
                                if link_changed && was_connected { self.state.disconnect(); }
                                if will_reconnect { self.state.reconnect_with_current_cfg(); }
                            }
                            Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                        }
                    }
                    Err(msg) => { self.state.push_log("WARN", format!("设备设置无效：{msg}")); self.dialog_state.error = Some(msg); }
                }
                }
            }
            DialogResult::SaveSerial(rows) => {
                // main_window.open_settings: persist the serial table; log the link-change verdict and reconnect when
                // the change touched the live link while connected, scan-confirmed or in demo mode.
                let was_apply = self.take_settings_apply();
                let before_cfg = self.state.cfg.clone();
                let outcome: Result<alicat_core::model::AppConfig, SettingsSaveError> = (|| -> Result<alicat_core::model::AppConfig, SettingsSaveError> {
                    if rows.is_empty() { return Err("至少保留一个串口组".into()); }
                    let mut seen = std::collections::BTreeSet::new();
                    for p in &rows {
                        if p.id.trim().is_empty() { return Err("串口组 ID 不能为空".into()); }
                        if !seen.insert(p.id.clone()) { return Err(format!("串口组 ID 重复：{}", p.id).into()); }
                        if p.baud <= 0 { return Err(format!("{}: 波特率必须大于 0", p.id).into()); }
                    }
                    let mut cfg = self.state.cfg.clone();
                    self.apply_settings_device_draft(&mut cfg)?;
                    cfg.ports = rows;
                    Ok(cfg)
                })();
                match outcome {
                    Ok(cfg) => {
                        let link_changed = link_config_changed(&before_cfg, &cfg);
                        let was_connected = self.state.connected;
                        let will_reconnect = link_changed && (was_connected || cfg.ui_scan_confirmed || self.state.demo);
                        match self.state.apply_config_and_save(cfg) {
                            Ok(_path) => {
                                // main_window._rebuild_cards(): a saved serial config rebuilds the cards → cancel a source pick.
                                self.cancel_source_pick();
                                // main_window.open_settings 5319: self._rebuild_cards() → _make_card logs the unit
                                // declarations before the 「设置已保存…」 line.
                                self.state.log_card_unit_declarations();
                                // main_window.open_settings: INFO log lines (identical wording)
                                let msg = if link_changed {
                                    if will_reconnect { "设置已保存；串口/设备连接换过，正在按新配置自动重连。" } else { "设置已保存；连接未改动，保持在线。" }
                                } else { "设置已保存；本次改动不影响连接，保持在线。" };
                                self.state.push_log("INFO", msg.to_string());
                                self.dialog_state.serial_draft = None; self.dialog_state.safety_draft = None; self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.finish_settings_save(was_apply);
                                if link_changed && was_connected { self.state.disconnect(); }
                                if will_reconnect { self.state.reconnect_with_current_cfg(); }
                            }
                            Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                        }
                    }
                    Err(e) => { let prompt = e.prompt(); self.state.push_log("WARN", format!("串口设置无效：{}", e.msg)); self.dialog_state.error = Some(e.msg); self.dialog_state.error_prompt = Some(prompt); }
                }
            }
            DialogResult::SaveSafety(draft) => {
                // main_window.open_settings after SettingsDialog.accept() on the 安全 page: the dialog works on a
                // config copy; _collect writes failure_combo/crash_combo/poll/ramp/tolerance (hard_shut=True) and
                // _save runs validate_config before persisting. Safety fields do not touch the live link, so the
                // open_settings tail logs the generic saved line and never reconnects.
                let was_apply = self.take_settings_apply();
                let outcome: Result<alicat_core::model::AppConfig, SettingsSaveError> = (|| -> Result<alicat_core::model::AppConfig, SettingsSaveError> {
                    let mut cfg = self.state.cfg.clone();
                    self.apply_settings_device_draft(&mut cfg)?;
                    draft.apply_to(&mut cfg)?;
                    let (errors, _warnings) = alicat_core::config::validate_config(&mut cfg);
                    if !errors.is_empty() { return Err(SettingsSaveError::from_validate(errors)); }
                    Ok(cfg)
                })();
                match outcome {
                    Ok(cfg) => match self.state.apply_config_and_save(cfg) {
                        Ok(_path) => {
                            // main_window.open_settings → _rebuild_cards() logs the unit declarations before the summary.
                            self.cancel_source_pick();
                            self.state.log_card_unit_declarations();
                            self.state.push_log("INFO", "设置已保存；本次改动不影响连接，保持在线。".into());
                            self.dialog_state.safety_draft = None; self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.finish_settings_save(was_apply);
                        }
                        Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                    },
                    Err(e) => { let prompt = e.prompt(); self.state.push_log("WARN", format!("安全设置无效：{}", e.msg)); self.dialog_state.error = Some(e.msg); self.dialog_state.error_prompt = Some(prompt); }
                }
            }
            DialogResult::SaveDisplay(draft) => {
                // main_window.open_settings after SettingsDialog.accept() on the 显示 page: the dialog works on a
                // config copy; _collect writes ui_scale_mode / ui_scale / ui_gauge_tolerance_pct / ui_trend_window_s
                // and _save runs validate_config before persisting. Display fields do not touch the live link. The
                // tolerance and trend window are read from cfg each frame (immediate), while ui_scale is applied
                // at startup only: when mode or round(scale, 4) changed the 「需要重启」 message box opens on top of
                // the dialog (重启 → relaunch after exit, 稍后 → keep running); the current zoom stays untouched.
                let was_apply = self.take_settings_apply();
                let before_cfg = self.state.cfg.clone();
                let outcome: Result<alicat_core::model::AppConfig, SettingsSaveError> = (|| -> Result<alicat_core::model::AppConfig, SettingsSaveError> {
                    let mut cfg = self.state.cfg.clone();
                    self.apply_settings_device_draft(&mut cfg)?;
                    draft.apply_to(&mut cfg)?;
                    let (errors, _warnings) = alicat_core::config::validate_config(&mut cfg);
                    if !errors.is_empty() { return Err(SettingsSaveError::from_validate(errors)); }
                    Ok(cfg)
                })();
                match outcome {
                    Ok(cfg) => {
                        let scale_changed = cfg.ui_scale_mode != before_cfg.ui_scale_mode
                            || (cfg.ui_scale * 10000.0).round() != (before_cfg.ui_scale * 10000.0).round();
                        match self.state.apply_config_and_save(cfg) {
                            Ok(_path) => {
                                // main_window.open_settings → _rebuild_cards() logs the unit declarations before the summary.
                                self.cancel_source_pick();
                                self.state.log_card_unit_declarations();
                                self.state.push_log("INFO", "设置已保存；本次改动不影响连接，保持在线。".into());
                                self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None;
                                if scale_changed {
                                    // _save 687–695: the QMessageBox 「需要重启」 appears while the settings dialog is still
                                    // open; 保存 → accept() closes the dialog afterwards, 应用 → apply_changes() keeps it
                                    // open with「已应用」once the prompt is answered (see RestartLater).
                                    self.restart_prompt = true;
                                    self.dialog_state.settings_restart_pending_apply = was_apply;
                                } else {
                                    self.finish_settings_save(was_apply);
                                }
                            }
                            Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                        }
                    }
                    Err(e) => { let prompt = e.prompt(); self.state.push_log("WARN", format!("显示设置无效：{}", e.msg)); self.dialog_state.error = Some(e.msg); self.dialog_state.error_prompt = Some(prompt); }
                }
            }
            DialogResult::SaveExcel(draft) => {
                // main_window.open_settings after SettingsDialog.accept() on the Excel page (compact_settings 721–739):
                // _collect rebuilds cfg.excel.mappings from the mapping table, validate_config runs, then
                // _persist_config / _rebuild_cards (unit declaration lines) / _reload_workbook_in_background() when
                // cfg.excel.path is set / INFO 设置已保存；本次改动不影响连接，保持在线。 (excel mappings are not
                // link config → no reconnect). Rust: validate on a cfg copy, save, log unit declarations, reload the
                // workbook the same way apply_scan_result does, then the summary line; close the dialog.
                let was_apply = self.take_settings_apply();
                let available = dialogs::available_columns(&self.state.cfg, self.state.workbook.as_ref());
                let outcome: Result<alicat_core::model::AppConfig, SettingsSaveError> = (|| -> Result<alicat_core::model::AppConfig, SettingsSaveError> {
                    let mut cfg = self.state.cfg.clone();
                    self.apply_settings_device_draft(&mut cfg)?;
                    draft.apply_to(&mut cfg, &available)?;
                    let (errors, _warnings) = alicat_core::config::validate_config(&mut cfg);
                    if !errors.is_empty() { return Err(SettingsSaveError::from_validate(errors)); }
                    Ok(cfg)
                })();
                match outcome {
                    Ok(cfg) => {
                        match self.state.apply_config_and_save(cfg) {
                            Ok(_path) => {
                                self.cancel_source_pick();
                                self.state.log_card_unit_declarations();
                                let wb = self.state.workbook_path.clone();
                                if !wb.is_empty() { let _ = self.state.load_workbook(&wb); }
                                self.state.push_log("INFO", "设置已保存；本次改动不影响连接，保持在线。".into());
                                self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.finish_settings_save(was_apply);
                            }
                            Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                        }
                    }
                    Err(e) => { let prompt = e.prompt(); self.state.push_log("WARN", format!("Excel 映射无效：{}", e.msg)); self.dialog_state.error = Some(e.msg); self.dialog_state.error_prompt = Some(prompt); }
                }
            }
            DialogResult::SaveSettings => {
                // compact_settings.SettingsDialog._save 671–696 / _collect 706–746: 保存/应用 on the read-only 运行 tab is
                // not tied to the visible page — _collect rebuilds a config copy from EVERY page (unvisited pages still
                // hold the values they were opened with), validate_config runs and save_config persists the whole cfg.
                // Rust keeps one lazily-created draft per page (None = page still at the cfg value, created when first
                // painted), so collect = cfg clone + every Some draft applied in page order: ports → excel.mappings →
                // safety/crash_policy → display. The runtime page itself has no draft. Tail effects follow open_settings:
                // link changes take the SaveSerial wording/reconnect path, display scale changes open the restart prompt,
                // a set workbook is reloaded like SaveExcel, then 保存 closes the dialog (invalid drafts keep it open).
                let was_apply = self.take_settings_apply();
                let before_cfg = self.state.cfg.clone();
                let available = dialogs::available_columns(&self.state.cfg, self.state.workbook.as_ref());
                let serial = self.dialog_state.serial_draft.clone();
                let excel = self.dialog_state.excel_draft.clone();
                let safety = self.dialog_state.safety_draft.clone();
                let display = self.dialog_state.display_draft.clone();
                let outcome: Result<alicat_core::model::AppConfig, SettingsSaveError> = (|| -> Result<alicat_core::model::AppConfig, SettingsSaveError> {
                    let mut cfg = self.state.cfg.clone();
                    self.apply_settings_device_draft(&mut cfg)?;
                    if let Some(s) = serial {
                        let rows = s.rows;
                        if rows.is_empty() { return Err("至少保留一个串口组".into()); }
                        let mut seen = std::collections::BTreeSet::new();
                        for p in &rows {
                            if p.id.trim().is_empty() { return Err("串口组 ID 不能为空".into()); }
                            if !seen.insert(p.id.clone()) { return Err(format!("串口组 ID 重复：{}", p.id).into()); }
                            if p.baud <= 0 { return Err(format!("{}: 波特率必须大于 0", p.id).into()); }
                        }
                        cfg.ports = rows;
                    }
                    if let Some(e) = excel { e.apply_to(&mut cfg, &available)?; }
                    if let Some(s) = safety { s.apply_to(&mut cfg)?; }
                    if let Some(d) = display { d.apply_to(&mut cfg)?; }
                    let (errors, _warnings) = alicat_core::config::validate_config(&mut cfg);
                    if !errors.is_empty() { return Err(SettingsSaveError::from_validate(errors)); }
                    Ok(cfg)
                })();
                match outcome {
                    Ok(cfg) => {
                        let link_changed = link_config_changed(&before_cfg, &cfg);
                        let was_connected = self.state.connected;
                        let will_reconnect = link_changed && (was_connected || cfg.ui_scan_confirmed || self.state.demo);
                        let scale_changed = cfg.ui_scale_mode != before_cfg.ui_scale_mode
                            || (cfg.ui_scale * 10000.0).round() != (before_cfg.ui_scale * 10000.0).round();
                        match self.state.apply_config_and_save(cfg) {
                            Ok(_path) => {
                                self.cancel_source_pick();
                                self.state.log_card_unit_declarations();
                                let wb = self.state.workbook_path.clone();
                                if !wb.is_empty() { let _ = self.state.load_workbook(&wb); }
                                let msg = if link_changed {
                                    if will_reconnect { "设置已保存；串口/设备连接换过，正在按新配置自动重连。" } else { "设置已保存；连接未改动，保持在线。" }
                                } else { "设置已保存；本次改动不影响连接，保持在线。" };
                                self.state.push_log("INFO", msg.to_string());
                                self.dialog_state.serial_draft = None; self.dialog_state.safety_draft = None; self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None;
                                if link_changed && was_connected { self.state.disconnect(); }
                                if will_reconnect { self.state.reconnect_with_current_cfg(); }
                                if scale_changed { self.restart_prompt = true; self.dialog_state.settings_restart_pending_apply = was_apply; } else { self.finish_settings_save(was_apply); }
                            }
                            Err(e) => { self.state.push_log("ERROR", format!("保存配置失败：{e}")); self.dialog_state.error = Some(format!("保存配置失败：{e}")); }
                        }
                    }
                    Err(e) => { let prompt = e.prompt(); self.state.push_log("WARN", format!("设置校验失败：{}", e.msg)); self.dialog_state.error = Some(e.msg); self.dialog_state.error_prompt = Some(prompt); }
                }
            }
            DialogResult::RestartNow => {
                // QMessageBox 「重启」 (AcceptRole): SettingsDialog._save then restart_application() (relaunch.…):
                // unlock → QProcess.startDetached(sys.executable, sys.argv[1:], cwd) → app.quit 150 ms later.
                // Rust: close the prompt + the settings dialog and take the normal confirmed-exit path (stats closed,
                // daemon shut down, window closed); run_gui relaunches after run_native returns and the lock dropped.
                self.restart_prompt = false;
                self.dialog_state.settings_restart_pending_apply = false; self.dialog_state.settings_apply_requested = false; self.dialog_state.settings_applied_at = None;
                self.dialog = Dialog::None;
                self.dialog_state.help_edit_ctx.reset();
                self.dialog_state.reset_device_edit_ctxs();
                self.relaunch_requested = true;
                if let Some(sig) = &self.relaunch_signal { sig.store(true, std::sync::atomic::Ordering::SeqCst); }
                self.exit_confirmed = true;
            }
            DialogResult::RestartLater => {
                // QMessageBox 「稍后」 (RejectRole): 保存 → accept() closes the settings dialog; 应用 → apply_changes()
                // stays open with「已应用」(compact_settings 697–702); the app keeps running at the current zoom and
                // the saved scale applies on the next start.
                self.restart_prompt = false;
                if self.dialog_state.settings_restart_pending_apply {
                    self.dialog_state.settings_restart_pending_apply = false;
                    self.dialog_state.settings_applied_at = Some(std::time::Instant::now());
                } else {
                    self.dialog = Dialog::None;
                    self.dialog_state.help_edit_ctx.reset();
                    self.dialog_state.reset_device_edit_ctxs();
                }
            }
            // QMessageBox.critical of a refused save: OK (or Esc / Enter / Space) closes only the message box; the
            // settings dialog stays open and keeps the footer error text.
            DialogResult::DismissErrorPrompt => { self.dialog_state.error_prompt = None; }
            DialogResult::DiagnosticFix(fix, data) => {
                match fix.as_str() {
                    "restart" | "reconnect" => {
                        self.dialog = Dialog::None;
                        if self.state.demo { self.state.connect(); } else { self.state.connect_real(); }
                        let text = if fix == "restart" { "已重新连接" } else { "已重试连接" };
                        self.state.push_log("INFO", format!("诊断修复：{text}"));
                    }
                    "open_settings" => {
                        self.dialog = Dialog::Settings; self.dialog_state.settings_tab = 0;
                        self.dialog_state.serial_draft = None; self.dialog_state.safety_draft = None; self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None;
                        self.dialog_state.settings_apply_requested = false; self.dialog_state.settings_applied_at = None; self.dialog_state.settings_restart_pending_apply = false;
                        self.state.push_log("INFO", "诊断修复：打开全局设置".into());
                    }
                    "open_device" => {
                        let id = data.get("device_id").and_then(|v| v.as_str()).unwrap_or("");
                        if let Some(i) = self.state.cfg.devices.iter().position(|d| d.id == id) {
                            self.dialog = Dialog::Device(i); self.dialog_state.device_tab = i;
                            self.dialog_state.device_draft = None; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.dialog_state.device_from_settings = false; self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog_state.reset_device_edit_ctxs();
                        } else { self.dialog_state.error = Some(format!("找不到设备：{id}")); }
                    }
                    "port" => match self.apply_port_fix(&data) {
                        Ok(Some(message)) => { self.state.push_log("INFO", format!("诊断修复：{message}")); self.dialog = Dialog::None; }
                        Ok(None) => { self.dialog_state.error = Some("没有可用的端口候选".into()); }
                        Err(e) => { self.state.push_log("ERROR", format!("诊断修复失败：{e}")); self.dialog_state.error = Some(e); }
                    },
                    "port_options" => {
                        // Python _apply_picked_port: port_fix.new_port = the picked candidate; _apply_port_fix (save +
                        // INFO 诊断修复：…); if applied → _restart() (reconnect); refresh(). The dialog stays open and the
                        // refreshed findings drop the stale-port card (and with it the picker).
                        match self.apply_port_fix(&data) {
                            Ok(Some(message)) => {
                                self.state.push_log("INFO", format!("诊断修复：{message}"));
                                self.dialog_state.diag_port_menu = None;
                                if self.state.demo { self.state.connect(); } else { self.state.connect_real(); }
                                self.refresh_diagnostics();
                            }
                            Ok(None) => { self.dialog_state.error = Some("没有可用的端口候选".into()); }
                            Err(e) => { self.state.push_log("ERROR", format!("诊断修复失败：{e}")); self.dialog_state.error = Some(e); }
                        }
                    }
                    other => { self.dialog_state.error = Some(format!("未实现的诊断修复动作：{other}")); }
                }
            }
            // DiagnosticsDialog footer / header actions.
            DialogResult::DiagnosticCopyReport => {
                let text = self.diagnostic_report_text();
                let copied = arboard::Clipboard::new().ok().map(|mut c| c.set_text(text).is_ok()).unwrap_or(false);
                self.dialog_state.diag_summary_override = Some(if copied { "报告已复制到剪贴板".to_string() } else { "复制失败：剪贴板不可用".to_string() });
            }
            DialogResult::DiagnosticExportReport => {
                let default = format!("diagnostics-{}.txt", chrono::Local::now().format("%Y%m%d-%H%M%S"));
                if let Some(path) = rfd::FileDialog::new().set_title("导出诊断报告").set_file_name(&default).add_filter("文本文件", &["txt"]).save_file() {
                    match self.write_diagnostic_report(&path) {
                        Ok(()) => self.dialog_state.diag_summary_override = Some(format!("报告已保存：{}", path.display())),
                        Err(e) => self.dialog_state.diag_summary_override = Some(format!("保存失败：{e}")),
                    }
                }
            }
            DialogResult::DiagnosticOpenLogDir => {
                if let Some(logger) = self.state.logger.as_ref() {
                    #[cfg(windows)]
                    { let _ = std::process::Command::new("explorer").arg(&logger.dir).spawn(); }
                    #[cfg(not(windows))]
                    { let _ = std::process::Command::new("xdg-open").arg(&logger.dir).spawn(); }
                }
            }
            DialogResult::DiagnosticAutoRepair => {
                // Python auto_repair: apply every actionable port finding, reconnect (on_restart → connect_clicked), refresh,
                // and show 已修复：A→B、…；正在重连… (or 已发起重连；没有可自动更正的端口。) in the summary line.
                let findings = self.dialog_state.diagnostics.clone();
                let mut fixed: Vec<String> = Vec::new();
                for f in findings.iter().filter(|f| f.fix.as_deref() == Some("port")) {
                    match self.apply_port_fix(&f.data) {
                        Ok(Some(msg)) => {
                            self.state.push_log("INFO", format!("诊断修复：{msg}"));
                            if let Some(pf) = f.data.get("port_fix") {
                                let old = pf.get("old_port").and_then(|v| v.as_str()).unwrap_or("");
                                let new = pf.get("new_port").and_then(|v| v.as_str()).unwrap_or("");
                                if !new.is_empty() { fixed.push(format!("{old}→{new}")); }
                            }
                        }
                        Ok(None) => {}
                        Err(e) => { self.state.push_log("ERROR", format!("诊断修复失败：{e}")); self.dialog_state.error = Some(e); }
                    }
                }
                if self.state.demo { self.state.connect(); } else { self.state.connect_real(); }
                self.refresh_diagnostics();
                self.dialog_state.diag_summary_override = Some(if fixed.is_empty() { "已发起重连；没有可自动更正的端口。".to_string() } else { format!("已修复：{}；正在重连…", fixed.join("、")) });
            }
            DialogResult::DiagnosticLinkCheck => self.start_diagnostics_link(),
            DialogResult::DiagnosticTare(device_id) => {
                // main_window._tare_from_diagnostics: read-only refuses with a WARN; otherwise worker.tare runs the guarded
                // tare on the background thread (start_diagnostics_tare) and on_tare_finished logs the result when the job
                // completes (poll_diagnostics_tare -> finish_diagnostics_tare).
                self.dialog_state.diag_tare_confirm = None;
                self.start_diagnostics_tare(device_id);
            }
        }
    }

    /// Apply a port_fix payload ({"port_fix": {...}}): choose new_port or the first candidate,
    /// update cfg.ports and persist through apply_config_and_save. Returns a log message.
    pub(crate) fn apply_port_fix(&mut self, data: &serde_json::Value) -> Result<Option<String>, String> {
        let pf = data.get("port_fix").ok_or_else(|| "缺少 port_fix 数据".to_string())?;
        let port_id = pf.get("port_id").and_then(|v| v.as_str()).unwrap_or("");
        let old_port = pf.get("old_port").and_then(|v| v.as_str()).unwrap_or("");
        let new_port = pf.get("new_port").and_then(|v| v.as_str()).unwrap_or("").to_string();
        let chosen = if !new_port.is_empty() { new_port } else {
            pf.get("candidates").and_then(|v| v.as_array()).and_then(|a| a.first()).and_then(|v| v.as_str()).unwrap_or("").to_string()
        };
        if chosen.is_empty() { return Ok(None); }
        let mut cfg = self.state.cfg.clone();
        let port = cfg.ports.iter_mut().find(|p| p.id == port_id).ok_or_else(|| format!("找不到串口组 {port_id}"))?;
        port.port = chosen.clone();
        self.cancel_source_pick(); // main_window._rebuild_cards(): port change rebuilds the cards
        let path = self.state.apply_config_and_save(cfg)?;
        Ok(Some(format!("串口组 {port_id}：{old_port} → {chosen}（已保存 {}）", path.display())))
    }

    /// Startup splash replica of ui/startup_splash.py: 600x400, white rounded card (radius 18,
    /// border #E4E7EC, soft shadow), centred mark, title, 360x5 progress bar, status, bottom-right version.
    fn paint_splash(&mut self, ui: &mut Ui, progress: u32, status: &str) {
        let rect = ui.max_rect();
        let p = ui.painter_at(rect);
        p.rect_filled(rect, CornerRadius::ZERO, Color32::from_rgb(0xEE, 0xF2, 0xF6));
        let card = Rect::from_min_max(pos2(rect.left() + 28.0, rect.top() + 24.0), pos2(rect.right() - 28.0, rect.bottom() - 32.0));
        for (i, alpha) in [(7.0_f32, 9u8), (4.5, 13), (2.0, 18)] {
            widgets::rounded(&p, Rect::from_min_max(pos2(card.left() - i, card.top() - i + 10.0), pos2(card.right() + i, card.bottom() + i + 10.0)), 18 + i as u8, Color32::from_rgba_unmultiplied(16, 24, 40, alpha), None);
        }
        widgets::rounded(&p, card, 18, Color32::WHITE, Some(Color32::from_rgb(0xE4, 0xE7, 0xEC)));
        let cx = card.center().x;
        // Python startup_splash: alicat_mark_pixmap(84) is a SQUARE 84×84 pixmap (the asset is 96×96); drawing it 84×47
        // stretched the round mark into a flat blob (operator report, real ustc-mw 2026-12-23)
        let mark_h = 84.0_f32; let title_h = 30.0_f32; let bar_h = 5.0_f32; let status_h = 16.0_f32;
        let block_h = mark_h + 18.0 + title_h + 36.0 + bar_h + 12.0 + status_h;
        let mut y = card.top() + (card.height() - block_h) / 2.0;
        if let Some(mark) = &self.mark {
            let r = Rect::from_center_size(pos2(cx, y + mark_h / 2.0), vec2(mark_h, mark_h));
            p.image(mark.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE);
        }
        y += mark_h + 18.0;
        widgets::text(&p, pos2(cx, y + title_h / 2.0), Align2::CENTER_CENTER, "Alicat Manifold Vision", theme::semibold(23.0), Color32::from_rgb(0x10, 0x18, 0x28));
        y += title_h + 36.0;
        let bar = Rect::from_center_size(pos2(cx, y + bar_h / 2.0), vec2(360.0, bar_h));
        widgets::rounded(&p, bar, 3, Color32::from_rgb(0xEE, 0xF2, 0xF7), None);
        if progress > 0 {
            let w = 360.0 * progress.min(100) as f32 / 100.0;
            widgets::rounded(&p, Rect::from_min_size(bar.min, vec2(w, bar_h)), 3, ACCENT, None);
        }
        y += bar_h + 12.0;
        widgets::text(&p, pos2(cx, y + status_h / 2.0), Align2::CENTER_CENTER, status, theme::regular(11.0), Color32::from_rgb(0x66, 0x70, 0x85));
        widgets::text(&p, pos2(card.right() - 44.0, card.bottom() - 33.0), Align2::RIGHT_CENTER, "v0.4.0", theme::regular(10.0), Color32::from_rgb(0xB0, 0xB8, 0xC4));
    }

    fn ensure_boot(&mut self, ctx: &egui::Context) {
        if self.booted { return; }
        crate::ui::fonts::install(ctx);
        theme::apply(ctx);
        let scale = self.ui_scale;
        if scale.is_finite() && scale > 0.0 && (scale - 1.0).abs() > 0.001 { ctx.set_zoom_factor(scale); }
        self.mark = crate::ui::fonts::load_mark(ctx);
        self.booted = true;
    }

    /// Paint the whole window into the Ui area (used by eframe and by snapshot tests).
    /// Manual setpoint editing is available while connected, idle and not read-only
    /// (main_window._update_actions: manual_enabled = connected and not busy and not read_only;
    /// the Rust UI has no asynchronous busy state).
    pub fn manual_setpoint_enabled(&self) -> bool { self.state.connected && !self.state.read_only }

    /// Start typing into a card's setpoint (device_card.SetpointEditor in plain mode: the setpoint
    /// number itself is the line edit). main_window._on_manual_editing(active=True) sets the detail.
    pub fn begin_manual_edit(&mut self, device_id: &str, initial: &str) {
        if !self.manual_setpoint_enabled() { return; }
        let Some(snap) = self.state.snapshots.iter().find(|s| s.device_id == device_id) else { return; };
        if !snap.online { return; }
        let text = if initial.trim().is_empty() || initial == "—" { String::new() } else { initial.trim().to_string() };
        let label = self.state.cfg.devices.iter().find(|d| d.id == device_id).map(|d| d.label.clone()).unwrap_or_else(|| device_id.to_string());
        self.manual_edit = Some((device_id.to_string(), text));
        self.manual_focus_pending = true;
        self.state.status_detail = format!("手动设定 · {label} · Enter 确认 · Esc 取消");
        self.setpoint_edit_ctx.reset();
    }

    /// Leave the inline setpoint editor. main_window._on_manual_editing(active=False): when the
    /// detail still belongs to the manual edit it falls back to 已应用工况 / 尚未应用工况.
    pub fn end_manual_edit(&mut self) {
        self.setpoint_edit_ctx.reset();
        self.manual_focus_pending = false;
        if self.manual_edit.take().is_some() && self.state.status_detail.starts_with("手动设定") {
            let applied = self.state.last_apply.as_ref().map(|a| a.success).unwrap_or(false);
            self.state.status_detail = if applied { "已应用工况" } else { "尚未应用工况" }.to_string();
        }
    }

    /// main_window._manual_setpoint_requested: validate the typed text, then write it through the
    /// engine. Pre-write validation failures leave the specific 手动设定失败 · … detail and (where
    /// Python logs) a WARN line; the engine's own refusals end as 手动设定失败 + ERROR log
    /// (main_window.on_manual_finished). A successful manual write clears the applied condition
    /// (applied_index = None → Rust last_apply = None).
    pub fn submit_manual_setpoint(&mut self, device_id: &str, text: &str) {
        let Some(device) = self.state.cfg.devices.iter().find(|d| d.id == device_id).cloned() else { return; };
        let label = device.label.clone();
        let text = text.trim().to_string();
        if !self.state.connected || self.state.engine.is_none() {
            self.state.status_detail = "手动设定失败 · 尚未连接".into();
            self.state.push_log("WARN", format!("{label}: 尚未连接，忽略手动设定。"));
            return;
        }
        if self.state.read_only {
            self.state.status_detail = "手动设定失败 · 只读模式".into();
            self.state.push_log("WARN", format!("{label}: 只读模式禁止手动设定。"));
            return;
        }
        let raw_value = match text.parse::<f64>() {
            Ok(v) => v,
            Err(_) => {
                self.state.status_detail = "手动设定失败 · 请输入数字".into();
                self.state.push_log("WARN", format!("{label}: 手动设定不是数字：{text:?}"));
                return;
            }
        };
        if !raw_value.is_finite() || raw_value < 0.0 {
            self.state.status_detail = "手动设定失败 · 必须是非负有限数字".into();
            return;
        }
        if device.full_scale <= 0.0 || device.max_setpoint <= 0.0 {
            self.state.status_detail = "手动设定失败 · 满量程未确认".into();
            self.state.push_log("WARN", format!("{label}: 满量程/最大设定未确认，禁止手动写入。"));
            return;
        }
        let decimals = device.decimals.max(0) as usize;
        let target = alicat_core::protocol::round_to_decimals(raw_value, device.decimals);
        let limit = device.full_scale.min(device.max_setpoint);
        if target > limit + 1e-12 {
            self.state.status_detail = format!("手动设定失败 · 上限 {} {}", crate::ui::state::fmt_general(limit), device.unit);
            return;
        }
        if (raw_value - target).abs() > 1e-12 {
            self.state.push_log("INFO", format!("{label}: 手动输入 {} 按 {} 位四舍五入为 {:.*}。", crate::ui::state::fmt_general(raw_value), device.decimals, decimals, target));
        }
        self.state.status_detail = format!("手动设定 · {label} → {:.*} {}", decimals, target, device.unit);
        let result = self.state.engine.as_mut().map(|e| e.manual_setpoint(device_id, target));
        match result {
            Some((ok, msg)) => {
                self.state.push_log(if ok { "INFO" } else { "ERROR" }, msg);
                self.state.status_detail = if ok { "手动设定完成" } else { "手动设定失败" }.to_string();
                if ok { self.state.last_apply = None; }
            }
            None => { self.state.status_detail = "手动设定失败".to_string(); }
        }
    }

    /// Execute control-port "gas" requests queued by UiState::drain_bridge. Python's ControlServer calls
    /// window.change_device_gas(device_id, gas) directly — the very method the card gas menu uses — so the
    /// request goes through change_gas_selected: engine write + read-back, cfg.devices[].gas update, config
    /// persistence (non-demo), card rebuild/source-pick cancel, INFO/WARN log and toast (or the disconnected
    /// WARN + "尚未连接设备，气体未写入" toast; unknown device / empty / current gas are silent no-ops).
    fn drain_control_gas(&mut self) {
        let requests = std::mem::take(&mut self.state.control_gas_requests);
        for (device_id, gas) in requests {
            self.change_gas_selected(&device_id, &gas);
        }
    }

    /// The recovery announcement clock: called once per visible frame after the splash. On the first call with
    /// recovered_run set it arms now + 1200 ms; afterwards it asks for a repaint at the deadline and, once it
    /// passes, fires main_window._announce_recovery (800–809) exactly once: WARN log + warn toast 8 s with
    /// 「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」and clears the flag.
    pub(crate) fn tick_recovery_announce(&mut self, ctx: &egui::Context) {
        const RECOVERY_ANNOUNCE_DELAY_MS: u64 = 1200;
        let now = std::time::Instant::now();
        if self.recovered_run && self.recovery_announce_at.is_none() {
            self.recovery_announce_at = Some(now + std::time::Duration::from_millis(RECOVERY_ANNOUNCE_DELAY_MS));
        }
        if let Some(wait) = self.tick_recovery_announce_at(now) {
            ctx.request_repaint_after(wait);
        }
    }

    /// Test hook for tick_recovery_announce with an explicit clock: returns Some(remaining wait) while the
    /// deadline is still ahead, fires the announcement when now >= deadline, None once there is nothing pending.
    pub(crate) fn tick_recovery_announce_at(&mut self, now: std::time::Instant) -> Option<std::time::Duration> {
        let due = self.recovery_announce_at?;
        if now < due { return Some(due.saturating_duration_since(now)); }
        self.recovery_announce_at = None;
        if self.recovered_run {
            self.recovered_run = false;
            let message = "上次运行未正常退出，已重新接管设备；设定值请确认后再继续。";
            self.state.push_log("WARN", message.to_string());
            self.show_toast(message, "warn", 8000);
        }
        None
    }

    /// _check_panel_view_mode (1305–1343) on the Rust state: the panel width is the painted right column
    /// (last_layout.devices), the height room is grid_height_room over the cards area of that panel with the
    /// Python card_board constants, the card count is the enabled devices (state.snapshots, like len(board.cards) —
    /// filters only hide cards). The rule order is Python's, see check_panel_view_mode.
    ///
    /// Automatic decisions follow _set_view_mode(mode, adjust_width=False, persist=True, auto=...): the width is
    /// left alone (no _adjust_panel_for_view), cfg.ui_view_mode is written and persisted (_persist_config skips
    /// demo mode), ui_view_mode_manual is not touched, and only a non-auto call clears auto_list_for_height.
    pub(crate) fn tick_panel_view_check(&mut self, ctx: &egui::Context, now: std::time::Instant) {
        use crate::ui::layout_rules::{auto_list_flag_after, check_panel_view_mode, grid_height_room, ViewRule};
        self.panel_view_check_at = None;
        // QApplication.mouseButtons() & Qt.LeftButton: a held button defers the decision (timer restarted).
        let mouse_down = ctx.input(|i| i.pointer.any_down());
        let d = self.last_layout.devices;
        // cards area = device panel inset (16, 92) / (-16, -56) — the same rect paint_devices uses for the board.
        let cards_w = (d.width() - 32.0).max(0.0);
        let cards_h = (d.height() - 148.0).max(0.0);
        let room = grid_height_room(self.state.snapshots.len(), cards_w, cards_h);
        let rule = check_panel_view_mode(self.state.view_mode == ViewMode::Grid, self.state.cfg.ui_view_mode_manual,
            self.auto_list_for_height, d.width(), room, mouse_down);
        match rule {
            ViewRule::Defer => {
                self.panel_view_check_at = Some(now + std::time::Duration::from_millis(crate::ui::layout_rules::PANEL_VIEW_CHECK_MS));
            }
            ViewRule::None | ViewRule::TooNarrow => {}
            ViewRule::AutoToList | ViewRule::AutoToGrid | ViewRule::WidthToGrid | ViewRule::WidthToList => {
                let auto = matches!(rule, ViewRule::AutoToList | ViewRule::AutoToGrid);
                let to_grid = matches!(rule, ViewRule::AutoToGrid | ViewRule::WidthToGrid);
                self.auto_list_for_height = auto_list_flag_after(rule, self.auto_list_for_height);
                self.apply_auto_view_mode(to_grid, auto, ctx);
            }
        }
    }

    /// _set_view_mode(mode, adjust_width=False, persist=True, auto) for an automatic decision: flips the view when
    /// it differs from cfg.ui_view_mode, persists the cfg (demo mode follows in memory only, like _persist_config).
    fn apply_auto_view_mode(&mut self, to_grid: bool, auto: bool, ctx: &egui::Context) {
        if !auto { self.auto_list_for_height = false; }
        let target = if to_grid { ViewMode::Grid } else { ViewMode::List };
        if self.state.view_mode == target { return; }
        self.state.view_mode = target;
        self.state.cfg.ui_view_mode = if to_grid { "grid".into() } else { "list".into() };
        if !self.state.demo {
            if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) {
                self.state.push_log("WARN", format!("保存配置失败：{e}"));
            }
        }
        ctx.request_repaint();
    }

    /// The single-shot timer side of the panel view rules (main_window.__init__ 876/881, resizeEvent 1138–1140,
    /// _on_splitter_moved 1267, _end_splitter_drag 1285, _adjust_panel_for_view 1218):
    ///  - a window size change between two painted frames restarts the 140 ms _panel_view_timer (resizeEvent);
    ///    the first painted frame only records the size, so the first-launch layout is not re-decided (Python's
    ///    first check sees the pre-balance 544 px splitter and keeps the grid view);
    ///  - the 120 ms _splitter_settle of the last drag frame expires → _schedule_panel_view_check (+140 ms);
    ///  - when the check deadline passes, tick_panel_view_check decides once on the current layout.
    /// Asks egui to repaint at the earliest pending deadline.
    pub(crate) fn poll_auto_view(&mut self, ctx: &egui::Context) {
        let now = std::time::Instant::now();
        let w = self.last_layout.window;
        if w.width() > 0.0 && w.height() > 0.0 {
            let size = (w.width(), w.height());
            let first = *self.auto_view_first_paint_at.get_or_insert(now);
            match self.auto_view_window {
                None => self.auto_view_window = Some(size),
                Some(prev) if (prev.0 - size.0).abs() > 0.01 || (prev.1 - size.1).abs() > 0.01 => {
                    self.auto_view_window = Some(size);
                    // A real resize after the startup settle restarts the 140 ms timer; the first 600 ms only
                    // record the frame's size (zoom factor application / window show settle).
                    if now.saturating_duration_since(first) >= std::time::Duration::from_millis(600) {
                        self.panel_view_check_at = Some(now + std::time::Duration::from_millis(crate::ui::layout_rules::PANEL_VIEW_CHECK_MS));
                    }
                }
                _ => {}
            }
        }
        if let Some(due) = self.splitter_settle_at {
            if now >= due {
                self.splitter_settle_at = None;
                self.panel_view_check_at = Some(now + std::time::Duration::from_millis(crate::ui::layout_rules::PANEL_VIEW_CHECK_MS));
            }
        }
        if let Some(due) = self.panel_view_check_at {
            if now >= due { self.tick_panel_view_check(ctx, now); }
        }
        if let Some(next) = [self.splitter_settle_at, self.panel_view_check_at].into_iter().flatten().min() {
            ctx.request_repaint_after(next.saturating_duration_since(now));
        }
    }

    /// main_window.__init__'s startup timer: a confirmed profile (cfg.ui_scan_confirmed with devices) connects
    /// 250 ms after the window opens, like Python's _later(250, self.connect_clicked). run_gui arms the deadline;
    /// this fires it even while the splash is still painted. Never double-connects: demo mode already connected
    /// at construction and an explicit scan/repair/settings reconnect during the splash leaves an engine behind.
    pub(crate) fn tick_startup_connect(&mut self, ctx: &egui::Context) {
        let Some(due) = self.startup_connect_at else { return; };
        let now = std::time::Instant::now();
        if now < due {
            ctx.request_repaint_after(due.saturating_duration_since(now));
            return;
        }
        self.startup_connect_at = None;
        if self.state.demo || self.state.connected || self.state.engine.is_some() { return; }
        if !crate::ui::state::startup_connect_wanted(&self.state.cfg) { return; }
        self.state.connect_real();
    }

    /// Execute everything the control port queued since the last frame and every small step whose hold time
    /// expired (Python: ControlServer → _run_control_step / QTimer.singleShot → _auto_zero). Called once per
    /// paint right after UiState::tick(); asks for a repaint at the next auto-zero deadline so the return to
    /// zero is not delayed while the window is idle.
    pub(crate) fn drain_control_requests(&mut self, ctx: &egui::Context) {
        self.drain_control_gas();
        self.drain_control_steps();
        if let Some(next) = self.control_zero_at.iter().map(|(_, t)| *t).min() {
            ctx.request_repaint_after(next.saturating_duration_since(std::time::Instant::now()));
        }
    }

    /// Run queued control-port set/zero steps and due auto-zeros through submit_manual_setpoint.
    pub(crate) fn drain_control_steps(&mut self) {
        let steps = std::mem::take(&mut self.state.control_set_requests);
        for (device_id, value, hold_s) in steps {
            self.run_control_step(&device_id, value, hold_s);
        }
        let now = std::time::Instant::now();
        let (due, rest): (Vec<_>, Vec<_>) = self.control_zero_at.drain(..).partition(|(_, t)| *t <= now);
        self.control_zero_at = rest;
        for (id, _) in due { self.control_auto_zero(&id); }
    }

    /// main_window._run_control_step: text = f"{value:.{decimals}f}"; INFO 「控制口：{label} → {text} {unit}
    /// （{hold_s:g} 秒后自动归零）」; the value goes through the same manual-setpoint request as the card
    /// editor (all of its gates, log lines and status detail apply); only hold_s > 0 arms the auto-zero.
    fn run_control_step(&mut self, device_id: &str, value: f64, hold_s: f64) {
        let Some(device) = self.state.cfg.devices.iter().find(|d| d.id == device_id).cloned() else { return; };
        let text = format!("{:.*}", device.decimals.max(0) as usize, value);
        self.state.push_log("INFO", format!("控制口：{} → {} {}（{} 秒后自动归零）", device.label, text, device.unit, hold_s));
        self.submit_manual_setpoint(device_id, &text);
        if hold_s > 0.0 {
            self.control_zero_at.push((device_id.to_string(), std::time::Instant::now() + std::time::Duration::from_secs_f64(hold_s)));
        }
    }

    /// main_window._auto_zero: INFO 「控制口：{label} 自动归零。」 then the same manual-setpoint request with "0"
    /// (so a disconnected / read-only / unconfirmed-full-scale window gets the manual-path WARN lines instead of
    /// a Rust-only 「自动归零失败」 wording).
    fn control_auto_zero(&mut self, device_id: &str) {
        let Some(device) = self.state.cfg.devices.iter().find(|d| d.id == device_id).cloned() else { return; };
        self.state.push_log("INFO", format!("控制口：{} 自动归零。", device.label));
        self.submit_manual_setpoint(device_id, "0");
    }

    /// main_window.change_device_gas + on_gas_finished: write the picked gas through the engine.
    /// Refused while disconnected (WARN log + toast). On success the UI config follows the engine,
    /// real hardware persists the config, a toast reports the engine message; failure logs WARN.
    pub fn change_gas_selected(&mut self, device_id: &str, gas: &str) {
        let Some(device) = self.state.cfg.devices.iter().find(|d| d.id == device_id).cloned() else { return; };
        if gas.is_empty() || device.gas == gas { return; }
        if !self.state.connected || self.state.engine.is_none() {
            self.state.push_log("WARN", format!("{}: 尚未连接，无法写入气体。", device.label));
            self.show_toast("尚未连接设备，气体未写入", "warn", 3000);
            return;
        }
        let result = self.state.engine.as_mut().map(|e| e.change_gas(device_id, gas));
        match result {
            Some((ok, msg)) => {
                if ok {
                    // main_window.on_gas_finished: a gas change rebuilds the cards → cancel a source pick.
                    self.cancel_source_pick();
                    if let Some(d) = self.state.cfg.devices.iter_mut().find(|d| d.id == device_id) { d.gas = gas.to_string(); }
                    if !self.state.demo {
                        let _ = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref());
                    }
                    // main_window.on_gas_finished 4243–4246: _persist_config(); _rebuild_cards() (→ _make_card logs the
                    // unit declarations); _append_log("INFO", message); show_toast(...).
                    self.state.log_card_unit_declarations();
                    self.state.push_log("INFO", msg.clone());
                    self.show_toast(format!("{}: {}", device.label, msg), "info", 3200);
                } else {
                    self.state.push_log("WARN", msg.clone());
                    self.show_toast(format!("{}: {}", device.label, msg), "warn", 4000);
                }
            }
            None => {}
        }
    }

    /// main_window._live_flow_reason: why a source binding must not change right now, or "" if it may.
    /// Only a commanded (non-zero) setpoint blocks a rebinding — the measured value sits in the noise floor
    /// even at rest, so it must not lock the columns.
    fn live_flow_reason(&self) -> String {
        for snap in &self.state.snapshots {
            if let Some(setpoint) = snap.setpoint {
                if setpoint.abs() > 1e-9 {
                    let (label, unit) = self.state.cfg.devices.iter().find(|d| d.id == snap.device_id)
                        .map(|d| (d.label.clone(), d.unit.clone())).unwrap_or_else(|| (snap.device_id.clone(), String::new()));
                    return format!("{label}: 设定 {} {unit}", alicat_core::util::format_g(setpoint, 6));
                }
            }
        }
        String::new()
    }

    /// main_window._block_source_change: WARN log + toast when any meter has a commanded non-zero setpoint.
    fn block_source_change(&mut self, action: &str, device_id: &str) -> bool {
        let reason = self.live_flow_reason();
        if reason.is_empty() { return false; }
        let label = self.state.cfg.devices.iter().find(|d| d.id == device_id && d.enabled).map(|d| d.label.clone()).unwrap_or_else(|| device_id.to_string());
        let message = format!("{label}: 有设备非零，禁止{action}（{reason}）。请先全部归零。");
        self.state.push_log("WARN", message);
        self.show_toast("有设备非零，请先全部归零再改来源列", "warn", 3200);
        true
    }

    /// main_window._declared_from_header: propose the gas/unit the source column declares (the header text
    /// plus the first 40 non-empty cells of that column), then report what would change. Gas differs → the
    /// column wins (device.gas rewritten, ok toast); unit differs → never overwrite the instrument, store the
    /// conversion factor as mapping.scale (warn toast); neither declared → warn toast asking to check.
    fn declared_from_header(&mut self, device_index: usize, header: &str, column: &str) -> Vec<String> {
        let mut notes: Vec<String> = Vec::new();
        let mut candidates: Vec<String> = vec![header.to_string()];
        if let Some(wb) = self.state.workbook.as_ref() {
            for cond in wb.conditions.iter().take(40) {
                if let Some(v) = cond.source_values.get(column) {
                    let text = match v { serde_json::Value::String(s) => s.clone(), serde_json::Value::Null => continue, other => other.to_string() };
                    let text = text.trim().to_string();
                    if !text.is_empty() { candidates.push(text); }
                }
            }
        }
        let gas = candidates.iter().find_map(|t| alicat_core::header_truth::detect_gas(t));
        let unit = candidates.iter().find_map(|t| alicat_core::header_truth::detect_unit(t));
        let (label, cur_gas, cur_unit, dev_id) = {
            let d = &self.state.cfg.devices[device_index];
            (if d.label.is_empty() { d.id.clone() } else { d.label.clone() }, d.gas.clone(), d.unit.clone(), d.id.clone())
        };
        if let Some(gas) = &gas {
            if alicat_core::protocol::normalize_gas(&cur_gas) != *gas {
                let previous = if cur_gas.is_empty() { "—".to_string() } else { cur_gas.clone() };
                self.state.cfg.devices[device_index].gas = gas.clone();
                notes.push(format!("气体 {previous} → {gas}"));
                self.show_toast(format!("{label}: 气体已按来源列覆写为 {gas}。"), "ok", 3200);
            }
        }
        if let Some(unit) = &unit {
            if alicat_core::units::normalize_unit(&cur_unit) != *unit {
                let declared = alicat_core::units::normalize_unit(unit);
                let factor = alicat_core::units::conversion_factor(&declared, &cur_unit);
                if let Some(f) = factor {
                    if let Some(m) = self.state.cfg.excel.mappings.iter_mut().find(|m| m.device_id == dev_id && m.enabled) { m.scale = f; }
                }
                notes.push(format!("来源列 {declared} → 设备 {cur_unit}") + &match factor {
                    Some(f) => format!("，软件 ×{} 换算", alicat_core::util::format_g(f, 6)),
                    None => "，倍率未知".to_string(),
                });
                self.show_toast(format!("{label}: 来源列单位 {declared} 与设备 {cur_unit} 不同，软件会自动换算，不改设备单位。"), "warn", 3600);
            }
        }
        if gas.is_none() && unit.is_none() {
            notes.push("来源列未声明单位与气体".to_string());
            self.show_toast(format!("{label}: 来源列没有单位与气体，请自行确认参数是否正确。"), "warn", 3800);
        } else if unit.is_none() {
            self.show_toast(format!("{label}: 来源列没有单位，请自行确认参数是否正确。"), "warn", 3600);
        } else if gas.is_none() {
            self.show_toast(format!("{label}: 来源列没有气体，请自行确认参数是否正确。"), "warn", 3600);
        }
        notes
    }

    /// main_window.change_device_source: bind (or re-bind) a device to a workbook source column.
    /// Rebinding only changes which number feeds the meter — nothing is pushed until 应用. Refused while any
    /// enabled meter has a commanded non-zero setpoint; a column belongs to exactly one device (the transfer is
    /// always unbind-then-bind); the header's declared gas/unit are applied via declared_from_header; the
    /// device's raw/target/errors are revalidated across every condition; the UI config is persisted.
    pub fn change_device_source(&mut self, device_id: &str, column: &str, header: &str) -> bool {
        if self.block_source_change("更换来源列", device_id) { return false; }
        let device_idx = self.state.cfg.devices.iter().position(|d| d.id == device_id && d.enabled);
        let device_label = device_idx.map(|i| self.state.cfg.devices[i].label.clone()).unwrap_or_else(|| device_id.to_string());
        // First-order error: a source column belongs to exactly one device. Reporting "量程超限" here would
        // describe a consequence, not the cause.
        if let Some(owner) = self.state.cfg.excel.mappings.iter().find(|m| m.enabled && m.column == column && m.device_id != device_id).map(|m| m.device_id.clone()) {
            let other = self.state.cfg.devices.iter().find(|d| d.id == owner && d.enabled).map(|d| d.label.clone()).unwrap_or_else(|| owner.clone());
            self.state.push_log("ERROR", format!("{device_label}: 不能关联 {column} · {header}，该列已绑定设备 {other}（{owner}）。请先解除该设备的关联，或为它选择另一列。"));
            self.state.status_detail = format!("来源列 {column} 已被 {other} 占用");
            return false;
        }
        // In-flow devices are reported in the log and on the card instead of a confirmation box: binding a
        // column does not write a flow value.
        let full_scale = device_idx.map(|i| self.state.cfg.devices[i].full_scale).unwrap_or(0.0);
        let actual = self.state.snapshots.iter().find(|s| s.device_id == device_id).filter(|s| s.online).and_then(|s| s.mass_flow);
        if alicat_core::physics::is_flowing(actual, full_scale) {
            self.state.push_log("WARN", format!("{device_label}: 设备仍在出流 {}，仅更换来源列，未下发任何数值。", alicat_core::util::format_g(actual.unwrap_or(0.0), 3)));
        }
        let parsed_unit = alicat_core::units::parse_declared_unit(header);
        let declared_unit = alicat_core::header_truth::detect_unit(header);
        let m_idx = match self.state.cfg.excel.mappings.iter().position(|m| m.device_id == device_id && m.enabled) {
            Some(i) => i,
            None => {
                self.state.cfg.excel.mappings.push(alicat_core::model::MappingConfig { device_id: device_id.to_string(), ..Default::default() });
                self.state.cfg.excel.mappings.len() - 1
            }
        };
        {
            let m = &mut self.state.cfg.excel.mappings[m_idx];
            m.column = column.to_string();
            m.header = header.to_string();
            m.unit = parsed_unit;
        }
        // A header that declares no unit leaves the scale at 1.0 (or its previous factor), which is only right
        // when the sheet already uses the device unit. Say so instead of letting a mismatch surface later.
        if !header.is_empty() && declared_unit.is_none() {
            let scale_now = self.state.cfg.excel.mappings[m_idx].scale;
            self.state.push_log("WARN", format!("{device_label}: 表头未声明单位，倍率保持 {}；请确认列值与设备单位一致。", alicat_core::util::format_g(scale_now, 6)));
        }
        if let Some(idx) = device_idx {
            let notes = self.declared_from_header(idx, header, column);
            if !notes.is_empty() {
                self.state.push_log("INFO", format!("{device_label}: 已按表头同步（{}）。", notes.join("；")));
            }
        }
        if !self.state.demo {
            if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) {
                self.state.push_log("WARN", format!("保存配置失败：{e}"));
            }
        }
        let mapping_now = self.state.cfg.excel.mappings[m_idx].clone();
        let devices = self.state.cfg.devices.clone();
        if let Some(wb) = self.state.workbook.as_mut() {
            alicat_core::excel::revalidate_device_mapping(&mut wb.conditions, &devices, &mapping_now);
        }
        let checked = self.state.workbook.as_ref().map(|wb| wb.conditions.iter().filter(|c| !self.state.cell_anomalies(c, column).is_empty()).count()).unwrap_or(0);
        self.state.push_log("INFO", format!("设备 {device_id}: 来源列改为 {column}；快速检查发现 {checked} 个异常单元格。"));
        let n_cond = self.state.conditions().len();
        if n_cond > 0 {
            let idx = self.state.selected_condition.unwrap_or(0).min(n_cond - 1);
            let target = self.state.conditions()[idx].targets.get(device_id).copied();
            let shown = target.map(|t| alicat_core::util::format_g(t, 6)).unwrap_or_else(|| "—".to_string());
            self.state.push_log("INFO", format!("{device_id}: 已关联，当前工况的目标值为 {shown}；按“应用”后才会下发。"));
        }
        true
    }

    /// main_window.unbind_device_source: drop a device's source-column binding. This is the only way to free
    /// a column for another device: a column in use is never stolen silently. Choosing a column IS the binding,
    /// so unbinding clears mapping.column and mapping.header, persists, recomputes the condition targets and logs.
    pub fn unbind_device_source(&mut self, device_id: &str) {
        if self.block_source_change("解除来源列绑定", device_id) { return; }
        let label = self.state.cfg.devices.iter().find(|d| d.id == device_id && d.enabled).map(|d| d.label.clone()).unwrap_or_else(|| device_id.to_string());
        let Some(m_idx) = self.state.cfg.excel.mappings.iter().position(|m| m.device_id == device_id && m.enabled) else {
            self.state.push_log("INFO", format!("{label}: 没有需要解除的来源列绑定。"));
            return;
        };
        let column = self.state.cfg.excel.mappings[m_idx].column.clone();
        if column.is_empty() {
            self.state.push_log("INFO", format!("{label}: 没有需要解除的来源列绑定。"));
            return;
        }
        self.state.cfg.excel.mappings[m_idx].column.clear();
        self.state.cfg.excel.mappings[m_idx].header.clear();
        if !self.state.demo {
            if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) {
                self.state.push_log("WARN", format!("保存配置失败：{e}"));
            }
        }
        let mappings = self.state.cfg.excel.mappings.clone();
        if let Some(wb) = self.state.workbook.as_mut() {
            alicat_core::excel::retarget_conditions(&mut wb.conditions, &mappings);
        }
        self.state.push_log("INFO", format!("{label}: 已解除来源列 {column} 的绑定，该列现在可供其他设备使用。"));
    }

    /// main_window._refresh_source_column_colors: a source column bound to a device carries that device's
    /// colour in the workbook header (94 % tint background + 4 px left bar) and the tooltip "{column} ← {label}".
    pub(crate) fn source_column_header(&self, letter: &str) -> Option<(Color32, String)> {
        if letter.is_empty() { return None; }
        let m = self.state.cfg.excel.mappings.iter().find(|m| m.enabled && !m.column.trim().is_empty() && m.column.trim().eq_ignore_ascii_case(letter))?;
        let di = self.state.cfg.devices.iter().position(|d| d.id == m.device_id)?;
        let label = self.state.cfg.devices[di].label.clone();
        Some((theme::device_color(di), format!("{} ← {}", m.column, label)))
    }

    /// main_window._begin_source_pick: start the “选来源列” pick mode for this card. Needs a loaded workbook
    /// with source columns, else WARN log + warn toast (notify 2800 ms). A pick already running for another
    /// card is cancelled first; called for the card that is already picking it is a no-op (drag start path).
    pub fn begin_source_pick(&mut self, device_id: &str) {
        let has_conditions = !self.state.conditions().is_empty();
        let has_columns = self.state.workbook.as_ref().map(|w| w.display_columns.iter().any(|(k, _)| {
            let letter = match k.split_once('!') { Some((_, l)) => l, None => k.as_str() };
            !letter.trim().is_empty()
        })).unwrap_or(false);
        if !has_conditions || !has_columns {
            self.state.push_log("WARN", "来源列来自工况表表头；请先打开 Excel，再选择来源列。".into());
            self.show_toast("请先打开 Excel 工况表", "warn", 2800);
            return;
        }
        if self.source_pick.as_deref() == Some(device_id) { return; }
        if !self.state.cfg.devices.iter().any(|d| d.id == device_id && d.enabled) { return; }
        if self.source_pick.is_some() { self.cancel_source_pick(); }
        self.source_pick = Some(device_id.to_string());
        // main_window._show_spotlight: the dimming overlay fades in over 130 ms (OutCubic) from 0 to 1.
        self.spotlight_start = Some(std::time::Instant::now());
    }

    /// A click on a card's source button toggles the pick mode: clicking the already-checked card's button
    /// again cancels (main_window._begin_source_pick: same device → _cancel_source_pick).
    pub fn toggle_source_pick(&mut self, device_id: &str) {
        if self.source_pick.as_deref() == Some(device_id) {
            self.cancel_source_pick();
            return;
        }
        self.begin_source_pick(device_id);
    }

    /// Leave the source-column pick mode (Esc, a second click on the checked button, or a completed pick).
    pub fn cancel_source_pick(&mut self) {
        self.source_pick = None;
        // main_window._cancel_source_pick: the spotlight overlay is hidden at once.
        self.spotlight_start = None;
    }

    /// components.SpotlightOverlay (main_window._show_spotlight): a full-window veil QColor(15, 23, 42, 80)
    /// (alpha scaled by the 130 ms OutCubic fade-in) with a rounded-14 hole over the workbook panel and
    /// condition table (_spotlight_hole), plus a 1 px #8FB4FF outline at alpha 220 around the hole expanded
    /// by 2 px with radius 16. A left click on the dimmed area cancels the pick (SpotlightOverlay.clicked →
    /// _cancel_source_pick); clicks inside the hole pass through to the table as before.
    fn paint_source_spotlight(&mut self, ui: &mut Ui, window: Rect) {
        if self.source_pick.is_none() { return; }
        let Some(start) = self.spotlight_start else { return; };
        let Some(hole_raw) = self.last_spotlight_hole else { return; };
        let elapsed = self.spotlight_override_ms.unwrap_or_else(|| start.elapsed().as_millis() as u64);
        let t = (elapsed as f32 / 130.0).clamp(0.0, 1.0);
        let opacity = 1.0 - (1.0 - t).powi(3);
        if t < 1.0 { ui.ctx().request_repaint_after(std::time::Duration::from_millis(16)); }
        if opacity <= 0.0 { return; }
        let hole = hole_raw.intersect(window);
        let p = ui.painter_at(window);
        let dim = Color32::from_rgba_unmultiplied(15, 23, 42, (80.0 * opacity).round() as u8);
        let top = Rect::from_min_max(window.min, pos2(window.max.x, hole.top()));
        let bottom = Rect::from_min_max(pos2(window.min.x, hole.bottom()), window.max);
        let left = Rect::from_min_max(pos2(window.min.x, hole.top()), pos2(hole.left(), hole.bottom()));
        let right = Rect::from_min_max(pos2(hole.right(), hole.top()), window.max);
        for r in [top, bottom, left, right] { if r.width() > 0.0 && r.height() > 0.0 { p.rect_filled(r, CornerRadius::ZERO, dim); } }
        // rounded-14 corners: the square corner minus the quarter disc, as a triangle fan from the corner point
        let r = 14.0_f32.min(hole.width() / 2.0).min(hole.height() / 2.0);
        if r > 0.5 {
            let corners = [(hole.left_top(), vec2(1.0, 1.0)), (hole.right_top(), vec2(-1.0, 1.0)), (hole.right_bottom(), vec2(-1.0, -1.0)), (hole.left_bottom(), vec2(1.0, -1.0))];
            for (c, dir) in corners {
                let centre = c + dir * r;
                let n = 8usize;
                let mut mesh = egui::Mesh::default();
                mesh.vertices.push(egui::epaint::Vertex { pos: c, uv: egui::epaint::WHITE_UV, color: dim });
                for k in 0..=n {
                    let a = std::f32::consts::FRAC_PI_2 * (k as f32 / n as f32);
                    let pos = pos2(centre.x - dir.x * r * a.cos(), centre.y - dir.y * r * a.sin());
                    mesh.vertices.push(egui::epaint::Vertex { pos, uv: egui::epaint::WHITE_UV, color: dim });
                }
                for k in 0..n { mesh.indices.extend_from_slice(&[0, (k + 1) as u32, (k + 2) as u32]); }
                p.add(egui::Shape::mesh(mesh));
            }
        }
        // outline: _path(2) with radius 14 + 2 = 16, pen QColor(143, 180, 255, 220) at the overlay opacity
        let pen = Color32::from_rgba_unmultiplied(143, 180, 255, (220.0 * opacity).round() as u8);
        p.rect_stroke(hole.expand(2.0), CornerRadius::same(16), Stroke::new(1.0, pen), egui::StrokeKind::Middle);
        // a left click on the dimmed area cancels the pick (the overlay mask lets clicks inside the hole through)
        let mut cancel = false;
        for (i, r) in [top, bottom, left, right].iter().enumerate() {
            if r.width() <= 0.0 || r.height() <= 0.0 { continue; }
            let resp = ui.interact(*r, ui.id().with(("spotlight_backdrop", i)), Sense::click());
            if resp.clicked() { cancel = true; }
        }
        if cancel { self.cancel_source_pick(); }
    }

    /// main_window._on_source_drag_started: pressing a source button and dragging past the threshold begins
    /// the pick mode for that card if it is not already picking (no workbook → the usual warning, no pick),
    /// and marks the drag active so the table column under the pointer is highlighted (_set_pick_hover).
    pub fn begin_source_drag(&mut self, device_id: &str) {
        self.begin_source_pick(device_id);
        if self.source_pick.as_deref() == Some(device_id) { self.source_drag_active = true; }
    }

    /// main_window._on_source_drag_finished + _column_at_global + _on_header_clicked: releasing a source-button
    /// drag over the header band or the rows area resolves to the column under the pointer — an eligible
    /// column binds the picking device via change_device_source, a letterless one (Sheet) only sets the status
    /// detail and keeps the pick; released anywhere else the pick is cancelled.
    pub fn finish_source_drag(&mut self, pos: Option<Pos2>) {
        self.source_drag_active = false;
        let (Some(pos), Some(area), Some(dev)) = (pos, self.last_pick_area, self.source_pick.clone()) else {
            if pos.is_some() { self.cancel_source_pick(); }
            return;
        };
        if !area.contains(pos) { self.cancel_source_pick(); return; }
        let hit = self.last_header_rects.iter().enumerate()
            .find(|(_, (_, r))| pos.x >= r.left() && pos.x <= r.right())
            .map(|(i, (letter, _))| (letter.clone(), self.last_header_labels.get(i).cloned().unwrap_or_default()));
        let Some((letter, label)) = hit else { self.cancel_source_pick(); return; };
        if letter.is_empty() {
            self.state.status_detail = "该列不能作为流量来源".to_string();
        } else {
            self.cancel_source_pick();
            self.change_device_source(&dev, &letter, &label);
        }
    }

    /// device_card._source_menu: the right-click menu of a card's source button — “选择来源列…” (behaves like
    /// a click on the button: begins the pick, or cancels it when this card is already picking) and “解除来源列
    /// 绑定” (only when this device has a bound column → unbind_device_source). Esc or a click outside closes it.
    fn paint_source_menu(&mut self, ui: &mut Ui) {
        let Some(menu) = self.source_menu.clone() else { return; };
        if ui.input(|i| i.key_pressed(egui::Key::Escape)) { self.source_menu = None; return; }
        let screen = ui.max_rect();
        let font = theme::regular(12.5);
        let items: [(&str, bool); 2] = [("选择来源列…", true), ("解除来源列绑定", menu.bound)];
        let text_w = items.iter().map(|(t, _)| widgets::text_width(ui, t, &font)).fold(0.0_f32, f32::max);
        let pad = 6.0_f32;
        let item_h = 30.0_f32;
        let w = (text_w + 30.0 + 14.0 + pad * 2.0).max(140.0);
        let h = items.len() as f32 * item_h + pad * 2.0;
        let x = menu.pos.x.min(screen.right() - w - 6.0).max(screen.left() + 6.0);
        let y = menu.pos.y.min(screen.bottom() - h - 6.0).max(screen.top() + 6.0);
        let rect = Rect::from_min_size(pos2(x, y), vec2(w, h));
        self.last_source_menu_rect = Some(rect);
        if !menu.just_opened {
            let backdrop = ui.interact(screen, ui.id().with("source_menu_backdrop"), Sense::click());
            if backdrop.clicked() {
                let inside = ui.ctx().pointer_interact_pos().map(|pos| rect.contains(pos)).unwrap_or(false);
                if !inside { self.source_menu = None; return; }
            }
        }
        let pop = ui.interact(rect, ui.id().with("source_menu"), Sense::click());
        let hover_pos = ui.ctx().pointer_hover_pos().filter(|pos| rect.contains(*pos));
        let inner = rect.shrink(pad);
        let p = ui.painter_at(rect.expand(1.0));
        p.rect_filled(rect, CornerRadius::same(8), Color32::from_rgb(0xD0, 0xD5, 0xDD));
        p.rect_filled(rect.shrink(1.0), CornerRadius::same(7), Color32::WHITE);
        let cp = ui.painter_at(inner);
        let mut clicked: Option<usize> = None;
        for (i, (text, enabled)) in items.iter().enumerate() {
            let ir = Rect::from_min_size(pos2(inner.left(), inner.top() + i as f32 * item_h), vec2(inner.width(), item_h));
            let hovered = *enabled && hover_pos.map(|pos| ir.contains(pos)).unwrap_or(false);
            if hovered { cp.rect_filled(ir, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
            let ink = if !*enabled { Color32::from_rgb(0x98, 0xA2, 0xB3) } else if hovered { Color32::from_rgb(0x1D, 0x4E, 0xD8) } else { Color32::from_rgb(0x1D, 0x29, 0x39) };
            widgets::text(&cp, pos2(ir.left() + 30.0, ir.center().y), Align2::LEFT_CENTER, text, font.clone(), ink);
            if hovered && pop.clicked() { clicked = Some(i); }
        }
        if let Some(0) = clicked {
            self.source_menu = None;
            self.toggle_source_pick(&menu.device_id);
        } else if let Some(1) = clicked {
            self.source_menu = None;
            self.unbind_device_source(&menu.device_id);
        } else if let Some(m) = self.source_menu.as_mut() { m.just_opened = false; }
    }

    /// Gas picker popup of a card header (device_card._gas_menu: the ~127 catalogue gases, the current
    /// gas checked; QMenu style background #FFFFFF, border #D0D5DD, radius 8, padding 5; items 30 px
    /// high, radius 5, text #1D2939; selected item #EFF4FF / #1D4ED8). Clicking an item picks it; a
    /// click elsewhere or Esc closes the popup.
    fn paint_gas_menu(&mut self, ui: &mut Ui) {
        let Some(menu) = self.gas_menu.clone() else { return; };
        if ui.input(|i| i.key_pressed(egui::Key::Escape)) { self.gas_menu = None; return; }
        let mut names = alicat_core::gases::gas_names();
        let current = self.state.cfg.devices.iter().find(|d| d.id == menu.device_id).map(|d| d.gas.clone()).unwrap_or_default();
        // Python _ensure_gas_menu: a gas missing from the catalogue is listed first
        if !current.is_empty() && !names.iter().any(|g| g == &current) { names.insert(0, current.clone()); }
        let anchor = self.last_gas_rects.iter().find(|(id, _)| *id == menu.device_id).map(|(_, r)| *r);
        let Some(btn) = anchor else { self.gas_menu = None; return; };
        let screen = ui.max_rect();
        let font = theme::regular(12.5);
        let text_w = names.iter().map(|n| widgets::text_width(ui, n, &font)).fold(0.0_f32, f32::max);
        let pad = 6.0_f32; // 5 px QMenu padding + 1 px border
        let item_h = 30.0_f32;
        let w = (text_w + 30.0 + 14.0 + pad * 2.0).max(130.0);
        let full_h = names.len() as f32 * item_h + pad * 2.0;
        let max_h = ((screen.bottom() - btn.bottom() - 10.0).min(380.0)).max(120.0);
        let h = full_h.min(max_h);
        let inner_h = (h - pad * 2.0).max(0.0);
        let max_scroll = (full_h - h).max(0.0);
        let x = if btn.left() + w > screen.right() - 6.0 { screen.right() - 6.0 - w } else { btn.left() };
        let rect = Rect::from_min_size(pos2(x, btn.bottom() + 2.0), vec2(w, h));
        self.last_gas_menu_rect = Some(rect);
        // The popup grabs the pointer like a Qt popup: a click anywhere outside closes it (the click that
        // opened the popup arrives on the opening frame and must not close it again).
        if !menu.just_opened {
            let backdrop = ui.interact(screen, ui.id().with("gas_menu_backdrop"), Sense::click());
            if backdrop.clicked() {
                let inside = ui.ctx().pointer_interact_pos().map(|pos| rect.contains(pos)).unwrap_or(false);
                if !inside { self.gas_menu = None; return; }
            }
        }
        let pop = ui.interact(rect, ui.id().with("gas_menu"), Sense::click());
        let hover_pos = ui.ctx().pointer_hover_pos().filter(|pos| rect.contains(*pos));
        let inner = rect.shrink(pad);
        let mut scroll = menu.scroll.clamp(0.0, max_scroll);
        let n = names.len();
        // Row under the pointer (if any); it takes the highlight like QMenu::item:selected.
        let mut hover_idx: Option<usize> = None;
        if let Some(pos) = hover_pos {
            let row = ((pos.y - inner.top() + scroll) / item_h).floor();
            if row >= 0.0 && (row as usize) < n { hover_idx = Some(row as usize); }
        }
        // Wheel over the popup scrolls the catalogue (clamped).
        if hover_pos.is_some() {
            let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
            if dy != 0.0 { scroll = (scroll - dy).clamp(0.0, max_scroll); }
        }
        // Keyboard (Qt QMenu): Up/Down move the highlight (wrapping), Home/End jump to the ends, Enter/Space
        // (or a click) picks the highlighted gas, Esc closes, typing a letter jumps to the next gas that
        // starts with it. The first frame highlights the current gas so Enter there is a harmless no-op.
        let mut active: Option<usize> = hover_idx.or(menu.active).or_else(|| names.iter().position(|g| *g == current));
        let mut moved = false;
        let mut key_commit = false;
        ui.input(|i| {
            for ev in &i.events {
                match ev {
                    egui::Event::Key { key, pressed: true, .. } => match key {
                        egui::Key::ArrowDown => { if n > 0 { active = Some(match active { Some(a) => (a + 1) % n, None => 0 }); moved = true; } }
                        egui::Key::ArrowUp => { if n > 0 { active = Some(match active { Some(a) => (a + n - 1) % n, None => n - 1 }); moved = true; } }
                        egui::Key::Home => { if n > 0 { active = Some(0); moved = true; } }
                        egui::Key::End => { if n > 0 { active = Some(n - 1); moved = true; } }
                        egui::Key::Enter | egui::Key::Space => { key_commit = true; }
                        _ => {}
                    },
                    egui::Event::Text(t) => {
                        let typed = t.trim();
                        if let Some(ch) = typed.chars().next() {
                            let up = ch.to_ascii_uppercase();
                            if up.is_ascii_alphanumeric() {
                                let start = active.map(|a| a + 1).unwrap_or(0);
                                for step in 0..n {
                                    let idx = (start + step) % n;
                                    if names[idx].to_ascii_uppercase().starts_with(up) { active = Some(idx); moved = true; break; }
                                }
                            }
                        }
                    }
                    _ => {}
                }
            }
        });
        if moved {
            if let Some(a) = active {
                let top = a as f32 * item_h;
                if top < scroll { scroll = top; }
                if top + item_h > scroll + inner_h { scroll = top + item_h - inner_h; }
                scroll = scroll.clamp(0.0, max_scroll);
            }
        }
        let p = ui.painter_at(rect.expand(1.0));
        p.rect_filled(rect, CornerRadius::same(8), Color32::from_rgb(0xD0, 0xD5, 0xDD));
        p.rect_filled(rect.shrink(1.0), CornerRadius::same(7), Color32::WHITE);
        let cp = ui.painter_at(inner);
        let mut clicked_idx: Option<usize> = None;
        let first = (scroll / item_h).floor().max(0.0) as usize;
        let last = (((scroll + inner_h) / item_h).ceil() as usize + 1).min(n);
        let check_ink = Color32::from_rgb(0x1D, 0x4E, 0xD8);
        for (i, g) in names.iter().enumerate().take(last).skip(first) {
            let ir = Rect::from_min_size(pos2(inner.left(), inner.top() + i as f32 * item_h - scroll), vec2(inner.width(), item_h));
            if ir.bottom() < inner.top() - 1.0 || ir.top() > inner.bottom() + 1.0 { continue; }
            let highlighted = Some(i) == active;
            if highlighted { cp.rect_filled(ir, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
            let ink = if highlighted { check_ink } else { Color32::from_rgb(0x1D, 0x29, 0x39) };
            widgets::text(&cp, pos2(ir.left() + 30.0, ir.center().y), Align2::LEFT_CENTER, g, font.clone(), ink);
            if *g == current {
                // checked action: the 14 px check indicator at the left of the row
                let cx = ir.left() + 10.0; let cy = ir.center().y;
                cp.line_segment([pos2(cx, cy), pos2(cx + 3.5, cy + 4.0)], Stroke::new(2.0, check_ink));
                cp.line_segment([pos2(cx + 3.5, cy + 4.0), pos2(cx + 10.0, cy - 4.0)], Stroke::new(2.0, check_ink));
            }
            if hover_idx == Some(i) && pop.clicked() { clicked_idx = Some(i); }
        }
        if full_h > h {
            // thin scroll indicator on the right edge when the catalogue is taller than the popup
            let track = Rect::from_min_size(pos2(rect.right() - 8.0, inner.top()), vec2(4.0, inner.height()));
            let thumb_h = (inner.height() * inner.height() / full_h).max(24.0).min(inner.height());
            let frac = (scroll / (full_h - h).max(1.0)).clamp(0.0, 1.0);
            let ty = track.top() + (track.height() - thumb_h) * frac;
            p.rect_filled(track, CornerRadius::same(2), Color32::from_rgb(0xE4, 0xE7, 0xEC));
            p.rect_filled(Rect::from_min_size(pos2(track.left(), ty), vec2(4.0, thumb_h)), CornerRadius::same(2), Color32::from_rgb(0xB0, 0xBC, 0xCB));
        }
        let commit = clicked_idx.or(if key_commit { active } else { None });
        if let Some(i) = commit {
            if i < n {
                let chosen = names[i].clone();
                self.gas_menu = None;
                self.change_gas_selected(&menu.device_id, &chosen);
                return;
            }
        }
        if let Some(m) = self.gas_menu.as_mut() {
            m.scroll = scroll;
            m.active = active;
            m.just_opened = false;
        }
    }

    /// main_window._shutdown_daemon (6209–6218): on a normal window exit a real profile with cfg.io_daemon
    /// (not demo) stops the I/O daemon through daemon_boot.stop_daemon (shutdown RPC: zero/hold then exit; waits up
    /// to 6 s; only a reachable daemon is contacted and logs 守护进程已安全归零并退出。 on success). Runs once.
    pub(crate) fn shutdown_daemon_on_exit(&mut self) {
        if self.daemon_shutdown_done || !self.state.cfg.io_daemon || self.state.demo { return; }
        self.daemon_shutdown_done = true;
        let cfg = self.state.cfg.clone();
        let mut msgs: Vec<String> = Vec::new();
        let _ = alicat_core::daemon_boot::stop_daemon(&cfg, &mut |m: &str| msgs.push(m.to_string()), 6.0);
        for m in msgs { self.state.push_log("INFO", m); }
    }

    /// True while a popup menu / prompt / combo list that owns the arrow and Enter keys is open over the main
    /// window (QMenu / CleanCombo popup keyboard grab); the main-window keyboard shortcuts stay out of its way.
    fn shortcut_overlay_open(&self) -> bool {
        self.gas_menu.is_some() || self.source_menu.is_some() || self.filter_open.is_some()
            || self.formula_prompt.is_some()
            || self.setpoint_edit_ctx.menu.is_some() || self.log_edit_ctx.menu.is_some()
            || self.dev_edit_ctx.menu.is_some() || self.cell_edit_ctx.menu.is_some()
    }

    /// main_window._save_layout (6198–6207), called from closeEvent 6263 before the window goes away: remember
    /// the window rectangle for the next launch. Python stores QMainWindow.saveGeometry().toBase64() in
    /// cfg.ui_window_geometry and QSplitter.saveState() in cfg.ui_splitter_state, then calls _persist_config()
    /// (a no-op in demo mode). Rust stores its own "rust:WxH@X,Y" record in ui_window_geometry (Qt blobs are
    /// ignored on read), does not write ui_splitter_state (the right panel is still the fixed-fraction layout)
    /// and, like _save_layout's try/except pass, never lets a failed write disturb the exit.
    pub(crate) fn save_layout_on_exit(&mut self) {
        if self.layout_saved_on_exit || self.dialog_only { return; }
        let Some((w, h, x, y)) = self.last_window_geometry else { return; };
        self.layout_saved_on_exit = true;
        let encoded = crate::ui::layout_rules::encode_window_geometry(w, h, x, y);
        // _save_layout also stores the splitter state: the painted right-column width as "rust:<px>" (a Qt blob
        // stays untouched when no real layout was painted, e.g. unit tests calling this without a frame).
        let encoded_split = {
            let rw = self.last_layout.devices.width();
            if rw >= 1.0 && self.last_layout.window.width() >= 1.0 { Some(crate::ui::layout_rules::encode_splitter_width(rw)) } else { None }
        };
        let geom_changed = self.state.cfg.ui_window_geometry != encoded;
        let split_changed = matches!(&encoded_split, Some(s) if self.state.cfg.ui_splitter_state != *s);
        if !geom_changed && !split_changed { return; }
        let mut cfg = self.state.cfg.clone();
        cfg.ui_window_geometry = encoded;
        if let Some(s) = encoded_split { cfg.ui_splitter_state = s; }
        if self.state.demo {
            // _persist_config: 演示 never writes the config file; the in-memory cfg still follows (_save_layout
            // assigns the fields before calling it).
            self.state.cfg = cfg;
        } else {
            let _ = self.state.apply_config_and_save(cfg);
        }
    }

    /// Dialog::size() for the current dialog. The Settings dialog grows with the working device count (see
    /// dialogs::settings_dialog_extra_for) because compact_settings._refresh_dashboard enlarges the dashboard strip
    /// with the device count; without the extra height the grown card would squeeze the tab pages below.
    pub(crate) fn dialog_size(&self) -> (f32, f32) {
        let (w, h) = self.dialog.size();
        if self.dialog == Dialog::Settings {
            let n = self.dialog_state.devices_draft.as_ref().map(|v| v.len()).unwrap_or(self.state.cfg.devices.len());
            (w, h + dialogs::settings_dialog_extra_for(n))
        } else { (w, h) }
    }

    pub fn paint(&mut self, ui: &mut Ui) {
        // Window rectangle for _save_layout: egui reports the inner size and the outer top-left in logical points.
        {
            let (inner, outer) = ui.ctx().input(|i| { let v = i.viewport(); (v.inner_rect, v.outer_rect) });
            if let Some(inner) = inner {
                let (w, h) = (inner.width(), inner.height());
                if w >= 1.0 && h >= 1.0 {
                    let (x, y) = outer.map(|o| (o.min.x, o.min.y)).unwrap_or((inner.min.x, inner.min.y));
                    self.last_window_geometry = Some((w, h, x, y));
                }
            }
        }
        // main_window.closeEvent: a spontaneous window close request is cancelled and opens the ExitConfirm dialog
        // (确认退出？ with 取消 / 确认退出 / 自动归零并退出); programmatic exits (confirmed by the user, or the memory
        // watchdog's exit step) go straight through.
        if ui.ctx().input(|i| i.viewport().close_requested()) && !self.exit_confirmed && !self.state.exit_requested {
            ui.ctx().send_viewport_cmd(egui::ViewportCommand::CancelClose);
            if self.dialog != Dialog::ExitConfirm { self.dialog = Dialog::ExitConfirm; }
            self.restart_prompt = false;
        }
        // main_window._check_memory exit step: `self.close()` after writing diagnostics and logging the ERROR line;
        // or the user confirmed exit in the ExitConfirm dialog.
        if self.state.exit_requested || self.exit_confirmed {
            // main_window.closeEvent 6267–6272 / 6310–6315: periodic timers stop and experiment_stats.close() runs
            // before the window goes away (idempotent once closed).
            self.state.close_stats_on_exit();
            // main_window.closeEvent 6263–6264: _save_layout() and _flush_config() run before the periodic timers
            // stop, the worker stops and the daemon shuts down — the window rectangle is recorded first.
            self.save_layout_on_exit();
            // ...then stop_worker() and _shutdown_daemon() (6209–6218): a real profile using the I/O daemon stops it
            // safely (shutdown RPC → zero/hold → exit, waits up to 6 s); demo mode / io_daemon = false skip it.
            self.shutdown_daemon_on_exit();
            ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
        }
        let ctx = ui.ctx().clone();
        self.ensure_boot(&ctx);
        self.state.tick();
        // main_window.__init__ _later(250, connect_clicked): a scan-confirmed real profile connects by itself
        self.tick_startup_connect(&ctx);
        // control-port requests (drain_bridge handed them over) take the same UI paths as the card controls:
        // set/zero → submit_manual_setpoint (Python _run_control_step / _auto_zero), gas → change_gas_selected
        self.drain_control_requests(&ctx);
        // a background 零点校验 may finish at any time (even with the dialog closed): restore the engine, log, refresh
        self.poll_diagnostics_tare();
        self.tick_dwell(&ctx);
        // main_window._source_shortcut (Esc → _cancel_source_pick), disabled while the inline setpoint editor
        // owns Esc and while a modal dialog is open (that Esc closes the dialog instead).
        if self.source_pick.is_some() && self.dialog == Dialog::None && self.manual_edit.is_none() && ui.input(|i| i.key_pressed(egui::Key::Escape)) {
            self.cancel_source_pick();
        }
        // Startup splash: shown briefly after boot; paints the 600x400 surface and returns early.
        if let Some(until) = self.splash_until {
            let now = std::time::Instant::now();
            if now < until {
                let remaining = until.duration_since(now).as_millis() as u64;
                let total = self.splash_total_ms.max(1);
                let elapsed = total.saturating_sub(remaining).min(total);
                let pct = self.splash_progress_override.unwrap_or((elapsed * 100 / total) as u32).min(100);
                let status = self.splash_status_override.clone().unwrap_or_else(|| match pct {
                    0..=29 => "正在准备…".to_string(), 30..=64 => "正在加载界面资源…".to_string(),
                    65..=91 => "正在检查配置与设备…".to_string(), _ => "就绪".to_string(),
                });
                self.paint_splash(ui, pct, &status);
                ctx.request_repaint_after(std::time::Duration::from_millis(40));
                return;
            }
            self.splash_until = None;
        }
        // main_window.showEvent → _later(1200, self._announce_recovery): the first visible main-window frame arms
        // the recovery announcement when the previous run left session.running behind.
        self.tick_recovery_announce(&ctx);
        self.sync_gauges(&ctx);
        // main_window keyboard shortcuts (887–891; README 快捷键 / docs/使用说明.md):
        //   W / ↑ → previous_condition, S / ↓ → next_condition, Return / Enter → apply_current, F12 → shut_all.
        // Qt ApplicationShortcut on the main window: inactive while a modal dialog is open. _on_manual_editing
        // (4479–4485) disables every navigation shortcut except F12 while a card's inline setpoint editor is active;
        // _on_table_edit_state (2466–2471) disables Return/Enter while a table cell editor is active. A focused text
        // editor keeps letters and Enter for itself and an open popup owns the arrow / Enter keys → those states
        // block the matching shortcut here (egui text_edit_focused()).
        if self.dialog == Dialog::None && !self.dialog_only && !self.shortcut_overlay_open() {
            let typing = ctx.text_edit_focused();
            let nav_blocked = typing || self.manual_edit.is_some() || self.cell_edit.is_some();
            let apply_blocked = nav_blocked; // manual edit + table cell edit both disable Return/Enter
            // QKeySequence("W") / "Return" / "F12" match the unmodified key only: Ctrl+W, Shift+Enter, … are other
            // sequences and must not trigger the slot. egui's key_pressed() ignores modifiers, so look at the key
            // events themselves (Event::Key.modifiers) — InputState.modifiers is not updated by raw Event::Key input.
            let plain_pressed = |key: egui::Key| ctx.input(|i| i.events.iter().any(|e| matches!(
                e, egui::Event::Key { key: k, pressed: true, modifiers, .. } if *k == key && !modifiers.any())));
            if !nav_blocked {
                if plain_pressed(egui::Key::W) || plain_pressed(egui::Key::ArrowUp) { self.previous_condition(); }
                else if plain_pressed(egui::Key::S) || plain_pressed(egui::Key::ArrowDown) { self.next_condition(); }
            }
            if !apply_blocked && plain_pressed(egui::Key::Enter) { self.apply_selected(); }
            if plain_pressed(egui::Key::F12) { let _ = self.shut_all(); }
        }
        let rect = ui.max_rect();
        let p = ui.painter_at(rect);
        p.rect_filled(rect, CornerRadius::ZERO, BG);
        let mut actions: Vec<Action> = Vec::new();
        let w = rect.width();
        let h = rect.height();

        // ------------------------------------------------------------- titlebar
        let title_h = 34.0;
        self.paint_titlebar(ui, Rect::from_min_size(rect.min, vec2(w, title_h)), &mut actions);

        // ------------------------------------------------------------- toolbar
        let toolbar = Rect::from_min_size(pos2(rect.left(), rect.top() + title_h), vec2(w, 46.0));
        // QToolBar { background:#FFFFFF; border:none; border-bottom:1px solid #E7ECF3; spacing:3px; padding:0 } + main_window._build_toolbar:
        // fixed height 46, layout margins (0,4,10,4), icon 18×18, ToolButtonTextBesideIcon
        p.rect_filled(toolbar, CornerRadius::ZERO, SURFACE);
        p.rect_filled(Rect::from_min_size(pos2(rect.left(), toolbar.bottom() - 1.0), vec2(w, 1.0)), CornerRadius::ZERO, Color32::from_rgb(0xE7, 0xEC, 0xF3));
        self.paint_toolbar(ui, toolbar, &mut actions);

        // ------------------------------------------------------------- layout
        let margin = 16.0;
        let gap = 12.0;
        let content_top = toolbar.bottom() + 12.0;
        let status_top = (rect.bottom() - 28.0).max(content_top + 200.0);
        let content = Rect::from_min_max(pos2(rect.left() + margin, content_top), pos2(rect.right() - margin, status_top - 10.0));
        let total_w = content.width() - gap;
        // main_window.main_split: an explicit splitter width (dragged / restored / toggled) wins; None uses the
        // automatic 52/48 balance of _balance_splitter (balanced_right_width, clamped). The offscreen probe of the
        // Python build (P5-REPORT part 159) measured the first-launch 1400×860 steady state as the grid view with a
        // ~48 % right column (640 px), so the old Rust-only right_frac defaults (0.353 / 0.449) are retired.
        let right_w = crate::ui::layout_rules::right_panel_width(self.state.view_mode == ViewMode::Grid, self.split_right_width, total_w);
        let left_w = total_w - right_w;
        let left_top = Rect::from_min_size(content.min, vec2(left_w, content.height() - 12.0 - 210.0));
        // the log card spans the left column only (previously it was drawn full-width and hidden behind the device card)
        let left_bottom = Rect::from_min_max(pos2(content.left(), left_top.bottom() + gap), pos2(left_top.right(), content.bottom()));
        let right = Rect::from_min_size(pos2(content.left() + left_w + gap, content.top()), vec2(right_w, content.height()));

        // QSplitter handle (main_window._splitter 417–424: handleWidth 6, transparent at rest, #DBEAFE on hover).
        // Dragging records a hand-set width (_note_splitter_drag: a hand-set ratio wins over the automatic
        // balance); split_right_width then drives right_panel_width from the next frame on.
        let handle = Rect::from_min_size(pos2(content.left() + left_w + (gap - crate::ui::layout_rules::SPLITTER_HANDLE_WIDTH) * 0.5, content.top()), vec2(crate::ui::layout_rules::SPLITTER_HANDLE_WIDTH, content.height()));
        let handle_resp = ui.interact(handle, egui::Id::new("alicat-main-splitter-handle"), egui::Sense::click_and_drag());
        self.splitter_hovered = handle_resp.hovered() || handle_resp.dragged();
        if self.splitter_hovered {
            p.rect_filled(handle, CornerRadius::ZERO, Color32::from_rgb(0xDB, 0xEA, 0xFE));
        }
        if handle_resp.dragged() {
            if let Some(pos) = ui.ctx().pointer_interact_pos() {
                self.split_right_width = Some(crate::ui::layout_rules::dragged_right_width(self.state.view_mode == ViewMode::Grid, pos.x, content.left(), total_w));
            }
            // main_window._on_splitter_moved 1267: every movement restarts _splitter_settle (120 ms → _end_splitter_drag
            // → _schedule_panel_view_check 140 ms → _check_panel_view_mode). A pending check of another origin is
            // dropped: the drag itself is still in progress (Python would see the held button and restart its timer).
            self.splitter_settle_at = Some(std::time::Instant::now() + std::time::Duration::from_millis(crate::ui::layout_rules::SPLITTER_SETTLE_MS));
            self.panel_view_check_at = None;
        }

        self.paint_workbook(ui, left_top, &mut actions);
        self.paint_logs(ui, left_bottom, &mut actions);
        self.paint_devices(ui, right, &mut actions);

        // ------------------------------------------------------------- status strip
        let strip = Rect::from_min_max(pos2(rect.left(), status_top), pos2(rect.right(), rect.bottom()));
        p.rect_filled(strip, CornerRadius::ZERO, TOOLBAR_BG);
        p.line_segment([pos2(rect.left(), strip.top()), pos2(rect.right(), strip.top())], Stroke::new(1.0, LINE));
        self.paint_status(ui, strip);
        self.last_layout = MainLayout { window: rect, toolbar, workbook: left_top, logs: left_bottom, devices: right, status: strip };
        // ------------------------------------------------------------- source-pick spotlight (dims all but the table)
        self.paint_source_spotlight(ui, rect);

        // Enter presses the dialog's default button (compact_device_dialog 224 save_btn.setDefault(True);
        // compact_settings 81 save.setDefault(True)): the one-shot flag is recomputed every frame and consumed by
        // paint_device / paint_settings exactly like a click on 保存. Never carried across frames.
        self.dialog_state.enter_save = false;
        // ------------------------------------------------------------- modal dialog
        if self.dialog != Dialog::None {
            let enter_pressed = ui.ctx().input(|i| i.key_pressed(egui::Key::Enter));
            let modal_child_open = self.dialog_state.error_prompt.is_some() || self.restart_prompt;
            // The 「需要重启」 message box only exists on top of the settings dialog; any other dialog change drops it.
            if self.restart_prompt && self.dialog != Dialog::Settings { self.restart_prompt = false; }
            // QMessageBox.critical of a refused save (compact_settings._save 675/679) grabs the keyboard: Esc, Enter
            // and Space all press its default OK button and touch nothing else of the dialog behind it.
            if self.dialog_state.error_prompt.is_some() {
                let dismiss = ui.ctx().input(|i| i.key_pressed(egui::Key::Escape) || i.key_pressed(egui::Key::Enter) || i.key_pressed(egui::Key::Space));
                if dismiss { self.apply_dialog_result(DialogResult::DismissErrorPrompt); }
            } else if self.restart_prompt && ui.ctx().input(|i| i.key_pressed(egui::Key::Enter)) {
                // With the 「需要重启」 box open Enter presses its default button (QMessageBox default role: the first
                // AcceptRole button 「重启」 is default — verified against PySide6 offscreen: isDefault True and
                // Return yields clickedButton == 重启; Space activates nothing there). RestartNow closes the message
                // box + settings dialog and requests the relaunch; it never falls through to the settings 保存
                // button underneath (modal_child_open was true at the start of this frame so enter_save stays off, and
                // the dialog is already closed by then).
                self.apply_dialog_result(DialogResult::RestartNow);
            } else if self.restart_prompt && ui.ctx().input(|i| i.key_pressed(egui::Key::Escape)) {
                // With the 「需要重启」 box open Esc is its reject button (稍后).
                self.apply_dialog_result(DialogResult::RestartLater);
            } else if self.dialog == Dialog::Diagnostics && self.dialog_state.diag_tare_confirm.is_some() && ui.ctx().input(|i| i.key_pressed(egui::Key::Enter)) {
                // compact_diagnostics._start_tare 572–575: yes = box.addButton("调零", QMessageBox.AcceptRole); then
                // box.setDefaultButton(box.addButton("取消", QMessageBox.RejectRole)) — the default button is explicitly
                // 取消. PySide6 offscreen probe (2026-12-26): 取消.isDefault() True, initial focus on 取消, Return → 取消,
                // Escape → 取消, Space → clickedButton None. Enter with this confirmation open therefore presses 取消:
                // only the confirmation card closes; the diagnostics dialog stays open and no DiagnosticTare is requested.
                // Esc is handled below (same cancel); Space does nothing (no branch). Enter never reaches a save here:
                // enter_save only applies to Dialog::Settings | Dialog::Device(_), and Diagnostics sets no default button.
                self.dialog_state.diag_tare_confirm = None;
            } else if (self.dialog_state.dev_src_popup.is_some() || self.dialog_state.excel_src_popup.is_some() || self.dialog_state.dev_combo_popup.is_some() || self.dialog_state.set_combo_popup.is_some() || self.dialog_state.diag_port_menu.is_some()) && ui.ctx().input(|i| i.key_pressed(egui::Key::Escape)) {
                // CleanCombo.keyPressEvent 194–198: Esc with the 来源列 dropdown list open hides only the list; the
                // device dialog stays open (the next Esc closes the dialog as usual). The diagnostics port_options
                // picker is the same CleanCombo (part 188): Esc closes only its candidate list, not the diagnostics
                // dialog; Enter with that list open picks the active candidate (paint_clean_combo_popup) and the
                // diagnostics dialog has no default button, so nothing else is pressed.
                self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog_state.diag_port_menu = None;
            } else if ui.ctx().input(|i| i.key_pressed(egui::Key::Escape)) && self.dialog_state.help_edit_ctx.menu.is_none() && !self.dialog_state.device_edit_menu_open() && !self.dialog_state.settings_edit_menu_open() {
                // Esc first closes an open edit context menu of the help search field (the popup grabs the keyboard);
                // only the next Esc closes the dialog.
                if self.dialog == Dialog::Diagnostics && self.dialog_state.diag_tare_confirm.is_some() {
                    // Esc rejects the 零点校验 confirmation (QMessageBox RejectRole) and leaves the diagnostics dialog open
                    self.dialog_state.diag_tare_confirm = None;
                } else if matches!(self.dialog, Dialog::Device(_)) && self.dialog_state.device_from_settings {
                    // compact_settings._edit_device: Esc in the embedded device dialog rejects it like 取消 and returns
                    // to the Settings dialog with the working copy untouched (the generic branch below would close it).
                    self.apply_dialog_result(DialogResult::Close);
                } else {
                    if self.dialog == Dialog::Scan { self.scan.close(); }
                    if self.dialog == Dialog::Import { self.import.close(); }
                    self.dialog = Dialog::None;
                    self.dialog_state.help_edit_ctx.reset();
                    self.dialog_state.reset_device_edit_ctxs();
                }
            }
            // Enter = default 保存 button of the Device / Settings dialogs (QDialog default button): only for those two
            // dialogs, only when no keyboard-grabbing child was open at the start of this frame (the refused-save
            // QMessageBox — Enter just dismissed it above — and the 「需要重启」 box), and not while a device-dialog edit
            // context menu is open or its closing press is pending (QMenu grabs the keyboard; Enter belongs to the menu).
            // Diagnostics / Help / About / ExitConfirm set no default save button in Python and ignore Enter here.
            if enter_pressed && !modal_child_open && self.dialog != Dialog::None
                && self.dialog_state.dev_src_popup.is_none() && self.dialog_state.excel_src_popup.is_none() && self.dialog_state.dev_combo_popup.is_none() && self.dialog_state.set_combo_popup.is_none() && matches!(self.dialog, Dialog::Settings | Dialog::Device(_))
                && !self.dialog_state.device_edit_menu_open() && !self.dialog_state.device_edit_blocked() && !self.dialog_state.settings_edit_menu_open() && !self.dialog_state.settings_edit_blocked() {
                self.dialog_state.enter_save = true;
            }
            if self.dialog != Dialog::None {
                // DiagnosticsDialog's 1 s QTimer refresh (dialog_only snapshot views freeze their hand-set state).
                if self.dialog == Dialog::Diagnostics && !self.dialog_only {
                    if self.dialog_state.diag_last_refresh.map(|t| t.elapsed() >= std::time::Duration::from_secs(1)).unwrap_or(true) {
                        self.refresh_diagnostics();
                    }
                    // collect a finished 链路自检 report after the 1 s refresh so its summary note stays visible for up to a second
                    self.poll_diagnostics_link();
                }
                let (dw, dh) = self.dialog_size();
                let dr = if self.dialog_only {
                    rect
                } else {
                    let _ = ui.interact(rect, ui.id().with("modal_scrim"), Sense::click());
                    let scrim = ui.painter_at(rect);
                    scrim.rect_filled(rect, CornerRadius::ZERO, Color32::from_black_alpha(80));
                    Rect::from_center_size(rect.center(), vec2(dw.min(rect.width() - 24.0), dh.min(rect.height() - 24.0)))
                };
                if self.dialog == Dialog::Scan {
                    self.scan.poll();
                    // main_window.on_scan_finished: the finished scan appends its completion line to the log
                    if let Some(msg) = self.scan.take_log() { self.state.push_log("INFO", msg); }
                    if let Some(outcome) = crate::ui::scan_dialog::paint(ui, dr, &self.state, &mut self.scan) {
                        self.apply_scan_outcome(outcome);
                    }
                } else if self.dialog == Dialog::Import {
                    if let Some(outcome) = crate::ui::import_dialog::paint(ui, dr, &mut self.import) {
                        self.apply_import_outcome(outcome);
                    }
                } else if let Some(result) = dialogs::paint(ui, dr, &self.state, self.dialog, &mut self.dialog_state, self.mark.as_ref(), &mut self.clipboard_has_text, self.clipboard_override.as_deref()) {
                    self.apply_dialog_result(result);
                }
                // compact_settings.SettingsDialog._save: the 「需要重启」 QMessageBox sits on top of the settings dialog.
                if self.restart_prompt && self.dialog == Dialog::Settings {
                    if let Some(result) = dialogs::paint_restart_prompt(ui, rect) { self.apply_dialog_result(result); }
                }
                // _save 675/679: a refused save's QMessageBox.critical (「设置校验失败」 / 「设置错误」) sits on top of
                // the settings dialog; its own scrim swallows clicks meant for the dialog underneath, and a text
                // field that still had focus must not receive the OK keystrokes (stop its text input while shown).
                if let Some((title, lines)) = self.dialog_state.error_prompt.clone() {
                    ui.ctx().memory_mut(|m| m.stop_text_input());
                    if let Some(result) = dialogs::paint_error_prompt(ui, rect, &title, &lines) { self.apply_dialog_result(result); }
                }
            }
        }

        // ------------------------------------------------------------- formula prompt (link sync)
        if self.formula_prompt.is_some() { self.paint_formula_prompt(ui, rect); }
        // ------------------------------------------------------------- linked workbook watcher
        // (QFileSystemWatcher + 400 ms coalescing timer + 0.8 s guard deferral)
        if self.state.source_linked && self.state.source_reload_at.is_some() && self.cell_edit.is_none() && self.formula_prompt.is_none() {
            self.poll_source_watch();
            if let Some(due) = self.state.source_reload_at { ctx.request_repaint_after(due.saturating_duration_since(std::time::Instant::now())); }
        } else if self.state.source_linked && self.state.source_reload_at.is_none() {
            // keep polling for external saves while the link is on (cheap stat call, throttled inside watch_tick)
            self.poll_source_watch();
        }
        // double-click apply scheduled by handle_cell_double_click (470 / 220 ms)
        if let Some(due) = self.pending_apply_at {
            let now = std::time::Instant::now();
            if now >= due { self.tick_pending_apply(now); } else { ctx.request_repaint_after(due.saturating_duration_since(now)); }
        }
        // ------------------------------------------------------------- actions
        for action in actions { self.handle_action(&ctx, action); }
        // ------------------------------------------------------------- automatic panel view check (QTimer 140 ms)
        self.poll_auto_view(&ctx);
        // ------------------------------------------------------------- gas picker popup (over the cards)
        if self.dialog == Dialog::None && self.gas_menu.is_some() { self.paint_gas_menu(ui); } else if self.gas_menu.is_none() { self.last_gas_menu_rect = None; }
        if self.dialog == Dialog::None && self.source_menu.is_some() { self.paint_source_menu(ui); } else if self.source_menu.is_none() { self.last_source_menu_rect = None; }
        // ------------------------------------------------------------- toast (above the status strip, top-most)
        if self.dialog == Dialog::None { self.paint_toast(ui, rect); }
        ctx.request_repaint_after(std::time::Duration::from_millis(200));
    }

    /// Runtime card inputs for one device: settle phase, recent samples and supply warning.
    fn card_inputs_for<'a>(&'a self, device: &alicat_core::model::DeviceConfig) -> CardInputs<'a> {
        CardInputs {
            settle: self.state.card_settle.get(&device.id).map(|t| t.phase).unwrap_or(""),
            recent: self.state.card_recent.get(&device.id).map(|v| v.as_slice()).unwrap_or(&[]),
            supply_warning: self.state.supply_warnings.get(&device.id),
        }
    }

    /// Show a transient confirmation card (replaces any previous toast, like components.py Toast).
    pub fn show_toast(&mut self, text: impl Into<String>, tone: &str, hold_ms: u64) {
        self.toast = Some(ToastState { text: text.into(), tone: tone.to_string(), until: std::time::Instant::now() + std::time::Duration::from_millis(hold_ms.max(1)), hold_ms });
    }

    fn paint_toast(&mut self, ui: &Ui, window: Rect) {
        let Some(t) = self.toast.clone() else { return };
        let now = std::time::Instant::now();
        if now >= t.until { self.toast = None; return; }
        // keep repainting so the toast disappears on time
        ui.ctx().request_repaint_after(t.until.saturating_duration_since(now));
        let font = theme::medium(12.0);
        let text_w = widgets::text_width(ui, &t.text, &font);
        let w = 14.0 + 14.0 + 8.0 + text_w + 16.0; // margins 14/16, icon 14, spacing 8
        let h = 14.0 + 9.0 + 9.0;                   // icon row + 9px vertical padding each side
        let r = toast_rect(window.width(), window.height(), w, h).translate(window.min.to_vec2());
        let clipped = r.intersect(window);
        let p = ui.painter_at(window);
        p.rect_filled(clipped, CornerRadius::same(10), Color32::from_rgb(0x10, 0x18, 0x28));
        let (glyph, color) = match t.tone.as_str() {
            "ok" => (Icon::CheckCircle, Color32::from_rgb(0x4A, 0xDE, 0x80)),
            "warn" => (Icon::Warning, Color32::from_rgb(0xFB, 0xBF, 0x24)),
            "error" => (Icon::Warning, Color32::from_rgb(0xFC, 0xA5, 0xA5)),
            _ => (Icon::Warning, Color32::from_rgb(0x4A, 0xDE, 0x80)),
        };
        let icon_rect = Rect::from_min_size(pos2(r.left() + 14.0, r.top() + 9.0), vec2(14.0, 14.0));
        widgets::icon(&p, icon_rect, glyph, color, 1.6);
        widgets::text(&p, pos2(r.left() + 14.0 + 14.0 + 8.0, r.center().y), Align2::LEFT_CENTER, &t.text, font, Color32::WHITE);
    }

    /// Re-run the diagnostics analysis for the open dialog (Python DiagnosticsDialog.refresh, 1 s timer): the system
    /// ports are re-enumerated at most every 5 s (PORT_REFRESH_S), findings re-analyzed, the summary time updated and
    /// any transient summary note cleared.
    /// main_window._tare_from_diagnostics + worker.tare, now asynchronous like Python's serial worker thread: read-only
    /// refuses with a WARN and never touches the engine; otherwise the guarded tare (confirm_zero_flow = true,
    /// min_interval_s = 600 — setpoint zero, flow zero, EEPROM budget, 10-minute rule) runs on a background thread while
    /// the UI keeps painting and 零点校验 stays disabled (diag_tare_waiting). The whole EngineHandle is moved into the
    /// thread and sent back with the result, so polling pauses meanwhile exactly as the busy Python worker stops polling.
    /// A missing engine (or a tare already running) logs the Rust fallback ERROR "{id}: 没有可用引擎" and appends the
    /// session event. A panicking tare is caught and reported as ERROR "RuntimeError: {msg}" (the engine handle is lost
    /// in that case). Commands issued while the tare runs find no engine and are not queued (unlike the Python worker's
    /// queued signals).
    pub(crate) fn start_diagnostics_tare(&mut self, device_id: String) {
        if self.state.read_only {
            self.state.push_log("WARN", "只读安全模式：未执行零点校验。".into());
            return;
        }
        let Some(engine) = self.state.engine.take() else {
            self.finish_diagnostics_tare(&device_id, false, format!("{device_id}: 没有可用引擎"));
            return;
        };
        self.dialog_state.diag_tare_waiting = true;
        let (tx, rx) = std::sync::mpsc::channel::<(Option<crate::ui::state::EngineHandle>, (bool, String))>();
        let id_for_thread = device_id.clone();
        std::thread::spawn(move || {
            let outcome = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
                let mut engine = engine;
                let result = engine.tare_device(&id_for_thread, true, 600.0);
                (engine, result)
            }));
            match outcome {
                Ok((engine, result)) => { let _ = tx.send((Some(engine), result)); }
                Err(payload) => {
                    let msg = if let Some(s) = payload.downcast_ref::<&str>() { (*s).to_string() }
                        else if let Some(s) = payload.downcast_ref::<String>() { s.clone() }
                        else { "unknown panic".to_string() };
                    let _ = tx.send((None, (false, format!("RuntimeError: {msg}"))));
                }
            }
        });
        self.diag_tare_job = Some(DiagTareJob { device_id, rx });
    }

    /// Collect a finished background 零点校验 on the UI thread (Python on_tare_finished; called every paint frame, also
    /// with the dialog closed). Non-blocking: true when a finished job was consumed — the engine handle is put back and
    /// the result is logged / the session event appended / the dialog refreshed — or when the sender is gone (reported as
    /// ERROR "{id}: 零点校验线程意外结束").
    pub(crate) fn poll_diagnostics_tare(&mut self) -> bool {
        let Some(job) = self.diag_tare_job.as_ref() else { return false; };
        match job.rx.try_recv() {
            Ok((engine, (ok, message))) => {
                let device_id = self.diag_tare_job.take().map(|j| j.device_id).unwrap_or_default();
                if let Some(engine) = engine { self.state.engine = Some(engine); }
                self.finish_diagnostics_tare(&device_id, ok, message);
                true
            }
            Err(std::sync::mpsc::TryRecvError::Empty) => false,
            Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                let device_id = self.diag_tare_job.take().map(|j| j.device_id).unwrap_or_default();
                self.finish_diagnostics_tare(&device_id, false, format!("{device_id}: 零点校验线程意外结束"));
                true
            }
        }
    }

    /// Python on_tare_finished: _append_log("INFO" if ok else "ERROR", message) and session.event(level,
    /// "零点校验：{message}", device=device_id); when the dialog exists its button is re-enabled (diag_tare_waiting =
    /// false) and refresh() runs. Restoring the engine handle is done by poll_diagnostics_tare before calling this.
    pub(crate) fn finish_diagnostics_tare(&mut self, device_id: &str, ok: bool, message: String) {
        let level = if ok { "INFO" } else { "ERROR" };
        self.state.push_log(level, message.clone());
        if let Some(logger) = self.state.logger.as_mut() {
            logger.event(level, &format!("零点校验：{message}"), "", device_id);
        }
        if self.diag_tare_job.is_none() { self.dialog_state.diag_tare_waiting = false; }
        if self.dialog == Dialog::Diagnostics { self.refresh_diagnostics(); }
    }
    pub(crate) fn refresh_diagnostics(&mut self) {
        use alicat_core::diagnostics::analyze;
        let stale = self.dialog_state.diag_ports_at.map(|t| t.elapsed() >= std::time::Duration::from_secs(5)).unwrap_or(true);
        if stale {
            self.dialog_state.diag_ports = Some(crate::ui::dialogs::diagnostics_system_ports());
            self.dialog_state.diag_ports_at = Some(std::time::Instant::now());
        }
        let new_findings = analyze(&self.state.cfg, &self.state.snapshots, self.dialog_state.diag_ports.as_deref(), self.state.connected, self.state.read_only);
        // Python _fill_issues rebuilds the cards only when the findings signature (severity, title, detail, fix_hint)
        // changes; the cards own the port_options pickers, so a changed signature resets the chosen candidates and
        // closes an open dropdown (an unchanged signature keeps them).
        let sig_before: Vec<(String, String, String, String)> = self.dialog_state.diagnostics.iter().map(|f| (f.severity.clone(), f.title.clone(), f.detail.clone(), f.fix_hint.clone())).collect();
        let sig_after: Vec<(String, String, String, String)> = new_findings.iter().map(|f| (f.severity.clone(), f.title.clone(), f.detail.clone(), f.fix_hint.clone())).collect();
        if sig_before != sig_after {
            self.dialog_state.diag_port_pick.clear();
            self.dialog_state.diag_port_menu = None;
            // rebuilt cards (Python _fill_issues clears and re-inserts the widgets inside the scroll area) start at the top
            self.dialog_state.diag_issues_scroll = 0.0;
            self.dialog_state.diag_issues_drag = None;
        }
        self.dialog_state.diagnostics = new_findings;
        self.dialog_state.diag_summary_override = None;
        self.dialog_state.diag_refreshed_at = chrono::Local::now().format("%H:%M:%S").to_string();
        self.dialog_state.diag_last_refresh = Some(std::time::Instant::now());
    }

    /// Collect a finished 链路自检 result on the UI thread (Python _on_link_report / _on_link_done). Non-blocking: returns
    /// true when a payload was consumed or the sender is gone (then the button is re-enabled).
    pub(crate) fn poll_diagnostics_link(&mut self) -> bool {
        let Some(rx) = self.dialog_state.diag_link_rx.as_ref() else { return false; };
        match rx.try_recv() {
            Ok(payload) => { self.dialog_state.diag_link_rx = None; self.apply_diagnostics_link_report(payload); true }
            Err(std::sync::mpsc::TryRecvError::Empty) => false,
            Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                self.dialog_state.diag_link_rx = None;
                self.dialog_state.diag_link_running = false;
                true
            }
        }
    }

    /// Python DiagnosticsDialog._on_link_report: format the payload with format_link_report; when payload.error is
    /// present append 自检本身出错：{error}; save the payload as pretty JSON to link-check.json in the logs directory
    /// (Python logs_dir() / link-check.json; save failures are ignored) and append 报告已保存：{path} on success; replace
    /// the link_panel text, re-enable 链路自检 (running = false) and set the summary 链路自检：全部正常 / 有端口未通过.
    pub(crate) fn apply_diagnostics_link_report(&mut self, payload: serde_json::Value) {
        let mut text = crate::ui::dialogs::format_link_report(&payload);
        if let Some(err) = payload.get("error").and_then(|v| v.as_str()) {
            if !err.is_empty() { text.push_str("\n\n自检本身出错："); text.push_str(err); }
        }
        let dir = self.dialog_state.diag_report_dir.clone().unwrap_or_else(alicat_core::config::logs_dir);
        let path = dir.join("link-check.json");
        if let Ok(json) = serde_json::to_string_pretty(&payload) {
            if std::fs::write(&path, json).is_ok() { text.push_str(&format!("\n\n报告已保存：{}", path.display())); }
        }
        self.dialog_state.diag_link_text = Some(text);
        self.dialog_state.diag_link_running = false;
        self.dialog_state.diag_link_rx = None;
        self.dialog_state.diag_link_scroll = 0.0;
        let ok = payload.get("ok").and_then(|v| v.as_bool()).unwrap_or(false);
        self.dialog_state.diag_summary_override = Some(format!("链路自检：{}", if ok { "全部正常" } else { "有端口未通过" }));
    }

    /// Diagnostics 链路自检 start (Python DiagnosticsDialog._start_link_check + LinkCheckThread): disable the button
    /// (text 自检中…), show 正在自检串口，约需 5-10 秒… in the link_panel and run alicat_core::linkcheck::link_check; a
    /// panic becomes an error payload like LinkCheckThread.run's except Exception, and MainView::poll_diagnostics_link
    /// collects the finished payload.
    ///
    /// The check must reuse the serial transports this application already holds (Python main_window._live_transports:
    /// "The self test runs inside this process, which already owns the ports; hand it the live transports so it reports
    /// the real link instead of 拒绝访问" — on ustc-mw the old live=None path failed with Access Denied on COM3/COM4
    /// while alicatd was polling them):
    ///  - I/O daemon mode: alicatd owns the ports, so a short-lived second RPC connection (fresh DaemonEngine on the
    ///    same host/port) asks it to run the check on its live transports; the window's own engine socket is untouched
    ///    and the report arrives through the channel like any other thread payload;
    ///  - direct in-process engine with open serial transports: run it right here on those transports (the live path
    ///    skips the 2 s passive listen and just polls the units, well under a second) and apply the report at once;
    ///  - demo simulator / disconnected / no engine: detached cfg-only thread (the ports are free, so it opens them).
    pub(crate) fn start_diagnostics_link(&mut self) {
        if self.dialog_state.diag_link_rx.is_some() { return; }
        self.dialog_state.diag_link_running = true;
        self.dialog_state.diag_link_text = Some("正在自检串口，约需 5-10 秒…".to_string());
        self.dialog_state.diag_link_scroll = 0.0;
        if let Some(engine) = self.state.engine.as_mut() {
            if let Some(payload) = engine.link_check_live_in_process() {
                self.apply_diagnostics_link_report(payload);
                return;
            }
        }
        let cfg = self.state.cfg.clone();
        let endpoint = self.state.engine.as_ref().and_then(|e| e.daemon_endpoint());
        let (tx, rx) = std::sync::mpsc::channel::<serde_json::Value>();
        std::thread::spawn(move || {
            let payload = match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                if let Some((host, port)) = endpoint {
                    let mut client = alicat_core::daemon_client::DaemonEngine::new(&host, port, true);
                    match client.link_check() {
                        Ok(payload) => payload,
                        Err(e) => serde_json::json!({"ok": false, "ports": [], "error": e.to_string()}),
                    }
                } else {
                    alicat_core::linkcheck::link_check(&cfg, None)
                }
            })) {
                Ok(payload) => payload,
                Err(panic) => {
                    let msg = panic.as_ref().downcast_ref::<&str>().map(|s| s.to_string())
                        .or_else(|| panic.as_ref().downcast_ref::<String>().cloned())
                        .unwrap_or_else(|| "自检线程异常".to_string());
                    serde_json::json!({"ok": false, "ports": [], "error": format!("RuntimeError: {msg}")})
                }
            };
            let _ = tx.send(payload);
        });
        self.dialog_state.diag_link_rx = Some(rx);
    }

    /// Collect live findings (diagnostics::analyze) and open the diagnostics dialog.
    fn open_diagnostics(&mut self) {
        self.dialog_state.diag_tab = 0;
        self.dialog_state.diag_ports = None;
        self.dialog_state.diag_ports_at = None;
        self.dialog_state.diag_last_refresh = None;
        self.dialog_state.diag_refreshed_at.clear();
        self.dialog_state.diag_summary_override = None;
        self.dialog_state.diag_raw_scroll = 0.0;
        self.dialog_state.diag_cfg_scroll = 0.0;
        // a newly opened dialog starts with no selected device row and no pending 零点校验 confirmation
        // (Python builds a fresh DiagnosticsDialog: currentRow -1, _tare_waiting False)
        self.dialog_state.diag_selected_device = None;
        self.dialog_state.diag_tare_waiting = false;
        self.dialog_state.diag_tare_confirm = None;
        // a fresh dialog starts with link_panel hidden and 链路自检 enabled; a still-running background check is left to
        // finish orphaned (Python _detach_link_check keep_alive) and its report is discarded.
        self.dialog_state.diag_link_rx = None;
        self.dialog_state.diag_link_running = false;
        self.dialog_state.diag_link_text = None;
        self.dialog_state.diag_link_scroll = 0.0;
        // port_options pickers start again at their first candidate and no dropdown is open
        self.dialog_state.diag_port_pick.clear();
        self.dialog_state.diag_port_menu = None;
        self.dialog_state.diag_issues_scroll = 0.0;
        self.dialog_state.diag_issues_drag = None;
        self.dialog_state.diag_tip_hover = None;
        self.dialog_state.diag_tip_since = None;
        self.dialog_state.diag_devices_scroll = 0.0;
        self.dialog_state.diag_devices_drag = None;
        self.dialog_state.diag_ports_scroll = 0.0;
        self.dialog_state.diag_ports_drag = None;
        self.dialog_state.diag_selected_port = None;
        self.dialog_state.diag_sel = None;
        self.dialog_state.diag_sel_drag = false;
        self.dialog_state.diag_ctx = None;
        self.dialog_state.error = None; self.dialog_state.error_prompt = None;
        self.refresh_diagnostics();
        self.dialog = Dialog::Diagnostics;
        self.state.push_log("INFO", "诊断完成：已生成诊断结果".into());
    }

    /// Python DiagnosticsDialog._report_text(): the plain-text diagnostics report used by 复制报告 and 导出报告….
    pub(crate) fn diagnostic_report_text(&self) -> String {
        use crate::ui::dialogs::{diag_severity_label, diagnostics_config_text, diagnostics_device_rows};
        let snaps = &self.state.snapshots;
        let online = snaps.iter().filter(|s| s.online).count();
        let mut lines: Vec<String> = vec![
            format!("诊断报告  {} {}", "Alicat Manifold Vision", env!("CARGO_PKG_VERSION")),
            format!("生成时间  {}", chrono::Local::now().format("%Y-%m-%d %H:%M:%S")),
            format!("设备      {online}/{} 在线", snaps.len()),
            String::new(),
            "== 问题 ==".to_string(),
        ];
        if self.dialog_state.diagnostics.is_empty() { lines.push("没有发现需要处理的问题。".to_string()); }
        for f in &self.dialog_state.diagnostics {
            lines.push(format!("[{}] {}", diag_severity_label(&f.severity), f.title));
            if !f.detail.is_empty() { lines.push(format!("        {}", f.detail)); }
        }
        lines.push(String::new());
        lines.push("== 系统串口 ==".to_string());
        let ports = self.dialog_state.diag_ports.clone().unwrap_or_default();
        if ports.is_empty() { lines.push("未发现系统串口。".to_string()); }
        for p in &ports {
            lines.push(format!("{} | {} | VID:PID={}:{} | S/N={}", p.device, p.description, p.vid, p.pid, p.serial_number));
        }
        lines.push(String::new());
        lines.push("== 设备 ==".to_string());
        lines.push("设备 | Unit | 在线 | 气体 | 设定 | 实际 | 偏差 % | 延迟 | 状态 / 错误".to_string());
        for (values, tooltip) in diagnostics_device_rows(&self.state) {
            lines.push(values.join(" | "));
            if !tooltip.is_empty() { lines.push(format!("     {}", tooltip.replace('\n', " · "))); }
        }
        lines.push(String::new());
        lines.push("== 配置（供技术支持排查）==".to_string());
        lines.push(diagnostics_config_text(&self.state));
        lines.join("\n")
    }

    /// Write the diagnostics report as UTF-8 text (Python _export_report's open(path, "w", encoding="utf-8")).
    pub(crate) fn write_diagnostic_report(&self, path: &std::path::Path) -> Result<(), String> {
        std::fs::write(path, self.diagnostic_report_text()).map_err(|e| e.to_string())
    }

    pub(crate) fn handle_action(&mut self, ctx: &egui::Context, action: Action) {
        match action {
            Action::OpenExcel => { self.cancel_source_pick(); self.pick_excel(); },
            Action::ShowColumns => { self.cancel_source_pick(); self.reopen_import_preview(); },
            Action::LocateCurrent => self.locate_current(),
            Action::ToggleSourceLink => self.toggle_source_link(),
            Action::Reload => {
                // Python reload_excel reloads the table/cards → cancel a source pick.
                self.cancel_source_pick();
                // Python reload_excel: cfg.excel.path -> load_excel(path, interactive=True); empty -> choose_excel()
                let path = self.state.cfg.excel.path.clone();
                if path.is_empty() { self.pick_excel(); } else { self.open_import_dialog(&path); }
            }
            Action::Scan => { self.open_scan_dialog(); }
            Action::Settings => { self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog = Dialog::Settings; self.dialog_state.settings_tab = 0; self.dialog_state.serial_draft = None; self.dialog_state.safety_draft = None; self.dialog_state.display_draft = None; self.dialog_state.excel_draft = None; self.dialog_state.devices_draft = None; self.dialog_state.dash_selected = None; self.dialog_state.device_from_settings = false; self.dialog_state.error = None; self.dialog_state.error_prompt = None; self.dialog_state.settings_apply_requested = false; self.dialog_state.settings_applied_at = None; self.dialog_state.settings_restart_pending_apply = false; }
            Action::Diagnostics => { self.open_diagnostics(); }
            Action::ToggleDemo => { self.state.toggle_demo(); self.cancel_source_pick(); },
            Action::ToggleReadOnly => self.toggle_read_only(),
            Action::Help => {
                // Python show_help builds a fresh HelpDialog(self) every time: empty search, topic 0, top
                self.dialog = Dialog::Help;
                self.dialog_state.help_topic = 0;
                self.dialog_state.help_search.clear();
                self.dialog_state.help_scroll = 0.0;
                self.dialog_state.help_edit_ctx.reset();
            }
            Action::About => { self.dialog = Dialog::About; }
            Action::OpenDevice(i) => { self.dialog_state.device_drafts.clear(); self.dialog_state.device_feedback = None; self.dialog_state.dev_src_popup = None; self.dialog_state.excel_src_popup = None; self.dialog_state.dev_combo_popup = None; self.dialog_state.set_combo_popup = None; self.dialog = Dialog::Device(i); self.dialog_state.device_tab = i; self.dialog_state.device_from_settings = false; self.dialog_state.device_draft = None; self.dialog_state.error = None; self.dialog_state.reset_device_edit_ctxs(); }
            Action::ToggleLogSearch => { self.state.log_search_open = !self.state.log_search_open; if !self.state.log_search_open { self.state.log_search.clear(); self.log_edit_ctx.reset(); } }
            // main_window.previous_condition / next_condition (3720–3739; docs/使用说明.md §3 items 4–5, 9): with
            // read-only off these step AND apply the condition (next applies the current row first when nothing has
            // been applied yet); read-only only moves the preview row. (Rust used to only select the neighbouring row.)
            Action::PrevCondition => self.previous_condition(),
            Action::NextCondition => self.next_condition(),
            Action::Apply => self.apply_selected(),
            Action::AutoStep => { let on = !self.state.auto_step; self.state.set_auto_step(on); self.state.action_note = if on { "自动步进：开".into() } else { "自动步进：关".into() }; }
            Action::ShutAll => { self.shut_all(); },
            Action::ClearLogs => { self.state.logs.clear(); }
            Action::CopyLogs => {
                // log_panel.copy_visible + toPlainText: only the rows currently visible (log filter tab and
                // search applied), formatted "[stamp] LEVEL message"; the copied signal raises a toast
                // (main_window._on_logs_copied): "已复制 N 条日志到剪贴板" or warn "没有可复制的日志".
                let visible: Vec<&LogEntry> = self.state.logs.iter()
                    .filter(|e| self.state.log_filter.matches(e) && self.state.log_matches_search(e)).collect();
                let text = visible.iter().map(|e| format!("[{}] {} {}", e.time, log_level_token(&e.level), e.text))
                    .collect::<Vec<_>>().join("\n");
                ctx.copy_text(text);
                let n = visible.len();
                if n > 0 { self.show_toast(format!("已复制 {n} 条日志到剪贴板"), "ok", 1800); }
                else { self.show_toast("没有可复制的日志", "warn", 1800); }
            }
            Action::LogFilter(f) => self.state.log_filter = f,
            Action::SelectCondition(i) => {
                if self.state.selected_condition != Some(i) {
                    let prev = self.state.selected_condition;
                    self.select_prev = prev;
                    // R296 (#7): Python select_index → _sync_row_indicator(animate=previous != index) — the marker
                    // slides on every selection change (click, sheet rail, locate, prev/next), not just double-click.
                    if let Some(p) = prev { self.start_row_slide(p, i, true); }
                }
                self.state.selected_condition = Some(i);
            }
            Action::ToggleGrid => {
                // main_window._rebuild_after_mode_switch → _rebuild_cards: switching view cancels a source pick.
                self.cancel_source_pick();
                self.state.view_mode = match self.state.view_mode { ViewMode::List => ViewMode::Grid, ViewMode::Grid => ViewMode::List };
                self.scroll_cards = 0.0;
                // main_window._on_view_toggle (1431–1438): the explicit pick flips cfg.ui_view_mode, sets
                // ui_view_mode_manual = true ("an explicit pick wins over the panel-width rule from here on") and
                // calls _persist_config() — which skips saving in demo mode (3938–3939). The in-memory cfg still
                // follows the toggle in demo mode (diagnostics 配置页 etc. read cfg.ui_view_mode).
                self.state.cfg.ui_view_mode = match self.state.view_mode { ViewMode::List => "list".into(), ViewMode::Grid => "grid".into() };
                self.state.cfg.ui_view_mode_manual = true;
                if !self.state.demo {
                    if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) {
                        self.state.push_log("WARN", format!("保存配置失败：{e}"));
                    }
                }
                // main_window._on_view_toggle → _set_view_mode(mode, adjust_width=True) → _adjust_panel_for_view:
                // every toggle hands the new view its own target width (_panel_target_width 650 list / 480 grid,
                // clamped), whether or not the splitter was dragged before — also when a balanced default was in
                // use (the offscreen probe measured grid→list ≈650 target / list→grid 480). total <= 0 (no layout
                // painted yet) keeps whatever width was there.
                // _set_view_mode(auto=False) clears the height-fallback state (_auto_list_for_height = False).
                self.auto_list_for_height = false;
                if self.last_layout.window.width() > 0.0 {
                    let total = (self.last_layout.window.width() - 32.0 - 12.0).max(0.0);
                    if total > 0.0 {
                        let is_list = self.state.view_mode == ViewMode::List;
                        if let Some(w) = crate::ui::layout_rules::toggled_right_panel_width(is_list, total, self.split_right_width.unwrap_or(0.0)) {
                            self.split_right_width = Some(w);
                        }
                        // _adjust_panel_for_view 1218 ends with _schedule_panel_view_check(): the 140 ms single-shot
                        // _check_panel_view_mode runs once on the width just handed to the splitter.
                        self.splitter_settle_at = None;
                        self.panel_view_check_at = Some(std::time::Instant::now() + std::time::Duration::from_millis(crate::ui::layout_rules::PANEL_VIEW_CHECK_MS));
                    }
                }
            }
        }
    }

    /// _locate_current (表头 Target 图标“定位当前工况”): bring the applied condition (or the selected
    /// one when nothing was applied) to the vertical centre of the table and make it the selected
    /// row; the horizontal scroll position is left alone, as Python keeps the h-scrollbar value.
    #[cfg(test)]
    pub(crate) fn locate_current_index_for_test(&self) -> Option<usize> { self.state.locate_current_index() }
    #[cfg(test)]
    pub(crate) fn table_scroll_for_test(&self) -> (f32, f32) { (self.scroll_table_x, self.scroll_table_y) }
    #[cfg(test)]
    pub(crate) fn set_table_scroll_for_test(&mut self, x: f32, y: f32) { self.scroll_table_x = x; self.scroll_table_y = y; }
    /// R301 test helper: shift the table horizontally so the named source column (letter) sits near the
    /// middle of the visible table band (uses the unclipped header rects + spotlight hole for body bounds).
    pub(crate) fn bring_header_into_view_for_test(&mut self, letter: &str) {
        let Some((_, r)) = self.last_header_rects.iter().find(|(l, _)| l == letter).cloned() else { return; };
        let Some(hole) = self.last_spotlight_hole else { return; };
        let (bl, br) = (hole.left() + 6.0 + 28.0, hole.right() - 6.0 - 6.0);
        if r.left() < bl || r.right() > br {
            let delta = r.center().x - (bl + br) / 2.0;
            self.scroll_table_x = (self.scroll_table_x + delta).max(0.0);
        }
    }

    pub(crate) fn locate_current(&mut self) {
        let Some(index) = self.state.locate_current_index() else { return; };
        const ROW_H: f32 = 27.85;
        // visible rows of the table body: workbook panel top+50 = body top, header_y = +6, header 28,
        // rows_top = +6 more, rows_bottom = panel bottom - 10 - 10; fall back to ~11 rows before the
        // first paint has recorded the layout
        let panel = self.last_layout.workbook;
        let visible_h = if panel.height() > 140.0 {
            let rows_top = panel.top() + 50.0 + 6.0 + 28.0 + 6.0;
            let rows_bottom = panel.bottom() - 20.0;
            (rows_bottom - rows_top).max(ROW_H)
        } else { 11.0 * ROW_H };
        let total = self.state.conditions().len() as f32 * ROW_H;
        let max_scroll = (total - visible_h).max(0.0);
        let centre = (index as f32 + 0.5) * ROW_H - visible_h / 2.0;
        self.scroll_table_y = centre.clamp(0.0, max_scroll);
        self.state.selected_condition = Some(index);
    }

    fn scroll_table_to(&mut self, index: usize) {
        let target = index as f32 * 27.85;
        if target < self.scroll_table_y { self.scroll_table_y = target; }
        else if target > self.scroll_table_y + 11.0 * 27.85 { self.scroll_table_y = target - 11.0 * 27.85; }
    }

    /// main_window.select_index (2773–2803): make `index` the current condition (clamped to the loaded list), keep it
    /// scrolled into view and remember the previous row for the marker slide (the slide only animates when it moved).
    fn select_condition_index(&mut self, index: usize) {
        let n = self.state.conditions().len();
        if n == 0 { return; }
        let index = index.min(n - 1);
        if self.state.selected_condition != Some(index) {
            let prev = self.state.selected_condition;
            self.select_prev = prev;
            if let Some(p) = prev { self.start_row_slide(p, index, true); } // R296 (#7): animate any selection move
        }
        self.state.selected_condition = Some(index);
        self.scroll_table_to(index);
    }

    /// R296 (#7): build a RowIndicatorSlide between two condition rows using each row's marker colour.
    fn start_row_slide(&mut self, from: usize, to: usize, fast: bool) {
        if from == to { return; }
        let letters = self.visible_source_letters();
        let from_color = self.state.conditions().get(from).map(|c| self.row_marker_color(c, &letters));
        let to_color = self.state.conditions().get(to).map(|c| self.row_marker_color(c, &letters));
        if let (Some(fc), Some(tc)) = (from_color, to_color) {
            self.row_indicator_slide = Some(RowIndicatorSlide { from_row: from, to_row: to, from_color: fc, to_color: tc, t0: std::time::Instant::now(), fast });
            self.row_indicator_ripple = None;
        }
    }

    /// Applied-condition index for main_window._update_actions / next_condition: Python's applied_index is set on a
    /// SUCCESSFUL apply (on_apply_finished 3650–3654) and cleared on workbook reload / column change / manual setpoint
    /// success. Rust's last_apply is recorded for failed applies too, so only successful ones count here.
    fn applied_condition_index(&self) -> Option<usize> {
        self.state.last_apply.as_ref().filter(|a| a.success).map(|a| a.index)
    }

    /// main_window.previous_condition (3734–3739): nothing on the first row (or without conditions); otherwise select
    /// the row above and, unless read-only, apply it.
    pub(crate) fn previous_condition(&mut self) {
        let n = self.state.conditions().len();
        let current = self.state.selected_condition.unwrap_or(0).min(n.saturating_sub(1));
        if n == 0 || current == 0 { return; }
        self.select_condition_index(current - 1);
        if !self.state.read_only { self.apply_selected(); }
    }

    /// main_window.next_condition (3720–3732): read-only moves to the next row for preview only; otherwise the first
    /// press applies the current row (applied_index None → target = current), later presses advance one row and apply.
    /// Nothing happens when the target is past the last row.
    pub(crate) fn next_condition(&mut self) {
        let n = self.state.conditions().len();
        if n == 0 { return; }
        let current = self.state.selected_condition.unwrap_or(0).min(n - 1);
        let applied = self.applied_condition_index();
        let target = if self.state.read_only { current + 1 } else if applied.is_none() { current } else { current + 1 };
        if target >= n { return; }
        self.select_condition_index(target);
        if !self.state.read_only { self.apply_selected(); }
    }

    /// One frame of the hold-window clock (port of main_window's single-shot _dwell_timer and the
    /// 1 s _dwell_ticker): when the deadline is reached the summary is written and, with 自动步进
    /// armed, the next condition is selected and applied (which may open the next hold window).
    pub(crate) fn tick_dwell(&mut self, ctx: &egui::Context) {
        if let Some(remaining) = self.state.dwell_remaining() {
            if remaining.is_zero() {
                if let crate::ui::state::DwellFinish::Advance(index) = self.state.finish_dwell() {
                    self.scroll_table_to(index);
                    self.apply_selected();
                }
            }
        }
        if let Some(remaining) = self.state.dwell_remaining() {
            ctx.request_repaint_after(remaining.min(std::time::Duration::from_secs(1)));
        }
    }

    /// Test hook: run one hold-window clock tick exactly as a paint frame would.
    pub(crate) fn tick_dwell_for_test(&mut self, ctx: &egui::Context) { self.tick_dwell(ctx); }

    /// main_window.apply_current validation chain (order matters — the first failing gate returns):
    /// an open inline table editor → silent; read-only → WARN 只读安全模式：只读模式下不能写任何流量设定。+
    /// toast 只读模式下不能写流量设定 (warn 2200); no conditions → silent; no mapping with a column → WARN
    /// 还没有任何设备关联来源列… + toast 没有已关联的设备来源列，未写入 (warn 2600); the row carries errors →
    /// WARN "{name} 存在 N 个错误：…。双击异常单元格可修改。" + toast 该工况有 N 处错误，双击单元格修改 (warn
    /// 3200); not connected → WARN 尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。 + toast
    /// 尚未连接设备 (warn 2600). Only then the engine runs; its own log lines are queued (worker.log).
    fn apply_selected(&mut self) {
        // _table_edit_active: the guarded shortcut does nothing while a cell editor is open
        if self.cell_edit.is_some() { return; }
        if self.state.read_only {
            self.state.push_log("WARN", "只读安全模式：只读模式下不能写任何流量设定。".into());
            self.show_toast("只读模式下不能写流量设定", "warn", 2200);
            return;
        }
        if self.state.conditions().is_empty() { return; }
        let cond = match self.state.selected_condition.and_then(|i| self.state.conditions().get(i)) { Some(c) => c.clone(), None => self.state.conditions()[0].clone() };
        if !self.state.cfg.excel.mappings.iter().any(|m| !m.column.trim().is_empty()) {
            self.state.push_log("WARN", "还没有任何设备关联来源列，未执行任何写入；请在设备卡片的来源按钮中选择列。".into());
            self.show_toast("没有已关联的设备来源列，未写入", "warn", 2600);
            return;
        }
        if !cond.errors.is_empty() {
            self.state.push_log("WARN", format!("{} 存在 {} 个错误：{}。双击异常单元格可修改。", cond.display_name(), cond.errors.len(), cond.errors.iter().take(8).cloned().collect::<Vec<_>>().join("；")));
            self.show_toast(format!("该工况有 {} 处错误，双击单元格修改", cond.errors.len()), "warn", 3200);
            return;
        }
        if !self.state.connected || self.state.engine.is_none() {
            self.state.push_log("WARN", "尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。".into());
            self.show_toast("尚未连接设备", "warn", 2600);
            return;
        }
        let target_index = self.state.selected_condition.unwrap_or(0);
        let result = match self.state.engine.as_mut() { Some(engine) => engine.apply_condition(&cond), None => return };
        self.finish_apply(&cond, target_index, result);
    }

    /// main_window.on_apply_finished: session.apply_result(result); a result claiming success without any
    /// entry is turned into "应用未产生任何设备写入，已按失败处理。"; engine log lines are delivered first
    /// (worker.log → _append_log runs while the work is happening); a failed apply appends ERROR
    /// result.message (a repeat of the engine's own ERROR 应用失败：… line is dropped by the 3 s dedup) and
    /// raises the error toast 应用失败，详见运行日志 (4000 ms); a successful apply appends nothing — the
    /// engine's INFO "应用成功：{name}，耗时 {ms} ms[，首尾差 {ms} ms]" line (classified COND) is the log
    /// entry — and raises no toast.
    pub(crate) fn finish_apply(&mut self, cond: &Condition, target_index: usize, mut result: ApplyResult) {
        if result.success && result.entries.is_empty() {
            result.success = false;
            result.message = "应用未产生任何设备写入，已按失败处理。".into();
        }
        self.state.finalize_logs();
        self.state.log_apply(&result);
        let ok = result.success;
        if !ok { self.state.push_log("ERROR", result.message.clone()); }
        // status-strip detail of the apply: row, duration and (with several writes) the skew
        self.state.last_apply = Some(crate::ui::state::LastApply { index: target_index, duration_ms: result.duration_ms, skew_ms: result.skew_ms, success: ok });
        if ok { self.state.applied_history.insert(target_index); } // R295 (#15): Python applied_history.add(index)
        self.state.status_detail.clear(); // main_window._status_detail = the apply detail (starts with 上次下发)
        if ok {
            self.state.record_apply(cond);
            // main_window._record_experiment_apply 5754: self._experiment_idle_timer.stop()
            self.state.stop_stats_idle();
            // a fresh successful apply clears stale supply warnings (main_window.on_apply_finished)
            self.state.clear_supply_warnings();
            // ...and restarts the "当前工况 {时长}" hold timer (main_window._condition_applied_at)
            self.state.condition_applied_at = Some(std::time::Instant::now());
            // ...and opens the 保温 hold window when the condition carries a dwell time (main_window._maybe_start_dwell)
            self.state.maybe_start_dwell(Some(target_index));
            // _set_state("ready", f"已生效 {result.duration_ms:.0f} ms")
            self.state.action_note = format!("已生效 {:.0} ms", result.duration_ms);
        } else {
            self.state.action_note = "应用失败".into();
            self.show_toast("应用失败，详见运行日志", "error", 4000);
        }
        self.state.finalize_logs();
    }

    /// Test hook: run the apply action exactly as the button would.
    pub(crate) fn apply_selected_for_test(&mut self) { self.apply_selected(); }

    /// main_window.shut_all: read-only → WARN 只读安全模式：禁止归零/关阀写入。 + toast 只读模式下不能归零
    /// (warn 2200); not connected → WARN 尚未连接设备，无法归零。 + toast 尚未连接设备 (warn 2200); otherwise a
    /// running hold window is dropped without a summary (全部归零：已取消保温窗口。) and the engine shuts all.
    fn shut_all(&mut self) -> bool {
        if self.state.read_only {
            self.state.push_log("WARN", "只读安全模式：禁止归零/关阀写入。".into());
            self.show_toast("只读模式下不能归零", "warn", 2200);
            return false;
        }
        if !self.state.connected || self.state.engine.is_none() {
            self.state.push_log("WARN", "尚未连接设备，无法归零。".into());
            self.show_toast("尚未连接设备", "warn", 2200);
            return false;
        }
        // main_window.shut_all: a running hold window is dropped without a summary before 归零
        self.state.cancel_dwell("全部归零");
        let Some(result) = self.state.engine.as_mut().map(|e| e.shut_all()) else { return false; };
        let ok = result.success;
        self.finish_shut(result);
        ok
    }

    /// main_window.on_shut_finished: engine lines first; a failed shut-all appends ERROR result.message (a
    /// repeat of the engine's own ERROR 部分归零：… line is dropped by the 3 s dedup) and raises the error toast
    /// 归零未完成，详见运行日志 (4000 ms); a successful one appends nothing more (the engine's INFO 全部归零完成。
    /// line is classified COND) and raises no toast.
    pub(crate) fn finish_shut(&mut self, result: ShutResult) {
        self.state.finalize_logs();
        self.state.log_shut(&result);
        let ok = result.success;
        if !ok { self.state.push_log("ERROR", result.message.clone()); }
        if ok {
            self.state.record_shut();
            // main_window.on_shut_finished 3684: self._experiment_idle_timer.start() (single shot 60 s idle settle)
            self.state.arm_stats_idle(std::time::Instant::now());
            // a successful shut-all opens every valve: stale supply verdicts no longer apply
            self.state.clear_supply_warnings();
            // ...and ends the hold timer (main_window.on_shut_finished: _condition_applied_at = None)
            self.state.condition_applied_at = None;
            self.state.action_note = "已全部归零".into();
        } else {
            self.state.action_note = "归零失败".into();
            self.show_toast("归零未完成，详见运行日志", "error", 4000);
        }
        self.state.finalize_logs();
    }

    /// Test hook: run the shut-all action exactly as the button would.
    pub(crate) fn shut_all_for_test(&mut self) { let _ = self.shut_all(); }

    /// One frame of the grid-tile observation dials (port of device_card.FlowGauge's set_values /
    /// paintEvent easing / 40 ms QTimer): refresh inputs, move the drawn fractions 22 % toward the
    /// window-relative targets, tick phase + particles for the elapsed 40 ms steps and ask for
    /// another frame in 40 ms while any dial is animating.
    pub(crate) fn sync_gauges(&mut self, ctx: &egui::Context) {
        let now = std::time::Instant::now();
        let ticks = match self.gauge_tick_at {
            Some(t) => ((now.duration_since(t).as_secs_f64() / crate::ui::flow_gauge::TICK_SECONDS).floor().clamp(0.0, 25.0)) as usize,
            None => 0,
        };
        self.gauge_tick_at = Some(now);
        let mini_ticks = match self.mini_tick_at {
            Some(t) => ((now.duration_since(t).as_secs_f64() / crate::ui::mini_gauge::MiniGauge::TICK_SECONDS).floor().clamp(0.0, 50.0)) as usize,
            None => 0,
        };
        if mini_ticks > 0 || self.mini_tick_at.is_none() { self.mini_tick_at = Some(now); }
        // tile width from the last painted devices panel: cards area = panel width − 32 (16 px inset each
        // side), cell = round((budget − 8) / 2) capped at 520, interior scale = clamp(cell / 300, 0.85, 2.6)
        // (Python card_board._sync_grid_heights / CardMetrics.scaled; same helpers as paint_devices).
        let panel_w = self.last_layout.devices.width();
        let scale = if panel_w > 0.0 {
            crate::ui::layout_rules::grid_card_scale(crate::ui::layout_rules::grid_card_cell(panel_w - 32.0))
        } else { 1.0 };
        let tol = self.state.cfg.ui_gauge_tolerance_pct;
        let mut any_active = false;
        let mut any_mini = false;
        for si in 0..self.state.snapshots.len() {
            let snap = self.state.snapshots[si].clone();
            let Some(device_index) = self.state.cfg.devices.iter().position(|d| d.id == snap.device_id) else { continue; };
            let device = self.state.cfg.devices[device_index].clone();
            let cstate = card_view_state(&snap, &device, &self.card_inputs_for(&device), tol);
            let tone: &str = if snap.online { cstate.status_tone } else { "" };
            let limit = if device.full_scale > 0.0 { device.full_scale } else { device.max_setpoint };
            let full = limit.max(1e-9);
            let mut half = self.gauge_window_half.get(&snap.device_id).copied();
            let window = {
                let recent = self.state.recent_actuals.get(&snap.device_id).map(|v| v.as_slice()).unwrap_or(&[]);
                crate::ui::flow_gauge::observation_window(recent, snap.mass_flow, snap.setpoint, full, &mut half)
            };
            if let Some(h) = half { self.gauge_window_half.insert(snap.device_id.clone(), h); }
            let color = theme::device_color(device_index);
            let unit_lower = device.unit.to_lowercase();
            let g = self.gauges.entry(snap.device_id.clone()).or_insert_with(crate::ui::flow_gauge::FlowGauge::new);
            g.set_scale(scale);
            g.set_alert_tone(if tone == "warn" || tone == "error" { tone } else { "" });
            g.set_values(snap.mass_flow, snap.setpoint, full, tol, &unit_lower, color, Some(window));
            let moving = g.ease();
            if g.timer_active(moving) {
                for _ in 0..ticks { g.tick(); }
                any_active = true;
            }
            // full-scale manometer (MiniGauge: 16 ms spring, started by set_values and stopped once
            // settled; restarted only when its inputs change so an idle dial costs no repaints)
            let m = self.minis.entry(snap.device_id.clone()).or_insert_with(crate::ui::mini_gauge::MiniGauge::new);
            let changed = m.actual != snap.mass_flow || m.setpoint != snap.setpoint || m.full_scale != full
                || m.unit != unit_lower || m.color != color || m.window != window;
            if changed { m.set_values(snap.mass_flow, snap.setpoint, full, &unit_lower, color, window); }
            if m.is_active() {
                for _ in 0..mini_ticks { m.tick(); if !m.is_active() { break; } }
                if m.is_active() { any_mini = true; }
            }
        }
        if any_active { ctx.request_repaint_after(std::time::Duration::from_millis(40)); }
        if any_mini { ctx.request_repaint_after(std::time::Duration::from_millis(16)); }
    }

    /// The toolbar's 只读模式 button (port of main_window.set_read_only_mode): when switching
    /// read-only ON while the simulated rig is running, demo mode is left first — "Read-only
    /// wins over demo: leave the simulated rig first."
    pub(crate) fn toggle_read_only(&mut self) {
        let v = !self.state.read_only;
        if v && self.state.demo { self.state.toggle_demo(); }
        self.state.set_read_only(v);
        self.cancel_source_pick();
    }

    /// Test hook: same as clicking 只读模式.
    pub(crate) fn toggle_read_only_for_test(&mut self) { self.toggle_read_only(); }

    /// R288 (#1 user review): the window is frameless (decorations off), so the OS gives no resize border.
    /// Register 8 invisible grips (5 px edges, 12 px corners) on the outermost pixels; dragging one asks the
    /// viewport to BeginResize in that direction (winit drives the resize until the mouse button is released).
    /// Added after all other widgets so the grips win hit-testing at the very border only; skipped while maximized.
    fn paint_resize_grips(&mut self, ui: &mut Ui) {
        use egui::{CursorIcon, ResizeDirection, Sense, ViewportCommand};
        if ui.ctx().input(|i| i.viewport().maximized.unwrap_or(false)) { return; }
        let r = ui.max_rect();
        let t = 5.0_f32; let c = 12.0_f32;
        let grips: [(ResizeDirection, CursorIcon, Rect); 8] = [
            (ResizeDirection::North, CursorIcon::ResizeVertical, Rect::from_min_max(pos2(r.left() + c, r.top()), pos2(r.right() - c, r.top() + t))),
            (ResizeDirection::South, CursorIcon::ResizeVertical, Rect::from_min_max(pos2(r.left() + c, r.bottom() - t), pos2(r.right() - c, r.bottom()))),
            (ResizeDirection::West, CursorIcon::ResizeHorizontal, Rect::from_min_max(pos2(r.left(), r.top() + c), pos2(r.left() + t, r.bottom() - c))),
            (ResizeDirection::East, CursorIcon::ResizeHorizontal, Rect::from_min_max(pos2(r.right() - t, r.top() + c), pos2(r.right(), r.bottom() - c))),
            (ResizeDirection::NorthWest, CursorIcon::ResizeNwSe, Rect::from_min_max(pos2(r.left(), r.top()), pos2(r.left() + c, r.top() + c))),
            (ResizeDirection::SouthEast, CursorIcon::ResizeNwSe, Rect::from_min_max(pos2(r.right() - c, r.bottom() - c), pos2(r.right(), r.bottom()))),
            (ResizeDirection::NorthEast, CursorIcon::ResizeNeSw, Rect::from_min_max(pos2(r.right() - c, r.top()), pos2(r.right(), r.top() + c))),
            (ResizeDirection::SouthWest, CursorIcon::ResizeNeSw, Rect::from_min_max(pos2(r.left(), r.bottom() - c), pos2(r.left() + c, r.bottom()))),
        ];
        for (dir, cursor, rect) in grips {
            let resp = ui.interact(rect, ui.id().with(("win_resize", dir as u8)), Sense::click_and_drag());
            if resp.hovered() || resp.dragged() { ui.ctx().set_cursor_icon(cursor); }
            if resp.drag_started() { ui.ctx().send_viewport_cmd(ViewportCommand::BeginResize(dir)); }
        }
    }
    // ================================================================ titlebar
    fn paint_titlebar(&mut self, ui: &Ui, rect: Rect, actions: &mut Vec<Action>) {
        let p = ui.painter_at(rect);
        let cy = rect.center().y;
        let lights = [(rect.left() + 26.0, Color32::from_rgb(0xFF, 0x5F, 0x57)),
                      (rect.left() + 46.0, Color32::from_rgb(0xFE, 0xBC, 0x2E)),
                      (rect.left() + 66.0, Color32::from_rgb(0x28, 0xC8, 0x40))];
        for (i, (x, color)) in lights.iter().enumerate() {
            let r = Rect::from_center_size(pos2(*x, cy), vec2(12.0, 12.0));
            p.circle_filled(pos2(*x, cy), 6.0, *color);
            let resp = ui.interact(r.expand(2.0), ui.id().with(("tl", i)), Sense::click());
            if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            if resp.clicked() {
                match i {
                    0 => { ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close); }
                    1 => { let m = ui.ctx().input(|inp| inp.viewport().minimized.unwrap_or(false)); ui.ctx().send_viewport_cmd(egui::ViewportCommand::Minimized(!m)); }
                    _ => { let maxed = ui.ctx().input(|inp| inp.viewport().maximized.unwrap_or(false)); ui.ctx().send_viewport_cmd(egui::ViewportCommand::Maximized(!maxed)); }
                }
            }
        }
        // drag / double-click on the empty middle of the title bar
        let drag_rect = Rect::from_min_max(pos2(rect.left() + 90.0, rect.top()), pos2(rect.right() - 90.0, rect.bottom()));
        let dr = ui.interact(drag_rect, ui.id().with("title_drag"), Sense::click_and_drag());
        if dr.drag_started() { ui.ctx().send_viewport_cmd(egui::ViewportCommand::StartDrag); }
        if dr.double_clicked() {
            let maxed = ui.ctx().input(|i| i.viewport().maximized.unwrap_or(false));
            ui.ctx().send_viewport_cmd(egui::ViewportCommand::Maximized(!maxed));
        }
        // centred title: mark + name + version
        let title = "Alicat Manifold Vision";
        let title_font = theme::semibold(13.0);
        let ver_font = theme::regular(11.0);
        let title_w = widgets::text_width(ui, title, &title_font);
        let ver_w = widgets::text_width(ui, " v0.4.0", &ver_font);
        // Python titlebar: self.mark.setPixmap(alicat_mark_pixmap(18)); self.mark.setFixedSize(18, 18) — square 18×18
        // (was 30×17, which stretched the square 96×96 asset 1.76× horizontally and distorted the logo)
        let mark_w = 18.0; let mark_h = 18.0;
        let total = mark_w + 8.0 + title_w + ver_w;
        let start = rect.center().x - total / 2.0;
        if let Some(mark) = &self.mark {
            let r = Rect::from_min_size(pos2(start, cy - mark_h / 2.0), vec2(mark_w, mark_h));
            p.image(mark.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE);
        }
        widgets::text(&p, pos2(start + mark_w + 8.0, cy), Align2::LEFT_CENTER, title, title_font, INK);
        widgets::text(&p, pos2(start + mark_w + 8.0 + title_w, cy + 1.0), Align2::LEFT_CENTER, " v0.4.0", ver_font, SUBTLE);
        let _ = actions;
    }

    // ================================================================ toolbar
    fn paint_toolbar(&mut self, ui: &Ui, rect: Rect, actions: &mut Vec<Action>) {
        // main_window._build_toolbar + theme.qss generic QToolButton rules (measured with PySide6 offscreen,
        // Fusion + theme.qss + Inter): toolbar 46 px tall, white with a 1 px #E7ECF3 bottom border; buttons
        // 32 px tall at y = top + 3, first at left + 7, 3 px apart, separators 27 px wide with the 1 px
        // #E7ECF3 line at +13; width = text advance (Inter 13 px medium) + 55; icon 18×18 at x + 12, y + 7;
        // label at x + 34 (4 px gap). QToolButton: transparent, border 1px transparent, radius 9,
        // padding 4px 11px, color #344054, 13 px weight 500; :hover background #F5F8FC border-color
        // #EDF1F6; :pressed background #EAF0F8; :checked background #EEF4FF color #1D4ED8 border-color
        // #D6E3FF weight 600; :disabled color #B0B8C4. Later rules win: checked overrides hover/pressed.
        let p = ui.painter_at(rect);
        self.last_toolbar_rects.clear();
        self.last_toolbar_enabled.clear();
        struct Item { label: &'static str, icon: Icon, color: Color32, enabled: bool, active: bool, action: Action }
        // main_window._update_actions 6104–6136 enablement (the busy half is synchronous in Rust — no long-lived async
        // busy state — so it is implicitly satisfied):
        //   6108 action_reload.setEnabled(bool(self.cfg.excel.path)) — NOT workbook.is_some(): after leaving demo the
        //        workbook can still be loaded while cfg.excel.path is empty (restored backup), and Python disables reload;
        //   6115–6117 action_settings.setEnabled(not busy and (connected or self._identity_known)).
        // The other toolbar actions (open/scan/diagnostics/demo/read-only/help/about) are never disabled by Python.
        let reload_enabled = !self.state.cfg.excel.path.is_empty();
        let settings_enabled = self.state.connected || self.state.identity_known;
        // icon colours = main_window._build_toolbar: excel #15803D, reload/scan #2563EB, sliders #475467,
        // diagnostics #0E7490; checkable buttons without a colour use icons.icon()'s default #475467
        let items: Vec<Option<Item>> = vec![
            Some(Item { label: "打开 Excel", icon: Icon::Table, color: Color32::from_rgb(0x15, 0x80, 0x3D), enabled: true, active: false, action: Action::OpenExcel }),
            Some(Item { label: "重新加载", icon: Icon::Refresh, color: Color32::from_rgb(0x25, 0x63, 0xEB), enabled: reload_enabled, active: false, action: Action::Reload }),
            None,
            Some(Item { label: "扫描设备", icon: Icon::Antenna, color: Color32::from_rgb(0x25, 0x63, 0xEB), enabled: true, active: false, action: Action::Scan }),
            Some(Item { label: "全局设置", icon: Icon::Sliders, color: MUTED_TEXT, enabled: settings_enabled, active: false, action: Action::Settings }),
            Some(Item { label: "诊断", icon: Icon::Pulse, color: Color32::from_rgb(0x0E, 0x74, 0x90), enabled: true, active: false, action: Action::Diagnostics }),
            None,
            Some(Item { label: "演示模式", icon: Icon::Play, color: MUTED_TEXT, enabled: true, active: self.state.demo, action: Action::ToggleDemo }),
            Some(Item { label: "只读模式", icon: Icon::Lock, color: MUTED_TEXT, enabled: true, active: self.state.read_only, action: Action::ToggleReadOnly }),
            None,
            Some(Item { label: "帮助", icon: Icon::Help, color: MUTED_TEXT, enabled: true, active: false, action: Action::Help }),
            Some(Item { label: "关于", icon: Icon::Info, color: MUTED_TEXT, enabled: true, active: false, action: Action::About }),
        ];
        let font = theme::medium(13.0);
        let font_checked = theme::semibold(13.0);
        let h = 32.0;
        // R289 (#2 user review): the 32 px buttons sat at top+3 inside the 46 px bar (3 px above / 11 px below),
        // so the whole row looked pushed up. Centre them vertically: (46 − 32)/2 = 7 px top and bottom.
        let y = rect.top() + ((rect.height() - h) / 2.0).round();
        let mut x = rect.left() + 7.0;
        let qss_hover_bg = Color32::from_rgb(0xF5, 0xF8, 0xFC);
        let qss_hover_border = Color32::from_rgb(0xED, 0xF1, 0xF6);
        let qss_pressed_bg = Color32::from_rgb(0xEA, 0xF0, 0xF8);
        let qss_checked_bg = Color32::from_rgb(0xEE, 0xF4, 0xFF);
        let qss_checked_border = Color32::from_rgb(0xD6, 0xE3, 0xFF);
        let qss_base_ink = Color32::from_rgb(0x34, 0x40, 0x54);
        let qss_checked_ink = ACCENT_TEXT; // #1D4ED8
        let qss_disabled_ink = Color32::from_rgb(0xB0, 0xB8, 0xC4);
        let sep_ink = Color32::from_rgb(0xE7, 0xEC, 0xF3);
        for item in items {
            match item {
                None => {
                    // QToolBar::separator { width:1px; background:#E7ECF3; margin:7px 10px; }: the previous button
                    // already advanced x by spacing 3, so the separator item is 10 + 1 + 10 + 3 = 24 px and its
                    // line sits at x + 10 (prev_end + 13); prev_end → next_start = 27 px like the Qt measurement
                    p.rect_filled(Rect::from_min_size(pos2((x + 10.0).round(), rect.top().round() + 7.0), vec2(1.0, 31.0)), CornerRadius::ZERO, sep_ink);
                    x += 24.0;
                }
                Some(it) => {
                    let tw = widgets::text_width(ui, it.label, &font);
                    let bw = tw + 55.0;
                    let br = Rect::from_min_size(pos2(x, y), vec2(bw, h));
                    self.last_toolbar_rects.push((it.label.to_string(), br));
                    self.last_toolbar_enabled.push((it.label.to_string(), it.enabled));
                    let resp = ui.interact(br, ui.id().with(("tb", it.label)), Sense::click());
                    // QToolButton in a toolbar uses the default arrow cursor (no PointingHandCursor)
                    let hovered = resp.hovered() && it.enabled;
                    let pressed = resp.is_pointer_button_down_on() && it.enabled;
                    let r9 = CornerRadius::same(9);
                    let inside = egui::StrokeKind::Inside;
                    if it.active && it.enabled {
                        // :checked (declared after :hover/:pressed in theme.qss, so it wins while hovered)
                        p.rect_filled(br, r9, qss_checked_bg);
                        p.rect_stroke(br, r9, Stroke::new(1.0, qss_checked_border), inside);
                    } else if pressed {
                        p.rect_filled(br, r9, qss_pressed_bg);
                        p.rect_stroke(br, r9, Stroke::new(1.0, qss_hover_border), inside);
                    } else if hovered {
                        p.rect_filled(br, r9, qss_hover_bg);
                        p.rect_stroke(br, r9, Stroke::new(1.0, qss_hover_border), inside);
                    }
                    let icon_color = if it.enabled { it.color } else { qss_disabled_ink };
                    widgets::icon(&p, Rect::from_min_size(pos2(x + 12.0, y + 7.0), vec2(18.0, 18.0)), it.icon, icon_color, 1.6);
                    let text_color = if !it.enabled { qss_disabled_ink } else if it.active { qss_checked_ink } else { qss_base_ink };
                    let tf = if it.active && it.enabled { font_checked.clone() } else { font.clone() };
                    widgets::text(&p, pos2(x + 34.0, br.center().y), Align2::LEFT_CENTER, it.label, tf, text_color);
                    if resp.clicked() && it.enabled { actions.push(it.action); }
                    x += bw + 3.0;
                }
            }
        }
    }

    // ================================================================ workbook panel
    // ---- link source Excel: inline cell editing, pending edits, write-back (main_window) ----

    /// Start editing one source cell of the table row at `index` (column `letter`).
    pub fn begin_cell_edit(&mut self, index: usize, letter: &str) {
        self.cell_edit_ctx.reset();
        let letter = letter.trim().to_uppercase();
        if letter.is_empty() { return; }
        let Some(cond) = self.state.workbook.as_ref().and_then(|w| w.conditions.get(index)) else { return };
        let sheet = cond.sheet.clone();
        let source_row = cond.source_row;
        let key = (sheet.clone(), source_row, letter.clone());
        let buffer = if let Some(raw) = self.state.pending_edits.get(&key) { raw.clone().unwrap_or_default() }
            else { match cond.source_values.get(&letter) { Some(v) => fmt_value(v), None => String::new() } };
        self.cell_edit = Some(CellEditor { index, sheet, source_row, letter, buffer, just_opened: true });
    }

    /// main_window._on_source_item_changed: commit the open editor's text into the condition, queue
    /// the pending write-back, revalidate the devices mapped to the column, sync when linked, log.
    pub fn commit_cell_edit(&mut self) {
        if let Some(ed) = self.cell_edit.take() { self.commit_cell_text(ed); }
        self.cell_edit_ctx.reset();
    }

    fn commit_cell_text(&mut self, ed: CellEditor) {
        let text = ed.buffer.clone();
        let letter = ed.letter.clone();
        let key = (ed.sheet.clone(), ed.source_row, letter.clone());
        let value: Option<String> = if text.trim().is_empty() { None } else { Some(text.clone()) };
        if let Some(wb) = self.state.workbook.as_mut() {
            if let Some(cond) = wb.conditions.get_mut(ed.index) {
                cond.source_values.insert(letter.clone(), match &value { Some(t) => serde_json::Value::String(t.clone()), None => serde_json::Value::Null });
            }
        }
        self.state.pending_edits.insert(key.clone(), value);
        self.state.edited_cells.insert(key);
        let mappings: Vec<alicat_core::model::MappingConfig> = self.state.mappings_for_letter(&letter).into_iter().cloned().collect();
        if let Some(wb) = self.state.workbook.as_mut() {
            for m in &mappings { alicat_core::excel::revalidate_device_mapping(&mut wb.conditions, &self.state.cfg.devices, m); }
        }
        if self.state.source_linked { let _ = self.sync_pending_to_source(); }
        let anomalies = { let conds = self.state.conditions(); conds.get(ed.index).map(|c| self.state.cell_anomalies(c, &letter).len()).unwrap_or(0) };
        let scope = if self.state.source_linked { "已同步到源 Excel。" } else { "未链接源 Excel，修改仅本次会话生效。" };
        let tail = if anomalies > 0 { format!("；仍有 {anomalies} 项异常。") } else { "；数值已通过检查。".to_string() };
        self.state.push_log("INFO", format!("编辑 {} 第 {} 行 {letter} 列{tail}{scope}", ed.sheet, ed.source_row));
        self.state.action_note = format!("编辑 {} R{} {letter}", ed.sheet, ed.source_row);
    }

    /// main_window.toggle_source_link.
    pub fn toggle_source_link(&mut self) {
        let path = self.source_workbook_path();
        if !self.state.source_linked {
            if path.is_empty() { self.state.source_linked = false; return; }
            self.state.source_linked = true;
            let now = std::time::Instant::now();
            self.state.source_sync_guard_until = Some(now + std::time::Duration::from_millis(800));
            // QFileSystemWatcher.addPath: start watching this path from its current mtime
            self.state.source_watch_path = path.clone();
            self.state.source_watch_mtime = std::fs::metadata(&path).and_then(|m| m.modified()).ok();
            self.state.source_watch_checked_at = Some(now);
            self.state.source_reload_at = None;
            if !self.state.pending_edits.is_empty() { let _ = self.sync_pending_to_source(); }
            self.state.push_log("INFO", format!("已链接源 Excel：{path}；双向实时同步开启。"));
        } else {
            self.state.source_linked = false;
            // QFileSystemWatcher.removePath: forget the watch and any pending reload
            self.state.source_watch_path.clear();
            self.state.source_watch_mtime = None;
            self.state.source_watch_checked_at = None;
            self.state.source_reload_at = None;
            self.state.push_log("INFO", "已取消源 Excel 链接；双向同步停止。".to_string());
        }
    }

    fn source_workbook_path(&self) -> String {
        let p = self.state.workbook.as_ref().map(|w| w.path.clone()).unwrap_or_default();
        if p.is_empty() { self.state.cfg.excel.path.clone() } else { p }
    }

    /// Path of the backup folder: <logs_dir>/../excel-backups (main_window._source_backup_dir).
    pub fn excel_backup_dir(&self) -> std::path::PathBuf {
        self.state.session_base.parent().map(|p| p.join("excel-backups")).unwrap_or_else(|| self.state.session_base.join("excel-backups"))
    }

    /// main_window._sync_pending_to_source: write the queued edits back to the source workbook.
    /// Returns true when the pending queue was flushed; formula cells raise the “该列是公式” prompt first.
    pub fn sync_pending_to_source(&mut self) -> bool {
        if self.state.pending_edits.is_empty() { return true; }
        let path = self.source_workbook_path();
        if path.is_empty() { self.state.push_log("ERROR", "链接同步失败：没有 Excel 文件路径。".to_string()); return false; }
        let source = std::path::PathBuf::from(&path);
        if alicat_core::excel_write::source_is_locked(&source) {
            self.state.push_log("ERROR", "链接同步已跳过：文件正被 Excel 打开。请先保存并关闭该文件。".to_string());
            self.state.status_detail = "源 Excel 正被占用，未写入".to_string();
            return false;
        }
        let edits: Vec<alicat_core::excel_write::CellEdit> = self.state.pending_edits.iter()
            .map(|((sheet, row, letter), raw)| alicat_core::excel_write::CellEdit::new(sheet, *row, letter, raw.as_deref().unwrap_or(""))).collect();
        let formulas = match alicat_core::excel_write::formula_cells(&source, &edits) {
            Ok(f) => f,
            Err(e) => { self.state.push_log("ERROR", format!("链接同步失败（读取源文件）：{e}")); return false; }
        };
        if !formulas.is_empty() {
            self.formula_prompt = Some(FormulaPrompt { cells: formulas, edits, source });
            return false;
        }
        self.write_pending_to(&source, &source, &edits)
    }

    fn write_pending_to(&mut self, source: &std::path::Path, target: &std::path::Path, edits: &[alicat_core::excel_write::CellEdit]) -> bool {
        let count = self.state.pending_edits.len();
        let backup_dir = self.excel_backup_dir();
        let stamp = chrono::Local::now().format("%Y%m%d-%H%M%S").to_string();
        let backup_src = if target.exists() { target } else { source };
        let backup = match alicat_core::excel_write::backup_source(backup_src, &backup_dir, &stamp) {
            Ok(p) => Some(p),
            Err(e) => { self.state.push_log("WARN", format!("写入前备份失败：{e}")); None }
        };
        let report = match alicat_core::excel_write::write_cell_values(source, target, edits) {
            Ok(r) => r,
            Err(e) => { self.state.push_log("ERROR", format!("链接同步失败（表 → Excel）：{e}")); return false; }
        };
        self.state.source_expected_mtime = std::fs::metadata(target).ok().and_then(|m| m.modified().ok());
        // our own write is not an external change: the watcher's baseline follows it
        self.state.source_watch_mtime = self.state.source_expected_mtime;
        self.state.source_watch_path = self.source_workbook_path();
        self.state.source_watch_checked_at = Some(std::time::Instant::now());
        self.state.pending_edits.clear();
        self.state.source_sync_guard_until = Some(std::time::Instant::now() + std::time::Duration::from_millis(1000));
        let mut detail = report.applied.iter().take(20).cloned().collect::<Vec<_>>().join("；");
        if report.applied.len() > 20 { detail.push_str(&format!("；等共 {} 处", report.applied.len())); }
        let name = target.file_name().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
        let mut msg = format!("链接同步：表 → {name}，{count} 处修改（{detail}）");
        if let Some(b) = &backup { msg.push_str(&format!("；写入前已备份 {}", b.file_name().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default())); }
        self.state.push_log("INFO", msg);
        self.state.action_note = format!("已写入 {name}");
        true
    }

    /// Answer the formula prompt: 1 = 写入原文件, 2 = 写入副本 ({stem}.alicat{suffix}), 0 = 取消.
    pub fn answer_formula_prompt(&mut self, choice: u8) {
        let Some(p) = self.formula_prompt.take() else { return };
        match choice {
            1 => { let _ = self.write_pending_to(&p.source.clone(), &p.source, &p.edits); }
            2 => {
                let stem = p.source.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
                let suffix = p.source.extension().map(|s| format!(".{}", s.to_string_lossy())).unwrap_or_default();
                let copy = p.source.with_file_name(format!("{stem}.alicat{suffix}"));
                let _ = self.write_pending_to(&p.source.clone(), &copy, &p.edits);
            }
            _ => { self.state.push_log("INFO", "链接同步已取消，表格里的修改仍保留在本次会话。".to_string()); }
        }
    }

    /// main_window._on_cell_double_clicked: a double-click on a source cell that may be edited opens the
    /// inline editor; any other cell schedules apply_current when not read-only — after 470 ms when
    /// the click moved the selection to another row (the marker slides first), else after 220 ms.
    pub fn handle_cell_double_click(&mut self, row_idx: usize, letter: Option<&str>) {
        if row_idx >= self.state.conditions().len() { return; }
        if let Some(letter) = letter {
            if !letter.trim().is_empty() && self.cell_editable(row_idx, letter) {
                self.begin_cell_edit(row_idx, letter);
                return;
            }
        }
        if self.state.read_only { return; }
        let previous = self.select_prev;
        let now = std::time::Instant::now();
        let letters = self.visible_source_letters();
        let new_color = self.state.conditions().get(row_idx).map(|c| self.row_marker_color(c, &letters));
        if let (Some(p), Some(new_color)) = (previous, new_color) {
            if p != row_idx {
                if let Some(from_color) = self.state.conditions().get(p).map(|c| self.row_marker_color(c, &letters)) {
                    // _slide_row_indicator: squeeze on the old row, travel, grow on the new row
                    self.row_indicator_slide = Some(RowIndicatorSlide { from_row: p, to_row: row_idx, from_color, to_color: new_color, t0: now, fast: false });
                    self.row_indicator_ripple = None;
                }
            } else {
                // _pulse_row_indicator: a ring grows out of the marker and fades (marker keeps its geometry)
                self.row_indicator_ripple = Some(RowIndicatorRipple { row: row_idx, color: new_color, t0: now });
                self.row_indicator_slide = None;
            }
        } else if let Some(color) = new_color {
            self.row_indicator_ripple = Some(RowIndicatorRipple { row: row_idx, color, t0: now });
            self.row_indicator_slide = None;
        }
        let delay_ms = if previous.is_some() && previous != Some(row_idx) { 470 } else { 220 };
        self.pending_apply_at = Some(now + std::time::Duration::from_millis(delay_ms));
    }

    /// Source column letters of the selected row's sheet in table order, upper-cased and filtered by
    /// the per-sheet visible-column choice (main_window._header_source_letters for the table columns).
    pub fn visible_source_letters(&self) -> Vec<String> {
        let Some(wb) = self.state.workbook.as_ref() else { return Vec::new() };
        let conditions = &wb.conditions;
        if conditions.is_empty() { return Vec::new(); }
        let sel = self.state.selected_condition.unwrap_or(0).min(conditions.len() - 1);
        let sheet = conditions[sel].sheet.clone();
        let allowed = self.state.sheet_visible_columns.as_ref().and_then(|m| m.get(&sheet)).cloned();
        let first_sheet = wb.sheets.first().cloned().unwrap_or_default();
        let mut out = Vec::new();
        for (key, _label) in wb.display_columns.iter() {
            let (col_sheet, letter): (&str, &str) = match key.split_once('!') { Some((s, l)) => (s, l), None => (first_sheet.as_str(), key.as_str()) };
            if col_sheet != sheet { continue; }
            let upper = letter.to_uppercase();
            if let Some(set) = &allowed { if !set.contains(&upper) { continue; } }
            out.push(upper);
        }
        out
    }

    /// Fire the double-click apply once its delay elapsed (main_window: _later(470|220, apply_current)).
    pub fn tick_pending_apply(&mut self, now: std::time::Instant) {
        if let Some(due) = self.pending_apply_at {
            if now >= due { self.pending_apply_at = None; self.apply_selected(); }
        }
    }

    /// Python's editable-cell gate (_on_cell_double_clicked): a source cell opens the inline editor only
    /// when it was already edited once or currently shows an anomaly.
    pub fn cell_editable(&self, index: usize, letter: &str) -> bool {
        let letter = letter.trim().to_uppercase();
        if letter.is_empty() { return false; }
        let Some(cond) = self.state.workbook.as_ref().and_then(|w| w.conditions.get(index)) else { return false };
        if self.state.edited_cells.contains(&(cond.sheet.clone(), cond.source_row, letter.clone())) { return true; }
        !self.state.cell_anomalies(cond, &letter).is_empty()
    }

    /// main_window._on_source_file_changed + _reload_linked_source: detect an external save of the
    /// linked workbook by polling its mtime (every 250 ms), ignore the echo of our own write (mtime
    /// within 50 ms of source_expected_mtime), coalesce bursts for 400 ms and defer while the sync
    /// guard is active, then reload the table.
    pub fn poll_source_watch(&mut self) { self.watch_tick(std::time::Instant::now()); }

    pub fn watch_tick(&mut self, now: std::time::Instant) {
        use std::time::Duration;
        if !self.state.source_linked { return; }
        let path = self.source_workbook_path();
        if path.is_empty() { return; }
        let due_poll = self.state.source_watch_checked_at.map(|t| now.saturating_duration_since(t) >= Duration::from_millis(250)).unwrap_or(true);
        if due_poll {
            self.state.source_watch_checked_at = Some(now);
            let mtime = std::fs::metadata(&path).and_then(|m| m.modified()).ok();
            if self.state.source_watch_path != path {
                self.state.source_watch_path = path.clone();
                self.state.source_watch_mtime = mtime;
                self.state.source_reload_at = None;
            } else if mtime != self.state.source_watch_mtime {
                self.state.source_watch_mtime = mtime;
                let echo = match (self.state.source_expected_mtime, mtime) {
                    (Some(exp), Some(m)) => m.duration_since(exp).or_else(|_| exp.duration_since(m)).map(|d| d < Duration::from_millis(50)).unwrap_or(false),
                    _ => false,
                };
                if !echo {
                    if self.state.source_expected_mtime.is_some() { self.state.source_expected_mtime = None; }
                    self.state.source_reload_at = Some(now + Duration::from_millis(400));
                }
            }
        }
        if let Some(due) = self.state.source_reload_at {
            if now >= due {
                let guard_left = self.state.source_sync_guard_until.map(|t| t.saturating_duration_since(now)).unwrap_or_default();
                if !guard_left.is_zero() {
                    self.state.source_reload_at = Some(now + guard_left + Duration::from_millis(60));
                } else {
                    self.state.source_reload_at = None;
                    let _ = self.reload_linked_source();
                }
            }
        }
    }

    /// main_window._reload_linked_source / _start_background_reload: re-read the linked workbook and
    /// apply it (the Rust load is synchronous; a failure is logged and leaves the table as it was).
    pub fn reload_linked_source(&mut self) -> bool {
        if !self.state.source_linked { return false; }
        let Some(_) = self.state.workbook.as_ref() else { return false };
        let path = self.source_workbook_path();
        if path.is_empty() { return false; }
        match alicat_core::excel::load_workbook_data(&self.state.cfg.excel, Some(&path), &self.state.cfg.devices) {
            Ok(data) => { self.apply_linked_reload(data, &path); true }
            Err(e) => { self.state.push_log("ERROR", format!("链接同步失败（Excel → 表）：{e}")); false }
        }
    }

    /// main_window._reload_linked_source_apply: replace the workbook with the freshly parsed data,
    /// re-filter with the current visible columns, clear pending edits, keep the selection on the
    /// same (sheet, source_row) when it still exists (else row 0), re-arm the sync guard for 0.8 s.
    fn apply_linked_reload(&mut self, mut data: alicat_core::model::WorkbookData, path: &str) {
        let full = data.clone();
        let normalized = match self.state.sheet_visible_columns.clone() {
            Some(m) => m,
            None => {
                let key = alicat_core::sheet_columns::workbook_key(&data);
                let saved = self.state.cfg.ui_sheet_columns.get(&key).cloned();
                alicat_core::sheet_columns::normalize_sheet_columns(&data, saved.as_ref())
            }
        };
        data.conditions = alicat_core::sheet_columns::filter_conditions(&data.conditions, &normalized);
        let n = data.conditions.len();
        let old = self.state.selected_condition.and_then(|i| self.state.workbook.as_ref().and_then(|w| w.conditions.get(i).map(|c| (c.sheet.clone(), c.source_row))));
        let target = old.and_then(|(sheet, row)| data.conditions.iter().position(|c| c.sheet == sheet && c.source_row == row)).unwrap_or(0);
        self.state.workbook_full = Some(full);
        self.state.workbook = Some(data);
        self.state.workbook_path = path.to_string();
        self.state.selected_condition = if n == 0 { None } else { Some(target.min(n - 1)) };
        self.state.pending_edits.clear();
        self.state.source_sync_guard_until = Some(std::time::Instant::now() + std::time::Duration::from_millis(800));
        self.state.source_watch_path = path.to_string();
        self.state.source_watch_mtime = std::fs::metadata(path).and_then(|m| m.modified()).ok();
        self.state.push_log("INFO", format!("链接同步：源 Excel → 表，已重新载入 {n} 条工况。"));
        self.state.action_note = format!("已重新载入 {n} 条工况");
    }

    fn paint_formula_prompt(&mut self, ui: &Ui, window: Rect) {
        let Some(prompt) = self.formula_prompt.clone() else { return };
        let _ = ui.interact(window, ui.id().with("formula_scrim"), Sense::click());
        let p = ui.painter_at(window);
        p.rect_filled(window, CornerRadius::ZERO, Color32::from_black_alpha(80));
        let card = Rect::from_center_size(window.center(), vec2(470.0_f32.min(window.width() - 24.0), 250.0_f32.min(window.height() - 24.0)));
        widgets::rounded(&p, card, 12, SURFACE, Some(LINE));
        widgets::icon(&p, Rect::from_min_size(pos2(card.left() + 20.0, card.top() + 18.0), vec2(18.0, 18.0)), Icon::Warning, Color32::from_rgb(0xB5, 0x47, 0x08), 1.6);
        widgets::text(&p, pos2(card.left() + 46.0, card.top() + 27.0), Align2::LEFT_CENTER, "该列是公式", theme::semibold(14.5), INK);
        let body = theme::regular(12.5);
        let preview: Vec<String> = prompt.cells.iter().take(6).cloned().collect();
        let lines = format!("这次要写入的 {} 个单元格是公式：\n\n{}\n\n写回原文件后，公式结果要等 Excel 重新计算才可见。", prompt.cells.len(), preview.join("、"));
        let mut ty = card.top() + 54.0;
        for line in lines.split('\n') {
            if line.is_empty() { ty += 10.0; continue; }
            let shown = widgets::elide(ui, line, &body, card.width() - 44.0);
            widgets::text(&p, pos2(card.left() + 22.0, ty), Align2::LEFT_TOP, &shown, body.clone(), MUTED_TEXT);
            ty += 20.0;
        }
        let labels = [("取消", 0u8), ("写入副本", 2u8), ("写入原文件", 1u8)];
        let mut bx = card.right() - 22.0;
        let by = card.bottom() - 20.0 - 32.0;
        let mut clicked: Option<u8> = None;
        for (label, choice) in labels.iter().rev() {
            let f = theme::medium(12.5);
            let tw = widgets::text_width(ui, label, &f);
            let w = tw + 28.0;
            let r = Rect::from_min_size(pos2(bx - w, by), vec2(w, 32.0));
            let resp = ui.interact(r, ui.id().with(("formula_btn", *choice)), Sense::click());
            let hovered = resp.hovered();
            let pressed = resp.is_pointer_button_down_on();
            if hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            // Button states follow theme.py DIALOG_BUTTON_QSS via dialogs::button_palette:
            // primary ACCENT -> hover #245FD8 -> pressed #1D4ED8; ordinary hover #F2F4F7 / border
            // #B8C4D3 / text #344054, pressed #E9EEF5 / #101828. The destructive button keeps its red
            // outline and ink in every state and takes the ordinary hover / pressed fill.
            let (fill, border, ink) = match *choice {
                2 => dialogs::button_palette(dialogs::ButtonKind::Primary, hovered, pressed, true),
                0 => {
                    if hovered || pressed { dialogs::button_palette(dialogs::ButtonKind::Ordinary, hovered, pressed, true) }
                    else { (SURFACE, INPUT_LINE, MUTED_TEXT) }
                }
                _ => {
                    let fill = if pressed { Color32::from_rgb(0xE9, 0xEE, 0xF5) } else if hovered { Color32::from_rgb(0xF2, 0xF4, 0xF7) } else { SURFACE };
                    (fill, Color32::from_rgb(0xF1, 0xC4, 0xC1), ERROR)
                }
            };
            widgets::rounded(&p, r, 8, fill, Some(border));
            widgets::text(&p, r.center(), Align2::CENTER_CENTER, label, f, ink);
            if resp.clicked() { clicked = Some(*choice); }
            bx -= w + 8.0;
        }
        if clicked.is_none() {
            if ui.ctx().input(|i| i.key_pressed(egui::Key::Escape)) { clicked = Some(0); }
            else if ui.ctx().input(|i| i.key_pressed(egui::Key::Enter)) { clicked = Some(2); }
        }
        if let Some(c) = clicked { self.answer_formula_prompt(c); }
    }

    /// main_window._row_marker_color: the current-row marker is red (#D92D20) when a visible source
    /// cell that was not edited shows an anomaly, amber (#B54708) when some cell was edited and clean,
    /// blue (#245FD8) otherwise.
    fn row_marker_color(&self, cond: &alicat_core::model::Condition, letters: &[String]) -> Color32 {
        let mut edited_any = false;
        for letter in letters {
            let key = (cond.sheet.clone(), cond.source_row, letter.clone());
            if self.state.edited_cells.contains(&key) { edited_any = true; continue; }
            if !self.state.cell_anomalies(cond, letter).is_empty() { return Color32::from_rgb(0xD9, 0x2D, 0x20); }
        }
        if edited_any { Color32::from_rgb(0xB5, 0x47, 0x08) } else { Color32::from_rgb(0x24, 0x5F, 0xD8) }
    }

    fn paint_workbook(&mut self, ui: &mut Ui, rect: Rect, actions: &mut Vec<Action>) {
        let p = ui.painter_at(rect);
        // while the inline cell editor's edit menu is open (or the closing click of the popup is pending) the
        // table's own controls ignore pointer hover, clicks and the wheel (the popup grabs press and release)
        // R286: while any modal dialog (Help/About/Settings/…) is open the workbook table must ignore
        // clicks and wheel input — otherwise scrolling the Help text also scrolled the condition table.
        let table_blocked = self.cell_edit_ctx.blocked() || self.setpoint_edit_ctx.blocked() || self.dialog_state.device_edit_blocked() || self.dialog != Dialog::None;
        self.last_header_rects.clear();
        self.last_header_labels.clear();
        self.last_pick_area = None;
        self.last_spotlight_hole = None;
        widgets::rounded(&p, rect, 14, SURFACE, Some(LINE));
        let cy = rect.top() + 26.0;
        widgets::icon(&p, Rect::from_min_size(pos2(rect.left() + 17.0, cy - 9.0), vec2(18.0, 18.0)), Icon::Table, ACCENT, 1.7);
        widgets::text(&p, pos2(rect.left() + 45.0, cy), Align2::LEFT_CENTER, "实验工况表", theme::semibold(15.5), INK);
        let total = self.state.conditions().len();
        let selected_no = self.state.selected_condition.map(|i| i + 1).unwrap_or(0);
        let progress = format!("{selected_no} / {total}");
        let pf = theme::regular(12.0);
        let pw = widgets::text_width(ui, &progress, &pf);
        // main_window._quiet_tool + SectionHeader.trailing: three 24×24 quiet QToolButtons — 显示列 (eye),
        // 链接 Excel (link, checkable), 定位当前工况 (target) — 6 px apart with the last one 12 px inside the
        // panel (sectionPanel margins 12/10/12/10); icons 16×16. QSS: :hover background #F2F4F7 radius 4;
        // :checked (link while _source_linked) background #EAF2FF radius 4 and icon #175CD3 (else #475467).
        // (No fourth button: the condition header has exactly column_btn, link_btn, locate_btn.)
        let icons = [Icon::Eye, Icon::Link, Icon::Target];
        let btn = 24.0_f32;
        let gap = 6.0_f32;
        let last_right = rect.right() - 12.0;
        let mut ix = last_right - icons.len() as f32 * btn - (icons.len() as f32 - 1.0) * gap; // eye box left
        for (i, ic) in icons.iter().enumerate() {
            let br = Rect::from_min_size(pos2(ix + i as f32 * (btn + gap), cy - btn / 2.0), vec2(btn, btn));
            let r = Rect::from_center_size(br.center(), vec2(16.0, 16.0));
            let resp = ui.interact(br, ui.id().with(("wbic", i)), Sense::click());
            let linked = self.state.source_linked;
            if i == 1 && linked { widgets::rounded(&p, br, 4, Color32::from_rgb(0xEA, 0xF2, 0xFF), None); }
            else if resp.hovered() && !table_blocked { widgets::rounded(&p, br, 4, MUTED_BG, None); }
            let icon_color = if i == 1 { if linked { Color32::from_rgb(0x17, 0x5C, 0xD3) } else { Color32::from_rgb(0x47, 0x54, 0x67) } } else { MUTED_TEXT };
            widgets::icon(&p, r, *ic, icon_color, 1.5);
            if i == 0 {
                // Python column_btn (eye, tooltip 显示列) -> _reopen_import_preview
                let resp = resp.on_hover_text("显示列");
                if resp.hovered() && !table_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                if resp.clicked() && !table_blocked { actions.push(Action::ShowColumns); }
            } else if i == 1 {
                // Python linkButton (link, tooltip 链接 Excel / 已链接 Excel, checkable) -> toggle_source_link
                let resp = resp.on_hover_text(if linked { "已链接 Excel" } else { "链接 Excel" });
                if resp.hovered() && !table_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                if resp.clicked() && !table_blocked { actions.push(Action::ToggleSourceLink); }
            } else if i == 2 {
                // Python locate_btn (target, tooltip 定位当前工况) -> _locate_current
                let resp = resp.on_hover_text("定位当前工况");
                if resp.hovered() && !table_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                if resp.clicked() && !table_blocked { actions.push(Action::LocateCurrent); }
            }
        }
        // the progress label shares the trailing row (SectionHeader.trailing spacing 6): right edge 6 px left of the eye button
        widgets::text(&p, pos2(ix - 6.0, cy), Align2::RIGHT_CENTER, &progress, pf, MUTED);

        let body = Rect::from_min_max(pos2(rect.left() + 8.0, rect.top() + 50.0), pos2(rect.right() - 8.0, rect.bottom() - 10.0));
        let bp = ui.painter_at(body);
        let Some(workbook) = self.state.workbook.clone() else {
            let c = body.center();
            widgets::text(&bp, pos2(c.x, c.y - 10.0), Align2::CENTER_CENTER, "尚未导入 Excel", theme::regular(14.0), MUTED);
            widgets::text(&bp, pos2(c.x, c.y + 12.0), Align2::CENTER_CENTER, "点击“打开 Excel”选择文件", theme::regular(12.5), SUBTLE);
            return;
        };
        let conditions = &workbook.conditions;
        if conditions.is_empty() {
            widgets::text(&bp, body.center(), Align2::CENTER_CENTER, "工作簿没有可用工况", theme::regular(13.0), MUTED);
            return;
        }
        // sheet rail (mini-map) in the left gutter when the workbook has several sheets: reserve its 12px column
        let groups = sheet_groups(conditions);
        let rail_visible = sheet_rail_visible(conditions);
        // columns of the selected row's sheet
        let sel = self.state.selected_condition.unwrap_or(0).min(conditions.len() - 1);
        let sheet = conditions[sel].sheet.clone();
        // Python _rebuild_table_columns (main_window 1758–1787): the Sheet column exists only for a multi-sheet
        // workbook; data columns use base width max(72, min(210, 8*max(4,len(header))+44)); a trailing 状态 column
        // (width 78) is always appended. R295 (#15/#7): Sheet conditional + status column.
        // R301: keep the Sheet column for every workbook (as Rust always did before R295; the existing table
        // tests and Sheet-ineligible pick checks rely on it). Python only adds it for multi-sheet workbooks.
        let has_sheet = true;
        let mut cols: Vec<(String, String)> = vec![("Sheet".into(), String::new())];
        // per-sheet visible columns (main_window._apply_workbook -> _rebuild_table_columns): only the
        // chosen letters of the selected row's sheet become table columns
        let allowed = self.state.sheet_visible_columns.as_ref().and_then(|m| m.get(&sheet));
        for (key, label) in workbook.display_columns.iter() {
            let (col_sheet, letter): (&str, &str) = match key.split_once('!') {
                Some((s, l)) => (s, l),
                None => (workbook.sheets.first().map(|s| s.as_str()).unwrap_or(""), key.as_str()),
            };
            if col_sheet != sheet { continue; }
            if let Some(set) = allowed {
                if !set.contains(&letter.to_uppercase()) { continue; }
            }
            cols.push((label.clone(), letter.to_string()));
        }
        // widths: Python base widths + trailing status column (78)
        let sheet_idx: Option<usize> = if has_sheet { Some(0) } else { None };
        cols.push(("状态".into(), String::new()));
        let status_idx = cols.len() - 1;
        let hf = theme::semibold(13.0);
        let mut widths: Vec<f32> = Vec::new();
        for (i, (label, _)) in cols.iter().enumerate() {
            let w = if Some(i) == sheet_idx { 86.0 } else if i == status_idx { 78.0 } else {
                let n = label.chars().count().max(4);
                (8.0 * n as f32 + 44.0).clamp(72.0, 210.0)
            };
            widths.push(w);
        }
        let gutter = 28.0; // R296 (#7): Python table_body = SheetRail 12 px + marker_gutter 16 px + table
        // main_window._fit_table_columns (1862–1922): scale the growable data columns to land on the panel
        // width (never below their measured base width); leftover positive rounding goes to the last data column.
        // Status column and Sheet stay fixed. Narrow panels keep base widths and scroll horizontally.
        let avail_fit = (body.width() - gutter - 8.0).max(0.0);
        let growable: Vec<usize> = (0..cols.len()).filter(|&i| i != status_idx && Some(i) != sheet_idx).collect();
        if avail_fit > 0.0 && !growable.is_empty() {
            let fixed: f32 = (0..widths.len()).filter(|i| !growable.contains(i)).map(|i| widths[i]).sum();
            let base: f32 = growable.iter().map(|&i| widths[i].max(1.0)).sum();
            let target = (growable.len() as f32 * 46.0).max(avail_fit - fixed);
            let scale = if base > 0.0 { target / base } else { 1.0 };
            for &i in &growable { let b = widths[i]; widths[i] = b.max((b * scale).round()); }
            let drift = avail_fit - widths.iter().sum::<f32>();
            if drift > 0.0 { let last = *growable.last().unwrap(); widths[last] += drift; }
        }
        let table_w: f32 = widths.iter().sum();
        let header_y = body.top() + 6.0;
        let header_h = 28.0;
        let rows_top = header_y + header_h + 6.0;
        let rows_bottom = body.bottom() - 10.0;
        // main_window._spotlight_hole: the SectionHeader + table bounding box grown by 6 px (the undimmed hole).
        self.last_spotlight_hole = Some(Rect::from_min_max(pos2(rect.left() - 6.0, rect.top() - 6.0), pos2(body.right() + 6.0, rows_bottom + 6.0)));
        let row_h = 27.85_f32;
        let scroll_x = self.scroll_table_x;
        let col_x = |i: usize| -> f32 { body.left() + gutter + widths[..i].iter().sum::<f32>() - scroll_x };
        // header (clipped)
        bp.with_clip_rect(body).rect_filled(Rect::from_min_max(pos2(body.left(), header_y - 2.0), pos2(body.right(), header_y + header_h + 2.0)), CornerRadius::ZERO, SURFACE);
        // Source-column header painting (DeviceHeaderView.set_pick_mode / paintSection + main_window._refresh_source_column_colors):
        // a column bound to a device is tinted with that device colour (94 % toward white) and carries a 4 px
        // device-colour bar at its left edge, with the tooltip "{column} ← {label}" (also outside pick mode).
        // While a card is picking, every header with a source letter is eligible — text #175CD3 and a 2 px
        // bottom bar in the picking device's colour; the hovered eligible column (pointer over its header OR over
        // its cells: main_window._set_pick_hover) gets the #DDEBFF fill unless it is bound (the device tint wins,
        // as in paintSection). Ineligible sections keep the ink text on white with a 1 px #EEF2F6 bottom rule.
        let pick_dev = self.source_pick.clone();
        let pick_color = pick_dev.as_ref().and_then(|id| self.state.cfg.devices.iter().position(|d| d.id == *id)).map(theme::device_color).unwrap_or(ACCENT);
        let band_left = body.left() + gutter;
        let header_band = Rect::from_min_max(pos2(band_left, header_y), pos2(body.right(), header_y + header_h));
        // _column_at_global: a source-button drag dropped over the header band or over the rows binds the column
        // under the pointer. Recorded every frame for finish_source_drag.
        self.last_pick_area = Some(Rect::from_min_max(pos2(band_left, header_y), pos2(body.right(), rows_bottom)));
        // While a source-button drag is running the hover position is suppressed by egui: follow the latest
        // pointer position instead so the column under the pointer stays highlighted (_set_pick_hover).
        let pointer = if self.source_drag_active { ui.ctx().pointer_latest_pos() } else { ui.ctx().pointer_hover_pos() };
        // hovered pick column: the pointer over the header band or over the table rows resolves to the column under
        // its x (main_window._set_pick_hover → DeviceHeaderView.hovered_section / delegate.hover_column).
        let hover_pick: Option<(usize, String)> = pick_dev.as_ref().and_then(|_| {
            let pos = pointer?;
            if pos.y < header_y || pos.y > rows_bottom || pos.x < band_left || pos.x > body.right() { return None; }
            for (i, (_, letter)) in cols.iter().enumerate() {
                let x0 = col_x(i); let x1 = x0 + widths[i];
                if x1 < band_left || x0 > body.right() - 2.0 { continue; }
                let clip = Rect::from_min_max(pos2(x0.max(band_left), header_y), pos2(x1.min(body.right()), header_y + header_h));
                if pos.x >= clip.left() && pos.x <= clip.right() {
                    if letter.is_empty() { return None; }
                    return Some((i, letter.clone()));
                }
            }
            None
        });
        for (i, (label, letter)) in cols.iter().enumerate() {
            let x0 = col_x(i); let x1 = x0 + widths[i];
            // R301: record every column's rect (even horizontally off-screen) so tests/diagnostics can address
            // it; painting below is still clipped to the visible band.
            self.last_header_rects.push((letter.clone(), Rect::from_min_max(pos2(x0, header_y), pos2(x1, header_y + header_h))));
            self.last_header_labels.push(label.clone());
            if x1 < band_left || x0 > body.right() - 2.0 { continue; }
            let clip = Rect::from_min_max(pos2(x0.max(band_left), header_y), pos2(x1.min(body.right()), header_y + header_h));
            let has_letter = !letter.is_empty();
            let eligible = pick_dev.is_some() && has_letter;
            let hovered = eligible && hover_pick.as_ref().map(|(hi, _)| *hi == i).unwrap_or(false);
            let bound = if has_letter { self.source_column_header(letter) } else { None };
            let bg = if let Some((c, _)) = &bound { Self::device_cell_tint(*c) } else if hovered { Color32::from_rgb(0xDD, 0xEB, 0xFF) } else { SURFACE };
            bp.with_clip_rect(clip).rect_filled(clip, CornerRadius::ZERO, bg);
            if let Some((c, _)) = &bound {
                bp.with_clip_rect(clip).rect_filled(Rect::from_min_max(pos2(clip.left(), header_y), pos2(clip.left() + 4.0, header_y + header_h)), CornerRadius::ZERO, *c);
            }
            let rule_y = clip.bottom() - if eligible { 3.0 } else { 1.0 };
            bp.with_clip_rect(clip).rect_filled(Rect::from_min_max(pos2(clip.left(), rule_y), pos2(clip.right(), clip.bottom())),
                CornerRadius::ZERO, if eligible { pick_color } else { Color32::from_rgb(0xEE, 0xF2, 0xF6) });
            let hp = ui.painter_at(clip);
            let text = widgets::elide(ui, label, &hf, (widths[i] - 10.0).max(10.0));
            let ink = if hovered || eligible { Color32::from_rgb(0x17, 0x5C, 0xD3) } else { INK };
            let text_y = header_y + (header_h - if eligible { 2.0 } else { 0.0 }) / 2.0;
            widgets::text(&hp, pos2((x0 + x1) / 2.0, text_y), Align2::CENTER_CENTER, &text, hf.clone(), ink);
            if let Some((_, tip)) = &bound {
                // header tooltip from _refresh_source_column_colors: "{column} ← {label}"
                let _ = ui.interact(clip, ui.id().with(("wb_header_tip", i)), Sense::hover()).on_hover_text(tip);
            }
        }
        if let Some(dev) = pick_dev.clone() {
            // Header click while picking (main_window._on_header_clicked): an eligible column binds this device
            // via change_device_source; a column without a source letter only sets the status detail and the
            // pick mode stays active. The clicked section is resolved from the pointer position.
            let band_resp = ui.interact(header_band, ui.id().with("wb_header_pick"), Sense::click());
            if band_resp.hovered() && hover_pick.is_some() && !table_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            if band_resp.clicked() && !table_blocked {
                if let Some(pos) = ui.ctx().pointer_interact_pos() {
                    let mut outcome: Option<(String, String)> = None;
                    for (i, (label, letter)) in cols.iter().enumerate() {
                        let x0 = col_x(i); let x1 = x0 + widths[i];
                        if x1 < band_left || x0 > body.right() - 2.0 { continue; }
                        let clip = Rect::from_min_max(pos2(x0.max(band_left), header_y), pos2(x1.min(body.right()), header_y + header_h));
                        if clip.contains(pos) { outcome = Some((letter.clone(), label.clone())); break; }
                    }
                    if let Some((letter, label)) = outcome {
                        if letter.is_empty() {
                            self.state.status_detail = "该列不能作为流量来源".to_string();
                        } else {
                            self.cancel_source_pick();
                            self.change_device_source(&dev, &letter, &label);
                        }
                    }
                }
            }
        }
        // body interaction
        let rows_rect = Rect::from_min_max(pos2(body.left(), rows_top), pos2(body.right(), rows_bottom));
        let scroll_area_resp = ui.interact(rows_rect, ui.id().with("wb_rows"), Sense::click_and_drag());
        if scroll_area_resp.hovered() && !table_blocked {
            let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
            let dx = ui.ctx().input(|i| i.smooth_scroll_delta.x);
            let shift = ui.ctx().input(|i| i.modifiers.shift);
            let max_x = (table_w - (rows_rect.width() - gutter - 8.0)).max(0.0);
            // R286 (#8): Shift+wheel scrolls the table horizontally; wheel DOWN (dy < 0) moves the page LEFT
            // (scroll offset grows) instead of the vertical/wrong-way scroll. Plain wheel keeps vertical scroll.
            if shift {
                let horiz = if dx != 0.0 { dx } else { dy };
                if horiz != 0.0 { self.scroll_table_x = (self.scroll_table_x - horiz).clamp(0.0, max_x); }
            } else {
                if dy != 0.0 { self.scroll_table_y = (self.scroll_table_y - dy).clamp(0.0, (conditions.len() as f32 * row_h - 10.0 * row_h).max(0.0)); }
                if dx != 0.0 { self.scroll_table_x = (self.scroll_table_x - dx).clamp(0.0, max_x); }
            }
        }
        if scroll_area_resp.clicked() && !table_blocked {
            if let Some(pos) = ui.ctx().pointer_interact_pos() {
                if pos.y >= rows_top && pos.y <= rows_bottom {
                    let row = ((pos.y - rows_top + self.scroll_table_y) / row_h) as usize;
                    if row < conditions.len() { actions.push(Action::SelectCondition(row)); }
                }
            }
        }
        let rp = ui.painter_at(rows_rect);
        // visible source letters of the table (main_window._header_source_letters): used by _row_marker_color
        let marker_letters: Vec<String> = self.visible_source_letters();
        let first = (self.scroll_table_y / row_h).floor() as usize;
        let last = (((self.scroll_table_y + rows_rect.height()) / row_h).ceil() as usize).min(conditions.len());
        for idx in first..last {
            let cond = &conditions[idx];
            let y = rows_top + idx as f32 * row_h - self.scroll_table_y;
            let row_rect = Rect::from_min_max(pos2(rows_rect.left(), y), pos2(rows_rect.right(), y + row_h));
            // R296 (#7): the selection highlight covers only the table cells right of the 28 px rail/gutter
            // (Python QTableWidget selection starts after SheetRail 12 + marker_gutter 16; gutter stays clean).
            if idx == sel {
                rp.rect_filled(Rect::from_min_max(pos2(rows_rect.left() + gutter, y + 1.0), pos2(rows_rect.right() - 2.0, y + row_h - 1.0)), CornerRadius::same(6), SELECTED_BG);
            }
            // RowIndicator (Python main_window.RowIndicator in the 16 px marker_gutter): ONE rounded vertical
            // bar on the selected row only — 12×16 box at gutter-local (2,(h−16)/2), 5 px round-cap line centred →
            // abs x = 12+2+6 = body.left()+20. While a slide runs the moving marker below replaces the static bar.
            // Non-selected rows carry NO marker: the old per-row blue/grey ticks were not Python's sheet rail
            // and collided with the indicator in the same gutter column.
            let gy = y + row_h / 2.0;
            if idx == sel && self.row_indicator_slide.is_none() {
                rp.rect_filled(Rect::from_center_size(pos2(rows_rect.left() + 20.0, gy), vec2(5.0, 10.0)), CornerRadius::same(3), self.row_marker_color(cond, &marker_letters));
            }
            let rf = theme::regular(12.5);
            for (i, (label, letter)) in cols.iter().enumerate() {
                let x0 = col_x(i); let x1 = x0 + widths[i];
                if x1 < rows_rect.left() + gutter || x0 > rows_rect.right() - 4.0 { continue; }
                let mut cell_letter = String::new();
                let value: String = if Some(i) == sheet_idx { cond.sheet.clone() } else {
                    let mut src = None;
                    if cond.sheet == sheet { src = Some(letter.clone()); }
                    else {
                        for (key, lab) in workbook.display_columns.iter() {
                            if lab == label { if let Some((s, l)) = key.split_once('!') { if s == cond.sheet { src = Some(l.to_string()); break; } } }
                        }
                    }
                    cell_letter = src.clone().unwrap_or_default().to_uppercase();
                    match src.and_then(|l| cond.source_values.get(&l)) { Some(v) => fmt_value(v), None => String::new() }
                };
                let clip = Rect::from_min_max(pos2(x0.max(rows_rect.left() + gutter), y), pos2(x1.min(rows_rect.right()), y + row_h));
                let cp = ui.painter_at(clip);
                // R295 (#15): Python DeviceCellDelegate.paint status column — a 30×max(18, h) rounded-7 pill
                // centred in the cell, tone colours STATUS_COLORS, white-free icon-only glyph in the fg colour.
                // Status mapping = view_state.condition_status: applied (last successful apply) → shut when
                // the experiment was zeroed (condition_applied_at None) / applied; history (applied_history)
                // → 已执行; read-only preview; else pending. (Rust apply is synchronous → no running state.)
                if i == status_idx {
                    let lp = self.state.last_apply.as_ref().filter(|a| a.success && a.index == idx);
                    let tone = if lp.is_some() {
                        if self.state.condition_applied_at.is_none() { "shut" } else { "applied" }
                    } else if self.state.applied_history.contains(&idx) { "history" }
                    else { "pending" };
                    let (bg, fg): (Color32, Color32) = match tone {
                        "applied" => (Color32::from_rgb(0xEC, 0xFD, 0xF3), Color32::from_rgb(0x06, 0x76, 0x47)),
                        "history" => (Color32::from_rgb(0xF0, 0xFD, 0xF4), Color32::from_rgb(0x3F, 0x62, 0x12)),
                        "shut" => (Color32::from_rgb(0xFE, 0xF3, 0xE2), Color32::from_rgb(0xB5, 0x47, 0x08)),
                        _ => (Color32::from_rgb(0xF2, 0xF4, 0xF7), Color32::from_rgb(0x47, 0x54, 0x67)),
                    };
                    let in_r = Rect::from_min_max(pos2(x0 + 3.0, y + 4.0), pos2(x1 - 3.0, y + row_h - 4.0));
                    let pill = Rect::from_min_size(pos2(in_r.left() + ((in_r.width() - 30.0).max(0.0)) / 2.0, in_r.top()), vec2(30.0, in_r.height().max(18.0)));
                    cp.rect_filled(pill, CornerRadius::same(7), bg);
                    let ctr = pill.center();
                    match tone {
                        "applied" => { cp.add(egui::Shape::line(vec![pos2(ctr.x - 4.4, ctr.y + 0.2), pos2(ctr.x - 1.2, ctr.y + 3.4), pos2(ctr.x + 4.6, ctr.y - 3.6)], Stroke::new(2.2, fg))); }
                        "history" => { cp.circle_stroke(ctr, 5.2, Stroke::new(1.7, fg)); cp.add(egui::Shape::line(vec![pos2(ctr.x - 2.6, ctr.y), pos2(ctr.x - 0.4, ctr.y + 2.0), pos2(ctr.x + 2.8, ctr.y - 2.4)], Stroke::new(1.7, fg))); }
                        "shut" => { cp.circle_stroke(ctr, 4.6, Stroke::new(1.5, fg)); cp.line_segment([pos2(ctr.x - 2.2, ctr.y), pos2(ctr.x + 2.2, ctr.y)], Stroke::new(1.5, fg)); }
                        _ => { cp.circle_stroke(ctr, 4.4, Stroke::new(1.5, fg)); }
                    }
                    continue;
                }
                // main_window._style_source_cell: a cell mapped to a device carries that device's 6 % tint;
                // abnormal cells get the red tint (#FECDCA / #912018); edited-but-clean cells show amber
                // ink (#B54708).
                let mut ink = INK;
                let mut bg: Option<Color32> = None;
                if !cell_letter.is_empty() {
                    let mapping = self.state.cfg.excel.mappings.iter().find(|m| m.column.trim().eq_ignore_ascii_case(&cell_letter));
                    if let Some(m) = mapping {
                        if let Some(di) = self.state.cfg.devices.iter().position(|d| d.id == m.device_id) {
                            bg = Some(Self::device_cell_tint(theme::device_color(di)));
                        }
                    }
                    let edited = self.state.edited_cells.contains(&(cond.sheet.clone(), cond.source_row, cell_letter.clone()));
                    let anomalies = self.state.cell_anomalies(cond, &cell_letter);
                    if !anomalies.is_empty() {
                        bg = Some(Color32::from_rgb(0xFE, 0xCD, 0xCA));
                        ink = Color32::from_rgb(0x91, 0x20, 0x18);
                    } else if edited {
                        ink = Color32::from_rgb(0xB5, 0x47, 0x08);
                    }
                }
                // R295 (#15): on the selected row the tint must not cover the blue selection highlight
                // (Python skips abnormal tint while selected and draws edited cells on #E8F1FF).
                if let Some(bg) = bg { if idx != sel { cp.rect_filled(clip, CornerRadius::ZERO, bg); } }
                if !value.is_empty() {
                    widgets::text(&cp, pos2((x0 + x1) / 2.0, gy), Align2::CENTER_CENTER, &value, rf.clone(), ink);
                }
                // pick mode: the hovered column's cells get the translucent blue veil (QColor(49, 108, 244, 30)),
                // painted after the text like DeviceCellDelegate.paint.
                if let Some((_, hl)) = &hover_pick {
                    if !cell_letter.is_empty() && cell_letter.eq_ignore_ascii_case(hl) {
                        cp.rect_filled(clip, CornerRadius::ZERO, Color32::from_rgba_unmultiplied(49, 108, 244, 30));
                    }
                }
            }
        }
        // R296 (#7): Python SheetRail (ui/sheet_rail.py) — only for multi-sheet workbooks: a 12 px column left of
        // the marker gutter, vertically centred over the table area, one 3 px round-cap horizontal bar per
        // contiguous sheet group (step 3+9=12): active sheet #316CF4, other sheets #CBD5E1.
        if rail_visible && !groups.is_empty() {
            let count = groups.len() as f32;
            let step = 12.0_f32;
            let top = header_y + ((rows_bottom - header_y) - (count * step - 9.0)) / 2.0;
            for (order, (sheet_name, first, last)) in groups.iter().enumerate() {
                let gy = top + order as f32 * step + 1.5;
                let active = *first <= sel && sel <= *last;
                let color = if active { Color32::from_rgb(0x31, 0x6C, 0xF4) } else { Color32::from_rgb(0xCB, 0xD5, 0xE1) };
                bp.rect_filled(Rect::from_min_size(pos2(rows_rect.left() + 1.5, gy - 1.5), vec2(9.0, 3.0)), CornerRadius::same(2), color);
                // R306 (#7 residual): Python SheetRail.mousePressEvent — clicking a sheet bar selects that sheet's
                // first condition row (hover shows the sheet name tooltip; the wave animation stays unimplemented).
                let hit = Rect::from_center_size(pos2(rows_rect.left() + 6.0, gy), vec2(12.0, 12.0));
                let resp = ui.interact(hit, ui.id().with(("sheet_rail_hit", order)), Sense::click());
                if resp.hovered() && !table_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                let resp = if table_blocked { resp } else { resp.on_hover_text(sheet_name.as_str()) };
                if resp.clicked() && !table_blocked { actions.push(Action::SelectCondition(*first)); }
            }
        }
        // ---- row marker animations (main_window._slide_row_indicator / _pulse_row_indicator) ----
        // Painted in the gutter band, clipped to the workbook card so the ripple may overflow the
        // 24 px gutter (Python's IndicatorRipple is an overlay in the gutter for the same reason).
        let gp = ui.painter_at(Rect::from_min_max(pos2(rect.left() + 1.0, rows_rect.top()), rows_rect.max));
        if let Some(anim) = self.row_indicator_slide.clone() {
            // R296 (#7): two Python animations share this painter: fast = _sync_row_indicator (80 ms InOutCubic
            // squeeze → 50 ms OutCubic travel → 60 ms OutCubic grow, on every selection change); long =
            // _slide_row_indicator (120 ms InCubic → 170 ms InOutCubic → 140 ms OutBack, double-click apply).
            let (sq, tr, gr, total) = if anim.fast { (80.0_f32, 50.0_f32, 60.0_f32, 190.0_f32) } else { (SLIDE_SQUEEZE_MS, SLIDE_TRAVEL_MS, SLIDE_GROW_MS, SLIDE_TOTAL_MS) };
            let el = animate_now_ms(anim.t0);
            if el >= total {
                self.row_indicator_slide = None;
            } else {
                let cy_old = rows_top + anim.from_row as f32 * row_h - self.scroll_table_y + row_h / 2.0;
                let cy_new = rows_top + anim.to_row as f32 * row_h - self.scroll_table_y + row_h / 2.0;
                let cx = rows_rect.left() + 20.0;
                let (y, h, color) = if el < sq {
                    let k = if anim.fast { ease_in_out_cubic(el / sq) } else { ease_in_cubic(el / sq) };
                    (cy_old, 10.0 + (2.0 - 10.0) * k, anim.from_color)
                } else if el < sq + tr {
                    let k = if anim.fast { ease_out_cubic((el - sq) / tr) } else { ease_in_out_cubic((el - sq) / tr) };
                    (cy_old + (cy_new - cy_old) * k, 2.0, anim.to_color)
                } else {
                    let k = if anim.fast { ease_out_cubic((el - sq - tr) / gr) } else { ease_out_back((el - sq - tr) / gr) };
                    (cy_new, 2.0 + (10.0 - 2.0) * k, anim.to_color)
                };
                gp.rect_filled(Rect::from_center_size(pos2(cx, y), vec2(5.0, h.max(2.0))), CornerRadius::same(3), color);
                ui.ctx().request_repaint_after(std::time::Duration::from_millis(16));
            }
        }
        if let Some(rip) = self.row_indicator_ripple.clone() {
            let el = animate_now_ms(rip.t0);
            if el >= RIPPLE_MS {
                self.row_indicator_ripple = None;
            } else {
                let p = ease_out_cubic(el / RIPPLE_MS);
                let alpha = ripple_alpha(p);
                if alpha > 0 {
                    let cy = rows_top + rip.row as f32 * row_h - self.scroll_table_y + row_h / 2.0;
                    let grow = ripple_radius(p);
                    let color = Color32::from_rgba_unmultiplied(rip.color.r(), rip.color.g(), rip.color.b(), alpha);
                    gp.add(egui::Shape::ellipse_stroke(pos2(rows_rect.left() + 20.0, cy), vec2(grow, grow * 1.15), Stroke::new(2.6, color)));
                }
                ui.ctx().request_repaint_after(std::time::Duration::from_millis(16));
                ui.ctx().request_repaint();
            }
        }
        // double-click on a source cell opens the inline editor (QTableWidget DoubleClicked; only
        // source columns — the Sheet column and spacer have no letter).
        if scroll_area_resp.double_clicked() && !table_blocked && self.cell_edit.is_none() && self.formula_prompt.is_none() {
            if let Some(pos) = ui.ctx().pointer_interact_pos() {
                if pos.y >= rows_top && pos.y <= rows_bottom && pos.x >= rows_rect.left() + gutter && pos.x <= rows_rect.right() - 4.0 {
                    let row_idx = ((pos.y - rows_top + self.scroll_table_y) / row_h) as usize;
                    if row_idx < conditions.len() {
                        let mut hit_letter: Option<String> = None;
                        for (i, (_label, letter)) in cols.iter().enumerate() {
                            if letter.is_empty() { continue; }
                            let x0 = col_x(i); let x1 = x0 + widths[i];
                            if pos.x >= x0 && pos.x < x1 { hit_letter = Some(letter.clone()); break; }
                        }
                        self.handle_cell_double_click(row_idx, hit_letter.as_deref());
                    }
                }
            }
        }
        // inline editor overlay: Enter / focus-out commits, Esc cancels
        // inline editor overlay: Enter / focus-out commits, Esc cancels — while its edit context menu is open the
        // popup holds the keyboard and the pointer: no commit, the editor stays open (see part 91)
        if let Some(mut ed) = self.cell_edit.take() {
            let y = rows_top + ed.index as f32 * row_h - self.scroll_table_y;
            let col_hit = cols.iter().enumerate().find(|(_, (_l, letter))| letter.eq_ignore_ascii_case(&ed.letter)).map(|(i, _)| i);
            let visible = y + row_h > rows_top && y < rows_bottom;
            let mut finished: Option<(bool, CellEditor)> = None;
            if let (Some(ci), true) = (col_hit, visible) {
                let x0 = col_x(ci); let x1 = x0 + widths[ci];
                // the cell is on screen horizontally (existing guard: the clipped cell box is wider than 12 px)
                let visible_w = x1.min(rows_rect.right()) - x0.max(rows_rect.left() + gutter) - 2.0;
                if visible_w > 12.0 {
                    // QLineEdit#cellEditor at the Qt delegate geometry and look (table_delegate.DeviceCellDelegate.
                    // createEditor / updateEditorGeometry, probed offscreen): white, 1 px #316CF4 border, radius 4,
                    // mono 12 px #182235, padding 0 5px + textMargins 4, text centred (Qt.AlignCenter), the whole
                    // value selected when the editor opens (QTimer.singleShot(0, editor.selectAll)).
                    let editor_rect = cell_editor_rect(x0, widths[ci], y, row_h);
                    let ep = ui.painter_at(rows_rect);
                    ep.rect_filled(editor_rect, CornerRadius::same(4), Color32::WHITE);
                    ep.rect_stroke(editor_rect, CornerRadius::same(4), Stroke::new(1.0, ACCENT), egui::StrokeKind::Inside);
                    let inner = Rect::from_min_max(pos2(editor_rect.left() + 10.0, editor_rect.top() + 1.0), pos2(editor_rect.right() - 10.0, editor_rect.bottom() - 1.0));
                    // QLineEdit#cellEditor (table_delegate.DeviceCellDelegate.createEditor) keeps QLineEdit's default
                    // context menu: the standard edit menu through the shared EditCtxState helpers (fourth user).
                    let field_id = ui.id().with("cell_editor_input");
                    // a newly opened editor is a fresh QLineEdit in Qt: drop the previous session's TextEdit state
                    // (undo history, selection, caret) so reopening starts clean
                    if ed.just_opened { ui.ctx().data_mut(|d| d.remove::<egui::widgets::text_edit::TextEditState>(field_id)); }
                    clipboard_mirror_scan(ui, &mut self.clipboard_has_text);
                    let was_blocked = self.cell_edit_ctx.blocked();
                    let others = self.log_edit_ctx.blocked() || self.dev_edit_ctx.blocked() || self.dialog_state.help_edit_ctx.blocked() || self.dialog_state.device_edit_blocked();
                    let fr = edit_ctx_before_text(ui, &mut self.cell_edit_ctx, field_id, editor_rect, &mut ed.buffer, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others);
                    // the editor is a child of the table viewport in Qt: clip it to the rows area (a min-width editor
                    // may overhang a narrow column into its neighbours, but never outside the viewport)
                    let saved_clip = ui.clip_rect();
                    ui.set_clip_rect(saved_clip.intersect(rows_rect));
                    let resp = ui.scope(|ui| {
                        // QSS selection-background-color #2F6FED / selection-color #FFFFFF (palette Highlight)
                        ui.visuals_mut().selection.bg_fill = Color32::from_rgb(0x2F, 0x6F, 0xED);
                        ui.visuals_mut().selection.stroke = egui::Stroke::new(1.0, Color32::WHITE);
                        ui.put(inner, egui::TextEdit::singleline(&mut ed.buffer).id(field_id)
                            .frame(egui::Frame::new().fill(Color32::TRANSPARENT))
                            .font(theme::mono(12.0)).text_color(INK)
                            .horizontal_align(egui::Align::Center)
                            .margin(egui::Margin::symmetric(0, 2)))
                    }).inner;
                    ui.set_clip_rect(saved_clip);
                    if ed.just_opened {
                        resp.request_focus();
                        // QTimer.singleShot(0, editor.selectAll): the whole value starts selected, typing replaces it
                        let mut ts = egui::text_edit::TextEditState::load(ui.ctx(), field_id).unwrap_or_default();
                        let n = ed.buffer.chars().count();
                        ts.cursor.set_char_range(Some(egui::text::CCursorRange::two(egui::text::CCursor::new(0), egui::text::CCursor::new(n))));
                        ts.store(ui.ctx(), field_id);
                        ed.just_opened = false;
                    }
                    edit_ctx_after_text_input(ui, &mut self.cell_edit_ctx, field_id, editor_rect, &ed.buffer, fr.pending_cursor, fr.refocus);
                    let (esc, enter) = ui.ctx().input(|i| (i.key_pressed(egui::Key::Escape), i.key_pressed(egui::Key::Enter)));
                    // the popup grabs the keyboard and the focus: Enter/Esc/lost-focus must not commit while it is open
                    let popup_holds = was_blocked || self.cell_edit_ctx.menu.is_some();
                    if popup_holds {
                        edit_ctx_paint(ui, &mut self.cell_edit_ctx, field_id, &ed.buffer, self.clipboard_has_text);
                        self.cell_edit = Some(ed);
                    } else if esc { finished = Some((false, ed)); }
                    else if enter && resp.has_focus() { finished = Some((true, ed)); }
                    else if resp.lost_focus() { finished = Some((true, ed)); }
                    else {
                        edit_ctx_paint(ui, &mut self.cell_edit_ctx, field_id, &ed.buffer, self.clipboard_has_text);
                        self.cell_edit = Some(ed);
                    }
                } else { self.cell_edit = Some(ed); }
            } else { self.cell_edit = Some(ed); }
            if let Some((commit, ed)) = finished {
                self.cell_edit_ctx.reset();
                if commit { self.commit_cell_text(ed); }
            }
            // the swallowed press is over once the primary button is up and its release frame has passed
            let (pd, pr) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
            if self.cell_edit_ctx.swallow_click && !pd && !pr { self.cell_edit_ctx.swallow_click = false; }
        } else { self.cell_edit_ctx.reset(); }
        // horizontal scrollbar
        let track = Rect::from_min_max(pos2(rows_rect.left() + gutter, rows_rect.bottom() + 2.0), pos2(rows_rect.right() - 4.0, rows_rect.bottom() + 6.0));
        let content_w = rows_rect.width() - gutter;
        if table_w > content_w {
            let thumb_w = (track.width() * content_w / table_w).max(40.0);
            let max_scroll = table_w - content_w;
            let frac = if max_scroll > 0.0 { self.scroll_table_x / max_scroll } else { 0.0 };
            let tx = track.left() + (track.width() - thumb_w) * frac.clamp(0.0, 1.0);
            rp.rect_filled(Rect::from_min_size(pos2(tx, track.top()), vec2(thumb_w, 4.0)), CornerRadius::same(2), Color32::from_rgb(0xCB, 0xD5, 0xE1));
        }
        // vertical scrollbar
        let total_h = conditions.len() as f32 * row_h;
        if total_h > rows_rect.height() {
            let track_x = rows_rect.right() - 3.0;
            let thumb_h = (rows_rect.height() * rows_rect.height() / total_h).max(30.0);
            let frac = (self.scroll_table_y / (total_h - rows_rect.height()).max(1.0)).clamp(0.0, 1.0);
            let ty = rows_rect.top() + (rows_rect.height() - thumb_h) * frac;
            rp.rect_filled(Rect::from_min_size(pos2(track_x, ty), vec2(4.0, thumb_h)), CornerRadius::same(2), Color32::from_rgb(0xD5, 0xDC, 0xE6));
        }
        // sheet rail (mini-map): one short round-capped bar per sheet group, centred in the rail
        // (ui/sheet_rail.py: blue #316CF4 for the active group, #CBD5E1 otherwise; hover darkens and widens)
        if rail_visible && !groups.is_empty() {
            let rail = Rect::from_min_max(pos2(rows_rect.left(), rows_top), pos2(rows_rect.left() + 12.0, rows_bottom));
            let resp = ui.interact(rail.expand(3.0), ui.id().with("sheet_rail"), Sense::click());
            let hit = if (resp.hovered() || resp.clicked()) && !table_blocked {
                ui.ctx().pointer_interact_pos().and_then(|pos| rail_hit_index(pos.y - rail.top(), rail.height(), groups.len()))
            } else { None };
            let centers = rail_bar_centers(rail.height(), groups.len());
            let cx = rail.center().x;
            for (order, (_sheet, first, last)) in groups.iter().enumerate() {
                let active = *first <= sel && sel <= *last;
                let hovered = hit == Some(order);
                let (w, color) = match (hovered, active) {
                    (true, true) => (12.0, Color32::from_rgb(0x1D, 0x4E, 0xD8)),
                    (true, false) => (12.0, Color32::from_rgb(0x94, 0xA3, 0xB8)),
                    (false, true) => (10.0, Color32::from_rgb(0x31, 0x6C, 0xF4)),
                    (false, false) => (10.0, Color32::from_rgb(0xCB, 0xD5, 0xE1)),
                };
                let y = rail.top() + centers[order];
                p.rect_filled(Rect::from_center_size(pos2(cx, y), vec2(w, 3.0)), CornerRadius::same(2), color);
            }
            if let Some(order) = hit {
                if resp.hovered() {
                    ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
                    let label = &groups[order].0;
                    let font = theme::medium(11.5);
                    let tw = widgets::text_width(ui, label, &font);
                    let tip = Rect::from_min_size(pos2(rail.right() + 8.0, rail.top() + centers[order] - 11.0), vec2(tw + 16.0, 22.0));
                    widgets::rounded(&p, tip, 6, INK, None);
                    widgets::text(&p, tip.center(), Align2::CENTER_CENTER, label, font, Color32::WHITE);
                }
            }
            if resp.clicked() && !table_blocked {
                if let Some(order) = hit {
                    let first = groups[order].1;
                    self.state.selected_condition = Some(first);
                    self.scroll_table_to(first);
                    let sheet = groups[order].0.clone();
                    self.state.push_log("INFO", format!("工作表导航：跳转到「{sheet}」第一行（第 {} 行）", first + 1));
                }
            }
        }
    }

    // ================================================================ log panel
/// theme.mix_with_white (amount 0..1: 0 = colour, 1 = white) — used for the 6 % device tint of
/// table cells mapped to a device (main_window._device_tint -> tint(colour, 0.94)).
pub fn mix_with_white(color: Color32, amount: f32) -> Color32 {
    let a = amount.clamp(0.0, 1.0);
    let mix = |c: u8| -> u8 { (c as f32 + (255.0 - c as f32) * a).round().clamp(0.0, 255.0) as u8 };
    Color32::from_rgb(mix(color.r()), mix(color.g()), mix(color.b()))
}

/// Device tint of a mapped table cell: colour mixed 94 % toward white (main_window._device_tint).
pub fn device_cell_tint(color: Color32) -> Color32 { Self::mix_with_white(color, 0.94) }

    /// The text selected inside one log message (None when nothing is selected). Offsets are character
    /// indices into the row's display text — the text the QLabel shows (log_display_message).
    pub fn log_selected_text(&self) -> Option<String> {
        let sel = self.log_sel.as_ref()?;
        let (a, b) = sel.range();
        if a >= b { return None; }
        let disp = log_display_message(&sel.text);
        let chars: Vec<char> = disp.chars().collect();
        if a >= chars.len() { return None; }
        Some(chars[a..b.min(chars.len())].iter().collect())
    }

    fn paint_logs(&mut self, ui: &mut Ui, rect: Rect, actions: &mut Vec<Action>) {
        // While the search field's context menu is open it grabs the pointer and keyboard like a QMenu popup: the
        // frame in which a click closes it must not also activate whatever widget sits underneath (header icons,
        // filter chips, 最新 pill, log rows). Captured before the search block may close or open the menu.
        let search_popup_open = self.log_edit_ctx.menu.is_some() || self.log_edit_ctx.swallow_click || self.dev_edit_ctx.menu.is_some() || self.dev_edit_ctx.swallow_click || self.dialog_state.help_edit_ctx.menu.is_some() || self.dialog_state.help_edit_ctx.swallow_click || self.cell_edit_ctx.menu.is_some() || self.cell_edit_ctx.swallow_click || self.setpoint_edit_ctx.menu.is_some() || self.setpoint_edit_ctx.swallow_click || self.dialog_state.device_edit_blocked();
        let search_click_blocked = search_popup_open;
        let p = ui.painter_at(rect);
        self.last_log_chip_rects.clear();
        self.last_log_row_rects.clear();
        widgets::rounded(&p, rect, 14, SURFACE, Some(LINE));
        let cy = rect.top() + 24.0;
        widgets::icon(&p, Rect::from_min_size(pos2(rect.left() + 16.0, cy - 9.0), vec2(18.0, 18.0)), Icon::Book, ACCENT, 1.7);
        widgets::text(&p, pos2(rect.left() + 43.0, cy), Align2::LEFT_CENTER, "运行日志", theme::semibold(15.5), INK);
        // filter chips (log_panel._header tab_buttons + _update_tabs): QToolButton#logTab, fixed height 24,
        // ToolButtonTextBesideIcon with an 11×11 "dot" icon (icons.py: a circle of radius 5.6 on the 18 px
        // canvas → radius 5.6·11/18 ≈ 3.42 px). TAB_QSS: background #F6F8FB, color #667085, weight 600,
        // border-radius 10, padding 2px 7px, font-size 10.8px; TAB_QSS_ACTIVE: background #D6E6FF, color
        // #0B4FD8, weight 700. TAB_DOTS: COND #12B76A, INFO #2563EB, WARN #B54708, ERROR #C0322F; ALL has
        // no dot. Header spacing 6. (Only Inter Medium/SemiBold are embedded, so both weights draw with the
        // SemiBold face.)
        let filters = [LogFilter::All, LogFilter::Condition, LogFilter::Info, LogFilter::Warn, LogFilter::Error];
        let dot_colors: [Option<Color32>; 5] = [None, Some(Color32::from_rgb(0x12, 0xB7, 0x6A)), Some(Color32::from_rgb(0x25, 0x63, 0xEB)), Some(Color32::from_rgb(0xB5, 0x47, 0x08)), Some(Color32::from_rgb(0xC0, 0x32, 0x2F))];
        let tab_qss_bg = Color32::from_rgb(0xF6, 0xF8, 0xFB);
        let tab_qss_active_bg = Color32::from_rgb(0xD6, 0xE6, 0xFF);
        let tab_qss_fg = Color32::from_rgb(0x66, 0x70, 0x85);
        let tab_qss_active_fg = Color32::from_rgb(0x0B, 0x4F, 0xD8);
        let cf = theme::semibold(10.8);
        // R308 (#1/#2 user review): responsive log header. The old layout started the chips at a fixed
        // left+124 and laid them out unconditionally while the search field / icons were right-aligned, so on a
        // narrow left column the chips ran under the search box and icon buttons. Now: the search field shrinks
        // to the free space between the title and the right-hand controls (never overlapping), and when the
        // chips do not fit on the title row they wrap to a second row (header grows by 26 px; the log body
        // starts below it). Chips that would still overflow the row are skipped, not overdrawn.
        let entries: Vec<&LogEntry> = self.state.logs.iter().filter(|e| self.state.log_filter.matches(e) && self.state.log_matches_search(e)).collect();
        let show_latest_top = !self.log_follow && !entries.is_empty();
        let latest_font_top = theme::semibold(10.5);
        let latest_w_top = 9.0 + 12.0 + 3.0 + widgets::text_width(ui, "最新", &latest_font_top) + 9.0;
        let icon_shift_top = if show_latest_top { latest_w_top + 10.0 } else { 0.0 };
        let icons_left = rect.right() - 18.0 - 26.0 * 3.0 + 4.0 - icon_shift_top;
        let log_search_open = self.state.log_search_open;
        let title_end = rect.left() + 43.0 + widgets::text_width(ui, "运行日志", &theme::semibold(15.5)) + 8.0;
        let mut sr_left = 0.0_f32;
        let mut sr_width = 0.0_f32;
        if log_search_open {
            let available = (icons_left - 12.0 - title_end).max(0.0);
            sr_width = 182.0_f32.min(available);
            if sr_width < 80.0 { sr_width = 0.0; } // extremely narrow: omit the field rather than draw it over the title
            sr_left = icons_left - 12.0 - sr_width;
        }
        let mut chip_widths: Vec<f32> = Vec::new();
        for (i, f) in filters.iter().enumerate() {
            let text = format!("{} {}", f.label(), self.state.log_count(*f));
            chip_widths.push(widgets::text_width(ui, &text, &cf) + 14.0 + if dot_colors[i].is_some() { 11.0 } else { 0.0 });
        }
        let chips_total: f32 = chip_widths.iter().sum::<f32>() + 6.0 * (filters.len() as f32 - 1.0);
        let row1_limit = if log_search_open && sr_width > 0.0 { sr_left - 8.0 } else { icons_left - 8.0 };
        let single_row = rect.left() + 124.0 + chips_total <= row1_limit;
        let (chips_x0, chip_y) = if single_row { (rect.left() + 124.0, cy - 12.0) } else { (rect.left() + 16.0, rect.top() + 42.0) };
        let chips_limit = if single_row { row1_limit } else { rect.right() - 16.0 };
        let header_extra = if single_row { 0.0 } else { 26.0 };
        let mut x = chips_x0;
        for (i, f) in filters.iter().enumerate() {
            let label = f.label();
            let count = self.state.log_count(*f);
            let text = format!("{label} {count}");
            let has_dot = dot_colors[i].is_some();
            let w = chip_widths[i];
            let r = Rect::from_min_size(pos2(x, chip_y), vec2(w, 24.0));
            if r.right() > chips_limit + 0.5 { x += w + 6.0; continue; } // no room: skip instead of overlapping
            let active = self.state.log_filter == *f;
            let resp = ui.interact(r, ui.id().with(("lf", i)), Sense::click());
            if resp.hovered() && !search_click_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            self.last_log_chip_rects.push((*f, r));
            widgets::rounded(&p, r, 10, if active { tab_qss_active_bg } else { tab_qss_bg }, None);
            let ink = if active { tab_qss_active_fg } else { tab_qss_fg };
            if let Some(dot) = dot_colors[i] {
                p.circle_filled(pos2(r.left() + 7.0 + 5.5, r.center().y), 5.6 * 11.0 / 18.0, dot);
                widgets::text(&p, pos2(r.left() + 7.0 + 11.0, r.center().y), Align2::LEFT_CENTER, &text, cf.clone(), ink);
            } else {
                widgets::text(&p, pos2(r.center().x, r.center().y), Align2::CENTER_CENTER, &text, cf.clone(), ink);
            }
            if resp.clicked() && !search_click_blocked { actions.push(Action::LogFilter(*f)); }
            x += w + 6.0;
        }
        // rows geometry first: the header's 最新 pill and the follow pinning need the entry list
        let body = Rect::from_min_max(pos2(rect.left() + 10.0, rect.top() + 46.0 + header_extra), pos2(rect.right() - 10.0, rect.bottom() - 8.0));
        // row geometry: log_panel._display_message + _row_height — the message is word-wrapped at
        // message_width = max(40, width − 16 − 49 − 8 − 42 − 8) and every row is max(rect_h + inset, badge_h) + 6:
        // 27 px for one line and +19 px per extra line (Qt boundingRect line pitch of the 12.6 px font).
        // Wrapped line counts are cached per (display text, wrap width).
        let row_h = 27.0_f32;
        let msg_font = theme::regular(12.6);
        let msg_x = body.left() + 115.0;
        let msg_max_w = (body.right() - msg_x - 8.0).max(40.0);
        let displays: Vec<String> = entries.iter().map(|e| log_display_message(&e.text)).collect();
        let mut line_counts: Vec<u32> = Vec::with_capacity(entries.len());
        let width_bits = msg_max_w.to_bits();
        for d in &displays {
            let key = (log_text_hash(d), width_bits);
            if let Some(&n) = self.log_wrap_cache.get(&key) { line_counts.push(n); continue; }
            let g = ui.painter().layout(d.clone(), msg_font.clone(), Color32::from_rgb(0x34, 0x40, 0x54), msg_max_w);
            let n = g.rows.len().max(1) as u32;
            if self.log_wrap_cache.len() > 8192 { self.log_wrap_cache.clear(); }
            self.log_wrap_cache.insert(key, n);
            line_counts.push(n);
        }
        let heights: Vec<f32> = line_counts.iter().map(|&n| row_h + 19.0 * n.saturating_sub(1) as f32).collect();
        let mut row_offsets: Vec<f32> = Vec::with_capacity(entries.len());
        let mut acc = 0.0_f32;
        for h in &heights { row_offsets.push(acc); acc += *h; }
        let total_h_now = acc;
        let max_scroll_now = (total_h_now - body.height()).max(0.0);
        // Python log_panel: _follow (default True) pins the view to the newest line whenever the rows
        // are synced (_scroll_to_bottom); _on_scroll sets _follow = value >= maximum - 4, so reaching
        // the tail again (or the list becoming short enough to clamp) resumes following. The 最新 pill
        // (logLatestButton) is shown while not following and there are entries; clicking it calls
        // _resume_follow.
        if self.log_follow {
            self.scroll_log = max_scroll_now;
        } else {
            self.scroll_log = self.scroll_log.clamp(0.0, max_scroll_now);
            if self.scroll_log >= max_scroll_now - 4.0 { self.log_follow = true; }
        }
        let show_latest = !self.log_follow && !entries.is_empty();
        let latest_font = theme::semibold(10.5);
        let latest_w = 9.0 + 12.0 + 3.0 + widgets::text_width(ui, "最新", &latest_font) + 9.0;
        // the pill sits between the copy and clear icon buttons and pushes search/copy left (as the
        // Qt header layout does when latest_btn is shown)
        let icon_shift = if show_latest { latest_w + 10.0 } else { 0.0 };
        // right icons
        let icons = [(Icon::Search, Action::ToggleLogSearch), (Icon::Copy, Action::CopyLogs), (Icon::Trash, Action::ClearLogs)];
        for (i, (ic, act)) in icons.iter().enumerate() {
            let shift = if i < 2 { icon_shift } else { 0.0 };
            let r = Rect::from_min_size(pos2(rect.right() - 18.0 - 26.0 * (3 - i) as f32 + 4.0 - shift, cy - 8.0), vec2(16.0, 16.0));
            // log_panel._icon_button + ICON_QSS: a 24×24 QToolButton, radius 5, :hover background #F2F4F7,
            // icon #667085 (16 px in a 15 px icon box). Rust keeps the search glyph visible while the search
            // field is open (accent tint) instead of hiding the button like Qt.
            let bx = r.expand(4.0);
            let resp = ui.interact(bx, ui.id().with(("lgic", i)), Sense::click());
            let search_open = i == 0 && self.state.log_search_open;
            if resp.hovered() && !search_click_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); widgets::rounded(&p, bx, 5, MUTED_BG, None); }
            if search_open { widgets::rounded(&p, bx, 5, ACCENT_SOFT, None); }
            widgets::icon(&p, r, *ic, if search_open { ACCENT } else { Color32::from_rgb(0x66, 0x70, 0x85) }, 1.5);
            if resp.clicked() && !search_click_blocked { actions.push(act.clone()); }
        }
        if show_latest {
            let pr = Rect::from_min_size(pos2(rect.right() - 50.0 - latest_w, cy - 12.0), vec2(latest_w, 24.0));
            let resp = ui.interact(pr, ui.id().with("log_latest"), Sense::click());
            let hovered = resp.hovered() && !search_click_blocked;
            if hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            // logLatestButton: background #EAF2FF, hover #DDEBFF, color #175CD3, radius 12, padding
            // 2px 9px, 10.5px semibold; 12px chevron icon in #175CD3 before the label
            widgets::pill(&p, pr, if hovered { Color32::from_rgb(0xDD, 0xEB, 0xFF) } else { Color32::from_rgb(0xEA, 0xF2, 0xFF) }, None);
            widgets::icon(&p, Rect::from_min_size(pos2(pr.left() + 9.0, pr.center().y - 6.0), vec2(12.0, 12.0)), Icon::ChevronDown, Color32::from_rgb(0x17, 0x5C, 0xD3), 1.5);
            widgets::text(&p, pos2(pr.left() + 24.0, pr.center().y), Align2::LEFT_CENTER, "最新", latest_font.clone(), Color32::from_rgb(0x17, 0x5C, 0xD3));
            if resp.clicked() && !search_click_blocked { self.log_follow = true; self.scroll_log = max_scroll_now; }
        }
        if log_search_open && sr_width > 0.0 {
            // R308 (#1/#2): the search box is laid out from the responsive precomputation above (it shrinks rather than overlapping chips/title).
            let sr = Rect::from_min_size(pos2(sr_left, cy - 13.0), vec2(sr_width, 26.0));
            widgets::rounded(&p, sr, 8, SURFACE, Some(INPUT_LINE));
            let field_id = ui.id().with("log_search_input");
            let mut query = self.state.log_search.clone();
            // clipboard mirror: egui emits Paste / Copy / Cut events for the focused text field
            clipboard_mirror_scan(ui, &mut self.clipboard_has_text);
            // edit context menu of QLineEdit#logSearch (DefaultContextMenu -> QLineEdit's standard edit menu):
            // handled before the TextEdit so the activating click never reaches the field; while open the popup
            // holds the keyboard (focus was surrendered on open, restored on close like a QMenu popup)
            let others = self.dev_edit_ctx.menu.is_some() || self.dev_edit_ctx.swallow_click;
            let fr = edit_ctx_before_text(ui, &mut self.log_edit_ctx, field_id, sr, &mut query, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others);
            if self.log_edit_ctx.menu.is_some() { self.log_ctx_menu = None; }
            let inner = sr.shrink2(vec2(8.0, 3.0));
            let hint = egui::RichText::new("搜索日志…").font(theme::regular(11.5)).color(SUBTLE);
            let resp = ui.put(inner, egui::TextEdit::singleline(&mut query).id(field_id).frame(egui::Frame::new().fill(Color32::TRANSPARENT)).hint_text(hint).font(theme::regular(11.5)).text_color(INK).margin(egui::Margin::symmetric(0, 3)));
            if resp.changed() || self.state.log_search != query { self.state.log_search = query.clone(); }
            edit_ctx_after_text_input(ui, &mut self.log_edit_ctx, field_id, sr, &query, fr.pending_cursor, fr.refocus);
            edit_ctx_paint(ui, &mut self.log_edit_ctx, field_id, &query, self.clipboard_has_text);
        } else { self.log_edit_ctx.reset(); }
        let rows_id = ui.id().with("log_rows");
        // ClickFocus on the rows area (QLabel TextSelectableByMouse has Qt.ClickFocus): a press inside a message
        // focuses the rows so Ctrl+C reaches the selection.
        let rows_resp = ui.interact(body, rows_id, Sense::click());
        if rows_resp.hovered() && !search_click_blocked && self.dialog == Dialog::None { // R286: modal dialogs own the wheel
            let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
            if dy != 0.0 {
                let v = (self.scroll_log - dy).clamp(0.0, max_scroll_now);
                self.scroll_log = v;
                // _on_scroll: valueChanged fires for wheel, track and programmatic changes alike
                self.log_follow = v >= max_scroll_now - 4.0;
            }
        }
        let painters = ui.painter_at(body);
        // Hover highlight of one row (log_panel.py: QFrame#logRow:hover { background:#F8FAFC }).
        // The pointer must be inside the rows area and clear of the scrollbar strip when the list
        // overflows; Python hits the whole QFrame of the row, so the band spans the whole (possibly
        // multi-line) row. Rows have variable height → locate the row containing the content y.
        let overflowing = total_h_now > body.height();
        let row_at = |content_y: f32| -> Option<usize> {
            if content_y < 0.0 || entries.is_empty() { return None; }
            let i = match row_offsets.binary_search_by(|o| o.partial_cmp(&content_y).unwrap_or(std::cmp::Ordering::Less)) { Ok(i) => i, Err(i) => i.saturating_sub(1) };
            if content_y < row_offsets[i] + heights[i] { Some(i) } else { None }
        };
        let hover_row: Option<usize> = if search_click_blocked { None } else { ui.ctx().pointer_hover_pos().and_then(|pos| {
            if pos.x < body.left() || pos.x > body.right() || pos.y < body.top() || pos.y > body.bottom() { return None; }
            if overflowing && pos.x >= rect.right() - 24.0 { return None; }
            row_at(pos.y - body.top() + self.scroll_log)
        }) };
        let first = row_at(self.scroll_log).unwrap_or(0);
        let query = self.state.log_search.trim().to_string();
        // Text selection (log_panel.py QLabel#logMessage TextSelectableByMouse): the selection belongs to one
        // row; it stays while that entry is still among the filtered entries (scrolling, new rows arriving)
        // and is dropped when the filter/search hides it or the 1000-row cap evicts it.
        if let Some(sel) = &self.log_sel {
            if !entries.iter().any(|e| sel.same_row(e)) { self.log_sel = None; self.log_sel_dragging = false; self.log_sel_word = false; }
        }
        self.last_log_sel_rects.clear();
        self.last_log_menu = None;
        // First pass: lay out every visible message (one galley per row), reused for hit testing, the
        // selection bands and painting.
        let mut row_paints: Vec<(usize, f32, f32, std::sync::Arc<egui::Galley>, Option<(usize, usize)>)> = Vec::new();
        for vis in first..entries.len() {
            let row_top = body.top() + row_offsets[vis] - self.scroll_log;
            let rh = heights[vis];
            if row_top >= body.bottom() + 2.0 { break; }
            if row_top + rh < body.top() - 2.0 { continue; }
            let entry = entries[vis];
            let sel_range = self.log_sel.as_ref().filter(|s| s.same_row(entry)).and_then(|s| { let (a, b) = s.range(); if a < b { Some((a, b)) } else { None } });
            let job = log_message_layout(&displays[vis], &query, msg_font.clone(), msg_max_w, sel_range);
            let galley = painters.layout_job(job);
            row_paints.push((vis, row_top, rh, galley, sel_range));
        }
        // QLabel geometry of a row's message: x = 115 (after margins, stamp 49, spacing 8, badge 42, spacing 8),
        // top = row_top + 3 with a 2 px top inset, spanning the whole message column (msg_max_w).
        let msg_label_rect = |row_top: f32, galley: &egui::Galley| -> Rect {
            Rect::from_min_max(pos2(msg_x, row_top + 3.0), pos2(msg_x + msg_max_w.max(galley.size().x), row_top + 5.0 + galley.size().y))
        };
        let pointer_pos = ui.ctx().pointer_latest_pos();
        let primary_pressed = ui.ctx().input(|i| i.pointer.primary_pressed());
        let primary_down = ui.ctx().input(|i| i.pointer.primary_down());
        // egui reports a click on release (PointerEvent::Released with the click count): a double-click is true
        // on the release frame of the second click, never on a press frame.
        let double_clicked = ui.ctx().input(|i| i.pointer.button_double_clicked(egui::PointerButton::Primary));
        // the scrollbar strip is not part of the labels (Qt rows are laid out left of the scrollbar); a hit on a
        // message label gives (row index in row_paints, character offset of the galley cursor)
        let msg_hit = |pos: Pos2| -> Option<(usize, usize)> {
            let in_rows = body.contains(pos) && !(overflowing && pos.x >= rect.right() - 24.0);
            if !in_rows { return None; }
            row_paints.iter().position(|(_, row_top, _, galley, _)| msg_label_rect(*row_top, galley).contains(pos))
                .and_then(|k| { let (_, row_top, _, galley, _) = &row_paints[k]; Some((k, galley.cursor_from_pos(vec2(pos.x - msg_x, pos.y - (*row_top + 5.0))).index.0)) })
        };
        // ---- log message context menu (QLabel DefaultContextMenu → QTextControl standard menu for a read-only
        // selectable label: Copy (enabled only when this label has a non-empty selection), separator, Select All).
        // Qt pops it at a secondary click on the label (Windows: on release) without touching the selection; a
        // secondary click anywhere else only closes an open menu. While the menu is open it grabs the pointer:
        // Esc / a click outside closes it, a click on an item activates it, and the click never reaches the rows.
        let secondary_clicked = ui.ctx().input(|i| i.pointer.button_clicked(egui::PointerButton::Secondary));
        if secondary_clicked && !search_click_blocked {
            match pointer_pos.and_then(&msg_hit) {
                Some((k, _)) => {
                    let e = entries[row_paints[k].0];
                    self.log_ctx_menu = Some(LogCtxMenu { time: e.time.clone(), level: e.level.clone(), text: e.text.clone(), pos: pointer_pos.unwrap_or(pos2(0.0, 0.0)), active: None });
                }
                None => { self.log_ctx_menu = None; }
            }
        }
        let mut menu_consumed_press = false;
        if let Some(menu) = self.log_ctx_menu.clone() {
            let mr = log_ctx_menu_rect(menu.pos, ui.max_rect());
            let copy_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 6.0), vec2(148.0, 28.0));
            let all_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 43.0), vec2(148.0, 28.0));
            let can_copy = self.log_sel.as_ref().map(|s| s.time == menu.time && s.level == menu.level && s.text == menu.text && s.range().0 < s.range().1).unwrap_or(false);
            let enabled: Vec<usize> = if can_copy { vec![LOG_MENU_COPY, LOG_MENU_SELECT_ALL] } else { vec![LOG_MENU_SELECT_ALL] };
            let mut active = menu.active;
            let mut close = false;
            let (up, down, enter, esc) = ui.ctx().input(|i| (i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown), i.key_pressed(egui::Key::Enter), i.key_pressed(egui::Key::Escape)));
            if down || up {
                // QMenu keyboard navigation: moves only through enabled items (Copy is skipped while disabled)
                let cur = active.and_then(|a| enabled.iter().position(|x| *x == a));
                active = Some(match (cur, up) {
                    (None, false) => enabled[0],
                    (None, true) => enabled[enabled.len() - 1],
                    (Some(i), false) => enabled[(i + 1) % enabled.len()],
                    (Some(i), true) => enabled[(i + enabled.len() - 1) % enabled.len()],
                });
            }
            // hover inside the popup: when the pointer actually moves, the item under it is the highlighted one —
            // enabled items light up, a disabled item, the separator or the padding clears the highlight (QMenu
            // never selects a disabled action). A resting pointer must not wipe the keyboard-set highlight (after
            // opening, the pointer sits on the menu's padding at the click point), and a pointer outside the popup
            // leaves it alone too.
            let pointer_moved = ui.ctx().input(|i| i.events.iter().any(|e| matches!(e, egui::Event::PointerMoved(_))));
            if pointer_moved {
                if let Some(p) = pointer_pos {
                    if copy_r.contains(p) { active = if can_copy { Some(LOG_MENU_COPY) } else { None }; }
                    else if all_r.contains(p) { active = Some(LOG_MENU_SELECT_ALL); }
                    else if mr.contains(p) { active = None; }
                }
            }
            let mut activate: Option<usize> = None;
            if primary_pressed {
                menu_consumed_press = true;
                match pointer_pos {
                    Some(p) if copy_r.contains(p) => { if can_copy { activate = Some(LOG_MENU_COPY); } } // disabled Copy: nothing happens, the menu stays
                    Some(p) if all_r.contains(p) => { activate = Some(LOG_MENU_SELECT_ALL); }
                    Some(p) if mr.contains(p) => {} // separator / padding: stays open
                    _ => { close = true; } // click outside the popup closes it
                }
            }
            if enter { if let Some(a) = active { if enabled.contains(&a) { activate = Some(a); } } }
            if esc { close = true; }
            if let Some(a) = activate {
                match a {
                    LOG_MENU_COPY => {
                        // QTextControl copy: the selected text of this label to the clipboard (silent, selection kept)
                        if let Some(text) = self.log_selected_text() { self.log_sel_copied = Some(text.clone()); ui.ctx().copy_text(text); self.clipboard_has_text = true; }
                    }
                    _ => {
                        // Select All: whole display text of this label selected (anchor 0 → focus = character count)
                        let n = log_display_message(&menu.text).chars().count();
                        self.log_sel = Some(LogSelection { time: menu.time.clone(), level: menu.level.clone(), text: menu.text.clone(), anchor: 0, focus: n });
                        self.log_sel_word = false;
                        self.log_sel_dragging = false;
                        ui.memory_mut(|m| m.request_focus(rows_id));
                    }
                }
                close = true;
            }
            if close { self.log_ctx_menu = None; self.log_sel_dragging = false; }
            else if let Some(m) = self.log_ctx_menu.as_mut() { m.active = active; }
        }
        if primary_pressed && !menu_consumed_press && !search_click_blocked {
            if let Some(pos) = pointer_pos {
                let hit = msg_hit(pos);
                match hit {
                    Some((k, ci)) => {
                        let vis = row_paints[k].0;
                        let entry = entries[vis];
                        let n_chars = displays[vis].chars().count();
                        let ci = ci.min(n_chars);
                        // Qt QWidgetTextControl triple-click (probed on a QLabel TextSelectableByMouse with a wrapped
                        // message): the third press within the double-click interval selects the whole message block
                        // immediately, a drag while holding does not change it, and a fourth rapid click starts over
                        // as a single click (caret, selection cleared). Press-time counting like Qt's tripleClickTimer:
                        // the limits are egui's click-counter defaults (InputOptions max_double_click_delay 0.3 s,
                        // max_click_dist 6 px); after a triple the next click resets the count to 1.
                        let now = ui.ctx().input(|i| i.time);
                        let within = self.log_click_pos.map(|p| (now - self.log_click_time) < 0.3 && p.distance_sq(pos) < 36.0).unwrap_or(false);
                        let count = if within && self.log_click_count < 3 { self.log_click_count + 1 } else { 1 };
                        self.log_click_time = now;
                        self.log_click_pos = Some(pos);
                        self.log_click_count = count;
                        if count == 3 {
                            // triple-click: select the whole message (the single text block of the QLabel), no drag after
                            self.log_sel = Some(LogSelection { time: entry.time.clone(), level: entry.level.clone(), text: entry.text.clone(), anchor: 0, focus: n_chars });
                            self.log_sel_dragging = false;
                            self.log_sel_word = false;
                            ui.memory_mut(|m| m.request_focus(rows_id));
                        } else {
                            // Qt word mode: pressing inside the word selected by a double-click and dragging extends
                            // that selection word by word (the anchor stays at the word's start)
                            let word_drag = self.log_sel_word && self.log_sel.as_ref().map(|s| s.same_row(entry) && { let (a, b) = s.range(); a < b && ci >= a && ci < b }).unwrap_or(false);
                            if word_drag {
                                self.log_sel_dragging = true;
                            } else {
                                self.log_sel = Some(LogSelection { time: entry.time.clone(), level: entry.level.clone(), text: entry.text.clone(), anchor: ci, focus: ci });
                                self.log_sel_dragging = true;
                                self.log_sel_word = false;
                                // QLabel TextSelectableByMouse has ClickFocus: the rows take keyboard focus so Ctrl+C reaches the selection
                                ui.memory_mut(|m| m.request_focus(rows_id));
                            }
                        }
                    }
                    None => { self.log_sel = None; self.log_sel_dragging = false; self.log_sel_word = false; self.log_click_count = 0; self.log_click_pos = None; }
                }
            }
        } else if primary_down && !search_click_blocked {
            if self.log_sel_dragging {
                if let (Some(pos), Some(sel)) = (pointer_pos, self.log_sel.as_ref()) {
                    if let Some((vis, row_top, _, galley, _)) = row_paints.iter().find(|(vis, ..)| sel.same_row(entries[*vis])) {
                        let n_chars = displays[*vis].chars().count();
                        let idx = galley.cursor_from_pos(vec2(pos.x - msg_x, pos.y - (*row_top + 5.0))).index.0.min(n_chars);
                        let anchor = sel.anchor;
                        let word_mode = self.log_sel_word;
                        // Qt: word-mode drag extends by whole words, character drag by one character
                        let focus = if word_mode { let (ws, we) = log_word_range(&displays[*vis], idx); if idx >= anchor { we } else { ws } } else { idx };
                        if let Some(s) = self.log_sel.as_mut() { s.focus = focus; }
                    }
                }
            }
        } else {
            self.log_sel_dragging = false;
            if double_clicked && !search_click_blocked {
                // second release within the double-click delay: select the word under the pointer (word mode stays
                // on the selection until a new single click creates a caret)
                if let Some(pos) = pointer_pos {
                    let in_rows = body.contains(pos) && !(overflowing && pos.x >= rect.right() - 24.0);
                    let hit = if in_rows {
                        row_paints.iter().position(|(_, row_top, _, galley, _)| msg_label_rect(*row_top, galley).contains(pos))
                            .and_then(|k| { let (vis, row_top, _, galley, _) = &row_paints[k]; Some((*vis, galley.cursor_from_pos(vec2(pos.x - msg_x, pos.y - (*row_top + 5.0))).index.0)) })
                    } else { None };
                    if let Some((vis, ci)) = hit {
                        let entry = entries[vis];
                        let ci = ci.min(displays[vis].chars().count());
                        let (ws, we) = log_word_range(&displays[vis], ci);
                        self.log_sel = Some(LogSelection { time: entry.time.clone(), level: entry.level.clone(), text: entry.text.clone(), anchor: ws, focus: we });
                        self.log_sel_word = true;
                        ui.memory_mut(|m| m.request_focus(rows_id));
                    }
                }
            }
        }
        // Ctrl+C copies the selected message text (QLabel handles Ctrl+C while clicked/focused); silent, like Qt — the selection stays.
        // (the Key event carries its own modifiers; InputState::modifiers mirrors RawInput.modifiers which test harnesses may not set)
        let ctrl_c = ui.ctx().input(|i| i.events.iter().any(|e| matches!(e, egui::Event::Key { key: egui::Key::C, pressed: true, modifiers, .. } if modifiers.command || modifiers.ctrl)));
        if ctrl_c && !search_click_blocked && ui.ctx().memory(|m| m.focused().is_none() || m.focused() == Some(rows_id)) {
            if let Some(text) = self.log_selected_text() { self.log_sel_copied = Some(text.clone()); ui.ctx().copy_text(text); self.clipboard_has_text = true; }
        }
        for (vis, row_top, rh, galley, sel_range) in row_paints {
            let entry = entries[vis];
            if hover_row == Some(vis) {
                let row_rect = Rect::from_min_size(pos2(body.left(), row_top), vec2(body.width() - if overflowing { 18.0 } else { 0.0 }, rh));
                // QFrame#logRow { background:transparent; border:none; border-radius:0 } / :hover { #F8FAFC }
                painters.rect_filled(row_rect, CornerRadius::ZERO, Color32::from_rgb(0xF8, 0xFA, 0xFC));
            }
            self.last_log_row_rects.push((vis, Rect::from_min_size(pos2(body.left(), row_top), vec2(body.width(), rh)), line_counts[vis]));
            // log_panel._build_row/_fill_row + theme.qss: QHBoxLayout margins (8, 3, 8, 3), spacing 8,
            // children aligned to the top of the contents box (row_top + 3):
            //   stamp: QLabel#logTime color #667085, 10.8 px monospace, vertical centre of the 21 px band
            //   badge: inline style background/color from LEVEL_STYLE, border-radius 10px, font-size 11px,
            //          font-weight 600 (semibold), fixed 42×21 at x = 8 + 49 + 8 = 65, y = row_top + 3
            //   message: QLabel#logMessage color #344054, 12.6 px regular, word-wrapped at width − 16 − 49 −
            //          8 − 42 − 8, top at row_top + 3 + inset(2) = row_top + 5, x = 115; search matches are
            //          highlighted (_highlighted: background #FFF1B8, color #7A4F01)
            let base_y = row_top + 13.5;
            widgets::text(&painters, pos2(body.left() + 8.0, base_y), Align2::LEFT_CENTER, &entry.time, theme::mono(10.8), Color32::from_rgb(0x66, 0x70, 0x85));
            // LEVEL_STYLE: INFO (#EFF4FF, #2563EB) · COND (#E8F7EF, #067647) · WARN (#FEF3E2, #B54708) ·
            // ERROR (#FEECEC, #C0322F) · DEBUG (#F2F4F7, #667085); LEVEL_NAMES: 信息 / 工况 / 告警 / 错误 / 调试;
            // _fill_row: LEVEL_NAMES.get(entry.level, entry.level) — an unknown level shows its own text in the
            // INFO colours (badge lookups fall back to LEVEL_STYLE["INFO"]).
            let info_bg = Color32::from_rgb(0xEF, 0xF4, 0xFF);
            let info_fg = Color32::from_rgb(0x25, 0x63, 0xEB);
            let (badge_text, bg, fg): (&str, Color32, Color32) = match entry.level.as_str() {
                "CONDITION" | "COND" | "工况" => ("工况", Color32::from_rgb(0xE8, 0xF7, 0xEF), Color32::from_rgb(0x06, 0x76, 0x47)),
                "WARN" | "WARNING" | "告警" => ("告警", Color32::from_rgb(0xFE, 0xF3, 0xE2), Color32::from_rgb(0xB5, 0x47, 0x08)),
                "ERROR" | "错误" => ("错误", Color32::from_rgb(0xFE, 0xEC, 0xEC), Color32::from_rgb(0xC0, 0x32, 0x2F)),
                "DEBUG" | "调试" => ("调试", Color32::from_rgb(0xF2, 0xF4, 0xF7), Color32::from_rgb(0x66, 0x70, 0x85)),
                "INFO" | "信息" => ("信息", info_bg, info_fg),
                other => (other, info_bg, info_fg),
            };
            let br = Rect::from_min_size(pos2(body.left() + 65.0, row_top + 3.0), vec2(42.0, 21.0));
            painters.rect_filled(br, CornerRadius::same(10), bg);
            widgets::text(&painters, br.center(), Align2::CENTER_CENTER, badge_text, theme::semibold(11.0), fg);
            let origin = pos2(msg_x, row_top + 5.0);
            if let Some((a, b)) = sel_range {
                // QLabel selection: palette Highlight #308CC6 behind the text; the galley (see log_message_layout)
                // already draws the selected characters in palette HighlightedText #FFFFFF without background.
                for band in log_selection_bands(&galley, a, b) {
                    let r = Rect::from_min_max(pos2(origin.x + band.min.x, origin.y + band.min.y), pos2(origin.x + band.max.x, origin.y + band.max.y));
                    painters.rect_filled(r, CornerRadius::ZERO, Color32::from_rgb(0x30, 0x8C, 0xC6));
                    self.last_log_sel_rects.push(r);
                }
            }
            painters.galley(origin, galley, Color32::from_rgb(0x34, 0x40, 0x54));
        }

        // scrollbar thumb (draggable: grab the thumb, or click the track to jump there)
        let total_h = total_h_now;

        if total_h > body.height() {
            let max_scroll = (total_h - body.height()).max(1.0);
            let thumb_h = (body.height() * body.height() / total_h).max(24.0);
            let frac = (self.scroll_log / max_scroll).clamp(0.0, 1.0);
            let ty = body.top() + (body.height() - thumb_h) * frac;
            let thumb = Rect::from_min_size(pos2(rect.right() - 14.0, ty), vec2(5.0, thumb_h));
            let hit = Rect::from_min_max(pos2(rect.right() - 24.0, body.top()), pos2(rect.right() - 4.0, body.bottom()));
            let resp = ui.interact(hit, ui.id().with("log_scrollbar"), Sense::click_and_drag());
            self.last_log_scroll_geom = Some((body, thumb_h, max_scroll, ty));
            if resp.hovered() || resp.dragged() { ui.ctx().set_cursor_icon(CursorIcon::ResizeVertical); }
            if resp.drag_started() {
                if let Some(pos) = resp.interact_pointer_pos() {
                    if pos.y >= thumb.top() && pos.y <= thumb.bottom() { self.log_drag_offset = Some(pos.y - thumb.top()); }
                    else { self.log_drag_offset = Some(thumb_h / 2.0); }
                }
            }
            if resp.dragged() {
                if let Some(pos) = resp.interact_pointer_pos() {
                    let grab = self.log_drag_offset.unwrap_or(thumb_h / 2.0).clamp(0.0, thumb_h);
                    self.scroll_log = scroll_from_thumb_drag(pos.y, body.top(), body.height(), thumb_h, grab, max_scroll);
                    self.log_follow = self.scroll_log >= max_scroll - 4.0;
                }
            }
            if resp.drag_stopped() { self.log_drag_offset = None; }
            let active = resp.hovered() || resp.dragged();
            let active_frac = (self.scroll_log / max_scroll).clamp(0.0, 1.0);
            let active_ty = body.top() + (body.height() - thumb_h) * active_frac;
            // drawn with the card painter: `painters` is clipped to the row body (which ends 10px before the card edge)
            p.rect_filled(Rect::from_min_size(pos2(rect.right() - 14.0, active_ty), vec2(5.0, thumb_h)), CornerRadius::same(2), if active { Color32::from_rgb(0x98, 0xA2, 0xB3) } else { Color32::from_rgb(0xC7, 0xD1, 0xDD) });
        } else {
            self.log_drag_offset = None;
            self.last_log_scroll_geom = None;
        }

        // ---- log message context menu (drawn on the window painter, above the rows and the scrollbar) ----
        if let Some(menu) = self.log_ctx_menu.clone() {
            let mr = log_ctx_menu_rect(menu.pos, ui.max_rect());
            let copy_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 6.0), vec2(148.0, 28.0));
            let all_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 43.0), vec2(148.0, 28.0));
            let can_copy = self.log_sel.as_ref().map(|s| s.time == menu.time && s.level == menu.level && s.text == menu.text && s.range().0 < s.range().1).unwrap_or(false);
            let wp = ui.painter();
            // QMenu { background:#FFFFFF; color:#1D2939; border:1px solid #D0D5DD; border-radius:8px; padding:5px; }
            wp.rect_filled(mr, CornerRadius::same(8), SURFACE);
            wp.rect_stroke(mr, CornerRadius::same(8), Stroke::new(1.0, Color32::from_rgb(0xD0, 0xD5, 0xDD)), egui::StrokeKind::Inside);
            // QMenu::separator { height:1px; background:#EAECF0; margin:4px 8px; } → the 9 px block between the items
            wp.rect_filled(Rect::from_min_size(pos2(mr.left() + 14.0, mr.top() + 38.0), vec2(132.0, 1.0)), CornerRadius::ZERO, Color32::from_rgb(0xEA, 0xEC, 0xF0));
            // QMenu::item { padding:6px 28px 6px 12px; border-radius:5px; } / QMenu::item:selected { background:#EFF4FF;
            // color:#1D4ED8; } — text at the item's left + 12 vertically centred, the shortcut right-aligned at
            // item.right() − 28; disabled actions use Fusion's 50 % blend of #1D2939 with white (#8E949C).
            let items: [(usize, Rect, &str, usize, &str, bool); 2] = [
                (LOG_MENU_COPY, copy_r, "Copy", 0, "Ctrl+C", can_copy),
                (LOG_MENU_SELECT_ALL, all_r, "Select All", 7, "Ctrl+A", true), // "Select &All": the A at index 7
            ];
            for (id, r, label, mnemonic, shortcut, enabled) in items {
                let selected = menu.active == Some(id) && enabled;
                if selected { wp.rect_filled(r, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
                let ink = if !enabled { Color32::from_rgb(0x8E, 0x94, 0x9C) } else if selected { Color32::from_rgb(0x1D, 0x4E, 0xD8) } else { Color32::from_rgb(0x1D, 0x29, 0x39) };
                log_menu_item_text(wp, r.left() + 12.0, r.center().y, label, mnemonic, ink);
                widgets::text(wp, pos2(r.right() - 28.0, r.center().y), Align2::RIGHT_CENTER, shortcut, theme::regular(13.3), ink);
            }
            self.last_log_menu = Some((mr, vec![(LOG_MENU_COPY, copy_r), (LOG_MENU_SELECT_ALL, all_r)]));
        }
        // the swallowed primary press is over once the button is released
        // the swallowed press is over once the primary button is up AND its release frame has been painted (the
        // device panel is painted after this function and still needs the flag during that release frame)
        let (primary_down_now, primary_released_now) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
        if self.log_edit_ctx.swallow_click && !primary_down_now && !primary_released_now { self.log_edit_ctx.swallow_click = false; }
        if self.dev_edit_ctx.swallow_click && !primary_down_now && !primary_released_now { self.dev_edit_ctx.swallow_click = false; }
    }

    // ================================================================ device panel
    /// card_board order rule (main_window._rebuild_cards): ids listed in cfg.ui_card_order first (only those
    /// that exist), then every remaining device in its configured order. While a drag is running the live
    /// board order (CardDrag.order) is shown instead; cfg is only updated when the drag ends changed.
    pub(crate) fn card_display_order(&self) -> Vec<String> {
        let ids: Vec<String> = self.state.snapshots.iter().map(|s| s.device_id.clone()).collect();
        let source: Vec<String> = match &self.card_drag {
            Some(d) => d.order.clone(),
            None => self.state.cfg.ui_card_order.clone(),
        };
        let mut order: Vec<String> = Vec::new();
        for id in &source {
            if ids.iter().any(|x| x == id) && !order.contains(id) { order.push(id.clone()); }
        }
        for id in ids { if !order.contains(&id) { order.push(id); } }
        order
    }

    /// card_board._target_index: where the dragged card would land if dropped with the pointer at `pos`.
    /// List: slot height = tallest remaining card + gap, index = floor((y + 4) / slot_h) clamped to the
    /// remaining cards. Grid: two columns, column = floor(x / (widest remaining card + gap)) clamped to
    /// cols − 1, row = floor((y + 4) / slot_h), index = row·cols + col clamped to the remaining cards.
    /// x/y are board-local (the board scrolls with its content, so the scroll offset is added to y).
    pub(crate) fn card_target_index(&self, order: &[String], device_id: &str, pos: Pos2, g: &CardDragGeom) -> usize {
        let rest: Vec<&String> = order.iter().filter(|d| d.as_str() != device_id).collect();
        if rest.is_empty() { return 0; }
        let max_h = rest.iter().map(|d| g.heights.iter().find(|(id, _)| id == *d).map(|(_, h)| *h).unwrap_or(g.default_h)).fold(0.0_f32, f32::max);
        let slot_h = max_h + g.gap;
        let x = pos.x - g.board.left();
        let y = pos.y - g.board.top() + g.scroll;
        if !g.grid {
            let index = ((y + 4.0) / slot_h).floor().max(0.0) as usize;
            return index.min(rest.len());
        }
        let max_w = rest.iter().map(|d| g.widths.iter().find(|(id, _)| id == *d).map(|(_, w)| *w).unwrap_or(g.default_w)).fold(0.0_f32, f32::max);
        let slot_w = max_w + g.gap;
        let cols = 2usize;
        let col = ((x / slot_w).floor().clamp(0.0, (cols - 1) as f32)) as usize;
        let row = ((y + 4.0) / slot_h).floor().max(0.0) as usize;
        (row * cols + col).min(rest.len())
    }

    /// card_board.eventFilter MouseButtonPress on a DragHandle: a pending drag for that card. The real
    /// card_board starts on the first move past 4 px manhattan; here egui's DragHandle threshold fires
    /// drag_started and that begins the in-place drag (_begin_inplace_drag).
    pub(crate) fn begin_card_drag(&mut self, device_id: &str, pos: Option<Pos2>) {
        let Some(pos) = pos else { return; };
        let order = self.card_display_order();
        if !order.iter().any(|id| id == device_id) { return; }
        self.card_drag = Some(CardDrag { device_id: device_id.to_string(), original: order.clone(), order, candidate: None, candidate_since: None, last_y: pos.y, follow: 0.0 });
    }

    /// Progress of the reorder glide (card_board._animate_cards: 145 ms, OutCubic): Some(eased 0..1) while it
    /// is still running, None when there is no animation or it has finished. card_anim_override_ms freezes
    /// the clock for tests (145 or more = finished).
    pub(crate) fn card_anim_progress(&self) -> Option<f32> {
        let a = self.card_anim.as_ref()?;
        let ms = self.card_anim_override_ms.unwrap_or_else(|| a.start.elapsed().as_millis() as u64);
        if ms >= 145 { return None; }
        Some(crate::ui::card_ring::out_cubic(ms as f32 / 145.0))
    }

    /// Where the cards are right now — the old_geometry snapshot _animate_cards reads before re-laying out:
    /// mid-glide cards are at their interpolated rects, the dragged card includes its follow offset.
    fn card_visual_rects_now(&self) -> Vec<(String, Rect)> {
        let ease = self.card_anim_progress().unwrap_or(1.0);
        let follow = self.card_drag.as_ref().map(|d| (d.device_id.clone(), d.follow));
        self.last_card_rects.iter().map(|(id, layout)| {
            let mut r = *layout;
            if ease < 1.0 {
                if let Some(a) = &self.card_anim {
                    if let Some((_, f)) = a.from.iter().find(|(d, _)| d == id) { r = lerp_rect(*f, *layout, ease); }
                }
            }
            if let Some((fid, f)) = &follow { if fid == id && *f != 0.0 { r = r.translate(vec2(0.0, *f)); } }
            (id.clone(), r)
        }).collect()
    }

    /// Start (or restart) the 145 ms glide from where the cards are at this instant to their layout slots.
    fn start_card_anim(&mut self) {
        let from = self.card_visual_rects_now();
        self.card_anim = Some(CardAnim { start: std::time::Instant::now(), from });
    }

    /// card_board._drag_move: the dragged card follows the pointer vertically while no reorder animation is
    /// running; the slot under the pointer becomes a candidate and is committed only after it is held for
    /// 90 ms (hysteresis — a boundary wobble must not flip two cards back and forth). A committed reorder
    /// starts the 145 ms glide from the pre-commit geometry to the new slots (the follow offset is absorbed
    /// by the animation) and restarts the hysteresis. Near the top/bottom 28 px of the viewport the board
    /// auto-scrolls 18 px per move (card_board._autoscroll).
    pub(crate) fn update_card_drag(&mut self, ui: &Ui, pos: Option<Pos2>) {
        let Some(pos) = pos else { return; };
        let now = self.card_drag_clock_override.unwrap_or_else(std::time::Instant::now);
        let geom = self.card_drag_geom.clone();
        let Some((target, current)) = self.card_drag.as_ref().map(|d| {
            (self.card_target_index(&d.order, &d.device_id, pos, &geom), d.order.iter().position(|x| x == &d.device_id).unwrap_or(0))
        }) else { return; };
        // "Follow the pointer while the slot is stable; the layout snaps the card back whenever a reorder
        // animation starts."
        let animating = self.card_anim_progress().is_some();
        let mut committed = false;
        {
            let Some(d) = self.card_drag.as_mut() else { return; };
            let dy = pos.y - d.last_y;
            if dy != 0.0 && !animating { d.follow += dy; }
            d.last_y = pos.y;
            if target == current {
                d.candidate = None; d.candidate_since = None;
            } else {
                match d.candidate {
                    Some(c) if c == target => {
                        let held = d.candidate_since.map(|s| now.saturating_duration_since(s).as_millis() >= 90).unwrap_or(false);
                        if held {
                            let mut rest = d.order.clone(); rest.remove(current);
                            let t = target.min(rest.len());
                            let mut new_order: Vec<String> = rest[..t].to_vec();
                            new_order.push(d.device_id.clone());
                            new_order.extend_from_slice(&rest[t..]);
                            if new_order != d.order {
                                d.order = new_order;
                                d.candidate = None; d.candidate_since = None;
                                committed = true;
                            }
                        } else { ui.ctx().request_repaint_after(std::time::Duration::from_millis(10)); }
                    }
                    _ => {
                        d.candidate = Some(target);
                        d.candidate_since = Some(now);
                        ui.ctx().request_repaint_after(std::time::Duration::from_millis(95));
                    }
                }
            }
        }
        if committed {
            // _apply_order(animate=True): the old geometry is still the pre-commit one (the dragged card
            // includes its follow offset); after the snapshot the follow offset is handed over to the glide.
            self.start_card_anim();
            if let Some(d) = self.card_drag.as_mut() { d.follow = 0.0; d.last_y = pos.y; }
        }
        // card_board._autoscroll: only when the board can scroll; local_y < 28 scrolls up, beyond
        // viewport height − 28 scrolls down, 18 px per move. The dragged card keeps following the pointer,
        // so its follow offset grows with the scroll (the layout slot moves up by the same amount).
        let max_scroll = (geom.total_h - geom.board.height()).max(0.0);
        if max_scroll > 0.0 {
            let mut delta = 0.0_f32;
            if pos.y < geom.board.top() + 28.0 { delta = -18.0; }
            else if pos.y > geom.board.bottom() - 28.0 { delta = 18.0; }
            if delta != 0.0 {
                let new_scroll = (geom.scroll + delta).clamp(0.0, max_scroll);
                let actual = new_scroll - geom.scroll;
                if actual.abs() > 0.01 {
                    self.scroll_cards = new_scroll;
                    if !animating && !committed {
                        if let Some(d) = self.card_drag.as_mut() { d.follow += actual; }
                    }
                    ui.ctx().request_repaint_after(std::time::Duration::from_millis(16));
                }
            }
        }
    }

    /// card_board._finish_inplace_drag + main_window._on_card_order_changed: the drag ends; a changed order
    /// is written to cfg.ui_card_order and persisted outside demo mode (_persist_config skips saving in
    /// demo). _stop_animation + _apply_order(animate=changed): changed → glide from the current geometry to
    /// the final slots; unchanged → snap back to the slots with no animation.
    pub(crate) fn finish_card_drag(&mut self) {
        let Some((changed, order)) = self.card_drag.as_ref().map(|d| (d.order != d.original, d.order.clone())) else { return; };
        if changed {
            let from = self.card_visual_rects_now();
            self.card_drag = None;
            self.state.cfg.ui_card_order = order;
            if !self.state.demo {
                if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) {
                    self.state.push_log("WARN", format!("保存配置失败：{e}"));
                }
            }
            self.card_anim = Some(CardAnim { start: std::time::Instant::now(), from });
        } else {
            self.card_drag = None;
            self.card_anim = None;
        }
    }

    /// device_card.DragHandle (drag_handle.py): an 18×18 borderless six-dot grip, right-most in the card
    /// header actions row (list right margin 11 → box right = card right − 11; grid margin 9; vertically
    /// centred on the header glyph line). Dots: 3 rows × 2 columns at (6 + col·5, 5 + row·4.5) px from the
    /// box origin, radius 1.15, colour #C6CDD8 at rest and #98A2B3 on hover; tooltip 拖动排序; open hand
    /// cursor (grabbing while dragging). Dragging reorders the board in place (card_board.eventFilter).
    fn card_drag_grip(ui: &mut Ui, cp: &egui::Painter, cr: Rect, glyph_y: f32, device_id: &str, is_grid: bool) -> CardGripEvent {
        // R291 (#6 user review): Python actions row = three 20×20 boxes, spacing 2, flush right; DragHandle is
        // scaled by action_btn/18 (set_scale) so the grip is 20×20 with dot geometry scaled by the same factor.
        let box_w = 20.0_f32;
        let right_margin = if is_grid { 9.0 } else { 11.0 };
        let hr = Rect::from_min_size(pos2(cr.right() - right_margin - box_w, glyph_y - box_w / 2.0), vec2(box_w, box_w));
        let resp = ui.interact(hr, ui.id().with(("card_drag", device_id)), Sense::click_and_drag());
        let hovered = resp.hovered();
        let dragged = resp.dragged();
        if dragged { ui.ctx().set_cursor_icon(CursorIcon::Grabbing); }
        else if hovered { ui.ctx().set_cursor_icon(CursorIcon::Grab); }
        let color = if hovered || dragged { Color32::from_rgb(0x98, 0xA2, 0xB3) } else { Color32::from_rgb(0xC6, 0xCD, 0xD8) };
        let sc = box_w / 18.0;
        for row in 0..3 {
            for col in 0..2 {
                let c = pos2(hr.left() + (6.0 + col as f32 * 5.0) * sc, hr.top() + (5.0 + row as f32 * 4.5) * sc);
                cp.circle_filled(c, 1.15 * sc, color);
            }
        }
        let resp = resp.on_hover_text("拖动排序");
        CardGripEvent { rect: hr, drag_started: resp.drag_started(), dragged: resp.dragged(), drag_stopped: resp.drag_stopped() }
    }

    /// CleanCombo dropdown items for the three device filter fields (main_window._build_device_column):
    /// combo 0 (deviceFilter): [("全部设备", ""), ("{gas or label} · {unit_id}", device_id) …] in card board order
    /// (the combo's currentData is the device id; rebuild keeps the selection by data);
    /// combo 1 (status_filter): 全部状态 / 在线 / 需关注 / 离线;
    /// combo 2 (role_filter): 按设备类型 / 燃料 / 稀释气 / 伴流气体 / 未分类.
    fn filter_combo_items(&self, combo: usize) -> Vec<(String, String)> {
        match combo {
            0 => {
                let mut items = vec![("全部设备".to_string(), String::new())];
                for id in self.card_display_order() {
                    let snap = self.state.snapshots.iter().find(|s| s.device_id == id);
                    let dev = self.state.cfg.devices.iter().find(|d| d.id == id);
                    let gas = dev.map(|d| d.gas.clone()).filter(|g| !g.is_empty()).or_else(|| snap.map(|s| s.gas.clone()).filter(|g| !g.is_empty())).unwrap_or_default();
                    let label = dev.map(|d| d.label.clone()).unwrap_or_default();
                    let head = if gas.is_empty() { label } else { gas };
                    let unit = dev.map(|d| d.unit_id.clone()).filter(|u| !u.is_empty()).or_else(|| snap.map(|s| s.unit_id.clone())).unwrap_or_default();
                    items.push((format!("{head} · {unit}"), id));
                }
                items
            }
            1 => ["全部状态", "在线", "需关注", "离线"].iter().map(|s| (s.to_string(), s.to_string())).collect(),
            _ => ["按设备类型", "燃料", "稀释气", "伴流气体", "未分类"].iter().map(|s| (s.to_string(), s.to_string())).collect(),
        }
    }

    /// Text shown inside the closed field of combo `combo` (currentText).
    fn filter_combo_text(&self, combo: usize) -> String {
        match combo {
            0 => self.filter_combo_items(0).into_iter().find(|(_, v)| *v == self.state.filter_device).map(|(t, _)| t).unwrap_or_else(|| "全部设备".to_string()),
            1 => self.state.filter_status.clone(),
            _ => self.state.filter_kind.clone(),
        }
    }

    /// Index of the current value inside combo `combo`'s items (for the popup's selected pill).
    fn filter_combo_selected(&self, combo: usize, items: &[(String, String)]) -> Option<usize> {
        let cur = match combo { 0 => &self.state.filter_device, 1 => &self.state.filter_status, _ => &self.state.filter_kind };
        items.iter().position(|(_, v)| v == cur)
    }

    /// Pick item `value` of combo `combo` (_apply_device_filters reads currentData/currentText).
    fn apply_filter_choice(&mut self, combo: usize, value: &str) {
        match combo { 0 => self.state.filter_device = value.to_string(), 1 => self.state.filter_status = value.to_string(), _ => self.state.filter_kind = value.to_string() }
    }

    fn paint_devices(&mut self, ui: &mut Ui, rect: Rect, actions: &mut Vec<Action>) {
        let grid = self.state.view_mode == ViewMode::Grid;
        // QMenu grabs the mouse while an edit context menu (log or device search) is open: every pointer
        // handler of the device panel ignores presses/clicks/hover until the popup has closed and its click is done.
        let panel_blocked = self.log_edit_ctx.menu.is_some() || self.log_edit_ctx.swallow_click || self.dev_edit_ctx.menu.is_some() || self.dev_edit_ctx.swallow_click || self.dialog_state.help_edit_ctx.menu.is_some() || self.dialog_state.help_edit_ctx.swallow_click || self.cell_edit_ctx.menu.is_some() || self.cell_edit_ctx.swallow_click || self.setpoint_edit_ctx.menu.is_some() || self.setpoint_edit_ctx.swallow_click || self.dialog_state.device_edit_blocked();
        // set_manual_enabled(False) ends an open setpoint edit (read-only toggled, disconnected, device offline)
        if let Some((id, _)) = self.manual_edit.clone() {
            let online = self.state.snapshots.iter().find(|s| s.device_id == id).map(|s| s.online).unwrap_or(false);
            if !self.manual_setpoint_enabled() || !online { self.end_manual_edit(); }
        }
        let editing_card: Option<String> = self.manual_edit.as_ref().map(|(id, _)| id.clone());
        // Configured (enabled) devices are listed as offline snapshots from the start (state.rs
        // offline_snapshot), exactly like Python's _enabled_devices() cards: they must show as 离线 /
        // 等待数据 and stay filterable before the first connection. (true-desktop finding on ustc-mw,
        // 2026-12-21: a production config with 2 enabled devices showed the "尚未扫描设备" placeholder.)
        // main_window._update_identity_ui 5567: show = bool(self._identity_known or self.connected). Until the wiring
        // identity is known (or a connection is established) the card board, filter bar and action bar stay hidden and
        // the dashed placeholder is shown; the view toggle in the header stays visible but disabled. (Rust previously
        // keyed this on snapshots.is_empty(), which showed the offline cards for an unconfirmed profile — Python shows
        // the placeholder there; confirmed profiles still list their offline cards before the first connect.)
        let show_panel = self.state.identity_known || self.state.connected;
        let p = ui.painter_at(rect);
        widgets::rounded(&p, rect, 14, SURFACE, Some(LINE));
        // right_panel layout margins (12,10,12,10) + 1 px border; header row 30 px tall from rect.top()+11
        let cy = rect.top() + 26.0;
        // R287 (#3): the panel logo is Python icons.py "mfc" (pressure dial with needle), not a refresh arrow.
        widgets::icon(&p, Rect::from_min_size(pos2(rect.left() + 16.0, cy - 9.0), vec2(18.0, 18.0)), Icon::MfcDial, ACCENT, 1.7);
        widgets::text(&p, pos2(rect.left() + 43.0, cy), Align2::LEFT_CENTER, "MFC 设备监控", theme::semibold(15.5), INK);
        // Python _update_connection_pill: f"{online}/{total} 在线" if self.connected and total else "未连接";
        // QLabel#sectionCount { color:#64748B; font-size:10.5px } (11 px regular), 7 px left of the view button
        let summary = self.state.device_summary_label();
        let s_color = MUTED; // #64748B
        // ViewToggleButton (main_window.ViewToggleButton + theme.qss QToolButton#viewFlip, later duplicate rules
        // win): fixed 34×30 at the right edge of the header content (rect.right() − 1 − 12), 17×17 icon in
        // #316CF4 (icons.py grid/list glyph), PointingHandCursor, tooltip 切换到列表 / 切换到网格; transparent
        // base, border none, radius 8, :hover background #F2F7FF, :pressed background #EAF1FF.
        let grid_btn = Rect::from_min_size(pos2(rect.right() - 13.0 - 34.0, rect.top() + 11.0), vec2(34.0, 30.0));
        self.last_grid_rect = Some(grid_btn);
        let grid_resp = ui.interact(grid_btn, ui.id().with("dev_grid"), Sense::click());
        let ghover = grid_resp.hovered() && show_panel;
        let gpressed = grid_resp.is_pointer_button_down_on() && show_panel;
        if ghover || gpressed { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if gpressed { widgets::rounded(&p, grid_btn, 8, Color32::from_rgb(0xEA, 0xF1, 0xFF), None); }
        else if ghover { widgets::rounded(&p, grid_btn, 8, Color32::from_rgb(0xF2, 0xF7, 0xFF), None); }
        widgets::icon(&p, Rect::from_center_size(grid_btn.center(), vec2(17.0, 17.0)), if grid { Icon::List } else { Icon::Grid }, ACCENT, 1.6);
        let grid_resp = grid_resp.on_hover_text(if grid { "切换到列表" } else { "切换到网格" });
        if grid_resp.clicked() && !panel_blocked && show_panel { actions.push(Action::ToggleGrid); }
        widgets::text(&p, pos2(grid_btn.left() - 7.0, cy), Align2::RIGHT_CENTER, &summary, theme::regular(11.0), s_color);

        if !show_panel {
            // the card board, filter bar and action bar are hidden (not painted): no geometry from earlier frames
            self.last_filter_fields.clear();
            self.last_card_rects.clear();
            self.last_gas_rects.clear();
            self.last_action_rects.clear();
            self.last_action_enabled.clear();
            let body = Rect::from_min_max(pos2(rect.left() + 16.0, rect.top() + 46.0), pos2(rect.right() - 16.0, rect.bottom() - 10.0));
            dashed_round_rect(&p, body, 10.0, Stroke::new(1.0, Color32::from_rgb(0xCF, 0xD8, 0xE3)));
            widgets::text(&p, body.center(), Align2::CENTER_CENTER, "尚未扫描设备", theme::regular(12.5), MUTED);
            return;
        }

        // filter row: main_window._build_device_column filter_bar (QFrame#filterBar transparent, QHBoxLayout
        // margins (7,5,7,5) spacing 6) with CleanCombo fields (deviceFilter) and the deviceSearch line edit.
        // _update_panel_controls: role_filter is visible only when the panel is ≥ 560 px wide and
        // device_search only when ≥ 430 px (right_panel width). At 1400 px the list panel is ≈ 602 px (all
        // three combos + search), the narrower grid panel ≈ 473 px (device + status + search).
        // Measured with PySide6 offscreen: fields y = rect.top()+53 and 32 px tall; combos 126 px wide
        // (min 88), search stretches to rect.right()−20 (min 72).
        // CleanCombo.paintEvent: rounded rect radius 7, fill #FFFFFF, border #D0D5DD (focused / popup open
        // #84ADFF), text #1D2939 11 px regular elided at width − 46 drawn from x + 10, chevron pen #667085
        // width 1.6: (cx−4, cy−2) → (cx, cy+2) → (cx+4, cy−2) with cx = width − 17.
        let fy = rect.top() + 53.0;
        let field_h = 32.0_f32;
        let show_role = rect.width() >= 560.0;
        let show_search = rect.width() >= 430.0;
        let inner_w = rect.width() - 40.0; // filter bar from rect.left()+20 to rect.right()−20
        let combo_gap = 6.0_f32;
        let mut combos: Vec<usize> = vec![0, 1];
        if show_role { combos.push(2); }
        let gap_count = (combos.len() as f32 - 1.0) + if show_search { 1.0 } else { 0.0 };
        let search_reserve = if show_search { 72.0 } else { 0.0 };
        let combo_w = ((inner_w - combo_gap * gap_count - search_reserve) / combos.len() as f32).floor().clamp(88.0, 126.0);
        let mut x = rect.left() + 20.0;
        let combo_ink = Color32::from_rgb(0x1D, 0x29, 0x39);
        let combo_border = Color32::from_rgb(0xD0, 0xD5, 0xDD);
        let combo_focus_border = Color32::from_rgb(0x84, 0xAD, 0xFF);
        let chevron_ink = Color32::from_rgb(0x66, 0x70, 0x85);
        // A press anywhere outside the open popup and its field closes the popup (CleanCombo.eventFilter);
        // the field rects / popup rect are those painted on the previous frame.
        if let (Some(oi), Some(pos)) = (self.filter_open, ui.ctx().pointer_latest_pos()) {
            if ui.ctx().input(|i| i.pointer.any_pressed()) {
                let in_field = self.last_filter_fields.iter().any(|(i, r)| *i == oi && r.contains(pos));
                let in_popup = self.last_filter_popup.as_ref().map(|(_, r, _)| r.contains(pos)).unwrap_or(false);
                if !in_field && !in_popup { self.filter_open = None; self.filter_hover = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; }
            }
        }
        self.last_filter_fields.clear();
        for &i in &combos {
            let text = self.filter_combo_text(i);
            let r = Rect::from_min_size(pos2(x, fy), vec2(combo_w, field_h));
            self.last_filter_fields.push((i, r));
            let resp = ui.interact(r, ui.id().with(("combo", i)), Sense::click());
            if resp.hovered() && !panel_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            let open = self.filter_open == Some(i);
            widgets::rounded(&p, r, 7, SURFACE, Some(if open { combo_focus_border } else { combo_border }));
            let f = theme::regular(11.0);
            let t = widgets::elide(ui, &text, &f, r.width() - 46.0);
            widgets::text(&p, pos2(r.left() + 10.0, r.center().y), Align2::LEFT_CENTER, &t, f.clone(), combo_ink);
            let cx = r.right() - 17.0;
            let cyy = r.center().y;
            p.add(egui::Shape::line(vec![pos2(cx - 4.0, cyy - 2.0), pos2(cx, cyy + 2.0), pos2(cx + 4.0, cyy - 2.0)], Stroke::new(1.6, chevron_ink)));
            if resp.clicked() && !panel_blocked {
                if open { self.filter_open = None; self.filter_hover = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; }
                else {
                    let items = self.filter_combo_items(i);
                    let sel = self.filter_combo_selected(i, &items);
                    self.filter_open = Some(i);
                    self.filter_hover = sel;
                    // showPopup: scrollToItem(current) — an item below the first 8 rows is brought in at the
                    // bottom of the 8-row window (Qt EnsureVisible)
                    self.filter_scroll = match sel { Some(s) if s >= 8 => (s + 1 - 8) as f32 * 28.0, _ => 0.0 };
                }
            }
            x += combo_w + combo_gap;
        }
        // QLineEdit#deviceSearch: background #FFFFFF, border 1px #E2E8F0, radius 8, padding 6px 9px, color
        // #344054, font-size 10.5px (11 px regular); :focus border 1px #316CF4; leading search action icon
        // 14 px #98A2B3; placeholder 搜索设备（名称、Unit、Bus、状态…）
        let mut sr_focused = false;
        self.last_dev_search_clear = None;
        if show_search {
            let sr = Rect::from_min_max(pos2(x, fy), pos2(rect.right() - 20.0, fy + field_h));
            widgets::rounded(&p, sr, 8, SURFACE, Some(LINE)); // LINE #E2E8F0
            widgets::icon(&p, Rect::from_min_size(pos2(sr.left() + 9.0, sr.center().y - 7.0), vec2(14.0, 14.0)), Icon::Search, SUBTLE, 1.4);
            // QLineEdit.setClearButtonEnabled(True): while the field has text a small × sits at its right end
            // and clears the text on click; the editable text area shrinks by the button's width.
            let has_text = !self.state.search.is_empty();
            let field_id = ui.id().with("dev_search_input");
            let mut query = self.state.search.clone();
            clipboard_mirror_scan(ui, &mut self.clipboard_has_text);
            if sr.width() > 36.0 {
                let edit_right = sr.right() - 9.0 - if has_text { 18.0 } else { 0.0 };
                let edit_rect = Rect::from_min_max(pos2(sr.left() + 36.0, sr.top() + 4.0), pos2(edit_right.max(sr.left() + 40.0), sr.bottom() - 4.0));
                // edit context menu of QLineEdit#deviceSearch (DefaultContextMenu -> QLineEdit's standard edit menu):
                // the same items and rules as the log search field, second user of EditCtxState
                let others = self.log_edit_ctx.menu.is_some() || self.log_ctx_menu.is_some();
                let fr = edit_ctx_before_text(ui, &mut self.dev_edit_ctx, field_id, edit_rect, &mut query, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others);
                if self.dev_edit_ctx.menu.is_some() { self.filter_open = None; self.filter_hover = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; }
                let hint = egui::RichText::new("搜索设备（名称、Unit、Bus、状态…）").font(theme::regular(11.0)).color(SUBTLE);
                let resp = ui.put(edit_rect, egui::TextEdit::singleline(&mut query).id(field_id).frame(egui::Frame::new().fill(Color32::TRANSPARENT)).hint_text(hint).font(theme::regular(11.0)).text_color(Color32::from_rgb(0x34, 0x40, 0x54)).vertical_align(egui::Align::Center).margin(egui::Margin::ZERO));
                sr_focused = resp.has_focus();
                if resp.changed() || self.state.search != query { self.state.search = query.clone(); }
                edit_ctx_after_text_input(ui, &mut self.dev_edit_ctx, field_id, sr, &query, fr.pending_cursor, fr.refocus);
            }
            if has_text && sr.width() > 54.0 {
                let cb = Rect::from_min_size(pos2(sr.right() - 9.0 - 18.0, sr.center().y - 9.0), vec2(18.0, 18.0));
                let cresp = ui.interact(cb, ui.id().with("dev_search_clear"), Sense::click());
                let chov = cresp.hovered() && !panel_blocked;
                if chov { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                let cink = if chov { Color32::from_rgb(0x47, 0x54, 0x67) } else { Color32::from_rgb(0x98, 0xA2, 0xB3) };
                widgets::icon(&p, Rect::from_center_size(cb.center(), vec2(10.0, 10.0)), Icon::X, cink, 1.5);
                self.last_dev_search_clear = Some(cb);
                if cresp.clicked() && !panel_blocked {
                    // QLineEdit's embedded clear button keeps the keyboard focus in the field
                    self.state.search.clear();
                    ui.memory_mut(|m| m.request_focus(field_id));
                }
            }
            if sr_focused { p.rect_stroke(sr, CornerRadius::same(8), Stroke::new(1.0, ACCENT), egui::StrokeKind::Inside); }
            // clicking the search field closes any open filter popup
            if sr_focused { self.filter_open = None; self.filter_hover = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; }
            edit_ctx_paint(ui, &mut self.dev_edit_ctx, field_id, &self.state.search, self.clipboard_has_text);
        } else { self.dev_edit_ctx.reset(); }

        // cards area
        let cards_rect = Rect::from_min_max(pos2(rect.left() + 16.0, rect.top() + 92.0), pos2(rect.right() - 16.0, rect.bottom() - 56.0));
        // main_window._rebuild_cards order: cfg.ui_card_order first, then the remaining devices; while a
        // drag runs, the board's live order is shown (CardDrag.order). Filters hide cards without changing order.
        let display_order: Vec<String> = self.card_display_order();
        // main_window._apply_device_filters: deviceFilter matches the device id (currentData; "" = all),
        // statusFilter: 在线 / 离线 / 需关注 (status_tone warn|error or connection reconnecting),
        // role_filter: 燃料 fuel · 稀释气 diluent · 伴流气体 coflow · 未分类 unknown, and the search text
        // is matched (case-insensitive) against label · gas · unit_id · port label · device id · status text ·
        // warning text (疑似供气异常 …). Filters hide cards without changing the board order.
        let q = self.state.search.trim().to_lowercase();
        let status_key = self.state.filter_status.clone();
        let role_want: Option<&'static str> = match self.state.filter_kind.as_str() {
            "燃料" => Some("fuel"), "稀释气" => Some("diluent"), "伴流气体" => Some("coflow"), "未分类" => Some("unknown"), _ => None,
        };
        let device_key = self.state.filter_device.clone();
        let visible_idx: Vec<usize> = display_order.iter().filter_map(|id| {
            let si = self.state.snapshots.iter().position(|s| &s.device_id == id)?;
            let s = &self.state.snapshots[si];
            if !device_key.is_empty() && s.device_id != device_key { return None; }
            let d = self.state.cfg.devices.iter().find(|d| d.id == s.device_id);
            let view = d.map(|d| {
                let inp = self.card_inputs_for(d);
                let cs = card_view_state(s, d, &inp, self.state.cfg.ui_gauge_tolerance_pct);
                let warn = inp.supply_warning.map(|w| format!("疑似供气异常：{}", w.text)).unwrap_or_default();
                (cs.status_tone, cs.connection, cs.status_text, warn)
            });
            match status_key.as_str() {
                "在线" => if !s.online { return None; },
                "离线" => if s.online { return None; },
                "需关注" => {
                    let concern = view.as_ref().map(|(tone, conn, _, _)| matches!(*tone, "warn" | "error") || *conn == "reconnecting").unwrap_or(false);
                    if !concern { return None; }
                }
                _ => {}
            }
            if let Some(want) = role_want {
                let role = d.map(|d| d.role.trim().to_lowercase()).unwrap_or_default();
                let role = if role.is_empty() { "unknown".to_string() } else { role };
                if role != want { return None; }
            }
            if !q.is_empty() {
                let label = d.map(|d| d.label.clone()).unwrap_or_default();
                let gas = d.map(|d| d.gas.clone()).filter(|g| !g.is_empty()).unwrap_or_else(|| s.gas.clone());
                let port_label = d.map(|d| port_label_for(&self.state.cfg, d)).unwrap_or_default();
                let status_text = view.as_ref().map(|x| x.2.clone()).unwrap_or_default();
                let warning_text = view.as_ref().map(|x| x.3.clone()).unwrap_or_default();
                let hay = format!("{label} {gas} {} {port_label} {} {status_text} {warning_text}", s.unit_id, s.device_id).to_lowercase();
                if !hay.contains(&q) { return None; }
            }
            Some(si)
        }).collect();
        // device_card.CardBorder hover ring: the pointer over a card targets its ring at 1.0,
        // elsewhere 0.0; the 150 ms OutCubic animation is ticked here (paint takes &mut self).
        self.last_card_rects.clear();
        self.last_gas_rects.clear();
        self.last_source_rects.clear();
        self.last_drag_handle_rects.clear();
        self.last_card_paint_rects.clear();
        let ring_now = std::time::Instant::now();
        let cards_resp = ui.interact(cards_rect, ui.id().with("dev_cards"), Sense::hover());
        // While a filter popup is open and the pointer is over it, the wheel belongs to the popup list
        // (Python: the popup is its own window) — the card board must not scroll underneath.
        // R286: a modal dialog owns the wheel too (Help text scrolling must not scroll the card board).
        let popup_takes_wheel = self.dialog != Dialog::None || (self.filter_open.is_some() && ui.ctx().pointer_hover_pos()
            .and_then(|pos| self.last_filter_popup.as_ref().map(|(_, r, _)| r.contains(pos))).unwrap_or(false));
        // CardBorder._paint_link_bar: a card that is connecting (offline with a retry pending) shows
        // its side bar in the device colour, pulsing alpha int(70 + 170 * pulse) over a looping 900 ms
        // InOutSine; the pulse restarts when the card enters the connecting state (set_link_state).
        let link_now = std::time::Instant::now();
        let mut link_pulse: Vec<Option<u8>> = vec![None; self.state.snapshots.len()];
        let mut any_pulse = false;
        for (si, snap) in self.state.snapshots.iter().enumerate() {
            if !snap.online && snap.retry_count != 0 {
                let start = *self.link_pulse_start.entry(snap.device_id.clone()).or_insert(link_now);
                let elapsed = self.link_pulse_override_ms.unwrap_or_else(|| link_now.saturating_duration_since(start).as_millis() as u64);
                link_pulse[si] = Some(link_bar_alpha(link_pulse_value(elapsed)));
                any_pulse = true;
            } else {
                self.link_pulse_start.remove(&snap.device_id);
            }
        }
        if grid {
            // Python card_board (3138d28): two columns, gap 8, cell = round((budget − 8) / 2) capped at 520,
            // height = round(cell × 222 / 300) so the tile keeps its proportion, never a fixed 167 px strip.
            let gap = crate::ui::layout_rules::GRID_GAP;
            let tile_w = crate::ui::layout_rules::grid_card_cell(cards_rect.width());
            let tile_h = crate::ui::layout_rules::grid_card_height(tile_w);
            let rows = (visible_idx.len() + 1) / 2;
            let total_h = rows as f32 * (tile_h + gap) - gap;
            self.card_drag_geom = CardDragGeom { board: cards_rect, scroll: self.scroll_cards, grid: true,
                heights: visible_idx.iter().map(|&si| (self.state.snapshots[si].device_id.clone(), tile_h)).collect(),
                widths: visible_idx.iter().map(|&si| (self.state.snapshots[si].device_id.clone(), tile_w)).collect(),
                default_h: tile_h, default_w: tile_w, gap, total_h };
            if cards_resp.hovered() && !popup_takes_wheel {
                let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
                if dy != 0.0 { self.scroll_cards = (self.scroll_cards - dy).clamp(0.0, (total_h - cards_rect.height()).max(0.0)); }
            }
            let dragged_id = self.card_drag.as_ref().map(|d| d.device_id.clone());
            let drag_follow = self.card_drag.as_ref().map(|d| d.follow).unwrap_or(0.0);
            let mut deferred: Option<(Rect, usize, f32, Option<u8>)> = None;
            // reorder glide (card_board._animate_cards): cards are painted at from→slot interpolated rects.
            let ease = self.card_anim_progress().unwrap_or(1.0);
            let anim_from: Vec<(String, Rect)> = self.card_anim.as_ref().map(|a| a.from.clone()).unwrap_or_default();
            for (n, &si) in visible_idx.iter().enumerate() {
                let col = n % 2; let row = n / 2;
                let tx = cards_rect.left() + col as f32 * (tile_w + gap);
                let ty = cards_rect.top() + row as f32 * (tile_h + gap) - self.scroll_cards;
                let cr = Rect::from_min_size(pos2(tx, ty), vec2(tile_w, tile_h));
                let id = self.state.snapshots[si].device_id.clone();
                let drag_this = dragged_id.as_deref() == Some(id.as_str());
                let mut vr = cr;
                if ease < 1.0 { if let Some((_, f)) = anim_from.iter().find(|(d, _)| d == &id) { vr = lerp_rect(*f, cr, ease); } }
                if drag_this { vr = vr.translate(vec2(0.0, drag_follow)); }
                let hovered = ui.rect_contains_pointer(vr.intersect(cards_rect));
                // device_card._set_manual_editing/_animate_border: while the card's setpoint is being edited
                // the ring stays at 1.0 even when the pointer leaves (leaveEvent → 0.0 unless editing);
                // set_drag_active(True) keeps the ring on while the card is being reordered.
                let editing_this = editing_card.as_deref() == Some(id.as_str());
                self.card_rings.set_target(&id, if hovered || editing_this || drag_this { 1.0 } else { 0.0 }, ring_now);
                let ring = self.card_rings.value(&id, ring_now);
                self.last_card_rects.push((id.clone(), cr));
                self.last_card_paint_rects.push((id.clone(), vr));
                // the dragged card is raised (card.raise_()) and always painted, even when its old layout slot
                // has scrolled out of the viewport during autoscroll (it sits under the pointer).
                if drag_this { deferred = Some((vr, si, ring, link_pulse[si])); continue; }
                if vr.bottom() < cards_rect.top() - 1.0 || vr.top() > cards_rect.bottom() + 1.0 { continue; }
                self.paint_device_grid_tile(ui, vr, cards_rect, si, ring, link_pulse[si]);
            }
            if let Some((vr, si, ring, pulse)) = deferred {
                self.paint_device_grid_tile(ui, vr, cards_rect, si, ring, pulse);
            }
        } else {
            let card_h = 113.0_f32; let card_gap = 8.0;
            let strip_tol = self.state.cfg.ui_gauge_tolerance_pct;
            // a flowing card grows by the physics strip (24px) so the hint has its own reserved line
            let heights: Vec<f32> = visible_idx.iter().map(|&si| {
                let snap = &self.state.snapshots[si];
                let device = self.state.cfg.devices.iter().find(|d| d.id == snap.device_id);
                card_h + if device.map(|d| card_strip_with_tolerance(snap, d, &self.card_inputs_for(d), strip_tol).is_some()).unwrap_or(false) { STRIP_EXTRA_H } else { 0.0 }
            }).collect();
            let total_h: f32 = heights.iter().map(|h| h + card_gap).sum::<f32>() - card_gap;
            self.card_drag_geom = CardDragGeom { board: cards_rect, scroll: self.scroll_cards, grid: false,
                heights: visible_idx.iter().zip(heights.iter()).map(|(&si, &h)| (self.state.snapshots[si].device_id.clone(), h)).collect(),
                widths: Vec::new(), default_h: card_h, default_w: cards_rect.width(), gap: card_gap, total_h };
            if cards_resp.hovered() && !popup_takes_wheel {
                let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
                if dy != 0.0 { self.scroll_cards = (self.scroll_cards - dy).clamp(0.0, (total_h - cards_rect.height()).max(0.0)); }
            }
            let mut y = cards_rect.top() - self.scroll_cards;
            let dragged_id = self.card_drag.as_ref().map(|d| d.device_id.clone());
            let drag_follow = self.card_drag.as_ref().map(|d| d.follow).unwrap_or(0.0);
            let mut deferred: Option<(Rect, usize, f32, Option<u8>)> = None;
            // reorder glide (card_board._animate_cards): cards are painted at from→slot interpolated rects.
            let ease = self.card_anim_progress().unwrap_or(1.0);
            let anim_from: Vec<(String, Rect)> = self.card_anim.as_ref().map(|a| a.from.clone()).unwrap_or_default();
            for (n, &si) in visible_idx.iter().enumerate() {
                let h = heights[n];
                let cr = Rect::from_min_size(pos2(cards_rect.left(), y), vec2(cards_rect.width(), h));
                y += h + card_gap;
                let id = self.state.snapshots[si].device_id.clone();
                let drag_this = dragged_id.as_deref() == Some(id.as_str());
                let mut vr = cr;
                if ease < 1.0 { if let Some((_, f)) = anim_from.iter().find(|(d, _)| d == &id) { vr = lerp_rect(*f, cr, ease); } }
                if drag_this { vr = vr.translate(vec2(0.0, drag_follow)); }
                let hovered = ui.rect_contains_pointer(vr.intersect(cards_rect));
                // device_card._set_manual_editing/_animate_border: while the card's setpoint is being edited
                // the ring stays at 1.0 even when the pointer leaves (leaveEvent → 0.0 unless editing);
                // set_drag_active(True) keeps the ring on while the card is being reordered.
                let editing_this = editing_card.as_deref() == Some(id.as_str());
                self.card_rings.set_target(&id, if hovered || editing_this || drag_this { 1.0 } else { 0.0 }, ring_now);
                let ring = self.card_rings.value(&id, ring_now);
                self.last_card_rects.push((id.clone(), cr));
                self.last_card_paint_rects.push((id.clone(), vr));
                // the dragged card is raised (card.raise_()) and always painted, even when its old layout slot
                // has scrolled out of the viewport during autoscroll (it sits under the pointer).
                if drag_this { deferred = Some((vr, si, ring, link_pulse[si])); continue; }
                if vr.bottom() < cards_rect.top() - 1.0 || vr.top() > cards_rect.bottom() + 1.0 { continue; }
                self.paint_device_card(ui, vr, cards_rect, si, ring, link_pulse[si]);
            }
            if let Some((vr, si, ring, pulse)) = deferred {
                self.paint_device_card(ui, vr, cards_rect, si, ring, pulse);
            }
        }
        // card_board._finish_animation: when the 145 ms glide is over the animation state is dropped.
        if self.card_anim.is_some() {
            if self.card_anim_progress().is_none() { self.card_anim = None; }
            else { ui.ctx().request_repaint_after(std::time::Duration::from_millis(16)); }
        }
        if any_pulse || self.card_rings.any_active(ring_now) { ui.ctx().request_repaint_after(std::time::Duration::from_millis(16)); }

        // action bar — enablement = main_window._update_actions 6104–6120 (the busy half is synchronous in Rust):
        //   previous_btn.setEnabled(has and not busy and current_index > 0)
        //   last = has and current_index >= len(conditions) − 1
        //   can_next = has and not busy and not (last and (read_only or applied_index is not None))
        //   apply_btn = has and connected and not busy and not read_only;  shut_btn = connected and not busy and not read_only
        //   auto_step_btn is never disabled.  has = bool(self.conditions) (not the selected row).
        let by = rect.bottom() - 52.0;
        let bh = 32.0;
        let n_cond = self.state.conditions().len();
        let has_cond = n_cond > 0;
        let cur_cond = self.state.selected_condition.unwrap_or(0).min(n_cond.saturating_sub(1));
        let last_cond = has_cond && cur_cond >= n_cond.saturating_sub(1);
        let has_applied = self.applied_condition_index().is_some();
        let can_write = self.state.connected && !self.state.read_only;
        self.last_action_rects.clear();
        self.last_action_enabled.clear();
        let labels = ["上一工况", "下一工况", "应用", "自动步进", "全部归零"];
        let avail = rect.width() - 32.0;
        let gap = 8.0_f32;
        let unit = ((avail - 4.0 * gap) / 5.0).max(40.0);
        let mut widths = [unit, unit, unit * 0.92, unit, unit];
        let sum: f32 = widths.iter().sum::<f32>() + 4.0 * gap;
        widths[4] += (avail - sum).max(0.0);
        let mut bx = rect.left() + 16.0;
        for (i, label) in labels.iter().enumerate() {
            let r = Rect::from_min_size(pos2(bx, by), vec2(widths[i].min(avail), bh));
            let (enabled, primary, danger) = match i {
                0 => (has_cond && cur_cond > 0, false, false),
                1 => (has_cond && !(last_cond && (self.state.read_only || has_applied)), false, false),
                2 => (has_cond && can_write, true, false),
                3 => (true, false, false),
                _ => (can_write, false, true),
            };
            self.last_action_rects.push((label.to_string(), r));
            self.last_action_enabled.push((label.to_string(), enabled));
            let resp = ui.interact(r, ui.id().with(("act", i)), Sense::click());
            if resp.hovered() && enabled && !panel_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            let (fill, border, text_color, icon_color) = if primary && enabled {
                (ACCENT, ACCENT, Color32::WHITE, Color32::WHITE)
            } else if !enabled {
                (Color32::from_rgb(0xF8, 0xFA, 0xFC), Color32::from_rgb(0xEA, 0xEF, 0xF5), Color32::from_rgb(0xB6, 0xC1, 0xCF), Color32::from_rgb(0xB6, 0xC1, 0xCF))
            } else if danger {
                (SURFACE, Color32::from_rgb(0xF1, 0xC4, 0xC1), ERROR, ERROR)
            } else if i == 3 && self.state.auto_step {
                (ACCENT_SOFT, Color32::from_rgb(0xBF, 0xD3, 0xFC), ACCENT_TEXT, ACCENT_TEXT)
            } else {
                (SURFACE, INPUT_LINE, INK, MUTED_TEXT)
            };
            let fill = if resp.hovered() && enabled { if primary { Color32::from_rgb(0x25, 0x5F, 0xE6) } else if danger { ERROR_BG } else { Color32::from_rgb(0xF4, 0xF7, 0xFC) } } else { fill };
            widgets::rounded(&p, r, 8, fill, Some(border));
            let f = if primary { theme::semibold(12.5) } else { theme::regular(12.5) };
            let tw = widgets::text_width(ui, label, &f);
            let fits = tw + 18.0 <= widths[i];
            let label = if fits { *label } else { "" };
            let ic = match i { 0 => Some(Icon::ArrowLeft), 1 => Some(Icon::ArrowRight), 2 => Some(Icon::Check), _ => None };
            let content_w = if fits { tw + if ic.is_some() { 16.0 } else { 0.0 } } else { 0.0 };
            let sx = r.center().x - content_w / 2.0;
            if let Some(icon) = ic {
                widgets::icon(&p, Rect::from_min_size(pos2(sx, r.center().y - 6.0), vec2(12.0, 12.0)), icon, icon_color, 1.5);
                widgets::text(&p, pos2(sx + 16.0, r.center().y), Align2::LEFT_CENTER, label, f.clone(), text_color);
            } else {
                widgets::text(&p, pos2(r.center().x, r.center().y), Align2::CENTER_CENTER, label, f.clone(), text_color);
            }
            if resp.clicked() && enabled && !panel_blocked {
                actions.push(match i { 0 => Action::PrevCondition, 1 => Action::NextCondition, 2 => Action::Apply, 3 => Action::AutoStep, _ => Action::ShutAll });
            }
            bx += widths[i].min(avail) + gap;
        }

        // ---- CleanCombo dropdown popup (clean_combo.py _PopupFrame + _RowDelegate + showPopup/_pick) ----
        // White rounded-10 frame with a 1 px #D0D5DD border and 6 px padding; rows 28 px tall, at most 8
        // rows; each row's 20 px inset pill is #EFF4FF with #1D4ED8 text when it is the current item or
        // hovered, else #1D2939 on transparent; list font 13 px regular; popup width max(180, field width);
        // shown below the field, flipped above when it would cross the window bottom and fits above;
        // Esc closes, Up/Down move the highlight, Enter picks, clicking a row picks it (_pick).
        self.last_filter_popup = None;
        if let Some(oi) = self.filter_open {
            if let Some(&(_, field_r)) = self.last_filter_fields.iter().find(|(i, _)| *i == oi) {
                let items = self.filter_combo_items(oi);
                if items.is_empty() { self.filter_open = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; } else {
                    let selected = self.filter_combo_selected(oi, &items);
                    let rows_shown = items.len().min(8);
                    let view_h = rows_shown as f32 * 28.0;
                    let content_h = items.len() as f32 * 28.0;
                    let max_scroll = (content_h - view_h).max(0.0);
                    let mut scroll = self.filter_scroll.clamp(0.0, max_scroll);
                    let pw = field_r.width().max(180.0);
                    let ph = view_h + 12.0;
                    let wrect = ui.max_rect();
                    let mut py = field_r.bottom();
                    if py + ph > wrect.bottom() - 4.0 && field_r.top() - ph >= wrect.top() + 4.0 { py = field_r.top() - ph; }
                    let popup = Rect::from_min_size(pos2(field_r.left(), py), vec2(pw, ph));
                    // Wheel over the open popup scrolls its list (QListWidget, ScrollPerPixel); consumed here,
                    // and the card board below skips the wheel while the pointer is over the popup.
                    if max_scroll > 0.0 {
                        let over = ui.ctx().pointer_hover_pos().map(|pos| popup.contains(pos)).unwrap_or(false);
                        if over {
                            let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
                            if dy != 0.0 { scroll = (scroll - dy).clamp(0.0, max_scroll); }
                        }
                    }
                    // QScrollBar drag / track click (native QListWidget scrollbar): pressing the handle grabs it
                    // (grab offset kept in filter_scroll_drag) and dragging maps the pointer through the free
                    // travel (track height − handle height) onto [0, max_scroll]; pressing the groove above or
                    // below the handle pages by one viewport (view_h = 224 px, Qt's pageStep).
                    let track_h = view_h - 4.0; // 220 px between the QSS 2 px margins
                    let handle_h_sb = (track_h * view_h / content_h).max(20.0).min(track_h);
                    if max_scroll > 0.0 {
                        let track = Rect::from_min_size(pos2(popup.right() - 6.0 - 9.0, popup.top() + 6.0 + 2.0), vec2(7.0, track_h));
                        let hit = Rect::from_min_max(pos2(popup.right() - 6.0 - 9.0, popup.top() + 6.0), pos2(popup.right() - 6.0, popup.bottom() - 6.0));
                        let sresp = ui.interact(hit, ui.id().with(("filter_sbar", oi)), Sense::click_and_drag());
                        if sresp.is_pointer_button_down_on() {
                            if let Some(pos) = sresp.interact_pointer_pos() {
                                if self.filter_scroll_drag.is_none() && ui.ctx().input(|i| i.pointer.any_pressed()) {
                                    // fresh press: on the handle → grab; on the groove → page up / down
                                    let hy_now = track.top() + (track_h - handle_h_sb) * (scroll / max_scroll).clamp(0.0, 1.0);
                                    if pos.y >= hy_now && pos.y <= hy_now + handle_h_sb {
                                        self.filter_scroll_drag = Some((pos.y - hy_now).clamp(0.0, handle_h_sb));
                                    } else if pos.y < hy_now {
                                        scroll = (scroll - view_h).clamp(0.0, max_scroll);
                                    } else {
                                        scroll = (scroll + view_h).clamp(0.0, max_scroll);
                                    }
                                } else if let Some(grab) = self.filter_scroll_drag {
                                    let span = (track_h - handle_h_sb).max(0.001);
                                    scroll = (((pos.y - grab - track.top()) / span) * max_scroll).clamp(0.0, max_scroll);
                                }
                            }
                        } else if self.filter_scroll_drag.is_some() {
                            self.filter_scroll_drag = None;
                        }
                    } else if self.filter_scroll_drag.is_some() {
                        self.filter_scroll_drag = None;
                    }
                    let sb_w = if max_scroll > 0.0 { 9.0 } else { 0.0 }; // 7 px QScrollBar (margin 2) inside the list
                    let start = ((scroll / 28.0).floor() as usize).min(items.len() - rows_shown);
                    let pp = ui.painter();
                    pp.rect_filled(popup, CornerRadius::same(10), SURFACE);
                    pp.rect_stroke(popup, CornerRadius::same(10), Stroke::new(1.0, combo_border), egui::StrokeKind::Inside);
                    let mut rows: Vec<(usize, Rect, bool, bool)> = Vec::new();
                    for vis in 0..rows_shown {
                        let ii = start + vis;
                        let row = Rect::from_min_size(pos2(popup.left() + 6.0, popup.top() + 6.0 + vis as f32 * 28.0), vec2(pw - 12.0 - sb_w, 28.0));
                        let resp = ui.interact(row, ui.id().with(("filter_item", oi, ii)), Sense::click());
                        rows.push((ii, row, resp.hovered(), resp.clicked()));
                    }
                    let (up, down, enter, esc) = ui.ctx().input(|i| (i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown), i.key_pressed(egui::Key::Enter), i.key_pressed(egui::Key::Escape)));
                    // Qt keeps two distinct notions: the current index (moved by Up/Down/Enter — our
                    // filter_hover, initialised to the selected item on open) and the mouse-hovered row
                    // (MouseOver). Both, plus the selected item, show the pill; only the current index is
                    // moved by the keyboard.
                    let mut cursor = self.filter_hover.or(selected).unwrap_or(0).min(items.len() - 1);
                    if down { cursor = (cursor + 1).min(items.len() - 1); }
                    if up { cursor = cursor.saturating_sub(1); }
                    let hovered_item: Option<usize> = rows.iter().find(|(_, _, hov, _)| *hov).map(|(ii, _, _, _)| *ii);
                    // Up/Down keep the current item inside the 8-row window by scrolling (Qt EnsureVisible);
                    // a wheel scroll alone never snaps back to it.
                    if up || down {
                        let top_px = cursor as f32 * 28.0;
                        if top_px < scroll { scroll = top_px; }
                        if top_px + 28.0 > scroll + view_h { scroll = top_px + 28.0 - view_h; }
                        scroll = scroll.clamp(0.0, max_scroll);
                    }
                    let mut picked: Option<usize> = rows.iter().find(|(_, _, _, clk)| *clk).map(|(ii, _, _, _)| *ii);
                    if esc { self.filter_open = None; self.filter_hover = None; self.filter_scroll = 0.0; self.filter_scroll_drag = None; }
                    else {
                        if enter { picked = Some(cursor); }
                        for &(ii, row, _, _) in &rows {
                            let pill = Rect::from_min_max(pos2(row.left(), row.top() + 4.0), pos2(row.right(), row.top() + 24.0));
                            // _RowDelegate: active = Selected | MouseOver → both the current item and the
                            // hovered/keyboard-highlighted row show the pill
                            let is_active = selected == Some(ii) || cursor == ii || hovered_item == Some(ii);
                            if is_active { pp.rect_filled(pill, CornerRadius::same(6), Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
                            let ink = if is_active { Color32::from_rgb(0x1D, 0x4E, 0xD8) } else { Color32::from_rgb(0x1D, 0x29, 0x39) };
                            let lf = theme::regular(13.0);
                            let txt = widgets::elide(ui, &items[ii].0, &lf, pill.width() - 20.0);
                            widgets::text(pp, pos2(pill.left() + 10.0, pill.center().y), Align2::LEFT_CENTER, &txt, lf, ink);
                        }
                        // QListWidget stylesheet: QScrollBar:vertical { width:7px; background:transparent; margin:2px; }
                        // QScrollBar::handle:vertical { background:#CBD5E1; border-radius:3px; min-height:20px; }
                        // (shown only when the list overflows 8 rows; no hover rule in the combo's own sheet)
                        if max_scroll > 0.0 {
                            let track = Rect::from_min_max(pos2(popup.right() - 6.0 - 9.0, popup.top() + 6.0 + 2.0), pos2(popup.right() - 6.0 - 2.0, popup.bottom() - 6.0 - 2.0));
                            let handle_h = (track.height() * view_h / content_h).max(20.0).min(track.height());
                            let frac = (scroll / max_scroll).clamp(0.0, 1.0);
                            let hy = track.top() + (track.height() - handle_h) * frac;
                            pp.rect_filled(Rect::from_min_size(pos2(track.left(), hy), vec2(track.width(), handle_h)), CornerRadius::same(3), Color32::from_rgb(0xCB, 0xD5, 0xE1));
                        }
                        match picked {
                            Some(ii) => {
                                let val = items[ii].1.clone();
                                self.apply_filter_choice(oi, &val);
                                self.filter_open = None;
                                self.filter_hover = None;
                                self.filter_scroll = 0.0; self.filter_scroll_drag = None;
                            }
                            None => {
                                self.filter_hover = Some(cursor);
                                self.filter_scroll = scroll;
                                if cursor < start || cursor >= start + rows_shown { ui.ctx().request_repaint(); }
                                let item_rects: Vec<(usize, Rect)> = rows.iter().map(|&(ii, row, _, _)| (ii, row)).collect();
                                self.last_filter_popup = Some((oi, popup, item_rects));
                            }
                        }
                    }
                }
            }
        }
        // the swallowed press is over once the primary button is up and its release frame has passed
        let (pd, pr) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
        if self.setpoint_edit_ctx.swallow_click && !pd && !pr { self.setpoint_edit_ctx.swallow_click = false; }
    }

    fn paint_device_grid_tile(&mut self, ui: &mut Ui, cr: Rect, clip: Rect, si: usize, ring: f32, pulse: Option<u8>) {
        let snap: &DeviceSnapshot = &self.state.snapshots[si];
        let device = self.state.cfg.devices.iter().find(|d| d.id == snap.device_id);
        let device_index = self.state.cfg.devices.iter().position(|d| d.id == snap.device_id).unwrap_or(si);
        let color = theme::device_color(device_index);
        let online = snap.online;
        let tol = self.state.cfg.ui_gauge_tolerance_pct;
        let cstate = device.map(|d| card_view_state(snap, d, &self.card_inputs_for(d), tol));
        let tone: &str = if online { cstate.as_ref().map(|s| s.status_tone).unwrap_or("ok") } else { "" };
        // side bar (CardBorder._paint_link_bar): connecting → device colour with the pulse alpha;
        // offline → #CBD5E1; online → the state ink (identity colour unless warn/error)
        let rail_color = if let Some(alpha) = pulse { Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), alpha) }
            else if !online { Color32::from_rgb(0xCB, 0xD5, 0xE1) }
            else { match tone { "error" => Color32::from_rgb(0xC0, 0x32, 0x2F), "warn" => Color32::from_rgb(0xB5, 0x47, 0x08), _ => color } };
        let gauge_color = gauge_tone_color(tone, color);
        let sp_ink = match tone { "error" => Color32::from_rgb(0xC0, 0x32, 0x2F), "warn" => Color32::from_rgb(0xB5, 0x47, 0x08), "muted" => Color32::from_rgb(0x98, 0xA2, 0xB3), _ => INK };
        let cp = ui.painter_at(cr.intersect(clip));
        // while the inline setpoint edit menu is open (or its closing click is pending) the card controls ignore pointers
        let card_blocked = self.setpoint_edit_ctx.blocked();
        // device_card.CardMetrics.base().scaled(s): every fixed size inside a grid tile follows the tile
        // width (design 300 px, s in [0.85, 2.6]); type and small controls get the >1.35 boost.
        let s = crate::ui::layout_rules::grid_card_scale(cr.width());
        let boost = 1.0 + 0.18 * (s - 1.35).max(0.0);
        let tp = |base: f32| -> f32 { (base * s * boost).round().max(7.0) };
        let ip = |base: f32| -> f32 { (base * s * boost).round().max(1.0) };
        let mleft = (9.0 * s).round();
        let mtop = (6.0 * s).round();
        let mright = (9.0 * s).round();
        let mbottom = (5.0 * s).round();
        widgets::rounded(&cp, cr, 10, SURFACE, Some(CARD_LINE));
        // CardBorder._paint_link_bar: QRectF(1.4, 9.0, 3.2, h - 18) relative to the card, radius 1.6.
        let bar = Rect::from_min_max(pos2(cr.left() + 1.4, cr.top() + 9.0), pos2(cr.left() + 4.6, cr.bottom() - 9.0));
        cp.rect_filled(bar, CornerRadius::same(2), rail_color);
        let gas = if snap.gas.is_empty() { device.map(|d| d.gas.clone()).unwrap_or_default() } else { snap.gas.clone() };
        let name = if gas.is_empty() { device.map(|d| d.label.clone()).unwrap_or_default() } else { gas.clone() };
        let right = cr.right();
        let top = cr.top();
        // RoleEmoji (23x25 design) at the root's left margin, then brand spacing 2 + the gas button's 1 px pad.
        let role_w = ip(23.0);
        let role_h = ip(25.0);
        let glyph_y = top + mtop + role_h / 2.0;
        widgets::device_glyph(&cp, Rect::from_min_size(pos2(cr.left() + mleft, top + mtop), vec2(role_w, role_h)), &name, color);
        let name_x = cr.left() + mleft + role_w + 3.0;
        let name_font = theme::semibold(tp(17.0));
        let name_w = widgets::text_width(ui, &name, &name_font);
        // device_card.gas_button (QToolButton#gasButton, InstantPopup): the gas glyph + name + chevron form
        // the button; hover turns the text #316CF4, pointing-hand cursor, tooltip 选择气体; clicking opens
        // the gas menu (main_window.change_device_gas on selection).
        let gas_btn = Rect::from_min_max(pos2(cr.left() + mleft, glyph_y - 13.0), pos2(name_x + name_w + 16.0, glyph_y + 13.0));
        let gas_resp = ui.interact(gas_btn, ui.id().with(("card_gas", snap.device_id.as_str())), Sense::click());
        let gas_hovered = gas_resp.hovered() && !card_blocked;
        if gas_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let gas_ink = if gas_hovered { Color32::from_rgb(0x31, 0x6C, 0xF4) } else { INK };
        widgets::text(&cp, pos2(name_x, glyph_y), Align2::LEFT_CENTER, &name, name_font.clone(), gas_ink);
        widgets::icon(&cp, Rect::from_min_size(pos2(name_x + name_w + 3.0, glyph_y + 1.0), vec2(8.0, 8.0)), Icon::ChevronDown, if gas_hovered { Color32::from_rgb(0x31, 0x6C, 0xF4) } else { Color32::from_rgb(0x8A, 0x94, 0xA6) }, 1.3);
        let gas_clicked = if card_blocked { false } else { gas_resp.on_hover_text("选择气体").clicked() };
        self.last_gas_rects.push((snap.device_id.clone(), gas_btn));
        let identity = format!("Unit {}", snap.unit_id);
        let id_font = theme::regular(tp(11.0));
        let id_x = name_x + name_w + 16.0;
        let id_max = right - 74.0 - id_x;
        if id_max > 20.0 {
            let id_text = widgets::elide(ui, &identity, &id_font, id_max);
            widgets::text(&cp, pos2(id_x, glyph_y + 1.0), Align2::LEFT_CENTER, &id_text, id_font, SUBTLE);
        }
        // R291 (#6): Python _actions: settings / source / drag are three 20×20 boxes, spacing 2, right-aligned
        // (grid right margin 9): grip [right−29, right−9], source [right−51, right−31], gear [right−73, right−53].
        let act_box = 20.0_f32; let act_gap = 2.0_f32;
        let _ = (act_box, act_gap);
        let gear_rect = Rect::from_min_size(pos2(right - 9.0 - 64.0, glyph_y - 10.0), vec2(20.0, 20.0));
        let gear_icon = Rect::from_center_size(gear_rect.center(), vec2(15.0, 15.0));
        let gear_resp = ui.interact(gear_rect, ui.id().with(("card_gear", snap.device_id.as_str())), Sense::click());
        let gear_hovered = gear_resp.hovered() && !card_blocked;
        let gear_pressed = gear_resp.is_pointer_button_down_on() && !card_blocked;
        if gear_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if gear_hovered || gear_pressed {
            cp.rect_filled(gear_rect, CornerRadius::same(5), if gear_pressed { Color32::from_rgb(0xE9, 0xEE, 0xF5) } else { Color32::from_rgb(0xF2, 0xF4, 0xF7) });
        }
        let gear_resp = if card_blocked { gear_resp } else { gear_resp.on_hover_text("设备设置（这台流量计）") };
        let gear_clicked = gear_resp.clicked() && !card_blocked;
        widgets::icon(&cp, gear_icon, Icon::Gear, MUTED_TEXT, 1.5);
        // device_card.source_btn: 20x20 box 2 px left of the gear; icon 15×15 (m.action_icon).
        let src_rect = Rect::from_min_size(pos2(right - 9.0 - 42.0, glyph_y - 10.0), vec2(20.0, 20.0));
        let src_icon = Rect::from_center_size(src_rect.center(), vec2(15.0, 15.0));
        // SourceButton also supports press-and-drag onto the table: Sense::click_and_drag; a drag past the egui
        // threshold starts the pick (drag_started), the pointer column is highlighted while dragging and the
        // release over the header band / rows binds (drag_stopped → finish_source_drag). Right-click opens the
        // context menu (device_card._source_menu).
        let src_resp = ui.interact(src_rect, ui.id().with(("card_source", snap.device_id.as_str())), Sense::click_and_drag());
        let src_dragging = src_resp.dragged() && !card_blocked;
        let src_drag_started = src_resp.drag_started() && !card_blocked;
        let src_drag_stopped = src_resp.drag_stopped() && !card_blocked;
        let src_menu_pos = if src_resp.secondary_clicked() && !card_blocked { ui.ctx().pointer_interact_pos() } else { None };
        let src_hovered = src_resp.hovered() && !card_blocked;
        let src_pressed = src_resp.is_pointer_button_down_on() && !card_blocked;
        let src_active = self.source_pick.as_deref() == Some(snap.device_id.as_str());
        if src_dragging { ui.ctx().set_cursor_icon(CursorIcon::Crosshair); }
        else if src_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if src_pressed {
            cp.rect_filled(src_rect, CornerRadius::same(5), Color32::from_rgb(0xE0, 0xEA, 0xFF));
        } else if src_hovered || src_active {
            cp.rect_filled(src_rect, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF));
        }
        let src_resp = if card_blocked { src_resp } else { src_resp.on_hover_text(if src_active { "点击表头选择来源；Esc 取消" } else { "选择来源列（可拖到表格列上直接关联）" }) };
        let src_clicked = src_resp.clicked() && !card_blocked;
        // device_card._set_source_icon: three vertical rounded bars (16x16 pixmap), NOT a bullet list.
        widgets::icon(&cp, src_icon, Icon::SourceBars, if src_active { color } else { Color32::from_rgb(0x66, 0x70, 0x85) }, 1.5);
        self.last_source_rects.push((snap.device_id.clone(), src_rect));
        // right-most: device_card.drag_handle (DragHandle, 18×18 six-dot grip) replaces the old stand-in glyph
        let grip = Self::card_drag_grip(ui, &cp, cr, glyph_y, snap.device_id.as_str(), true);
        self.last_drag_handle_rects.push((snap.device_id.clone(), grip.rect));
        let grip_id = snap.device_id.clone();
        // the drag origin is the press position (egui reports drag_started once the pointer has moved past
        // its click/drag threshold; the follow offset must start from where the button went down).
        let grip_pos = ui.input(|i| i.pointer.press_origin()).or(ui.ctx().pointer_interact_pos());
        let grip_ev = (grip.drag_started, grip.dragged, grip.drag_stopped);
        // status badge floats under the gear icon (device_card._place_status_badge): warn/error/muted/connecting only
        if let Some((text, bg, fg)) = cstate.as_ref().and_then(grid_badge) {
            let bw = (widgets::text_width(ui, &text, &theme::semibold(9.5)) + 14.0).max(30.0);
            let br = Rect::from_min_size(pos2(right - 49.0 - bw, glyph_y + 8.5), vec2(bw, 18.0));
            cp.rect_filled(br, CornerRadius::same(7), bg);
            widgets::text(&cp, br.center(), Align2::CENTER_CENTER, &text, theme::semibold(9.5), fg);
        }

        let unit_lower = device.map(|d| d.unit.clone()).unwrap_or_else(|| snap.unit_label.clone()).to_lowercase();
        let unit_upper = unit_lower.to_uppercase();
        let decimals = device.map(|d| d.decimals.max(0) as usize).unwrap_or(3).min(3);
        // setpoint row: root top margin + header row (role-mark height) + half the 26 px scale frame
        let scale_frame_h = (26.0 * s).round();
        let sy = top + mtop + role_h + scale_frame_h / 2.0;
        let sf_label = theme::regular(tp(9.0));
        let sf_ink = Color32::from_rgb(0x66, 0x70, 0x85);
        widgets::text(&cp, pos2(cr.left() + mleft, sy), Align2::LEFT_CENTER, "设定", sf_label, sf_ink);
        let sp_text = if snap.online { fmt_num(snap.setpoint, decimals) } else { "—".to_string() };
        // SetpointEditor input: setpoint_font (15.5·s, weight 600) in the monospace family.
        let sp_font = theme::mono(tp(15.5));
        let sp_w = widgets::text_width(ui, &sp_text, &sp_font);
        let sp_x = cr.left() + mleft + (26.0 * s).round() + 6.0;
        let unit_font = theme::regular(tp(9.5));
        let unit_x = sp_x + (sp_w + 4.0).max((48.0 * s).round()) + 2.0 + 6.0;
        // Inline manual setpoint editor (device_card.SetpointEditor / SetpointInput in plain mode):
        // the number itself is the line edit — transparent, no border, semibold ink in the card tone;
        // Enter confirms (_submit → returnPressed), Esc cancels (_cancel); a click on the number starts.
        let editing_here = self.manual_edit.as_ref().map(|(id, _)| id == &snap.device_id).unwrap_or(false);
        let mut sp_action: Option<bool> = None; // Some(true) submit, Some(false) cancel
        let mut sp_clicked = false;
        if editing_here {
            let er = Rect::from_min_size(pos2(sp_x - 2.0, sy - 10.0), vec2(widgets::text_width(ui, "0.0000", &sp_font).max(sp_w) + 24.0, 20.0));
            let te_id = ui.id().with(("manual_setpoint", snap.device_id.as_str()));
            if let Some((_, buf)) = self.manual_edit.as_mut() {
                // SetpointInput is a QLineEdit subclass that only overrides key/focus events: it keeps QLineEdit's
                // default context menu (part 92) — the standard edit menu through the shared EditCtxState, fifth
                // user. Handled before the TextEdit; while the popup is open (or the click that closed it is being
                // swallowed) the editor stays open: Esc / Enter / lost-focus neither submit nor cancel, and focus
                // returns to the field once the menu closes.
                clipboard_mirror_scan(ui, &mut self.clipboard_has_text);
                let was_blocked = self.setpoint_edit_ctx.blocked();
                let others = self.log_edit_ctx.blocked() || self.dev_edit_ctx.blocked() || self.cell_edit_ctx.blocked() || self.dialog_state.help_edit_ctx.blocked();
                let fr = edit_ctx_before_text(ui, &mut self.setpoint_edit_ctx, te_id, er, buf, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others);
                // SetpointInput focus style: selection-background-color #2F6FED; selection text #FFFFFF
                let resp = ui.scope(|ui| {
                    ui.visuals_mut().selection.bg_fill = Color32::from_rgb(0x2F, 0x6F, 0xED);
                    ui.visuals_mut().selection.stroke = egui::Stroke::new(1.0, Color32::WHITE);
                    ui.put(er, egui::TextEdit::singleline(buf).id(te_id).frame(egui::Frame::new().fill(Color32::TRANSPARENT)).font(sp_font.clone()).text_color(sp_ink).margin(egui::Margin::symmetric(0, 2)))
                }).inner;
                edit_ctx_after_text_input(ui, &mut self.setpoint_edit_ctx, te_id, er, buf.as_str(), fr.pending_cursor, fr.refocus);
                if self.manual_focus_pending {
                    resp.request_focus();
                    // device_card._set_manual_editing: input.selectAll() when the editor takes focus so
                    // the operator can type over the whole number (egui keeps the selection in TextEditState).
                    let mut ts = egui::text_edit::TextEditState::load(ui.ctx(), te_id).unwrap_or_default();
                    // a new manual edit starts like a fresh QLineEdit (Qt's set_value/_cancel call setText, which clears
                    // the undo/redo history): drop the previous session's Undoer so Undo/Redo start disabled
                    ts.clear_undoer();
                    let n = buf.chars().count();
                    ts.cursor.set_char_range(Some(egui::text::CCursorRange::two(egui::text::CCursor::new(0), egui::text::CCursor::new(n))));
                    ts.store(ui.ctx(), te_id);
                    self.manual_focus_pending = false;
                }
                let popup_holds = was_blocked || self.setpoint_edit_ctx.menu.is_some();
                if !popup_holds {
                    if ui.input(|i| i.key_pressed(egui::Key::Escape)) { sp_action = Some(false); }
                    else if resp.lost_focus() { sp_action = Some(ui.input(|i| i.key_pressed(egui::Key::Enter))); }
                }
                edit_ctx_paint(ui, &mut self.setpoint_edit_ctx, te_id, buf.as_str(), self.clipboard_has_text);
            }
            // the unit stays beside the number while editing (grid_setpoint_unit is its own widget in Qt)
            widgets::text(&cp, pos2(unit_x, sy), Align2::LEFT_CENTER, &unit_lower, unit_font.clone(), SUBTLE);
        } else {
            widgets::text(&cp, pos2(sp_x, sy), Align2::LEFT_CENTER, &sp_text, sp_font.clone(), sp_ink);
            widgets::text(&cp, pos2(unit_x, sy), Align2::LEFT_CENTER, &unit_lower, unit_font.clone(), SUBTLE);
            if snap.online && self.manual_setpoint_enabled() {
                let hit = Rect::from_min_size(pos2(sp_x - 2.0, sy - 10.0), vec2(sp_w + 8.0, 20.0));
                let resp = ui.interact(hit, ui.id().with(("sp_hit", snap.device_id.as_str())), Sense::click());
                if resp.hovered() && !card_blocked { ui.ctx().set_cursor_icon(CursorIcon::Text); }
                // SetpointEditor tooltip: 设定值（{unit}）· Enter 确认, or 连接后可手动设定 when disabled
                let tip = if self.manual_setpoint_enabled() { format!("设定值（{unit_upper}）· Enter 确认") } else { "连接后可手动设定".to_string() };
                let resp = if card_blocked { resp } else { resp.on_hover_text(tip) };
                if resp.clicked() && !card_blocked { sp_clicked = true; }
            }
        }
        // grid alert overlay (device_card._place_alert_overlay fallback): one short line on the
        // empty right side of the set-point row, never over the dial or the numbers
        if let Some((line, atone)) = cstate.as_ref().and_then(grid_alert) {
            let unit_w = widgets::text_width(ui, &unit_lower, &unit_font);
            let ax0 = (unit_x + unit_w + 10.0).max(cr.left() + 130.0);
            let ax1 = right - 10.0;
            if ax1 - ax0 >= 56.0 {
                let (bg, fg) = match atone {
                    StripTone::Error => (Color32::from_rgb(0xFE, 0xEC, 0xEC), Color32::from_rgb(0xC0, 0x32, 0x2F)),
                    _ => (Color32::from_rgb(0xFE, 0xF3, 0xE2), Color32::from_rgb(0xB5, 0x47, 0x08)),
                };
                // sits in the free band under the badge, to the right of the arc's apex
                let ar = Rect::from_min_size(pos2(ax0, glyph_y + 28.5), vec2(ax1 - ax0, 17.0));
                cp.rect_filled(ar, CornerRadius::same(6), bg);
                let af = theme::regular(9.5);
                let shown = widgets::elide(ui, &line, &af, ar.width() - 10.0);
                widgets::text(&cp, ar.center(), Align2::CENTER_CENTER, &shown, af, fg);
            }
        }

        // observation dial: port of device_card.FlowGauge, painted from the state that sync_gauges()
        // keeps per device (eased window fractions, 650.. wait: 40 ms phase ticks, grains, ripples).
        // Geometry follows the reference layout: left of the 60*scale right slot (mini dial), below
        // the set-point row and above the telemetry row; scale = tile width / 300.
        let gscale = s;
        let slot_w = ip(60.0);
        let gauge_top = top + mtop + role_h + scale_frame_h;
        let meta_row_h = (tp(11.8) * 1.4).round();
        let gauge_rect = Rect::from_min_max(
            pos2(cr.left() + mleft, gauge_top),
            pos2(cr.right() - mright - slot_w - (4.0 * s).round(), cr.bottom() - mbottom - meta_row_h),
        );
        if let Some(g) = self.gauges.get(&snap.device_id) { g.paint(ui, &cp, gauge_rect); }
        let limit = device.map(|d| if d.full_scale > 0.0 { d.full_scale } else { d.max_setpoint }).unwrap_or(0.0);
        let value = snap.mass_flow.unwrap_or(0.0);
        let frac = if limit > 0.0 { (value / limit).clamp(0.0, 1.0) } else { 0.0 };

        // right slot: full-scale manometer (port of device_card.MiniGauge, painted from the state
        // sync_gauges keeps) and the caption hung under the dial — device_card._place_grid_right:
        // range_h = max(12, round(16*s)); mini_h = max(round(24*s), min(round(58*s), avail));
        // top = gauge bottom - range_h - mini_h - 1; caption at top + round(0.83*mini_h) + 1.
        let slot_x = cr.right() - mright - slot_w;
        let bottom = gauge_rect.bottom();
        let range_h = (16.0 * gscale).round().max(12.0);
        let avail = bottom - gauge_top - range_h - 2.0;
        let mini_h = (24.0 * gscale).round().max((58.0 * gscale).round().min(avail));
        let mini_top = bottom - range_h - mini_h - 1.0;
        let mini_rect = Rect::from_min_size(pos2(slot_x, mini_top), vec2(slot_w, mini_h));
        if let Some(m) = self.minis.get(&snap.device_id) { m.paint(&cp, mini_rect); }
        if limit > 0.0 {
            let caption = crate::ui::mini_gauge::fmt_full_scale(limit, &unit_lower);
            let cf = theme::regular(tp(9.5));
            let shown = widgets::elide(ui, &caption, &cf, slot_w);
            widgets::text(&cp, pos2(slot_x + slot_w / 2.0, mini_top + (0.83 * mini_h).round() + 1.0), Align2::CENTER_TOP, &shown, cf, Color32::from_rgb(0xB0, 0xBA, 0xC9));
        }

        // bottom telemetry row: _make_meta_row(..., outer_stretch=True) puts a stretch at BOTH ends, so the
        // whole group (temperature / pressure / velocity) is centred inside the card's content width —
        // not left-aligned under the dial (R278 user visual acceptance). Labels #667085, icons thermometer
        // #EF4444 / pressure #7C3AED / wind #3B82F6.
        let ty = cr.bottom() - mbottom - meta_row_h / 2.0;
        let tf = theme::regular(tp(11.8));
        let meta_ink = Color32::from_rgb(0x66, 0x70, 0x85);
        let isz = ip(13.0);
        let igap = (3.0 * s).round().max(1.0);
        let col_gap = (12.0 * s).round().max(4.0);
        let temp = if snap.online { format!("{} °C", fmt_num(snap.temperature, 1)) } else { "— °C".to_string() };
        let press = grid_pressure_text(snap.online, snap.pressure);
        let temp_w = widgets::text_width(ui, &temp, &tf);
        let press_w = widgets::text_width(ui, &press, &tf);
        let wind_w = widgets::text_width(ui, "—", &tf);
        let content_left = cr.left() + mleft;
        let content_w = (cr.width() - mleft - mright).max(0.0);
        let full_w = 3.0 * isz + 3.0 * igap + temp_w + press_w + wind_w + 2.0 * col_gap;
        let short_w = 2.0 * isz + 2.0 * igap + temp_w + press_w + col_gap;
        let show_wind = full_w <= content_w;
        let total_w = if show_wind { full_w } else { short_w };
        let mut tx = content_left + ((content_w - total_w) / 2.0).max(0.0);
        widgets::icon(&cp, Rect::from_min_size(pos2(tx, ty - isz / 2.0), vec2(isz, isz)), Icon::Thermometer, Color32::from_rgb(0xEF, 0x44, 0x44), 1.3);
        tx += isz + igap;
        widgets::text(&cp, pos2(tx, ty), Align2::LEFT_CENTER, &temp, tf.clone(), meta_ink);
        tx += temp_w + col_gap;
        widgets::icon(&cp, Rect::from_min_size(pos2(tx, ty - isz / 2.0), vec2(isz, isz)), Icon::Pressure, Color32::from_rgb(0x7C, 0x3A, 0xED), 1.3);
        tx += isz + igap;
        widgets::text(&cp, pos2(tx, ty), Align2::LEFT_CENTER, &press, tf.clone(), meta_ink);
        tx += press_w + col_gap;
        if show_wind {
            widgets::icon(&cp, Rect::from_min_size(pos2(tx, ty - isz / 2.0), vec2(isz, isz)), Icon::Wind, Color32::from_rgb(0x3B, 0x82, 0xF6), 1.3);
            tx += isz + igap;
            widgets::text(&cp, pos2(tx, ty), Align2::LEFT_CENTER, "—", tf.clone(), meta_ink);
        }
    // apply the inline editor outcome after all borrows of the card data ended
    let card_device_id = snap.device_id.clone();
    if sp_action.is_some() || sp_clicked {
        let typed = self.manual_edit.as_ref().map(|(_, b)| b.trim().to_string()).unwrap_or_default();
        if let Some(submit) = sp_action {
            self.end_manual_edit();
            if submit { self.submit_manual_setpoint(&card_device_id, &typed); }
        } else { self.begin_manual_edit(&card_device_id, &sp_text); }
    }
    if gas_clicked { self.gas_menu = Some(GasMenu { device_id: card_device_id.clone(), scroll: 0.0, active: None, just_opened: true }); }
    if src_drag_started { self.begin_source_drag(&card_device_id); }
    if src_drag_stopped { self.finish_source_drag(ui.ctx().pointer_interact_pos()); }
    if let Some(mpos) = src_menu_pos {
        let bound = self.state.cfg.excel.mappings.iter().any(|m| m.enabled && m.device_id == card_device_id && !m.column.trim().is_empty());
        self.source_menu = Some(SourceMenu { device_id: card_device_id.clone(), pos: mpos, bound, just_opened: true });
    }
    if src_clicked { self.toggle_source_pick(&card_device_id); }
    if gear_clicked { self.handle_action(ui.ctx(), Action::OpenDevice(device_index)); }
    // hover / edit ring over the whole card (device_card.CardBorder.paintEvent): the state ink
    // (set_tone_ink) at alpha int(235*progress), pen 1.6, rounded 9.6, inset 1.1 — painted last
    // like Qt's overlay CardBorder widget.
    crate::ui::card_ring::paint_ring(&cp, cr, rail_color, ring);
    // card_board.eventFilter for DragHandle (after the last use of the card borrows): drag start begins the
    // in-place drag, every dragged frame moves the candidate, release finishes it.
    if grip_ev.0 { self.begin_card_drag(&grip_id, grip_pos); }
    if grip_ev.1 { self.update_card_drag(ui, ui.ctx().pointer_interact_pos()); }
    if grip_ev.2 { self.finish_card_drag(); }
    }

    fn paint_device_card(&mut self, ui: &mut Ui, cr: Rect, clip: Rect, si: usize, ring: f32, pulse: Option<u8>) {
        let snap: &DeviceSnapshot = &self.state.snapshots[si];
        let device = self.state.cfg.devices.iter().find(|d| d.id == snap.device_id);
        let device_index = self.state.cfg.devices.iter().position(|d| d.id == snap.device_id).unwrap_or(si);
        let color = theme::device_color(device_index);
        let online = snap.online;
        let tol = self.state.cfg.ui_gauge_tolerance_pct;
        let cstate = device.map(|d| card_view_state(snap, d, &self.card_inputs_for(d), tol));
        // state ink (device_card.set_tone_ink): a red alarm must not sit beside a green identity rail
        let tone = if online { cstate.as_ref().map(|s| s.status_tone).unwrap_or("ok") } else { "" };
        // side bar (CardBorder._paint_link_bar): connecting → device colour with the pulse alpha;
        // offline → #CBD5E1; online → the state ink
        let rail_color = if let Some(alpha) = pulse { Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), alpha) }
            else if !online { Color32::from_rgb(0xCB, 0xD5, 0xE1) }
            else { match tone { "error" => Color32::from_rgb(0xC0, 0x32, 0x2F), "warn" => Color32::from_rgb(0xB5, 0x47, 0x08), _ => color } };
        let cp = ui.painter_at(cr.intersect(clip));
        // while the inline setpoint edit menu is open (or its closing click is pending) the card controls ignore pointers
        let card_blocked = self.setpoint_edit_ctx.blocked();
        widgets::rounded(&cp, cr, 10, SURFACE, Some(CARD_LINE));
        // side bar: grey offline, state ink online, pulsing device colour while connecting
        // R255: CardBorder._paint_link_bar QRectF(1.4, 9.0, 3.2, h - 18), radius 1.6 (same as the grid tile).
        let bar = Rect::from_min_max(pos2(cr.left() + 1.4, cr.top() + 9.0), pos2(cr.left() + 4.6, cr.bottom() - 9.0));
        cp.rect_filled(bar, CornerRadius::same(2), rail_color);
        let gas = if snap.gas.is_empty() { device.map(|d| d.gas.clone()).unwrap_or_default() } else { snap.gas.clone() };
        let name = if gas.is_empty() { device.map(|d| d.label.clone()).unwrap_or_default() } else { gas.clone() };
        let right = cr.right();
        // glyph + name
        let glyph_y = cr.top() + 28.0;
        // R260: Python role_emoji is 23×25 at the list root margin (11,16); gasButton font-size 17px weight 700.
        widgets::device_glyph(&cp, Rect::from_min_size(pos2(cr.left() + 11.0, glyph_y - 12.5), vec2(23.0, 25.0)), &name, color);
        let name_font = theme::semibold(17.0);
        let name_w = widgets::text_width(ui, &name, &name_font);
        // device_card.gas_button (QToolButton#gasButton, InstantPopup): gas glyph + name + chevron; hover
        // text #316CF4, pointing-hand cursor, tooltip 选择气体; click opens the gas menu.
        let gas_btn = Rect::from_min_max(pos2(cr.left() + 11.0, glyph_y - 14.0), pos2(cr.left() + 37.0 + name_w + 16.0, glyph_y + 14.0));
        let gas_resp = ui.interact(gas_btn, ui.id().with(("card_gas", snap.device_id.as_str())), Sense::click());
        let gas_hovered = gas_resp.hovered() && !card_blocked;
        if gas_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let gas_ink = if gas_hovered { Color32::from_rgb(0x31, 0x6C, 0xF4) } else { INK };
        widgets::text(&cp, pos2(cr.left() + 37.0, glyph_y), Align2::LEFT_CENTER, &name, name_font, gas_ink);
        widgets::icon(&cp, Rect::from_min_size(pos2(cr.left() + 37.0 + name_w + 3.0, glyph_y + 1.0), vec2(8.0, 8.0)), Icon::ChevronDown, if gas_hovered { Color32::from_rgb(0x31, 0x6C, 0xF4) } else { Color32::from_rgb(0x8A, 0x94, 0xA6) }, 1.3);
        let gas_clicked = if card_blocked { false } else { gas_resp.on_hover_text("选择气体").clicked() };
        self.last_gas_rects.push((snap.device_id.clone(), gas_btn));
        // identity text
        // identity text
        let detail = device.map(|d| nameplate_detail(&d.label, &d.gas)).filter(|s| !s.is_empty()).unwrap_or_else(|| {
            device.map(|d| d.unit.clone()).unwrap_or_else(|| snap.unit_label.clone())
        });
        let identity = format!("Unit {} · {}", snap.unit_id, detail);
        let id_font = theme::regular(11.0);
        let id_x = cr.left() + 37.0 + name_w + 16.0;
        // online telemetry is laid out right-to-left so long values never collide with the icons
        // _make_meta_row(11.8, 12, ...) → meta_font round(11.8)=12 px, labels #667085.
        let tf = theme::regular(12.0);
        let meta_ink = Color32::from_rgb(0x66, 0x70, 0x85);
        let temp = format!("{} °C", fmt_num(snap.temperature, 1));
        let press = list_pressure_text(snap.pressure);
        let tw = widgets::text_width(ui, &temp, &tf);
        let pw = widgets::text_width(ui, &press, &tf);
        let press_x = right - 124.0 - pw;
        let press_icon_x = press_x - 20.0;
        let temp_x = press_icon_x - 10.0 - tw;
        let temp_icon_x = temp_x - 20.0;
        // online status pill (告警 / 异常 / 重连中): errors and anomalies only, the healthy tone stays quiet
        let badge = cstate.as_ref().and_then(online_badge);
        let badge_w = badge.as_ref().map(|b| (widgets::text_width(ui, &b.0, &theme::semibold(9.5)) + 14.0).max(34.0)).unwrap_or(0.0);
        let id_limit = if online {
            if badge.is_some() { (temp_icon_x - 12.0 - badge_w).min(right - 250.0) } else { temp_icon_x - 10.0 }
        } else { right - 250.0 };
        let id_max = id_limit - id_x;
        if id_max > 20.0 {
            let id_text = widgets::elide(ui, &identity, &id_font, id_max);
            widgets::text(&cp, pos2(id_x, glyph_y + 1.5), Align2::LEFT_CENTER, &id_text, id_font, SUBTLE);
        }
        let icon_y = glyph_y - 7.0;
        let ic = |x: f32| Rect::from_min_size(pos2(x, icon_y), vec2(14.0, 14.0));
        let dash = |x: f32| cp.line_segment([pos2(x, glyph_y), pos2(x + 12.0, glyph_y)], Stroke::new(1.6, Color32::from_rgb(0xA8, 0xB2, 0xC0)));
        // device_card.settings_btn (QToolButton#cardAction): the gear opens this device's settings dialog;
        // 20x20 hit area, radius 5, hover #F2F4F7, pressed #E9EEF5, pointing-hand cursor, tooltip
        // 设备设置（这台流量计）; drawn before the icons so the glyph sits on top of the hover fill.
        // R291 (#6): list actions row = three 20×20 boxes, spacing 2, right margin 11:
        // grip [right−31, right−11], source [right−53, right−33], gear [right−75, right−55]; icons 15×15.
        let gear_rect = Rect::from_min_size(pos2(right - 11.0 - 64.0, glyph_y - 10.0), vec2(20.0, 20.0));
        let gear_icon = Rect::from_center_size(gear_rect.center(), vec2(15.0, 15.0));
        let gear_resp = ui.interact(gear_rect, ui.id().with(("card_gear", snap.device_id.as_str())), Sense::click());
        let gear_hovered = gear_resp.hovered() && !card_blocked;
        let gear_pressed = gear_resp.is_pointer_button_down_on() && !card_blocked;
        if gear_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if gear_hovered || gear_pressed {
            cp.rect_filled(gear_rect, CornerRadius::same(5), if gear_pressed { Color32::from_rgb(0xE9, 0xEE, 0xF5) } else { Color32::from_rgb(0xF2, 0xF4, 0xF7) });
        }
        let gear_resp = if card_blocked { gear_resp } else { gear_resp.on_hover_text("设备设置（这台流量计）") };
        let gear_clicked = gear_resp.clicked() && !card_blocked;
        // device_card.source_btn (SourceButton → QToolButton#sourceButton, checkable, 20x20, radius 5,
        // pointing hand): a click toggles the source-column pick mode for this card. Checked (picking):
        // fill #EFF4FF and the icon takes the device colour; at rest #667085. Hover #EFF4FF, pressed
        // #E0EAFF. Tooltip 选择来源列（可拖到表格列上直接关联）, or 点击表头选择来源；Esc 取消 while picking.
        // Drawn before the icon branches so the glyph sits on top of the fill.
        let src_rect = Rect::from_min_size(pos2(right - 11.0 - 42.0, glyph_y - 10.0), vec2(20.0, 20.0));
        let src_icon = Rect::from_center_size(src_rect.center(), vec2(15.0, 15.0));
        // SourceButton also supports press-and-drag onto the table: Sense::click_and_drag; a drag past the egui
        // threshold starts the pick (drag_started), the pointer column is highlighted while dragging and the
        // release over the header band / rows binds (drag_stopped → finish_source_drag). Right-click opens the
        // context menu (device_card._source_menu).
        let src_resp = ui.interact(src_rect, ui.id().with(("card_source", snap.device_id.as_str())), Sense::click_and_drag());
        let src_dragging = src_resp.dragged() && !card_blocked;
        let src_drag_started = src_resp.drag_started() && !card_blocked;
        let src_drag_stopped = src_resp.drag_stopped() && !card_blocked;
        let src_menu_pos = if src_resp.secondary_clicked() && !card_blocked { ui.ctx().pointer_interact_pos() } else { None };
        let src_hovered = src_resp.hovered() && !card_blocked;
        let src_pressed = src_resp.is_pointer_button_down_on() && !card_blocked;
        let src_active = self.source_pick.as_deref() == Some(snap.device_id.as_str());
        if src_dragging { ui.ctx().set_cursor_icon(CursorIcon::Crosshair); }
        else if src_hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if src_pressed {
            cp.rect_filled(src_rect, CornerRadius::same(5), Color32::from_rgb(0xE0, 0xEA, 0xFF));
        } else if src_hovered || src_active {
            cp.rect_filled(src_rect, CornerRadius::same(5), Color32::from_rgb(0xEF, 0xF4, 0xFF));
        }
        let src_resp = if card_blocked { src_resp } else { src_resp.on_hover_text(if src_active { "点击表头选择来源；Esc 取消" } else { "选择来源列（可拖到表格列上直接关联）" }) };
        let src_clicked = src_resp.clicked() && !card_blocked;
        widgets::icon(&cp, src_icon, Icon::SourceBars, if src_active { color } else { Color32::from_rgb(0x66, 0x70, 0x85) }, 1.5);
        self.last_source_rects.push((snap.device_id.clone(), src_rect));
        if online {
            widgets::icon(&cp, ic(temp_icon_x), Icon::Thermometer, Color32::from_rgb(0xEF, 0x44, 0x44), 1.5);
            widgets::text(&cp, pos2(temp_x, glyph_y), Align2::LEFT_CENTER, &temp, tf.clone(), meta_ink);
            widgets::icon(&cp, ic(press_icon_x), Icon::Pressure, Color32::from_rgb(0x7C, 0x3A, 0xED), 1.5);
            widgets::text(&cp, pos2(press_x, glyph_y), Align2::LEFT_CENTER, &press, tf.clone(), meta_ink);
            widgets::icon(&cp, ic(right - 112.0), Icon::Wind, Color32::from_rgb(0x3B, 0x82, 0xF6), 1.5);
            dash(right - 92.0);
            widgets::icon(&cp, gear_icon, Icon::Gear, MUTED_TEXT, 1.5);
            if let Some((text, bg, fg)) = &badge {
                let br = Rect::from_min_size(pos2(temp_icon_x - 12.0 - badge_w, glyph_y - 10.0), vec2(badge_w, 20.0));
                cp.rect_filled(br, CornerRadius::same(7), *bg);
                widgets::text(&cp, br.center(), Align2::CENTER_CENTER, text, theme::semibold(9.5), *fg);
            }
        } else {
            let pill = if self.state.read_only { ("只读", INFO_BG, ACCENT_TEXT) } else { ("离线", MUTED_BG, MUTED_TEXT) };
            let br = Rect::from_min_size(pos2(right - 238.0, glyph_y - 10.0), vec2(40.0, 20.0));
            widgets::pill(&cp, br, pill.1, None);
            widgets::text(&cp, br.center(), Align2::CENTER_CENTER, pill.0, theme::regular(10.5), pill.2);
            widgets::icon(&cp, ic(right - 190.0), Icon::Thermometer, Color32::from_rgb(0xEF, 0x44, 0x44), 1.5);
            dash(right - 170.0);
            widgets::icon(&cp, ic(right - 157.0), Icon::Pressure, Color32::from_rgb(0x7C, 0x3A, 0xED), 1.5);
            dash(right - 137.0);
            widgets::icon(&cp, ic(right - 112.0), Icon::Wind, Color32::from_rgb(0x3B, 0x82, 0xF6), 1.5);
            dash(right - 92.0);
            widgets::icon(&cp, gear_icon, Icon::Gear, MUTED_TEXT, 1.5);
        }
        // right-most: device_card.drag_handle (DragHandle, 18×18 six-dot grip; list right margin 11 px)
        let grip = Self::card_drag_grip(ui, &cp, cr, glyph_y, snap.device_id.as_str(), false);
        self.last_drag_handle_rects.push((snap.device_id.clone(), grip.rect));
        let grip_id = snap.device_id.clone();
        // the drag origin is the press position (egui reports drag_started once the pointer has moved past
        // its click/drag threshold; the follow offset must start from where the button went down).
        let grip_pos = ui.input(|i| i.pointer.press_origin()).or(ui.ctx().pointer_interact_pos());
        let grip_ev = (grip.drag_started, grip.dragged, grip.drag_stopped);

        // labels row: QLabel#cardLabel { color: #667085; font-size: 10.4px; }
        let lf = theme::regular(10.4);
        let label_ink = Color32::from_rgb(0x66, 0x70, 0x85);
        let l_y = cr.top() + 57.5;
        let unit = device.map(|d| d.unit.clone()).unwrap_or_else(|| snap.unit_label.clone()).to_lowercase();
        // R263: device_card._build_list root margins are (11, 16, 11, 4) and body spacing is 12 px, so both text
        // columns start at the card left + 11 px (the old code drew them at +23) and the setpoint column follows the
        // value column's natural width + 12 px (no 110 px floor; measured Python: 设定流量 at rel≈121 for "0.000",
        // closer for offline "—"). value column width = max(label width, reading + 4 + unit).
        let col_x = cr.left() + 11.0;
        let actual_unit_font = theme::regular(11.2);
        let sp_unit_font = theme::regular(9.5);
        let unit_w = widgets::text_width(ui, &unit, &actual_unit_font);
        let label_w = widgets::text_width(ui, "实际流量", &lf);
        widgets::text(&cp, pos2(col_x, l_y), Align2::LEFT_CENTER, "实际流量", lf.clone(), label_ink);
        let v_y = cr.top() + 79.0;
        // values shared with the action tail below (offline cards never open the inline editor: sp_action
        // stays None and sp_clicked false there)
        let decimals = device.map(|d| d.decimals.max(0) as usize).unwrap_or(3).min(3);
        let setpoint = fmt_num(snap.setpoint, decimals);
        let mut sp_action: Option<bool> = None; // Some(true) submit, Some(false) cancel
        let mut sp_clicked = false;
        if !online {
            // R260: actual 22px weight 600 mono (#9AA6B8 muted dash), setpoint 15.5px weight 600 mono;
            // actual unit 11.2px #667085, setpoint unit 9.5px #98A2B3 (device_card._build_list).
            let vf = theme::mono(22.0);
            let sf0 = theme::mono(15.5);
            let vw = widgets::text_width(ui, "—", &vf);
            let sw0 = widgets::text_width(ui, "—", &sf0);
            let set_x = col_x + label_w.max(vw + 4.0 + unit_w) + 12.0;
            widgets::text(&cp, pos2(set_x, l_y), Align2::LEFT_CENTER, "设定流量", lf.clone(), label_ink);
            // R280: the empty-trend words 等待数据 belong to the FlowTrendChart only (Python trend.py:134 —
            // the only 等待数据 in the reference). A second copy drawn here at right−230 overlapped the
            // chart's own placeholder ("等待数据" doubled, see ui_main_disconnected.png before R280).
            widgets::text_thick(&cp, pos2(col_x, v_y), Align2::LEFT_CENTER, "—", vf.clone(), Color32::from_rgb(0x9A, 0xA6, 0xB8));
            widgets::text_thick(&cp, pos2(set_x, v_y), Align2::LEFT_CENTER, "—", sf0, Color32::from_rgb(0x9A, 0xA6, 0xB8));
            widgets::text(&cp, pos2(col_x + vw + 4.0, v_y + 2.0), Align2::LEFT_CENTER, &unit, actual_unit_font.clone(), meta_ink);
            widgets::text(&cp, pos2(set_x + sw0 + 4.0, v_y + 2.0), Align2::LEFT_CENTER, &unit, sp_unit_font.clone(), SUBTLE);
        } else {
        // online body; the offline branch above paints its placeholder values and falls through to the
        // shared action tail below — exactly like the Python card, whose header buttons and drag grip stay
        // live on offline cards (this early return used to swallow gear / source / grip / gas input offline).
        let actual = fmt_num(snap.mass_flow, decimals);
        // reading colour: device colour when on target, dimmed when deviating, red when alarming
        // (device_card._flow_visual); the set-point follows the card tone (set_tone_ink on the editor)
        let fv = flow_visual(snap.mass_flow, snap.setpoint, device.map(|d| d.full_scale).unwrap_or(0.0), tol, color);
        let sp_ink = match tone { "error" => Color32::from_rgb(0xC0, 0x32, 0x2F), "warn" => Color32::from_rgb(0xB5, 0x47, 0x08), "muted" => Color32::from_rgb(0x98, 0xA2, 0xB3), _ => INK };
        // R260: device_card._build_list — actual QLabel 22px weight 600 monospace; unit 11.2px #667085;
        // setpoint_box input 15.5px weight 600 monospace (CardMetrics.setpoint_font; list cards stay at s=1.0);
        // setpoint unit button 9.5px #98A2B3. (egui has no embolden tweak → widgets::text_thick.)
        let af = theme::mono(22.0);
        widgets::text_thick(&cp, pos2(col_x, v_y), Align2::LEFT_CENTER, &actual, af.clone(), fv.color);
        let aw = widgets::text_width(ui, &actual, &af);
        widgets::text(&cp, pos2(col_x + aw + 4.0, v_y + 2.0), Align2::LEFT_CENTER, &unit, actual_unit_font.clone(), meta_ink);
        // value column natural width = max(label, reading + 4 + unit); setpoint column = +12 px body spacing
        let set_x = col_x + label_w.max(aw + 4.0 + unit_w) + 12.0;
        widgets::text(&cp, pos2(set_x, l_y), Align2::LEFT_CENTER, "设定流量", lf.clone(), label_ink);
        let sf = theme::mono(15.5);
        let sw = widgets::text_width(ui, &setpoint, &sf);
        // Inline manual setpoint editor (device_card.SetpointEditor / SetpointInput in plain mode):
        // the number itself is the line edit — transparent, no border, semibold ink in the card tone;
        // Enter confirms (_submit → returnPressed), Esc cancels (_cancel); a click on the number starts.
        let editing_here = self.manual_edit.as_ref().map(|(id, _)| id == &snap.device_id).unwrap_or(false);
        if editing_here {
            let er = Rect::from_min_size(pos2(set_x - 2.0, v_y - 9.0), vec2(widgets::text_width(ui, "0.0000", &sf).max(sw) + 14.0, 22.0));
            let te_id = ui.id().with(("manual_setpoint", snap.device_id.as_str()));
            if let Some((_, buf)) = self.manual_edit.as_mut() {
                // SetpointInput keeps QLineEdit's default context menu (part 92), shared EditCtxState helpers.
                clipboard_mirror_scan(ui, &mut self.clipboard_has_text);
                let was_blocked = self.setpoint_edit_ctx.blocked();
                let others = self.log_edit_ctx.blocked() || self.dev_edit_ctx.blocked() || self.cell_edit_ctx.blocked() || self.dialog_state.help_edit_ctx.blocked();
                let fr = edit_ctx_before_text(ui, &mut self.setpoint_edit_ctx, te_id, er, buf, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others);
                // SetpointInput focus style: selection-background-color #2F6FED; selection text #FFFFFF
                let resp = ui.scope(|ui| {
                    ui.visuals_mut().selection.bg_fill = Color32::from_rgb(0x2F, 0x6F, 0xED);
                    ui.visuals_mut().selection.stroke = egui::Stroke::new(1.0, Color32::WHITE);
                    ui.put(er, egui::TextEdit::singleline(buf).id(te_id).frame(egui::Frame::new().fill(Color32::TRANSPARENT)).font(sf.clone()).text_color(sp_ink).margin(egui::Margin::symmetric(2, 2)))
                }).inner;
                edit_ctx_after_text_input(ui, &mut self.setpoint_edit_ctx, te_id, er, buf.as_str(), fr.pending_cursor, fr.refocus);
                if self.manual_focus_pending {
                    resp.request_focus();
                    // device_card._set_manual_editing: input.selectAll() when the editor takes focus so
                    // the operator can type over the whole number (egui keeps the selection in TextEditState).
                    let mut ts = egui::text_edit::TextEditState::load(ui.ctx(), te_id).unwrap_or_default();
                    // a new manual edit starts like a fresh QLineEdit (Qt's set_value/_cancel call setText, which clears
                    // the undo/redo history): drop the previous session's Undoer so Undo/Redo start disabled
                    ts.clear_undoer();
                    let n = buf.chars().count();
                    ts.cursor.set_char_range(Some(egui::text::CCursorRange::two(egui::text::CCursor::new(0), egui::text::CCursor::new(n))));
                    ts.store(ui.ctx(), te_id);
                    self.manual_focus_pending = false;
                }
                let popup_holds = was_blocked || self.setpoint_edit_ctx.menu.is_some();
                if !popup_holds {
                    if ui.input(|i| i.key_pressed(egui::Key::Escape)) { sp_action = Some(false); }
                    else if resp.lost_focus() { sp_action = Some(ui.input(|i| i.key_pressed(egui::Key::Enter))); }
                }
                edit_ctx_paint(ui, &mut self.setpoint_edit_ctx, te_id, buf.as_str(), self.clipboard_has_text);
            }
            // the unit stays beside the number while editing
            widgets::text(&cp, pos2(set_x + sw + 4.0, v_y + 2.0), Align2::LEFT_CENTER, &unit, sp_unit_font.clone(), SUBTLE);
        } else {
            widgets::text_thick(&cp, pos2(set_x, v_y), Align2::LEFT_CENTER, &setpoint, sf.clone(), sp_ink);
            widgets::text(&cp, pos2(set_x + sw + 4.0, v_y + 2.0), Align2::LEFT_CENTER, &unit, sp_unit_font.clone(), SUBTLE);
            if snap.online && self.manual_setpoint_enabled() {
                let hit = Rect::from_min_size(pos2(set_x - 2.0, v_y - 9.0), vec2(sw + 6.0, 22.0));
                let resp = ui.interact(hit, ui.id().with(("sp_hit", snap.device_id.as_str())), Sense::click());
                if resp.hovered() && !card_blocked { ui.ctx().set_cursor_icon(CursorIcon::Text); }
                // SetpointEditor tooltip: 设定值（{unit}）· Enter 确认, or 连接后可手动设定 when disabled
                let tip = if self.manual_setpoint_enabled() { format!("设定值（{}）· Enter 确认", device.map(|d| d.unit.clone()).unwrap_or_else(|| unit.to_uppercase())) } else { "连接后可手动设定".to_string() };
                let resp = if card_blocked { resp } else { resp.on_hover_text(tip) };
                if resp.clicked() && !card_blocked { sp_clicked = true; }
            }
        }
        // reserved bottom strip (only on cards that grew for it): the derived physics line of a
        // flowing meter — blue pill when consistent, amber pill when the ratio disagrees.
        if cr.height() > 113.0 + STRIP_EXTRA_H * 0.5 {
            if let Some((hint, tone)) = device.and_then(|d| card_strip_with_tolerance(snap, d, &self.card_inputs_for(d), tol)) {
                let rect_strip = Rect::from_min_size(pos2(cr.left() + 16.0, cr.top() + 108.0), vec2(cr.width() - 32.0, 18.0));
                let (bg, fg) = match tone {
                    StripTone::Error => (Color32::from_rgb(0xFE, 0xEC, 0xEC), Color32::from_rgb(0xC0, 0x32, 0x2F)),
                    StripTone::Warn => (Color32::from_rgb(0xFE, 0xF3, 0xE2), Color32::from_rgb(0xB5, 0x47, 0x08)),
                    StripTone::Info => (Color32::from_rgb(0xEE, 0xF4, 0xFF), ACCENT),
                };
                cp.rect_filled(rect_strip, CornerRadius::same(6), bg);
                let f = theme::regular(10.5);
                let shown = widgets::elide(ui, &hint, &f, (rect_strip.width() - 16.0).max(20.0));
                widgets::text(&cp, pos2(rect_strip.left() + 8.0, rect_strip.center().y), Align2::LEFT_CENTER, &shown, f, fg);
            }
        }
        } // end online body
        // device_card._build_list: the FlowTrendChart sits on the lower-right of the list card (Python adds the
        // trend widget to the list body only; the grid layout hides it and keeps its dial). Geometry probed on the
        // reference (599×116 card): chart x = right−340, y = top+43, width 328 (right edge right−12), bottom
        // 24 px above the card bottom → 49 px tall. Drawn for online AND offline cards: an offline card with a
        // history still shows its last trace plus the gap, only an empty / data-less history shows words.
        let trend_w = cr.width() - 352.0;
        if trend_w >= 4.0 {
            // R298 (#9): the trend chart keeps its Python geometry relative to the card TOP (y = top+43, 46 px
            // tall → bottom top+89). It used to anchor its bottom to cr.bottom()−24: when the reserved bottom strip
            // appeared the card grew by STRIP_EXTRA_H and the chart was stretched 46→70 px down into the strip
            // (y=108..126), overlapping the alert line. Pinning the bottom keeps the plot unchanged on alarm.
            let trend_rect = Rect::from_min_max(pos2(cr.right() - 340.0, cr.top() + 43.0), pos2(cr.right() - 12.0, cr.top() + 89.0));
            let window_s = self.state.cfg.ui_trend_window_s;
            let points: &[crate::ui::trend::TrendPoint] = match self.state.trend_history.get_mut(&snap.device_id) {
                Some(h) => h.make_contiguous(),
                None => &[],
            };
            crate::ui::trend::paint(&cp, trend_rect, points, color, false, window_s);
            // FlowTrendChart.setToolTip: 「实际流量实线 · 设定流量虚线 · 最近 60 秒」 (hover only; clicks pass through).
            let tip = ui.interact(trend_rect, ui.id().with(("card_trend", snap.device_id.as_str())), Sense::hover());
            if !card_blocked { let _ = tip.on_hover_text(crate::ui::trend::TOOLTIP); }
        }
    // hover / edit ring over the whole card (device_card.CardBorder.paintEvent): the state ink
    // (set_tone_ink) at alpha int(235*progress), pen 1.6, rounded 9.6, inset 1.1 — painted last
    // like Qt's overlay CardBorder widget.
    // apply the inline editor outcome after all borrows of the card data ended
    let card_device_id = snap.device_id.clone();
    if sp_action.is_some() || sp_clicked {
        let typed = self.manual_edit.as_ref().map(|(_, b)| b.trim().to_string()).unwrap_or_default();
        if let Some(submit) = sp_action {
            self.end_manual_edit();
            if submit { self.submit_manual_setpoint(&card_device_id, &typed); }
        } else { self.begin_manual_edit(&card_device_id, &setpoint); }
    }
    if gas_clicked { self.gas_menu = Some(GasMenu { device_id: card_device_id.clone(), scroll: 0.0, active: None, just_opened: true }); }
    if src_drag_started { self.begin_source_drag(&card_device_id); }
    if src_drag_stopped { self.finish_source_drag(ui.ctx().pointer_interact_pos()); }
    if let Some(mpos) = src_menu_pos {
        let bound = self.state.cfg.excel.mappings.iter().any(|m| m.enabled && m.device_id == card_device_id && !m.column.trim().is_empty());
        self.source_menu = Some(SourceMenu { device_id: card_device_id.clone(), pos: mpos, bound, just_opened: true });
    }
    if src_clicked { self.toggle_source_pick(&card_device_id); }
    if gear_clicked { self.handle_action(ui.ctx(), Action::OpenDevice(device_index)); }
    crate::ui::card_ring::paint_ring(&cp, cr, rail_color, ring);
    if grip_ev.0 { self.begin_card_drag(&grip_id, grip_pos); }
    if grip_ev.1 { self.update_card_drag(ui, ui.ctx().pointer_interact_pos()); }
    if grip_ev.2 { self.finish_card_drag(); }
    }

    // ================================================================ status strip
    fn paint_status(&mut self, ui: &Ui, rect: Rect) {
        let p = ui.painter_at(rect);
        let cy = rect.center().y;
        let mut x = rect.left() + 18.0;
        // Health glyph (15px box, centred like the reference footer). Python's set_health only
        // recolours it while the UI itself owns the link (daemon_state == local): ok → green
        // check_circle #12B76A, warn → amber warning #B54708, error → red error #F04438. While
        // alicatd is in charge the daemon glyph shows: healthy green tick, degraded amber pulse
        // (static amber here), down red disc with a white cross #D92D20.
        use crate::ui::state::{LinkState, DAEMON_BLINK_MS, daemon_degraded_amber};
        let link = self.state.link_state();
        // Python StatusStrip.set_daemon_state: entering "degraded" restarts the 650 ms timer
        // with _daemon_blink = False (first frame red); leaving degraded stops it.
        if link == LinkState::Degraded && self.blink_link != Some(LinkState::Degraded) {
            self.blink_start = std::time::Instant::now();
        }
        self.blink_link = Some(link);
        let (icon, icon_color) = match link {
            LinkState::Local => match self.state.headline_tone() {
                "error" => (Icon::ErrorCircle, Color32::from_rgb(0xF0, 0x44, 0x38)),
                "warn" => (Icon::Warning, Color32::from_rgb(0xB5, 0x47, 0x08)),
                _ => (Icon::CheckCircle, Color32::from_rgb(0x12, 0xB7, 0x6A)),
            },
            LinkState::Healthy => (Icon::CheckCircle, Color32::from_rgb(0x12, 0xB7, 0x6A)),
            LinkState::Degraded => {
                // _blink_daemon: 650 ms QTimer toggles _daemon_blink; _paint_daemon fills a plain
                // 15 px disc with "#F79009" while blinking and "#D92D20" otherwise.
                let elapsed = self.blink_override_ms.unwrap_or_else(|| self.blink_start.elapsed().as_millis() as u64);
                let wait = DAEMON_BLINK_MS - (elapsed % DAEMON_BLINK_MS);
                ui.ctx().request_repaint_after(std::time::Duration::from_millis(wait));
                if daemon_degraded_amber(elapsed) {
                    (Icon::PulseDisc, Color32::from_rgb(0xF7, 0x90, 0x09))
                } else {
                    (Icon::PulseDisc, Color32::from_rgb(0xD9, 0x2D, 0x20))
                }
            }
            LinkState::Down => (Icon::ErrorCircle, Color32::from_rgb(0xD9, 0x2D, 0x20)),
        };
        let r = Rect::from_center_size(pos2(x + 7.5, cy), vec2(15.0, 15.0));
        widgets::icon(&p, r, icon, icon_color, 1.8);
        x += 23.0;
        // Condition title (port of main_window._update_header / QLabel#statusStrong: 11px bold,
        // #15233A): "尚未加载工况" or "当前工况 #n/N". It stays visible next to the meta chips —
        // the live reference footer shows icon + title + chips in one row.
        const TITLE_INK: Color32 = Color32::from_rgb(0x15, 0x23, 0x3A);
        let title = self.state.condition_title();
        let tf = theme::semibold(11.0);
        widgets::text(&p, pos2(x, cy), Align2::LEFT_CENTER, &title, tf.clone(), TITLE_INK);
        x += widgets::text_width(ui, &title, &tf) + 8.0;
        // Meta chips of the current condition (port of StatusStrip.set_meta_fields): one tinted
        // rounded chip per source field, palette cycled by order; the Sheet chip carries only its
        // value. No separate pressure text and no experiment clock: Python shows neither.
        let chips = self.state.condition_meta_fields();
        const CHIPS: [(Color32, Color32); 5] = [
            (Color32::from_rgb(0xEA, 0xF2, 0xFF), Color32::from_rgb(0x17, 0x5C, 0xD3)),
            (Color32::from_rgb(0xEC, 0xFD, 0xF3), Color32::from_rgb(0x06, 0x76, 0x47)),
            (Color32::from_rgb(0xF4, 0xF3, 0xFF), Color32::from_rgb(0x59, 0x25, 0xDC)),
            (Color32::from_rgb(0xFF, 0xF6, 0xED), Color32::from_rgb(0xB5, 0x47, 0x08)),
            (Color32::from_rgb(0xFD, 0xF2, 0xFA), Color32::from_rgb(0xC1, 0x15, 0x74)),
        ];
        let cf = theme::semibold(10.5);
        let mut right_edge = x - 8.0; // right edge of the title (x advanced by title width + 8)
        for (order, (label, value)) in chips.iter().enumerate() {
            let text = if label.is_empty() || label.eq_ignore_ascii_case("sheet") { value.clone() } else { format!("{label} {value}") };
            let (bg, fg) = CHIPS[order % CHIPS.len()];
            let tw = widgets::text_width(ui, &text, &cf);
            // reference chip: 20px tall, radius 6, 8px side padding (measured 81×20 / 134×20);
            // 8px after the title, 6px between chips
            let left = right_edge + if order == 0 { 8.0 } else { 6.0 };
            let chip = Rect::from_min_size(pos2(left, cy - 10.0), vec2(tw + 16.0, 20.0));
            p.rect_filled(chip, CornerRadius::same(6), bg);
            widgets::text(&p, pos2(chip.left() + 8.0, cy), Align2::LEFT_CENTER, &text, cf.clone(), fg);
            right_edge = chip.right();
        }
        // Read-only safety pill (port of StatusStrip.set_safety / QLabel#statusSafetyPill):
        // shown after the meta chips while read-only mode is on — bg #FEF3E2, text #B54708,
        // radius 9, padding 3px 9px, 10px semibold; reference box 44×20 with a 8-9px gap.
        if self.state.read_only {
            let pf = theme::semibold(10.0);
            let text = "只读";
            let tw = widgets::text_width(ui, text, &pf);
            let pill = Rect::from_min_size(pos2(right_edge + 8.0, cy - 10.0), vec2(tw + 18.0, 20.0));
            p.rect_filled(pill, CornerRadius::same(9), Color32::from_rgb(0xFE, 0xF3, 0xE2));
            widgets::text(&p, pos2(pill.left() + 9.0, cy), Align2::LEFT_CENTER, text, pf, Color32::from_rgb(0xB5, 0x47, 0x08));
        }

        // right side metrics (right-to-left)
        let mut rx = rect.right() - 16.0;
        let mf = theme::regular(11.0);
        let mtext = MUTED_TEXT;
        // memory with bar (real process working set)
        let mem_mb = alicat_core::memory::current_working_set_mb();
        let mem_text = alicat_core::memory::format_mb(mem_mb);
        // R308 (#3 user review): reserve a FIXED-width slot for the memory readout. Before, rx advanced by the
        // live text width, so whenever the number of digits changed the bar and every metric to its left shifted
        // (the whole right end of the status bar jittered on each 100→1000 MB transition). Right-aligned inside a
        // constant slot → only the digits change, nothing else moves.
        let mem_slot = widgets::text_width(ui, "9999 MB", &mf).max(widgets::text_width(ui, &mem_text, &mf));
        widgets::text(&p, pos2(rx, cy), Align2::RIGHT_CENTER, &mem_text, mf.clone(), mtext);
        rx -= mem_slot + 7.0;
        let bar_r = Rect::from_min_size(pos2(rx - 28.0, cy - 2.0), vec2(28.0, 4.0));
        p.rect_filled(bar_r, CornerRadius::same(2), LINE);
        let frac = alicat_core::memory::memory_fraction(mem_mb);
        if frac > 0.0 { p.rect_filled(Rect::from_min_size(bar_r.min, vec2(bar_r.width() * frac, 4.0)), CornerRadius::same(2), SUCCESS); }
        rx -= 36.0;
        widgets::icon(&p, Rect::from_min_size(pos2(rx - 12.0, cy - 7.0), vec2(14.0, 14.0)), Icon::Memory, Color32::from_rgb(0x12, 0x9B, 0x4F), 1.4);
        rx -= 26.0;
        let poll_text = self.state.poll_interval_label();
        let exp_text = self.state.stats_summary();
        let cur_text = self.state.hold_status_label();
        let (apply_text, skew_text) = self.state.apply_status_labels();
        let metrics: [(&str, Icon, Color32); 5] = [
            (poll_text.as_str(), Icon::Refresh, ACCENT),
            (skew_text.as_str(), Icon::Bolt, Color32::from_rgb(0xE0, 0x6B, 0x1F)),
            (apply_text.as_str(), Icon::Copy, Color32::from_rgb(0xE0, 0x6B, 0x1F)),
            (exp_text.as_str(), Icon::Pulse, Color32::from_rgb(0x0E, 0x93, 0x84)),
            (cur_text.as_str(), Icon::CircleDot, Color32::from_rgb(0x7C, 0x3A, 0xED)),
        ];
        for (i, (text, icon, color)) in metrics.iter().enumerate() {
            let tw = widgets::text_width(ui, text, &mf);
            widgets::text(&p, pos2(rx, cy), Align2::RIGHT_CENTER, text, mf.clone(), mtext);
            let ix = rx - tw - 18.0;
            widgets::icon(&p, Rect::from_min_size(pos2(ix, cy - 7.0), vec2(14.0, 14.0)), *icon, *color, 1.5);
            rx = ix - if i < 4 { 14.0 } else { 0.0 };
        }
    }
}

/// Render the view offscreen through the same egui/wgpu path used by the snapshot tests.
/// Used by --snapshot / --screenshot / --ui-smoke (no desktop window is opened).
pub fn render_offscreen(view: MainView, width: f32, height: f32) -> Result<image::RgbaImage, String> {
    Ok(render_offscreen_with_layout(view, width, height)?.0)
}

/// Offscreen render with the pointer resting at `pointer` (so hover states are painted), returning
/// the image and the layout of the last frame. `None` renders without a pointer, like
/// render_offscreen_with_layout. Used by the hover-state tests.
pub fn render_offscreen_at_pointer(view: MainView, width: f32, height: f32, pointer: Option<(f32, f32)>) -> Result<(image::RgbaImage, MainLayout), String> {
    let mut harness: egui_kittest::Harness<MainView> = egui_kittest::Harness::builder()
        .wgpu()
        .with_size(egui::vec2(width, height))
        .with_max_steps(8)
        .with_accessibility_check(false)
        .build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harness.step();
    harness.step();
    if let Some((x, y)) = pointer {
        harness.event(egui::Event::PointerMoved(egui::pos2(x, y)));
        harness.step();
        harness.step();
    }
    let layout = harness.state().last_layout;
    let image = harness.render()?;
    Ok((image, layout))
}

/// Like render_offscreen, but also returns the geometry painted on the last frame
/// (layout invariants at arbitrary window sizes).
pub fn render_offscreen_with_layout(view: MainView, width: f32, height: f32) -> Result<(image::RgbaImage, MainLayout), String> {
    let mut harness: egui_kittest::Harness<MainView> = egui_kittest::Harness::builder()
        .wgpu()
        .with_size(egui::vec2(width, height))
        .with_max_steps(8)
        .with_accessibility_check(false)
        .build_ui_state(|ui, view: &mut MainView| { view.paint(ui); }, view);
    harness.step();
    harness.step();
    let layout = harness.state().last_layout;
    let image = harness.render()?;
    Ok((image, layout))
}

impl MainView {
    /// Windows chrome from the Python reference: `force_taskbar_icon` (taskbar_icon.py) installs the
    /// exe's own large/small icon as the window icon AND the window-class icon (WM_SETICON +
    /// SetClassLongPtrW), `disable_transitions` (win_anim.py) switches the DWM open/close animation
    /// off. Python calls force_taskbar_icon when the window is built and again in showEvent; here
    /// the first pass runs on the first frame with a window and a second pass 800 ms later.
    fn apply_platform_chrome(&mut self, frame: &eframe::Frame) {
        if self.platform_chrome_done { return; }
        let first = *self.platform_chrome_at.get_or_insert_with(std::time::Instant::now);
        let Some(hwnd) = frame_hwnd(frame) else { return; };
        let second = self.platform_chrome_passes >= 1;
        if second && first.elapsed().as_millis() < 800 { return; }
        let log = alicat_core::config::app_data_dir().join("logs").join("taskbar-icon.log");
        crate::ui::taskbar_icon::force_taskbar_icon(hwnd, Some(&log));
        if !second { crate::ui::taskbar_icon::disable_transitions(hwnd); }
        self.platform_chrome_passes = self.platform_chrome_passes.saturating_add(1);
        if second { self.platform_chrome_done = true; }
    }
}

/// HWND of the eframe window behind this frame, if it is a native Windows window.
#[cfg(windows)]
fn frame_hwnd(frame: &eframe::Frame) -> Option<isize> {
    use raw_window_handle::{HasWindowHandle, RawWindowHandle};
    match frame.window_handle().ok()?.as_raw() {
        RawWindowHandle::Win32(w) => Some(w.hwnd.get()),
        _ => None,
    }
}
#[cfg(not(windows))]
fn frame_hwnd(_frame: &eframe::Frame) -> Option<isize> { None }

impl eframe::App for MainView {
    fn ui(&mut self, ui: &mut egui::Ui, frame: &mut eframe::Frame) {
        self.apply_platform_chrome(frame);
        self.paint(ui);
        // R288 (#1): frameless window — invisible edge/corner grips let the user drag-resize freely.
        self.paint_resize_grips(ui);
    }
    fn clear_color(&self, _visuals: &egui::Visuals) -> [f32; 4] { [0.961, 0.969, 0.980, 1.0] }
}


/// Points along a circular arc (angles in degrees, screen coordinates y-down).
fn arc_points(center: Pos2, radius: f32, start_deg: f32, end_deg: f32) -> Vec<Pos2> {
    let steps = (((end_deg - start_deg).abs() / 6.0).ceil() as usize).max(2);
    (0..=steps).map(|i| {
        let a = (start_deg + (end_deg - start_deg) * i as f32 / steps as f32).to_radians();
        pos2(center.x + radius * a.cos(), center.y + radius * a.sin())
    }).collect()
}

/// Dashed rounded-rectangle outline (used for the "no devices scanned yet" placeholder).
fn dashed_round_rect(p: &egui::Painter, rect: Rect, radius: f32, stroke: Stroke) {
    let r = radius.min(rect.width() / 2.0).min(rect.height() / 2.0);
    let mut pts: Vec<Pos2> = Vec::new();
    pts.push(pos2(rect.left() + r, rect.top()));
    pts.push(pos2(rect.right() - r, rect.top()));
    let corner = |pts: &mut Vec<Pos2>, cx: f32, cy: f32, a0: f32| {
        for k in 1..=6 { let a = a0 + (std::f32::consts::FRAC_PI_2) * k as f32 / 6.0; pts.push(pos2(cx + r * a.cos(), cy + r * a.sin())); }
    };
    corner(&mut pts, rect.right() - r, rect.top() + r, -std::f32::consts::FRAC_PI_2);
    pts.push(pos2(rect.right(), rect.bottom() - r));
    corner(&mut pts, rect.right() - r, rect.bottom() - r, 0.0);
    pts.push(pos2(rect.left() + r, rect.bottom()));
    corner(&mut pts, rect.left() + r, rect.bottom() - r, std::f32::consts::FRAC_PI_2);
    pts.push(pos2(rect.left(), rect.top() + r));
    corner(&mut pts, rect.left() + r, rect.top() + r, std::f32::consts::PI);
    let dash = 4.0_f32; let gap = 3.0_f32;
    let mut on = true; let mut acc = 0.0_f32;
    for w in pts.windows(2) {
        let (a, b) = (w[0], w[1]);
        let seg = (b - a).length();
        if seg <= 0.0001 { continue; }
        let mut t = 0.0_f32;
        while t < seg - 0.0001 {
            let period = if on { dash } else { gap };
            let step = (period - acc).min(seg - t);
            if on { p.line_segment([a + (b - a) * (t / seg), a + (b - a) * ((t + step) / seg)], stroke); }
            t += step; acc += step;
            if acc >= period - 0.0001 { on = !on; acc = 0.0; }
        }
    }
}

#[cfg(test)]
mod link_tests {
    use super::*;
    use alicat_core::config::default_config;

    fn setup(tag: &str) -> (std::path::PathBuf, MainView, std::path::PathBuf) {
        let dir = std::env::temp_dir().join(format!("alicat-link-{tag}-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
        std::fs::create_dir_all(&dir).unwrap();
        let src = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../data/实验工况表.xlsx");
        let copy = dir.join("实验工况表.xlsx");
        std::fs::copy(&src, &copy).unwrap();
        let mut cfg = default_config();
        for (m, col) in cfg.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) { m.column = col.to_string(); }
        let mut state = UiState::new(cfg, "config.json".into(), false, false);
        state.set_session_base(dir.join("logs"));
        assert!(state.load_workbook(copy.to_str().unwrap()));
        (dir, MainView::new(state), copy)
    }

    fn log_has(view: &MainView, needle: &str) -> bool { view.state.logs.iter().any(|l| l.text.contains(needle)) }

    #[test]
    fn unlinked_edit_updates_the_table_row_and_queues_the_pending_write() {
        let (dir, mut view, copy) = setup("unlinked");
        let before_bytes = std::fs::read(&copy).unwrap();
        let cond0 = view.state.conditions()[0].clone();
        let old_target = cond0.targets.get("ch4_main").copied().unwrap();
        assert_ne!(old_target, 123.25);
        view.begin_cell_edit(0, "h");
        let ed = view.cell_edit.clone().expect("editor opened");
        assert_eq!(ed.letter, "H");
        assert_eq!(ed.sheet, cond0.sheet);
        assert_eq!(ed.source_row, cond0.source_row);
        assert!(!ed.buffer.is_empty(), "editor starts with the displayed cell text: {}", ed.buffer);
        // source column with no letter (Sheet) does not open an editor
        view.cell_edit = None; view.begin_cell_edit(0, ""); assert!(view.cell_edit.is_none());
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "123.25".into();
        view.commit_cell_edit();
        assert!(view.cell_edit.is_none());
        let key = (cond0.sheet.clone(), cond0.source_row, "H".to_string());
        assert_eq!(view.state.pending_edits.get(&key), Some(&Some("123.25".to_string())));
        assert!(view.state.edited_cells.contains(&key));
        let after = &view.state.conditions()[0];
        assert!(cond0.source_row == after.source_row);
        assert!((after.targets.get("ch4_main").copied().unwrap() - 123.25).abs() < 1e-9);
        assert_eq!(after.source_values.get("H"), Some(&serde_json::Value::String("123.25".into())));
        assert!(after.errors.is_empty(), "{:?}", after.errors);
        assert!(log_has(&view, &format!("编辑 {} 第 {} 行 H 列；数值已通过检查。未链接源 Excel，修改仅本次会话生效。", cond0.sheet, cond0.source_row)), "logs: {:?}", view.state.logs.iter().map(|l| &l.text).collect::<Vec<_>>());
        assert!(!view.state.source_linked);
        assert_eq!(std::fs::read(&copy).unwrap(), before_bytes, "unlinked edits never touch the workbook");
        // an invalid value is flagged: red cell + no target + log counts the anomalies
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "abc".into();
        view.commit_cell_edit();
        let after = &view.state.conditions()[0];
        assert!(!after.targets.contains_key("ch4_main"));
        let anomalies = view.state.cell_anomalies(after, "H");
        assert_eq!(anomalies.len(), 1, "{anomalies:?}");
        assert!(anomalies[0].contains("非数字"), "{anomalies:?}");
        assert!(log_has(&view, "；仍有 1 项异常。未链接源 Excel"), "{:?}", view.state.logs.last().map(|l| &l.text));
        // and a blank (empty editor text) is a pending None
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "   ".into();
        view.commit_cell_edit();
        assert_eq!(view.state.pending_edits.get(&key), Some(&None));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn linked_edit_writes_back_to_the_source_with_a_backup() {
        let (dir, mut view, copy) = setup("linked");
        let original = std::fs::read(&copy).unwrap();
        let cond0 = view.state.conditions()[0].clone();
        assert!(!view.state.source_linked);
        view.toggle_source_link();
        assert!(view.state.source_linked);
        assert!(log_has(&view, &format!("已链接源 Excel：{}；双向实时同步开启。", copy.to_string_lossy())), "{:?}", view.state.logs.last().map(|l| &l.text));
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "123.25".into();
        view.commit_cell_edit();
        assert!(view.state.pending_edits.is_empty(), "flushed to the workbook");
        let logs: Vec<String> = view.state.logs.iter().map(|l| l.text.clone()).collect();
        let sync = logs.iter().rev().find(|t| t.starts_with("链接同步：表 → ")).cloned().expect("sync log line");
        assert!(sync.contains(&format!("实验工况表.xlsx，1 处修改（{} R{} H: ", cond0.sheet, cond0.source_row)), "{sync}");
        assert!(sync.ends_with("-> 123.25）") || sync.contains("-> 123.25）；"), "{sync}");
        assert!(sync.contains("；写入前已备份 实验工况表."), "{sync}");
        assert!(log_has(&view, "已同步到源 Excel。"));
        // the workbook on disk carries the new value and still loads as the same condition table
        let backups: Vec<_> = std::fs::read_dir(view.excel_backup_dir()).unwrap().flatten().map(|e| e.file_name()).collect();
        assert_eq!(backups.len(), 1, "{backups:?}");
        let backup_path = view.excel_backup_dir().join(&backups[0]);
        assert_eq!(std::fs::read(&backup_path).unwrap(), original, "the backup is the untouched workbook");
        assert_ne!(std::fs::read(&copy).unwrap(), original, "the source workbook was rewritten");
        let mut cfg2 = alicat_core::config::default_config();
        for (m, col) in cfg2.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) { m.column = col.to_string(); }
        let data = alicat_core::excel::load_workbook_data(&cfg2.excel, Some(copy.to_str().unwrap()), &cfg2.devices).unwrap();
        assert_eq!(data.conditions.len(), 318);
        assert!((data.conditions[0].targets.get("ch4_main").copied().unwrap() - 123.25).abs() < 1e-9);
        assert_eq!(data.conditions[1].targets, view.state.conditions()[1].targets);
        // toggling off stops syncing: the next edit stays pending and the file is untouched
        view.toggle_source_link();
        assert!(!view.state.source_linked);
        assert!(log_has(&view, "已取消源 Excel 链接；双向同步停止。"));
        let before = std::fs::read(&copy).unwrap();
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "55".into();
        view.commit_cell_edit();
        assert_eq!(view.state.pending_edits.len(), 1);
        assert_eq!(std::fs::read(&copy).unwrap(), before);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn locked_source_skips_sync_until_the_lock_is_gone() {
        let (dir, mut view, copy) = setup("locked");
        let cond0 = view.state.conditions()[0].clone();
        view.toggle_source_link();
        let lock = dir.join("~$实验工况表.xlsx");
        std::fs::write(&lock, b"excel lock").unwrap();
        let before = std::fs::read(&copy).unwrap();
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "88.5".into();
        view.commit_cell_edit();
        assert!(log_has(&view, "链接同步已跳过：文件正被 Excel 打开。请先保存并关闭该文件。"), "{:?}", view.state.logs.iter().map(|l| &l.text).collect::<Vec<_>>());
        assert_eq!(view.state.status_detail, "源 Excel 正被占用，未写入");
        assert_eq!(view.state.pending_edits.len(), 1, "the edit stays queued");
        assert_eq!(std::fs::read(&copy).unwrap(), before, "the workbook is not touched while locked");
        std::fs::remove_file(&lock).unwrap();
        assert!(view.sync_pending_to_source());
        assert!(view.state.pending_edits.is_empty());
        let mut cfg2 = alicat_core::config::default_config();
        for (m, col) in cfg2.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) { m.column = col.to_string(); }
        let data = alicat_core::excel::load_workbook_data(&cfg2.excel, Some(copy.to_str().unwrap()), &cfg2.devices).unwrap();
        assert!((data.conditions[0].targets.get("ch4_main").copied().unwrap() - 88.5).abs() < 1e-9, "row {} H", cond0.source_row);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn formula_prompt_cancel_keeps_pending_and_copy_writes_the_alternative_file() {
        let (dir, mut view, copy) = setup("formula");
        let cond0 = view.state.conditions()[0].clone();
        let key = (cond0.sheet.clone(), cond0.source_row, "H".to_string());
        let edit = alicat_core::excel_write::CellEdit::new(&cond0.sheet, cond0.source_row, "H", "77.5");
        let original = std::fs::read(&copy).unwrap();
        // cancel: pending edits stay, workbook untouched
        view.state.pending_edits.insert(key.clone(), Some("77.5".into()));
        view.formula_prompt = Some(FormulaPrompt { cells: vec![format!("{} H{}", cond0.sheet, cond0.source_row)], edits: vec![edit.clone()], source: copy.clone() });
        view.answer_formula_prompt(0);
        assert!(view.formula_prompt.is_none());
        assert_eq!(view.state.pending_edits.len(), 1);
        assert!(log_has(&view, "链接同步已取消，表格里的修改仍保留在本次会话。"));
        assert_eq!(std::fs::read(&copy).unwrap(), original);
        // copy: writes <stem>.alicat.xlsx, leaves the original alone, clears pending
        view.formula_prompt = Some(FormulaPrompt { cells: vec![format!("{} H{}", cond0.sheet, cond0.source_row)], edits: vec![edit.clone()], source: copy.clone() });
        view.answer_formula_prompt(2);
        let copy_file = dir.join("实验工况表.alicat.xlsx");
        assert!(copy_file.exists(), "copy workbook written");
        assert_eq!(std::fs::read(&copy).unwrap(), original, "original untouched when writing the copy");
        assert!(view.state.pending_edits.is_empty());
        assert!(log_has(&view, "；写入前已备份 实验工况表."), "{:?}", view.state.logs.iter().map(|l| &l.text).collect::<Vec<_>>());
        let wb = alicat_core::excel::open_workbook(&copy_file).unwrap();
        let sheet = wb.sheet(&cond0.sheet).unwrap();
        let col = alicat_core::excel::column_index("H").unwrap();
        assert_eq!(sheet.raw(cond0.source_row as usize, col), serde_json::json!(77.5));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn external_save_is_coalesced_deferred_by_the_guard_and_reloads_keeping_the_selected_row() {
        use std::time::Duration;
        let (dir, mut view, copy) = setup("watch");
        let cond5 = view.state.conditions()[5].clone();
        let cond0 = view.state.conditions()[0].clone();
        view.state.selected_condition = Some(5);
        view.toggle_source_link();
        // All synthetic tick times are anchored to the watch clock the toggle stored, so the test does
        // not depend on how long the machine takes between two statements (it used to assume < 40 ms).
        let t0 = view.state.source_watch_checked_at.expect("toggle arms the watch clock");
        let guard = view.state.source_sync_guard_until.expect("toggle arms the 0.8 s sync guard");
        assert_eq!(guard.saturating_duration_since(t0), Duration::from_millis(800), "guard = toggle time + 800 ms");
        // another program saves two changed cells
        let edits = vec![
            alicat_core::excel_write::CellEdit::new(&cond5.sheet, cond5.source_row, "H", "321.5"),
            alicat_core::excel_write::CellEdit::new(&cond0.sheet, cond0.source_row, "H", "77.7"),
        ];
        alicat_core::excel_write::write_cell_values(&copy, &copy, &edits).unwrap();
        // a queued edit that the reload must drop
        view.state.pending_edits.insert((cond5.sheet.clone(), cond5.source_row, "I".into()), Some("55".into()));
        view.watch_tick(t0 + Duration::from_millis(300));
        assert_eq!(view.state.source_reload_at, Some(t0 + Duration::from_millis(700)), "change detected, 400 ms coalescing timer armed");
        assert!(!view.state.pending_edits.is_empty());
        assert_eq!(view.state.conditions()[5].targets.get("ch4_main").copied(), cond5.targets.get("ch4_main").copied(), "table not reloaded yet");
        // at the timer's due time (t0+700) the 0.8 s sync guard still holds -> reload pushed back
        let t_due = t0 + Duration::from_millis(720);
        view.watch_tick(t_due);
        assert!(view.state.source_reload_at.is_some(), "deferred behind the sync guard");
        assert!(view.state.source_reload_at.unwrap() > guard, "pushed past the guard");
        assert_eq!(view.state.source_reload_at, Some(t_due + Duration::from_millis(80) + Duration::from_millis(60)), "guard_left + 60 ms");
        // once the guard has expired the deferred reload runs
        view.watch_tick(guard + Duration::from_millis(80));
        assert!(view.state.source_reload_at.is_none());
        let conds = view.state.conditions();
        assert_eq!(conds.len(), 318);
        assert_eq!(view.state.selected_condition, Some(5), "selection kept by (sheet, source_row)");
        assert_eq!(conds[5].sheet, cond5.sheet);
        assert_eq!(conds[5].source_row, cond5.source_row);
        assert!((conds[5].targets.get("ch4_main").copied().unwrap() - 321.5).abs() < 1e-9);
        assert!((conds[0].targets.get("ch4_main").copied().unwrap() - 77.7).abs() < 1e-9);
        assert!(view.state.pending_edits.is_empty(), "pending edits cleared by the reload");
        assert!(log_has(&view, "链接同步：源 Excel → 表，已重新载入 318 条工况。"), "{:?}", view.state.logs.iter().rev().take(4).map(|l| &l.text).collect::<Vec<_>>());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn own_write_is_not_reloaded_and_an_external_save_is() {
        use std::time::{Duration, Instant};
        let (dir, mut view, copy) = setup("echo");
        let cond0 = view.state.conditions()[0].clone();
        view.toggle_source_link();
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "111.5".into();
        view.commit_cell_edit();
        assert!(view.state.pending_edits.is_empty());
        assert_eq!(view.state.source_watch_mtime, view.state.source_expected_mtime, "watcher baseline follows our own write");
        let logs_before = view.state.logs.len();
        let t0 = Instant::now();
        view.watch_tick(t0 + Duration::from_millis(300));
        view.watch_tick(t0 + Duration::from_millis(1500));
        assert!(view.state.source_reload_at.is_none());
        assert!(!view.state.logs.iter().skip(logs_before).any(|l| l.text.contains("源 Excel → 表")), "our own write must not reload the table");
        // an external save is picked up after the sync guard (t0+1000 ms)
        // Wait > 50 ms first: an mtime within 50 ms of our own write is the echo window
        // (main_window._on_source_file_changed: abs(mtime - expected) < 0.05).
        std::thread::sleep(std::time::Duration::from_millis(120));
        let edits = vec![alicat_core::excel_write::CellEdit::new(&cond0.sheet, cond0.source_row, "H", "222.5")];
        alicat_core::excel_write::write_cell_values(&copy, &copy, &edits).unwrap();
        view.watch_tick(t0 + Duration::from_millis(1800));
        assert!(view.state.source_reload_at.is_some(), "external change detected");
        view.watch_tick(t0 + Duration::from_millis(2300));
        assert!(view.state.source_reload_at.is_none());
        assert!((view.state.conditions()[0].targets.get("ch4_main").copied().unwrap() - 222.5).abs() < 1e-9);
        assert!(log_has(&view, "链接同步：源 Excel → 表，已重新载入 318 条工况。"));
        // unlinking removes the watch: later external saves are ignored
        view.toggle_source_link();
        let edits2 = vec![alicat_core::excel_write::CellEdit::new(&cond0.sheet, cond0.source_row, "H", "333.5")];
        alicat_core::excel_write::write_cell_values(&copy, &copy, &edits2).unwrap();
        view.watch_tick(t0 + Duration::from_millis(3000));
        view.watch_tick(t0 + Duration::from_millis(4000));
        assert!(view.state.source_reload_at.is_none());
        assert!((view.state.conditions()[0].targets.get("ch4_main").copied().unwrap() - 222.5).abs() < 1e-9, "no reload after unlink");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn inline_editor_gate_follows_python_edited_or_anomaly_rule() {
        let (dir, mut view, _copy) = setup("gate");
        // a fresh, valid cell is not editable by double-click (Python: only edited or anomalous cells)
        assert!(!view.cell_editable(0, "H"));
        assert!(!view.cell_editable(0, ""));
        // an invalid value makes the cell anomalous -> editable
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "oops".into();
        view.commit_cell_edit();
        assert!(!view.state.cell_anomalies(&view.state.conditions()[0], "H").is_empty());
        assert!(view.cell_editable(0, "H"));
        // fixing it marks the cell edited -> still editable without anomalies
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "50".into();
        view.commit_cell_edit();
        assert!(view.state.cell_anomalies(&view.state.conditions()[0], "H").is_empty());
        assert!(view.cell_editable(0, "H"));
        let _ = std::fs::remove_dir_all(&dir);
    }


#[cfg(test)]
mod dblclick_tests {
    use super::*;

    pub(super) fn demo_view(tag: &str) -> (std::path::PathBuf, MainView) {
        let dir = std::env::temp_dir().join(format!("alicat-dbl-{tag}-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
        std::fs::create_dir_all(&dir).unwrap();
        let root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
        let mut cfg = alicat_core::config::load_config(Some(root.join("config.example.json").as_path())).unwrap();
        for (m, col) in cfg.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) { m.column = col.to_string(); }
        let copy = dir.join("实验工况表.xlsx");
        std::fs::copy(root.join("data/实验工况表.xlsx"), &copy).unwrap();
        let mut state = UiState::demo_from_config(cfg, "config.example.json".into(), false, true);
        state.set_session_base(dir.join("logs"));
        assert!(state.load_workbook(copy.to_str().unwrap()));
        state.poll_now();
        (dir, MainView::new(state))
    }

    #[test]
    fn double_click_on_a_plain_cell_schedules_apply_with_the_python_delay() {
        use std::time::{Duration, Instant};
        let (dir, mut view) = demo_view("apply");
        assert!(view.state.connected && !view.state.read_only, "demo state is connected and writable");
        let ctx = egui::Context::default();
        view.handle_action(&ctx, Action::SelectCondition(3));
        assert_eq!(view.state.selected_condition, Some(3));
        assert_eq!(view.select_prev, Some(0), "first click remembered the previous row");
        // plain cell (no source letter) on the newly selected row -> apply after 470 ms
        view.handle_cell_double_click(3, None);
        assert!(view.cell_edit.is_none());
        let due = view.pending_apply_at.expect("apply scheduled");
        let left = due.saturating_duration_since(Instant::now());
        assert!(left > Duration::from_millis(380) && left <= Duration::from_millis(470), "moved row delay 470 ms, got {left:?}");
        let before = view.state.logs.len();
        view.tick_pending_apply(due - Duration::from_millis(1));
        assert!(view.pending_apply_at.is_some(), "not yet due");
        assert!(!view.state.logs.iter().skip(before).any(|l| l.text.starts_with("应用成功：") || l.text.starts_with("应用失败：")));
        view.tick_pending_apply(due);
        assert!(view.pending_apply_at.is_none());
        assert!(view.state.last_apply.is_some(), "apply ran");
        // on_apply_finished adds no UI summary line: the engine's own INFO 应用成功：…，耗时 … ms line is the log
        let after: Vec<&crate::ui::state::LogEntry> = view.state.logs.iter().skip(before).collect();
        assert!(after.iter().any(|l| l.level == "COND" && l.text.starts_with("应用成功：") && l.text.contains("，耗时 ") && l.text.ends_with(" ms")), "{:?}", after.iter().map(|l| (&l.level, &l.text)).collect::<Vec<_>>());
        assert!(!after.iter().any(|l| l.text.contains("已应用 ") || l.text.starts_with("应用 ")), "no UI summary line like 已应用 …：… any more: {:?}", after.iter().map(|l| &l.text).collect::<Vec<_>>());
        assert!(view.toast.is_none(), "a successful apply raises no toast");
        // same row again (no previous movement) -> 220 ms; a plain/uneditable value cell also applies
        view.select_prev = Some(3);
        view.pending_apply_at = None;
        view.handle_cell_double_click(3, Some("H"));
        let due = view.pending_apply_at.expect("apply scheduled");
        let left = due.saturating_duration_since(Instant::now());
        assert!(left > Duration::from_millis(130) && left <= Duration::from_millis(220), "same row delay 220 ms, got {left:?}");
        // read-only: no apply is scheduled
        view.pending_apply_at = None;
        view.state.read_only = true;
        view.handle_cell_double_click(3, None);
        assert!(view.pending_apply_at.is_none(), "read-only never schedules an apply");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn double_click_on_an_editable_cell_opens_the_editor_instead_of_applying() {
        let (dir, mut view) = demo_view("edit");
        view.begin_cell_edit(0, "H");
        view.cell_edit.as_mut().unwrap().buffer = "oops".into();
        view.commit_cell_edit();
        assert!(view.cell_editable(0, "H"));
        view.handle_cell_double_click(0, Some("H"));
        assert!(view.cell_edit.is_some(), "inline editor opened");
        assert!(view.pending_apply_at.is_none(), "no apply scheduled for an editable cell");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn status_detail_other_than_an_apply_resets_the_apply_labels_like_python() {
        let (dir, mut view) = demo_view("detail");
        let idx = view.state.conditions().iter().position(|c| c.dwell_seconds.is_none() && c.errors.is_empty()).unwrap_or(0);
        view.state.selected_condition = Some(idx);
        view.apply_selected_for_test();
        assert!(view.state.dwell.is_none(), "chosen condition carries no hold window");
        let (apply, _skew) = view.state.apply_status_labels();
        assert!(apply.starts_with("上次下发"), "{apply}");
        assert!(view.state.status_detail.is_empty(), "apply clears the stale detail");
        view.state.status_detail = "源 Excel 正被占用，未写入".into();
        assert_eq!(view.state.apply_status_labels(), ("上次下发: —".to_string(), "首尾差: —".to_string()));
        view.apply_selected_for_test();
        assert!(view.state.status_detail.is_empty());
        assert!(view.state.apply_status_labels().0.starts_with("上次下发"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn row_marker_easing_and_ripple_curves_match_the_qt_animation() {
        assert_eq!(ease_in_cubic(0.0), 0.0);
        assert!((ease_in_cubic(0.5) - 0.125).abs() < 1e-6);
        assert_eq!(ease_in_cubic(1.0), 1.0);
        assert!((ease_in_out_cubic(0.25) - 0.0625).abs() < 1e-6);
        assert!((ease_in_out_cubic(0.5) - 0.5).abs() < 1e-6);
        assert!((ease_in_out_cubic(0.75) - 0.9375).abs() < 1e-6);
        assert!((ease_out_cubic(0.5) - 0.875).abs() < 1e-6);
        assert_eq!(ease_out_back(0.0), 0.0);
        assert!((ease_out_back(1.0) - 1.0).abs() < 1e-5);
        assert!(ease_out_back(0.5) > 1.0, "OutBack overshoots (1.0877 at t=0.5): {}", ease_out_back(0.5));
        assert!(ease_out_back(0.5) < 1.1);
        assert_eq!(ripple_radius(0.0), 6.0);
        assert_eq!(ripple_radius(1.0), 40.0);
        assert_eq!(ripple_alpha(0.0), 0);
        assert_eq!(ripple_alpha(0.004), 0);
        assert_eq!(ripple_alpha(0.5), 53);
        assert_eq!(ripple_alpha(1.0), 0);
        assert_eq!(SLIDE_TOTAL_MS, SLIDE_SQUEEZE_MS + SLIDE_TRAVEL_MS + SLIDE_GROW_MS);
    }

    #[test]
    fn double_click_moved_row_slides_the_marker_and_same_row_ripples_it() {
        let (dir, mut view) = dblclick_tests::demo_view("anim");
        let ctx = egui::Context::default();
        let blue = egui::Color32::from_rgb(0x24, 0x5F, 0xD8);
        view.handle_action(&ctx, Action::SelectCondition(3));
        view.handle_cell_double_click(3, None);
        let slide = view.row_indicator_slide.clone().expect("moved row: slide animation");
        assert_eq!((slide.from_row, slide.to_row), (0, 3));
        assert_eq!((slide.from_color, slide.to_color), (blue, blue), "clean rows use the blue #245FD8 marker");
        assert!(view.row_indicator_ripple.is_none());
        assert!(view.pending_apply_at.is_some(), "the 470 ms apply is still scheduled");
        // same row again -> ripple, the slide is dropped
        view.select_prev = Some(3);
        view.handle_cell_double_click(3, None);
        assert!(view.row_indicator_slide.is_none());
        let rip = view.row_indicator_ripple.clone().expect("same row: ripple animation");
        assert_eq!(rip.row, 3);
        assert_eq!(rip.color, blue);
        view.handle_cell_double_click(3, None);
        assert!(view.pending_apply_at.is_some());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn slide_colours_come_from_row_marker_color_including_anomalies() {
        let (dir, mut view) = dblclick_tests::demo_view("anim-color");
        // column I mapping offset -1000: untouched I cells become anomalous -> red markers
        if let Some(m) = view.state.cfg.excel.mappings.iter_mut().find(|m| m.column.trim() == "I") { m.offset = -1000.0; }
        let red = egui::Color32::from_rgb(0xD9, 0x2D, 0x20);
        let ctx = egui::Context::default();
        view.handle_action(&ctx, Action::SelectCondition(0));
        // the click moved from row 2 to row 0: slide from row 2 to row 0, both markers red
        view.select_prev = Some(2);
        view.handle_cell_double_click(0, None);
        let slide = view.row_indicator_slide.clone().expect("slide");
        assert_eq!((slide.from_row, slide.to_row), (2, 0));
        assert_eq!(slide.from_color, red, "row 2 has an untouched anomalous I cell");
        assert_eq!(slide.to_color, red, "row 0 too");
        let _ = std::fs::remove_dir_all(&dir);
    }
}


    #[test]
    fn mapped_cells_are_device_tinted_and_the_selected_row_marker_follows_state_colours() {
        use crate::ui::main_view::render_offscreen_with_layout;
        let _guard = crate::ui::snapshot_tests::RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let count = |img: &image::RgbaImage, c: (u8, u8, u8), x0: u32, y0: u32, x1: u32, y1: u32| -> usize {
            let mut n = 0;
            for y in y0..y1 { for x in x0..x1 { let p = img.get_pixel(x, y); if p[0] == c.0 && p[1] == c.1 && p[2] == c.2 { n += 1; } } }
            n
        };
        // (a) clean linked-ready state: device tint on mapped cells, blue #245FD8 selected-row marker
        let (dir_a, mut va) = dblclick_tests::demo_view("tint-clean");
        va.state.selected_condition = Some(0);
        va.scroll_table_x = 450.0; // bring the mapped columns H..K into view (the table is wider than its card)
        let (img, lay) = render_offscreen_with_layout(va, 1400.0, 860.0).expect("wgpu render");
        let tint = MainView::device_cell_tint(crate::ui::theme::device_color(0));
        let tc = (tint.r(), tint.g(), tint.b());
        assert_eq!(tc, (243, 246, 254), "CH4 #2F6FED mixed 94 % toward white");
        let wb = lay.workbook;
        let tinted = count(&img, tc, wb.left() as u32, wb.top() as u32, wb.right() as u32, wb.bottom() as u32);
        assert!(tinted > 2000, "device-tinted table cells: {tinted} px of {tc:?}");
        let (gx0, gy0, gx1, gy1) = (wb.left() as u32, wb.top() as u32 + 60, wb.left() as u32 + 40, wb.top() as u32 + 140);
        let blue = count(&img, (0x24, 0x5F, 0xD8), gx0, gy0, gx1, gy1);
        assert!(blue >= 10, "clean selected-row marker is blue #245FD8: {blue} px");
        let _ = std::fs::remove_dir_all(&dir_a);
        // (b) the selected row shows an anomaly -> red #D92D20 marker and the #FECDCA abnormal cell
        let (dir_b, mut vb) = dblclick_tests::demo_view("tint-anomaly");
        vb.state.selected_condition = Some(0);
        vb.scroll_table_x = 450.0; // bring the mapped columns H..K into view (the table is wider than its card)
        // an anomaly on a NOT-edited cell (column I -> c2h4_500): shift its offset so the target goes
        // negative; Python's _row_marker_color skips edited cells in the red pass, so the red marker
        // needs an untouched anomalous cell (load-time anomalies; cell_anomalies computes it live here).
        if let Some(m) = vb.state.cfg.excel.mappings.iter_mut().find(|m| m.column.trim() == "I") { m.offset = -1000.0; }
        vb.begin_cell_edit(0, "H");
        vb.cell_edit.as_mut().unwrap().buffer = "oops".into();
        vb.commit_cell_edit();
        let (img_b, lay_b) = render_offscreen_with_layout(vb, 1400.0, 860.0).expect("wgpu render");
        let wbb = lay_b.workbook;
        let red = count(&img_b, (0xD9, 0x2D, 0x20), wbb.left() as u32, wbb.top() as u32 + 60, wbb.left() as u32 + 40, wbb.top() as u32 + 140);
        assert!(red >= 10, "anomalous selected-row marker is red #D92D20: {red} px");
        let abnormal = count(&img_b, (0xFE, 0xCD, 0xCA), wbb.left() as u32, wbb.top() as u32, wbb.right() as u32, wbb.bottom() as u32);
        assert!(abnormal > 300, "abnormal cell background #FECDCA: {abnormal} px");
        let _ = std::fs::remove_dir_all(&dir_b);
        // (c) edited and clean -> amber #B54708 marker (and amber ink in the edited cell)
        let (dir_c, mut vc) = dblclick_tests::demo_view("tint-edited");
        vc.state.selected_condition = Some(0);
        vc.scroll_table_x = 450.0; // bring the mapped columns H..K into view (the table is wider than its card)
        vc.begin_cell_edit(0, "H");
        vc.cell_edit.as_mut().unwrap().buffer = "50".into();
        vc.commit_cell_edit();
        assert!(vc.state.cell_anomalies(&vc.state.conditions()[0], "H").is_empty());
        let (img_c, lay_c) = render_offscreen_with_layout(vc, 1400.0, 860.0).expect("wgpu render");
        let wbc = lay_c.workbook;
        let amber = count(&img_c, (0xB5, 0x47, 0x08), wbc.left() as u32, wbc.top() as u32 + 60, wbc.left() as u32 + 40, wbc.top() as u32 + 140);
        assert!(amber >= 10, "edited selected-row marker is amber #B54708: {amber} px");
        let amber_ink = count(&img_c, (0xB5, 0x47, 0x08), wbc.left() as u32, wbc.top() as u32, wbc.right() as u32, wbc.bottom() as u32);
        // glyph anti-aliasing leaves only a few exact #B54708 pixels; the marker alone is in the gutter
        assert!(amber_ink > amber, "amber ink in the edited cell (total {amber_ink} px incl. {amber} marker px)");
        let _ = std::fs::remove_dir_all(&dir_c);
    }


    #[test]
    fn link_ui_snapshots_linked_header_inline_editor_and_formula_prompt() {
        use crate::ui::main_view::render_offscreen_with_layout;
        let _guard = crate::ui::snapshot_tests::RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let out_dir = std::env::var("ALICAT_RUST_SNAPSHOT_DIR").map(std::path::PathBuf::from)
            .unwrap_or_else(|_| std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../rust/target/ui-snapshots"));
        std::fs::create_dir_all(&out_dir).unwrap();
        let count = |img: &image::RgbaImage, c: (u8, u8, u8), x0: u32, y0: u32, x1: u32, y1: u32| -> usize {
            let mut n = 0;
            for y in y0..y1 { for x in x0..x1 { let p = img.get_pixel(x, y); if p[0] == c.0 && p[1] == c.1 && p[2] == c.2 { n += 1; } } }
            n
        };
        let (w, h) = (1400.0_f32, 860.0_f32);
        // (a) baseline (unlinked) against the linked header icon colour #175CD3
        let (dir_a, mut va) = dblclick_tests::demo_view("ui-base");
        va.state.selected_condition = Some(0);
        let (img0, lay0) = render_offscreen_with_layout(va, w, h).expect("wgpu render");
        let wbr = lay0.workbook;
        let (hx0, hy0, hx1, hy1) = ((wbr.right() - 125.0) as u32, (wbr.top() + 8.0) as u32, (wbr.right() - 40.0) as u32, (wbr.top() + 48.0) as u32);
        let blue_unlinked = count(&img0, (0x47, 0x54, 0x67), hx0, hy0, hx1, hy1);
        let linked_blue_unlinked = count(&img0, (0x17, 0x5C, 0xD3), hx0, hy0, hx1, hy1);
        assert!(blue_unlinked >= 20, "unlinked link icon uses #475467: {blue_unlinked} px");
        assert_eq!(linked_blue_unlinked, 0, "no linked colour before linking");
        let _ = std::fs::remove_dir_all(&dir_a);
        // (b) linked: the header link icon turns #175CD3; snapshot ui/workbook_linked_header.png
        let (dir_b, mut vb) = dblclick_tests::demo_view("ui-linked");
        vb.state.selected_condition = Some(0);
        vb.toggle_source_link();
        assert!(vb.state.source_linked);
        let (img1, lay1) = render_offscreen_with_layout(vb, w, h).expect("wgpu render");
        let wbr1 = lay1.workbook;
        let (hx0, hy0, hx1, hy1) = ((wbr1.right() - 125.0) as u32, (wbr1.top() + 8.0) as u32, (wbr1.right() - 40.0) as u32, (wbr1.top() + 48.0) as u32);
        let blue_linked = count(&img1, (0x17, 0x5C, 0xD3), hx0, hy0, hx1, hy1);
        // a 1.5 px icon stroke is anti-aliased: only a handful of pixels hit the exact colour
        assert!(blue_linked >= 6, "linked link icon uses #175CD3: {blue_linked} px");
        img1.save(out_dir.join("workbook_linked_header.png")).expect("save linked png");
        let _ = std::fs::remove_dir_all(&dir_b);
        // (c) inline editor open on row 1 column H (scrolled into view): white cell box with the accent border
        let (dir_c, mut vc) = dblclick_tests::demo_view("ui-editor");
        vc.state.selected_condition = Some(0);
        vc.scroll_table_x = 450.0;
        vc.begin_cell_edit(0, "H");
        vc.cell_edit.as_mut().unwrap().buffer = "123.25".into();
        let (img2, lay2) = render_offscreen_with_layout(vc, w, h).expect("wgpu render");
        let wbr2 = lay2.workbook;
        let editor_area = |img: &image::RgbaImage, c: (u8, u8, u8)| -> usize {
            count(img, c, (wbr2.left() + 60.0) as u32, (wbr2.top() + 60.0) as u32, (wbr2.right() - 20.0) as u32, (wbr2.bottom() - 20.0) as u32)
        };
        let accent = editor_area(&img2, (0x31, 0x6C, 0xF4));
        assert!(accent >= 120, "editor border / focus accent pixels in the table area: {accent}");
        img2.save(out_dir.join("cell_edit_inline.png")).expect("save editor png");
        let _ = std::fs::remove_dir_all(&dir_c);
        // (d) the “该列是公式” prompt: scrim + card + the accent default button; cancel keeps nothing pending
        let (dir_d, mut vd) = dblclick_tests::demo_view("ui-formula");
        vd.state.selected_condition = Some(0);
        let (base_d, _) = render_offscreen_with_layout({ let mut v = dblclick_tests::demo_view("ui-formula-base").1; v.state.selected_condition = Some(0); v }, w, h).expect("wgpu render");
        vd.formula_prompt = Some(FormulaPrompt {
            cells: vec!["101.325kPa H4".to_string(), "101.325kPa I4".to_string()],
            edits: vec![alicat_core::excel_write::CellEdit::new("101.325kPa", 4, "H", "12")],
            source: std::path::PathBuf::from("实验工况表.xlsx"),
        });
        let (img3, _lay3) = render_offscreen_with_layout(vd, w, h).expect("wgpu render");
        let lum = |img: &image::RgbaImage| -> u64 { let mut s = 0u64; for y in (0..h as u32).step_by(4) { for x in (0..w as u32).step_by(4) { let p = img.get_pixel(x, y); s += p[0] as u64 + p[1] as u64 + p[2] as u64; } } s };
        let l_base = lum(&base_d);
        let l_prompt = lum(&img3);
        assert!(l_prompt < l_base * 95 / 100, "scrim darkens the window: base {l_base} prompt {l_prompt}");
        // the card is centred: find the accent default button (写入副本) inside the card rectangle
        let (cx0, cy0, cx1, cy1) = (((w / 2.0) - 240.0) as u32, ((h / 2.0) - 130.0) as u32, ((w / 2.0) + 240.0) as u32, ((h / 2.0) + 130.0) as u32);
        let card_white = count(&img3, (0xFF, 0xFF, 0xFF), cx0, cy0, cx1, cy1);
        let card_accent = count(&img3, (0x31, 0x6C, 0xF4), cx0, cy0, cx1, cy1);
        assert!(card_white > 15000, "prompt card surface: {card_white} px");
        assert!(card_accent > 1500, "accent primary button 写入副本: {card_accent} px");
        img3.save(out_dir.join("formula_prompt.png")).expect("save prompt png");
        let _ = std::fs::remove_dir_all(&dir_d);
        let _ = (out_dir);
    }


    #[test]
    fn formula_prompt_buttons_follow_the_dialog_hover_states() {
        use crate::ui::main_view::{render_offscreen_at_pointer, render_offscreen_with_layout};
        let _guard = crate::ui::snapshot_tests::RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let (w, h) = (1400.0_f32, 860.0_f32);
        let make = |tag: &str| {
            let (_dir, mut v) = dblclick_tests::demo_view(tag);
            v.state.selected_condition = Some(0);
            v.formula_prompt = Some(FormulaPrompt {
                cells: vec!["101.325kPa H4".to_string()],
                edits: vec![],
                source: std::path::PathBuf::from("实验工况表.xlsx"),
            });
            v
        };
        let bbox = |img: &image::RgbaImage, c: (u8, u8, u8), xa: u32, xb: u32, ya: u32, yb: u32| -> (usize, u32, u32, u32, u32) {
            let (mut n, mut x0, mut y0, mut x1, mut y1) = (0usize, u32::MAX, u32::MAX, 0u32, 0u32);
            for y in ya..yb { for x in xa..xb { let p = img.get_pixel(x, y); if p[0] == c.0 && p[1] == c.1 && p[2] == c.2 { n += 1; x0 = x0.min(x); y0 = y0.min(y); x1 = x1.max(x); y1 = y1.max(y); } } }
            (n, x0, y0, x1, y1)
        };
        // (a) the prompt in its idle state: the primary 写入副本 button is the only ACCENT block
        let (img0, _) = render_offscreen_with_layout(make("hover-base"), w, h).expect("render");
        let (accent, x0, y0, x1, y1) = bbox(&img0, (0x31, 0x6C, 0xF4), 0, w as u32, 0, h as u32);
        assert!(accent > 1500, "idle primary button accent pixels: {accent}");
        assert!(x1 - x0 > 40 && (15..=40).contains(&(y1 - y0)), "accent pixels form one button rect: {x0},{y0}..{x1},{y1}");
        let (pcx, pcy) = (((x0 + x1) as f32) / 2.0, ((y0 + y1) as f32) / 2.0);
        let max_in = |img: &image::RgbaImage, c: (u8, u8, u8), r: (u32, u32, u32, u32)| -> usize {
            let (mut n, _, _, _, _) = bbox(img, c, r.0, r.1 + 1, r.2, r.3 + 1); n
        };
        // (b) pointer resting on the primary button -> fill #245FD8 (QPushButton#primary:hover)
        let (img1, _) = render_offscreen_at_pointer(make("hover-primary"), w, h, Some((pcx, pcy))).expect("render hover");
        let hover_fill = max_in(&img1, (0x24, 0x5F, 0xD8), (x0, x1, y0, y1));
        let idle_left = max_in(&img1, (0x31, 0x6C, 0xF4), (x0, x1, y0, y1));
        assert!(hover_fill > 1500, "hovered primary fill #245FD8 inside the button: {hover_fill} px");
        assert!(idle_left * 50 < accent, "idle accent #316CF4 is gone from the hovered button: {idle_left} of {accent}");
        // the rest of the card keeps its idle colours (the button to the right stays red-outlined)
        assert_eq!(max_in(&img1, (0xF1, 0xC4, 0xC1), (x1 + 2, (x1 + 200).min(w as u32), y0.saturating_sub(2), y1 + 2)), max_in(&img0, (0xF1, 0xC4, 0xC1), (x1 + 2, (x1 + 200).min(w as u32), y0.saturating_sub(2), y1 + 2)), "destructive button border unchanged while the primary is hovered");
        // (c) pointer on the ordinary 取消 button (the INPUT_LINE border to the left of the primary)
        let (border_px, bx0, by0, bx1, by1) = bbox(&img0, (0xE4, 0xE9, 0xF0), 0, x0.saturating_sub(20), y0.saturating_sub(3), y1 + 4);
        assert!(border_px >= 40, "ordinary button border pixels left of the primary: {border_px} at {bx0},{by0}..{bx1},{by1}");
        assert!(bx1 - bx0 > 30 && (15..=40).contains(&(by1 - by0)), "ordinary button rect: {bx0},{by0}..{bx1},{by1}");
        let (ccx, ccy) = (((bx0 + bx1) as f32) / 2.0, ((by0 + by1) as f32) / 2.0);
        let (img2, _) = render_offscreen_at_pointer(make("hover-cancel"), w, h, Some((ccx, ccy))).expect("render hover cancel");
        let cancel_hover_fill = max_in(&img2, (0xF2, 0xF4, 0xF7), (bx0, bx1, by0, by1));
        let cancel_hover_border = max_in(&img2, (0xB8, 0xC4, 0xD3), (bx0, bx1, by0, by1));
        assert!(cancel_hover_fill > 100, "hovered ordinary button fill #F2F4F7: {cancel_hover_fill} px");
        assert!(cancel_hover_border >= 30, "hovered ordinary button border #B8C4D3: {cancel_hover_border} px");
        assert_eq!(max_in(&img2, (0x24, 0x5F, 0xD8), (x0, x1, y0, y1)), 0, "primary stays idle while the pointer is on 取消");
    }


    #[test]
    fn opening_help_starts_fresh_like_a_new_python_help_dialog() {
        let (dir, mut view) = dblclick_tests::demo_view("help-reset");
        view.dialog_state.help_topic = 3;
        view.dialog_state.help_search = "EEPROM".into();
        view.dialog_state.help_scroll = 120.0;
        let ctx = egui::Context::default();
        view.handle_action(&ctx, Action::Help);
        assert_eq!(view.dialog, Dialog::Help);
        assert_eq!(view.dialog_state.help_topic, 0, "topic 0 selected again");
        assert!(view.dialog_state.help_search.is_empty(), "search box cleared");
        assert_eq!(view.dialog_state.help_scroll, 0.0);
        let _ = std::fs::remove_dir_all(&dir);
    }

}

/// Device-card pressure text for the grid card: online snapshots are PSIA and go through the same
/// Python units.format_pressure conversion as view_state.absolute_text (kPa, 1 decimal); offline keeps
/// the historical placeholder.
pub(crate) fn grid_pressure_text(online: bool, pressure: Option<f64>) -> String {
    if online { alicat_core::units::format_pressure(pressure, "kPa") } else { "— kPa".to_string() }
}

/// Device-card pressure text for the list card: same Python format_pressure(snap.pressure, "kPa").
pub(crate) fn list_pressure_text(pressure: Option<f64>) -> String {
    alicat_core::units::format_pressure(pressure, "kPa")
}

#[cfg(test)]
mod pressure_text_tests {
    use super::*;

    #[test]
    fn card_pressure_text_matches_python_format_pressure() {
        // Python: format_pressure(14.89, "kPa") == "102.7 kPa", format_pressure(14.93, "kPa") == "102.9 kPa"
        assert_eq!(grid_pressure_text(true, Some(14.89)), "102.7 kPa");
        assert_eq!(grid_pressure_text(true, Some(14.93)), "102.9 kPa");
        assert_eq!(list_pressure_text(Some(14.89)), "102.7 kPa");
        assert_eq!(list_pressure_text(Some(14.93)), "102.9 kPa");
        // Demo SimulatorBus feeds 101.3 (same as Python simulator.py:23); Python prints "698.4 kPa".
        assert_eq!(grid_pressure_text(true, Some(101.3)), "698.4 kPa");
        assert_eq!(list_pressure_text(Some(101.3)), "698.4 kPa");
        // Offline / missing values.
        assert_eq!(grid_pressure_text(false, Some(14.89)), "— kPa");
        assert_eq!(grid_pressure_text(false, None), "— kPa");
        assert_eq!(list_pressure_text(None), "—");
    }
}
