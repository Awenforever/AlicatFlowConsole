//! Read gas and unit out of an Excel header, without trusting exact wording (port of header_truth.py).
//!
//! The workbook is maintained by hand, so a column may say any of "CH4 (SCCM)", "ch4_sccm",
//! "甲烷流量 SCCM", "C2H4 - sccm" ... The header is the operator's declaration of what that column
//! means, so it outranks the gas read back from the instrument.

use regex::Regex;
use std::sync::LazyLock;

use crate::units::FLOW_UNITS;

/// Chemical formulas and the Chinese names a lab sheet is likely to use, longest/most specific first.
pub const GAS_TOKENS: &[(&str, &[&str])] = &[
    ("CH4", &["CH4", "CH₄", "METHANE", "甲烷"]),
    ("C2H4", &["C2H4", "C₂H₄", "ETHYLENE", "乙烯"]),
    ("C2H2", &["C2H2", "C₂H₂", "ACETYLENE", "乙炔"]),
    ("C2H6", &["C2H6", "乙烷"]),
    ("C3H8", &["C3H8", "PROPANE", "丙烷"]),
    ("CO2", &["CO2", "CO₂", "CARBONDIOXIDE", "二氧化碳"]),
    ("CO", &["CO", "CARBONMONOXIDE", "一氧化碳"]),
    ("N2", &["N2", "N₂", "NITROGEN", "氮气", "氮"]),
    ("H2", &["H2", "H₂", "HYDROGEN", "氢气", "氢"]),
    ("O2", &["O2", "O₂", "OXYGEN", "氧气", "氧"]),
    ("AIR", &["AIR", "空气"]),
    ("HE", &["HE", "HELIUM", "氦气", "氦"]),
    ("AR", &["AR", "ARGON", "氩气", "氩"]),
];

/// Flow units a header may declare: the app-wide unit list without SLM (units.py owns the list;
/// header_truth.py drops SLM because "slm" is not "SLPM" and a guessed unit would rescale a channel).
pub fn header_flow_units() -> Vec<&'static str> { FLOW_UNITS.iter().copied().filter(|u| *u != "SLM").collect() }

/// "co-flow" is a flow descriptor, not carbon monoxide: normalise it away before tokenising.
static CO_FLOW_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"CO[\s_-]*FLOW").unwrap());
/// Anything that is not a digit, an ASCII capital letter, a CJK ideograph or a subscript digit splits tokens.
static SPLIT_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new("[^0-9A-Z\u{4e00}-\u{9fff}\u{2080}-\u{2089}]+").unwrap());
const FLOW_WORDS: [&str; 3] = ["COFLOW", "CFLOW", "FLOW"];

fn header_tokens(text: &str) -> Vec<String> {
    let cleaned = text.trim().to_uppercase();
    let cleaned = CO_FLOW_RE.replace_all(&cleaned, "COFLOW");
    SPLIT_RE.split(&cleaned)
        .filter(|part| !part.is_empty() && !FLOW_WORDS.contains(&part))
        .map(|part| part.to_string())
        .collect()
}

fn is_cjk(ch: char) -> bool { ('\u{4e00}'..='\u{9fff}').contains(&ch) }

/// Gas declared by the header, or None when the header is ambiguous.
///
/// Matching is token-based so "CH4_COFLOW_SCCM" yields CH4 while a header like "流量 SCCM" (no species)
/// yields None rather than a wrong guess. Longest tokens are tried first so C2H4 never matches as CH4.
pub fn detect_gas(header: &str) -> Option<String> {
    let tokens = header_tokens(header);
    if tokens.is_empty() { return None; }
    // Exact token only: substring matching turned "PARAMETER" into AR, "H2S" into H2, "Heater power"
    // into HE — a suggestion the operator had to undo. A species must stand on its own in the header.
    for (canonical, aliases) in GAS_TOKENS {
        for alias in *aliases {
            let token = alias.to_uppercase().replace(' ', "");
            if tokens.iter().any(|t| *t == token) { return Some((*canonical).to_string()); }
        }
    }
    // Chinese names are unambiguous even when glued to another word ("甲烷流量"), while a Latin
    // substring is not ("AR" in "PARAMETER").
    for (canonical, aliases) in GAS_TOKENS {
        for alias in *aliases {
            if !alias.chars().any(is_cjk) { continue; }
            if tokens.iter().any(|part| part.contains(alias)) { return Some((*canonical).to_string()); }
        }
    }
    None
}

/// Flow unit declared by the header, or None. Exact token only, same rule as the gas.
pub fn detect_unit(header: &str) -> Option<String> {
    let tokens = header_tokens(header);
    for unit in header_flow_units() {
        if tokens.iter().any(|t| t == unit) { return Some(unit.to_string()); }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gas_tokens_are_exact_and_specific() {
        assert_eq!(detect_gas("CH4 (SCCM)").as_deref(), Some("CH4"));
        assert_eq!(detect_gas("ch4_sccm").as_deref(), Some("CH4"));
        assert_eq!(detect_gas("甲烷流量 SCCM").as_deref(), Some("CH4"));
        assert_eq!(detect_gas("C2H4 - sccm").as_deref(), Some("C2H4"));
        assert_eq!(detect_gas("C2H4").as_deref(), Some("C2H4"), "C2H4 never matches as CH4");
        assert_eq!(detect_gas("CH4_COFLOW_SCCM").as_deref(), Some("CH4"), "co-flow is not CO");
        assert_eq!(detect_gas("co-flow SCCM").as_deref(), None, "a co-flow column without a species declares nothing");
        assert_eq!(detect_gas("流量 SCCM").as_deref(), None, "no species: no wrong guess");
        assert_eq!(detect_gas("PARAMETER").as_deref(), None, "AR inside PARAMETER is not argon");
        assert_eq!(detect_gas("H2S").as_deref(), None, "H2S is not hydrogen");
        assert_eq!(detect_gas("Heater power").as_deref(), None, "HE inside HEATER is not helium");
        assert_eq!(detect_gas(""), None);
        assert_eq!(detect_gas("   "), None);
    }

    #[test]
    fn gas_aliases_and_chinese_names() {
        assert_eq!(detect_gas("CH₄ 流量 (SCCM)").as_deref(), Some("CH4"), "subscript formula");
        assert_eq!(detect_gas("C₂H₄ sccm").as_deref(), Some("C2H4"));
        assert_eq!(detect_gas("air sccm").as_deref(), Some("AIR"));
        assert_eq!(detect_gas("空气 (SLPM)").as_deref(), Some("AIR"));
        assert_eq!(detect_gas("氮气流量").as_deref(), Some("N2"), "Chinese name glued to another word still matches");
        assert_eq!(detect_gas("二氧化碳 SCCM").as_deref(), Some("CO2"));
        assert_eq!(detect_gas("ethylene (SLPM)").as_deref(), Some("C2H4"));
        assert_eq!(detect_gas("CO SCCM").as_deref(), Some("CO"));
        assert_eq!(detect_gas("CO2 SCCM").as_deref(), Some("CO2"));
        assert_eq!(detect_gas("H2 SCCM").as_deref(), Some("H2"));
        assert_eq!(detect_gas("O2 SCCM").as_deref(), Some("O2"));
        assert_eq!(detect_gas("Ar sccm").as_deref(), Some("AR"));
    }

    #[test]
    fn unit_tokens_exclude_slm_and_need_exact_match() {
        assert_eq!(detect_unit("CH4 (SLPM)").as_deref(), Some("SLPM"));
        assert_eq!(detect_unit("air sccm").as_deref(), Some("SCCM"));
        assert_eq!(detect_unit("nothing here").as_deref(), None);
        assert_eq!(detect_unit("CH4 (slm)").as_deref(), None, "\"slm\" is not SLPM");
        assert_eq!(detect_unit("CH4 (mlpm)").as_deref(), Some("MLPM"));
        assert_eq!(detect_unit("SCCM/SLPM").as_deref(), Some("SCCM"), "first listed unit wins");
        assert_eq!(header_flow_units().len(), 9);
        assert!(!header_flow_units().contains(&"SLM"));
    }

    #[test]
    fn tokenizer_folds_co_flow_and_keeps_subscripts_and_digits() {
        assert_eq!(header_tokens("ch₄ flow 500"), vec!["CH₄", "500"]);
        assert_eq!(header_tokens("CO-FLOW_CH4"), vec!["CH4"], "COFLOW is a flow descriptor and is dropped");
        assert_eq!(header_tokens("CO-FLOW"), Vec::<String>::new());
        assert_eq!(header_tokens("CO FLOW"), Vec::<String>::new(), "\"CO FLOW\" folds to COFLOW and is dropped");
        assert_eq!(header_tokens("   "), Vec::<String>::new());
    }

    /// Parity table captured from the Python reference (alicat_console.header_truth on 3138d28):
    /// (header, detect_gas, detect_unit) for 50 headers, including the ambiguous / adversarial cases.
    #[test]
    fn matches_the_python_reference_on_fifty_headers() {
        let rows: [(&str, Option<&str>, Option<&str>); 50] = [
        ("CH4 (SCCM)", Some("CH4"), Some("SCCM")),
        ("ch4_sccm", Some("CH4"), Some("SCCM")),
        ("甲烷流量 SCCM", Some("CH4"), Some("SCCM")),
        ("C2H4 - sccm", Some("C2H4"), Some("SCCM")),
        ("CH4_COFLOW_SCCM", Some("CH4"), Some("SCCM")),
        ("co-flow SCCM", None, Some("SCCM")),
        ("co-flow", None, None),
        ("流量 SCCM", None, Some("SCCM")),
        ("PARAMETER", None, None),
        ("H2S", None, None),
        ("Heater power", None, None),
        ("CH₄ 流量 (SCCM)", Some("CH4"), Some("SCCM")),
        ("C₂H₄ sccm", Some("C2H4"), Some("SCCM")),
        ("air sccm", Some("AIR"), Some("SCCM")),
        ("空气 (SLPM)", Some("AIR"), Some("SLPM")),
        ("氮气流量", Some("N2"), None),
        ("二氧化碳 SCCM", Some("CO2"), Some("SCCM")),
        ("ethylene (SLPM)", Some("C2H4"), Some("SLPM")),
        ("CO SCCM", Some("CO"), Some("SCCM")),
        ("CO2 SCCM", Some("CO2"), Some("SCCM")),
        ("H2 SCCM", Some("H2"), Some("SCCM")),
        ("O2 SCCM", Some("O2"), Some("SCCM")),
        ("Ar sccm", Some("AR"), Some("SCCM")),
        ("CH4 (SLPM)", Some("CH4"), Some("SLPM")),
        ("nothing here", None, None),
        ("CH4 (slm)", Some("CH4"), None),
        ("CH4 (mlpm)", Some("CH4"), Some("MLPM")),
        ("SCCM/SLPM", None, Some("SCCM")),
        ("CH4 (NCCM)", Some("CH4"), Some("NCCM")),
        ("乙烷流量", Some("C2H6"), None),
        ("丙烷 SCCM", Some("C3H8"), Some("SCCM")),
        ("氦气流量 mlpm", Some("HE"), Some("MLPM")),
        ("氢气 SCCM", Some("H2"), Some("SCCM")),
        ("氧气 sccm", Some("O2"), Some("SCCM")),
        ("一氧化碳 SCCM", Some("CO"), Some("SCCM")),
        ("乙炔流量", Some("C2H2"), None),
        ("CO₂ 流量 (NLPM)", Some("CO2"), Some("NLPM")),
        ("N₂ flow LPM", Some("N2"), Some("LPM")),
        ("O₂ (SCMH)", Some("O2"), Some("SCMH")),
        ("CMM 流量", None, Some("CMM")),
        ("ch4", Some("CH4"), None),
        ("Methane", Some("CH4"), None),
        ("CH4 + N2 (SCCM)", Some("CH4"), Some("SCCM")),
        ("流量 500 sccm CH4", Some("CH4"), Some("SCCM")),
        ("测试", None, None),
        ("CO_FLOW_SCCM", None, Some("SCCM")),
        ("CFLOW", None, None),
        ("  CH4  ", Some("CH4"), None),
        ("NH3 (SCCM)", None, Some("SCCM")),
        ("SO2 SCCM", None, Some("SCCM")),
        ];
        for (header, gas, unit) in rows {
            assert_eq!(detect_gas(header).as_deref(), gas, "detect_gas({header:?})");
            assert_eq!(detect_unit(header).as_deref(), unit, "detect_unit({header:?})");
        }
        assert_eq!(header_flow_units(), vec!["SCCM", "NCCM", "CCM", "MLPM", "SLPM", "NLPM", "LPM", "SCMH", "CMM"]);
    }
}
