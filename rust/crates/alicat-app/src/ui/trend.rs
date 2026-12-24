//! Port of Python ui/trend.py (reference 3138d28): the device-card flow trend chart.
//!
//! Data half: TrendPoint plus the sample ring the cards read (main_window._append_trends → UiState.trend_history).
//! Painting half: FlowTrendChart — actual flow as a solid identity-coloured polyline with a soft gradient area,
//! the set-point as a dashed *historical* step line (never a fabricated current-value line), a faint temperature
//! band in compact mode, and the empty states 等待数据 / 已断开 / 采集中…. In the live app the chart is placed in
//! the list card's lower-right body (Python builds it in the list layout only; the grid layout hides it).

use eframe::egui::{pos2, vec2, Align2, Color32, Painter, Pos2, Rect, Shape, Stroke};

use crate::ui::theme;
use crate::ui::widgets;
use crate::ui::flow_gauge::mix_with_white;

/// FlowTrendChart.setToolTip: 「实际流量实线 · 设定流量虚线 · 最近 60 秒」 (the literal says 60 s whatever window_s is).
pub const TOOLTIP: &str = "实际流量实线 · 设定流量虚线 · 最近 60 秒";
/// FlowTrendChart.__init__: window_s = max(10.0, float(window_s)).
pub const MIN_WINDOW_S: f64 = 10.0;
/// QColor("#AEB8C6") — the range-endpoint labels in the full chart's 34 px gutter.
pub const AXIS_COLOR: Color32 = Color32::from_rgb(0xAE, 0xB8, 0xC6);
/// QColor("#EDF1F6") — the 1 px baseline under the full plot.
pub const BASELINE_COLOR: Color32 = Color32::from_rgb(0xED, 0xF1, 0xF6);
/// QColor("#98A2B3") — the 等待数据 / 已断开 empty-state text.
pub const EMPTY_COLOR: Color32 = Color32::from_rgb(0x98, 0xA2, 0xB3);
/// QColor("#B0BAC9") — the 采集中… text while the full chart has fewer than two real samples.
pub const COLLECTING_COLOR: Color32 = Color32::from_rgb(0xB0, 0xBA, 0xC9);
/// QColor("#B5C0CE") — the compact chart's temperature trace.
pub const TEMPERATURE_COLOR: Color32 = Color32::from_rgb(0xB5, 0xC0, 0xCE);
/// ui/trend.py TrendPoint: one trend-history sample. `t` is monotonic seconds; actual/setpoint/temperature are
/// None for a gap sample recorded while the device was offline/absent (`online == false`).
#[derive(Clone, Debug, PartialEq)]
pub struct TrendPoint {
    pub t: f64,
    pub actual: Option<f64>,
    pub setpoint: Option<f64>,
    pub temperature: Option<f64>,
    pub online: bool,
}


// ---------------------------------------------------------------------------------------------- geometry (pure)

/// trend.py _axis_text: compact axis label for the 34 px gutter — no trailing zeros.
/// |v| >= 1000 → no decimals; >= 10 → one decimal; else two decimals.
pub fn axis_text(value: f64) -> String {
    let magnitude = value.abs();
    if magnitude >= 1000.0 { format!("{value:.0}") }
    else if magnitude >= 10.0 { format!("{value:.1}") }
    else { format!("{value:.2}") }
}

/// trend.py FlowTrendChart._window: the right edge is the newest sample ("now") and the left edge grows
/// until the configured window is full. Only samples that carry a reading define the visible span (online
/// with an actual, else online with a set-point, else every sample), so reconnect gaps do not push the first
/// point off the left edge. Returns (x0, x1).
pub fn chart_window(points: &[TrendPoint], window_s: f64) -> (f64, f64) {
    let window_s = window_s.max(MIN_WINDOW_S);
    if points.is_empty() { return (0.0, window_s); }
    let stamps_of = |pred: &dyn Fn(&TrendPoint) -> bool| -> Vec<f64> {
        points.iter().filter(|p| pred(p)).map(|p| p.t).collect()
    };
    let mut stamps = stamps_of(&|p| p.online && p.actual.is_some());
    if stamps.is_empty() { stamps = stamps_of(&|p| p.online && p.setpoint.is_some()); }
    if stamps.is_empty() { stamps = stamps_of(&|_| true); }
    let end = stamps.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    let start = stamps.iter().cloned().fold(f64::INFINITY, f64::min);
    let span = (end - start).max(0.0);
    let width = window_s.min(span.max(1.0));
    (end - width, end)
}

/// trend.py _range: padded value range for a set of readings; empty → (0, 1). A flat series gets a
/// proportional pad (at least 0.02); a varying one gets 18 % of its spread (at least 0.5 % of the value, 0.01).
pub fn value_range(values: &[f64]) -> (f64, f64) {
    if values.is_empty() { return (0.0, 1.0); }
    let low = values.iter().cloned().fold(f64::INFINITY, f64::min);
    let high = values.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    if high - low < 1e-9 {
        let pad = (high.abs() * 0.01).max(0.02);
        return (low - pad, high + pad);
    }
    let pad = ((high - low) * 0.18).max(high.abs() * 0.005).max(0.01);
    (low - pad, high + pad)
}

/// trend.py _range_values: scale the y-axis to the actual trace inside the visible window (set-point only
/// as a fallback when there is no actual sample), dropping the leading zero run of a freshly opened card
/// (a brief 0 before the first real measurement) while genuine later zeros stay visible.
pub fn range_values(points: &[TrendPoint], window_s: f64) -> Vec<f64> {
    let (x0, x1) = chart_window(points, window_s);
    let visible: Vec<&TrendPoint> = points.iter()
        .filter(|p| p.online && p.t >= x0 - 1e-6 && p.t <= x1 + 1e-6)
        .collect();
    let actual: Vec<f64> = visible.iter().filter_map(|p| p.actual).collect();
    if !actual.is_empty() {
        let start = actual.iter().position(|v| v.abs() > 1e-9).unwrap_or(0);
        return actual[start..].to_vec();
    }
    visible.iter().filter_map(|p| p.setpoint).collect()
}

/// trend.py _project: x position of time t inside the plot rect (0..1 clamped).
pub fn project_x(t: f64, plot: Rect, x0: f64, x1: f64) -> f32 {
    let x = if x1 <= x0 { 0.0 } else { (t - x0) / (x1 - x0) };
    plot.left() + (x.clamp(0.0, 1.0) as f32) * plot.width()
}

/// trend.py _line_points: the actual-flow trace as points (None marks the dropped leading zero run so the
/// stroke breaks there). Only online samples with an actual inside the window take part.
pub fn actual_line_points(points: &[TrendPoint], plot: Rect, x0: f64, x1: f64, low: f64, high: f64) -> Vec<Option<Pos2>> {
    let span = (high - low).max(1e-9);
    let visible: Vec<&TrendPoint> = points.iter()
        .filter(|p| p.online && p.actual.is_some() && p.t >= x0 - 1e-6 && p.t <= x1 + 1e-6)
        .collect();
    let first_real = visible.iter().position(|p| p.actual.unwrap_or(0.0).abs() > 1e-9);
    let mut out: Vec<Option<Pos2>> = Vec::with_capacity(visible.len());
    for (i, pt) in visible.iter().enumerate() {
        let a = pt.actual.unwrap_or(0.0);
        if let Some(fr) = first_real {
            if i < fr && a.abs() < 1e-9 { out.push(None); continue; }
        }
        let x = project_x(pt.t, plot, x0, x1);
        let y = plot.bottom() - ((a - low) / span) as f32 * plot.height();
        out.push(Some(pos2(x, y)));
    }
    out
}

/// Consecutive non-None points of a trace, as separate runs (a None is a gap).
pub fn trace_runs(points: &[Option<Pos2>]) -> Vec<Vec<Pos2>> {
    let mut runs: Vec<Vec<Pos2>> = Vec::new();
    let mut run: Vec<Pos2> = Vec::new();
    for p in points {
        match p {
            Some(pos) => run.push(*pos),
            None => { if !run.is_empty() { runs.push(std::mem::take(&mut run)); } }
        }
    }
    if !run.is_empty() { runs.push(run); }
    runs
}

/// trend.py _draw_setpoint_step: the dashed historical set-point step line. One run per uninterrupted
/// stretch of online samples with a set-point inside the window; when the set-point jumps by more than
/// 0.25 px between samples the line runs horizontally to the new x at the old height first, then vertically
/// to the new height (a zero-order-hold step, never an interpolated slope).
pub fn setpoint_step_runs(points: &[TrendPoint], plot: Rect, x0: f64, x1: f64, low: f64, high: f64) -> Vec<Vec<Pos2>> {
    let span = (high - low).max(1e-9);
    let mut runs: Vec<Vec<Pos2>> = Vec::new();
    let mut cur: Vec<Pos2> = Vec::new();
    let mut prev_y: Option<f32> = None;
    for pt in points {
        let sp = match (pt.online, pt.setpoint) {
            (true, Some(sp)) if pt.t >= x0 - 1e-6 && pt.t <= x1 + 1e-6 => sp,
            _ => {
                if !cur.is_empty() { runs.push(std::mem::take(&mut cur)); }
                prev_y = None;
                continue;
            }
        };
        let x = project_x(pt.t, plot, x0, x1);
        let y = plot.bottom() - ((sp - low) / span) as f32 * plot.height();
        match prev_y {
            None => {
                if !cur.is_empty() { runs.push(std::mem::take(&mut cur)); }
                cur.push(pos2(x, y));
            }
            Some(py) => {
                if (py - y).abs() > 0.25 {
                    cur.push(pos2(x, py));
                    cur.push(pos2(x, y));
                } else {
                    cur.push(pos2(x, y));
                }
            }
        }
        prev_y = Some(y);
    }
    if !cur.is_empty() { runs.push(cur); }
    runs
}

/// Full (list) chart geometry: a 34 px label gutter, 6 px top / 7 px bottom padding (trend.py _paint_full:
/// plot = QRectF(gutter, 6, max(1, w - gutter - 5), max(1, h - 13))).
pub fn chart_plot_full(rect: Rect) -> Rect {
    let w = rect.width().max(1.0);
    let h = rect.height().max(1.0);
    Rect::from_min_size(pos2(rect.left() + 34.0, rect.top() + 6.0), vec2((w - 34.0 - 5.0).max(1.0), (h - 13.0).max(1.0)))
}

/// Compact (grid) chart geometry: plot in the top 72 % (at least 12 px) of the rect; returns the plot and
/// the band's top y (trend.py _paint_compact).
pub fn chart_plot_compact(rect: Rect) -> (Rect, f32) {
    let w = rect.width().max(1.0);
    let h = rect.height().max(1.0);
    let top_h = (h * 0.72).max(12.0);
    let plot = Rect::from_min_size(pos2(rect.left() + 1.0, rect.top() + 1.0), vec2((w - 2.0).max(1.0), (top_h - 1.0).max(1.0)));
    (plot, top_h)
}

/// trend.py empty-state branch of paintEvent: Some(text) when the chart shows words instead of a trace.
/// No online sample with an actual or set-point → 等待数据 (no history at all) / 已断开;
/// full chart with fewer than two online actual samples → 采集中…; otherwise None (draw the trace).
pub fn empty_state_text(points: &[TrendPoint], compact: bool) -> Option<&'static str> {
    let has_data = points.iter().any(|p| p.online && (p.actual.is_some() || p.setpoint.is_some()));
    if !has_data {
        return Some(if points.is_empty() { "等待数据" } else { "已断开" });
    }
    if !compact && points.iter().filter(|p| p.online && p.actual.is_some()).count() < 2 {
        return Some("采集中…");
    }
    None
}

// ---------------------------------------------------------------------------------------------- painting

/// A vertical linear gradient colour for the area under the actual trace: device colour alpha 46 at the
/// plot's top fading to alpha 0 at its bottom (QLinearGradient(0, plot.top, 0, plot.bottom): base→clear).
pub fn area_color(color: Color32, y: f32, plot: Rect) -> Color32 {
    let t = if plot.height() <= 0.0 { 1.0 } else { ((y - plot.top()) / plot.height()).clamp(0.0, 1.0) };
    let alpha = (46.0 * (1.0 - t)).round() as u8;
    Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), alpha)
}

fn paint_area(painter: &Painter, actual: &[Option<Pos2>], plot: Rect, color: Color32) {
    for run in trace_runs(actual) {
        if run.len() < 2 { continue; }
        let mut mesh = egui::Mesh::default();
        let bottom = plot.bottom();
        for pair in run.windows(2) {
            let (p0, p1) = (pair[0], pair[1]);
            let c0 = area_color(color, p0.y, plot);
            let c1 = area_color(color, p1.y, plot);
            let bottom_color = Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), 0);
            let base = mesh.vertices.len() as u32;
            for (pos, col) in [(p0, c0), (p1, c1), (pos2(p1.x, bottom), bottom_color), (pos2(p0.x, bottom), bottom_color)] {
                mesh.vertices.push(egui::epaint::Vertex { pos, uv: egui::epaint::WHITE_UV, color: col });
            }
            mesh.indices.extend_from_slice(&[base, base + 1, base + 2, base, base + 2, base + 3]);
        }
        painter.add(Shape::mesh(mesh));
    }
}

/// trend.py _draw_polyline: straight segments through each run (never smoothed — a spline would invent
/// motion between samples), at least 1.5 px wide, plus a solid 1.8 px dot on the newest point overall.
fn paint_actual(painter: &Painter, actual: &[Option<Pos2>], color: Color32, width: f32) {
    let stroke = Stroke::new(width.max(1.5), color);
    for run in trace_runs(actual) {
        if run.len() >= 2 { painter.add(Shape::line(run, stroke)); }
    }
    if let Some(tail) = actual.iter().rev().flatten().next() {
        painter.circle_filled(*tail, 1.8, color);
    }
}

/// trend.py _draw_setpoint_step: dashed step runs in mix_with_white(device colour, 0.35), 1.2 px,
/// dash pattern [3.0, 2.5].
fn paint_setpoint(painter: &Painter, runs: &[Vec<Pos2>], color: Color32) {
    let stroke = Stroke::new(1.2, mix_with_white(color, 0.35));
    for run in runs {
        if run.len() < 2 { continue; }
        for shape in Shape::dashed_line(run, stroke, 3.0, 2.5) {
            painter.add(shape);
        }
    }
}

/// FlowTrendChart.paintEvent → _paint_full / _paint_compact. "rect" is the widget rect (in the list card:
/// right 340..12 px wide, y from +43 to 24 px above the bottom edge). Colours/fonts/strokes follow trend.py.
pub fn paint(painter: &Painter, rect: Rect, points: &[TrendPoint], color: Color32, compact: bool, window_s: f64) {
    if rect.width() < 1.0 || rect.height() < 1.0 { return; }
    if let Some(text) = empty_state_text(points, compact) {
        let color = if !points.iter().any(|p| p.online && (p.actual.is_some() || p.setpoint.is_some())) { EMPTY_COLOR } else { COLLECTING_COLOR };
        // QFont("Microsoft YaHei UI", 8) → 8 pt ≈ 10.7 px; centred in the whole widget rect.
        widgets::text(painter, rect.center(), Align2::CENTER_CENTER, text, theme::regular(10.7), color);
        return;
    }
    let values = range_values(points, window_s);
    let (low, high) = value_range(&values);
    let (x0, x1) = chart_window(points, window_s);
    if compact {
        let (plot, top_h) = chart_plot_compact(rect);
        let actual = actual_line_points(points, plot, x0, x1, low, high);
        // note: the compact chart draws the actual trace first and the set-point step over it.
        paint_actual(painter, &actual, color, 1.35);
        let steps = setpoint_step_runs(points, plot, x0, x1, low, high);
        paint_setpoint(painter, &steps, color);
        let temps: Vec<f64> = points.iter().filter(|p| p.online).filter_map(|p| p.temperature).collect();
        if !temps.is_empty() {
            let (t_low, t_high) = value_range(&temps);
            let t_span = (t_high - t_low).max(1e-9);
            let w = rect.width().max(1.0);
            let h = rect.height().max(1.0);
            let band = Rect::from_min_size(pos2(rect.left() + 1.0, rect.top() + top_h + 1.0), vec2((w - 2.0).max(1.0), (h - top_h - 1.0).max(1.0)));
            let mut runs: Vec<Vec<Pos2>> = Vec::new();
            let mut cur: Vec<Pos2> = Vec::new();
            for pt in points {
                let temp = match (pt.online, pt.temperature) { (true, Some(t)) => t, _ => { if !cur.is_empty() { runs.push(std::mem::take(&mut cur)); } continue; } };
                let x = project_x(pt.t, band, x0, x1);
                let y = band.bottom() - ((temp - t_low) / t_span) as f32 * band.height();
                cur.push(pos2(x, y));
            }
            if !cur.is_empty() { runs.push(cur); }
            for run in runs { if run.len() >= 2 { painter.add(Shape::line(run, Stroke::new(0.9, TEMPERATURE_COLOR))); } }
        }
        return;
    }
    // ---- full (list) chart
    let plot = chart_plot_full(rect);
    // baseline along the plot bottom (#EDF1F6, 1 px)
    painter.line_segment([plot.left_bottom(), plot.right_bottom()], Stroke::new(1.0, BASELINE_COLOR));
    // gutter labels: high at the top, mid at the centre, low at the bottom; Cascadia Mono 7 pt ≈ 9.3 px,
    // right-aligned in 0..gutter-4, 12 px tall boxes centred on the three heights.
    let mid = (high + low) / 2.0;
    let label_font = theme::mono(9.3);
    for (value, y) in [(high, plot.top()), (mid, plot.center().y), (low, plot.bottom())] {
        widgets::text(painter, pos2(rect.left() + 34.0 - 4.0, y), Align2::RIGHT_CENTER, &axis_text(value), label_font.clone(), AXIS_COLOR);
    }
    let actual = actual_line_points(points, plot, x0, x1, low, high);
    let steps = setpoint_step_runs(points, plot, x0, x1, low, high);
    let clipped = painter.with_clip_rect(plot);
    paint_area(&clipped, &actual, plot, color);
    // Set-point first: when actual sits on the target the solid trace must stay readable instead of being
    // masked by the pale dashed step.
    paint_setpoint(&clipped, &steps, color);
    paint_actual(&clipped, &actual, color, 1.5);
}
