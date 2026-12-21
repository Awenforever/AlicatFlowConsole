//! Excel loader tests ported from tests/test_core.py (ExcelTests, ExcelValueValidationTests).

use alicat_core::config::{default_config, load_config};
use alicat_core::excel::{column_index, column_letter, load_workbook_data, parse_number, retarget_conditions};
use alicat_core::model::*;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::PathBuf;

fn data_dir() -> PathBuf { PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../data") }
fn root_dir() -> PathBuf { PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../") }

#[test]
fn column_helpers() {
    assert_eq!(column_index("A"), Some(1));
    assert_eq!(column_index("Z"), Some(26));
    assert_eq!(column_index("AA"), Some(27));
    assert_eq!(column_index("H"), Some(8));
    assert_eq!(column_index(""), None);
    assert_eq!(column_index("1"), None);
    assert_eq!(column_letter(1), "A");
    assert_eq!(column_letter(8), "H");
    assert_eq!(column_letter(27), "AA");
}

#[test]
fn number_validation_matches_python() {
    assert_eq!(parse_number(&json!(12.5)).0, Some(12.5));
    assert_eq!(parse_number(&json!(12.5)).1, "ok");
    assert_eq!(parse_number(&json!("-3e2")).0, Some(-300.0));
    assert_eq!(parse_number(&json!("1,234.5")).0, Some(1234.5));
    assert_eq!(parse_number(&Value::Null), (None, "blank"));
    assert_eq!(parse_number(&json!("   ")), (None, "blank"));
    for bad in [json!("abc"), json!("1,2"), json!("12O"), json!("NaN"), json!("inf"), json!("1e309"), json!("#VALUE!"), json!("1.2.3"), json!(true)] {
        assert_eq!(parse_number(&bad), (None, "invalid"), "value {bad}");
    }
}

#[test]
fn generic_source_workbook_loads_all_conditions() {
    let path = data_dir().join("实验工况表.xlsx");
    if !path.exists() { return; }
    let mut cfg = default_config();
    for (mapping, column) in cfg.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) {
        mapping.column = column.to_string();
    }
    let data = load_workbook_data(&cfg.excel, Some(path.to_str().unwrap()), &cfg.devices).unwrap();
    assert_eq!(data.conditions.len(), 318, "conditions: {}", data.conditions.len());
    let first = &data.conditions[0];
    let ch4 = first.targets.get("ch4_main").copied().expect("ch4 target");
    assert!((ch4 - 196.6998284302373).abs() < 1e-6, "ch4={ch4}");
    assert_eq!(data.conditions.iter().filter(|c| !c.errors.is_empty()).count(), 0);
    assert!(data.conditions.iter().all(|c| !c.targets.is_empty()));
    assert_eq!(data.sheets.len(), 6);
    assert_eq!(data.display_columns.len(), 66);
    assert_eq!(data.display_columns[0], ("101.325kPa!A".to_string(), "序号".to_string()));
    assert!(data.headers["101.325kPa"][0] == "序号");
    // merged cell C2:C14 is filled into rows 2..14 source values
    let row3 = &data.conditions[1];
    assert!(row3.source_values.get("C").map(|v| v.as_str().map(|s| s.contains("3:1")).unwrap_or(false)).unwrap_or(false), "{:?}", row3.source_values.get("C"));
    // source_values includes numeric columns
    assert!(row3.source_values.contains_key("I"));
    let _ = (&data.stats, &data.warnings);
}

#[test]
fn flat_workbook_layout_matches_the_reference_values() {
    let path = data_dir().join("实验工况表_flat.xlsx");
    if !path.exists() { return; }
    let cfg = default_config();
    let mut excel = cfg.excel.clone();
    excel.layout = "flat".into();
    excel.sheets = vec!["Conditions".into()];
    excel.header_row = 1;
    excel.data_start_row = 2;
    excel.pressure_column = "C".into();
    excel.mixture_column = "D".into();
    excel.sequence_column = "E".into();
    excel.condition_id_column = "A".into();
    excel.mappings = vec![
        MappingConfig { device_id: "ch4_main".into(), column: "F".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "c2h4_500".into(), column: "G".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "n2_250".into(), column: "H".into(), ..MappingConfig::default() },
        MappingConfig { device_id: "ch4_coflow".into(), column: "I".into(), ..MappingConfig::default() },
    ];
    let data = load_workbook_data(&excel, Some(path.to_str().unwrap()), &cfg.devices).unwrap();
    assert_eq!(data.conditions.len(), 318);
    assert_eq!(data.conditions[0].condition_id, "101.325kPa|B1|1");
    let c2h4 = data.conditions[0].targets.get("c2h4_500").copied().unwrap();
    assert!((c2h4 - 65.566609).abs() < 1e-5, "c2h4={c2h4}");
    assert_eq!(data.conditions[0].pressure_kpa, Some(101.325));
    assert_eq!(data.conditions[0].sequence, "1");
    let _ = data.warnings;
}

#[test]
fn reference_config_workbook_and_retarget() {
    let path = data_dir().join("实验工况表.xlsx");
    if !path.exists() { return; }
    let cfg = load_config(Some(&root_dir().join("config.example.json"))).unwrap();
    if cfg.excel.mappings.iter().all(|m| m.column.is_empty()) { return; }
    let data = load_workbook_data(&cfg.excel, Some(path.to_str().unwrap()), &cfg.devices).unwrap();
    assert!(data.conditions.len() >= 300);
    let mut conds = data.conditions.clone();
    let mut mappings: Vec<MappingConfig> = cfg.excel.mappings.clone();
    for m in &mut mappings { m.enabled = false; }
    retarget_conditions(&mut conds, &mappings);
    assert!(conds.iter().all(|c| c.targets.is_empty()));
    retarget_conditions(&mut conds, &cfg.excel.mappings);
    assert!(conds.iter().any(|c| !c.targets.is_empty()));
    // error paths
    let empty = ExcelConfig::default();
    assert!(load_workbook_data(&empty, None, &cfg.devices).err().unwrap().to_string().contains("还没有选择 Excel 文件"));
    let missing = load_workbook_data(&empty, Some("no/such/file.xlsx"), &cfg.devices).err().unwrap();
    assert!(missing.to_string().contains("Excel 文件不存在"));
    let mut bad_sheets = cfg.excel.clone();
    bad_sheets.sheets = vec!["NOPE".into()];
    let err = load_workbook_data(&bad_sheets, Some(path.to_str().unwrap()), &cfg.devices).err().unwrap();
    assert!(err.to_string().contains("找不到工作表"));
}

#[test]
fn revalidate_device_mapping_matches_python_pending_edit_rules() {
    use alicat_core::excel::revalidate_device_mapping;
    use alicat_core::model::Condition;
    let mut cfg = default_config();
    let device = cfg.devices.iter().find(|d| d.id == "ch4_main").cloned().expect("ch4_main device");
    let mut mapping = cfg.excel.mappings.iter().find(|m| m.device_id == "ch4_main").cloned().expect("ch4_main mapping");
    mapping.column = "H".into(); mapping.column = "H".into();
    mapping.scale = 1.0; mapping.offset = 0.0; mapping.blank = "error".into();
    let mk = |sheet: &str, row: i64, h: Value| {
        let mut c = Condition { sheet: sheet.into(), source_row: row, ..Default::default() };
        c.source_values.insert("H".into(), h);
        c.errors.push("ch4_main 旧错误".into());
        c.errors.push("other 旧错误".into());
        c.warnings.push("ch4_main 旧警告".into());
        c
    };
    let mut conds = vec![mk("S", 2, json!("10")), mk("S", 3, json!("abc")), mk("S", 4, json!("20")), mk("S", 5, json!(null)), mk("S", 6, json!("999999"))];
    conds[0].targets.insert("ch4_main".into(), -1.0);
    revalidate_device_mapping(&mut conds, &cfg.devices, &mapping);
    // row 1: valid -> target 10, raw 10, stale device messages cleared, other owners kept
    assert_eq!(conds[0].targets.get("ch4_main").copied(), Some(10.0));
    assert_eq!(conds[0].raw.get("ch4_main").copied().flatten(), Some(10.0));
    assert_eq!(conds[0].errors, vec!["other 旧错误".to_string()]);
    assert!(conds[0].warnings.is_empty());
    // row 2: invalid -> error + no target + raw None
    assert!(!conds[1].targets.contains_key("ch4_main"));
    assert_eq!(conds[1].raw.get("ch4_main").copied().flatten(), None);
    assert!(conds[1].errors.iter().any(|e| e == "ch4_main 的 Excel 值不是有效数字：'abc'。"), "{:?}", conds[1].errors);
    // row 3: valid again
    assert_eq!(conds[2].targets.get("ch4_main").copied(), Some(20.0));
    // row 4: blank with policy error -> error, no target
    assert!(!conds[3].targets.contains_key("ch4_main"));
    assert!(conds[3].errors.iter().any(|e| e == "ch4_main 的 Excel 单元格为空。"), "{:?}", conds[3].errors);
    // row 5: above limit -> error naming the limit, no target
    assert!(!conds[4].targets.contains_key("ch4_main"));
    let limit = device.full_scale.min(device.max_setpoint);
    assert!(conds[4].errors.iter().any(|e| e.contains("超出允许上限") && e.contains(&format!("{limit}"))), "{:?} in {:?}", conds[4].errors, limit);
    // blank policy zero: warning + target 0
    mapping.blank = "zero".into();
    let mut cs = vec![mk("S", 2, json!(null))];
    revalidate_device_mapping(&mut cs, &cfg.devices, &mapping);
    assert_eq!(cs[0].targets.get("ch4_main").copied(), Some(0.0));
    assert!(cs[0].warnings.iter().any(|w| w == "ch4_main 空值，按空值策略填 0。"));
    // unknown device: untouched
    let mut m2 = mapping.clone(); m2.device_id = "nope".into();
    let before = conds.clone();
    revalidate_device_mapping(&mut conds, &cfg.devices, &m2);
    assert_eq!(conds, before);
}
