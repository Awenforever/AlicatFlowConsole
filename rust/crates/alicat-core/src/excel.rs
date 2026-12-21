//! Read the user's blocked workbook or a normalized flat workbook.
//! Port of alicat_console/excel_loader.py (reading side; calamine + merged-cell XML).

use crate::dwell::{find_dwell_column, parse_dwell_seconds};
use crate::error::{CoreError, CoreResult};
use crate::model::*;
use crate::units::{conversion_factor, normalize_unit};
use calamine::{Data, Reader};
use regex::Regex;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::io::Read;
use std::path::Path;
use std::sync::LazyLock;

static NUMBER_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$").unwrap());
static THOUSANDS_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d*)?(?:[eE][+-]?\d+)?$").unwrap());
static SHEET_TAG_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"<sheet\b[^>]*>").unwrap());
static REL_TAG_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"<Relationship\b[^>]*>").unwrap());
static MERGE_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r#"<mergeCell\b[^>]*ref="([A-Z]+)(\d+):([A-Z]+)(\d+)""#).unwrap());
static ATTR_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r#"(\w+(?::\w+)?)="([^"]*)""#).unwrap());

/// Excel column letter -> 1-based index ("A" -> 1, "AA" -> 27).
pub fn column_index(letter: &str) -> Option<usize> {
    let text = letter.trim().to_uppercase();
    if text.is_empty() { return None; }
    let mut value = 0usize;
    for ch in text.chars() {
        if !ch.is_ascii_uppercase() { return None; }
        value = value * 26 + (ch as usize - 'A' as usize + 1);
    }
    Some(value)
}

/// 1-based column index -> Excel letter.
pub fn column_letter(mut index: usize) -> String {
    if index == 0 { return String::new(); }
    let mut chars = Vec::new();
    while index > 0 {
        let rem = (index - 1) % 26;
        chars.push((b'A' + rem as u8) as char);
        index = (index - 1) / 26;
    }
    chars.iter().rev().collect()
}

pub fn clean_text(value: &Value) -> String {
    match value {
        Value::Null => String::new(),
        Value::String(s) => {
            let replaced = s.replace(['\r', '\n'], " ");
            replaced.split_whitespace().collect::<Vec<_>>().join(" ")
        }
        Value::Bool(b) => b.to_string(),
        Value::Number(n) => {
            if let Some(i) = n.as_i64() { i.to_string() }
            else if let Some(f) = n.as_f64() { f.to_string() }
            else { n.to_string() }
        }
        other => other.to_string(),
    }
}

fn number_text(f: f64) -> String {
    if f.fract() == 0.0 && f.abs() < 1e15 { format!("{}", f as i64) } else { format!("{f}") }
}

pub fn clean_text_number(value: &Value) -> String {
    match value {
        Value::Number(n) => {
            if let Some(i) = n.as_i64() { i.to_string() }
            else if let Some(f) = n.as_f64() { number_text(f) }
            else { n.to_string() }
        }
        other => clean_text(other),
    }
}

/// Return (value, status) where status is ok, blank or invalid.
pub fn parse_number(value: &Value) -> (Option<f64>, &'static str) {
    match value {
        Value::Null => (None, "blank"),
        Value::Bool(_) => (None, "invalid"),
        Value::Number(n) => match n.as_f64() {
            Some(f) if f.is_finite() => (Some(f), "ok"),
            _ => (None, "invalid"),
        },
        Value::String(raw) => {
            let text = clean_text(&Value::String(raw.clone()));
            if text.is_empty() { return (None, "blank"); }
            let mut normalized = text.clone();
            if normalized.contains(',') {
                if !THOUSANDS_RE.is_match(&normalized) { return (None, "invalid"); }
                normalized = normalized.replace(',', "");
            }
            if !NUMBER_RE.is_match(&normalized) { return (None, "invalid"); }
            match normalized.parse::<f64>() {
                Ok(f) if f.is_finite() => (Some(f), "ok"),
                _ => (None, "invalid"),
            }
        }
        _ => (None, "invalid"),
    }
}

fn parse_float(value: &Value) -> Option<f64> { parse_number(value).0 }

fn cell_preview(value: &Value) -> String {
    let text = clean_text_number(value);
    if text.is_empty() { return "空".into(); }
    if text.chars().count() > 48 {
        let cut: String = text.chars().take(45).collect();
        format!("{cut:?}...")
    } else {
        format!("{text:?}")
    }
}

#[derive(Debug, Clone)]
pub struct Sheet {
    pub name: String,
    pub rows: Vec<Vec<Value>>,
    pub merged: Vec<(usize, usize, usize, usize)>, // min_row, min_col, max_row, max_col (1-based)
}

impl Sheet {
    pub fn max_row(&self) -> usize { self.rows.len() }
    pub fn max_col(&self) -> usize { self.rows.iter().map(|r| r.len()).max().unwrap_or(0) }
    pub fn raw(&self, row: usize, col: usize) -> Value {
        if row == 0 || col == 0 { return Value::Null; }
        self.rows.get(row - 1).and_then(|r| r.get(col - 1)).cloned().unwrap_or(Value::Null)
    }
    /// Cell value with merged ranges resolved to the top-left cell.
    pub fn cell(&self, row: usize, col: usize) -> Value {
        for &(r1, c1, r2, c2) in &self.merged {
            if row >= r1 && row <= r2 && col >= c1 && col <= c2 {
                return self.raw(r1, c1);
            }
        }
        self.raw(row, col)
    }
}

#[derive(Debug, Clone)]
pub struct Workbook {
    pub sheets: Vec<Sheet>,
}

impl Workbook {
    pub fn sheet_names(&self) -> Vec<String> { self.sheets.iter().map(|s| s.name.clone()).collect() }
    pub fn sheet(&self, name: &str) -> Option<&Sheet> { self.sheets.iter().find(|s| s.name == name) }
}

fn attr(tag: &str, name: &str) -> Option<String> {
    for cap in ATTR_RE.captures_iter(tag) {
        if &cap[1] == name { return Some(cap[2].to_string()); }
    }
    None
}

fn zip_merged_cells(path: &Path) -> BTreeMap<String, Vec<(usize, usize, usize, usize)>> {
    let mut out: BTreeMap<String, Vec<(usize, usize, usize, usize)>> = BTreeMap::new();
    let Ok(file) = std::fs::File::open(path) else { return out; };
    let Ok(mut archive) = zip::ZipArchive::new(std::io::BufReader::new(file)) else { return out; };
    let read_entry = |archive: &mut zip::ZipArchive<std::io::BufReader<std::fs::File>>, name: &str| -> Option<String> {
        let mut entry = archive.by_name(name).ok()?;
        let mut text = String::new();
        entry.read_to_string(&mut text).ok()?;
        Some(text)
    };
    let Some(workbook) = read_entry(&mut archive, "xl/workbook.xml") else { return out; };
    let Some(rels_xml) = read_entry(&mut archive, "xl/_rels/workbook.xml.rels") else { return out; };
    let mut rels: BTreeMap<String, String> = BTreeMap::new();
    for tag in REL_TAG_RE.find_iter(&rels_xml) {
        let t = tag.as_str();
        if let (Some(id), Some(target)) = (attr(t, "Id"), attr(t, "Target")) {
            let target = target.trim_start_matches('/').to_string();
            rels.insert(id, target);
        }
    }
    let mut sheet_paths: Vec<(String, String)> = Vec::new();
    for tag in SHEET_TAG_RE.find_iter(&workbook) {
        let t = tag.as_str();
        let Some(name) = attr(t, "name") else { continue; };
        let Some(rid) = attr(t, "r:id").or_else(|| attr(t, "id")) else { continue; };
        let Some(target) = rels.get(&rid) else { continue; };
        let target = if target.starts_with("xl/") { target.clone() } else { format!("xl/{target}") };
        sheet_paths.push((name.replace("&amp;", "&"), target));
    }
    for (name, target) in sheet_paths {
        let Some(xml) = read_entry(&mut archive, &target) else { continue; };
        let mut ranges = Vec::new();
        for cap in MERGE_RE.captures_iter(&xml) {
            if let (Some(c1), Ok(r1), Some(c2), Ok(r2)) = (
                column_index(&cap[1]), cap[2].parse::<usize>(), column_index(&cap[3]), cap[4].parse::<usize>()) {
                ranges.push((r1, c1, r2, c2));
            }
        }
        if !ranges.is_empty() { out.insert(name, ranges); }
    }
    out
}

/// Open an .xlsx workbook: cell values via calamine, merged ranges via the sheet XML.
pub fn open_workbook(path: &Path) -> CoreResult<Workbook> {
    let mut wb = calamine::open_workbook_auto(path).map_err(|e| CoreError::Config(format!("无法打开 Excel 文件：{e}")))?;
    let names = wb.sheet_names().to_vec();
    let merged = zip_merged_cells(path);
    let mut sheets = Vec::new();
    for name in names {
        let range = wb.worksheet_range(&name).map_err(|e| CoreError::Config(format!("无法读取工作表 {name}：{e}")))?;
        let mut rows: Vec<Vec<Value>> = Vec::new();
        if let (Some(start), Some(end)) = (range.start(), range.end()) {
            let row_count = end.0 as usize + 1;
            let col_count = end.1 as usize + 1;
            rows = vec![vec![Value::Null; col_count]; row_count];
            for (r, row) in range.rows().enumerate() {
                let abs_r = start.0 as usize + r;
                if abs_r >= rows.len() { rows.resize(abs_r + 1, vec![Value::Null; col_count]); }
                for (c, cell) in row.iter().enumerate() {
                    let abs_c = start.1 as usize + c;
                    if abs_c >= rows[abs_r].len() { rows[abs_r].resize(abs_c + 1, Value::Null); }
                    let value = match cell {
                        Data::Empty => Value::Null,
                        Data::Int(i) => json!(i),
                        Data::Float(f) => if f.is_finite() { json!(f) } else { Value::Null },
                        Data::String(s) => json!(s),
                        Data::Bool(b) => json!(b),
                        Data::DateTime(dt) => json!(dt.as_f64()),
                        Data::DateTimeIso(s) => json!(s),
                        Data::DurationIso(s) => json!(s),
                        Data::Error(e) => json!(format!("#ERR({e:?})")),
                    };
                    rows[abs_r][abs_c] = value;
                }
            }
        }
        let ranges = merged.get(&name).cloned().unwrap_or_default();
        sheets.push(Sheet { name, rows, merged: ranges });
    }
    Ok(Workbook { sheets })
}

fn column_index_opt(letter: &str) -> Option<usize> { column_index(letter) }

fn split_column(key: &str) -> (Option<String>, String) {
    let text = key.trim();
    if text.is_empty() { return (None, String::new()); }
    if let Some(idx) = text.rfind('!') {
        let sheet = text[..idx].trim().to_string();
        let letter = text[idx + 1..].trim().to_uppercase();
        return (Some(sheet), letter);
    }
    (None, text.to_uppercase())
}

fn header_value(ws: &Sheet, row: usize, col: usize) -> String {
    clean_text_number(&ws.raw(row, col))
}

fn detect_header_row(ws: &Sheet) -> (usize, usize) {
    let limit = ws.max_row().min(400);
    let max_col = ws.max_col().max(1);
    let mut first_numeric = 0usize;
    'outer: for row in 1..=limit {
        for col in 1..=max_col {
            if matches!(ws.raw(row, col), Value::Number(_)) { first_numeric = row; break 'outer; }
        }
    }
    if first_numeric == 0 { return (1, 1); }
    if first_numeric == 1 { return (0, 1); }
    let mut header_row = first_numeric;
    for row in (1..first_numeric).rev() {
        let values: Vec<String> = (1..=max_col).map(|c| clean_text_number(&ws.raw(row, c))).filter(|v| !v.is_empty()).collect();
        let has_number = values.iter().any(|v| parse_float(&Value::String(v.clone())).is_some());
        if values.len() >= 2 && !has_number { header_row = row; break; }
    }
    (header_row, (header_row + 1).max(first_numeric))
}

fn row_has_number(ws: &Sheet, row: usize, max_col: usize) -> bool {
    for col in 1..=max_col {
        match ws.raw(row, col) {
            Value::Number(_) => return true,
            Value::String(s) => { if parse_float(&Value::String(s)).is_some() { return true; } }
            _ => {}
        }
    }
    false
}

fn row_source_values(ws: &Sheet, row: usize) -> BTreeMap<String, Value> {
    let mut values = BTreeMap::new();
    for col in 1..=ws.max_col() {
        let value = ws.cell(row, col);
        if !value.is_null() { values.insert(column_letter(col), value); }
    }
    values
}

fn display_columns(headers_by_sheet: &BTreeMap<String, Vec<String>>) -> Vec<(String, String)> {
    if headers_by_sheet.len() <= 1 {
        let headers = headers_by_sheet.values().next().cloned().unwrap_or_default();
        return headers.iter().enumerate().filter(|(_, l)| !l.trim().is_empty())
            .map(|(idx, label)| (column_letter(idx + 1), label.trim().to_string())).collect();
    }
    let mut columns = Vec::new();
    for (sheet, headers) in headers_by_sheet {
        for (idx, label) in headers.iter().enumerate() {
            if !label.trim().is_empty() { columns.push((format!("{sheet}!{}", column_letter(idx + 1)), label.trim().to_string())); }
        }
    }
    columns
}

fn declared_to_device(value: f64, mapping: &MappingConfig, device: Option<&DeviceConfig>) -> Result<f64, String> {
    let declared = normalize_unit(&mapping.unit);
    let device_unit = normalize_unit(device.map(|d| d.unit.as_str()).unwrap_or(""));
    if !declared.is_empty() && !device_unit.is_empty() && declared != device_unit {
        if conversion_factor(&declared, &device_unit).is_none() {
            return Err(format!("{}: 无法把 {declared} 换算成 {device_unit}", mapping.device_id));
        }
    }
    Ok(value)
}

fn allow_negative(device: &DeviceConfig) -> bool {
    let notes = device.notes.to_lowercase();
    notes.contains("bidirectional") || notes.contains("mcd")
}

fn signature(selected: &[String], headers: &BTreeMap<String, Vec<String>>, cfg: &ExcelConfig) -> String {
    let mut payload: Vec<String> = vec![cfg.layout.clone(), cfg.header_token.clone(), selected.join(",")];
    for sheet in selected {
        if let Some(h) = headers.get(sheet) { payload.extend(h.iter().cloned()); }
    }
    for m in &cfg.mappings { payload.push(format!("{}:{}", m.device_id, m.column)); }
    let mut hasher = Sha256::new();
    hasher.update(payload.join("\n").as_bytes());
    let digest = hasher.finalize();
    digest.iter().take(8).map(|b| format!("{b:02x}")).collect::<String>().chars().take(16).collect()
}

struct FlatResult {
    conditions: Vec<Condition>,
    headers_by_sheet: BTreeMap<String, Vec<String>>,
    warnings: Vec<String>,
    errors: Vec<String>,
    max_by_device: BTreeMap<String, f64>,
    display_columns: Vec<(String, String)>,
    signature: String,
}

fn load_flat(wb: &Workbook, selected: &[String], cfg: &ExcelConfig, _source: &str, devices: &[DeviceConfig]) -> FlatResult {
    let mut conditions: Vec<Condition> = Vec::new();
    let mut headers_by_sheet: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut warnings: Vec<String> = Vec::new();
    let mut errors: Vec<String> = Vec::new();
    let mut max_by_device: BTreeMap<String, f64> = BTreeMap::new();
    let device_map: BTreeMap<String, &DeviceConfig> = devices.iter().map(|d| (d.id.clone(), d)).collect();
    let mut previous_values: BTreeMap<String, f64> = BTreeMap::new();

    for sheet_name in selected {
        let Some(ws) = wb.sheet(sheet_name) else { continue; };
        let header_row = cfg.header_row.max(0) as usize;
        let start_row = (header_row + 1).max(cfg.data_start_row.max(0) as usize);
        let end_row = cfg.data_end_row.filter(|v| *v > 0).map(|v| v as usize).unwrap_or_else(|| ws.max_row());
        let max_col = ws.max_col();
        headers_by_sheet.insert(sheet_name.clone(), if header_row > 0 {
            (1..=max_col).map(|c| header_value(ws, header_row, c)).collect()
        } else { vec![String::new(); max_col] });

        if start_row == 0 { continue; }
        let last_row = end_row.min(ws.max_row());
        for row in start_row..=last_row {
            let mut raw_values: BTreeMap<String, Option<f64>> = BTreeMap::new();
            let mut invalid_values: BTreeMap<String, String> = BTreeMap::new();
            let mut row_has_data = false;
            for mapping in &cfg.mappings {
                if !mapping.enabled || mapping.column.is_empty() { continue; }
                let (bound_sheet, letter) = split_column(&mapping.column);
                if let Some(bs) = &bound_sheet { if bs != sheet_name { continue; } }
                let Some(col) = column_index_opt(&letter) else { errors.push(format!("映射列 {:?} 无效。", mapping.column)); continue; };
                let cell_value = ws.raw(row, col);
                let (number, status) = parse_number(&cell_value);
                if number.is_some() { row_has_data = true; }
                raw_values.insert(mapping.device_id.clone(), number);
                if status == "invalid" { invalid_values.insert(mapping.device_id.clone(), cell_preview(&cell_value)); }
            }
            if !row_has_data && !row_has_number(ws, row, max_col) { continue; }

            let mut seq = String::new();
            if let Some(seq_col) = column_index_opt(&cfg.sequence_column) {
                seq = clean_text_number(&ws.cell(row, seq_col));
            }
            let pressure = match column_index_opt(&cfg.pressure_column) {
                Some(col) => parse_float(&ws.cell(row, col)),
                None => None,
            };
            let mixture = match column_index_opt(&cfg.mixture_column) {
                Some(col) => clean_text_number(&ws.cell(row, col)),
                None => String::new(),
            };
            let mut condition_id = String::new();
            if !cfg.condition_id_column.is_empty() {
                if let Some(col) = column_index_opt(&cfg.condition_id_column) {
                    if col > 0 { condition_id = clean_text_number(&ws.cell(row, col)); }
                }
            }
            if seq.is_empty() { seq = (row - start_row + 1).to_string(); }
            if condition_id.is_empty() { condition_id = format!("{sheet_name}|R{row}"); }

            let mut cond_errors: Vec<String> = Vec::new();
            let mut cond_warnings: Vec<String> = Vec::new();
            let mut targets: BTreeMap<String, f64> = BTreeMap::new();
            let mut raw_out: BTreeMap<String, Option<f64>> = BTreeMap::new();
            for mapping in &cfg.mappings {
                if !mapping.enabled || mapping.column.is_empty() { continue; }
                let mut raw = raw_values.get(&mapping.device_id).copied().flatten();
                raw_out.insert(mapping.device_id.clone(), raw);
                if raw.is_none() {
                    if let Some(invalid) = invalid_values.get(&mapping.device_id) {
                        cond_errors.push(format!("{} 的 Excel 值不是有效数字：{invalid}。", mapping.device_id));
                        continue;
                    }
                    if mapping.blank == "zero" {
                        raw = Some(0.0);
                        cond_warnings.push(format!("{} 空值，按空值策略填 0。", mapping.device_id));
                    } else if mapping.blank == "hold" && previous_values.contains_key(&mapping.device_id) {
                        raw = previous_values.get(&mapping.device_id).copied();
                        cond_warnings.push(format!("{} 空值，沿用上一工况。", mapping.device_id));
                    } else {
                        cond_errors.push(format!("{} 的单元格为空。", mapping.device_id));
                        continue;
                    }
                }
                let raw_value = raw.unwrap_or(0.0);
                let device = device_map.get(&mapping.device_id).copied();
                let target = match declared_to_device(raw_value * mapping.scale + mapping.offset, mapping, device) {
                    Ok(v) => v,
                    Err(msg) => { cond_errors.push(msg); continue; }
                };
                if !target.is_finite() {
                    cond_errors.push(format!("{} 目标值不是有限数字。", mapping.device_id));
                    continue;
                }
                if let Some(device) = device {
                    let limit = if device.full_scale > 0.0 { device.full_scale.min(device.max_setpoint) } else { device.max_setpoint };
                    if target < 0.0 && !allow_negative(device) {
                        cond_errors.push(format!("{} 目标 {} < 0。", mapping.device_id, number_text(target)));
                    }
                    if limit > 0.0 && target.abs() > limit + 1e-9 {
                        cond_errors.push(format!("{} 目标 {} 超出允许上限 {}。", mapping.device_id, number_text(target), number_text(limit)));
                    }
                }
                targets.insert(mapping.device_id.clone(), target);
                previous_values.insert(mapping.device_id.clone(), target);
                let entry = max_by_device.entry(mapping.device_id.clone()).or_insert(0.0);
                if target > *entry { *entry = target; }
            }
            conditions.push(Condition {
                index: conditions.len() as i64,
                condition_id, sheet: sheet_name.clone(), pressure_kpa: pressure, mixture, sequence: seq,
                source_row: row as i64, block_index: 1, raw: raw_out, targets,
                source_values: row_source_values(ws, row).into_iter().collect(),
                errors: cond_errors, warnings: cond_warnings, dwell_seconds: None,
            });
        }
    }
    let display = display_columns(&headers_by_sheet);
    let sig = signature(selected, &headers_by_sheet, cfg);
    FlatResult { conditions, headers_by_sheet, warnings, errors, max_by_device, display_columns: display, signature: sig }
}

fn attach_dwell_columns(data: &mut WorkbookData) {
    let sheets: Vec<String> = data.headers.keys().cloned().collect();
    for sheet in sheets {
        let headers = data.headers.get(&sheet).cloned().unwrap_or_default();
        let column = find_dwell_column(&headers);
        if column.is_empty() { continue; }
        if data.dwell_column.is_empty() { data.dwell_column = column.clone(); }
        let Some(index) = headers.iter().position(|h| h == &column) else { continue; };
        let letter = column_letter(index + 1);
        for condition in data.conditions.iter_mut() {
            if condition.sheet != sheet { continue; }
            let raw_value = condition.source_values.get(&letter).cloned().unwrap_or(Value::Null);
            match parse_dwell_seconds(Some(&raw_value)) {
                Some(seconds) => { condition.dwell_seconds = Some(seconds); }
                None => {
                    if !raw_value.is_null() && raw_value != Value::String(String::new()) {
                        condition.warnings.push(format!("保温列 {column} 的值 {} 不是秒数，已忽略", preview_value(&raw_value)));
                    }
                }
            }
        }
    }
}

fn preview_value(v: &Value) -> String {
    match v {
        Value::String(s) => format!("{s:?}"),
        other => other.to_string(),
    }
}

/// Load a workbook into conditions using the generic auto layout (port of load_workbook_data).
pub fn load_workbook_data(cfg: &ExcelConfig, path_override: Option<&str>, devices: &[DeviceConfig]) -> CoreResult<WorkbookData> {
    let path = path_override.map(|s| s.trim().to_string()).filter(|s| !s.is_empty()).unwrap_or_else(|| cfg.path.trim().to_string());
    if path.is_empty() { return Err(CoreError::Config("还没有选择 Excel 文件。".into())); }
    if !Path::new(&path).exists() { return Err(CoreError::Config(format!("Excel 文件不存在：{path}"))); }
    let wb = open_workbook(Path::new(&path))?;
    let all_sheets = wb.sheet_names();
    let selected: Vec<String> = if !cfg.sheets.is_empty() {
        let missing: Vec<String> = cfg.sheets.iter().filter(|s| !all_sheets.contains(s)).cloned().collect();
        if !missing.is_empty() { return Err(CoreError::Config(format!("找不到工作表：{}", missing.join(", ")))); }
        all_sheets.iter().filter(|s| cfg.sheets.contains(*s)).cloned().collect()
    } else { all_sheets.clone() };

    let mut conditions: Vec<Condition> = Vec::new();
    let mut headers_by_sheet: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut warnings: Vec<String> = Vec::new();
    let mut errors: Vec<String> = Vec::new();
    let mut max_by_device: BTreeMap<String, f64> = BTreeMap::new();
    let mut final_signature = String::new();
    for sheet_name in &selected {
        let Some(ws) = wb.sheet(sheet_name) else { continue; };
        let (header_row, data_first) = detect_header_row(ws);
        let mut sub = cfg.clone();
        sub.layout = "flat".into();
        sub.sheets = vec![sheet_name.clone()];
        sub.header_row = header_row as i64;
        sub.data_start_row = data_first as i64;
        sub.data_end_row = None;
        let part = load_flat(&wb, std::slice::from_ref(sheet_name), &sub, &path, devices);
        let offset = conditions.len() as i64;
        for mut cond in part.conditions {
            cond.index += offset;
            conditions.push(cond);
        }
        headers_by_sheet.insert(sheet_name.clone(), part.headers_by_sheet.get(sheet_name).cloned().unwrap_or_default());
        warnings.extend(part.warnings);
        errors.extend(part.errors.into_iter().filter(|e| !e.contains("映射列") && !e.contains("工作表")));
        for (device_id, value) in part.max_by_device {
            let entry = max_by_device.entry(device_id).or_insert(0.0);
            if value > *entry { *entry = value; }
        }
        final_signature = part.signature;
    }
    final_signature = signature(&selected, &headers_by_sheet, cfg);
    let display = display_columns(&headers_by_sheet);
    let total = conditions.len();
    let mut data = WorkbookData {
        path: path.clone(),
        layout: "auto".into(),
        conditions,
        sheets: selected.clone(),
        headers: headers_by_sheet,
        display_columns: display,
        warnings,
        errors,
        max_by_device,
        stats: json!({"total": total, "sheets": selected.len(), "blocks": 0, "signature": final_signature}),
        dwell_column: String::new(),
    };
    attach_dwell_columns(&mut data);
    if data.conditions.is_empty() {
        data.errors.push("没有读到任何有效工况；请检查表头行、列映射和数据范围。".into());
    }
    if !data.errors.is_empty() {
        return Err(CoreError::Config(data.errors.iter().take(8).cloned().collect::<Vec<_>>().join("\n")));
    }
    Ok(data)
}

/// Recompute targets from cached raw values and the current mappings.
pub fn retarget_conditions(conditions: &mut [Condition], mappings: &[MappingConfig]) {
    let active: Vec<&MappingConfig> = mappings.iter().filter(|m| m.enabled && !m.column.is_empty()).collect();
    for cond in conditions.iter_mut() {
        let mut targets: BTreeMap<String, f64> = BTreeMap::new();
        for mapping in &active {
            let letter = mapping.column.trim().to_uppercase();
            let mut raw: Option<f64> = None;
            if !letter.is_empty() {
                if let Some(v) = cond.source_values.get(&letter) {
                    let (number, status) = parse_number(v);
                    if status == "ok" { raw = number; }
                    else if status == "blank" && mapping.blank == "zero" { raw = Some(0.0); }
                }
            }
            if raw.is_none() { raw = cond.raw.get(&mapping.device_id).copied().flatten(); }
            let Some(raw) = raw else { continue; };
            let value = raw * mapping.scale + mapping.offset;
            if value.is_finite() { targets.insert(mapping.device_id.clone(), value); }
        }
        cond.targets = targets;
    }
}

/// main_window._revalidate_device_mapping: after one table cell was edited, recompute this
/// device's raw value / target / errors / warnings across every condition. Errors and warnings
/// owned by the device (prefix "<device_id> ") are cleared first, then regenerated from the
/// current source_values[letter]; blank policy ("zero" / "hold") and limits are applied per row.
pub fn revalidate_device_mapping(conditions: &mut [Condition], devices: &[DeviceConfig], mapping: &MappingConfig) {
    let device_id = mapping.device_id.as_str();
    let Some(device) = devices.iter().find(|d| d.id == device_id) else { return };
    let letter = mapping.column.trim().to_uppercase();
    if letter.is_empty() { return; }
    let prefix = format!("{device_id} ");
    let mut previous: BTreeMap<String, f64> = BTreeMap::new();
    for cond in conditions.iter_mut() {
        cond.errors.retain(|e| !e.starts_with(&prefix));
        cond.warnings.retain(|w| !w.starts_with(&prefix));
        let raw_value = cond.source_values.get(&letter).cloned().unwrap_or(Value::Null);
        let (mut number, status) = parse_number(&raw_value);
        cond.raw.insert(device_id.to_string(), number);
        if status == "invalid" {
            let shown = match &raw_value { Value::String(s) => format!("'{s}'"), other => other.to_string() };
            cond.errors.push(format!("{device_id} 的 Excel 值不是有效数字：{shown}。"));
            cond.targets.remove(device_id);
            previous.remove(&cond.sheet);
            continue;
        }
        if status == "blank" {
            if mapping.blank == "zero" {
                number = Some(0.0);
                cond.warnings.push(format!("{device_id} 空值，按空值策略填 0。"));
            } else if mapping.blank == "hold" && previous.contains_key(&cond.sheet) {
                number = previous.get(&cond.sheet).copied();
                let shown = number.unwrap_or(0.0);
                cond.warnings.push(format!("{device_id} 空值，沿用上一工况 {shown:.4}。"));
            } else {
                let msg = if mapping.blank == "hold" { format!("{device_id} 空值且没有可沿用的上一工况。") } else { format!("{device_id} 的 Excel 单元格为空。") };
                cond.errors.push(msg);
                cond.targets.remove(device_id);
                previous.remove(&cond.sheet);
                continue;
            }
        }
        let base = number.unwrap_or(0.0);
        let target = base * mapping.scale + mapping.offset;
        if !target.is_finite() {
            cond.errors.push(format!("{device_id} 目标值不是有限数字。"));
            cond.targets.remove(device_id);
            previous.remove(&cond.sheet);
            continue;
        }
        let limit = if device.full_scale > 0.0 { device.full_scale.min(device.max_setpoint) } else { device.max_setpoint };
        if target < 0.0 {
            cond.errors.push(format!("{device_id} 目标 {} < 0。", number_text(target)));
        }
        if limit > 0.0 && target.abs() > limit + 1e-9 {
            cond.errors.push(format!("{device_id} 目标 {} 超出允许上限 {}。", number_text(target), number_text(limit)));
        }
        if cond.errors.iter().any(|e| e.starts_with(&prefix)) {
            cond.targets.remove(device_id);
            previous.remove(&cond.sheet);
        } else {
            cond.targets.insert(device_id.to_string(), target);
            previous.insert(cond.sheet.clone(), target);
        }
    }
}

