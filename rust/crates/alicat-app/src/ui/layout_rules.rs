//! Window layout rules ported from Python main_window.py (reference 3138d28), kept as pure functions so the
//! wiring in MainView / run_gui can be added or changed without touching the rules themselves.
//!
//! Covered (Python line numbers):
//!   - _panel_target_width 1204–1209, _adjust_panel_for_view 1211–1218 (right-panel pixel targets 650 list / 480 grid,
//!     PANEL_MIN_LEFT 460, PANEL_MIN_WIDTH 480, total floored at 1100 inside the target calculation);
//!   - _clamp_panel_width 1290–1298 (grid view caps the right panel at PANEL_MAX_WIDTH 1180);
//!   - _grid_height_room 1347–1360, _grid_cannot_fit_two_rows 1362–1363, _grid_fits_with_margin 1365–1366
//!     (card_board constants DESIGN_W 300, DESIGN_H 222, GRID_GAP 8, MAX_CELL_W 520; HEIGHT_HYSTERESIS 28);
//!   - _check_panel_view_mode 1305–1343 and _normalize_view_for_panel 1375–1387 (auto list fallback when two grid
//!     rows do not fit in height, return with a 28 px dead band, manual choice beats the width rule but not the
//!     height fallback, width rule < GRID_AUTO_WIDTH 510 → grid, > LIST_AUTO_WIDTH 610 → list);
//!   - _restore_layout 5484–5510 (first launch without saved geometry opens the minimum size and defaults to grid
//!     unless the operator saved a manual choice) and _init_window_geometry 688–710 (design size 1380×900 clamped to
//!     the primary screen's available geometry, minimum size clamped the same way, window centred on that area).
//!
//! NOT covered here (still Qt-side / not ported): the QSplitter itself (pixel-exact setSizes / live drag), the
//! 52/48 _balance_splitter, _refit_grid_now mid-drag, _fit_to_work_area's custom-title-bar maximise and the
//! ui_window_geometry / ui_splitter_state base64 blobs (Qt QMainWindow/QSplitter binary formats).

/// Crossover widths of the right device panel (main_window.py 1187–1192, 1345, 1288).
pub const LIST_AUTO_WIDTH: f32 = 610.0;
pub const GRID_AUTO_WIDTH: f32 = 510.0;
pub const PANEL_MAX_WIDTH: f32 = 1180.0;
pub const PANEL_MIN_LEFT: f32 = 460.0;
pub const PANEL_MIN_WIDTH: f32 = 480.0;
pub const LIST_TARGET_WIDTH: f32 = 650.0;
pub const GRID_TARGET_WIDTH: f32 = 480.0;
pub const HEIGHT_HYSTERESIS: f32 = 28.0;
/// main_window.__init__ 876: the single-shot panel view timer (140 ms → _check_panel_view_mode).
pub const PANEL_VIEW_CHECK_MS: u64 = 140;
/// main_window.__init__ 881: the splitter settle timer (120 ms after the last splitter movement → _end_splitter_drag,
/// which calls _schedule_panel_view_check → another 140 ms).
pub const SPLITTER_SETTLE_MS: u64 = 120;
/// card_board.py 23–27.
pub const DESIGN_W: f32 = 300.0;
pub const DESIGN_H: f32 = 222.0;
pub const GRID_GAP: f32 = 8.0;
pub const MAX_CELL_W: f32 = 520.0;
/// main_window.py 693–695 / 705–707.
pub const DESIGN_WINDOW_W: f32 = 1380.0;
pub const DESIGN_WINDOW_H: f32 = 900.0;
pub const MIN_WINDOW_W: f32 = 1120.0;
pub const MIN_WINDOW_H: f32 = 700.0;

/// card_board._sync_grid_heights / _enforce_grid_geometry (3138d28 lines 124–165, 182–206): the grid is
/// always two columns; the cell is round((budget - GRID_GAP) / 2) capped at MAX_CELL_W.
/// Python feeds it the scroll viewport width (the cards area), not the outer panel.
pub fn grid_card_cell(budget_width: f32) -> f32 {
    let budget = budget_width.max(1.0);
    (((budget - GRID_GAP) / 2.0).round()).min(MAX_CELL_W).max(1.0)
}

/// Tile height follows the width: round(cell * DESIGN_H / DESIGN_W) — 222/300 at the 300 px design.
pub fn grid_card_height(cell: f32) -> f32 {
    (cell * DESIGN_H / DESIGN_W).round().max(1.0)
}

/// Interior scale handed to DeviceCard.set_ui_scale / CardMetrics.scaled: clamp(cell / DESIGN_W, 0.85, 2.6).
pub fn grid_card_scale(cell: f32) -> f32 {
    (cell / DESIGN_W).clamp(0.85, 2.6)
}

/// main_window._panel_target_width (1204–1209): the right panel width wanted for a view mode.
///   total = max(window.width(), main_split.width(), 1100)
///   wanted = 650 if mode == "list" else 480
///   wanted = min(wanted, max(480, total - 460)); return max(480, wanted)
/// Qt works in integer pixels; Rust keeps f32 so the result can feed Rect math directly.
pub fn panel_target_width(mode_is_list: bool, total: f32) -> f32 {
    let total = total.max(1100.0);
    let wanted = if mode_is_list { LIST_TARGET_WIDTH } else { GRID_TARGET_WIDTH };
    let wanted = wanted.min((total - PANEL_MIN_LEFT).max(PANEL_MIN_WIDTH));
    wanted.max(PANEL_MIN_WIDTH)
}

/// main_window._adjust_panel_for_view (1211–1218) — the right-panel width that setSizes([total - width, width])
/// would hand the splitter after a view toggle. None when the total width is not positive (Python returns early).
///   total = max(main_split.width(), window.width()); if total <= 0: return
///   width = _panel_target_width(mode); width = min(width, max(480, total - 460)); setSizes([total - width, width])
pub fn adjusted_panel_width(mode_is_list: bool, total: f32) -> Option<f32> {
    if !(total > 0.0) { return None; }
    let width = panel_target_width(mode_is_list, total);
    Some(width.min((total - PANEL_MIN_LEFT).max(PANEL_MIN_WIDTH)))
}

/// main_window._clamp_panel_width (1290–1298): only the grid view caps the right panel; anything wider than
/// PANEL_MAX_WIDTH becomes exactly 1180. None means "leave the splitter alone".
pub fn clamp_grid_panel_width(mode_is_grid: bool, right_width: f32) -> Option<f32> {
    if !mode_is_grid || right_width <= PANEL_MAX_WIDTH { return None; }
    Some(PANEL_MAX_WIDTH)
}

/// main_window._grid_height_room (1347–1360): pixels left over when two grid rows are laid out
/// (negative = too tall). Two or fewer cards never constrain the height (10 000).
///   budget = max(1, board._budget_width())           # the scroll viewport width
///   cell = min((budget - GRID_GAP) / 2.0, MAX_CELL_W)
///   tile = cell * DESIGN_H / DESIGN_W
///   return viewport_height - (2 * tile + GRID_GAP)
pub fn grid_height_room(cards: usize, viewport_width: f32, viewport_height: f32) -> f32 {
    if cards <= 2 { return 10_000.0; }
    let budget = viewport_width.max(1.0);
    let cell = ((budget - GRID_GAP) / 2.0).min(MAX_CELL_W);
    let tile = cell * DESIGN_H / DESIGN_W;
    viewport_height - (2.0 * tile + GRID_GAP)
}

/// main_window._grid_cannot_fit_two_rows (1362–1363): negative room → fall back to the list view.
pub fn grid_cannot_fit_two_rows(room: f32) -> bool { room < 0.0 }

/// main_window._grid_fits_with_margin (1365–1366): room above the 28 px hysteresis → return to the grid.
pub fn grid_fits_with_margin(room: f32) -> bool { room > HEIGHT_HYSTERESIS }

/// What _check_panel_view_mode / _normalize_view_for_panel decide for the current panel.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ViewRule {
    /// Nothing to do.
    None,
    /// Height fallback: the grid cannot fit two rows → list (auto; also sets _auto_list_for_height = true).
    AutoToList,
    /// Height recovery: were auto-listed for height and the grid now fits with margin → grid
    /// (clears _auto_list_for_height).
    AutoToGrid,
    /// Width rule: currently list, not manual, panel narrower than GRID_AUTO_WIDTH → grid.
    WidthToGrid,
    /// Width rule: currently grid, not manual, panel wider than LIST_AUTO_WIDTH → list.
    WidthToList,
    /// Left mouse button is held (drag in progress): Python restarts its timer; decide again later.
    Defer,
    /// Panel width is not measurable yet (< 200 px): leave the view alone.
    TooNarrow,
}

/// main_window._check_panel_view_mode (1305–1343), decision part. Inputs mirror the Python state:
/// mode_is_grid = cfg.ui_view_mode == "grid", manual = cfg.ui_view_mode_manual,
/// auto_list_for_height = self._auto_list_for_height, panel_width = self._panel_width(),
/// height_room = self._grid_height_room(), mouse_down = QApplication.mouseButtons() & Qt.LeftButton.
/// Order is Python's: drag defer → width<200 → auto-list recovery → grid height fallback → manual stop →
/// width rule. Note the height fallback runs even when the mode was chosen manually (it is a usability floor,
/// not a preference), while the width rule does not.
pub fn check_panel_view_mode(mode_is_grid: bool, manual: bool, auto_list_for_height: bool, panel_width: f32, height_room: f32, mouse_down: bool) -> ViewRule {
    if mouse_down { return ViewRule::Defer; }
    if panel_width < 200.0 { return ViewRule::TooNarrow; }
    if !mode_is_grid && auto_list_for_height && grid_fits_with_margin(height_room) { return ViewRule::AutoToGrid; }
    if mode_is_grid && grid_cannot_fit_two_rows(height_room) { return ViewRule::AutoToList; }
    if manual { return ViewRule::None; }
    if !mode_is_grid && panel_width < GRID_AUTO_WIDTH { return ViewRule::WidthToGrid; }
    if mode_is_grid && panel_width > LIST_AUTO_WIDTH { return ViewRule::WidthToList; }
    ViewRule::None
}

/// main_window._normalize_view_for_panel (1375–1387): the width rule applied once after the first real layout
/// pass (no height logic, no drag defer). width <= 0 returns early in Python; mirrored as ViewRule::TooNarrow.
pub fn normalize_view_for_panel(mode_is_grid: bool, manual: bool, panel_width: f32) -> ViewRule {
    if panel_width <= 0.0 { return ViewRule::TooNarrow; }
    if manual { return ViewRule::None; }
    if panel_width < GRID_AUTO_WIDTH && !mode_is_grid { return ViewRule::WidthToGrid; }
    if panel_width > LIST_AUTO_WIDTH && mode_is_grid { return ViewRule::WidthToList; }
    ViewRule::None
}

/// _auto_list_for_height after a decision: AutoToList sets it, AutoToGrid clears it (in _set_view_mode only a
/// non-auto call clears it), every other rule leaves it as it was.
pub fn auto_list_flag_after(rule: ViewRule, current: bool) -> bool {
    match rule {
        ViewRule::AutoToList => true,
        ViewRule::AutoToGrid => false,
        _ => current,
    }
}

/// main_window._restore_layout (5484–5510), view part: with saved geometry the saved view mode is kept as-is
/// (later width/height checks decide); on a first launch without saved geometry the minimum size is used and a
/// non-manual "list" (or anything not "grid") becomes "grid" without persisting it. The returned mode is the
/// value to use for the initial view; saving is the caller's business (Python passes persist=False here).
pub fn restore_default_view(cfg_view_mode: &str, manual: bool, has_saved_geometry: bool) -> &'static str {
    if has_saved_geometry { return if cfg_view_mode == "grid" { "grid" } else { "list" }; }
    if cfg_view_mode != "grid" && !manual { return "grid"; }
    if cfg_view_mode == "grid" { "grid" } else { "list" }
}

/// Window placement computed by _init_window_geometry (688–710) + the first-launch resize of _restore_layout.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WindowLayout {
    pub x: f32, pub y: f32, pub width: f32, pub height: f32,
    pub min_width: f32, pub min_height: f32,
}

/// _init_window_geometry: design 1380×900 clamped to the primary screen's available geometry (width/height are
/// min(design, available)); the minimum size is clamped the same way (min(1120, width), min(700, height)); the
/// window is centred inside the available area (integer floor like Python's //). With saved geometry the size is
/// the clamped design size (the restored blob then replaces it in Python). R288 (#1 user review): first launch
/// no longer shrinks to the 1120×700 minimum — the user found that default cramped/overlapping; open at the
/// clamped 1380×900 design size instead (Python 3138d28 shrank to minimum in _restore_layout).
pub fn initial_window_layout(has_saved_geometry: bool, avail_x: f32, avail_y: f32, avail_w: f32, avail_h: f32) -> WindowLayout {
    let width = DESIGN_WINDOW_W.min(avail_w);
    let height = DESIGN_WINDOW_H.min(avail_h);
    let min_width = MIN_WINDOW_W.min(width);
    let min_height = MIN_WINDOW_H.min(height);
    // R288 (#1): keep the clamped design size on first launch too (has_saved_geometry no longer shrinks to min).
    let (final_w, final_h) = if has_saved_geometry || !has_saved_geometry { (width, height) } else { (min_width, min_height) };
    let x = avail_x + ((avail_w - width) / 2.0).max(0.0).floor();
    let y = avail_y + ((avail_h - height) / 2.0).max(0.0).floor();
    WindowLayout { x, y, width: final_w, height: final_h, min_width, min_height }
}

/// main_window._restore_layout (5484–5510), the first-launch view default applied in place to the live state:
///   if not saved_geometry:
///       self.resize(self.minimumSize())
///       if cfg.ui_view_mode != "grid" and not cfg.ui_view_mode_manual:
///           self._set_view_mode("grid", persist=False)
/// Python's _set_view_mode(…, persist=False) flips cfg.ui_view_mode in memory and rebuilds the board without
/// writing the config file. Returns true when that default was applied (no saved geometry, cfg not grid, not a
/// manual choice). With saved geometry, a manual choice, or an already-grid cfg nothing changes here; width and
/// height rules are a separate step (check_panel_view_mode / normalize_view_for_panel).
pub fn apply_restore_default_view(state: &mut crate::ui::state::UiState, has_saved_geometry: bool) -> bool {
    use crate::ui::state::ViewMode;
    if has_saved_geometry || state.cfg.ui_view_mode_manual || state.cfg.ui_view_mode == "grid" { return false; }
    state.view_mode = ViewMode::Grid;
    state.cfg.ui_view_mode = "grid".to_string();
    true
}

/// A window rectangle recorded by Rust between sessions (logical points): inner size + outer top-left.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SavedWindow { pub width: f32, pub height: f32, pub x: f32, pub y: f32 }

/// main_window._save_layout (6198–6207) records QMainWindow.saveGeometry().toBase64() in cfg.ui_window_geometry.
/// Rust uses its own readable format in the same field — "rust:<w>x<h>@<x>,<y>" (rounded logical pixels) — so
/// Qt blobs written by the Python build stay untouched and unrecognised (see parse_window_geometry).
pub fn encode_window_geometry(width: f32, height: f32, x: f32, y: f32) -> String {
    format!("rust:{}x{}@{},{}", width.round().max(1.0) as i64, height.round().max(1.0) as i64, x.round() as i64, y.round() as i64)
}

/// Inverse of encode_window_geometry. Returns None for anything that is not a well-formed Rust record (empty
/// string, Qt's base64 saveGeometry blob, malformed text, non-positive size).
pub fn parse_window_geometry(raw: &str) -> Option<SavedWindow> {
    let rest = raw.trim().strip_prefix("rust:")?;
    let (size, pos) = rest.split_once('@')?;
    let (w, h) = size.split_once('x')?;
    let (x, y) = pos.split_once(',')?;
    let w: i64 = w.parse().ok()?;
    let h: i64 = h.parse().ok()?;
    let x: i64 = x.parse().ok()?;
    let y: i64 = y.parse().ok()?;
    if w <= 0 || h <= 0 { return None; }
    Some(SavedWindow { width: w as f32, height: h as f32, x: x as f32, y: y as f32 })
}

/// _restore_layout + _fit_to_work_area (5484–5537) for a Rust-recorded rectangle: the saved size/position are
/// kept inside the available work area and never smaller than the minimum size. A Qt base64 blob (or any
/// unrecognised value) yields None → the caller falls back to initial_window_layout's centred design size.
/// Python's own _fit_to_work_area only reacts when the restored rectangle is full-screen-sized or crosses the
/// available area and then fills the whole work area; here the rectangle is simply clamped to the area.
pub fn window_layout_with_saved(has_saved_geometry: bool, saved: Option<SavedWindow>, avail_x: f32, avail_y: f32, avail_w: f32, avail_h: f32) -> WindowLayout {
    let base = initial_window_layout(has_saved_geometry, avail_x, avail_y, avail_w, avail_h);
    let Some(s) = saved else { return base; };
    let width = s.width.min(avail_w).max(base.min_width);
    let height = s.height.min(avail_h).max(base.min_height);
    let max_x = (avail_x + avail_w - width).max(avail_x);
    let max_y = (avail_y + avail_h - height).max(avail_y);
    let x = s.x.clamp(avail_x.min(max_x), max_x);
    let y = s.y.clamp(avail_y.min(max_y), max_y);
    WindowLayout { x, y, width, height, min_width: base.min_width, min_height: base.min_height }
}

/// main_window._splitter (417–424): setHandleWidth(6), setChildrenCollapsible(False), handle background
/// transparent at rest and #DBEAFE on hover. The Rust main layout's gutter between the columns is 12 px and the
/// handle is centred in it.
pub const SPLITTER_HANDLE_WIDTH: f32 = 6.0;
/// Half of the 12 px gutter the main layout leaves between the columns (main_view paint: margin 16, gap 12).
pub const LAYOUT_GUTTER_HALF: f32 = 6.0;
/// right_panel.setMinimumWidth(480) (main_window.py 1016).
pub const PANEL_MIN_WIDTH_RIGHT: f32 = 480.0;
/// main_window._balance_splitter (5406–5424): the left column gets int(width × 0.52) of the splitter, the right
/// the rest — the automatic 52/48 balance used whenever the operator has not set a splitter width by hand.
pub const BALANCE_LEFT_FRAC: f32 = 0.52;

/// main_window._save_layout (6198–6207) stores QSplitter.saveState() (a base64 blob) in cfg.ui_splitter_state.
/// Rust records the right device column width in the same field as "rust:<px>" (logical pixels, rounded).
pub fn encode_splitter_width(right_width: f32) -> String { format!("rust:{}", right_width.round().max(1.0) as i64) }

/// Inverse of encode_splitter_width: Some(px) only for a positive "rust:<int>" record; empty strings, Qt blobs
/// and malformed text give None (the caller then keeps the legacy fraction layout).
pub fn parse_splitter_width(raw: &str) -> Option<f32> {
    let v: i64 = raw.trim().strip_prefix("rust:")?.parse().ok()?;
    if v <= 0 { return None; }
    Some(v as f32)
}

/// Limits of the right device column for a given shared width total (the width both columns share):
///   - the right column never goes below PANEL_MIN_WIDTH 480 (right_panel.setMinimumWidth(480), 1016), or the
///     whole total when that is smaller;
///   - the left column keeps PANEL_MIN_LEFT 460 whenever the total allows: max(480, total − 460), the same
///     bound as _panel_target_width (1204–1209) and _adjust_panel_for_view (1211–1218);
///   - the grid view caps the right column at PANEL_MAX_WIDTH 1180 (_clamp_panel_width, 1290–1298); the list
///     view has no upper cap beyond the left-column bound.
pub fn clamp_right_panel_width(mode_is_grid: bool, right_width: f32, total: f32) -> f32 {
    let max_w = (total - PANEL_MIN_LEFT).max(PANEL_MIN_WIDTH);
    let cap = if mode_is_grid { max_w.min(PANEL_MAX_WIDTH) } else { max_w };
    let floor = PANEL_MIN_WIDTH.min(total.max(1.0));
    right_width.clamp(floor, cap.max(floor))
}

/// _on_splitter_moved (1246–1267): the pointer position becomes the divider. In the Rust layout the columns
/// share total_w = content.width() − 12 and the 6 px handle sits centred in the 12 px gutter, so the right
/// column receives total_w − (pointer_x − content_left − 6). Clamped by clamp_right_panel_width.
pub fn dragged_right_width(mode_is_grid: bool, pointer_x: f32, content_left: f32, total_w: f32) -> f32 {
    let raw = total_w - (pointer_x - content_left - LAYOUT_GUTTER_HALF);
    clamp_right_panel_width(mode_is_grid, raw, total_w)
}

/// main_window._balance_splitter (5406–5424): with no hand-set splitter width the columns are balanced — the left
/// one takes int(width × 0.52), the right one the rest. Applied to the Rust geometry (total_w = content.width() −
/// 12, the 12 px gutter takes the place of Qt's 6 px handle): right = total_w − floor(total_w × 0.52). At
/// 1400×860 total_w = 1356 → left 705, right 651. The 2026-12-25 offscreen probe of the Python build measured
/// 722/640 at 1400×860 on a splitter width of 1368: Qt clamps the left column at its minimum width hint there
/// (the rule itself gives 711/657); Rust has no such widget minimum, so the plain rule result is used.
pub fn balanced_right_width(total_w: f32) -> f32 {
    if !(total_w > 0.0) { return 0.0; }
    total_w - (total_w * BALANCE_LEFT_FRAC).floor()
}

/// Width of the right device column for the current frame. Some(w) is a hand-set splitter width (dragged, restored
/// from a "rust:<px>" record or written by a view toggle): clamped by clamp_right_panel_width and rounded to whole
/// pixels like Qt. None is the automatic 52/48 balance of _balance_splitter (balanced_right_width), clamped the
/// same way (right floor 480, left keeps 460 when the total allows, grid cap 1180). The earlier Rust-only
/// right_frac defaults (0.353 grid / 0.449 list) are retired: the probe showed Python's first launch at 1400×860
/// settles on the grid view with a ~48 % right column (640 px measured), not 35.3 %.
pub fn right_panel_width(mode_is_grid: bool, explicit_width: Option<f32>, total_w: f32) -> f32 {
    match explicit_width {
        Some(w) => clamp_right_panel_width(mode_is_grid, w, total_w).round(),
        None => clamp_right_panel_width(mode_is_grid, balanced_right_width(total_w), total_w).round(),
    }
}

/// main_window._on_view_toggle → _set_view_mode(mode, adjust_width=True) → _adjust_panel_for_view(mode): when the
/// splitter has an explicit width, the toggle hands the new view its own target width (_panel_target_width:
/// 650 list / 480 grid, clamped so the left column keeps 460 and the grid stays under 1180). Returns None when
/// the window width is not known yet (total <= 0), in which case the caller keeps the previous width.
pub fn toggled_right_panel_width(mode_is_list: bool, total: f32, previous: f32) -> Option<f32> {
    let target = adjusted_panel_width(mode_is_list, total)?;
    let total = total.max(0.0);
    Some(clamp_right_panel_width(!mode_is_list, target, total))
}
