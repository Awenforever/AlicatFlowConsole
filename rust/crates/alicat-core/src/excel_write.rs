//! Table -> Excel write-back for the "link source workbook" feature
//! (port of the openpyxl half of main_window._sync_pending_to_source / _backup_source /
//! _source_is_locked; the UI side lives in alicat-app).
//!
//! openpyxl loads the workbook with data_only=False (keep_vba for .xlsm), assigns the new value to
//! each edited cell and saves. Here the same effect is reached surgically: only the <c> elements
//! of the edited cells are replaced in the sheet XML of the edited worksheets; every other zip
//! entry (other sheets, styles, shared strings, macros, drawings…) is copied byte-for-byte with
//! its original compression. Cell rules follow openpyxl's assignment:
//!   * parse_number(raw) == ok      -> numeric cell <v>number</v> (no t attribute)
//!   * blank                         -> cell keeps its style but has no value
//!   * anything else (or a formula-looking string is NOT special-cased: Python assigns the raw
//!     text, so does this)          -> inline string cell t="inlineStr"><is><t>…
//! A replaced cell keeps its s (style) attribute; a cell created from scratch has none.

use crate::excel::{column_index, parse_number};
use quick_xml::escape::{escape, unescape};
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use serde_json::Value as Json;
use std::collections::BTreeMap;
use std::io::{Cursor, Read, Write};
use std::path::{Path, PathBuf};

/// One pending table edit: sheet name, 1-based Excel row, column letter, raw text from the editor.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CellEdit {
    pub sheet: String,
    pub row: i64,
    pub letter: String,
    pub raw: String,
}

impl CellEdit {
    pub fn new(sheet: &str, row: i64, letter: &str, raw: &str) -> Self {
        Self { sheet: sheet.to_string(), row, letter: letter.trim().to_uppercase(), raw: raw.to_string() }
    }
}

/// Outcome of one write-back batch.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct WriteReport {
    /// "Sheet R12 H: old -> raw" lines in the order of the edits (main_window: applied).
    pub applied: Vec<String>,
    /// "Sheet H12" for every edited cell that held a formula before (main_window: formulas).
    pub formulas: Vec<String>,
    /// "Sheet R12 H" for edits whose sheet is not in the workbook (main_window: skipped).
    pub skipped: Vec<String>,
    /// Zip entry paths of the worksheets that were rewritten.
    pub sheets_written: Vec<String>,
}

fn local(name: &[u8]) -> &[u8] {
    match name.iter().rposition(|b| *b == b':') {
        Some(i) => &name[i + 1..],
        None => name,
    }
}

fn attrs(e: &BytesStart) -> Result<Vec<(String, String)>, String> {
    let mut out = Vec::new();
    for a in e.attributes() {
        let a = a.map_err(|err| format!("XML 属性解析失败：{err}"))?;
        let key = String::from_utf8_lossy(a.key.as_ref()).into_owned();
        let val = a.unescape_value().map_err(|err| format!("XML 属性值解码失败：{err}"))?.into_owned();
        out.push((key, val));
    }
    Ok(out)
}

fn attr_val(list: &[(String, String)], name: &str) -> Option<String> {
    list.iter().find(|(k, _)| k == name).map(|(_, v)| v.clone())
}

fn zip_text(zip: &mut zip::ZipArchive<Cursor<&[u8]>>, name: &str) -> Option<String> {
    let mut f = zip.by_name(name).ok()?;
    let mut s = String::new();
    f.read_to_string(&mut s).ok()?;
    Some(s)
}

/// Worksheet zip entry paths keyed by sheet name (xl/workbook.xml + its relationships).
pub fn sheet_entries(src: &[u8]) -> Result<BTreeMap<String, String>, String> {
    let mut zip = zip::ZipArchive::new(Cursor::new(src)).map_err(|e| format!("无法读取 Excel 压缩包：{e}"))?;
    let wb = zip_text(&mut zip, "xl/workbook.xml")
        .ok_or_else(|| "不是有效的 xlsx/xlsm 工作簿（缺少 xl/workbook.xml）".to_string())?;
    let rels_xml = zip_text(&mut zip, "xl/_rels/workbook.xml.rels").unwrap_or_default();
    let mut rels: BTreeMap<String, String> = BTreeMap::new();
    let mut rr = Reader::from_str(&rels_xml);
    loop {
        match rr.read_event() {
            Ok(Event::Empty(e)) | Ok(Event::Start(e)) if local(e.name().as_ref()) == b"Relationship" => {
                if let Ok(a) = attrs(&e) {
                    if let (Some(id), Some(target)) = (attr_val(&a, "Id"), attr_val(&a, "Target")) {
                        let target = target.trim_start_matches('/').to_string();
                        rels.insert(id, target);
                    }
                }
            }
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
    }
    let mut out: BTreeMap<String, String> = BTreeMap::new();
    let mut rd = Reader::from_str(&wb);
    loop {
        match rd.read_event() {
            Ok(Event::Empty(e)) | Ok(Event::Start(e)) if local(e.name().as_ref()) == b"sheet" => {
                if let Ok(a) = attrs(&e) {
                    if let Some(name) = attr_val(&a, "name") {
                        if let Some(rid) = attr_val(&a, "r:id").or_else(|| attr_val(&a, "id")) {
                            if let Some(target) = rels.get(&rid) {
                                let path = if target.starts_with("xl/") { target.clone() } else { format!("xl/{target}") };
                                if zip.by_name(&path).is_ok() {
                                    out.insert(name, path);
                                }
                            }
                        }
                    }
                }
            }
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
    }
    Ok(out)
}

fn shared_strings(zip: &mut zip::ZipArchive<Cursor<&[u8]>>) -> Vec<String> {
    let Some(xml) = zip_text(zip, "xl/sharedStrings.xml") else { return Vec::new() };
    let mut rd = Reader::from_str(&xml);
    let mut items = Vec::new();
    let mut cur = String::new();
    let mut in_si = false;
    let mut in_t = 0usize;
    loop {
        match rd.read_event() {
            Ok(Event::Start(e)) => match local(e.name().as_ref()) {
                b"si" => { in_si = true; cur.clear(); }
                b"t" => { in_t += 1; }
                _ => {}
            },
            Ok(Event::Text(t)) if in_si && in_t > 0 => {
                let text = match t.decode() {
                    Ok(c) => unescape(&c).map(|u| u.into_owned()).unwrap_or_else(|_| c.into_owned()),
                    Err(_) => String::from_utf8_lossy(&t.into_inner()).into_owned(),
                };
                cur.push_str(&text);
            }
            // quick-xml reports entity references (&lt; etc.) as their own events inside text
            Ok(Event::GeneralRef(e)) if in_si && in_t > 0 => {
                match e.resolve_char_ref() {
                    Ok(Some(c)) => cur.push(c),
                    _ => {
                        let name = e.decode().map(|c| c.into_owned()).unwrap_or_default();
                        let s = match name.as_str() { "lt" => "<", "gt" => ">", "amp" => "&", "quot" => "\"", "apos" => "'", _ => "" };
                        cur.push_str(s);
                    }
                }
            }
            Ok(Event::End(e)) => match local(e.name().as_ref()) {
                b"t" => { in_t = in_t.saturating_sub(1); }
                b"si" => { in_si = false; items.push(std::mem::take(&mut cur)); }
                _ => {}
            },
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
    }
    items
}

#[derive(Debug, Clone, PartialEq)]
enum CellValue {
    Number(f64),
    Blank,
    Text(String),
}

/// Python: number, status = _parse_number(raw); ok -> number, blank -> None, else raw text.
fn value_of_raw(raw: &str) -> CellValue {
    let (number, status) = parse_number(&Json::String(raw.to_string()));
    match status {
        "ok" => match number { Some(v) => CellValue::Number(v), None => CellValue::Blank },
        "blank" => CellValue::Blank,
        _ => CellValue::Text(raw.to_string()),
    }
}

fn build_cell(r: &str, style: Option<&str>, value: &CellValue) -> String {
    let mut s = format!("<c r=\"{r}\"");
    if let Some(st) = style {
        let st = escape(st);
        s.push_str(&format!(" s=\"{st}\""));
    }
    match value {
        CellValue::Number(v) => {
            s.push_str("><v>");
            s.push_str(&format!("{v}"));
            s.push_str("</v></c>");
        }
        CellValue::Blank => s.push_str("/>"),
        CellValue::Text(t) => {
            s.push_str(" t=\"inlineStr\"><is><t xml:space=\"preserve\">");
            s.push_str(&escape(t.as_str()));
            s.push_str("</t></is></c>");
        }
    }
    s
}

/// Text of a <v>/<t> element body (entities decoded).
fn plain_text(raw: &str) -> String {
    match unescape(raw) {
        Ok(c) => c.into_owned(),
        Err(_) => raw.to_string(),
    }
}

/// Formula text of a raw cell ("=B2*2"); None when the cell holds no formula.
fn formula_text(raw: &str) -> Option<String> {
    let i = raw.find("<f")?;
    let b = *raw.as_bytes().get(i + 2)?;
    if !(b == b' ' || b == b'>' || b == b'/' || b == b'\t' || b == b'\n' || b == b'\r') { return None; }
    let gt = raw[i..].find('>')? + i;
    if raw[i..=gt].ends_with("/>") { return Some("=…".to_string()); }
    let end = raw[gt + 1..].find("</f>").map(|j| gt + 1 + j)?;
    Some(format!("={}", plain_text(&raw[gt + 1..end])))
}

/// The old value as openpyxl's cell.value would show it (for the applied log line; an empty
/// cell shows as "None" like Python's str(None)).
fn describe_old(raw: &str, shared: &[String]) -> String {
    if let Some(f) = formula_text(raw) { return f; }
    let Some(inner_end) = (raw.rfind('>')) else { return "None".to_string() };
    let Some(open_end) = raw.find('>') else { return "None".to_string() };
    if open_end == inner_end { return "None".to_string(); }
    let open = &raw[..=open_end];
    let inner = &raw[open_end + 1..inner_end];
    let t = quick_xml_type(open);
    match t.as_deref() {
        Some("s") => {
            let v = inner.find("<v>").and_then(|i| inner[i + 3..].find("</v>").map(|j| &inner[i + 3..i + 3 + j]));
            match v.and_then(|v| plain_text(v).trim().parse::<usize>().ok()).and_then(|i| shared.get(i).cloned()) {
                Some(s) => s,
                None => "None".to_string(),
            }
        }
        Some("inlineStr") => {
            let mut out = String::new();
            let mut rest = inner;
            while let Some(i) = rest.find("<t") {
                let Some(gt) = rest[i..].find('>') else { break };
                let after = &rest[i + gt + 1..];
                if rest[i..i + gt + 1].ends_with("/>") { rest = after; continue; }
                let Some(j) = after.find("</t>") else { break };
                out.push_str(&plain_text(&after[..j]));
                rest = &after[j + 4..];
            }
            out
        }
        Some("b") => {
            let v = inner.find("<v>").and_then(|i| inner[i + 3..].find("</v>").map(|j| &inner[i + 3..i + 3 + j])).map(plain_text).unwrap_or_default();
            if v.trim() == "1" { "TRUE".to_string() } else { "FALSE".to_string() }
        }
        Some("e") | Some("str") | Some("n") | None => {
            match inner.find("<v>").and_then(|i| inner[i + 3..].find("</v>").map(|j| &inner[i + 3..i + 3 + j])) {
                Some(v) => plain_text(v),
                None => "None".to_string(),
            }
        }
        Some(_) => "None".to_string(),
    }
}

/// t attribute of an opening <c …> tag.
fn quick_xml_type(open: &str) -> Option<String> {
    let mut rd = Reader::from_str(open);
    if let Ok(Event::Start(e)) | Ok(Event::Empty(e)) = rd.read_event() {
        if let Ok(a) = attrs(&e) { return attr_val(&a, "t"); }
    }
    None
}

struct CellSpan {
    col: usize,
    start: usize,
    end: usize,
    style: Option<String>,
}

fn scan_cells(body: &str) -> Result<Vec<CellSpan>, String> {
    let mut rd = Reader::from_str(body);
    let mut cells: Vec<CellSpan> = Vec::new();
    let mut last_col = 0usize;
    loop {
        let before = rd.buffer_position() as usize;
        let ev = rd.read_event().map_err(|e| format!("单元格 XML 解析失败：{e}"))?;
        match ev {
            Event::Start(ref e) | Event::Empty(ref e) if local(e.name().as_ref()) == b"c" => {
                let is_empty = matches!(ev, Event::Empty(_));
                let a = attrs(e)?;
                let col = match attr_val(&a, "r") {
                    Some(r) => {
                        let letters: String = r.chars().take_while(|c| c.is_ascii_alphabetic()).collect();
                        column_index(&letters).unwrap_or(last_col + 1)
                    }
                    None => last_col + 1,
                };
                let end;
                if is_empty {
                    end = rd.buffer_position() as usize;
                } else {
                    loop {
                        let ev2 = rd.read_event().map_err(|e| format!("单元格 XML 解析失败：{e}"))?;
                        match ev2 {
                            Event::End(ref e2) if local(e2.name().as_ref()) == b"c" => { end = rd.buffer_position() as usize; break; }
                            Event::Eof => return Err("工作表 XML 中单元格未闭合".to_string()),
                            _ => {}
                        }
                    }
                }
                cells.push(CellSpan { col, start: before, end, style: attr_val(&a, "s") });
                last_col = col;
            }
            Event::Eof => break,
            _ => {}
        }
    }
    Ok(cells)
}

type RowEdits<'a> = [(usize, usize, &'a CellEdit)]; // (edit index, column index, edit)

fn rewrite_row(
    row_raw: &str, self_closing: bool, row: i64, edits: &RowEdits<'_>, shared: &[String], sheet: &str,
) -> Result<(String, Vec<(usize, String)>, Vec<(usize, String)>), String> {
    let mut applied = Vec::new();
    let mut formulas = Vec::new();
    let Some(gt) = row_raw.find('>') else { return Err("工作表 XML 中 row 标签不完整".to_string()) };
    let head = &row_raw[..gt];
    let (open, body, close): (String, &str, &str) = if self_closing {
        (format!("{}>", head.trim_end_matches('/')), "", "</row>")
    } else {
        let Some(lt) = row_raw.rfind('<') else { return Err("工作表 XML 中 row 未闭合".to_string()) };
        (row_raw[..=gt].to_string(), &row_raw[gt + 1..lt], &row_raw[lt..])
    };
    let cells = scan_cells(body)?;
    let mut out_body = String::with_capacity(body.len() + 128);
    let mut cursor = 0usize;
    let mut ei = 0usize;
    for cell in &cells {
        while ei < edits.len() && edits[ei].1 < cell.col {
            let (idx, _, edit) = edits[ei];
            let r = format!("{}{}", edit.letter, row);
            out_body.push_str(&build_cell(&r, None, &value_of_raw(&edit.raw)));
            applied.push((idx, format!("{sheet} R{row} {}: None -> {}", edit.letter, edit.raw)));
            ei += 1;
        }
        out_body.push_str(&body[cursor..cell.start]);
        let raw_cell = &body[cell.start..cell.end];
        if ei < edits.len() && edits[ei].1 == cell.col {
            let (idx, _, edit) = edits[ei];
            let old = describe_old(raw_cell, shared);
            let r = format!("{}{}", edit.letter, row);
            out_body.push_str(&build_cell(&r, cell.style.as_deref(), &value_of_raw(&edit.raw)));
            applied.push((idx, format!("{sheet} R{row} {}: {old} -> {}", edit.letter, edit.raw)));
            if formula_text(raw_cell).is_some() {
                formulas.push((idx, format!("{sheet} {}{row}", edit.letter)));
            }
            ei += 1;
        } else {
            out_body.push_str(raw_cell);
        }
        cursor = cell.end;
    }
    while ei < edits.len() {
        let (idx, _, edit) = edits[ei];
        let r = format!("{}{}", edit.letter, row);
        out_body.push_str(&build_cell(&r, None, &value_of_raw(&edit.raw)));
        applied.push((idx, format!("{sheet} R{row} {}: None -> {}", edit.letter, edit.raw)));
        ei += 1;
    }
    out_body.push_str(&body[cursor..]);
    Ok((format!("{open}{out_body}{close}"), applied, formulas))
}

/// Rewrite the rows touched by edits inside one worksheet XML; everything else is copied verbatim.
fn rewrite_sheet(
    xml: &str, edits: &[(usize, &CellEdit)], shared: &[String], sheet: &str,
) -> Result<(String, Vec<(usize, String)>, Vec<(usize, String)>), String> {
    let mut by_row: BTreeMap<i64, Vec<(usize, usize, &CellEdit)>> = BTreeMap::new();
    for (idx, e) in edits {
        let Some(col) = column_index(&e.letter) else { return Err(format!("无效的列字母：{}", e.letter)) };
        by_row.entry(e.row).or_default().push((*idx, col, *e));
    }
    for list in by_row.values_mut() { list.sort_by_key(|(_, col, _)| *col); }
    let mut applied = Vec::new();
    let mut formulas = Vec::new();
    let mut done: std::collections::BTreeSet<i64> = std::collections::BTreeSet::new();
    let mut out = String::with_capacity(xml.len() + 256);
    let mut rd = Reader::from_str(xml);
    let mut in_sheet_data = false;
    let mut row_counter = 0i64;
    loop {
        let before = rd.buffer_position() as usize;
        let ev = rd.read_event().map_err(|e| format!("工作表 XML 解析失败：{e}"))?;
        let after = rd.buffer_position() as usize;
        match ev {
            Event::Start(ref e) if local(e.name().as_ref()) == b"sheetData" => {
                in_sheet_data = true;
                out.push_str(&xml[before..after]);
            }
            Event::End(ref e) if local(e.name().as_ref()) == b"sheetData" => {
                for (row, list) in &by_row {
                    if !done.contains(row) {
                        let mut body = String::new();
                        for (idx, _, edit) in list {
                            let r = format!("{}{}", edit.letter, row);
                            body.push_str(&build_cell(&r, None, &value_of_raw(&edit.raw)));
                            applied.push((*idx, format!("{sheet} R{row} {}: None -> {}", edit.letter, edit.raw)));
                        }
                        out.push_str(&format!("<row r=\"{row}\">{body}</row>"));
                    }
                }
                in_sheet_data = false;
                out.push_str(&xml[before..after]);
            }
            Event::Start(ref e) | Event::Empty(ref e) if in_sheet_data && local(e.name().as_ref()) == b"row" => {
                let self_closing = matches!(ev, Event::Empty(_));
                let a = attrs(e)?;
                row_counter = match attr_val(&a, "r").and_then(|r| r.trim().parse::<i64>().ok()) {
                    Some(r) => r,
                    None => row_counter + 1,
                };
                let target = by_row.get(&row_counter);
                let whole_done = match target { Some(list) => list.iter().all(|(idx, _, _)| applied.iter().any(|(i, _)| i == idx)), None => false };
                if target.is_some() && !whole_done {
                    let mut row_raw = String::from(&xml[before..after]);
                    if !self_closing {
                        loop {
                            let b2 = rd.buffer_position() as usize;
                            let ev2 = rd.read_event().map_err(|e| format!("工作表 XML 解析失败：{e}"))?;
                            let a2 = rd.buffer_position() as usize;
                            row_raw.push_str(&xml[b2..a2]);
                            match ev2 {
                                Event::End(ref e2) if local(e2.name().as_ref()) == b"row" => break,
                                Event::Eof => return Err("工作表 XML 中 row 未闭合".to_string()),
                                _ => {}
                            }
                        }
                    }
                    let (new_row, ap, fm) = rewrite_row(&row_raw, self_closing, row_counter, target.unwrap(), shared, sheet)?;
                    out.push_str(&new_row);
                    applied.extend(ap);
                    formulas.extend(fm);
                    done.insert(row_counter);
                } else {
                    out.push_str(&xml[before..after]);
                }
            }
            Event::Eof => break,
            _ => out.push_str(&xml[before..after]),
        }
    }
    Ok((out, applied, formulas))
}

/// Rewrite edits inside workbook bytes; returns the new archive bytes and the report.
pub fn edit_workbook_bytes(src: &[u8], edits: &[CellEdit]) -> Result<(Vec<u8>, WriteReport), String> {
    let sheets = sheet_entries(src)?;
    let mut zip = zip::ZipArchive::new(Cursor::new(src)).map_err(|e| format!("无法读取 Excel 压缩包：{e}"))?;
    let shared = shared_strings(&mut zip);
    let mut report = WriteReport::default();
    let mut by_path: BTreeMap<String, Vec<(usize, &CellEdit)>> = BTreeMap::new();
    for (idx, e) in edits.iter().enumerate() {
        match sheets.get(&e.sheet) {
            Some(path) => by_path.entry(path.clone()).or_default().push((idx, e)),
            None => report.skipped.push(format!("{} R{} {}", e.sheet, e.row, e.letter)),
        }
    }
    let mut rewritten: BTreeMap<String, String> = BTreeMap::new();
    let mut applied_idx: Vec<(usize, String)> = Vec::new();
    let mut formula_idx: Vec<(usize, String)> = Vec::new();
    let mut names: BTreeMap<&str, &str> = BTreeMap::new();
    for (name, path) in &sheets { names.insert(path.as_str(), name.as_str()); }
    for (path, list) in &by_path {
        let xml = zip_text(&mut zip, path).ok_or_else(|| format!("无法读取工作表 {path}"))?;
        let sheet = names.get(path.as_str()).copied().unwrap_or(path.as_str());
        let (new_xml, ap, fm) = rewrite_sheet(&xml, list, &shared, sheet)?;
        rewritten.insert(path.clone(), new_xml);
        applied_idx.extend(ap);
        formula_idx.extend(fm);
        report.sheets_written.push(path.clone());
    }
    applied_idx.sort_by_key(|(i, _)| *i);
    formula_idx.sort_by_key(|(i, _)| *i);
    report.applied = applied_idx.into_iter().map(|(_, s)| s).collect();
    report.formulas = formula_idx.into_iter().map(|(_, s)| s).collect();
    // write the archive: untouched entries are raw-copied with their original compression
    let mut out = zip::ZipWriter::new(Cursor::new(Vec::<u8>::new()));
    let mut comp: BTreeMap<String, zip::CompressionMethod> = BTreeMap::new();
    for i in 0..zip.len() {
        let f = zip.by_index_raw(i).map_err(|e| format!("读取压缩包条目失败：{e}"))?;
        let name = f.name().map_err(|e| format!("读取压缩包条目名失败：{e}"))?.to_string();
        comp.insert(name, f.compression());
    }
    for i in 0..zip.len() {
        let file = zip.by_index_raw(i).map_err(|e| format!("读取压缩包条目失败：{e}"))?;
        let name = file.name().map_err(|e| format!("读取压缩包条目名失败：{e}"))?.to_string();
        if let Some(new_xml) = rewritten.get(&name) {
            let method = comp.get(&name).copied().unwrap_or(zip::CompressionMethod::Deflated);
            let options = zip::write::SimpleFileOptions::default().compression_method(method);
            out.start_file(name.clone(), options).map_err(|e| format!("写入压缩包失败：{e}"))?;
            out.write_all(new_xml.as_bytes()).map_err(|e| format!("写入压缩包失败：{e}"))?;
        } else {
            out.raw_copy_file(file).map_err(|e| format!("复制压缩包条目 {name} 失败：{e}"))?;
        }
    }
    let cursor = out.finish().map_err(|e| format!("写入压缩包失败：{e}"))?;
    Ok((cursor.into_inner(), report))
}

fn split_ref(r: &str) -> Option<(i64, String)> {
    let i = r.find(|c: char| c.is_ascii_digit())?;
    let (letters, digits) = r.split_at(i);
    if letters.is_empty() { return None; }
    digits.parse::<i64>().ok().map(|row| (row, letters.to_uppercase()))
}

/// "Sheet H12" for every edit whose target cell currently holds a formula — main_window's
/// isinstance(cell.value, str) and cell.value.startswith("=") check that opens the
/// “该列是公式” dialog (write original / write copy / cancel) before saving.
pub fn formula_cells(path: &Path, edits: &[CellEdit]) -> Result<Vec<String>, String> {
    let bytes = std::fs::read(path).map_err(|e| format!("读取源文件失败：{e}"))?;
    let sheets = sheet_entries(&bytes)?;
    let mut zip = zip::ZipArchive::new(Cursor::new(bytes.as_slice())).map_err(|e| format!("无法读取 Excel 压缩包：{e}"))?;
    let mut per_sheet: BTreeMap<String, Vec<(String, i64, String)>> = BTreeMap::new();
    for e in edits {
        if sheets.contains_key(&e.sheet) {
            per_sheet.entry(e.sheet.clone()).or_default().push((e.letter.clone(), e.row, format!("{} {}{}", e.sheet, e.letter, e.row)));
        }
    }
    let mut found: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
    for (sheet, list) in &per_sheet {
        let entry = &sheets[sheet];
        let Some(xml) = zip_text(&mut zip, entry) else { continue };
        let mut rd = Reader::from_str(&xml);
        loop {
            let before = rd.buffer_position() as usize;
            let ev = rd.read_event().map_err(|e| format!("工作表 XML 解析失败：{e}"))?;
            match ev {
                Event::Start(ref e) if local(e.name().as_ref()) == b"c" => {
                    let a = attrs(e)?;
                    let r = attr_val(&a, "r");
                    let mut end = None;
                    loop {
                        let ev2 = rd.read_event().map_err(|e| format!("工作表 XML 解析失败：{e}"))?;
                        if let Event::End(ref e2) = ev2 {
                            if local(e2.name().as_ref()) == b"c" { end = Some(rd.buffer_position() as usize); break; }
                        }
                        if matches!(ev2, Event::Eof) { break; }
                    }
                    if let (Some(r), Some(end)) = (r, end) {
                        if formula_text(&xml[before..end]).is_some() {
                            if let Some((row, letters)) = split_ref(&r) {
                                for (letter, erow, disp) in list {
                                    if *erow == row && letter.eq_ignore_ascii_case(&letters) { found.insert(disp.clone()); }
                                }
                            }
                        }
                    }
                }
                Event::Eof => break,
                _ => {}
            }
        }
    }
    Ok(edits.iter().filter_map(|e| { let d = format!("{} {}{}", e.sheet, e.letter, e.row); if found.contains(&d) { Some(d) } else { None } }).collect())
}

fn backup_stamp() -> String {
    chrono::Local::now().format("%Y%m%d-%H%M%S").to_string()
}

/// main_window._source_is_locked: Excel keeps the workbook open with a ~$ lock file; a file that
/// cannot be opened for writing is treated as locked as well.
pub fn source_is_locked(path: &Path) -> bool {
    if let Some(name) = path.file_name() {
        let mut lock = std::ffi::OsString::from("~$");
        lock.push(name);
        if let Some(parent) = path.parent() { if parent.join(lock).exists() { return true; } }
    }
    match std::fs::OpenOptions::new().read(true).write(true).open(path) {
        Ok(_) => false,
        Err(e) if e.kind() == std::io::ErrorKind::PermissionDenied => true,
        Err(_) => false,
    }
}

/// main_window._backup_source: copy the workbook before writing it; keep the last ten copies
/// (<stem>.<YYYYMMDD-HHMMSS><suffix> in backup_dir, oldest by mtime pruned).
pub fn backup_source(path: &Path, backup_dir: &Path, stamp: &str) -> Result<PathBuf, String> {
    std::fs::create_dir_all(backup_dir).map_err(|e| format!("创建备份目录失败：{e}"))?;
    let stem = path.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
    let suffix = path.extension().map(|s| format!(".{}", s.to_string_lossy())).unwrap_or_default();
    let dest = backup_dir.join(format!("{stem}.{stamp}{suffix}"));
    std::fs::copy(path, &dest).map_err(|e| format!("复制失败：{e}"))?;
    let prefix = format!("{stem}.");
    let mut copies: Vec<(std::time::SystemTime, PathBuf)> = Vec::new();
    if let Ok(rd) = std::fs::read_dir(backup_dir) {
        for entry in rd.flatten() {
            let p = entry.path();
            let fname = entry.file_name().to_string_lossy().into_owned();
            if fname.starts_with(&prefix) && fname.ends_with(&suffix) {
                let Ok(meta) = entry.metadata() else { continue };
                if meta.is_file() {
                    copies.push((meta.modified().unwrap_or(std::time::UNIX_EPOCH), p));
                }
            }
        }
    }
    copies.sort_by(|a, b| a.0.cmp(&b.0));
    if copies.len() > 10 {
        for (_, stale) in &copies[..copies.len() - 10] {
            if stale != &dest { let _ = std::fs::remove_file(stale); }
        }
    }
    Ok(dest)
}

fn tmp_name(dst: &Path) -> PathBuf {
    let name = dst.file_name().map(|s| s.to_string_lossy().into_owned()).unwrap_or_else(|| "workbook".to_string());
    dst.with_file_name(format!(".{name}.alicat-tmp-{}", std::process::id()))
}

/// Write the edits into the workbook at src, saving to dst (the source itself for "写入原文件", or
/// "<stem>.alicat<suffix>" for "写入副本"). The file is written to a sibling temp file and renamed
/// into place so a failed save never truncates the workbook.
pub fn write_cell_values(src: &Path, dst: &Path, edits: &[CellEdit]) -> Result<WriteReport, String> {
    let bytes = std::fs::read(src).map_err(|e| format!("读取源文件失败：{e}"))?;
    let (out, report) = edit_workbook_bytes(&bytes, edits)?;
    let tmp = tmp_name(dst);
    std::fs::write(&tmp, &out).map_err(|e| format!("写入失败：{e}"))?;
    if let Err(e) = std::fs::rename(&tmp, dst) {
        let _ = std::fs::remove_file(&tmp);
        return Err(format!("保存失败：{e}"));
    }
    Ok(report)
}

/// Convenience: write edits back into the source workbook after making a timestamped backup in
/// backup_dir (the caller logs the backup name; a backup failure is only a warning, same as Python).
pub fn write_source_with_backup(src: &Path, backup_dir: &Path, edits: &[CellEdit]) -> Result<(WriteReport, Option<PathBuf>), String> {
    let backup = match backup_source(src, backup_dir, &backup_stamp()) {
        Ok(p) => Some(p),
        Err(_) => None,
    };
    let report = write_cell_values(src, src, edits)?;
    Ok((report, backup))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sheet1_xml() -> String {
        [
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>",
            "<worksheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"><sheetData>",
            "<row r=\"1\"><c r=\"A1\" t=\"s\"><v>0</v></c><c r=\"B1\" t=\"s\"><v>1</v></c><c r=\"C1\" t=\"s\"><v>2</v></c></row>",
            "<row r=\"2\"><c r=\"A2\" t=\"s\"><v>3</v></c><c r=\"B2\"><v>3.5</v></c><c r=\"C2\" s=\"4\"><f>B2*2</f><v>7</v></c></row>",
            "<row r=\"4\"><c r=\"A4\" t=\"inlineStr\"><is><t>hello &amp; bye</t></is></c><c r=\"B4\" s=\"2\"/></row>",
            "</sheetData></worksheet>",
        ].join("")
    }

    fn sheet2_xml() -> &'static str {
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?><worksheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"><sheetData><row r=\"1\"><c r=\"A1\"><v>99</v></c></row></sheetData></worksheet>"
    }

    fn sample_xlsx() -> Vec<u8> {
        let mut z = zip::ZipWriter::new(Cursor::new(Vec::<u8>::new()));
        let opt = || zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
        let mut add = |name: &str, data: &[u8]| { z.start_file(name, opt()).unwrap(); z.write_all(data).unwrap(); };
        add("[Content_Types].xml", b"<?xml version=\"1.0\"?><Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\"><Default Extension=\"xml\" ContentType=\"application/xml\"/><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Override PartName=\"/xl/workbook.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml\"/><Override PartName=\"/xl/worksheets/sheet1.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml\"/><Override PartName=\"/xl/worksheets/sheet2.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml\"/><Override PartName=\"/xl/sharedStrings.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml\"/><Override PartName=\"/xl/styles.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml\"/></Types>");
        add("_rels/.rels", b"<?xml version=\"1.0\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"xl/workbook.xml\"/></Relationships>");
        add("xl/workbook.xml", b"<?xml version=\"1.0\"?><workbook xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\" xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\"><sheets><sheet name=\"Sheet1\" sheetId=\"1\" r:id=\"rId1\"/><sheet name=\"Data &amp; More\" sheetId=\"2\" r:id=\"rId2\"/></sheets></workbook>");
        add("xl/_rels/workbook.xml.rels", b"<?xml version=\"1.0\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"worksheets/sheet1.xml\"/><Relationship Id=\"rId2\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"/xl/worksheets/sheet2.xml\"/><Relationship Id=\"rId3\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings\" Target=\"sharedStrings.xml\"/><Relationship Id=\"rId4\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles\" Target=\"styles.xml\"/></Relationships>");
        add("xl/sharedStrings.xml", b"<?xml version=\"1.0\"?><sst xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\" count=\"4\" uniqueCount=\"4\"><si><t>Pressure</t></si><si><t>Setpoint</t></si><si><t>Notes</t></si><si><t>Row &lt;x&gt;</t></si></sst>");
        add("xl/worksheets/sheet1.xml", sheet1_xml().as_bytes());
        add("xl/worksheets/sheet2.xml", sheet2_xml().as_bytes());
        add("xl/styles.xml", b"<?xml version=\"1.0\"?><styleSheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"></styleSheet>");
        add("xl/vbaProject.bin", b"FAKE-MACRO-PROJECT-BYTES\x00\x01\x02");
        z.finish().unwrap().into_inner()
    }

    fn entry(bytes: &[u8], name: &str) -> Vec<u8> {
        let mut z = zip::ZipArchive::new(Cursor::new(bytes)).unwrap();
        let mut f = z.by_name(name).unwrap();
        let mut out = Vec::new();
        f.read_to_end(&mut out).unwrap();
        out
    }

    fn temp_dir(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("alicat-excel-write-{tag}-{}-{}", std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn sheet_entries_resolve_names_and_targets() {
        let src = sample_xlsx();
        let m = sheet_entries(&src).unwrap();
        assert_eq!(m.get("Sheet1").map(String::as_str), Some("xl/worksheets/sheet1.xml"));
        assert_eq!(m.get("Data & More").map(String::as_str), Some("xl/worksheets/sheet2.xml"));
    }

    #[test]
    fn numeric_edit_roundtrips_through_calamine_and_keeps_other_entries_byte_identical() {
        let src = sample_xlsx();
        let edits = vec![CellEdit::new("Sheet1", 2, "b", "10.5")];
        let (out, report) = edit_workbook_bytes(&src, &edits).unwrap();
        assert_eq!(report.applied, vec!["Sheet1 R2 B: 3.5 -> 10.5".to_string()]);
        assert!(report.formulas.is_empty());
        assert!(report.skipped.is_empty());
        assert_eq!(report.sheets_written, vec!["xl/worksheets/sheet1.xml".to_string()]);
        // untouched entries are byte identical (macros, shared strings, styles, the other sheet)
        for name in ["xl/vbaProject.bin", "xl/sharedStrings.xml", "xl/styles.xml", "xl/worksheets/sheet2.xml", "xl/workbook.xml"] {
            assert_eq!(entry(&out, name), entry(&src, name), "{name} must be preserved");
        }
        let xml = String::from_utf8(entry(&out, "xl/worksheets/sheet1.xml")).unwrap();
        assert!(xml.contains("<c r=\"B2\"><v>10.5</v></c>"), "numeric cell: {xml}");
        assert!(xml.contains("<c r=\"C2\" s=\"4\"><f>B2*2</f><v>7</v></c>"), "other cells untouched: {xml}");
        // calamine reads the edited value back
        let dir = temp_dir("num");
        let p = dir.join("book.xlsx");
        std::fs::write(&p, &out).unwrap();
        let wb = crate::excel::open_workbook(&p).unwrap();
        let s1 = wb.sheet("Sheet1").unwrap();
        assert_eq!(s1.raw(2, 2), serde_json::json!(10.5));
        assert_eq!(s1.raw(1, 1), serde_json::json!("Pressure"));
        assert_eq!(s1.raw(4, 1), serde_json::json!("hello & bye"));
        assert_eq!(wb.sheet("Data & More").unwrap().raw(1, 1), serde_json::json!(99.0));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn formula_cells_are_reported_and_replaced_by_values() {
        let src = sample_xlsx();
        let edits = vec![CellEdit::new("Sheet1", 2, "C", "8")];
        let (out, report) = edit_workbook_bytes(&src, &edits).unwrap();
        assert_eq!(report.formulas, vec!["Sheet1 C2".to_string()]);
        assert_eq!(report.applied, vec!["Sheet1 R2 C: =B2*2 -> 8".to_string()]);
        let xml = String::from_utf8(entry(&out, "xl/worksheets/sheet1.xml")).unwrap();
        assert!(xml.contains("<c r=\"C2\" s=\"4\"><v>8</v></c>"), "formula replaced, style kept: {xml}");
        assert!(!xml.contains("<f>"));
    }

    #[test]
    fn new_cell_and_new_row_are_inserted_in_order_and_text_is_escaped() {
        let src = sample_xlsx();
        let edits = vec![
            CellEdit::new("Sheet1", 2, "D", "粗 <a&b>"),   // new cell in an existing row (after C)
            CellEdit::new("Sheet1", 2, "A", "7"),            // replaces a shared-string cell, keeps position
            CellEdit::new("Sheet1", 6, "B", "7.25"),         // new row
            CellEdit::new("Sheet1", 4, "C", "   "),          // blank -> value-less cell
        ];
        let (out, report) = edit_workbook_bytes(&src, &edits).unwrap();
        assert_eq!(report.applied.len(), 4);
        assert_eq!(report.applied[0], "Sheet1 R2 D: None -> 粗 <a&b>");
        assert_eq!(report.applied[2], "Sheet1 R6 B: None -> 7.25");
        assert_eq!(report.applied[3], "Sheet1 R4 C: None ->    ");
        assert_eq!(report.applied[1], "Sheet1 R2 A: Row <x> -> 7");
        assert_eq!(report.formulas.len(), 0);
        let xml = String::from_utf8(entry(&out, "xl/worksheets/sheet1.xml")).unwrap();
        assert!(xml.contains("<c r=\"A2\"><v>7</v></c>"), "{xml}");
        assert!(xml.contains("<c r=\"D2\" t=\"inlineStr\"><is><t xml:space=\"preserve\">粗 &lt;a&amp;b&gt;</t></is></c>"), "{xml}");
        assert!(xml.contains("<c r=\"C4\"/>"), "blank cell keeps no value: {xml}");
        assert!(xml.contains("<row r=\"6\"><c r=\"B6\"><v>7.25</v></c></row>"), "{xml}");
        // the new row sits before </sheetData>, existing rows keep their order
        assert!(xml.find("r=\"6\"").unwrap() < xml.find("</sheetData>").unwrap());
        let dir = temp_dir("new");
        let p = dir.join("book.xlsx");
        std::fs::write(&p, &out).unwrap();
        let wb = crate::excel::open_workbook(&p).unwrap();
        let s1 = wb.sheet("Sheet1").unwrap();
        assert_eq!(s1.raw(2, 1), serde_json::json!(7.0));
        assert_eq!(s1.raw(2, 4), serde_json::json!("粗 <a&b>"));
        assert_eq!(s1.raw(6, 2), serde_json::json!(7.25));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn invalid_numbers_become_text_and_thousands_separators_are_numbers() {
        assert_eq!(value_of_raw("   "), CellValue::Blank);
        assert_eq!(value_of_raw(""), CellValue::Blank);
        assert_eq!(value_of_raw("1,234.5"), CellValue::Number(1234.5));
        assert_eq!(value_of_raw("-1.5e2"), CellValue::Number(-150.0));
        assert_eq!(value_of_raw("abc"), CellValue::Text("abc".to_string()));
        assert_eq!(value_of_raw("1,23"), CellValue::Text("1,23".to_string()));
        let src = sample_xlsx();
        let edits = vec![CellEdit::new("Sheet1", 2, "B", "abc"), CellEdit::new("Sheet1", 2, "C", "1,234.5")];
        let (out, report) = edit_workbook_bytes(&src, &edits).unwrap();
        assert_eq!(report.formulas, vec!["Sheet1 C2".to_string()]);
        let xml = String::from_utf8(entry(&out, "xl/worksheets/sheet1.xml")).unwrap();
        assert!(xml.contains("<c r=\"B2\" t=\"inlineStr\"><is><t xml:space=\"preserve\">abc</t></is></c>"), "{xml}");
        assert!(xml.contains("<c r=\"C2\" s=\"4\"><v>1234.5</v></c>"), "{xml}");
    }

    #[test]
    fn unknown_sheet_is_skipped_and_second_sheet_uses_its_own_xml() {
        let src = sample_xlsx();
        let edits = vec![
            CellEdit::new("Sheet1", 2, "B", "4"),
            CellEdit::new("No Such Sheet", 2, "B", "4"),
            CellEdit::new("Data & More", 1, "A", "100"),
        ];
        let (out, report) = edit_workbook_bytes(&src, &edits).unwrap();
        assert_eq!(report.skipped, vec!["No Such Sheet R2 B".to_string()]);
        assert_eq!(report.applied, vec!["Sheet1 R2 B: 3.5 -> 4".to_string(), "Data & More R1 A: 99 -> 100".to_string()]);
        assert_eq!(report.sheets_written.len(), 2);
        let s2 = String::from_utf8(entry(&out, "xl/worksheets/sheet2.xml")).unwrap();
        assert!(s2.contains("<c r=\"A1\"><v>100</v></c>"), "{s2}");
        // no edits at all -> archive content unchanged
        let (out0, report0) = edit_workbook_bytes(&src, &[]).unwrap();
        assert!(report0.applied.is_empty() && report0.sheets_written.is_empty());
        assert_eq!(entry(&out0, "xl/worksheets/sheet1.xml"), entry(&src, "xl/worksheets/sheet1.xml"));
    }

    #[test]
    fn formula_cells_reports_only_the_edited_formula_cells() {
        let dir = temp_dir("formula");
        let p = dir.join("book.xlsx");
        std::fs::write(&p, sample_xlsx()).unwrap();
        let edits = vec![
            CellEdit::new("Sheet1", 2, "B", "1"), // plain number
            CellEdit::new("Sheet1", 2, "C", "2"), // =B2*2
            CellEdit::new("Sheet1", 9, "C", "2"), // row does not exist -> not a formula
            CellEdit::new("Nope", 2, "C", "2"),   // unknown sheet
        ];
        let f = formula_cells(&p, &edits).unwrap();
        assert_eq!(f, vec!["Sheet1 C2".to_string()]);
        assert_eq!(formula_cells(&p, &[]).unwrap(), Vec::<String>::new());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn formula_cells_reads_the_real_demo_workbook_without_error() {
        let src_path = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../data/实验工况表.xlsx");
        if !src_path.exists() { return; }
        let edits = vec![CellEdit::new("101.325kPa", 4, "H", "1"), CellEdit::new("101.325kPa", 4, "F", "1")];
        let f = formula_cells(&src_path, &edits).unwrap();
        for item in &f { assert!(item.starts_with("101.325kPa "), "{item}"); }
    }

    #[test]
    fn write_cell_values_saves_to_another_file_and_leaves_the_source_alone() {
        let dir = temp_dir("copy");
        let src = dir.join("book.xlsx");
        std::fs::write(&src, sample_xlsx()).unwrap();
        let before = std::fs::read(&src).unwrap();
        let copy = dir.join("book.alicat.xlsx");
        let report = write_cell_values(&src, &copy, &[CellEdit::new("Sheet1", 2, "B", "42")]).unwrap();
        assert_eq!(report.applied.len(), 1);
        assert_eq!(std::fs::read(&src).unwrap(), before, "source untouched when writing a copy");
        let wb = crate::excel::open_workbook(&copy).unwrap();
        assert_eq!(wb.sheet("Sheet1").unwrap().raw(2, 2), serde_json::json!(42.0));
        // and in place
        let report2 = write_cell_values(&src, &src, &[CellEdit::new("Sheet1", 2, "B", "-3.25")]).unwrap();
        assert_eq!(report2.applied, vec!["Sheet1 R2 B: 3.5 -> -3.25".to_string()]);
        let wb2 = crate::excel::open_workbook(&src).unwrap();
        assert_eq!(wb2.sheet("Sheet1").unwrap().raw(2, 2), serde_json::json!(-3.25));
        let leftovers: Vec<_> = std::fs::read_dir(&dir).unwrap().flatten().filter(|e| e.file_name().to_string_lossy().contains("alicat-tmp")).collect();
        assert!(leftovers.is_empty(), "temp file must be renamed away");
        let _ = std::fs::remove_dir_all(&dir);
    }


    fn entry_names(bytes: &[u8]) -> Vec<String> {
        let mut z = zip::ZipArchive::new(Cursor::new(bytes)).unwrap();
        let mut v: Vec<String> = (0..z.len()).map(|i| z.by_index_raw(i).unwrap().name().unwrap().into_owned()).collect();
        v.sort();
        v
    }

    #[test]
    fn real_demo_workbook_edit_roundtrips_and_every_other_entry_survives() {
        // Integration with the repository's demo workbook: edit the first condition's CH4 target cell,
        // reload through the normal loader and compare. Skipped when the workbook is not checked out.
        let src_path = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../data/实验工况表.xlsx");
        if !src_path.exists() { return; }
        let dir = temp_dir("real");
        let copy = dir.join("实验工况表.xlsx");
        std::fs::copy(&src_path, &copy).unwrap();
        let mut cfg = crate::config::default_config();
        for (mapping, column) in cfg.excel.mappings.iter_mut().zip(["H", "I", "J", "K"]) {
            mapping.column = column.to_string();
        }
        let before = crate::excel::load_workbook_data(&cfg.excel, Some(copy.to_str().unwrap()), &cfg.devices).unwrap();
        let first = &before.conditions[0];
        let sheet = first.sheet.clone();
        let row = first.source_row;
        let old_target = first.targets.get("ch4_main").copied().unwrap();
        let edits = vec![CellEdit::new(&sheet, row, "H", "123.25")];
        let (report, backup) = write_source_with_backup(&copy, &dir.join("excel-backups"), &edits).unwrap();
        assert_eq!(report.applied.len(), 1, "report: {report:?}");
        assert!(report.applied[0].ends_with("-> 123.25"), "{:?}", report.applied);
        let backup = backup.expect("backup written");
        assert!(backup.exists());
        assert_eq!(std::fs::read(&backup).unwrap(), std::fs::read(&src_path).unwrap(), "backup is the untouched source");
        let after = crate::excel::load_workbook_data(&cfg.excel, Some(copy.to_str().unwrap()), &cfg.devices).unwrap();
        assert_eq!(after.conditions.len(), before.conditions.len());
        let new_target = after.conditions[0].targets.get("ch4_main").copied().unwrap();
        assert_ne!(new_target, old_target);
        assert!((new_target - 123.25).abs() < 1e-9, "new ch4 target = {new_target}");
        for (a, b) in before.conditions.iter().zip(after.conditions.iter()).skip(1) {
            assert_eq!(a.targets, b.targets, "condition {} must be unchanged", a.index);
            assert_eq!(a.errors, b.errors);
        }
        assert_eq!(after.conditions[0].errors, before.conditions[0].errors);
        assert_eq!(after.display_columns, before.display_columns);
        // every zip entry except the rewritten worksheet is byte-identical
        let src_bytes = std::fs::read(&src_path).unwrap();
        let out_bytes = std::fs::read(&copy).unwrap();
        assert_eq!(entry_names(&src_bytes), entry_names(&out_bytes));
        assert_eq!(report.sheets_written.len(), 1);
        for name in entry_names(&src_bytes) {
            if !report.sheets_written.contains(&name) {
                assert_eq!(entry(&src_bytes, &name), entry(&out_bytes, &name), "{name} must be preserved byte-for-byte");
            }
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn lock_detection_sees_the_tilde_file_and_backups_are_pruned_to_ten() {
        let dir = temp_dir("lock");
        let src = dir.join("book.xlsx");
        std::fs::write(&src, sample_xlsx()).unwrap();
        assert!(!source_is_locked(&src));
        let lock = dir.join("~$book.xlsx");
        std::fs::write(&lock, b"x").unwrap();
        assert!(source_is_locked(&src));
        std::fs::remove_file(&lock).unwrap();
        assert!(!source_is_locked(&src));
        let backups = dir.join("excel-backups");
        // twelve older backups with increasing mtimes; the backup call adds one more -> oldest three go
        let base = std::time::SystemTime::now() - std::time::Duration::from_secs(3600);
        for i in 0..12 {
            let p = backups.join(format!("book.20260101-0000{i:02}.xlsx"));
            std::fs::create_dir_all(&backups).unwrap();
            std::fs::write(&p, b"old").unwrap();
            let f = std::fs::OpenOptions::new().write(true).open(&p).unwrap();
            f.set_modified(base + std::time::Duration::from_secs(i * 10)).unwrap();
        }
        let dest = backup_source(&src, &backups, "20261221-093000").unwrap();
        assert!(dest.exists());
        assert_eq!(dest.file_name().unwrap().to_string_lossy(), "book.20261221-093000.xlsx");
        assert_eq!(std::fs::read(&dest).unwrap(), std::fs::read(&src).unwrap());
        // every file in the dir: the new backup (mtime now, newest) + the 12 old ones, pruned to 10
        let mut left: Vec<String> = std::fs::read_dir(&backups).unwrap().flatten().map(|e| e.file_name().to_string_lossy().into_owned()).collect();
        left.sort();
        assert_eq!(left.len(), 10, "kept: {left:?}");
        assert!(!left.contains(&"book.20260101-000000.xlsx".to_string()));
        assert!(!left.contains(&"book.20260101-000001.xlsx".to_string()));
        assert!(!left.contains(&"book.20260101-000002.xlsx".to_string()));
        assert!(left.contains(&"book.20260101-000003.xlsx".to_string()));
        assert!(left.contains(&"book.20261221-093000.xlsx".to_string()));
        let _ = std::fs::remove_dir_all(&dir);
    }
}
