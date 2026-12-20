//! Port of `device_card.MiniGauge` (Python reference 3138d28): the full-scale manometer at the
//! right of each grid tile — a thin 240-degree dial, the magnifier's window sector, five ticks, a
//! set-point mark and a teardrop needle driven by a damped spring (16 ms tick).

use eframe::egui::{epaint::PathShape, pos2, Color32, Painter, Pos2, Rect, Shape, Stroke};

#[derive(Clone, Debug)]
pub struct MiniGauge {
    pub full_scale: f64,
    pub setpoint: Option<f64>,
    pub actual: Option<f64>,
    pub window: (f64, f64),
    pub color: Color32,
    pub unit: String,
    /// Dial degrees (0 = straight up, clockwise); starts at START (-120).
    pub angle: f64,
    pub velocity: f64,
    active: bool,
}

impl Default for MiniGauge {
    fn default() -> Self {
        Self {
            full_scale: 1.0, setpoint: None, actual: None, window: (0.0, 1.0),
            color: Color32::from_rgb(0x2F, 0x6F, 0xED), unit: String::new(),
            angle: Self::START, velocity: 0.0, active: false,
        }
    }
}

impl MiniGauge {
    /// Dial degrees at 0 % FS (0 deg = straight up).
    pub const START: f64 = -120.0;
    /// Degrees travelled from 0 % to 100 % FS.
    pub const SPAN: f64 = 240.0;
    /// Python _timer.setInterval(16).
    pub const TICK_SECONDS: f64 = 0.016;

    pub fn new() -> Self { Self::default() }

    pub fn ratio_for(&self, value: Option<f64>) -> f64 {
        if self.full_scale == 0.0 { return 0.0; }
        match value { None => 0.0, Some(v) => (v / self.full_scale).clamp(0.0, 1.0) }
    }

    /// The single mapping used by track, sector, ticks, set-point mark and needle.
    pub fn angle_for(&self, ratio: f64) -> f64 { Self::START + ratio.clamp(0.0, 1.0) * Self::SPAN }

    /// set_values: starts the spring timer when idle (it settles again on the next tick).
    pub fn set_values(&mut self, actual: Option<f64>, setpoint: Option<f64>, full_scale: f64, unit: &str, color: Color32, window: (f64, f64)) {
        self.actual = actual; self.setpoint = setpoint;
        self.full_scale = if full_scale == 0.0 || full_scale.is_nan() { 1.0 } else { full_scale };
        self.unit = unit.to_string(); self.color = color; self.window = window; self.active = true;
    }

    pub fn target_angle(&self) -> f64 { self.angle_for(self.ratio_for(self.actual)) }

    /// _tick: spring + damping — overshoot, settle, never teleport.
    pub fn tick(&mut self) {
        let target = self.target_angle();
        self.velocity += (target - self.angle) * 0.075;
        self.velocity *= 0.90;
        self.velocity = self.velocity.clamp(-9.0, 9.0);
        self.angle += self.velocity;
        if (target - self.angle).abs() < 0.05 && self.velocity.abs() < 0.05 {
            self.angle = target; self.velocity = 0.0; self.active = false;
        }
    }

    pub fn is_active(&self) -> bool { self.active }

    /// paintEvent: (w, h) box, cx = w/2, cy = h*0.58, radius = max(6, min(0.46w, 0.46h)).
    pub fn paint(&self, painter: &Painter, rect: Rect) {
        let w = rect.width(); let h = rect.height();
        let cx = rect.left() + w / 2.0;
        let cy = rect.top() + h * 0.58;
        let radius = (w * 0.46).min(h * 0.46).max(6.0);
        let track_w = 2.0_f32;
        // dial degrees -> screen point (0 = up, clockwise)
        let at = |deg: f64, rad: f32| -> Pos2 { let a = deg.to_radians() as f32; pos2(cx + rad * a.sin(), cy - rad * a.cos()) };
        let arc = |deg0: f64, sweep: f64, rad: f32| -> Vec<Pos2> {
            let steps = ((sweep.abs() / 4.0).ceil() as usize).max(2);
            (0..=steps).map(|i| at(deg0 + sweep * i as f64 / steps as f64, rad)).collect()
        };
        // 1. flat thin dial track (#E7ECF4, 2px, flat caps)
        painter.add(Shape::line(arc(Self::START, Self::SPAN, radius), Stroke::new(track_w, Color32::from_rgb(0xE7, 0xEC, 0xF4))));
        // 2. magnifier window: sector from the pivot (alpha 46) + heavier arc on the track (alpha 210)
        if self.full_scale > 0.0 {
            let (lo, hi) = self.window;
            let start = self.ratio_for(Some(lo));
            let end = self.ratio_for(Some(hi));
            if end > start {
                let a0 = self.angle_for(start);
                let sweep = (end - start) * Self::SPAN;
                let mut sector = vec![pos2(cx, cy)];
                sector.extend(arc(a0, sweep, radius));
                let tint = Color32::from_rgba_unmultiplied(self.color.r(), self.color.g(), self.color.b(), 46);
                painter.add(Shape::Path(PathShape { points: sector, closed: true, fill: tint, stroke: Stroke::NONE.into() }));
                let line_col = Color32::from_rgba_unmultiplied(self.color.r(), self.color.g(), self.color.b(), 210);
                painter.add(Shape::line(arc(a0, sweep, radius), Stroke::new(track_w + 1.6, line_col)));
            }
        }
        // 3. five ticks at the ends and quarter points (#C3CCDA, 1px, radius-1 .. radius-5.5)
        let tick_col = Color32::from_rgb(0xC3, 0xCC, 0xDA);
        for i in 0..5 {
            let deg = self.angle_for(i as f64 / 4.0);
            painter.line_segment([at(deg, radius - 1.0), at(deg, radius - 5.5)], Stroke::new(1.0, tick_col));
        }
        // 4. set-point mark: the magnifier's centre lands here (colour alpha 150, 1.6px)
        if let Some(sp) = self.setpoint {
            let deg = self.angle_for(self.ratio_for(Some(sp)));
            let mark = Color32::from_rgba_unmultiplied(self.color.r(), self.color.g(), self.color.b(), 150);
            painter.line_segment([at(deg, radius + 1.5), at(deg, radius - 7.0)], Stroke::new(1.6, mark));
        }
        // 5. teardrop needle (#2B3648): hair-thin tail, pointed tip, no end dots
        let ang = self.angle.to_radians() as f32;
        let (ux, uy) = (ang.sin(), -ang.cos());
        let (vx, vy) = (ang.cos(), ang.sin());
        let length = radius - 5.0;
        let tip = pos2(cx + ux * length, cy + uy * length);
        let widest = 0.10 * length;
        let poly = vec![
            tip,
            pos2(cx + ux * widest + vx * 1.9, cy + uy * widest + vy * 1.9),
            pos2(cx - ux * 2.4 + vx * 0.45, cy - uy * 2.4 + vy * 0.45),
            pos2(cx - ux * 2.4 - vx * 0.45, cy - uy * 2.4 - vy * 0.45),
            pos2(cx + ux * widest - vx * 1.9, cy + uy * widest - vy * 1.9),
        ];
        painter.add(Shape::convex_polygon(poly, Color32::from_rgb(0x2B, 0x36, 0x48), Stroke::NONE));
    }
}

/// Caption of the full-scale dial (`{full_scale:g} {unit}` like device_card._refresh_range_label):
/// whole numbers without a decimal point, otherwise Rust's shortest float form (0.026, 0.25, 1.5).
pub fn fmt_full_scale(v: f64, unit_lower: &str) -> String {
    let num = if v > 0.0 && v.fract() == 0.0 && v < 1e6 { format!("{}", v as i64) } else { format!("{}", v) };
    format!("{num} {unit_lower}")
}
