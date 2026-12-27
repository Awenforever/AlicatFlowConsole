//! Port of `device_card.FlowGauge` (Python reference 3138d28): the grid tile's observation dial.
//!
//! A magnified band centred on the set-point (the set-point is the middle graduation), drawn as a
//! 180-degree arc: an empty slot in rgba(185,198,216,89), a filled arc in a same-family gradient
//! (pale at the left -> the state colour on target -> darker past it), lock-on ripples and a glow
//! at the set-point needle, drifting grains while the loop is locked on target, and the reading and
//! unit inside the arc. `phase` advances 0.16 rad per 40 ms tick (Python `_timer.setInterval(40)`).

use eframe::egui::{pos2, Align2, Color32, Painter, Pos2, Rect, Shape, Stroke, Ui};

use crate::ui::{theme, widgets};

pub const ALARM_COLOR: Color32 = Color32::from_rgb(0xC0, 0x32, 0x2F);
pub const WARN_COLOR: Color32 = Color32::from_rgb(0xB5, 0x47, 0x08);
pub const TICK_SECONDS: f64 = 0.04;
pub const PHASE_STEP: f64 = 0.16;

/// One grain of a locked-on flow burst (Python `_particles` entry).
#[derive(Clone, Debug, PartialEq)]
pub struct Particle { pub age: f64, pub life: f64, pub seed: u32, pub head: f64, pub band: i32 }

/// theme.mix_with_white: amount 0..1, 0 = colour, 1 = white.
pub fn mix_with_white(c: Color32, amount: f32) -> Color32 {
    let a = amount.clamp(0.0, 1.0);
    let f = |v: u8| -> u8 { (v as f32 + (255.0 - v as f32) * a).round().clamp(0.0, 255.0) as u8 };
    Color32::from_rgb(f(c.r()), f(c.g()), f(c.b()))
}

/// RGB -> HSV with all channels normalised to 0..1 (hue in turns, like QColor::getHsvF).
pub fn rgb_to_hsv(c: Color32) -> (f32, f32, f32) {
    let (r, g, b) = (c.r() as f32 / 255.0, c.g() as f32 / 255.0, c.b() as f32 / 255.0);
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    let d = max - min;
    let v = max;
    let s = if max <= 0.0 { 0.0 } else { d / max };
    let h = if d <= 0.0 { 0.0 } else if max == r { ((g - b) / d).rem_euclid(6.0) / 6.0 } else if max == g { (((b - r) / d) + 2.0) / 6.0 } else { (((r - g) / d) + 4.0) / 6.0 };
    (h, s, v)
}

pub fn hsv_to_rgb(h: f32, s: f32, v: f32) -> Color32 {
    let h6 = (h.rem_euclid(1.0)) * 6.0;
    let i = h6.floor();
    let f = h6 - i;
    let p = v * (1.0 - s);
    let q = v * (1.0 - s * f);
    let t = v * (1.0 - s * (1.0 - f));
    let (r, g, b) = match (i as i32).rem_euclid(6) {
        0 => (v, t, p), 1 => (q, v, p), 2 => (p, v, t), 3 => (p, q, v), 4 => (t, p, v), _ => (v, p, q),
    };
    Color32::from_rgb((r * 255.0).round().clamp(0.0, 255.0) as u8, (g * 255.0).round().clamp(0.0, 255.0) as u8, (b * 255.0).round().clamp(0.0, 255.0) as u8)
}

/// QColor.darker(factor): HSV value scaled by 100/factor, hue and saturation kept.
pub fn darker(c: Color32, factor: f32) -> Color32 {
    let (h, s, v) = rgb_to_hsv(c);
    let v2 = (v * 100.0 / factor).clamp(0.0, 1.0);
    hsv_to_rgb(h, s, v2)
}

/// Colour of the progress arc's gradient (FlowGauge._arc_brush) at a horizontal position across
/// 0..1: QLinearGradient(0, 0, width, 0) with stops 0.0 = mix_with_white(base, 0.55),
/// 0.5 = base, 1.0 = base.darker(158) — pale at the left end, the state colour on target in the
/// middle, deeper past it. (The reference's static _arc_tone_at helper is never called; its
/// formula differs, so the painted brush is what this follows.)
pub fn arc_tone_at(base: Color32, across: f32) -> Color32 {
    let pale = mix_with_white(base, 0.55);
    let dark = darker(base, 158.0);
    let a = across.clamp(0.0, 1.0);
    let (from, to, t) = if a <= 0.5 { (pale, base, a * 2.0) } else { (base, dark, (a - 0.5) * 2.0) };
    let m = |x: u8, y: u8| -> u8 { (x as f32 + (y as f32 - x as f32) * t).round().clamp(0.0, 255.0) as u8 };
    Color32::from_rgb(m(from.r(), to.r()), m(from.g(), to.g()), m(from.b(), to.b()))
}

/// device_card._fmt_flow: three decimals below 1, two below 10, one above.
pub fn fmt_flow(value: Option<f64>) -> String {
    match value {
        None => "—".to_string(),
        Some(v) => { let size = v.abs(); let digits = if size < 1.0 { 3 } else if size < 10.0 { 2 } else { 1 }; format!("{:.*}", digits, v) }
    }
}

/// DeviceCard._observation_window: magnified band centred on the set-point (±2 % FS baseline, an
/// 80:1 zoom), widened when the last six samples spread or the reading needs room (never leaves the
/// dial), opening instantly and closing with a 25 % ease. `half` is DeviceCard._window_half.
pub fn observation_window(recent: &[Option<f64>], actual: Option<f64>, setpoint: Option<f64>, full_scale: f64, half: &mut Option<f64>) -> (f64, f64) {
    let full = full_scale.max(1e-9);
    let centre = setpoint.or(actual).unwrap_or(0.0);
    let mut h = half.unwrap_or(full * 0.02);
    let mut target = full * 0.02;
    let vals: Vec<f64> = recent.iter().rev().take(6).filter_map(|v| *v).collect();
    if vals.len() >= 4 {
        let mean = vals.iter().sum::<f64>() / vals.len() as f64;
        let spread = vals.iter().map(|v| (v - mean).abs()).fold(0.0_f64, f64::max);
        target = target.max(spread * 2.0);
    }
    let need = actual.map(|a| (a - centre).abs() * 1.35).unwrap_or(0.0);
    target = target.max(need);
    target = target.min((full * 0.30).max(need));
    if target > h { h = target; } else { h += (target - h) * 0.25; }
    *half = Some(h);
    (centre - h, centre + h)
}

#[derive(Clone, Debug)]
pub struct FlowGauge {
    pub actual: Option<f64>,
    pub setpoint: Option<f64>,
    pub full_scale: f64,
    pub tolerance_pct: f64,
    pub unit: String,
    pub device_color: Color32,
    /// State colour from _flow_visual (never the empty slot).
    pub color: Color32,
    /// Drawn fractions (window-relative), eased 22 % per paint toward the targets.
    pub af: f64,
    pub sf: f64,
    pub perfect: bool,
    pub alarm: bool,
    pub alert_tone: String,
    /// (lo, hi) band; defaults to (0, 1).
    pub window: (f64, f64),
    pub phase: f64,
    pub particles: Vec<Particle>,
    pub spawn_clock: f64,
    pub spawn_serial: u32,
    pub scale: f32,
    pub dial_offset: f32,
}

impl Default for FlowGauge {
    fn default() -> Self {
        Self {
            actual: None, setpoint: None, full_scale: 0.0, tolerance_pct: 2.0, unit: String::new(),
            device_color: Color32::from_rgb(0x2F, 0x6F, 0xED), color: Color32::from_rgb(0x98, 0xA2, 0xB3),
            af: 0.0, sf: 0.0, perfect: false, alarm: false, alert_tone: String::new(),
            window: (0.0, 1.0), phase: 0.0, particles: Vec::new(), spawn_clock: 0.0, spawn_serial: 0,
            scale: 1.0, dial_offset: 0.0,
        }
    }
}

impl FlowGauge {
    pub fn new() -> Self { Self::default() }

    /// set_scale: clamped to 0.8..2.6; returns true when it changed by more than 0.015.
    pub fn set_scale(&mut self, scale: f32) -> bool {
        let s = scale.clamp(0.8, 2.6);
        // device_card._apply_metrics: gauge.dial_offset = -int(round(3 * s)) — 3 px of the reserved alert
        // strip are given back by lifting the dial. Rust kept this at 0, which put the arc, needle and
        // reading a few px lower than the reference (R278).
        self.dial_offset = -(3.0 * s).round();
        if (s - self.scale).abs() > 0.015 { self.scale = s; true } else { false }
    }

    pub fn set_alert_tone(&mut self, tone: &str) {
        self.alert_tone = if tone == "warn" || tone == "error" { tone.to_string() } else { String::new() };
    }

    /// State colour for the arc and the reading: alert error -> red, warn -> amber, else _flow_visual.
    pub fn tone_color(&self) -> Color32 {
        if self.alert_tone == "error" { ALARM_COLOR } else if self.alert_tone == "warn" { WARN_COLOR } else { self.color }
    }

    pub fn set_values(&mut self, actual: Option<f64>, setpoint: Option<f64>, full_scale: f64, tolerance_pct: f64, unit: &str, device_color: Color32, window: Option<(f64, f64)>) {
        self.actual = actual; self.setpoint = setpoint; self.full_scale = full_scale; self.tolerance_pct = tolerance_pct;
        self.unit = unit.to_string(); self.device_color = device_color;
        let fv = crate::ui::main_view::flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color);
        self.color = fv.color; self.perfect = fv.perfect; self.alarm = fv.alarm;
        if let Some(w) = window { self.window = w; }
        self.sync_timer();
    }

    /// _sync_timer: once the loop is no longer locked on target the grains vanish.
    pub fn sync_timer(&mut self) {
        if !self.perfect { self.particles.clear(); self.spawn_clock = 0.0; }
    }

    fn frac(&self, value: f64) -> f64 {
        let (lo, hi) = self.window;
        ((value - lo) / (hi - lo)).clamp(0.0, 1.0)
    }

    /// paintEvent's easing step: returns true while either fraction is still moving.
    pub fn ease(&mut self) -> bool {
        let target_af = self.actual.map(|v| self.frac(v)).unwrap_or(self.af);
        let target_sf = self.setpoint.map(|v| self.frac(v)).unwrap_or(self.sf);
        let mut moving = false;
        if (target_af - self.af).abs() > 0.0004 { self.af += (target_af - self.af) * 0.22; moving = true; } else { self.af = target_af; }
        if (target_sf - self.sf).abs() > 0.0004 { self.sf += (target_sf - self.sf) * 0.22; moving = true; } else { self.sf = target_sf; }
        moving
    }

    /// The 40 ms timer runs while the needle moves or while the loop is locked on target.
    pub fn timer_active(&self, moving: bool) -> bool { moving || (self.perfect && self.alert_tone.is_empty()) }

    /// _tick: phase += 0.16 (mod 2 pi) and the particle burst clock advances one 40 ms step.
    pub fn tick(&mut self) {
        self.phase = (self.phase + PHASE_STEP) % std::f64::consts::TAU;
        self.advance_particles();
    }

    /// _advance_particles: release 1-3 grains every 0.28 s, age them, drop the expired.
    pub fn advance_particles(&mut self) {
        if !self.perfect || self.actual.map(|a| a.abs() < 1e-9).unwrap_or(true) {
            self.particles.clear(); self.spawn_clock = 0.0; return;
        }
        self.spawn_clock += TICK_SECONDS;
        if self.spawn_clock >= 0.28 {
            self.spawn_clock = 0.0;
            self.spawn_serial += 1;
            let burst = 1 + (self.spawn_serial * 5) % 3;
            for spot in 0..burst {
                let seed = (self.spawn_serial * 17 + spot * 7) % 97;
                self.particles.push(Particle {
                    age: 0.0,
                    life: 3.85 + ((seed * 13) % 40) as f64 / 100.0,
                    seed,
                    head: 0.02 + ((self.spawn_serial * 5 + spot * 3) % 9) as f64 * 0.045,
                    band: ((self.spawn_serial * 2 + spot * 3) % 3) as i32 - 1,
                });
            }
        }
        for p in self.particles.iter_mut() { p.age += TICK_SECONDS; }
        self.particles.retain(|p| p.age < p.life);
    }

    fn paint_particles(&self, painter: &Painter, cx: f32, cy: f32, radius: f32, stroke: f32) {
        if self.actual.map(|a| a.abs() < 1e-9).unwrap_or(true) { return; }
        let base = self.tone_color();
        let target = self.af as f32;
        let t = self.phase as f32;
        for p in &self.particles {
            let u = (p.age / p.life).min(1.0) as f32;
            let seed = p.seed as f32;
            let head = p.head as f32;
            let ease = 1.0 - (1.0 - u).powf(5.2);
            let travel = head + (1.0 - head) * ease;
            let ang = std::f32::consts::PI * (1.0 - target * travel);
            let size = stroke * (0.085 + 0.055 * ((p.seed % 7) as f32) / 7.0);
            let room = (stroke / 2.0 - size - stroke * 0.07 - 0.5).max(0.0);
            let r = radius + p.band as f32 * room;
            let (px, py) = (ang.cos() * r, -ang.sin() * r);
            let wob = stroke * 0.07 * (1.0 - u).sqrt();
            let jx = wob * ((t * 2.7 + seed * 0.61).sin() * 0.7 + (t * 6.1 + seed * 0.22).sin() * 0.3);
            let jy = wob * ((t * 3.3 + seed * 0.43).cos() * 0.7 + (t * 7.9 + seed * 0.17).cos() * 0.3);
            let fade = 0.55 + 0.45 * (std::f32::consts::PI * u).sin().max(0.0).powf(0.45);
            let grain = darker(base, 122.0);
            let ga = if p.seed % 3 != 0 { (120.0 + 90.0 * fade).clamp(0.0, 255.0) as u8 } else { 235 };
            let c = pos2(cx + px + jx, cy + py + jy);
            if p.seed % 3 == 0 {
                let core = darker(base, 146.0);
                painter.circle_filled(c, size * 0.72, Color32::from_rgba_unmultiplied(core.r(), core.g(), core.b(), 190));
            }
            painter.circle_filled(c, size, Color32::from_rgba_unmultiplied(grain.r(), grain.g(), grain.b(), ga));
        }
    }

    /// paintEvent: the gauge is drawn inside `rect` at self.scale (Qt point sizes converted at 96 dpi:
    /// 1 pt = 4/3 px, matching the reference offscreen render).
    pub fn paint(&self, ui: &Ui, painter: &Painter, rect: Rect) {
        let w = rect.width(); let h = rect.height();
        let scale = self.scale;
        let cx = rect.left() + w / 2.0;
        let cy = rect.top() + h * 0.96 + self.dial_offset;
        let radius = (w * 0.46).min(h * 0.88);
        // R278 (user visual acceptance, grid cards): the reference band (9/10 px at scale 1) read as a
        // hairline under the tile reading on the real screen, so the band is a little heavier: 12/13 px.
        // Gradient, round caps, marker needle and grain lanes keep the Python geometry.
        let stroke_boost = 1.0 + 0.32 * (scale - 1.35).max(0.0);
        let stroke = ((if w < 250.0 { 12.0 } else { 13.0 }) * scale * stroke_boost).round().max(1.0);
        let base = self.tone_color();
        let arc = |a0: f32, sweep: f32, steps: usize| -> Vec<Pos2> {
            (0..=steps).map(|i| { let a = (a0 + sweep * i as f32 / steps as f32).to_radians(); pos2(cx + radius * a.cos(), cy - radius * a.sin()) }).collect()
        };
        // empty slot never changes colour: rgba(185,198,216,89), round caps
        let slot = Color32::from_rgba_unmultiplied(185, 198, 216, 89);
        let pts = arc(180.0, -180.0, 90);
        painter.add(Shape::line(pts.clone(), Stroke::new(stroke, slot)));
        painter.circle_filled(pts[0], stroke / 2.0, slot);
        painter.circle_filled(*pts.last().unwrap(), stroke / 2.0, slot);
        // filled arc from the left end to the reading: pale -> base -> deep, sampled by x
        let af = self.af as f32;
        if af > 0.001 {
            let sweep = -af * 180.0;
            let steps = ((sweep.abs() / 1.5).ceil() as usize).max(1);
            let tone_at = |p: Pos2| arc_tone_at(base, (p.x - rect.left()) / w.max(1.0));
            let mut prev = pts[0];
            painter.circle_filled(prev, stroke / 2.0, tone_at(prev));
            for i in 1..=steps {
                let a = (180.0 + sweep * i as f32 / steps as f32).to_radians();
                let cur = pos2(cx + radius * a.cos(), cy - radius * a.sin());
                let col = tone_at(cur);
                painter.line_segment([prev, cur], Stroke::new(stroke, col));
                painter.circle_filled(cur, stroke / 2.0, col);
                prev = cur;
            }
        }
        // grains belong to a healthy, locked-on loop only
        if self.perfect && self.alert_tone.is_empty() { self.paint_particles(painter, cx, cy, radius, stroke); }
        // set-point needle (neutral #475467), end dot (#344054), lock-on ripples and glow
        if self.setpoint.is_some() && self.full_scale > 0.0 {
            let sf = self.sf as f32;
            let ang = (180.0 - 180.0 * sf).to_radians();
            let mark = scale;
            let p1 = pos2(cx + (radius - 10.0 * mark) * ang.cos(), cy - (radius - 10.0 * mark) * ang.sin());
            let p2 = pos2(cx + (radius + 4.0 * mark) * ang.cos(), cy - (radius + 4.0 * mark) * ang.sin());
            let pen = Color32::from_rgb(0x47, 0x54, 0x67);
            let pw = (0.9 * scale).max(0.8);
            painter.line_segment([p1, p2], Stroke::new(pw, pen));
            painter.circle_filled(p1, pw / 2.0, pen);
            painter.circle_filled(p2, pw / 2.0, pen);
            painter.circle_filled(p2, 1.7 * scale, Color32::from_rgb(0x34, 0x40, 0x54));
            let top_clear = p2.y > cy - radius * 0.72;
            if self.perfect && top_clear {
                let cycle = ((self.phase / std::f64::consts::TAU) % 1.0) as f32;
                let dc = self.device_color;
                for (offset, spread) in [(0.0_f32, 13.0_f32), (0.5, 9.0)] {
                    let t = (cycle + offset) % 1.0;
                    let ring_r = 2.0 + spread * t;
                    let alpha = (120.0 * (1.0 - t).powi(2)) as i32;
                    if alpha <= 2 { continue; }
                    painter.circle_stroke(p2, ring_r, Stroke::new(1.4, Color32::from_rgba_unmultiplied(dc.r(), dc.g(), dc.b(), alpha.clamp(0, 255) as u8)));
                }
                painter.circle_filled(p2, 4.4, Color32::from_rgba_unmultiplied(dc.r(), dc.g(), dc.b(), 46));
            }
        }
        // reading and unit
        let negative = self.actual.map(|v| v < 0.0).unwrap_or(false);
        let digits = fmt_flow(self.actual.map(|v| v.abs()));
        // R278 (user visual acceptance, grid cards): the reading filled only part of the space under the
        // arc. Grow it ~28 % (21/23 pt -> 27/29 pt at scale 1) so the digits use the dial's lower bowl;
        // "0.000" at scale 0.85 is ~86 logical px wide inside an arc that is ~122 px wide at that height.
        let digits_font = theme::semibold((if w < 250.0 { 27.0 } else { 29.0 }) * scale * (4.0 / 3.0));
        let unit_top = h - (19.0 * scale).round();
        let digits_h = (30.0 * scale).round();
        let dcolor = if negative { ALARM_COLOR } else { base };
        let digits_w = widgets::text_width(ui, &digits, &digits_font);
        let digits_left = (w - digits_w) / 2.0;
        let mid_y = rect.top() + unit_top - digits_h / 2.0;
        widgets::text(painter, pos2(rect.left() + w / 2.0, mid_y), Align2::CENTER_CENTER, &digits, digits_font.clone(), dcolor);
        if negative {
            widgets::text(painter, pos2(rect.left() + digits_left, mid_y), Align2::RIGHT_CENTER, "-", digits_font, dcolor);
        }
        let unit_font = theme::regular((if w < 250.0 { 9.5 } else { 10.5 }) * scale * (4.0 / 3.0));
        widgets::text(painter, pos2(rect.left() + w / 2.0, rect.top() + unit_top + (15.0 * scale).round() / 2.0), Align2::CENTER_CENTER, &self.unit, unit_font, Color32::from_rgb(0x66, 0x70, 0x85));
    }
}
