//! Protocol tests ported from the Python reference (test_core.py, test_precision,
//! test_counts_setpoint, test_frame_integrity, test_frame_noise, test_capability_table,
//! test_manufacturer, test_gas_identity, test_gas_register).

use alicat_core::error::CoreError;
use alicat_core::model::*;
use alicat_core::protocol::*;
use alicat_core::transport::is_read_only_command;

const GOOD: &str = "A +101.33 +025.00 +000.000 +196.700 +196.6998 CH4";

fn assert_almost(a: Option<f64>, b: f64, places: i64) {
    let a = a.expect("expected a number");
    let tol = 0.5 * 10f64.powi(-places as i32);
    assert!((a - b).abs() <= tol, "{a} != {b} (places {places})");
}

#[test]
fn standard_frame_and_totalizer() {
    let frame = parse_frame(GOOD, Some("A"), 4).unwrap();
    assert_eq!(frame.unit_id, "A");
    assert_almost(frame.pressure(), 101.33, 2);
    assert_almost(frame.setpoint(), 196.6998, 4);
    assert_eq!(frame.gas, "CH4");
    assert!(frame.status.is_empty());

    let line = "A +101.33 +025.00 +000.000 +196.700 +196.6998 +000123.4 CH4 HLD";
    let frame = parse_frame(line, Some("A"), 4).unwrap();
    assert_almost(frame.setpoint(), 196.6998, 4);
    assert_eq!(frame.gas, "CH4");
    assert_eq!(frame.status, vec!["HLD"]);
    assert_almost(frame.total(), 123.4, 1);
}

#[test]
fn status_codes_and_critical() {
    let line = "B +060.00 +025.00 +010.000 +010.000 +010.000 N2 MOV VOV";
    let frame = parse_frame(line, Some("B"), 4).unwrap();
    assert_eq!(frame.status, vec!["MOV", "VOV"]);
    assert!(frame.critical_status().is_empty());
    let line = "B +060.00 +025.00 +010.000 +010.000 +010.000 N2 ADC";
    let frame = parse_frame(line, Some("B"), 4).unwrap();
    assert_eq!(frame.critical_status(), vec!["ADC"]);
}

#[test]
fn wrong_unit_rejected_and_question_mark() {
    assert!(matches!(parse_frame("A +1 +1 +1 +1 +1 Air", Some("B"), 4), Err(CoreError::UnitMismatch(_))));
    assert!(matches!(parse_frame("?", Some("A"), 4), Err(CoreError::DeviceRejected(_))));
    assert!(matches!(parse_frame("?", None, 4), Err(CoreError::DeviceRejected(_))));
}

#[test]
fn setpoint_commands_and_precision() {
    assert_eq!(build_setpoint("a", 1.23456, 4), "AS1.2346");
    assert_eq!(build_setpoint("a", 1.23456, 3), "AS1.235");
    assert_eq!(build_setpoint("B", 12.6, 0), "BS13");
    assert_eq!(build_setpoint("C", 1.2, 4), "CS1.2000");
    assert_eq!(infer_setpoint_decimals("A +001.00 +024.0 +010.000 +010.000 +010.0000 Air", 4), 4);
    assert_eq!(infer_setpoint_decimals("A +001.00 +024.0 +010.000 +010.000 +010.00 Air", 4), 2);
    assert_eq!(infer_setpoint_decimals("A 1 2 3 4 5 Air", 4), 0);
    assert_eq!(infer_setpoint_decimals("garbage", 4), 4);
    assert_eq!(round_to_decimals(1.23445, 4), 1.2345);
    assert_eq!(round_to_decimals(196.69983, 3), 196.7);
    assert_eq!(round_to_decimals(196.69983, 0), 197.0);
}

#[test]
fn simulator_frame_roundtrip() {
    let line = format_frame("A", 101.3, 24.0, 0.0, 10.0, 10.0, "CH4", &[]);
    let frame = parse_frame(&line, Some("A"), 4).unwrap();
    assert_almost(frame.setpoint(), 10.0, 4);
    assert_almost(frame.mass_flow(), 10.0, 3);
    assert_eq!(frame.gas, "CH4");
}

#[test]
fn old_firmware_counts_setpoint() {
    assert_eq!(build_setpoint_counts("A", 0.123, 2.0, 64000.0).unwrap(), "A 3936");
    assert_eq!(build_setpoint_counts("A", 0.100, 2.0, 64000.0).unwrap(), "A 3200");
    assert_eq!(build_setpoint_counts("A", 0.0, 2.0, 64000.0).unwrap(), "A 0");
    assert_eq!(build_setpoint_counts("E", 12.5, 250.0, 64000.0).unwrap(), "E 3200");
    assert_eq!(build_setpoint_counts("E", 250.0, 250.0, 64000.0).unwrap(), "E 64000");
    assert!(build_setpoint_counts("A", 0.1, 0.0, 64000.0).is_err());
    assert_eq!(build_setpoint_counts("A", -1.0, 2.0, 64000.0).unwrap(), "A 0");
    assert!(build_shut("A", "counts", None).is_err());
    assert_eq!(build_shut("A", "counts", Some(2.0)).unwrap(), "A 0");
    assert_eq!(build_shut("A", "text", Some(2.0)).unwrap(), "AS0.0000");
}

#[test]
fn simple_command_builders() {
    assert_eq!(build_poll(" a "), "A");
    assert_eq!(build_firmware("a"), "AVE");
    assert_eq!(build_control_variable("a"), "ALV");
    assert_eq!(build_setpoint_query("a"), "ALS");
    assert_eq!(build_cancel_hold("a"), "AC");
    assert_eq!(build_hold_closed("a"), "AHC");
    assert_eq!(build_data_frame_query("a"), "A??D*");
    assert_eq!(build_manufacturer("a"), "A??M*");
    assert_eq!(build_register_read("a", 125), "A $$R125");
    assert_eq!(build_register_write("a", 46, 2), "A $$W46=2");
    assert_eq!(build_tare("a"), "A $$V");
    assert_eq!(build_pressure_tare("a"), "A $$P");
    assert_eq!(build_totalizer_reset("a"), "A $$T");
    assert_eq!(build_screen_lock("a"), "A $$L");
    assert_eq!(build_screen_unlock("a"), "A $$U");
    assert_eq!(build_default_unit("a", 5, 7).unwrap(), "A FPS 1 0 0 5 7");
    assert!(build_default_unit("a", -1, 7).is_err());
}

#[test]
fn frame_integrity_rejects_damage() {
    let frame = parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00   C2H4", Some("F"), 4).unwrap();
    assert_eq!(frame.gas, "C2H4");
    assert_almost(frame.pressure(), 14.82, 2);
    assert!(matches!(parse_frame("F +014.82 +017.33 -000.0&Z\x07\x07r\x07\x07H4", Some("F"), 4), Err(CoreError::FrameNoise(_))));
    assert!(matches!(parse_frame("F +000.00 +00.000 +00.0 \u{fffd}", Some("F"), 4), Err(CoreError::FrameNoise(_))));
    assert!(matches!(parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00   C2H4$$", Some("F"), 4), Err(CoreError::FrameNoise(_))));
    let frame = parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00", Some("F"), 4).unwrap();
    assert_eq!(frame.gas, "");
}

#[test]
fn frame_noise_repairs_and_rejections() {
    let frame = parse_frame("A +101.33+025.00+000.000+196.700+196.6998 CH4", Some("A"), 4).unwrap();
    assert_eq!(frame.numeric.len(), 5);
    assert_almost(frame.temperature(), 25.0, 2);
    let frame = parse_frame("A+101.33 +025.00 +000.000 +196.700 +196.6998 CH4", Some("A"), 4).unwrap();
    assert_almost(frame.pressure(), 101.33, 2);
    let frame = parse_frame("A\r\nA +101.33 +025.00 +000.000 +196.7 +196.7 CH4", Some("A"), 4).unwrap();
    assert_almost(frame.pressure(), 101.33, 2);
    assert!(frame.raw.starts_with("A "));
    assert!(matches!(parse_frame("A +101.33 \x03 +025.00 +000.000 +196.7 +196.7 CH4", Some("A"), 4), Err(CoreError::FrameNoise(_))));
    assert!(matches!(parse_frame("A +101.33 +025", Some("A"), 4), Err(CoreError::FrameNoise(_))));
    assert!(matches!(parse_frame("A +101.33 +025.00 +000.000 +196.700 +196.6998 C.H4", Some("A"), 4), Err(CoreError::FrameNoise(_))));
    let frame = parse_frame("A +101.33 +025.00 +000.000 +196.7 +196.7 CH4 XYZ", Some("A"), 4).unwrap();
    assert!(frame.warnings.iter().any(|w| w.contains("XYZ")));
}

#[test]
fn mutated_frames_never_panic() {
    let mut seed: u64 = 20261121;
    let mut next = move || { seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407); (seed >> 33) as usize };
    let alphabet: Vec<char> = "0123456789+-. ACH4\r\n\x00\x07?XYZ/\\".chars().collect();
    for _ in 0..1500 {
        let mut text: Vec<char> = GOOD.chars().collect();
        let mutations = 1 + next() % 4;
        for _ in 0..mutations {
            if text.is_empty() { text.push('A'); }
            let op = next() % 3;
            let pos = next() % text.len();
            match op {
                0 => text[pos] = alphabet[next() % alphabet.len()],
                1 => { if text.len() > 1 { text.remove(pos); } },
                _ => text.insert(pos, alphabet[next() % alphabet.len()]),
            }
        }
        let s: String = text.iter().collect();
        let _ = parse_frame(&s, Some("A"), 4);
    }
}

const NEW_LAYOUT: &[&str] = &[
    "B D00 ID_ NAME______________________ TYPE_______ WIDTH NOTES___________________",
    "B D01 700 Unit ID                    string          1",
    "B D02 002 Abs Press                  s decimal     7/2 010 02 PSIA",
    "B D03 003 Flow Temp                  s decimal     7/2 002 02 `C",
    "B D04 004 Volu Flow                  s decimal     7/2 012 02 CCM",
    "B D05 005 Mass Flow                  s decimal     7/2 012 02 SCCM",
    "B D06 037 Mass Flow Setpt            s decimal     7/2 012 02 SCCM",
    "B D07 009 Mass Total 1               s decimal     9/1 006 02 Scm3",
    "B D08 703 Gas                        string          6",
];
const OLD_LAYOUT: &[&str] = &[
    "A D00  NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__ ",
    "A D01  Identifier  char           A       Z       _ ",
    "A D02  Pressure    signed   +000.00 +160.00    PSIA ",
    "A D03  Temperature signed   -010.00 +050.00       C ",
    "A D04  Volumetric  signed   +00.000 +02.000     LPM ",
    "A D05  Mass        signed   +00.000 +02.000    SLPM ",
    "A D06  SetPoint    unsigned  00.000  02.000    SLPM ",
];

fn to_rows(rows: &[&str]) -> Vec<String> { rows.iter().map(|s| s.to_string()).collect() }

#[test]
fn capability_table_new_and_old_layout() {
    let table = parse_data_table(&to_rows(NEW_LAYOUT));
    assert_eq!(table["mass flow"].unit, "SCCM");
    assert_eq!(table["abs press"].unit, "PSIA");
    assert_eq!(table["mass total"].unit, "Scm3");
    assert_eq!(table["mass flow"].min, "");
    assert_eq!(table["mass flow"].max, "");
    let table = parse_data_table(&to_rows(OLD_LAYOUT));
    assert_eq!(table["mass"].unit, "SLPM");
    assert_eq!(table["mass"].max, "+02.000");
    assert_eq!(table["pressure"].unit, "PSIA");
    let rows = vec!["A D05 \x08 Mass \x08 signed   +00.000 +02.000    SLPM ".to_string()];
    assert_eq!(parse_data_table(&rows)["mass"].unit, "SLPM");
    assert_eq!(data_table_unit(&to_rows(NEW_LAYOUT), "mass flow"), "SCCM");
    assert_eq!(data_table_unit(&to_rows(OLD_LAYOUT), "mass"), "SLPM");
    assert_eq!(data_table_unit(&to_rows(OLD_LAYOUT), "nonexistent"), "");
}

#[test]
fn manufacturer_block_parsing() {
    let new_rows = to_rows(&[
        "B  M00 ALICAT SCIENTIFIC",
        "B  M01 www.alicat.com",
        "B  M04 Model Number MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA,GAS:Ch4,WP:145,DP:14.5,SW.25",
        "B  M05 Serial Number 565229",
        "B  M09 Software Revision 10v23.0-R24",
    ]);
    let info = parse_manufacturer(&new_rows);
    assert_eq!(info["serial"], "565229");
    assert!(info["model"].contains("MC-L-500"));
    assert_eq!(info["firmware"], "10v23.0-R24");
    let old_rows = to_rows(&[
        "A M0  Alicat Scientific Inc.  ",
        "A M4  Mdl MC-2SLPM-D          ",
        "A M5  Serial No.  66740 ",
        "A M8  Software GP07R100",
    ]);
    let info = parse_manufacturer(&old_rows);
    assert_eq!(info["model"], "MC-2SLPM-D");
    assert_eq!(info["serial"], "66740");
    assert_eq!(info["firmware"], "GP07R100");
    let rows = vec!["E M4 \x08 Mdl MCR-250SLPM-D".to_string(), "E M5 \x08 Serial No. 61953".to_string()];
    let info = parse_manufacturer(&rows);
    assert_eq!(info["model"], "MCR-250SLPM-D");
    assert_eq!(info["serial"], "61953");
    assert!(parse_manufacturer(&to_rows(&["A D05  Mass  signed  +00.000 +02.000  SLPM"])).is_empty());
    let info = parse_manufacturer(&to_rows(&["A M5 Serial Number 42"]));
    assert_eq!(info["serial"], "42");
    assert!(!info.contains_key("model"));
}

#[test]
fn gas_identity_and_registers() {
    for (configured, readback) in [("CO", "CO2"), ("CO2", "CO"), ("N2", "N2O"), ("N2O", "N2")] {
        assert!(!gas_matches(configured, readback), "{configured} vs {readback}");
    }
    assert!(gas_matches("methane", "CH4"));
    assert!(gas_matches("CH4", "CH4"));
    assert!(gas_matches("Air", "AIR"));
    assert!(gas_matches("CH4", "CH4A"));
    assert!(gas_matches("", "CH4"));
    assert!(!gas_matches("CH4", ""));
    assert_eq!(normalize_gas(" ethylene "), "C2H4");
    assert_eq!(gas_register_for_firmware("GP07R100"), 46);
    assert_eq!(gas_register_for_firmware("gp07"), 46);
    assert_eq!(gas_register_for_firmware("10v23.0-R24"), 125);
    assert_eq!(gas_register_for_firmware(""), 125);
}

#[test]
fn resync_and_stream_frames() {
    assert_eq!(resync("A A +101.33 +025.00 +000.0 +196.7 +196.7 CH4", Some("A")), "A +101.33 +025.00 +000.0 +196.7 +196.7 CH4");
    assert_eq!(resync("A +101", Some("B")), "A +101");
    let frame = parse_stream_frame("+101.33 +025.00 +000.000 +196.700 +196.6998 CH4", "A", 4).unwrap();
    assert_eq!(frame.unit_id, "A");
    assert_almost(frame.pressure(), 101.33, 2);
    assert!(matches!(parse_stream_frame("A +101.33 +025.00 +000.0 +196.7 +196.7 CH4", "A", 4), Err(CoreError::FrameNoise(_))));
}

#[test]
fn control_variable_and_setpoint_query() {
    let (value, desc) = parse_control_variable("A 37").unwrap();
    assert_eq!(value, Some(37));
    assert_eq!(desc, "mass_flow");
    assert!(matches!(parse_control_variable("?"), Err(CoreError::DeviceRejected(_))));
    let q = parse_setpoint_query("B +000.00 +000.00 12 SCCM").unwrap();
    assert_eq!(q.current, Some(0.0));
    assert_eq!(q.unit_number, Some(12.0));
    assert_eq!(q.unit_label, "SCCM");
}

#[test]
fn read_only_command_whitelist() {
    for allowed in ["A", "a", "AVE", "ALV", "ALS", "A??D*", "A??M*"] {
        assert!(is_read_only_command(allowed), "{allowed} should be read-only");
    }
    for blocked in ["AS1.234", "AHC", "AC", "A $$V", "A $$W1=2", "A $$T", "A FPS 1 0 0 5 7", "A $$R1", "", ""] {
        assert!(!is_read_only_command(blocked), "{blocked} should be a write");
    }
}

#[test]
fn accepted_device_reports_tolerance_and_tolerance_helper() {
    let device = DeviceConfig { full_scale: 500.0, ..DeviceConfig::default() };
    assert!((setpoint_tolerance(&device, 0.0) - 0.5).abs() < 1e-9);
    assert!((setpoint_tolerance(&device, 0.2) - 0.2).abs() < 1e-9);
    let tiny = DeviceConfig { full_scale: 2.0, ..DeviceConfig::default() };
    assert!((setpoint_tolerance(&tiny, 0.0) - 0.01).abs() < 1e-9);
}
