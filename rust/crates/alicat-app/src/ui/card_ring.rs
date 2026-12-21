//! Animated rounded ring painted over a device card — port of device_card.CardBorder's
//! hover/edit ring:
//!   * enterEvent -> _animate_border(1.0); leaveEvent -> 0.0 unless editing;
//!   * QPropertyAnimation on "progress", 150 ms, OutCubic, start = current progress;
//!   * paintEvent: alpha = progress; if alpha > 0.004 draw a rounded rect of the card's ink
//!     (set_tone_ink: warn #B54708 / error #C0322F / else the device colour) inset 1.1 px,
//!     radius 9.6, pen 1.6, colour alpha = int(235 * alpha).
//! The ring is an overlay (no stylesheet churn per event in Qt; here simply painted last).

use egui::{Color32, CornerRadius, Painter, Rect, Stroke, StrokeKind};
use std::collections::BTreeMap;
use std::time::Instant;

/// Hover animation duration (device_card.py: self._hover_anim.setDuration(150)).
pub const RING_MS: f32 = 150.0;

/// QEasingCurve.OutCubic: 1 - (1 - t)^3.
pub fn out_cubic(t: f32) -> f32 {
    let t = t.clamp(0.0, 1.0);
    1.0 - (1.0 - t) * (1.0 - t) * (1.0 - t)
}

/// CardBorder.paintEvent alpha: int(235 * progress) when progress > 0.004, else nothing (0).
pub fn ring_alpha(progress: f32) -> u8 {
    let p = progress.clamp(0.0, 1.0);
    if p > 0.004 { (235.0 * p).round().clamp(0.0, 255.0) as u8 } else { 0 }
}

/// One running animation: progress goes from start to target in RING_MS with OutCubic.
#[derive(Clone, Debug)]
pub struct RingAnim {
    pub start: f32,
    pub target: f32,
    pub t0: Instant,
}

impl RingAnim {
    pub fn value(&self, now: Instant) -> f32 {
        let ms = now.saturating_duration_since(self.t0).as_millis() as f32;
        if ms >= RING_MS { self.target } else { self.start + (self.target - self.start) * out_cubic(ms / RING_MS) }
    }
    pub fn active(&self, now: Instant) -> bool { self.value(now) != self.target }
}

/// Progress of the hover ring of every device card, keyed by device id.
#[derive(Default, Clone, Debug)]
pub struct CardRings {
    map: BTreeMap<String, RingAnim>,
    /// Test hook: when true a new target is reached immediately (start = target), so an offscreen
    /// snapshot shows the steady-state ring without depending on frame timing.
    pub instant: bool,
}

impl CardRings {
    /// DeviceCard.enterEvent / leaveEvent -> _animate_border(target): a new 150 ms OutCubic
    /// animation starting at the current progress. Re-setting the running target is a no-op.
    pub fn set_target(&mut self, id: &str, target: f32, now: Instant) {
        let target = target.clamp(0.0, 1.0);
        let current = self.value(id, now);
        if let Some(a) = self.map.get(id) {
            if a.target == target { return; }
        } else if target == 0.0 {
            return;
        }
        let start = if self.instant { target } else { current };
        self.map.insert(id.to_string(), RingAnim { start, target, t0: now });
    }

    /// Current progress (0..1) of one card's ring.
    pub fn value(&self, id: &str, now: Instant) -> f32 {
        self.map.get(id).map(|a| a.value(now)).unwrap_or(0.0)
    }

    /// True while any ring is still animating (the caller keeps repainting at ~60 fps).
    pub fn any_active(&self, now: Instant) -> bool {
        self.map.values().any(|a| a.active(now))
    }

    /// Test helper: switch the instant mode and forget all running animations.
    pub fn set_instant(&mut self, instant: bool) {
        self.instant = instant;
        self.map.clear();
    }
}

/// CardBorder.paintEvent: rounded ring over the whole card (inset 1.1 px, radius 9.6 -> egui
/// integer radius 10, pen 1.6) in the card's ink at alpha int(235 * progress), or nothing while
/// alpha <= 0.004.
pub fn paint_ring(painter: &Painter, card: Rect, ink: Color32, progress: f32) {
    let alpha = ring_alpha(progress);
    if alpha == 0 { return; }
    let color = Color32::from_rgba_unmultiplied(ink.r(), ink.g(), ink.b(), alpha);
    painter.rect_stroke(card.shrink(1.1), CornerRadius::same(10), Stroke::new(1.6, color), StrokeKind::Middle);
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    #[test]
    fn easing_and_alpha_match_the_qt_animation() {
        assert_eq!(out_cubic(0.0), 0.0);
        assert!((out_cubic(0.5) - 0.875).abs() < 1e-6);
        assert_eq!(out_cubic(1.0), 1.0);
        assert_eq!(out_cubic(-1.0), 0.0);
        assert_eq!(out_cubic(3.0), 1.0);
        // int(235 * progress) with the 0.004 cutoff
        assert_eq!(ring_alpha(0.0), 0);
        assert_eq!(ring_alpha(0.004), 0);
        assert_eq!(ring_alpha(0.005), 1);
        assert_eq!(ring_alpha(0.5), 118);
        assert_eq!(ring_alpha(1.0), 235);
        assert_eq!(ring_alpha(1.5), 235);
    }

    #[test]
    fn hover_animates_in_150ms_out_cubic_and_reverses_from_the_current_value() {
        let t0 = Instant::now();
        let mut rings = CardRings::default();
        assert_eq!(rings.value("ch4", t0), 0.0);
        rings.set_target("ch4", 1.0, t0);
        assert_eq!(rings.value("ch4", t0), 0.0);
        assert!(rings.any_active(t0));
        // halfway in time: OutCubic(0.5) = 0.875
        assert!((rings.value("ch4", t0 + Duration::from_millis(75)) - 0.875).abs() < 1e-4);
        // done after 150 ms
        assert_eq!(rings.value("ch4", t0 + Duration::from_millis(150)), 1.0);
        assert!(!rings.any_active(t0 + Duration::from_millis(150)));
        // leaving 50 ms later reverses from the current value (1.0) down to 0
        let t_leave = t0 + Duration::from_millis(200);
        rings.set_target("ch4", 0.0, t_leave);
        let mid = rings.value("ch4", t_leave + Duration::from_millis(75));
        assert!((mid - (1.0 - 0.875)).abs() < 1e-4, "reverse mid = {mid}");
        assert_eq!(rings.value("ch4", t_leave + Duration::from_millis(150)), 0.0);
        // re-entering while the leave animation runs starts from the current value, not from 0
        rings.set_target("ch4", 1.0, t_leave + Duration::from_millis(100));
        let v = rings.value("ch4", t_leave + Duration::from_millis(100 + 30));
        assert!(v > 0.1 && v < 1.0, "reversal continues from where it was: {v}");
        // setting the same target twice does not restart the animation
        let t1 = t_leave + Duration::from_millis(130);
        let before = rings.value("ch4", t1);
        rings.set_target("ch4", 1.0, t1);
        assert_eq!(rings.value("ch4", t1), before);
        // other cards are independent (same time base as the first card, unaffected by its reversals)
        rings.set_target("c2h4", 1.0, t0);
        assert!((rings.value("c2h4", t0 + Duration::from_millis(75)) - 0.875).abs() < 1e-4);
        assert!((rings.value("c2h4", t0 + Duration::from_millis(150)) - 1.0).abs() < 1e-6);
        // ch4 re-entered at t_leave+100 (150 ms animation), so nothing is active 250 ms after t_leave
        assert!(!rings.any_active(t_leave + Duration::from_millis(250)));
    }

    #[test]
    fn instant_mode_reaches_the_target_immediately() {
        let t0 = Instant::now();
        let mut rings = CardRings::default();
        rings.set_instant(true);
        rings.set_target("a", 1.0, t0);
        assert_eq!(rings.value("a", t0), 1.0);
        assert!(!rings.any_active(t0));
        rings.set_target("a", 0.0, t0);
        assert_eq!(rings.value("a", t0), 0.0);
        rings.set_instant(false);
        assert_eq!(rings.value("a", t0), 0.0);
        assert!(!rings.any_active(t0));
    }
}
