//! Derived physical quantities from the readings a meter exposes (port of physics.py).

pub const GAS_PROPERTIES: &[(&str, f64, f64)] = &[
    ("AIR", 28.9647, 1.825e-5), ("N2", 28.0134, 1.760e-5), ("O2", 31.998, 2.020e-5),
    ("CH4", 16.043, 1.100e-5), ("C2H4", 28.054, 1.030e-5), ("C2H6", 30.070, 9.50e-6),
    ("C3H8", 44.097, 8.30e-6), ("CO2", 44.010, 1.470e-5), ("CO", 28.010, 1.780e-5),
    ("H2", 2.016, 8.80e-6), ("HE", 4.0026, 1.960e-5), ("AR", 39.948, 2.230e-5),
];
pub const R_UNIVERSAL: f64 = 8.314462618;
pub const STANDARD_PRESSURE_PA: f64 = 101325.0;
pub const STANDARD_TEMPERATURE_C: f64 = 0.0;
pub const STANDARD_TEMPERATURE_K: f64 = STANDARD_TEMPERATURE_C + 273.15;
pub const STANDARD_TEMPERATURE_25C_K: f64 = 298.15;
pub const PSI_TO_PA: f64 = 6894.757;
pub const STND_CONSISTENT: &str = "一致";
pub const STND_MISMATCH: &str = "不一致";
pub const FLOWING_FLOOR_PCT: f64 = 0.5;

pub fn gas_key(gas: &str) -> String { gas.trim().to_uppercase() }

fn properties(gas: &str) -> Option<(f64, f64)> {
    let key = gas_key(gas);
    GAS_PROPERTIES.iter().find(|(k, _, _)| *k == key).map(|(_, m, mu)| (*m, *mu))
}

pub fn molar_mass(gas: &str) -> Option<f64> { properties(gas).map(|(m, _)| m) }

pub fn dynamic_viscosity(gas: &str) -> Option<f64> { properties(gas).map(|(_, mu)| mu) }

/// Ideal-gas density at the meter, kg/m3.
pub fn actual_density(gas: &str, pressure_psia: Option<f64>, temperature_c: Option<f64>) -> Option<f64> {
    let mass = molar_mass(gas)?;
    let pressure_pa = pressure_psia? * PSI_TO_PA;
    let temperature_k = temperature_c? + 273.15;
    if pressure_pa <= 0.0 || temperature_k <= 0.0 { return None; }
    Some(pressure_pa * (mass / 1000.0) / (R_UNIVERSAL * temperature_k))
}

/// Actual/standard volumetric ratio, i.e. the CCM-per-SCCM factor.
pub fn standard_ratio(pressure_psia: Option<f64>, temperature_c: Option<f64>, reference_k: Option<f64>) -> Option<f64> {
    let pressure_pa = pressure_psia? * PSI_TO_PA;
    let temperature_k = temperature_c? + 273.15;
    if pressure_pa <= 0.0 || temperature_k <= 0.0 { return None; }
    let reference = reference_k.unwrap_or(STANDARD_TEMPERATURE_K);
    Some((pressure_pa / STANDARD_PRESSURE_PA) * (reference / temperature_k))
}

pub fn standard_ratio_25c(pressure_psia: Option<f64>, temperature_c: Option<f64>) -> Option<f64> {
    standard_ratio(pressure_psia, temperature_c, Some(STANDARD_TEMPERATURE_25C_K))
}

/// Re = rho*v*D/mu for the given bore.
pub fn reynolds(gas: &str, velocity: Option<f64>, diameter_mm: f64, density: Option<f64>) -> Option<f64> {
    let viscosity = dynamic_viscosity(gas)?;
    let velocity = velocity?;
    let density = density?;
    if diameter_mm <= 0.0 { return None; }
    Some(density * velocity.abs() * (diameter_mm / 1000.0) / viscosity)
}

pub fn flow_regime(re_number: Option<f64>) -> &'static str {
    let Some(re) = re_number else { return ""; };
    if re < 2300.0 { "层流" } else if re > 4000.0 { "湍流" } else { "过渡" }
}

/// Return "CCM/SCCM" (or LPM/SLPM) for the actual-over-standard ratio.
pub fn flow_unit_pair(mass_unit: &str, volumetric_unit: &str) -> String {
    let actual = volumetric_unit.trim().to_uppercase();
    let standard = mass_unit.trim().to_uppercase();
    if !actual.is_empty() && !standard.is_empty() && actual != standard { format!("{actual}/{standard}") }
    else if !actual.is_empty() { actual } else { String::new() }
}

/// The meter's own volumetric-to-mass ratio, from two readings.
pub fn measured_ratio(volumetric: Option<f64>, mass_flow: Option<f64>) -> Option<f64> {
    let v = volumetric?;
    let m = mass_flow?;
    if m.abs() < 1e-9 || v.abs() < 1e-9 { return None; }
    Some(v.abs() / m.abs())
}

/// Relative gap between the meter's ratio and the ideal-gas one.
pub fn standard_gap(measured: Option<f64>, derived: Option<f64>) -> Option<f64> {
    let measured = measured?;
    let derived = derived?;
    if derived <= 0.0 { return None; }
    Some((measured - derived).abs() / derived)
}

/// True when `value` is a real flow rather than zero-point noise.
pub fn is_flowing(value: Option<f64>, full_scale: f64) -> bool {
    let Some(v) = value else { return false; };
    let floor = full_scale.max(0.0) * FLOWING_FLOOR_PCT / 100.0;
    v.abs() > floor.max(1e-9)
}

fn format_g(value: f64, sig: usize) -> String {
    if value == 0.0 { return "0".into(); }
    let exp = value.abs().log10().floor() as i32;
    if exp < -4 || exp >= sig as i32 {
        let mantissa = format!("{:.*}", sig - 1, value / 10f64.powi(exp));
        let mantissa = trim_zeros(&mantissa);
        let sign = if exp < 0 { '-' } else { '+' };
        format!("{mantissa}e{sign}{:02}", exp.abs())
    } else {
        let decimals = (sig as i32 - 1 - exp).max(0) as usize;
        let s = format!("{:.*}", decimals, value);
        trim_zeros(&s)
    }
}

fn trim_zeros(s: &str) -> String {
    if s.contains('.') {
        let trimmed = s.trim_end_matches('0').trim_end_matches('.');
        trimmed.to_string()
    } else { s.to_string() }
}

/// One compact line for the card's reserved strip; ("", false) when not flowing.
pub fn physics_hint(gas: &str, mass_flow: Option<f64>, volumetric: Option<f64>,
    pressure_psia: Option<f64>, temperature_c: Option<f64>, pipe_diameter_mm: f64,
    full_scale: f64, velocity: Option<f64>, unit_pair: &str) -> (String, bool) {
    if !is_flowing(mass_flow, full_scale) && !is_flowing(volumetric, full_scale) {
        return (String::new(), false);
    }
    let mut parts: Vec<String> = Vec::new();
    let density = actual_density(gas, pressure_psia, temperature_c);
    let re_number = reynolds(gas, velocity, pipe_diameter_mm, density);
    let derived = standard_ratio(pressure_psia, temperature_c, None);
    let actual = measured_ratio(volumetric, mass_flow);
    let label = if unit_pair.is_empty() { "实际/标况" } else { unit_pair };
    let gap = standard_gap(actual, derived);
    let mismatch = gap.map(|g| g > 0.03).unwrap_or(false);
    if let Some(g) = gap {
        let mut head = format!("标况{} 偏差 {:.1}%", if mismatch { STND_MISMATCH } else { STND_CONSISTENT }, g * 100.0);
        if mismatch {
            if let (Some(a), Some(d)) = (actual, derived) {
                head.push_str(&format!(" · {label} 实测 {a:.3} ≠ 推算 {d:.3}"));
            }
        }
        parts.push(head);
    } else if let Some(d) = derived {
        parts.push(format!("{label} 推算 {d:.3}（缺体积流量，无法对比）"));
    }
    if parts.is_empty() { return (String::new(), false); }
    if !mismatch {
        if let Some(re) = re_number {
            parts.push(format!("Re {} {}", format_g(re, 3), flow_regime(Some(re))));
        }
    }
    (parts.join(" · "), mismatch)
}

/// Standard volumetric flow / pipe area, in m/s (ported from ui/view_state.py).
pub fn velocity_mps(volumetric: Option<f64>, unit: &str, pipe_diameter_mm: f64) -> Option<f64> {
    let v = volumetric?;
    if pipe_diameter_mm <= 0.0 { return None; }
    let sccm_per_unit = crate::units::flow_to_sccm(&crate::units::normalize_unit(unit))?;
    let factor = sccm_per_unit * 1e-6 / 60.0;
    let radius_m = pipe_diameter_mm / 2000.0;
    let area = std::f64::consts::PI * radius_m * radius_m;
    if area <= 0.0 { return None; }
    Some(v.abs() * factor / area)
}

/// Where the reading sits in the sensor range, in percent of full scale.
pub fn workpoint_pct(mass_flow: Option<f64>, full_scale: f64) -> Option<f64> {
    let v = mass_flow?;
    if full_scale <= 0.0 { return None; }
    Some(v.abs() / full_scale * 100.0)
}

/// Standard deviation of a reading series as a percentage of full scale.
pub fn noise_pct(values: &[Option<f64>], full_scale: f64) -> Option<f64> {
    let clean: Vec<f64> = values.iter().filter_map(|v| *v).collect();
    if clean.len() < 5 || full_scale <= 0.0 { return None; }
    let mean = clean.iter().sum::<f64>() / clean.len() as f64;
    let var = clean.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / (clean.len() - 1) as f64;
    Some(var.sqrt() / full_scale * 100.0)
}
