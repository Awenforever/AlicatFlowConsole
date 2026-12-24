//! Flow trend history for the device cards: the data half of Python ui/trend.py — TrendPoint and the sample
//! ring the cards read (main_window._append_trends → TrendPoint history). The chart painter (FlowTrendChart)
//! is ported separately on top of these types.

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
