//! Small shared formatting helpers.

/// Python-like `{:g}` formatting with up to `sig` significant digits.
pub fn format_g(value: f64, sig: usize) -> String {
    if value == 0.0 { return "0".into(); }
    if !value.is_finite() { return format!("{value}"); }
    let exp = value.abs().log10().floor() as i32;
    if exp < -4 || exp >= sig as i32 {
        let mantissa = format!("{:.*}", sig - 1, value / 10f64.powi(exp));
        let mantissa = mantissa.trim_end_matches('0').trim_end_matches('.');
        let sign = if exp < 0 { '-' } else { '+' };
        format!("{mantissa}e{sign}{:02}", exp.abs())
    } else {
        let decimals = (sig as i32 - 1 - exp).max(0) as usize;
        let s = format!("{:.*}", decimals, value);
        if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.').to_string() } else { s }
    }
}
