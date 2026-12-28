//! Small vector icons and painted text helpers for the egui view.

use crate::ui::theme;
use egui::epaint::PathShape;
use egui::{Align2, Color32, FontId, Painter, Pos2, Rect, Shape, Stroke, Ui, Vec2, pos2, vec2};
use std::f32::consts::PI;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Icon {
    Table, Refresh, Antenna, Sliders, Pulse, Play, Lock, Help, Info, Search, Gear, Eye, Link,
    Target, Copy, Trash, Book, Shield, Grid, List, ChevronDown, Flame, Leaf, Drop, Waves,
    Gauge, Check, Memory, Clock, Stopwatch, Bolt, ArrowLeft, ArrowRight, CheckCircle, CircleDot,
    Warning, X, Power, Download, ErrorCircle, PulseDisc, Inherit, MfcDial,
    /// device_card.sourceButton (QToolButton#sourceButton): three vertical rounded bars, painted filled.
    SourceBars,
    /// device_card meta row icons (icons.py thermometer / pressure / wind, 18 px design grid).
    Thermometer, Pressure, Wind,
}

fn pt(r: Rect, x: f32, y: f32) -> Pos2 { pos2(r.min.x + r.width() * x, r.min.y + r.height() * y) }

fn arc(center: Pos2, radius: f32, start: f32, end: f32) -> Vec<Pos2> {
    let steps = 18;
    (0..=steps).map(|i| {
        let a = start + (end - start) * (i as f32 / steps as f32);
        pos2(center.x + radius * a.cos(), center.y + radius * a.sin())
    }).collect()
}

/// Paint a small vector icon inside rect (design grid 20x20).
pub fn icon(painter: &Painter, rect: Rect, kind: Icon, color: Color32, width: f32) {
    let stroke = Stroke::new(width.max(1.0), color);
    let line = |pts: Vec<Pos2>| { painter.add(Shape::line(pts, stroke)); };
    let rr = |r: Rect, radius: f32| { painter.rect_stroke(r, egui::CornerRadius::same(radius as u8), stroke, egui::StrokeKind::Inside); };
    let circ = |c: Pos2, rad: f32| { painter.circle_stroke(c, rad, stroke); };
    let c = rect.center();
    let r = rect.width().min(rect.height());
    match kind {
        Icon::Table => {
            let r0 = Rect::from_center_size(c, vec2(r * 0.86, r * 0.78));
            rr(r0, 2.0);
            let top = pt(r0, 0.0, 0.32); let bot = pt(r0, 1.0, 0.32);
            line(vec![top, bot]);
            line(vec![pt(r0, 0.38, 0.0), pt(r0, 0.38, 1.0)]);
        }
        Icon::Refresh => {
            let rad = r * 0.36;
            line(arc(c + vec2(0.0, 0.0), rad, -PI * 0.35, PI * 1.25));
            let tip = pos2(c.x + rad * (PI * 1.25).cos(), c.y + rad * (PI * 1.25).sin());
            painter.add(Shape::convex_polygon(vec![tip + vec2(rad * 0.42, -rad * 0.12), tip + vec2(-rad * 0.12, -rad * 0.38), tip + vec2(0.0, rad * 0.25)], color, Stroke::NONE));
        }
        Icon::Antenna => {
            // icons.py "scan" (design canvas 18×18): two upward arcs — outer QRectF(3.5, 5.0, 11, 11) →
            // centre (9.0, 10.5) r 5.5, inner QRectF(6.2, 7.8, 5.6, 5.6) → centre (9.0, 10.6) r 2.8, both
            // spanning Qt angles 30°..150° (the upper arc) — plus a filled dot at (9.0, 13.0) r 1.2.
            // R278: the previous radio-wave glyph sat in the lower half of its box, so the toolbar's
            // 「扫描设备」 icon read as sunk against the label; this path is vertically centred (ink 5.0..14.2).
            let k = r / 18.0;
            let up_arc = |cx: f32, cy: f32, rad: f32| -> Vec<Pos2> {
                (0..=12).map(|i| { let a = (150.0 - 120.0 * i as f32 / 12.0).to_radians();
                    pos2(rect.min.x + (cx + rad * a.cos()) * k, rect.min.y + (cy - rad * a.sin()) * k) }).collect()
            };
            line(up_arc(9.0, 10.5, 5.5));
            line(up_arc(9.0, 10.6, 2.8));
            painter.circle_filled(pos2(rect.min.x + 9.0 * k, rect.min.y + 13.0 * k), 1.2 * k, color);
        }
        Icon::Sliders => {
            for (i, k) in [0.3f32, 0.68, 0.45].into_iter().enumerate() {
                let y = rect.min.y + r * (0.28 + 0.22 * i as f32);
                let x0 = rect.min.x + r * 0.08; let x1 = rect.min.x + r * 0.92;
                line(vec![pos2(x0, y), pos2(x1, y)]);
                painter.circle_filled(pos2(rect.min.x + r * k, y), r * 0.085, color);
            }
        }
        Icon::Pulse => {
            let y = c.y;
            line(vec![pt(rect, 0.05, 0.5), pt(rect, 0.28, 0.5), pt(rect, 0.4, 0.22), pt(rect, 0.56, 0.78), pt(rect, 0.68, 0.5), pt(rect, 0.95, 0.5)]);
        }
        Icon::Play => {
            painter.add(Shape::convex_polygon(vec![pt(rect, 0.3, 0.2), pt(rect, 0.82, 0.5), pt(rect, 0.3, 0.8)], color, Stroke::NONE));
        }
        Icon::Lock => {
            rr(Rect::from_min_max(pt(rect, 0.22, 0.45), pt(rect, 0.78, 0.88)), 2.0);
            line(arc(pt(rect, 0.5, 0.5), r * 0.2, PI, 2.0 * PI));
            line(vec![pt(rect, 0.3, 0.5), pt(rect, 0.3, 0.6)]);
            line(vec![pt(rect, 0.7, 0.5), pt(rect, 0.7, 0.6)]);
            painter.circle_filled(pt(rect, 0.5, 0.66), r * 0.055, color);
        }
        Icon::Help | Icon::Info => {
            circ(c, r * 0.4);
            let ch = if kind == Icon::Help { "?" } else { "i" };
            painter.text(c + vec2(0.0, -0.5), Align2::CENTER_CENTER, ch, FontId::new(r * 0.6, egui::FontFamily::Name("semibold".into())), color);
        }
        Icon::Search => {
            circ(c + vec2(-r * 0.06, -r * 0.06), r * 0.27);
            line(vec![c + vec2(r * 0.15, r * 0.15), c + vec2(r * 0.36, r * 0.36)]);
        }
        Icon::Gear => {
            circ(c, r * 0.22);
            for i in 0..8 {
                let a = i as f32 * PI / 4.0 + PI / 8.0;
                line(vec![c + vec2(a.cos() * r * 0.31, a.sin() * r * 0.31), c + vec2(a.cos() * r * 0.4, a.sin() * r * 0.4)]);
            }
        }
        Icon::Eye => {
            // R287 (#4): Python icons.py "eye" (18×18): ellipse (2,5,14,8) + pupil ellipse (6.7,6.9,4.6,4.6).
            let k = r / 18.0;
            let ell = |cx: f32, cy: f32, rx: f32, ry: f32| -> Vec<Pos2> { (0..=28).map(|i| { let a = i as f32 / 28.0 * std::f32::consts::TAU; pos2(rect.min.x + (cx + rx * a.cos()) * k, rect.min.y + (cy + ry * a.sin()) * k) }).collect() };
            line(ell(9.0, 9.0, 7.0, 4.0));
            line(ell(9.0, 9.2, 2.3, 2.3));
        }
        Icon::Link => {
            // R287 (#4): Python icons.py "link" — two chain links rotated −45° about (9,9):
            // rounded rects (-6.6,-2.7,8.2,5.4) and (-1.6,-2.7,8.2,5.4), corner radius 2.7.
            let k = r / 18.0;
            let ang = -std::f32::consts::FRAC_PI_4; let (sa, ca) = ang.sin_cos();
            let mut chain = |rx0: f32, ry0: f32, rw: f32, rh: f32, rad: f32| -> Vec<Pos2> {
                // rounded-rect outline sampled from its four corner arcs, then rotated and placed on the 18-grid
                let (x0, y0, x1, y1) = (rx0, ry0, rx0 + rw, ry0 + rh);
                let corners = [(x1 - rad, y0 + rad, -std::f32::consts::FRAC_PI_2), (x1 - rad, y1 - rad, 0.0), (x0 + rad, y1 - rad, std::f32::consts::FRAC_PI_2), (x0 + rad, y0 + rad, std::f32::consts::PI)];
                let mut pts = Vec::new();
                for (cx, cy, a0) in corners { for s in 0..=5 { let a = a0 + std::f32::consts::FRAC_PI_2 * s as f32 / 5.0; let dx = cx + rad * a.cos(); let dy = cy + rad * a.sin();
                    pts.push(pos2(rect.min.x + (9.0 + dx * ca - dy * sa) * k, rect.min.y + (9.0 + dx * sa + dy * ca) * k)); } }
                pts.push(pts[0]); pts
            };
            line(chain(-6.6, -2.7, 8.2, 5.4, 2.7)); line(chain(-1.6, -2.7, 8.2, 5.4, 2.7));
        }
        Icon::Target => {
            // R287 (#4): Python icons.py "locate" — crosshair rings + four ticks: circles r6 and r1.9 at (9,9),
            // ticks (9,1.4)-(9,3.8), (9,14.2)-(9,16.6), (1.4,9)-(3.8,9), (14.2,9)-(16.6,9).
            let k = r / 18.0;
            circ(c, 6.0 * k); circ(c, 1.9 * k);
            for (a, b) in [((9.0, 1.4), (9.0, 3.8)), ((9.0, 14.2), (9.0, 16.6)), ((1.4, 9.0), (3.8, 9.0)), ((14.2, 9.0), (16.6, 9.0))] {
                line(vec![pos2(rect.min.x + a.0 * k, rect.min.y + a.1 * k), pos2(rect.min.x + b.0 * k, rect.min.y + b.1 * k)]);
            }
        }
        Icon::Copy => {
            // R287 (#5): Python icons.py "copy" — two offset rounded sheets (6,3,7,8.5) and (3.2,6,7,8.5), r1.4.
            let k = r / 18.0; let rad = 1.4 * k;
            for (x0, y0) in [(6.0_f32, 3.0_f32), (3.2, 6.0)] {
                let rr0 = Rect::from_min_max(pos2(rect.min.x + x0 * k, rect.min.y + y0 * k), pos2(rect.min.x + (x0 + 7.0) * k, rect.min.y + (y0 + 8.5) * k));
                painter.rect_stroke(rr0, egui::CornerRadius::same((rad.round() as u8).max(1)), stroke, egui::StrokeKind::Inside);
            }
        }
        Icon::Trash => {
            line(vec![pt(rect, 0.14, 0.26), pt(rect, 0.86, 0.26)]);
            line(vec![pt(rect, 0.38, 0.26), pt(rect, 0.4, 0.14), pt(rect, 0.6, 0.14), pt(rect, 0.62, 0.26)]);
            line(vec![pt(rect, 0.24, 0.26), pt(rect, 0.3, 0.88), pt(rect, 0.7, 0.88), pt(rect, 0.76, 0.26)]);
            line(vec![pt(rect, 0.42, 0.38), pt(rect, 0.42, 0.76)]);
            line(vec![pt(rect, 0.58, 0.38), pt(rect, 0.58, 0.76)]);
        }
        Icon::Book => {
            rr(Rect::from_min_max(pt(rect, 0.14, 0.12), pt(rect, 0.86, 0.88)), 2.0);
            line(vec![pt(rect, 0.32, 0.12), pt(rect, 0.32, 0.88)]);
            line(vec![pt(rect, 0.44, 0.34), pt(rect, 0.74, 0.34)]);
            line(vec![pt(rect, 0.44, 0.52), pt(rect, 0.74, 0.52)]);
        }
        Icon::Shield => {
            line(vec![pt(rect, 0.5, 0.1), pt(rect, 0.84, 0.22), pt(rect, 0.82, 0.56), pt(rect, 0.5, 0.9), pt(rect, 0.18, 0.56), pt(rect, 0.16, 0.22), pt(rect, 0.5, 0.1)]);
        }
        Icon::Grid => {
            for (x, y) in [(0.14, 0.14), (0.56, 0.14), (0.14, 0.56), (0.56, 0.56)] {
                let r0 = Rect::from_min_max(pt(rect, x, y), pt(rect, x + 0.3, y + 0.3));
                rr(r0, 1.0);
            }
        }
        Icon::List => {
            for y in [0.24f32, 0.5, 0.76] {
                painter.circle_filled(pt(rect, 0.12, y), r * 0.05, color);
                line(vec![pt(rect, 0.28, y), pt(rect, 0.9, y)]);
            }
        }
        Icon::ChevronDown => { line(vec![pt(rect, 0.25, 0.38), pt(rect, 0.5, 0.64), pt(rect, 0.75, 0.38)]); }
        Icon::Flame | Icon::Leaf | Icon::Drop => {
            if kind == Icon::Leaf {
                let pts = vec![pt(rect, 0.5, 0.12), pt(rect, 0.82, 0.3), pt(rect, 0.78, 0.66), pt(rect, 0.5, 0.88), pt(rect, 0.22, 0.66), pt(rect, 0.18, 0.3)];
                painter.add(Shape::convex_polygon(pts, color, Stroke::NONE));
                line(vec![pt(rect, 0.5, 0.3), pt(rect, 0.5, 0.76)]);
            } else {
                // R269: Python icons._paint("fuel"/"diluent") draws OUTLINE QPainterPath cubic curves on an
                // 18×18 design grid (NoBrush, pen 1.6 design units): the fuel glyph is a flame outline with an
                // inner flame, the diluent glyph a droplet outline sitting on a stream curve. The old Rust
                // branch filled a solid convex polygon + white dot (a blob) — visibly unlike the reference in
                // the side-by-side card audit. Sample each cubic into a polyline and stroke it.
                let at = |x: f32, y: f32| pt(rect, x / 18.0, y / 18.0);
                let cubic = |out: &mut Vec<Pos2>, p0: (f32, f32), c1: (f32, f32), c2: (f32, f32), p3: (f32, f32)| {
                    const N: usize = 14;
                    let start = if out.is_empty() { 0 } else { 1 };
                    for i in start..=N {
                        let t = i as f32 / N as f32; let u = 1.0 - t;
                        let x = u*u*u*p0.0 + 3.0*u*u*t*c1.0 + 3.0*u*t*t*c2.0 + t*t*t*p3.0;
                        let y = u*u*u*p0.1 + 3.0*u*u*t*c1.1 + 3.0*u*t*t*c2.1 + t*t*t*p3.1;
                        out.push(at(x, y));
                    }
                };
                if kind == Icon::Drop {
                    let mut stream = Vec::new();
                    cubic(&mut stream, (1.6, 13.4), (5.0, 11.0), (7.2, 15.4), (10.4, 13.2));
                    cubic(&mut stream, (10.4, 13.2), (12.6, 11.7), (14.2, 12.4), (16.4, 13.0));
                    let mut drop = Vec::new();
                    cubic(&mut drop, (9.0, 2.2), (11.2, 5.0), (12.4, 6.6), (12.4, 8.4));
                    cubic(&mut drop, (12.4, 8.4), (12.4, 10.2), (10.8, 11.2), (9.0, 11.2));
                    cubic(&mut drop, (9.0, 11.2), (7.2, 11.2), (5.6, 10.2), (5.6, 8.4));
                    cubic(&mut drop, (5.6, 8.4), (5.6, 6.6), (6.8, 5.0), (9.0, 2.2));
                    painter.add(Shape::line(stream, Stroke::new(stroke.width, color)));
                    painter.add(Shape::line(drop, Stroke::new(stroke.width, color)));
                } else {
                    let mut outer = Vec::new();
                    cubic(&mut outer, (9.0, 1.6), (12.8, 5.2), (14.8, 7.2), (14.8, 10.7));
                    cubic(&mut outer, (14.8, 10.7), (14.8, 14.0), (12.4, 16.1), (9.0, 16.1));
                    cubic(&mut outer, (9.0, 16.1), (5.2, 16.1), (3.2, 13.5), (4.0, 10.2));
                    cubic(&mut outer, (4.0, 10.2), (4.6, 7.8), (7.0, 6.0), (8.2, 4.2));
                    cubic(&mut outer, (8.2, 4.2), (8.6, 3.6), (8.8, 2.7), (9.0, 1.6));
                    let mut inner = Vec::new();
                    cubic(&mut inner, (9.0, 8.2), (11.2, 10.0), (11.5, 12.0), (10.6, 13.3));
                    cubic(&mut inner, (10.6, 13.3), (9.8, 14.4), (8.2, 14.4), (7.4, 13.3));
                    cubic(&mut inner, (7.4, 13.3), (6.5, 12.0), (7.0, 10.2), (9.0, 8.2));
                    painter.add(Shape::line(outer, Stroke::new(stroke.width, color)));
                    painter.add(Shape::line(inner, Stroke::new(stroke.width, color)));
                }
            }
        }
        Icon::Waves => {
            for k in 0..3 {
                let y = rect.min.y + r * (0.3 + 0.2 * k as f32);
                let pts: Vec<Pos2> = (0..=16).map(|i| {
                    let x = rect.min.x + r * (0.08 + 0.84 * i as f32 / 16.0);
                    pos2(x, y + (i as f32 * 0.9 + k as f32).sin() * r * 0.055)
                }).collect();
                line(pts);
            }
        }
        Icon::Gauge => {
            let center = pt(rect, 0.5, 0.6);
            let pts = arc(center, r * 0.4, PI * 0.85, PI * 2.15);
            line(pts);
            line(vec![center, pt(rect, 0.68, 0.32)]);
            painter.circle_filled(center, r * 0.07, color);
        }
        Icon::Check => { line(vec![pt(rect, 0.16, 0.52), pt(rect, 0.4, 0.76), pt(rect, 0.84, 0.24)]); }
        Icon::CheckCircle => {
            // footprint of the Python daemon glyph (components.py _paint_daemon, 15px canvas):
            // filled disc r=7.0 with a white polyline (4.2,7.8)→(6.6,10.2)→(11.0,5.0), pen 1.8
            painter.circle_filled(c, r * (7.0 / 15.0), color);
            let pts = vec![pt(rect, 0.28, 0.52), pt(rect, 0.44, 0.68), pt(rect, 0.7333, 0.3333)];
            painter.add(Shape::line(pts, Stroke::new(width.max(1.2), Color32::WHITE)));
        }
        Icon::Memory => {
            rr(Rect::from_min_max(pt(rect, 0.16, 0.2), pt(rect, 0.84, 0.8)), 2.0);
            for x in [0.3f32, 0.44, 0.58] { line(vec![pt(rect, x, 0.36), pt(rect, x, 0.64)]); }
        }
        Icon::Clock => {
            circ(c, r * 0.4);
            line(vec![c, c + vec2(0.0, -r * 0.24)]);
            line(vec![c, c + vec2(r * 0.17, r * 0.08)]);
        }
        Icon::Stopwatch => {
            circ(pt(rect, 0.5, 0.56), r * 0.34);
            line(vec![pt(rect, 0.5, 0.56), pt(rect, 0.62, 0.38)]);
            line(vec![pt(rect, 0.4, 0.1), pt(rect, 0.6, 0.1)]);
            line(vec![pt(rect, 0.5, 0.1), pt(rect, 0.5, 0.22)]);
        }
        Icon::Bolt => {
            painter.add(Shape::convex_polygon(vec![pt(rect, 0.56, 0.08), pt(rect, 0.24, 0.56), pt(rect, 0.46, 0.56), pt(rect, 0.4, 0.92), pt(rect, 0.76, 0.42), pt(rect, 0.52, 0.42)], color, Stroke::NONE));
        }
        Icon::ArrowLeft => { line(vec![pt(rect, 0.6, 0.22), pt(rect, 0.32, 0.5), pt(rect, 0.6, 0.78)]); }
        Icon::ArrowRight => { line(vec![pt(rect, 0.4, 0.22), pt(rect, 0.68, 0.5), pt(rect, 0.4, 0.78)]); }
        Icon::CircleDot => { circ(c, r * 0.3); painter.circle_filled(c, r * 0.12, color); }
        Icon::Warning => {
            line(vec![pt(rect, 0.5, 0.12), pt(rect, 0.9, 0.84), pt(rect, 0.1, 0.84), pt(rect, 0.5, 0.12)]);
            line(vec![pt(rect, 0.5, 0.36), pt(rect, 0.5, 0.6)]);
            painter.circle_filled(pt(rect, 0.5, 0.72), r * 0.045, color);
        }
        Icon::ErrorCircle => {
            // set_health "error" / daemon "down": filled disc r=7.0 with white cross strokes
            // (4.8,4.8)–(10.2,10.2) and (10.2,4.8)–(4.8,10.2) on the Python 15px canvas.
            painter.circle_filled(c, r * (7.0 / 15.0), color);
            let sw = Stroke::new(width.max(1.2), Color32::WHITE);
            painter.line_segment([pt(rect, 0.32, 0.32), pt(rect, 0.68, 0.68)], sw);
            painter.line_segment([pt(rect, 0.68, 0.32), pt(rect, 0.32, 0.68)], sw);
        }
        Icon::PulseDisc => {
            // daemon "degraded": a plain 15px disc, r=7.0, no glyph inside (amber/red by blink phase)
            painter.circle_filled(c, r * (7.0 / 15.0), color);
        }
        Icon::MfcDial => {
            // R287 (#3): Python icons.py "mfc" — pressure dial with needle: arc ellipse (2.4,3.2,13.2,13.2)
            // i.e. centre (9.0,9.8) r6.6 swept 30°..330° (open at the bottom), base tick, needle to (12.6,6.6),
            // filled hub (9.0,9.8) r1.1.
            let k = r / 18.0;
            let dial: Vec<Pos2> = (0..=30).map(|i| { let th = (30.0 + 300.0 * i as f32 / 30.0).to_radians(); pos2(rect.min.x + (9.0 + 6.6 * th.cos()) * k, rect.min.y + (9.8 - 6.6 * th.sin()) * k) }).collect();
            line(dial);
            line(vec![pos2(rect.min.x + 9.0 * k, rect.min.y + 16.8 * k), pos2(rect.min.x + 9.0 * k, rect.min.y + 18.0 * k)]);
            line(vec![pos2(rect.min.x + 9.0 * k, rect.min.y + 9.8 * k), pos2(rect.min.x + 12.6 * k, rect.min.y + 6.6 * k)]);
            painter.circle_filled(pos2(rect.min.x + 9.0 * k, rect.min.y + 9.8 * k), 1.1 * k, color);
        }
        Icon::Inherit => {
            // Python icons.py "inherit" (18px grid): three columns, an arrow feeding the middle one
            let q = |x: f32, y: f32| pos2(rect.min.x + rect.width() * x / 18.0, rect.min.y + rect.height() * y / 18.0);
            for x in [4.2f32, 9.0, 13.8] {
                line(vec![q(x, 2.8), q(x, 5.4)]);
                line(vec![q(x, 12.6), q(x, 15.2)]);
            }
            line(vec![q(9.0, 5.8), q(9.0, 12.2)]);
            line(vec![q(6.2, 9.4), q(9.0, 12.2)]);
            line(vec![q(11.8, 9.4), q(9.0, 12.2)]);
        }
        Icon::X => { line(vec![pt(rect, 0.24, 0.24), pt(rect, 0.76, 0.76)]); line(vec![pt(rect, 0.76, 0.24), pt(rect, 0.24, 0.76)]); }
        Icon::Power => {
            line(arc(c + vec2(0.0, r * 0.04), r * 0.34, -PI * 0.35, PI * 1.35));
            line(vec![pt(rect, 0.5, 0.06), pt(rect, 0.5, 0.46)]);
        }
        Icon::Download => {
            line(vec![pt(rect, 0.5, 0.1), pt(rect, 0.5, 0.62)]);
            line(vec![pt(rect, 0.32, 0.46), pt(rect, 0.5, 0.64), pt(rect, 0.68, 0.46)]);
            line(vec![pt(rect, 0.14, 0.86), pt(rect, 0.86, 0.86)]);
        }
        Icon::SourceBars => {
            // device_card._set_source_icon: 16x16 pixmap, three filled rounded bars at x=2+i*5, y=2, w=3, h=12.
            for i in 0..3 {
                let x0 = rect.left() + (rect.width() * (2.0 + i as f32 * 5.0) / 16.0).round();
                let y0 = rect.top() + (rect.height() * 2.0 / 16.0).round();
                let bw = (rect.width() * 3.0 / 16.0).round().max(1.0);
                let bh = (rect.height() * 12.0 / 16.0).round().max(2.0);
                painter.rect_filled(Rect::from_min_size(pos2(x0, y0), vec2(bw, bh)), egui::CornerRadius::same(1), color);
            }
        }
        Icon::Thermometer => {
            // icons.py "thermometer" (18 px design): stem, bulb and three scale ticks.
            let q = |x: f32, y: f32| pos2(rect.left() + x * rect.width() / 18.0, rect.top() + y * rect.height() / 18.0);
            let th = Stroke::new((rect.width() / 18.0 * 1.15).max(1.0), color);
            painter.line_segment([q(8.0, 3.0), q(8.0, 11.0)], th);
            painter.line_segment([q(10.2, 3.0), q(10.2, 11.0)], th);
            painter.circle_stroke(q(9.1, 13.0), 2.1 * rect.width() / 18.0, th);
            painter.line_segment([q(12.5, 5.0), q(14.6, 5.0)], th);
            painter.line_segment([q(12.5, 7.4), q(14.6, 7.4)], th);
            painter.line_segment([q(12.5, 9.8), q(14.6, 9.8)], th);
        }
        Icon::Pressure => {
            // icons.py "pressure": a dial ring with a needle and top/left witness ticks.
            let q = |x: f32, y: f32| pos2(rect.left() + x * rect.width() / 18.0, rect.top() + y * rect.height() / 18.0);
            let th = Stroke::new((rect.width() / 18.0 * 1.15).max(1.0), color);
            painter.circle_stroke(q(9.0, 9.0), 6.4 * rect.width() / 18.0, th);
            painter.line_segment([q(9.0, 9.0), q(12.3, 5.8)], th);
            painter.line_segment([q(9.0, 2.6), q(9.0, 4.0)], th);
            painter.line_segment([q(2.6, 9.0), q(4.0, 9.0)], th);
        }
        Icon::Wind => {
            // icons.py "wind": three horizontal streaks of different lengths.
            let q = |x: f32, y: f32| pos2(rect.left() + x * rect.width() / 18.0, rect.top() + y * rect.height() / 18.0);
            let th = Stroke::new((rect.width() / 18.0 * 1.15).max(1.0), color);
            painter.line_segment([q(2.5, 5.5), q(15.0, 5.5)], th);
            painter.line_segment([q(4.0, 9.0), q(15.0, 9.0)], th);
            painter.line_segment([q(2.8, 12.5), q(15.0, 12.5)], th);
        }
    }
}

pub fn text(painter: &Painter, pos: Pos2, align: Align2, s: &str, font: FontId, color: Color32) {
    painter.text(pos, align, s, font, color);
}

/// Synthetic semibold for monospace readings: paint twice with a sub-pixel x offset (egui 0.38 has no
/// embolden tweak; Python uses weight 600 monospace for the list-card actual/setpoint values).
pub fn text_thick(painter: &Painter, pos: Pos2, align: Align2, s: &str, font: FontId, color: Color32) {
    painter.text(pos, align, s, font.clone(), color);
    painter.text(pos + vec2(0.45, 0.0), align, s, font, color);
}

pub fn text_width(ui: &Ui, s: &str, font: &FontId) -> f32 {
    ui.painter().layout_no_wrap(s.to_string(), font.clone(), Color32::BLACK).size().x
}

pub fn elide(ui: &Ui, s: &str, font: &FontId, max_w: f32) -> String {
    if text_width(ui, s, font) <= max_w { return s.to_string(); }
    let chars: Vec<char> = s.chars().collect();
    let mut lo = 0usize; let mut hi = chars.len();
    while lo < hi {
        let mid = (lo + hi + 1) / 2;
        let candidate: String = chars[..mid].iter().collect::<String>() + "…";
        if text_width(ui, &candidate, font) <= max_w { lo = mid; } else { hi = mid - 1; }
    }
    chars[..lo].iter().collect::<String>() + "…"
}

pub fn pill(painter: &Painter, rect: Rect, fill: Color32, stroke: Option<Color32>) {
    let radius = (rect.height() / 2.0).round() as u8;
    painter.rect_filled(rect, egui::CornerRadius::same(radius), fill);
    if let Some(color) = stroke {
        painter.rect_stroke(rect, egui::CornerRadius::same(radius), Stroke::new(1.0, color), egui::StrokeKind::Inside);
    }
}

pub fn rounded(painter: &Painter, rect: Rect, radius: u8, fill: Color32, stroke: Option<Color32>) {
    painter.rect_filled(rect, egui::CornerRadius::same(radius), fill);
    if let Some(color) = stroke {
        painter.rect_stroke(rect, egui::CornerRadius::same(radius), Stroke::new(1.0, color), egui::StrokeKind::Inside);
    }
}

/// R269: exact port of device_card.RoleEmoji.paintEvent (design canvas 15×16, filled role marks in the
/// device colour — NOT icons._paint outline glyphs). Python main_window.ROLE_BY_GAS decides the role.
pub fn device_glyph(painter: &Painter, rect: Rect, gas: &str, color: Color32) {
    // Python main_window.ROLE_BY_GAS insertion order (8 fuel, 7 diluent, 2 coflow).
    const ROLE_BY_GAS: [(&str, &str); 17] = [
        ("CH4", "fuel"), ("H2", "fuel"), ("C2H4", "fuel"), ("C2H6", "fuel"),
        ("C3H8", "fuel"), ("C3H6", "fuel"), ("CO", "fuel"), ("C4H10", "fuel"),
        ("N2", "diluent"), ("CO2", "diluent"), ("AR", "diluent"), ("HE", "diluent"),
        ("NE", "diluent"), ("KR", "diluent"), ("XE", "diluent"),
        ("AIR", "coflow"), ("O2", "coflow"),
    ];
    let token = gas.trim().to_uppercase();
    let role = if token.is_empty() { "unknown" } else if let Some((_, r)) = ROLE_BY_GAS.iter().find(|(k, _)| *k == token) {
        *r
    } else { ROLE_BY_GAS.iter().find(|(k, _)| token.starts_with(k) || token.contains(k)).map(|(_, r)| *r).unwrap_or("unknown") };
    role_mark(painter, rect, role, color);
}

fn cubic_pts(out: &mut Vec<Pos2>, at: &impl Fn(f32, f32) -> Pos2, p0: (f32, f32), c1: (f32, f32), c2: (f32, f32), p3: (f32, f32)) {
    const N: usize = 16;
    let start = if out.is_empty() { 0 } else { 1 };
    for i in start..=N {
        let t = i as f32 / N as f32; let u = 1.0 - t;
        let x = u*u*u*p0.0 + 3.0*u*u*t*c1.0 + 3.0*u*t*t*c2.0 + t*t*t*p3.0;
        let y = u*u*u*p0.1 + 3.0*u*u*t*c1.1 + 3.0*u*t*t*c2.1 + t*t*t*p3.1;
        out.push(at(x, y));
    }
}

fn filled_path(painter: &Painter, pts: Vec<Pos2>, fill: Color32) {
    painter.add(Shape::Path(PathShape { points: pts, closed: true, fill, stroke: Stroke::NONE.into() }));
}

fn role_mark(painter: &Painter, rect: Rect, role: &str, color: Color32) {
    // QPainter.scale(self.width()/15.0, self.height()/16.0) with pen NoPen (filled brushes) unless noted.
    let sx = rect.width() / 15.0; let sy = rect.height() / 16.0;
    let at = |x: f32, y: f32| pos2(rect.min.x + x * sx, rect.min.y + y * sy);
    match role {
        "fuel" => {
            // R289 (#10 user review): the RoleEmoji path (ported in R269) reads as a water droplet at 23×25 px
            // in the grid/list card. Use the dedicated flame glyph from Python icons.py ("fuel", 18×18 design
            // grid: pointed tongue at top, asymmetric belly, lighter inner flame) so fuel is unmistakably fire.
            let k = rect.width() / 18.0;
            let fy = |y: f32| pos2(rect.min.x, rect.min.y + (rect.height() - 18.0 * k) / 2.0 + y * k);
            let fat = |x: f32, y: f32| pos2(rect.min.x + x * k, fy(y).y);
            let mut outer = Vec::new();
            cubic_pts(&mut outer, &fat, (9.0, 1.6), (12.8, 5.2), (14.8, 7.2), (14.8, 10.7));
            cubic_pts(&mut outer, &fat, (14.8, 10.7), (14.8, 14.0), (12.4, 16.1), (9.0, 16.1));
            cubic_pts(&mut outer, &fat, (9.0, 16.1), (5.2, 16.1), (3.2, 13.5), (4.0, 10.2));
            cubic_pts(&mut outer, &fat, (4.0, 10.2), (4.6, 7.8), (7.0, 6.0), (8.2, 4.2));
            cubic_pts(&mut outer, &fat, (8.2, 4.2), (8.6, 3.6), (8.8, 2.7), (9.0, 1.6));
            filled_path(painter, outer, color);
            let mut inner = Vec::new();
            cubic_pts(&mut inner, &fat, (9.0, 8.2), (11.2, 10.0), (11.5, 12.0), (10.6, 13.3));
            cubic_pts(&mut inner, &fat, (10.6, 13.3), (9.8, 14.4), (8.2, 14.4), (7.4, 13.3));
            cubic_pts(&mut inner, &fat, (7.4, 13.3), (6.5, 12.0), (7.0, 10.2), (9.0, 8.2));
            filled_path(painter, inner, Color32::from_rgba_unmultiplied(255, 255, 255, 150));
        }
        "diluent" => {
            let mut pts = Vec::new();
            cubic_pts(&mut pts, &at, (7.5, 2.0), (12.0, 7.0), (11.5, 13.2), (7.5, 13.2));
            cubic_pts(&mut pts, &at, (7.5, 13.2), (3.5, 13.2), (3.0, 7.0), (7.5, 2.0));
            filled_path(painter, pts, color);
            let cp = at(6.2, 7.8); let (cx, cy) = (cp.x, cp.y);
            let inner: Vec<Pos2> = (0..24).map(|i| { let a = i as f32 * std::f32::consts::TAU / 24.0; pos2(cx + 1.2 * sx * a.cos(), cy + 1.8 * sy * a.sin()) }).collect();
            painter.add(Shape::convex_polygon(inner, Color32::from_rgba_unmultiplied(255, 255, 255, 150), Stroke::NONE));
        }
        "coflow" => {
            let stroke = Stroke::new((1.6 * sx).max(1.0), color);
            for (y, x) in [(5.0_f32, 2.0_f32), (8.0, 4.2), (11.0, 3.0)] {
                let mut pts = Vec::new();
                cubic_pts(&mut pts, &at, (x, y), (x + 4.0, y - 2.5), (x + 7.0, y + 2.5), (13.0, y));
                painter.add(Shape::line(pts, stroke));
            }
        }
        _ => {
            let stroke = Stroke::new((1.1 * sx).max(1.0), color);
            painter.circle_stroke(at(7.5, 4.2), 2.1 * sx, stroke);
            painter.circle_stroke(at(3.4, 12.0), 2.1 * sx, stroke);
            painter.circle_stroke(at(11.6, 12.0), 2.1 * sx, stroke);
            painter.line_segment([at(6.4, 6.0), at(4.2, 10.1)], stroke);
            painter.line_segment([at(8.6, 6.0), at(10.8, 10.1)], stroke);
            painter.line_segment([at(5.4, 12.0), at(9.6, 12.0)], stroke);
        }
    }
}

pub fn alloc_paint(ui: &mut Ui, size: Vec2, sense: egui::Sense, f: impl FnOnce(&Painter, Rect)) -> egui::Response {
    let (rect, response) = ui.allocate_exact_size(size, sense);
    f(ui.painter(), rect);
    response
}

pub fn clamp_text(ui: &Ui, s: &str, font: &FontId, max_w: f32) -> String { elide(ui, s, font, max_w) }

/// small helper for vertical separator lines
pub fn vsep(painter: &Painter, x: f32, y0: f32, y1: f32) {
    painter.line_segment([pos2(x, y0), pos2(x, y1)], Stroke::new(1.0, theme::LINE));
}
