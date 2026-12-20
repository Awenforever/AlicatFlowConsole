//! Per-sheet visible columns of an Excel workbook (port of main_window._all_sheet_columns /
//! _normalized_sheet_columns / _filtered_conditions and the workbook key of _apply_workbook).
//!
//! Python keeps `cfg.ui_sheet_columns[workbook_key] = {sheet: [letters]}` so an import's column
//! choice survives a restart. The key is the first 16 hex chars of
//! sha256(path + "|" + repr(sheets) + "|" + repr(headers)). A saved selection may be partial:
//! sheets missing from it keep all their columns, letters outside a sheet's headers are dropped,
//! and every sheet whose resulting letter set is empty is left out of the condition table.

use crate::excel::column_letter;
use crate::model::{Condition, WorkbookData};
use std::collections::{BTreeMap, BTreeSet};

/// Sheet name -> upper-case column letters visible for that sheet.
pub type SheetColumns = BTreeMap<String, BTreeSet<String>>;
/// Persisted form: sheet name -> list of upper-case letters.
pub type SavedSheetColumns = BTreeMap<String, Vec<String>>;

fn repr_list(values: &[String]) -> String {
    let items: Vec<String> = values.iter().map(|s| crate::session::py_repr(s)).collect();
    format!("[{}]", items.join(", "))
}

/// repr(data.headers): a dict literal in the workbook's sheet order (Python insertion order).
fn repr_headers(data: &WorkbookData) -> String {
    let parts: Vec<String> = data.sheets.iter().map(|sheet| {
        let headers = data.headers.get(sheet).map(|v| v.as_slice()).unwrap_or(&[]);
        format!("{}: {}", crate::session::py_repr(sheet), repr_list(headers))
    }).collect();
    format!("{{{}}}", parts.join(", "))
}

/// hashlib.sha256((path + "|" + repr(sheets) + "|" + repr(headers)).encode("utf-8")).hexdigest()[:16]
pub fn workbook_key(data: &WorkbookData) -> String {
    use sha2::{Digest, Sha256};
    let text = workbook_key_text(data);
    let digest = Sha256::digest(text.as_bytes());
    let hex: String = digest.iter().map(|b| format!("{b:02x}")).collect();
    hex[..16].to_string()
}

/// The exact string hashed for the workbook key (path|repr(sheets)|repr(headers)).
pub fn workbook_key_text(data: &WorkbookData) -> String {
    format!("{}|{}|{}", data.path, repr_list(&data.sheets), repr_headers(data))
}

/// _all_sheet_columns: every letter covered by a sheet's header row.
pub fn all_sheet_columns(data: &WorkbookData) -> SheetColumns {
    data.sheets.iter().map(|sheet| {
        let count = data.headers.get(sheet).map(|h| h.len()).unwrap_or(0);
        let letters: BTreeSet<String> = (1..=count).map(|i| column_letter(i).to_uppercase()).collect();
        (sheet.clone(), letters)
    }).collect()
}

/// _normalized_sheet_columns: saved=None keeps everything; otherwise the saved letters (upper-cased)
/// intersected with the sheet's headers, a sheet absent from `saved` keeping all its columns.
pub fn normalize_sheet_columns(data: &WorkbookData, saved: Option<&SavedSheetColumns>) -> SheetColumns {
    let available = all_sheet_columns(data);
    let Some(saved) = saved else { return available; };
    available.into_iter().map(|(sheet, avail)| {
        let chosen: BTreeSet<String> = match saved.get(&sheet) {
            Some(letters) => letters.iter().map(|l| l.to_uppercase()).filter(|l| avail.contains(l)).collect(),
            None => avail.clone(),
        };
        (sheet, chosen)
    }).collect()
}

/// _filtered_conditions: only conditions of sheets that still have at least one visible column.
pub fn filter_conditions(conditions: &[Condition], selections: &SheetColumns) -> Vec<Condition> {
    conditions.iter().filter(|c| selections.get(&c.sheet).map(|letters| !letters.is_empty()).unwrap_or(false)).cloned().collect()
}

/// The letters of all sheets as one set (used by text-column candidates like Python's union of
/// _sheet_visible_columns).
pub fn visible_letters(selections: &SheetColumns) -> BTreeSet<String> {
    selections.values().flat_map(|letters| letters.iter().cloned()).collect()
}

/// Persistable form {sheet: sorted letters}.
pub fn to_config_selection(selections: &SheetColumns) -> SavedSheetColumns {
    selections.iter().map(|(sheet, letters)| (sheet.clone(), letters.iter().cloned().collect())).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::{Condition, WorkbookData};

    fn cond(sheet: &str, index: i64) -> Condition {
        Condition { index, condition_id: format!("{sheet}-{index}"), sheet: sheet.to_string(), ..Condition::default() }
    }

    fn workbook() -> WorkbookData {
        let mut headers: BTreeMap<String, Vec<String>> = BTreeMap::new();
        headers.insert("甲表".into(), vec!["序号".into(), "压力".into(), "气体".into()]);
        headers.insert("乙表".into(), vec!["序号".into(), "压力".into()]);
        WorkbookData {
            path: "C:\\data\\book.xlsx".into(),
            layout: "auto".into(),
            conditions: vec![cond("甲表", 0), cond("甲表", 1), cond("乙表", 2)],
            sheets: vec!["甲表".into(), "乙表".into()],
            headers, display_columns: Vec::new(), warnings: Vec::new(), errors: Vec::new(),
            max_by_device: BTreeMap::new(), stats: serde_json::Value::Null, dwell_column: String::new(),
        }
    }

    #[test]
    fn all_columns_are_letters_per_sheet_header() {
        let data = workbook();
        let all = all_sheet_columns(&data);
        assert_eq!(all["甲表"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B", "C"]);
        assert_eq!(all["乙表"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B"]);
        // no saved choice -> everything visible, all conditions kept
        let selections = normalize_sheet_columns(&data, None);
        assert_eq!(selections, all);
        assert_eq!(filter_conditions(&data.conditions, &selections).len(), 3);
    }

    #[test]
    fn saved_selection_is_normalized_like_python() {
        let data = workbook();
        // 甲表 keeps only b (lower-case is upper-cased, unknown letters dropped); 乙表 is absent
        // from the saved map -> all of its columns stay; a sheet listed with an empty list hides
        let mut saved: SavedSheetColumns = BTreeMap::new();
        saved.insert("甲表".into(), vec!["b".into(), "Z".into()]);
        let selections = normalize_sheet_columns(&data, Some(&saved));
        assert_eq!(selections["甲表"].iter().cloned().collect::<Vec<_>>(), vec!["B"]);
        assert_eq!(selections["乙表"].iter().cloned().collect::<Vec<_>>(), vec!["A", "B"]);
        // a sheet with no visible columns drops its conditions from the table
        saved.insert("乙表".into(), vec![]);
        let selections = normalize_sheet_columns(&data, Some(&saved));
        assert!(selections["乙表"].is_empty());
        let kept = filter_conditions(&data.conditions, &selections);
        assert!(kept.iter().all(|c| c.sheet == "甲表") && kept.len() == 2);
        // a saved sheet that is not in the workbook is ignored
        saved.insert("丙表".into(), vec!["A".into()]);
        let selections = normalize_sheet_columns(&data, Some(&saved));
        assert_eq!(selections.len(), 2);
        assert!(selections.contains_key("甲表") && selections.contains_key("乙表"));
        // every sheet empty -> no conditions at all
        let empty: SheetColumns = selections.keys().map(|s| (s.clone(), BTreeSet::new())).collect();
        assert!(filter_conditions(&data.conditions, &empty).is_empty());
    }

    #[test]
    fn selection_round_trips_through_the_config_form() {
        let data = workbook();
        let mut saved: SavedSheetColumns = BTreeMap::new();
        saved.insert("甲表".into(), vec!["C".into(), "A".into()]);
        let selections = normalize_sheet_columns(&data, Some(&saved));
        let again = to_config_selection(&selections);
        assert_eq!(again["甲表"], vec!["A".to_string(), "C".to_string()], "sorted like Python sorted(letters)");
        assert_eq!(again["乙表"], vec!["A".to_string(), "B".to_string()]);
        assert_eq!(visible_letters(&selections).into_iter().collect::<Vec<_>>(), vec!["A", "B", "C"]);
    }

    #[test]
    fn workbook_key_is_stable_and_sixteen_hex_chars() {
        let data = workbook();
        let key = workbook_key(&data);
        assert_eq!(key.len(), 16);
        assert!(key.chars().all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase()), "{key}");
        assert_eq!(key, workbook_key(&data));
        let mut other = data.clone();
        other.path = "C:\\data\\other.xlsx".into();
        assert_ne!(key, workbook_key(&other));
        let mut renamed = data.clone();
        renamed.headers.get_mut("乙表").unwrap().push("气体".into());
        assert_ne!(key, workbook_key(&renamed));
    }
}
