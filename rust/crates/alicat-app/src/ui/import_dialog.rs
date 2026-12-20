//! Excel import preview dialog (port of dialogs.ExcelImportDialog + dialogs.PreviewHeader):
//! a flat preview of every sheet of the workbook; clicking a column header toggles whether that
//! column is imported. "应用" hands the chosen letters per sheet to the caller (which filters the
//! condition table, restricts the table columns to the visible letters and persists
//! cfg.ui_sheet_columns[workbook_key]); "取消" leaves the current workbook untouched.

use crate::ui::state::source_cell_text;
use crate::ui::theme::{self, *};
use crate::ui::widgets::{self, Icon};
use alicat_core::excel::column_letter;
use alicat_core::model::WorkbookData;
use alicat_core::sheet_columns::SavedSheetColumns;
use egui::{Align2, Color32, CornerRadius, CursorIcon, Rect, Sense, Stroke, Ui, pos2, vec2};
use std::collections::{BTreeMap, BTreeSet};

pub const PREVIEW_ROWS: usize = 80;
const TAB_H: f32 = 34.0;
const HDR_H: f32 = 36.0;
const ROW_H: f32 = 24.0;
const ROWHEAD_W: f32 = 40.0;
const DIALOG_BG: Color32 = Color32::from_rgb(0xF6, 0xF8, 0xFB);
const GRID: Color32 = Color32::from_rgb(0xEE, 0xF2, 0xF6);
const SEL_HDR_BG: Color32 = Color32::from_rgb(0xEA, 0xF2, 0xFF);
const OFF_FG: Color32 = Color32::from_rgb(0x98, 0xA2, 0xB3);
const OFF_BG: Color32 = Color32::from_rgb(0xF8, 0xFA, 0xFC);
const CELL_FG: Color32 = Color32::from_rgb(0x34, 0x40, 0x54);
const HDR_TEXT: Color32 = Color32::from_rgb(0x66, 0x70, 0x85);
const TAB_BG: Color32 = Color32::from_rgb(0xF2, 0xF4, 0xF7);
const FIELD: Color32 = Color32::from_rgb(0xD0, 0xD5, 0xDD);
const RED_DOT: Color32 = Color32::from_rgb(0xF0, 0x4F, 0x45);

/// One preview row: the source Excel row number (vertical header) and the text of every column.
pub struct PreviewRow { pub source_row: i64, pub cells: Vec<String> }

/// One sheet page of the dialog: headers/letters, the checkbox state per column, the first
/// PREVIEW_ROWS rows and the scroll offsets.
pub struct SheetPreview {
    pub sheet: String,
    pub letters: Vec<String>,
    pub headers: Vec<String>,
    pub labels: Vec<String>,
    pub widths: Vec<f32>,
    pub selected: Vec<bool>,
    pub rows: Vec<PreviewRow>,
    pub scroll_x: f32,
    pub scroll_y: f32,
}

/// The dialog's working state (created by MainView::open_import_dialog once an Excel file was picked).
#[derive(Default)]
pub struct ImportState {
    pub data: Option<WorkbookData>,
    pub sheets: Vec<SheetPreview>,
    pub current: usize,
    pub inherit: bool,
    pub overridden: BTreeSet<String>,
    /// True when the dialog was opened from 显示列 for the workbook already loaded (reopen flow).
    pub from_current: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub enum ImportOutcome { Cancel, Apply(BTreeMap<String, BTreeSet<String>>) }

impl ImportState {
    /// ExcelImportDialog(data, initial, parent): "saved" is the workbook's cfg.ui_sheet_columns
    /// entry (letters upper-cased). When it is None nothing is checked — Python's comment: a
    /// startup auto-load displaying all columns is not a user choice, so the next import preview
    /// starts with no checks.
    pub fn open(&mut self, data: WorkbookData, saved: Option<&SavedSheetColumns>) {
        self.sheets.clear();
        self.current = 0;
        self.inherit = false;
        self.overridden.clear();
        self.from_current = false;
        for sheet in &data.sheets {
            let mut headers = data.headers.get(sheet).cloned().unwrap_or_default();
            if headers.is_empty() { headers = vec![String::new()]; }
            let wanted: BTreeSet<String> = saved
                .and_then(|s| s.get(sheet))
                .map(|letters| letters.iter().map(|l| l.to_uppercase()).collect())
                .unwrap_or_default();
            let letters: Vec<String> = (1..=headers.len()).map(|i| column_letter(i).to_uppercase()).collect();
            let labels: Vec<String> = letters.iter().zip(headers.iter()).map(|(letter, h)| {
                let name = h.trim();
                format!("{letter}  {}", if name.is_empty() { "（空表头）" } else { name })
            }).collect();
            let widths: Vec<f32> = headers.iter()
                .map(|h| (8.0 * h.chars().count().max(4) as f32 + 76.0).clamp(92.0, 190.0))
                .collect();
            let selected: Vec<bool> = letters.iter().map(|l| wanted.contains(l)).collect();
            let rows: Vec<PreviewRow> = data.conditions.iter().filter(|c| &c.sheet == sheet).take(PREVIEW_ROWS).map(|c| {
                let cells = letters.iter().map(|l| c.source_values.get(l)
                    .map(|v| source_cell_text(v).split_whitespace().collect::<Vec<_>>().join(" "))
                    .unwrap_or_default()).collect();
                PreviewRow { source_row: c.source_row, cells }
            }).collect();
            self.sheets.push(SheetPreview { sheet: sheet.clone(), letters, headers, labels, widths, selected, rows, scroll_x: 0.0, scroll_y: 0.0 });
        }
        self.data = Some(data);
    }

    pub fn close(&mut self) {
        self.data = None;
        self.sheets.clear();
        self.current = 0;
        self.inherit = false;
        self.overridden.clear();
        self.from_current = false;
    }

    pub fn is_open(&self) -> bool { self.data.is_some() }

    /// PreviewHeader.mousePressEvent -> _on_column_toggled: toggle one column of one sheet.
    pub fn toggle_column(&mut self, sheet_index: usize, col: usize) {
        let Some(sp) = self.sheets.get_mut(sheet_index) else { return; };
        let Some(cell) = sp.selected.get_mut(col) else { return; };
        *cell = !*cell;
        if self.inherit {
            if sheet_index != 0 {
                if let Some(name) = self.sheets.get(sheet_index).map(|s| s.sheet.clone()) { self.overridden.insert(name); }
            } else {
                self.propagate_inherit();
            }
        }
    }

    /// _propagate_inherit: every sheet that was not manually overridden copies the first sheet's
    /// selection (same column indexes, as in Python).
    pub fn propagate_inherit(&mut self) {
        if !self.inherit || self.sheets.is_empty() { return; }
        let base = self.sheets[0].selected.clone();
        for sp in self.sheets.iter_mut().skip(1) {
            if self.overridden.contains(&sp.sheet) { continue; }
            for (i, cell) in sp.selected.iter_mut().enumerate() {
                *cell = base.get(i).copied().unwrap_or(false);
            }
        }
    }

    /// inherit_btn.toggled -> _on_inherit_toggled.
    pub fn toggle_inherit(&mut self) {
        let overridden = self.overridden.clone();
        self.overridden.clear();
        self.inherit = !self.inherit;
        if self.inherit {
            self.propagate_inherit();
        } else {
            for sp in self.sheets.iter_mut().skip(1) {
                if overridden.contains(&sp.sheet) { continue; }
                sp.selected.fill(false);
            }
        }
    }

    /// _set_current: 当前表全选 / 当前表清空.
    pub fn set_current(&mut self, checked: bool) {
        let idx = self.current;
        let Some(sp) = self.sheets.get_mut(idx) else { return; };
        sp.selected.fill(checked);
        if self.inherit {
            if idx != 0 {
                let name = self.sheets[idx].sheet.clone();
                self.overridden.insert(name);
            } else {
                self.propagate_inherit();
            }
        }
    }

    /// _set_all: 全部全选 / 全部清空. With inherit on every sheet after the first becomes an override.
    pub fn set_all(&mut self, checked: bool) {
        for sp in self.sheets.iter_mut() { sp.selected.fill(checked); }
        if self.inherit && !self.sheets.is_empty() {
            self.overridden = self.sheets.iter().skip(1).map(|s| s.sheet.clone()).collect();
        }
    }

    /// _update_apply_state: the 应用 button is enabled iff any column of any sheet is checked.
    pub fn has_selection(&self) -> bool {
        self.sheets.iter().any(|s| s.selected.iter().any(|c| *c))
    }

    /// _apply: selected_columns = {sheet: {column letters of the checked columns}}.
    pub fn selected_columns(&self) -> BTreeMap<String, BTreeSet<String>> {
        self.sheets.iter().map(|sp| {
            let letters = sp.letters.iter().zip(sp.selected.iter()).filter(|(_, on)| **on).map(|(l, _)| l.clone()).collect();
            (sp.sheet.clone(), letters)
        }).collect()
    }

    /// _update_inherit_state: colour and tooltip of the inherit toggle.
    pub fn inherit_tone(&self) -> (Color32, &'static str) {
        if self.inherit && !self.overridden.is_empty() {
            (Color32::from_rgb(0xB5, 0x47, 0x08), "部分继承")
        } else if self.inherit {
            (Color32::from_rgb(0x17, 0x5C, 0xD3), "自动继承已开启")
        } else {
            (HDR_TEXT, "自动继承已关闭")
        }
    }
}

/// theme.draw_flat_check: white box with a #B8C4D3 border; checked is #316CF4 with a white tick.
fn draw_flat_check(p: &egui::Painter, r: Rect, on: bool) {
    if on {
        widgets::rounded(p, r, 3, ACCENT, None);
        p.line_segment([pos2(r.left() + 3.0, r.center().y), pos2(r.left() + 6.0, r.bottom() - 3.0)], Stroke::new(1.8, Color32::WHITE));
        p.line_segment([pos2(r.left() + 6.0, r.bottom() - 3.0), pos2(r.right() - 2.0, r.top() + 3.0)], Stroke::new(1.8, Color32::WHITE));
    } else {
        widgets::rounded(p, r, 3, Color32::WHITE, Some(Color32::from_rgb(0xB8, 0xC4, 0xD3)));
    }
}

/// Ghost button skin (_BTN_GHOST): white, 1px #D0D5DD border, radius 6, padding 6px 18px, #344054 semibold.
fn ghost_button(ui: &Ui, p: &egui::Painter, rect: Rect, label: &str, id: egui::Id) -> bool {
    let resp = ui.interact(rect, id, Sense::click());
    if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let fill = if resp.hovered() { Color32::from_rgb(0xF6, 0xF8, 0xFB) } else { Color32::WHITE };
    widgets::rounded(p, rect, 6, fill, Some(FIELD));
    widgets::text(p, rect.center(), Align2::CENTER_CENTER, label, theme::semibold(12.0), CELL_FG);
    resp.clicked()
}

/// Paint the dialog inside rect. Returns an outcome for the caller to apply.
pub fn paint(ui: &mut Ui, rect: Rect, import: &mut ImportState) -> Option<ImportOutcome> {
    let p = ui.painter_at(rect);
    p.rect_filled(rect, CornerRadius::same(12), DIALOG_BG);
    p.rect_stroke(rect, CornerRadius::same(12), Stroke::new(1.0, LINE), egui::StrokeKind::Inside);
    // ---- header (red dot closes, like the other Rust dialogs) ----
    let cy = rect.top() + 28.0;
    p.circle_filled(pos2(rect.left() + 22.0, cy), 5.0, RED_DOT);
    let dot = Rect::from_center_size(pos2(rect.left() + 22.0, cy), vec2(18.0, 18.0));
    let dresp = ui.interact(dot, ui.id().with("import_dlg_dot"), Sense::click());
    if dresp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    widgets::text(&p, pos2(rect.left() + 38.0, cy), Align2::LEFT_CENTER, "导入 Excel — 预览与选择列", theme::semibold(13.5), INK);
    if dresp.clicked() { return Some(ImportOutcome::Cancel); }
    if import.data.is_none() { return None; }
    let path_raw = import.data.as_ref().map(|d| d.path.clone()).unwrap_or_default();
    let left = rect.left() + 16.0;
    let right = rect.right() - 16.0;
    let width = right - left;

    // ---- path row: data.path (11px #98A2B3) + "预览前 80 行" (10.5px #B0B8C4) ----
    let path_y = rect.top() + 60.0;
    let note = format!("预览前 {}", PREVIEW_ROWS);
    let note_font = theme::regular(10.5);
    let note_w = widgets::text_width(ui, &note, &note_font);
    widgets::text(&p, pos2(right, path_y), Align2::RIGHT_CENTER, &note, note_font, Color32::from_rgb(0xB0, 0xB8, 0xC4));
    let path_font = theme::regular(11.0);
    let path_text = widgets::elide(ui, &path_raw, &path_font, (width - note_w - 12.0).max(60.0));
    widgets::text(&p, pos2(left, path_y), Align2::LEFT_CENTER, &path_text, path_font, OFF_FG);

    // ---- sheet tabs (QTabBar) + inherit toggle ----
    let tabs_y = rect.top() + 76.0;
    let tab_font = theme::regular(12.0);
    let tab_sel_font = theme::semibold(12.0);
    let tab_ws: Vec<f32> = import.sheets.iter().map(|sp| widgets::text_width(ui, &sp.sheet, &tab_sel_font) + 32.0).collect();
    let gap = 2.0f32;
    let mut cum: Vec<f32> = Vec::new();
    let mut acc = 0.0f32;
    for w in &tab_ws { cum.push(acc); acc += w + gap; }
    let total_tabs = (acc - gap).max(0.0);
    let avail = (width - 26.0 - 6.0).max(40.0);
    let cur = import.current.min(import.sheets.len().saturating_sub(1));
    let cur_end = cum.get(cur).copied().unwrap_or(0.0) + tab_ws.get(cur).copied().unwrap_or(0.0);
    let offset = if total_tabs <= avail { 0.0 } else { (cur_end + 2.0 - avail).clamp(0.0, total_tabs - avail) };
    let mut clicked_tab: Option<usize> = None;
    for (i, sp) in import.sheets.iter().enumerate() {
        let tx0 = left + cum[i] - offset;
        let tx1 = tx0 + tab_ws[i];
        if tx1 <= left || tx0 >= left + avail { continue; }
        let clip = Rect::from_min_max(pos2(left.max(tx0), tabs_y), pos2((left + avail).min(tx1), tabs_y + TAB_H));
        let tp = p.with_clip_rect(clip);
        let r = Rect::from_min_size(pos2(tx0, tabs_y), vec2(tab_ws[i], TAB_H));
        let resp = ui.interact(clip, ui.id().with(("import_tab", i)), Sense::click());
        if i == cur {
            tp.rect_filled(r, CornerRadius::ZERO, Color32::WHITE);
            tp.rect_filled(Rect::from_min_max(pos2(tx0, tabs_y + TAB_H - 2.0), pos2(tx1, tabs_y + TAB_H)), CornerRadius::ZERO, ACCENT);
            widgets::text(&tp, r.center(), Align2::CENTER_CENTER, &sp.sheet, tab_sel_font.clone(), Color32::from_rgb(0x10, 0x18, 0x28));
        } else {
            let hover = resp.hovered();
            tp.rect_filled(r, CornerRadius::ZERO, if hover { Color32::from_rgb(0xEA, 0xF0, 0xF7) } else { TAB_BG });
            widgets::text(&tp, r.center(), Align2::CENTER_CENTER, &sp.sheet, tab_font.clone(), if hover { CELL_FG } else { HDR_TEXT });
        }
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if resp.clicked() { clicked_tab = Some(i); }
    }
    let bar_w = total_tabs.min(avail);
    let inh_x = (left + bar_w + 6.0).min(right - 26.0);
    let inh = Rect::from_min_size(pos2(inh_x, tabs_y + (TAB_H - 26.0) / 2.0), vec2(26.0, 26.0));
    let ir = ui.interact(inh, ui.id().with("import_inherit"), Sense::click());
    if ir.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); p.rect_filled(inh, CornerRadius::same(4), TAB_BG); }
    let (tone, tip) = import.inherit_tone();
    widgets::icon(&p, Rect::from_center_size(inh.center(), vec2(16.0, 16.0)), Icon::Inherit, tone, 1.4);
    let ir = ir.on_hover_text(tip);
    if clicked_tab.is_some() { let target = clicked_tab.unwrap(); if target < import.sheets.len() { import.current = target; } }
    if ir.clicked() { import.toggle_inherit(); }

    // ---- geometry of the table, the action row and the footer ----
    let table_top = tabs_y + TAB_H + 7.0;
    let footer_y = rect.bottom() - 12.0 - 32.0;
    let actions_y = footer_y - 10.0 - 30.0;
    let table = Rect::from_min_max(pos2(left, table_top), pos2(right, actions_y - 9.0));
    let btn_font = theme::semibold(12.0);

    // ---- preview table ----
    let mut clicked_col: Option<usize> = None;
    if !import.sheets.is_empty() {
        let cur = import.current.min(import.sheets.len() - 1);
        let sp = &mut import.sheets[cur];
        let tp = p.with_clip_rect(table);
        tp.rect_filled(table, CornerRadius::ZERO, Color32::WHITE);
        let body_w = (table.width() - ROWHEAD_W).max(10.0);
        let body_h = (table.height() - HDR_H).max(10.0);
        let total_w: f32 = sp.widths.iter().sum();
        let max_sx = (total_w - body_w).max(0.0);
        let total_h = sp.rows.len() as f32 * ROW_H;
        let max_sy = (total_h - body_h).max(0.0);
        sp.scroll_x = sp.scroll_x.clamp(0.0, max_sx);
        sp.scroll_y = sp.scroll_y.clamp(0.0, max_sy);
        if ui.rect_contains_pointer(table) {
            let (dy, dx, shift) = ui.ctx().input(|i| (i.smooth_scroll_delta.y, i.smooth_scroll_delta.x, i.modifiers.shift));
            // ShiftWheelFilter: shift + wheel scrolls the columns; otherwise the rows
            if shift && dy != 0.0 { sp.scroll_x = (sp.scroll_x - dy).clamp(0.0, max_sx); }
            else {
                if dy != 0.0 { sp.scroll_y = (sp.scroll_y - dy).clamp(0.0, max_sy); }
                if dx != 0.0 { sp.scroll_x = (sp.scroll_x + dx).clamp(0.0, max_sx); }
            }
        }
        // corner (row-header column above the preview header)
        let corner = Rect::from_min_size(table.min, vec2(ROWHEAD_W, HDR_H));
        tp.rect_filled(corner, CornerRadius::ZERO, Color32::WHITE);
        tp.line_segment([pos2(corner.left(), corner.bottom() - 0.5), pos2(corner.right(), corner.bottom() - 0.5)], Stroke::new(1.0, GRID));
        tp.line_segment([pos2(corner.right() - 0.5, corner.top()), pos2(corner.right() - 0.5, table.bottom())], Stroke::new(1.0, GRID));
        // column headers (PreviewHeader.paintSection)
        let hdr_clip = Rect::from_min_max(pos2(table.left() + ROWHEAD_W, table.top()), pos2(table.right(), table.top() + HDR_H));
        let hp = p.with_clip_rect(hdr_clip);
        let mut x = table.left() + ROWHEAD_W - sp.scroll_x;
        for ci in 0..sp.widths.len() {
            let w = sp.widths[ci];
            let (x0, x1) = (x, x + w);
            x = x1;
            if x1 <= hdr_clip.left() || x0 >= hdr_clip.right() { continue; }
            let r = Rect::from_min_max(pos2(x0, table.top()), pos2(x1, table.top() + HDR_H));
            let selected = sp.selected.get(ci).copied().unwrap_or(false);
            hp.rect_filled(r, CornerRadius::ZERO, if selected { SEL_HDR_BG } else { Color32::WHITE });
            hp.line_segment([pos2(r.left(), r.bottom() - 0.5), pos2(r.right(), r.bottom() - 0.5)], Stroke::new(1.0, GRID));
            draw_flat_check(&hp, Rect::from_min_size(pos2(x0 + 8.0, r.center().y - 7.0), vec2(14.0, 14.0)), selected);
            let font = if selected { theme::semibold(12.0) } else { theme::regular(12.0) };
            let label = widgets::elide(ui, sp.labels.get(ci).map(String::as_str).unwrap_or(""), &font, (x1 - 36.0).max(10.0));
            widgets::text(&hp, pos2(x0 + 30.0, r.center().y), Align2::LEFT_CENTER, &label, font, if selected { ACCENT_TEXT } else { HDR_TEXT });
            let hit = Rect::from_min_max(pos2(x0.max(hdr_clip.left()), r.top()), pos2(x1.min(hdr_clip.right()), r.bottom()));
            let resp = ui.interact(hit, ui.id().with(("import_col", cur, ci)), Sense::click());
            if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            if resp.clicked() { clicked_col = Some(ci); }
        }
        // row header (source Excel row numbers)
        let rh_clip = Rect::from_min_max(pos2(table.left(), table.top() + HDR_H), pos2(table.left() + ROWHEAD_W, table.bottom()));
        let rhp = p.with_clip_rect(rh_clip);
        let first_row = (sp.scroll_y / ROW_H).floor().max(0.0) as usize;
        for ri in first_row..sp.rows.len() {
            let y = table.top() + HDR_H + ri as f32 * ROW_H - sp.scroll_y;
            if y >= rh_clip.bottom() { break; }
            let cell = Rect::from_min_size(pos2(table.left(), y), vec2(ROWHEAD_W, ROW_H));
            rhp.line_segment([pos2(cell.left(), cell.top()), pos2(cell.right() - 0.5, cell.top())], Stroke::new(1.0, GRID));
            rhp.line_segment([pos2(cell.left(), cell.bottom() - 0.5), pos2(cell.right() - 0.5, cell.bottom() - 0.5)], Stroke::new(1.0, GRID));
            widgets::text(&rhp, cell.center(), Align2::CENTER_CENTER, &sp.rows[ri].source_row.to_string(), theme::regular(11.0), MUTED_TEXT);
        }
        // cells (tinted per column: selected -> #344054 on #FFFFFF, else #98A2B3 on #F8FAFC)
        let body_clip = Rect::from_min_max(pos2(table.left() + ROWHEAD_W, table.top() + HDR_H), table.max);
        let bp = p.with_clip_rect(body_clip);
        let inner_y = body_clip.top() + 1.0;
        let rf = theme::regular(12.0);
        for ri in first_row..sp.rows.len() {
            let y = inner_y + ri as f32 * ROW_H - sp.scroll_y;
            if y >= body_clip.bottom() { break; }
            if y + ROW_H <= body_clip.top() { continue; }
            let mut x = body_clip.left() - sp.scroll_x;
            for ci in 0..sp.widths.len() {
                let w = sp.widths[ci];
                let (x0, x1) = (x, x + w);
                x = x1;
                if x1 <= body_clip.left() || x0 >= body_clip.right() { continue; }
                let selected = sp.selected.get(ci).copied().unwrap_or(false);
                let cell = Rect::from_min_max(pos2(x0, y), pos2(x1, y + ROW_H));
                bp.rect_filled(cell, CornerRadius::ZERO, if selected { Color32::WHITE } else { OFF_BG });
                bp.line_segment([pos2(x0, cell.bottom() - 0.5), pos2(x1, cell.bottom() - 0.5)], Stroke::new(1.0, GRID));
                bp.line_segment([pos2(x1 - 0.5, cell.top()), pos2(x1 - 0.5, cell.bottom())], Stroke::new(1.0, GRID));
                let text = sp.rows[ri].cells.get(ci).map(String::as_str).unwrap_or("");
                if !text.is_empty() {
                    let el = widgets::elide(ui, text, &rf, (w - 14.0).max(8.0));
                    widgets::text(&bp, pos2(x0 + 6.0, y + ROW_H / 2.0), Align2::LEFT_CENTER, &el, rf.clone(), if selected { CELL_FG } else { OFF_FG });
                }
            }
        }
        // thin scroll indicators (rounded scrollbars)
        if max_sy > 0.0 {
            let th = (body_h * body_h / total_h).max(24.0);
            let ty = table.top() + HDR_H + (body_h - th) * (sp.scroll_y / max_sy).clamp(0.0, 1.0);
            tp.rect_filled(Rect::from_min_size(pos2(table.right() - 9.0, ty), vec2(5.0, th)), CornerRadius::same(2), Color32::from_rgb(0xD5, 0xDC, 0xE6));
        }
        if max_sx > 0.0 {
            let tw = (body_w * body_w / total_w).max(24.0);
            let tx = table.left() + ROWHEAD_W + (body_w - tw) * (sp.scroll_x / max_sx).clamp(0.0, 1.0);
            tp.rect_filled(Rect::from_min_size(pos2(tx, table.bottom() - 8.0), vec2(tw, 5.0)), CornerRadius::same(2), Color32::from_rgb(0xD5, 0xDC, 0xE6));
        }
    }
    if let Some(ci) = clicked_col {
        let cur = import.current.min(import.sheets.len().saturating_sub(1));
        import.toggle_column(cur, ci);
    }

    // ---- action row: 当前表全选 / 当前表清空 / 全部全选 / 全部清空 ----
    let mut bx = left;
    for (i, label) in ["当前表全选", "当前表清空", "全部全选", "全部清空"].iter().enumerate() {
        let w = widgets::text_width(ui, label, &btn_font) + 36.0;
        let r = Rect::from_min_size(pos2(bx, actions_y), vec2(w, 30.0));
        if ghost_button(ui, &p, r, label, ui.id().with(("import_act", i))) {
            match i { 0 => import.set_current(true), 1 => import.set_current(false), 2 => import.set_all(true), _ => import.set_all(false) }
        }
        bx += w + 6.0;
    }

    // ---- footer: 取消 (ghost) + 应用 (primary, enabled iff any column is checked) ----
    let cancel_w = widgets::text_width(ui, "取消", &btn_font) + 36.0;
    let apply_w = widgets::text_width(ui, "应用", &btn_font) + 36.0;
    let apply_r = Rect::from_min_size(pos2(right - apply_w, footer_y), vec2(apply_w, 32.0));
    let cancel_r = Rect::from_min_size(pos2(right - apply_w - 8.0 - cancel_w, footer_y), vec2(cancel_w, 32.0));
    if ghost_button(ui, &p, cancel_r, "取消", ui.id().with("import_cancel")) { return Some(ImportOutcome::Cancel); }
    let can_apply = import.has_selection();
    let ar = ui.interact(apply_r, ui.id().with("import_apply"), Sense::click());
    if ar.hovered() && can_apply { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let fill = if !can_apply { FIELD } else if ar.hovered() { Color32::from_rgb(0x24, 0x5F, 0xD8) } else { ACCENT };
    widgets::rounded(&p, apply_r, 6, fill, None);
    widgets::text(&p, apply_r.center(), Align2::CENTER_CENTER, "应用", btn_font, Color32::WHITE);
    if ar.clicked() && can_apply { return Some(ImportOutcome::Apply(import.selected_columns())); }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use alicat_core::model::Condition;
    use serde_json::json;

    fn workbook() -> WorkbookData {
        let mk = |sheet: &str, row: i64, a: &str| Condition {
            index: row, condition_id: format!("{sheet}-{row}"), sheet: sheet.to_string(), source_row: row,
            source_values: BTreeMap::from([("A".to_string(), json!(a)), ("B".to_string(), json!(row)), ("C".to_string(), json!("  x   y "))]),
            ..Condition::default()
        };
        let mut headers: BTreeMap<String, Vec<String>> = BTreeMap::new();
        headers.insert("甲表".into(), vec!["序号".into(), "压力 P (kPa)".into(), "稀释剂".into(), "".into()]);
        headers.insert("乙表".into(), vec!["序号".into(), "压力".into(), "".into()]);
        WorkbookData {
            path: "C:\\data\\book.xlsx".into(), layout: "auto".into(),
            conditions: vec![mk("甲表", 1, "a1"), mk("甲表", 2, "a2"), mk("乙表", 5, "b5")],
            sheets: vec!["甲表".into(), "乙表".into()], headers,
            display_columns: Vec::new(), warnings: Vec::new(), errors: Vec::new(),
            max_by_device: BTreeMap::new(), stats: serde_json::Value::Null, dwell_column: String::new(),
        }
    }

    #[test]
    fn open_without_saved_selection_checks_nothing_and_builds_the_preview() {
        let mut d = ImportState::default();
        d.open(workbook(), None);
        assert!(d.is_open());
        assert_eq!(d.sheets.len(), 2);
        assert!(!d.has_selection(), "a new import starts with no checks");
        assert!(d.selected_columns().values().all(|s| s.is_empty()));
        let s0 = &d.sheets[0];
        assert_eq!(s0.letters, vec!["A", "B", "C", "D"]);
        assert_eq!(s0.labels, vec!["A  序号", "B  压力 P (kPa)", "C  稀释剂", "D  （空表头）"]);
        // width = max(92, min(190, 8*max(4,len)+76)) on the raw header length
        assert_eq!(s0.widths, vec![108.0, 156.0, 108.0, 108.0]); // 8*max(4,len)+76, clamped to 92..190
        // only this sheet's conditions, first 80, cells whitespace-normalized
        assert_eq!(s0.rows.len(), 2);
        assert_eq!(s0.rows[0].source_row, 1);
        assert_eq!(s0.rows[0].cells, vec!["a1", "1", "x y", ""]);
        assert_eq!(d.sheets[1].rows.len(), 1);
        assert_eq!(d.sheets[1].rows[0].source_row, 5);
        assert_eq!(d.sheets[1].labels[2], "C  （空表头）");
    }

    #[test]
    fn saved_selection_checks_the_saved_letters_only() {
        let mut saved: SavedSheetColumns = BTreeMap::new();
        saved.insert("甲表".into(), vec!["c".into(), "A".into(), "Z".into()]);
        let mut d = ImportState::default();
        d.open(workbook(), Some(&saved));
        assert_eq!(d.sheets[0].selected, vec![true, false, true, false]);
        assert_eq!(d.sheets[1].selected, vec![false, false, false], "sheet missing from the saved map starts unchecked");
        assert_eq!(d.selected_columns()["甲表"].iter().cloned().collect::<Vec<_>>(), vec!["A", "C"]);
        assert!(d.has_selection());
    }

    #[test]
    fn toggling_columns_and_the_all_or_current_actions() {
        let mut d = ImportState::default();
        d.open(workbook(), None);
        d.toggle_column(0, 1);
        assert_eq!(d.sheets[0].selected, vec![false, true, false, false]);
        assert_eq!(d.selected_columns()["甲表"].iter().cloned().collect::<Vec<_>>(), vec!["B"]);
        assert_eq!(d.inherit_tone().0, HDR_TEXT, "inherit off -> grey");
        // 当前表全选 / 清空 affect only the current sheet
        d.current = 1;
        d.set_current(true);
        assert_eq!(d.sheets[1].selected, vec![true, true, true]);
        assert_eq!(d.sheets[0].selected, vec![false, true, false, false]);
        d.set_current(false);
        assert_eq!(d.sheets[1].selected, vec![false, false, false]);
        assert!(d.has_selection(), "the first sheet still has its column B checked");
        d.set_all(false);
        assert!(!d.has_selection());
        // 全部全选 / 全部清空
        d.set_all(true);
        assert!(d.sheets.iter().all(|s| s.selected.iter().all(|c| *c)));
        d.set_all(false);
        assert!(!d.has_selection());
        // a column index outside the sheet is ignored
        d.toggle_column(0, 9);
        d.toggle_column(9, 0);
        assert!(!d.has_selection());
    }

    #[test]
    fn inherit_propagates_overrides_and_reports_its_tone_like_python() {
        let mut d = ImportState::default();
        d.open(workbook(), None);
        d.toggle_column(0, 0);
        d.toggle_column(0, 2);
        d.toggle_inherit();
        assert!(d.inherit);
        // 乙表 copies 甲表's indexes (columns 0 and 2 of its three)
        assert_eq!(d.sheets[1].selected, vec![true, false, true]);
        assert_eq!(d.inherit_tone().1, "自动继承已开启");
        // toggling a column on the first sheet propagates again
        d.toggle_column(0, 2); // off
        assert_eq!(d.sheets[1].selected, vec![true, false, false]);
        // a manual change on another sheet is an override and stays when the first sheet changes
        d.toggle_column(1, 1);
        assert_eq!(d.inherit_tone().1, "部分继承");
        d.toggle_column(0, 1); // first sheet now A, B
        assert_eq!(d.sheets[1].selected, vec![true, true, false], "override kept (B), inherit did not touch it");
        // switching inherit off: overridden sheets keep their choice, auto-inherited ones are cleared
        d.toggle_inherit();
        assert!(!d.inherit);
        assert_eq!(d.inherit_tone().1, "自动继承已关闭");
        assert_eq!(d.sheets[0].selected, vec![true, true, false, false], "first sheet untouched");
        assert_eq!(d.sheets[1].selected, vec![true, true, false], "was overridden -> kept");
        // re-enable: 甲表 selected has 2 columns -> 乙表 gets indexes 0,1
        d.toggle_inherit();
        assert_eq!(d.sheets[1].selected, vec![true, true, false]);
        assert_eq!(d.inherit_tone().1, "自动继承已开启");
        // 全部全选 with inherit on marks every following sheet overridden
        d.set_all(true);
        assert_eq!(d.inherit_tone().1, "部分继承");
        // 当前表清空 on the first sheet with inherit on re-propagates (overrides still block)
        d.current = 0;
        d.set_current(false);
        assert_eq!(d.sheets[0].selected, vec![false; 4]);
        assert_eq!(d.sheets[1].selected, vec![true, true, true], "overridden sheet keeps all");
    }

    #[test]
    fn without_inherit_other_sheets_are_independent() {
        let mut d = ImportState::default();
        d.open(workbook(), None);
        d.toggle_column(0, 0);
        assert_eq!(d.sheets[1].selected, vec![false, false, false]);
        d.current = 1;
        d.set_current(true);
        assert_eq!(d.sheets[1].selected, vec![true, true, true]);
        assert_eq!(d.inherit_tone().1, "自动继承已关闭");
        d.close();
        assert!(!d.is_open());
        assert!(d.sheets.is_empty() && !d.has_selection());
    }
}
