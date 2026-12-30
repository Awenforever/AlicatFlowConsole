//! Modal dialogs: Help, About, Global settings, Device settings (egui painter replicas).

use crate::ui::state::UiState;
use crate::ui::main_view::{EditCtxState, SpinSpec, edit_ctx_before_text, edit_ctx_after_text_input, edit_ctx_paint, clipboard_mirror_scan};
use crate::ui::theme::{self, *};
use crate::ui::widgets::{self, Icon};
use alicat_core::model::{AppConfig, DeviceConfig, PortConfig};
use alicat_core::portinfo;
use egui::{Align2, Color32, CornerRadius, CursorIcon, Rect, Sense, Stroke, TextureHandle, Ui, pos2, vec2};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Dialog { None, Help, About, Settings, Device(usize), Diagnostics, Scan, Import, ExitConfirm }

impl Dialog {
    pub fn size(&self) -> (f32, f32) {
        match self {
            Dialog::Help => (752.0, 640.0),
            Dialog::About => (560.0, 388.0),
            Dialog::Settings => (984.0, 807.0),
            Dialog::Device(_) => (752.0, 623.0),
            // DiagnosticsDialog.resize(1180, 720)
            Dialog::Diagnostics => (1180.0, 720.0),
            Dialog::Scan => (1120.0, 620.0),
            Dialog::Import => (1120.0, 700.0),
            // main_window closeEvent → ExitConfirmDialog: minimum width 430; content-sized height (title + wrapped note + buttons)
            Dialog::ExitConfirm => (460.0, 204.0),
            Dialog::None => (0.0, 0.0),
        }
    }
}

#[derive(PartialEq, Debug, Clone)]
pub enum DialogResult {
    Close, OpenDevice(usize), Notify(String),
    SaveDevice(usize, DeviceDraft),
    SaveSerial(Vec<PortConfig>),
    /// Settings 安全 page (compact_settings.SettingsDialog._collect → cfg.safety / cfg.crash_policy).
    SaveSafety(SafetyDraft),
    /// Settings 显示 page (compact_settings.SettingsDialog._collect → cfg.ui_* display fields).
    SaveDisplay(DisplayDraft),
    /// Settings Excel page (compact_settings.SettingsDialog._collect → cfg.excel.mappings).
    SaveExcel(ExcelDraft),
    /// Settings 运行 page 保存/应用: compact_settings.SettingsDialog._save/_collect are not tied to the open tab —
    /// every page is collected into a config copy, validated and saved. No payload: main_view applies every draft
    /// kept in dialog_state (a page never opened has no draft and already holds its cfg values).
    SaveSettings,
    ResetBuffers,
    ExitCancel,
    ExitConfirm,
    ExitZero,
    DiagnosticCopyReport,
    DiagnosticExportReport,
    DiagnosticOpenLogDir,
    DiagnosticAutoRepair,
    DiagnosticLinkCheck,
    DiagnosticTare(String),
    DiagnosticFix(String, serde_json::Value),
    /// 「需要重启」 message box after a save that changed the UI scale: user chose 重启 (relaunch after exit) …
    RestartNow,
    /// … or 稍后 (keep running at the current zoom; the new scale applies on the next manual start).
    RestartLater,
    /// compact_settings.SettingsDialog._save 675/679: OK of the QMessageBox.critical that a refused settings save
    /// opens (also Esc / Enter / Space); the settings dialog stays open and its footer keeps the error text.
    DismissErrorPrompt,
}

/// Editable working copy of one device shown in the device-settings dialog.
#[derive(Clone, Debug, PartialEq)]
pub struct DeviceDraft {
    pub label: String, pub unit_id: String, pub port_id: String, pub role: String,
    pub gas: String, pub unit: String,
    pub full_scale: String, pub max_setpoint: String, pub pipe_diameter: String, pub gas_check: bool,
    pub source_scale: String, pub source_offset: String, pub blank: String,
    /// 来源列 (source_combo, compact_device_dialog._fill_sources 490–511): the chosen workbook column key (""
    /// = 未关联（不喂数据）; with no available workbook columns the combo shows 未加载 Excel but still carries the
    /// current mapping column). `header` is the mapping's 表头文字 used for the combo's fallback entry when the
    /// remembered column is not among the available columns.
    pub column: String, pub header: String,
}
/// QDoubleSpinBox.setGroupSeparatorShown(True) (compact_device_dialog._field 266–267, switched on for 满量程 full_scale
/// and 最大设定 max_setpoint in the _MEASURE spec 89–90): the shown number groups its integer digits in threes with
/// ',' — "1,234.500", "1,000,000,000.000". Only plain decimal texts (optional sign, digits, optional .digits) are
/// grouped; partial or invalid input ("12.", "abc", "") and already-grouped text are returned unchanged. The ','
/// group separator is the one Qt's default locale uses on these hosts (the probe values in the reference notes are
/// 「1,234.500」 / 「1,000.000」).
pub fn group_decimal_text(text: &str) -> String {
    let (sign, rest) = match text.strip_prefix('-') { Some(r) => ("-", r), None => ("", text) };
    let (int_part, frac) = match rest.split_once('.') { Some((i, f)) => (i, Some(f)), None => (rest, None) };
    if int_part.is_empty() || !int_part.bytes().all(|b| b.is_ascii_digit()) { return text.to_string(); }
    if let Some(f) = frac { if !f.bytes().all(|b| b.is_ascii_digit()) { return text.to_string(); } }
    let n = int_part.len();
    let mut grouped = String::new();
    for (i, ch) in int_part.chars().enumerate() {
        if i > 0 && (n - i) % 3 == 0 { grouped.push(','); }
        grouped.push(ch);
    }
    match frac { Some(f) => format!("{sign}{grouped}.{f}"), None => format!("{sign}{grouped}") }
}
/// Inverse of the display grouping: drop every ',' so the text of a grouped field parses as a number (apply_to's
/// number fields and the SpinSpec value used by Step up / Step down). Harmless for ungrouped text.
pub fn strip_group_separators(text: &str) -> String { text.chars().filter(|c| *c != ',').collect() }

impl DeviceDraft {
    pub fn from_device(d: &DeviceConfig) -> Self {
        Self {
            label: d.label.clone(), unit_id: d.unit_id.clone(), port_id: d.port_id.clone(), role: d.role.clone(),
            gas: d.gas.clone(), unit: d.unit.clone(),
            // 满量程 / 最大设定: QDoubleSpinBox with group separators shown (part 190) — "1,234.500" / "1,000.000"
            full_scale: group_decimal_text(&format!("{:.3}", d.full_scale)), max_setpoint: group_decimal_text(&format!("{:.3}", d.max_setpoint)),
            pipe_diameter: format!("{:.2}", d.pipe_diameter_mm), gas_check: d.gas_check,
            source_scale: "1.000000".into(), source_offset: "0.000000".into(), blank: "error".into(),
            column: String::new(), header: String::new(),
        }
    }
    pub fn from_device_with_cfg(d: &DeviceConfig, cfg: &AppConfig) -> Self {
        let mut draft = Self::from_device(d);
        if let Some(m) = cfg.excel.mappings.iter().find(|m| m.device_id == d.id) {
            draft.source_scale = format!("{:.6}", m.scale);
            draft.source_offset = format!("{:.6}", m.offset);
            draft.blank = if m.blank.is_empty() { "error".into() } else { m.blank.clone() };
            draft.column = m.column.trim().to_string();
            draft.header = m.header.clone();
        }
        draft
    }
    /// Settings-dialog copy (compact_settings._edit_device): mapping values come from the dialog's working mapping
    /// rows (excel_draft) when the device has one there, else from cfg.excel.mappings like from_device_with_cfg.
    /// A row text that is not a finite number yet keeps the cfg mapping value (the Excel page validates on save).
    pub fn from_settings(d: &DeviceConfig, cfg: &AppConfig, excel: Option<&ExcelDraft>) -> Self {
        let mut draft = Self::from_device_with_cfg(d, cfg);
        if let Some(row) = excel.and_then(|e| e.rows.iter().find(|r| r.device_id == d.id)) {
            if let Ok(v) = row.scale.trim().parse::<f64>() { if v.is_finite() { draft.source_scale = format!("{v:.6}"); } }
            if let Ok(v) = row.offset.trim().parse::<f64>() { if v.is_finite() { draft.source_offset = format!("{v:.6}"); } }
            let b = row.blank.trim();
            draft.blank = if b.is_empty() { "error".into() } else { b.to_string() };
            draft.column = row.column.trim().to_string();
            // ExcelDraft::from_cfg stores the 「—」 placeholder while no workbook columns are loaded; keep the cfg
            // mapping header for the combo's fallback label in that case.
            if row.header != "—" { draft.header = row.header.clone(); }
        }
        draft
    }
    /// Validate and apply onto a device config (does not touch mappings).
    ///
    /// Combo-derived fields are resolved through the same option tables the dialog combos show, because
    /// compact_device_dialog._collect 403–404 / 407–408 reads the widget state, not the raw remembered value:
    /// - 期望气体 (_select_device 460–465 + _collect 403 `dev.gas = gas_combo.currentText().strip()`): an empty
    ///   remembered gas shows the first catalogue gas; a non-empty gas missing from the catalogue is shown as an
    ///   appended custom entry; the saved value is the shown item, trimmed (so " CH4 " → "CH4", "  " → "").
    /// - 实验角色 (_select_device 466–467 `findData((role or "unknown").lower())`, `max(0, …)` + _collect 404
    ///   `str(role_combo.currentData() or "unknown")`): empty → 未分类 `unknown`; an unrecognised non-empty role misses
    ///   findData and selects index 0 (燃料 `fuel`); valid roles are lower-cased.
    /// - Unit ID (_select_device 475–476 `findData((unit_id or "A").upper()[:1])`, else index 0 + _collect 407–408
    ///   `_unit_id()` 393–397): the saved letter is the shown one — the upper-cased first character when it is A–Z,
    ///   otherwise `A` (never the old multi-character string).
    /// 显示名称 / 单位 / 串口组 follow compact_device_dialog._collect 402/405/406 (part 191):
    /// - 显示名称 (402 `dev.label = self.label_edit.text().strip() or dev.label`): a blank (or whitespace-only) label
    ///   keeps the device's previous label instead of being an error.
    /// - 单位 (405 `dev.unit = self.unit_combo.text().strip() or dev.unit`): the read-only field shows `device.unit or "—"`
    ///   and _collect only strips it — no upper-casing. Rust keeps the case of the draft (" slpm " → "slpm") and an
    ///   empty draft keeps the old unit; Python's 「—」 placeholder saved for a device whose stored unit is empty is a
    ///   quirk Rust does not copy (the old empty unit stays empty).
    /// - 串口组 (406 `dev.port_id = str(self.port_combo.currentData() or dev.port_id)`): the chosen port id is taken
    ///   verbatim (no trim); an empty value keeps the old port id.
    /// 数值栏 keep their existing validation.
    /// Part 202 (R218): compact_device_dialog.accept 551–562's five checks — the ones accept() runs before _collect —
    /// in Python's order and wording (the "A–Z" uses U+2013):
    ///   blank 显示名称 → 「显示名称不能为空。」
    ///   Unit ID not a single letter → 「Unit ID 必须是单个字母 A–Z。」
    ///   full_scale ≤ 0 → 「满量程必须大于 0。」
    ///   max_setpoint ≤ 0 → 「最大设定必须大于 0。」
    ///   max_setpoint > full_scale → 「最大设定不能超过满量程。」
    /// Only 保存 (accept) runs these: 应用 is apply_current → _stash_current → _collect (apply_to), which does not check
    /// them (a blank label keeps the old label there; full_scale 0 / max > full are stashed and refused at 保存).
    /// The numeric checks read the parsed text (commas stripped); text Rust cannot parse as a non-negative finite number
    /// is a programmatic draft and is left to apply_to's parse errors (Qt's spin boxes cannot hold such text, part 199).
    pub fn accept_error(&self) -> Option<String> {
        if self.label.trim().is_empty() { return Some("显示名称不能为空。".to_string()); }
        let (unit_opts, unit_cur) = device_unit_options(&self.unit_id);
        let unit_id = unit_opts.get(unit_cur).map(|(k, _)| k.clone()).unwrap_or_default();
        if unit_id.is_empty() || !unit_id.chars().all(|c| c.is_ascii_alphabetic()) {
            return Some("Unit ID 必须是单个字母 A–Z。".to_string());
        }
        let parse = |s: &str| -> Option<f64> {
            strip_group_separators(s.trim()).parse::<f64>().ok().filter(|v| v.is_finite() && *v >= 0.0)
        };
        if let Some(full_scale) = parse(&self.full_scale) {
            if full_scale <= 0.0 { return Some("满量程必须大于 0。".to_string()); }
            if let Some(max_setpoint) = parse(&self.max_setpoint) {
                if max_setpoint <= 0.0 { return Some("最大设定必须大于 0。".to_string()); }
                if max_setpoint > full_scale { return Some("最大设定不能超过满量程。".to_string()); }
            }
        }
        None
    }
    /// Part 203 (R219): the spin texts QDoubleSpinBox::setValue(v) would show when compact_device_dialog._select_device
    /// reloads a stashed draft (477–479 full_scale.setValue(device.full_scale), max_setpoint.setValue, pipe_diameter.setValue;
    /// 482–483 scale.setValue(mapping.scale), offset.setValue(mapping.offset)). Python's _drafts hold floats
    /// (spin.value()); Rust's device_drafts hold the text as typed ("600"), so a reloaded stashed page formatted every
    /// Acceptable spin text the way the interpretText path (part 199) does: fixed decimals, plus thousands separators for
    /// the grouped fields 满量程 / 最大设定 (group_decimal_text, part 190). Texts that are not Acceptable (programmatic
    /// drafts, Intermediate leftovers such as "") are kept verbatim. The bounds are the ones the device dialog paints
    /// with (4140/4143/4207–4209): scale/offset ±1e9 decimals 6, full_scale/max_setpoint 0..1e9 decimals 3 grouped,
    /// pipe_diameter 0..1000 decimals 2. Other fields (label, combos, checkboxes) are copied unchanged.
    pub fn formatted_for_reload(&self) -> DeviceDraft {
        let mut d = self.clone();
        let fmt = |text: &str, bounds: (f64, f64, f64, usize), group: bool| -> String {
            match spin_text_state(text, bounds, group, "") {
                SpinTextState::Acceptable(v) => {
                    let s = format!("{:.*}", bounds.3, v);
                    if group { group_decimal_text(&s) } else { s }
                }
                _ => text.to_string(),
            }
        };
        d.source_scale = fmt(&self.source_scale, (-1e9, 1e9, 1.0, 6), false);
        d.source_offset = fmt(&self.source_offset, (-1e9, 1e9, 1.0, 6), false);
        d.full_scale = fmt(&self.full_scale, (0.0, 1e9, 1.0, 3), true);
        d.max_setpoint = fmt(&self.max_setpoint, (0.0, 1e9, 1.0, 3), true);
        d.pipe_diameter = fmt(&self.pipe_diameter, (0.0, 1000.0, 1.0, 2), false);
        d
    }
    pub fn apply_to(&self, d: &mut DeviceConfig) -> Result<(), String> {
        let label = self.label.trim().to_string();
        let label = if label.is_empty() { d.label.clone() } else { label };
        let (unit_opts, unit_cur) = device_unit_options(&self.unit_id);
        let unit_id = unit_opts.get(unit_cur).map(|(k, _)| k.clone()).unwrap_or_default();
        // Part 202 (R218): apply_to is the _collect mapping (399–425) only: a blank 显示名称 falls back to the remembered
        // label (or dev.label, 402) and a resolved Unit ID is used when it is a letter (407–408), like the part 191
        // fallbacks for unit (405) and port id (406). The five accept() checks (551–562) moved to accept_error(), which
        // 保存 (accept) runs before this; 应用 is apply_current → _stash_current → _collect and runs no accept checks.
        // The unparseable / non-finite / negative errors below are Rust-side guards for drafts written programmatically
        // (Qt's spin boxes cannot hold such text; part 199).
        let (gas_opts, gas_cur) = device_gas_options(&self.gas);
        let gas = gas_opts.get(gas_cur).map(|(k, _)| k.trim().to_string()).unwrap_or_default();
        let unit = self.unit.trim().to_string();
        let unit = if unit.is_empty() { d.unit.clone() } else { unit };
        let port_id = if self.port_id.is_empty() { d.port_id.clone() } else { self.port_id.clone() };
        let (role_opts, role_cur) = device_role_options(&self.role);
        let role = role_opts.get(role_cur).map(|(k, _)| k.clone()).unwrap_or_else(|| "unknown".into());
        let parse = |s: &str, name: &str| -> Result<f64, String> {
            // the grouped fields (满量程 / 最大设定) arrive as "1,234.500": drop the display commas before parsing
            let v: f64 = strip_group_separators(s.trim()).parse().map_err(|_| format!("{name} 不是有效数字：{}", s.trim()))?;
            if !v.is_finite() || v < 0.0 { return Err(format!("{name} 必须是非负有限数字")); }
            Ok(v)
        };
        let unit_id = if unit_id.is_empty() { d.unit_id.clone() } else { unit_id };
        let full_scale = parse(&self.full_scale, "满量程")?;
        let max_setpoint = parse(&self.max_setpoint, "最大设定")?;
        let pipe = parse(&self.pipe_diameter, "管径")?;
        // Part 200 (R216): compact_device_dialog _formula 294–297 + _collect 422–423: 换算比例 and 换算偏移 are
        // QDoubleSpinBox(−1e9, 1e9, 6) read with float(scale.value()) / float(offset.value()); excel_loader 395/571
        // multiplies raw × scale + offset. A negative (or zero) factor is valid — no non-negative rule in Python.
        let scale: f64 = self.source_scale.trim().parse().map_err(|_| format!("换算比例不是有效数字：{}", self.source_scale.trim()))?;
        if !scale.is_finite() { return Err("换算比例必须是有限数字".into()); }
        let offset: f64 = self.source_offset.trim().parse().map_err(|_| format!("换算偏移不是有效数字：{}", self.source_offset.trim()))?;
        if !offset.is_finite() { return Err("换算偏移必须是有限数字".into()); }
        d.label = label; d.unit_id = unit_id; d.port_id = port_id;
        d.role = role; d.gas = gas; d.unit = unit; d.full_scale = full_scale;
        d.max_setpoint = max_setpoint; d.pipe_diameter_mm = pipe; d.gas_check = self.gas_check;
        Ok(())
    }
    /// compact_device_dialog._collect 399–425 mapping part: apply the mapping row edits onto this device's mapping
    /// in cfg — 来源列 column, 表头文字 header (available lookup first, else the kept header or the column), 倍率,
    /// 偏移 and 空值策略. A device without any mapping gets one appended (Python _collect builds a fresh
    /// MappingConfig(device_id, column) and the main window appends result_mapping). The mapping's declared source
    /// unit follows compact_device_dialog._collect 418–421: `mapping.unit = parse_declared_unit(mapping.header) or
    /// mapping.unit` — when the final header (available lookup first, else the kept/new header) declares a flow
    /// unit, mapping.unit becomes that unit; a header without a declared unit keeps the existing mapping's unit (a
    /// freshly appended mapping keeps MappingConfig's default ""). Everything is validated before cfg is touched
    /// (scale/offset parsed first).
    pub fn apply_mappings(&self, cfg: &mut AppConfig, device_id: &str, available: &[(String, String)]) -> Result<(), String> {
        let scale: f64 = self.source_scale.trim().parse().map_err(|_| format!("换算比例不是有效数字：{}", self.source_scale.trim()))?;
        let offset: f64 = self.source_offset.trim().parse().map_err(|_| format!("换算偏移不是有效数字：{}", self.source_offset.trim()))?;
        // 空值策略: compact_device_dialog._collect 424 `str(blank_combo.currentData() or "error")`; _select_device
        // 484–486 selects findData("hold" if blank == "previous" else blank) with max(0, …): a legacy "previous"
        // shows 沿用上一工况 (hold), an empty or unknown remembered value shows index 0 (报错并阻止应用, error).
        let (blank_opts, blank_cur) = device_blank_options(&self.blank);
        let blank = blank_opts.get(blank_cur).map(|(k, _)| k.clone()).unwrap_or_else(|| "error".into());
        let column = self.column.trim().to_string();
        let avail_header = available.iter().find(|(k, _)| *k == column).map(|(_, h)| h.clone());
        let header_for = |old_header: Option<&str>| -> String {
            match &avail_header {
                Some(h) => h.clone(),
                None => {
                    if let Some(h) = old_header { if !h.is_empty() { return h.to_string(); } }
                    if !self.header.is_empty() { self.header.clone() } else { column.clone() }
                }
            }
        };
        let mut replaced = false;
        for m in cfg.excel.mappings.iter_mut().filter(|m| m.device_id == device_id) {
            let old = m.header.clone();
            let old_unit = m.unit.clone();
            m.scale = scale; m.offset = offset; m.blank = blank.clone();
            m.column = column.clone();
            m.header = header_for(Some(old.as_str()));
            // _collect 420–421: parse_declared_unit(mapping.header) or mapping.unit
            let parsed = alicat_core::units::parse_declared_unit(&m.header);
            m.unit = if parsed.is_empty() { old_unit } else { parsed };
            replaced = true;
        }
        if !replaced {
            let header = header_for(None);
            let unit = alicat_core::units::parse_declared_unit(&header);
            cfg.excel.mappings.push(alicat_core::model::MappingConfig {
                device_id: device_id.to_string(), column, header, unit, scale, offset, blank: blank.clone(),
                ..Default::default()
            });
        }
        Ok(())
    }
}

/// Editable working copy of the serial-port table.
#[derive(Clone, Debug, Default)]
pub struct SerialDraft {
    pub rows: Vec<PortConfig>,
    /// Configured-group selection (port_table.currentRow()); the configured table paints it without a visible
    /// highlight (Python QSS selection background transparent) — it only feeds 删除选中 and 用作选中串口的 COM.
    pub selected: Option<usize>,
    /// Detected-port candidate selection (port_candidates.currentRow()); 用作选中串口的 COM copies this row's
    /// port into the selected configured group, 刷新系统串口 clears it (Python rebuilds the table → currentRow -1).
    pub candidate: Option<usize>,
}
impl SerialDraft {
    pub fn from_ports(ports: &[PortConfig]) -> Self { Self { rows: ports.to_vec(), selected: None, candidate: None } }
}

/// Editable working copy of the Settings 安全 page: compact_settings.SettingsDialog._build_safety /
/// _collect. The five controls are the two 2-choice combos (写入失败时 / 窗口崩溃·失联时) and three
/// spin boxes (轮询间隔 100–10000 ms, 设定值渐变时间 0–60 s, 回读容差 0–100; 0 displays as 自动 in the
/// Qt specialValueText and means "0.1 % of full scale"). Numeric fields are kept as text while editing.
#[derive(Clone, Debug, PartialEq)]
pub struct SafetyDraft {
    pub on_failure: String,
    pub crash_policy: String,
    pub poll_ms: String,
    pub ramp_seconds: String,
    pub verify_tolerance: String,
}
impl SafetyDraft {
    pub fn from_cfg(cfg: &AppConfig) -> Self {
        Self {
            on_failure: if cfg.safety.on_failure == "hold" { "hold".into() } else { "shut_all".into() },
            crash_policy: if cfg.crash_policy == "keep" { "keep".into() } else { "zero".into() },
            poll_ms: format!("{}", cfg.safety.poll_interval_ms),
            ramp_seconds: format!("{:.1}", cfg.safety.ramp_seconds),
            // compact_settings 652–654: tolerance = _double(0, 100, cfg.safety.verify_tolerance, decimals=3) with
            // setSpecialValueText("自动") — at the minimum (0, or anything rounding to 0.000) the line edit shows 「自动」
            // instead of the number (part 193).
            verify_tolerance: { let s = format!("{:.3}", cfg.safety.verify_tolerance); if s == "0.000" || s == "-0.000" { "自动".into() } else { s } },
        }
    }
    /// Validate the draft and apply it to a config copy the way SettingsDialog._collect + _save do:
    /// the combos fall back to shut_all / zero when unknown, the three numbers become the safety fields,
    /// hard_shut is forced on, and crash_policy moves to the top-level config field. Everything else in
    /// the config is left untouched.
    pub fn apply_to(&self, cfg: &mut AppConfig) -> Result<(), String> {
        if self.on_failure != "shut_all" && self.on_failure != "hold" { return Err("失败策略必须是 shut_all 或 hold。".into()); }
        if self.crash_policy != "zero" && self.crash_policy != "keep" { return Err("崩溃策略必须是 zero 或 keep。".into()); }
        let poll = self.poll_ms.trim();
        let poll_ms: f64 = poll.parse().map_err(|_| "轮询间隔不是有效数字".to_string())?;
        if !poll_ms.is_finite() || poll_ms.fract() != 0.0 { return Err("轮询间隔必须是整数毫秒".into()); }
        if !(100.0..=10000.0).contains(&poll_ms) { return Err("轮询间隔必须在 100–10000 ms 之间".into()); }
        let ramp: f64 = self.ramp_seconds.trim().parse().map_err(|_| "设定值渐变时间不是有效数字".to_string())?;
        if !ramp.is_finite() || !(0.0..=60.0).contains(&ramp) { return Err("设定值渐变时间必须在 0–60 s 之间".into()); }
        // 「自动」 is the special value text of 0 (compact_settings 654): it parses back to the minimum 0.0.
        let tol_text = self.verify_tolerance.trim();
        let tolerance: f64 = if tol_text == "自动" { 0.0 } else { tol_text.parse().map_err(|_| "回读容差不是有效数字".to_string())? };
        if !tolerance.is_finite() || !(0.0..=100.0).contains(&tolerance) { return Err("回读容差必须在 0–100 之间".into()); }
        cfg.safety.on_failure = self.on_failure.clone();
        cfg.safety.poll_interval_ms = poll_ms as i64;
        cfg.safety.ramp_seconds = ramp;
        cfg.safety.verify_tolerance = tolerance;
        cfg.safety.hard_shut = true;
        cfg.crash_policy = self.crash_policy.clone();
        Ok(())
    }
}

/// Editable working copy of the Settings 显示 page: compact_settings.SettingsDialog._build_display /
/// _collect. Four controls: 实际/设定容差 QDoubleSpinBox 0.1–50.0 % (1 decimal, cfg.ui_gauge_tolerance_pct),
/// 趋势时间窗口 QSpinBox 20–300 s (integer, cfg.ui_trend_window_s), 界面缩放 FlatCombo auto/manual
/// (cfg.ui_scale_mode) and 缩放倍数 QDoubleSpinBox 0.9–2.0 step 0.25 x (2 decimals, cfg.ui_scale; enabled
/// only while 界面缩放 is 手动 — disabled in auto, like scale_value.setEnabled(...)). Numeric fields stay text
/// while editing; from_cfg clamps/truncates like Qt setValue on the configured ranges.
#[derive(Clone, Debug, PartialEq)]
pub struct DisplayDraft {
    pub gauge_tolerance: String,
    pub trend_window_s: String,
    pub scale_mode: String,
    pub ui_scale: String,
}
impl DisplayDraft {
    pub fn from_cfg(cfg: &AppConfig) -> Self {
        let tol = if cfg.ui_gauge_tolerance_pct.is_finite() { cfg.ui_gauge_tolerance_pct.clamp(0.1, 50.0) } else { 2.0 };
        let trend = if cfg.ui_trend_window_s.is_finite() { cfg.ui_trend_window_s.trunc().clamp(20.0, 300.0) as i64 } else { 60 };
        let mode = if cfg.ui_scale_mode == "manual" { "manual" } else { "auto" };
        let scale = if cfg.ui_scale.is_finite() { cfg.ui_scale.clamp(0.9, 2.0) } else { 1.0 };
        Self {
            gauge_tolerance: format!("{:.1}", tol),
            trend_window_s: format!("{}", trend),
            scale_mode: mode.into(),
            ui_scale: format!("{:.2}", scale),
        }
    }
    /// Validate and apply the four display fields onto a config copy (SettingsDialog._collect 742/745):
    /// ui_scale_mode, ui_scale, ui_gauge_tolerance_pct and ui_trend_window_s; everything else is untouched.
    /// Rejected drafts never mutate the config (validate first, write last).
    pub fn apply_to(&self, cfg: &mut AppConfig) -> Result<(), String> {
        let tol: f64 = self.gauge_tolerance.trim().parse().map_err(|_| "实际/设定容差不是有效数字".to_string())?;
        if !tol.is_finite() || !(0.1..=50.0).contains(&tol) { return Err("实际/设定容差必须在 0.1%–50% 之间".into()); }
        let trend_text = self.trend_window_s.trim();
        let trend: i64 = match trend_text.parse() {
            Ok(v) => v,
            Err(_) => {
                if trend_text.parse::<f64>().map(|v| v.is_finite()).unwrap_or(false) { return Err("趋势时间窗口必须是整数秒".into()); }
                return Err("趋势时间窗口不是有效数字".into());
            }
        };
        if !(20..=300).contains(&trend) { return Err("趋势时间窗口必须在 20–300 s 之间".into()); }
        if self.scale_mode != "auto" && self.scale_mode != "manual" { return Err("界面缩放模式必须是 auto 或 manual。".into()); }
        let scale: f64 = self.ui_scale.trim().parse().map_err(|_| "缩放倍数不是有效数字".to_string())?;
        if !scale.is_finite() || !(0.9..=2.0).contains(&scale) { return Err("缩放倍数必须在 0.9–2.0 之间".into()); }
        cfg.ui_gauge_tolerance_pct = tol;
        cfg.ui_trend_window_s = trend as f64;
        cfg.ui_scale_mode = self.scale_mode.clone();
        cfg.ui_scale = scale;
        Ok(())
    }
}

/// One row of the Settings Excel page's 列映射 table (compact_settings.SettingsDialog._append_mapping_row /
/// _collect 721–736). The 关联 checkbox column is hidden in the Python table and never read by _collect, so it is
/// not modelled. column "" means 未关联（不喂数据）; header is the 表头文字 cell text (kept in sync with the chosen
/// column's header, "—" while no workbook columns are available, like the Python table); scale / offset / blank
/// are the editable text cells (blank "" reads as "error", scale "" as 1, offset "" as 0).
#[derive(Clone, Debug, PartialEq)]
pub struct MappingDraft {
    pub device_id: String,
    pub column: String,
    pub header: String,
    pub scale: String,
    pub offset: String,
    pub blank: String,
}

/// Editable working copy of the Settings Excel page (mapping table rows, in cfg order).
#[derive(Clone, Debug, PartialEq, Default)]
pub struct ExcelDraft { pub rows: Vec<MappingDraft> }

/// main_window._collect_available_columns (3189–3220): every source column the loaded workbook offers.
/// No workbook / no columns → []. Single-sheet books use the workbook's display_columns (plain letters, header
/// labels); configured mappings whose column is missing are appended as ("H", header or "列 H"). Multi-sheet books
/// offer one entry per sheet and column with key "Sheet!H" and label "{sheet} · 列 H" when the header is empty.
pub fn available_columns(cfg: &AppConfig, wb: Option<&alicat_core::model::WorkbookData>) -> Vec<(String, String)> {
    let Some(wb) = wb else { return Vec::new(); };
    if wb.display_columns.is_empty() && wb.headers.is_empty() { return Vec::new(); }
    let mut columns: Vec<(String, String)> = wb.display_columns.clone();
    let mut seen: std::collections::BTreeSet<String> = columns.iter().map(|(letter, _)| letter.clone()).collect();
    for m in &cfg.excel.mappings {
        let letter = m.column.trim().to_uppercase();
        if !letter.is_empty() && !seen.contains(&letter) {
            let label = if m.header.is_empty() { format!("列 {letter}") } else { m.header.clone() };
            columns.push((letter.clone(), label));
            seen.insert(letter);
        }
    }
    if wb.sheets.len() > 1 {
        let mut out: Vec<(String, String)> = Vec::new();
        let mut seen_pairs: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
        for sheet in &wb.sheets {
            let Some(headers) = wb.headers.get(sheet) else { continue; };
            for (i, header) in headers.iter().enumerate() {
                let letter = alicat_core::excel::column_letter(i + 1).to_uppercase();
                let key = format!("{sheet}!{letter}");
                if seen_pairs.insert(key.clone()) {
                    let label = if header.is_empty() { format!("{sheet} · 列 {letter}") } else { header.clone() };
                    out.push((key, label));
                }
            }
        }
        if !out.is_empty() { return out; }
    }
    columns
}

impl ExcelDraft {
    /// Rows from cfg.excel.mappings. header shows m.header when workbook columns are available, else the
    /// Python table placeholder "—" (available_columns empty). Numbers use Rust's shortest float formatting
    /// ("1", "0.001", "1000") rather than Qt's QTableWidgetItem(str(1.0)) ("1.0").
    /// The column is the mapping's own column trimmed — case preserved, like Python's _append_mapping_row 545–590
    /// which selects it with the case-sensitive combo.findData(m.column). A mixed-case multi-sheet key such as
    /// "101.325kPa!H" therefore stays bound to its available column, where an upper-cased copy (the old behaviour)
    /// was not found among the offered "101.325kPa!H" entries and showed as 未关联（不喂数据）.
    pub fn from_cfg(cfg: &AppConfig, available: &[(String, String)]) -> Self {
        let rows = cfg.excel.mappings.iter().map(|m| MappingDraft {
            device_id: m.device_id.clone(),
            column: m.column.trim().to_string(),
            header: if available.is_empty() { "—".into() } else { m.header.clone() },
            scale: format!("{}", m.scale),
            offset: format!("{}", m.offset),
            blank: if m.blank.is_empty() { "error".into() } else { m.blank.clone() },
        }).collect();
        Self { rows }
    }

    /// SettingsDialog._collect 721–736 for the mapping table: for every row build a MappingConfig from the draft
    /// cells — column trimmed + uppercased (Python 724–725: `str(combo.currentData() or "").upper()` — so a
    /// mixed-case multi-sheet key is saved upper-cased too, exactly like the reference), header from the
    /// available-columns dictionary (fallback: the cell text), scale / offset parsed as finite floats (empty → 1 / 0
    /// like `cell(...) or "1"`), blank text or "error". Empty column = 未关联（不喂数据） and is kept as "".
    /// Declared source unit (used by the card unit logs): follows compact_device_dialog._collect 420–421 —
    /// `parse_declared_unit(final header)` when the header declares a flow unit, otherwise the existing mapping's unit
    /// is kept (deliberate Rust deviation: Python's settings _collect builds fresh MappingConfigs and would reset
    /// `unit` to "" and `enabled` to True; here the old `enabled` flag is carried over too). Everything is validated
    /// before cfg.excel.mappings is replaced: a rejected draft leaves cfg unchanged.
    pub fn apply_to(&self, cfg: &mut AppConfig, available: &[(String, String)]) -> Result<(), String> {
        let lookup = |key: &str| -> Option<String> { available.iter().find(|(k, _)| k == key).map(|(_, h)| h.clone()) };
        let mut mappings: Vec<alicat_core::model::MappingConfig> = Vec::with_capacity(self.rows.len());
        for row in &self.rows {
            let column = row.column.trim().to_uppercase();
            let header = lookup(&column).unwrap_or_else(|| row.header.clone());
            let scale_text = row.scale.trim();
            let scale: f64 = if scale_text.is_empty() { 1.0 } else {
                scale_text.parse().map_err(|_| format!("列映射倍率不是有效数字：{scale_text}"))?
            };
            if !scale.is_finite() { return Err("列映射倍率必须是有限数字".into()); }
            let offset_text = row.offset.trim();
            let offset: f64 = if offset_text.is_empty() { 0.0 } else {
                offset_text.parse().map_err(|_| format!("列映射偏移不是有效数字：{offset_text}"))?
            };
            if !offset.is_finite() { return Err("列映射偏移必须是有限数字".into()); }
            let blank = if row.blank.trim().is_empty() { "error".to_string() } else { row.blank.trim().to_string() };
            let old = cfg.excel.mappings.iter().find(|m| m.device_id == row.device_id);
            let parsed_unit = alicat_core::units::parse_declared_unit(&header);
            let unit = if parsed_unit.is_empty() { old.map(|m| m.unit.clone()).unwrap_or_default() } else { parsed_unit };
            mappings.push(alicat_core::model::MappingConfig {
                device_id: row.device_id.clone(),
                column,
                header,
                unit,
                scale,
                offset,
                blank,
                enabled: old.map(|m| m.enabled).unwrap_or(true),
                extra: Default::default(),
            });
        }
        cfg.excel.mappings = mappings;
        Ok(())
    }
}

pub struct DialogState {
    pub help_topic: usize,
    /// Help dialog search box text (help_dialog.HelpDialog.search); empty = show the selected section.
    pub help_search: String,
    /// Help dialog answer sheet scroll offset in px (QScrollArea).
    pub help_scroll: f32,
    /// Standard edit context menu state of the help search field (QLineEdit, part 90).
    pub help_edit_ctx: EditCtxState,
    /// Standard edit context menu state of the device dialog's 显示名称 field (compact_device_dialog label_edit, QLineEdit, part 93).
    pub dev_label_ctx: EditCtxState,
    /// Read-only QLineEdit menu state of the device dialog's 单位 field (compact_device_dialog unit_combo, setReadOnly(True), part 95).
    pub dev_unit_ctx: EditCtxState,
    /// QDoubleSpinBox-menu states of the device dialog's five numeric fields (part 97): 满量程, 最大设定, 管径,
    /// 来源换算比例, 来源换算偏移.
    pub dev_full_ctx: EditCtxState,
    pub dev_max_ctx: EditCtxState,
    pub dev_pipe_ctx: EditCtxState,
    pub dev_scale_ctx: EditCtxState,
    pub dev_offset_ctx: EditCtxState,
    /// Focus / edit state of the Settings 安全 page 回读容差 field (part 193): it formats on blur like a
    /// QDoubleSpinBox (3 decimals) and shows the special value text 「自动」 at 0. Menu wiring is still open.
    pub set_tol_ctx: EditCtxState,
    /// Focus/edit states of the three decimal QDoubleSpinBoxes on the Settings 显示/安全 pages (part 194): 实际/设定容差
    /// (decimals 1), 缩放倍数 (decimals 2, manual mode) and 设定值渐变时间 (decimals 1). Used for the editingFinished
    /// blur re-format; their Spin right-click menus are not wired yet.
    pub set_tol_pct_ctx: EditCtxState,
    pub set_scale_ctx: EditCtxState,
    pub set_ramp_ctx: EditCtxState,
    /// QSpinBox-menu states of the two integer Settings fields (part 196): 趋势时间窗口 (20..300 step 1) and 轮询间隔
    /// (100..10000 step 50). Part 196 wires the Spin context menus of all six Settings numeric fields.
    pub set_trend_ctx: EditCtxState,
    pub set_poll_ctx: EditCtxState,
    pub settings_tab: usize,
    pub device_tab: usize,
    pub search: String,
    pub device_draft: Option<DeviceDraft>,
    pub device_draft_for: usize,
    /// Device-dialog multi-page drafts (compact_device_dialog 144–146: _drafts / _draft_mappings keyed by device id,
    /// _dirty order = first edit). 应用 (apply_current 440–445) and clicking another device chip (_stash_current
    /// 429–438 via _select_device 451) store this page's values here; 保存 (accept 573–583) writes every edited page;
    /// 取消/Esc drops them. One entry per device id: the Rust DeviceDraft carries both the device fields and the
    /// mapping fields (Python keeps two dicts with the same keys).
    pub device_drafts: Vec<(String, DeviceDraft)>,
    /// Green footer feedback of the device dialog after 应用: "{label}: 已应用草稿（切换设备不会丢失；点保存写入配置）。"
    /// (compact_device_dialog.apply_current 443–445, colour #027A48). Cleared when switching device chips
    /// (_select_device 488), at the start of every 保存/应用 attempt (accept 552) and whenever error is set.
    pub device_feedback: Option<String>,
    /// One-shot flag of the current frame: Enter pressed while the Device or Settings dialog is open with no
    /// keyboard-grabbing child (refused-save QMessageBox error_prompt, 「需要重启」 box, open device edit menu).
    /// compact_device_dialog 224 save_btn.setDefault(True) / compact_settings 81 save.setDefault(True): Enter presses
    /// the default 保存 button. main_view recomputes it every frame before painting; paint_device / paint_settings
    /// take it (std::mem::take) and treat it exactly like a click on 保存 (accept).
    pub enter_save: bool,
    /// Open 来源列 dropdown list of the Device dialog (clean_combo.py 62–198: CleanCombo._popup/_opened/_list). Some → the
    /// list is shown under (or above, when it would leave the dialog) the 来源列 field; `active` is the highlighted row
    /// (starts at the current option, moved by ArrowUp/ArrowDown/hover), `scroll` the pixel offset for lists longer than
    /// COMBO_MAX_ROWS. ESC closes only the list (main_view checks it before the dialog Esc); Enter picks `active`
    /// instead of pressing 保存; a click outside the rows closes it; picking a row writes draft.column/header and closes.
    /// Cleared whenever the device dialog closes or switches pages.
    pub dev_src_popup: Option<SrcComboPopup>,
    /// Settings → Excel page 来源列 dropdown list: which row's list is open and its highlight/scroll; the field rect
    /// and option labels of that row are recorded by paint_settings_excel each frame and consumed by paint_settings
    /// after the footer (so the list paints over the footer and its row interactions win the hit test).
    pub excel_src_popup: Option<ExcelSrcPopup>,
    pub excel_src_popup_field: Option<Rect>,
    pub excel_src_popup_options: Vec<(String, String)>,
    /// Settings → Excel page 列映射 table vertical scroll target in px (Python mapping_table is a QTableWidget whose
    /// vertical scroll bar appears when the rows do not fit above the hint). The wheel over the table body accumulates
    /// egui's smooth_scroll_delta here across frames; painting and the bar use the value snapped to the nearest 36 px row (so only whole
    /// rows are drawn and interactive, with a thin scroll bar on the card's right edge), and dragging the bar stores a
    /// snapped offset. Clamped to [0, (rows − visible rows) × 36]. `excel_scroll_drag` is the scrollbar thumb grab offset while dragging, and
    /// `last_excel_scroll_geom` records the last painted (track rect, thumb height, max scroll) for tests / hit aiming.
    pub excel_table_scroll: f32,
    pub excel_scroll_drag: Option<f32>,
    pub last_excel_scroll_geom: Option<(Rect, f32, f32)>,
    /// Settings → 串口 page 「已配置串口」 table vertical scroll target in px (Python compact_settings._build_ports 438
    /// fit_table_height(self.port_table, 3): the table is as tall as up to 3 rows and scrolls when more groups are
    /// configured, so 添加串口组 / 删除选中 keep their place). Continuous wheel target: the wheel over the table body
    /// accumulates smooth_scroll_delta here across frames; painting and the thin drag bar at the card's right edge use
    /// the value snapped to the nearest whole 40 px row, clamped to [0, (rows − 3) × 40]. `serial_table_drag` is the
    /// bar thumb grab offset while dragging and `last_serial_scroll_geom` records the last painted
    /// (track rect, thumb height, max scroll) — None while ≤ 3 groups are configured (no scroll bar).
    pub serial_table_scroll: f32,
    pub serial_table_drag: Option<f32>,
    pub last_serial_scroll_geom: Option<(Rect, f32, f32)>,
    /// Settings → 串口 page 「系统检测到的串口」 candidate table (Python port_candidates, fit_table_height(451, 3)):
    /// up to 3 visible rows (1 row 「没有找到串口」 when no candidates), its own whole-row scroll (24 px pitch).
    /// `serial_cand_scroll` is the continuous wheel target, `serial_cand_drag` the bar thumb grab offset and
    /// `last_serial_cand_scroll_geom` the last painted (track, thumb height, max scroll) — None while ≤ 3 candidates.
    pub serial_cand_scroll: f32,
    pub serial_cand_drag: Option<f32>,
    pub last_serial_cand_scroll_geom: Option<(Rect, f32, f32)>,
    /// Settings → 串口 page vertical scroll of the whole page (Python settingsScroll QScrollArea around the body):
    /// the egui ScrollArea offset in px mirrored here after every paint (0 when the page fits the content card) and
    /// the content height of that paint. Only the serial page uses it (the other settings pages always fit).
    pub serial_page_scroll: f32,
    pub serial_page_content_h: f32,
    /// Open dropdown list of one of the Device dialog's identity-card combos (compact_device_dialog.py _IDENTITY 81–85:
    /// Unit ID = FlatCombo letters A–Z, fixed width 74; 串口组 = FlatCombo of cfg.ports entries "id · port" (id when the
    /// port is empty) + an appended entry for a remembered unlisted port_id; 实验角色 = FlatCombo _DEVICE_ROLES labels).
    /// `which` says which field owns the list, `active` is the highlighted row (starts at the current option) and
    /// `scroll` the pixel offset for lists longer than COMBO_MAX_ROWS. Same CleanCombo painter/interaction as the
    /// other lists: picking writes the option's key into the matching draft field and closes; Esc closes only the list
    /// (main_view); Enter picks the highlighted row instead of pressing 保存; outside click closes it; one
    /// device-dialog list at a time (opening 来源列 or another identity combo clears this; cleared with the other
    /// popups in main_view).
    pub dev_combo_popup: Option<DevComboPopup>,
    /// Open CleanCombo dropdown list of one of the Settings dialog's simple two-option combos (compact_settings:
    /// 显示 界面缩放 scale_mode 617–619; 安全 写入失败时 failure_combo 641–643, 窗口崩溃/失联时 crash_combo 644–647; each
    /// built with _combo 114–119: FlatCombo + addItem(label, value) + setCurrentIndex(max(0, findData(current)))).
    /// `which` chooses the field; `active` is the highlighted row (starts at the current value); the field rect and
    /// option labels of the owning page's open list are recorded each frame (set_combo_field / set_combo_options) and
    /// consumed by paint_settings after the footer, like the Excel-page 来源列 list. Cleared with the other popups and
    /// when another list opens.
    pub set_combo_popup: Option<SetComboPopup>,
    pub set_combo_field: Option<Rect>,
    pub set_combo_options: Vec<(String, String)>,
    pub serial_draft: Option<SerialDraft>,
    /// Deterministic detected-ports table for tests (production leaves this None and paint_settings_serial reads
    /// portinfo::present_ports() every frame). The tuples are (COM name, PresentInfo) in table order.
    pub serial_ports_override: Option<Vec<(String, alicat_core::portinfo::PresentInfo)>>,
    /// Settings 安全 page draft (lazily built from cfg on first paint; reset when the dialog is opened or saved).
    pub safety_draft: Option<SafetyDraft>,
    /// Settings 显示 page draft (lazily built from cfg on first paint; reset when the dialog is opened or saved).
    pub display_draft: Option<DisplayDraft>,
    /// Settings Excel page mapping table draft (lazily built from cfg + workbook columns on first paint).
    pub excel_draft: Option<ExcelDraft>,
    pub error: Option<String>,
    /// compact_settings.SettingsDialog._save 672–680: the QMessageBox.critical shown on top of the still-open
    /// settings dialog after a refused save — Some((title, lines)). Title 「设置校验失败」 with the first 10
    /// validate_config errors one per line, or 「设置错误」 with 「无法读取输入：…」 for an unreadable input.
    /// Dismissed by its OK button / Esc / Enter / Space; the footer error and the WARN log keep their wording.
    pub error_prompt: Option<(String, Vec<String>)>,
    /// Settings dashboard working copy (compact_settings.SettingsDialog._add_device / _remove_device mutate the
    /// dialog's cfg copy eagerly): Some(devices) once 添加设备/删除设备 changed the device list; None = still
    /// state.cfg's list. The mapping rows in excel_draft are kept in step with it (new device row / removed rows).
    pub devices_draft: Option<Vec<alicat_core::model::DeviceConfig>>,
    /// Selected dashboard row (Python dash_table.currentRow()): set by clicking a row or by 添加设备 (the new last
    /// row), cleared by 删除设备. 删除设备 acts on this row; None → nothing happens (Python returns on an
    /// out-of-range currentRow).
    pub dash_selected: Option<usize>,
    /// True while the Device dialog was opened from a settings-dashboard row's 设置 button (Python
    /// compact_settings.SettingsDialog._edit_device 373–392: DeviceConfigDialog runs on the settings cfg copy). The
    /// dialog then lists the working devices (devices_draft or cfg.devices) and reads its mapping values from
    /// excel_draft; 保存/应用 write the edited device and its mapping back into that working copy and return to the
    /// Settings dialog without touching state.cfg or the config file, and 取消/Esc return to Settings unchanged.
    pub device_from_settings: bool,
    pub diagnostics: Vec<alicat_core::diagnostics::Finding>,
    /// Diagnostics dialog tab: 0 问题 · 1 设备 · 2 串口 · 3 通信原帧 · 4 配置 (Python QTabWidget order).
    pub diag_tab: usize,
    /// System ports enumerated for the 串口 page / analysis (None = never enumerated; Python ports = None means the
    /// enumeration failed and the port checks are skipped).
    pub diag_ports: Option<Vec<alicat_core::diagnostics::SystemPortInfo>>,
    /// When diag_ports was last enumerated (Python PORT_REFRESH_S = 5 s cache).
    pub diag_ports_at: Option<std::time::Instant>,
    /// When DiagnosticsDialog.refresh last ran (1 s timer in Python).
    pub diag_last_refresh: Option<std::time::Instant>,
    /// "HH:MM:SS" of the last refresh shown in the summary line.
    pub diag_refreshed_at: String,
    /// Transient summary replacement (报告已复制到剪贴板 / 报告已保存：… / 已修复：…；正在重连…), cleared by the next refresh.
    pub diag_summary_override: Option<String>,
    /// Vertical scroll offsets (in lines) of the read-only 通信原帧 / 配置 panes.
    pub diag_raw_scroll: f32,
    pub diag_cfg_scroll: f32,
    /// Diagnostics 设备 page: device_id of the selected row (Python _selected_device_id(); the row's Qt.UserRole).
    pub diag_selected_device: Option<String>,
    /// True while a tare request is in flight (Python _tare_waiting). Rust tare is synchronous on the UI thread, so this
    /// is only true around the call; it stays part of the 零点校验 button enable rule.
    pub diag_tare_waiting: bool,
    /// Device id waiting for confirmation in the 零点校验 warning card (Python _start_tare's QMessageBox), None = closed.
    pub diag_tare_confirm: Option<String>,
    /// 链路自检: true from clicking the button until the report has been consumed (Python _link_thread is not None).
    pub diag_link_running: bool,
    /// link_panel text (Python link_panel): None = hidden; 正在自检串口，约需 5-10 秒… while running; the formatted report
    /// plus 自检本身出错：… and 报告已保存：{path} afterwards.
    pub diag_link_text: Option<String>,
    /// Receiver for the background link-check thread's JSON payload (None = no thread running / already collected).
    pub diag_link_rx: Option<std::sync::mpsc::Receiver<serde_json::Value>>,
    /// Vertical scroll offset (lines) of the link_panel pane.
    pub diag_link_scroll: f32,
    /// Directory for link-check.json (Python logs_dir(); None → alicat_core::config::logs_dir()). Tests set a temp dir.
    pub diag_report_dir: Option<std::path::PathBuf>,
    /// Diagnostics 问题 page: candidate index chosen in each port_options picker, keyed by port_fix.port_id (Python:
    /// every card has its own FlatCombo whose currentText is the first candidate until the user picks another one).
    pub diag_port_pick: std::collections::BTreeMap<String, usize>,
    /// Key (port_fix.port_id) of the port_options picker whose CleanCombo list is currently open; None = closed.
    pub diag_port_menu: Option<String>,
    /// Open port_options CleanCombo list state (part 188): keyboard-active row and wheel scroll offset of the shared
    /// paint_clean_combo_popup list; re-initialised (to the stored pick, scrolled into view) whenever the list opens.
    pub diag_port_active: usize,
    pub diag_port_scroll: f32,
    /// Diagnostics 问题 page scroll offset in px (Python QScrollArea#issuesScroll; 0 = top). Clamped to the content.
    pub diag_issues_scroll: f32,
    /// Diagnostics 问题 page scrollbar thumb drag: pointer offset inside the thumb while dragging the thin indicator
    /// (Python QScrollArea's platform scrollbar can be dragged as well as wheel-scrolled). None while not dragging.
    pub diag_issues_drag: Option<f32>,
    /// Diagnostics 设备 table: device_id of the row currently under the pointer (None = no row hovered) and when that
    /// hover started. Python sets the four-line _device_row text as every cell's Qt tooltip; Qt shows it after a hover delay.
    pub diag_tip_hover: Option<String>,
    pub diag_tip_since: Option<std::time::Instant>,
    /// Diagnostics 设备 table scroll offset in px (Python QTableWidget vertical scroll; 0 = first row).
    pub diag_devices_scroll: f32,
    /// Diagnostics 设备 table scrollbar thumb drag grab offset in px (same as diag_issues_drag; None while not dragging).
    pub diag_devices_drag: Option<f32>,
    /// Last painted scrollbar geometry of the 问题 page / 设备 table: (track rect, thumb height, max scroll), None when
    /// the content fits. Same role as MainView.last_log_scroll_geom (lets tests aim pointer events at the real bar).
    pub last_diag_issues_scroll_geom: Option<(Rect, f32, f32)>,
    pub last_diag_devices_scroll_geom: Option<(Rect, f32, f32)>,
    /// Diagnostics 串口 table (Python QTableWidget port_table): vertical scroll offset px, scrollbar thumb drag grab
    /// offset px and last painted scrollbar geometry (track, thumb height, max scroll) — same pattern as 设备.
    pub diag_ports_scroll: f32,
    pub diag_ports_drag: Option<f32>,
    pub last_diag_ports_scroll_geom: Option<(Rect, f32, f32)>,
    /// Diagnostics 串口 table current row (QTableWidget SelectRows/SingleSelection): device name (e.g. "COM3") of the
    /// selected port; click or ↑/↓/Home/End move it and scroll the row into view; a port that disappears loses it.
    pub diag_selected_port: Option<String>,
    /// Diagnostics read-only text panes (通信原帧 pane 0, 配置 pane 1, 链路自检 link panel pane 2): character selection
    /// (Python QPlainTextEdit read-only), drag state and the open right-click menu (pane, window position).
    pub diag_sel: Option<DiagTextSel>,
    pub diag_sel_drag: bool,
    pub diag_ctx: Option<(u8, egui::Pos2)>,
    /// compact_settings.apply_changes 697–702 vs accept 703–705: true when the footer button that produced the
    /// pending DialogResult was「应用」(consumed by the main_view save handlers; false for「保存」).
    pub settings_apply_requested: bool,
    /// Instant the「已应用」button flash started (1200 ms, QTimer.singleShot(1200, …「应用」…)); set by main_view
    /// after a successful apply, expired while the footer is painted.
    pub settings_applied_at: Option<std::time::Instant>,
    /// An「应用」save opened the 「需要重启」 prompt: after「稍后」the dialog stays open with「已应用」(RestartLater).
    pub settings_restart_pending_apply: bool,
}

/// Character-level selection inside one diagnostics text pane: pane 0 = 通信原帧, 1 = 配置, 2 = 链路自检 link panel;
/// anchor/focus are (line index, character column) pairs (anchor > focus when the drag went right-to-left).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DiagTextSel { pub pane: u8, pub anchor: (usize, usize), pub focus: (usize, usize) }
impl Default for DialogState {
    fn default() -> Self { Self { help_topic: 0, help_search: String::new(), help_scroll: 0.0, help_edit_ctx: EditCtxState::default(), dev_label_ctx: EditCtxState::default(), dev_unit_ctx: EditCtxState::default(), dev_full_ctx: EditCtxState::default(), dev_max_ctx: EditCtxState::default(), dev_pipe_ctx: EditCtxState::default(), dev_scale_ctx: EditCtxState::default(), dev_offset_ctx: EditCtxState::default(), set_tol_ctx: EditCtxState::default(), set_tol_pct_ctx: EditCtxState::default(), set_scale_ctx: EditCtxState::default(), set_ramp_ctx: EditCtxState::default(), set_trend_ctx: EditCtxState::default(), set_poll_ctx: EditCtxState::default(), settings_tab: 0, device_tab: 0, search: String::new(), device_draft: None, device_draft_for: usize::MAX, device_drafts: Vec::new(), device_feedback: None, enter_save: false, dev_src_popup: None, excel_src_popup: None, excel_src_popup_field: None, excel_src_popup_options: Vec::new(), excel_table_scroll: 0.0, excel_scroll_drag: None, last_excel_scroll_geom: None, serial_table_scroll: 0.0, serial_table_drag: None, last_serial_scroll_geom: None, serial_cand_scroll: 0.0, serial_cand_drag: None, last_serial_cand_scroll_geom: None, serial_page_scroll: 0.0, serial_page_content_h: 0.0, dev_combo_popup: None, set_combo_popup: None, set_combo_field: None, set_combo_options: Vec::new(), serial_draft: None, serial_ports_override: None, safety_draft: None, display_draft: None, excel_draft: None, error: None, error_prompt: None, devices_draft: None, dash_selected: None, device_from_settings: false, diagnostics: Vec::new(), diag_tab: 0, diag_ports: None, diag_ports_at: None, diag_last_refresh: None, diag_refreshed_at: String::new(), diag_summary_override: None, diag_raw_scroll: 0.0, diag_cfg_scroll: 0.0, diag_selected_device: None, diag_tare_waiting: false, diag_tare_confirm: None, diag_link_running: false, diag_link_text: None, diag_link_rx: None, diag_link_scroll: 0.0, diag_report_dir: None, diag_port_pick: std::collections::BTreeMap::new(), diag_port_menu: None, diag_port_active: 0, diag_port_scroll: 0.0, diag_issues_scroll: 0.0, diag_issues_drag: None, diag_tip_hover: None, diag_tip_since: None, diag_devices_scroll: 0.0, diag_devices_drag: None, last_diag_issues_scroll_geom: None, last_diag_devices_scroll_geom: None, diag_ports_scroll: 0.0, diag_ports_drag: None, last_diag_ports_scroll_geom: None, diag_selected_port: None, diag_sel: None, diag_sel_drag: false, diag_ctx: None, settings_apply_requested: false, settings_applied_at: None, settings_restart_pending_apply: false } }
}

impl DialogState {
    /// Drop every edit-menu state of the device dialog's text fields (显示名称, 单位, five spin boxes).
    pub fn reset_device_edit_ctxs(&mut self) {
        self.dev_label_ctx.reset(); self.dev_unit_ctx.reset();
        self.dev_full_ctx.reset(); self.dev_max_ctx.reset(); self.dev_pipe_ctx.reset(); self.dev_scale_ctx.reset(); self.dev_offset_ctx.reset();
    }
    /// True while any device-dialog text-field menu is open or its closing press release is pending.
    pub fn device_edit_blocked(&self) -> bool {
        self.dev_label_ctx.blocked() || self.dev_unit_ctx.blocked() || self.dev_full_ctx.blocked() || self.dev_max_ctx.blocked()
            || self.dev_pipe_ctx.blocked() || self.dev_scale_ctx.blocked() || self.dev_offset_ctx.blocked()
    }
    /// True while any device-dialog text-field menu is open (Esc guard).
    pub fn device_edit_menu_open(&self) -> bool {
        self.dev_label_ctx.menu.is_some() || self.dev_unit_ctx.menu.is_some() || self.dev_full_ctx.menu.is_some() || self.dev_max_ctx.menu.is_some()
            || self.dev_pipe_ctx.menu.is_some() || self.dev_scale_ctx.menu.is_some() || self.dev_offset_ctx.menu.is_some()
    }
    /// True while any Settings numeric-field QDoubleSpinBox/QSpinBox menu is open or the release of the press that closed
    /// it is still pending (part 196): the settings dialog's own widgets then ignore pointer input (QMenu mouse grab).
    pub fn settings_edit_blocked(&self) -> bool {
        self.set_tol_ctx.blocked() || self.set_tol_pct_ctx.blocked() || self.set_scale_ctx.blocked() || self.set_ramp_ctx.blocked()
            || self.set_trend_ctx.blocked() || self.set_poll_ctx.blocked()
    }
    /// True while any Settings numeric-field menu is open (Esc closes only the menu; Enter belongs to the menu).
    pub fn settings_edit_menu_open(&self) -> bool {
        self.set_tol_ctx.menu.is_some() || self.set_tol_pct_ctx.menu.is_some() || self.set_scale_ctx.menu.is_some() || self.set_ramp_ctx.menu.is_some()
            || self.set_trend_ctx.menu.is_some() || self.set_poll_ctx.menu.is_some()
    }
}

/// Where the Qt spin-box suffix (setSuffix: 「 mm」 / 「 s」 / 「 ms」) is painted inside a numeric field: its x is the
/// text start (field left + 8 px padding) + the number's measured width. `None` while number + suffix would overflow
/// the inner width (field − 8 px left / − 6 px right padding), so the suffix never runs over the border or the text.
/// The suffix is a paint-only decoration (part 189): the bound value, caret, selection, clipboard and spin stepping
/// stay the raw number.
pub fn spin_suffix_pos(rect: Rect, text_w: f32, suffix_w: f32) -> Option<f32> {
    if text_w + suffix_w > rect.width() - 14.0 { return None; }
    Some(rect.left() + 8.0 + text_w)
}
/// Paint a QSpinBox / QDoubleSpinBox suffix (「 mm」 管径, 「 s」 趋势时间窗口, 「 ms」 轮询间隔) after the current text.
/// The suffix galley is placed so it ends on the same baseline as the TextEdit's own digits in this field style
/// (rect.top + 4.25, calibrated by pixel scan), so number and suffix share one baseline. Horizontally it starts at the number's advance width (no TextEdit scrolling:
/// the suffix is hidden when it would not fit).
fn paint_spin_suffix(ui: &Ui, p: &egui::Painter, rect: Rect, text: &str, suffix: &str) {
    if suffix.is_empty() { return; }
    let f = theme::regular(12.5);
    let tw = if text.is_empty() { 0.0 } else { ui.painter().layout_no_wrap(text.to_string(), f.clone(), INK).size().x };
    let g = ui.painter().layout_no_wrap(suffix.to_string(), f.clone(), INK);
    if let Some(x) = spin_suffix_pos(rect, tw, g.size().x) {
        // Calibrated against the TextEdit's own glyph rows in these 28/30 px fields (part 189 kittest pixel scan): the
        // digit caps occupy rect.top+7..15 for both heights; a suffix galley (x-height letters) placed at rect.top+4.25
        // ends on the same baseline row (rect.top+15). So number and suffix sit on one baseline like Qt's spin box.
        let gy = rect.top() + 4.25;
        p.galley(pos2(x, gy), g, INK);
    }
}

/// Text input styled like the reference fields.
fn text_input(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &mut String, id: egui::Id, numeric: bool) -> bool {
    text_input_impl(ui, p, rect, value, id, numeric, "")
}
/// Same field, with a QSpinBox-style trailing suffix painted after the number (「 s」 / 「 ms」 in the settings pages).
fn text_input_suffix(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &mut String, id: egui::Id, numeric: bool, suffix: &str) -> bool {
    text_input_impl(ui, p, rect, value, id, numeric, suffix)
}
fn text_input_impl(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &mut String, id: egui::Id, numeric: bool, suffix: &str) -> bool {
    widgets::rounded(p, rect, 8, SURFACE, Some(FIELD_LINE));
    let mut text = value.clone();
    let inner = Rect::from_min_max(pos2(rect.left() + 8.0, rect.top() + 4.0), pos2(rect.right() - 6.0, rect.bottom() - 4.0));
    let resp = ui.put(inner, egui::TextEdit::singleline(&mut text).id(id).frame(egui::Frame::new().fill(Color32::TRANSPARENT))
        .font(theme::regular(12.5)).text_color(INK).margin(egui::Margin::symmetric(0, 3)));
    if numeric { let filtered: String = text.chars().filter(|c| c.is_ascii_digit() || *c == '.' || *c == '-').collect(); if filtered != text { text = filtered; } }
    paint_spin_suffix(ui, p, rect, &text, suffix);
    let changed = text != *value;
    if changed { *value = text; }
    resp.changed() || changed
}

/// Text input with QLineEdit's standard edit context menu (compact_device_dialog's editable QLineEdit fields:
/// only 显示名称 / label_edit is a plain editable QLineEdit in the Python dialog — the unit field is a read-only
/// QLineEdit and the other fields are QComboBox / QDoubleSpinBox). Same shared EditCtxState helpers as the five
/// search / inline inputs; the menu covers the whole field rect.
/// Part 199: the validation state of a spin box's line-edit text, as probed with PySide6 6.9.3 (see P5-REPORT part 199):
/// `Acceptable(v)` = QValidator::Acceptable — the stored value follows the text (keyboardTracking); `Intermediate` = the
/// text can stay in the line edit but the value does not change (empty, unsigned number below the minimum that more
/// digits could lift into range, incomplete like "7."); `Invalid` = the validator refuses the edit (out of range high,
/// negative for a non-negative range, more fractional digits than `decimals`, letters/exponents, misplaced separators).
///
/// Acceptance mirrors the probes of QDoubleSpinBox/QSpinBox::validate: optional leading +/-, leading zeros, ".5" and "7."
/// accepted, at most `decimals` digits after the point (trailing zeros count: "7.20" is Invalid for decimals=1), value in
/// [min, max]. Grouped fields (满量程 / 最大设定) ignore ',' separators (Qt accepts loose grouping); the special value text
/// (回读容差 「自动」) is Acceptable with value 0.0.
#[derive(Clone, Copy, PartialEq)]
enum SpinTextState { Acceptable(f64), Intermediate, Invalid }
fn spin_text_state(text: &str, bounds: (f64, f64, f64, usize), group: bool, special: &str) -> SpinTextState {
    let (min, max, _step, decimals) = bounds;
    let t = text.trim();
    if !special.is_empty() && t == special { return SpinTextState::Acceptable(0.0); }
    if t.is_empty() { return SpinTextState::Intermediate; }
    let mut body = t;
    let mut neg = false;
    if let Some(r) = body.strip_prefix('+') { body = r; }
    else if let Some(r) = body.strip_prefix('-') { neg = true; body = r; }
    let mut any_digit = false; let mut dots = 0usize; let mut frac_digits = 0usize;
    for c in body.chars() {
        match c {
            '0'..='9' => { any_digit = true; if dots > 0 { frac_digits += 1; } }
            '.' => { dots += 1; if dots > 1 { return SpinTextState::Invalid; } }
            ',' if group => {}
            _ => return SpinTextState::Invalid,
        }
    }
    // QSpinBox (decimals 0) has no decimal point at all: Qt's validator rejects "120." and "60.0" alike
    if dots > 0 && decimals == 0 { return SpinTextState::Invalid; }
    if !any_digit { return if body.is_empty() || body == "." { SpinTextState::Intermediate } else { SpinTextState::Invalid }; }
    if frac_digits > decimals { return SpinTextState::Invalid; }
    let clean: String = body.chars().filter(|c| *c != ',').collect();
    let (int_part, frac_part) = match clean.split_once('.') { Some((a, b)) => (a, Some(b)), None => (clean.as_str(), None) };
    let mut norm = String::new(); if neg { norm.push('-'); }
    norm.push_str(if int_part.is_empty() { "0" } else { int_part });
    if let Some(fr) = frac_part { norm.push('.'); norm.push_str(if fr.is_empty() { "0" } else { fr }); }
    let v: f64 = match norm.parse::<f64>() { Ok(v) if v.is_finite() => v, _ => return SpinTextState::Invalid };
    let v = if v == 0.0 { 0.0 } else { v };
    if v < min {
        // below the minimum: Qt keeps an unsigned number as Intermediate ("5" in 20..300, "99" in 100..10000, "0" in
        // 0.1..50 can still grow into range); a negative number is Invalid for a non-negative range
        return if neg { SpinTextState::Invalid } else { SpinTextState::Intermediate };
    }
    if v > max { return SpinTextState::Invalid; }
    SpinTextState::Acceptable(v)
}
#[allow(clippy::too_many_arguments)]
fn text_input_ctx(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &mut String, id: egui::Id, st: &mut EditCtxState, clipboard_has_text: &mut bool, clipboard_override: Option<&str>, others_blocking: bool, numeric: bool, spin_bounds: Option<(f64, f64, f64, usize)>, suffix: &str, group: bool, special: &str, blur_format: bool) -> bool {
    widgets::rounded(p, rect, 8, SURFACE, Some(FIELD_LINE));
    let mut text = value.clone();
    let inner = Rect::from_min_max(pos2(rect.left() + 8.0, rect.top() + 4.0), pos2(rect.right() - 6.0, rect.bottom() - 4.0));
    // Spin fields that reformat on blur: the grouped ones (满量程 / 最大设定, part 190), fields with a Qt special
    // value text (回读容差 「自动」, part 193) and the decimal QDoubleSpinBoxes that opt in with blur_format (设置页
    // 实际/设定容差, 缩放倍数, 设定值渐变时间, part 194). Remember whether the field was focused last frame so that
    // losing focus to another widget reformats the text like QDoubleSpinBox::editingFinished (fixed decimals [+ group
    // separators]). The right-click menu surrenders the TextEdit focus while it is open; still editing, not a blur.
    let focused_now = ui.memory(|m| m.has_focus(id));
    let spin_field = spin_bounds.is_some();
    let _ = blur_format; // part 199: every spin field (decimals / grouped / integer QSpinBox) interprets its text now; the flag stays for call-site stability
    // Part 199: QAbstractSpinBox::interpretText with the validator + keyboardTracking model probed on PySide6 6.9.3
    // (P5-REPORT part 199) replaces the parts 194/195/197/198 re-format/clamp-on-blur-and-Enter: Acceptable text is
    // formatted with the field's decimals (+ group separators; 0 → special value text); non-Acceptable text reverts to
    // the stored value formatted — Qt reverts typed out-of-range text, it does NOT clamp it to the limit. While focused
    // Acceptable text updates the stored value (keyboardTracking), Intermediate text stays visible, Invalid edits are
    // refused (text restored) as QLineEdit's validator would. Applies to focus loss (editingFinished) and to Return/Enter
    // in the field (QAbstractSpinBox::keyPressEvent), before the default 保存 that the same Enter presses reads the draft.
    // An open context menu keeps Enter for itself; menu-open frames are still 'editing', not a blur.
    let blurred = spin_field && st.last_focused && !focused_now && st.menu.is_none();
    let gained = focused_now && !st.last_focused;
    st.last_focused = focused_now || st.menu.is_some();
    let enter_interpret = spin_field && focused_now && st.menu.is_none()
        && ui.ctx().input(|i| i.key_pressed(egui::Key::Enter));
    clipboard_mirror_scan(ui, clipboard_has_text);
    // menu kind of this field: plain editable QLineEdit, read-only (handled elsewhere) or QDoubleSpinBox
    st.read_only = false;
    match spin_bounds {
        Some((min, max, step, decimals)) => {
            // Part 199: sync the stored value from the draft text: Acceptable text (from_cfg drafts are) sets it; a
            // programmatic non-Acceptable draft with no stored value yet falls back to a clamped parse.
            let state0 = spin_text_state(&text, (min, max, step, decimals), group, special);
            if let SpinTextState::Acceptable(v) = state0 { st.spin_value = Some(v); }
            else if st.spin_value.is_none() {
                let v = strip_group_separators(text.trim()).parse::<f64>().ok().filter(|v| v.is_finite()).map(|v| v.clamp(min, max)).unwrap_or(min);
                st.spin_value = Some(v);
            }
            if gained { st.spin_last_text = Some(text.clone()); }
            st.spin = true;
            // the menu's Step items work on the stored value (QAbstractSpinBox stepBy uses value(), not the typed text)
            st.spin_spec = Some(SpinSpec { value: st.spin_value.unwrap_or(f64::NAN), min, max, step, decimals });
        }
        None => { st.spin = false; st.spin_spec = None; }
    }
    let fr = edit_ctx_before_text(ui, st, id, rect, &mut text, clipboard_has_text, clipboard_override, others_blocking);
    let resp = ui.put(inner, egui::TextEdit::singleline(&mut text).id(id).frame(egui::Frame::new().fill(Color32::TRANSPARENT))
        .font(theme::regular(12.5)).text_color(INK).margin(egui::Margin::symmetric(0, 3)));
    let (_, grouped_field) = match spin_bounds { Some((_, _, _, d)) => (d, group), None => (0, group) };
    // the special value text is kept verbatim while the field shows exactly it; any typed character goes through the
    // numeric filter (so typing a digit over 「自动」 leaves just the digit).
    if numeric { let filtered: String = if !special.is_empty() && text == special { text.clone() } else { text.chars().filter(|c| c.is_ascii_digit() || *c == '.' || *c == '-' || (group && *c == ',')).collect() }; if filtered != text { text = filtered; } }
    // spin box Step up / Step down: value ± singleStep clamped to [min, max], formatted with the field's decimals; a
    // grouped field (满量程 / 最大设定) then gets its thousands separators ("1235.500" → "1,235.500"); caret moves to
    // the end. The suffix (「 mm」 etc.) is painted after the text, never part of it.
    let mut pending_cursor = fr.pending_cursor;
    // Part 199: keyboardTracking + validator while editing. Acceptable text updates the stored value; Invalid text is
    // refused (the text from the previous focused frame returns, like QLineEdit rejecting a keystroke the spin-box
    // validator calls Invalid); Intermediate text stays visible and leaves the stored value alone.
    if let Some((min, max, step, decimals)) = spin_bounds {
        let mut state = spin_text_state(&text, (min, max, step, decimals), group, special);
        if matches!(state, SpinTextState::Invalid) {
            if let Some(prev) = st.spin_last_text.clone() { text = prev; pending_cursor = None; }
            state = spin_text_state(&text, (min, max, step, decimals), group, special);
        }
        if let SpinTextState::Acceptable(v) = state { st.spin_value = Some(v); }
        if focused_now || st.menu.is_some() { st.spin_last_text = Some(text.clone()); }
    }
    let mut stepped = false;
    if let Some(up) = fr.step {
        if let Some(spec) = st.spin_spec.clone() {
            if spec.value.is_finite() {
                let raw_text = spec.stepped_text(up);
                let new_text = if grouped_field { group_decimal_text(&raw_text) } else { raw_text };
                let new_text = if !special.is_empty() && new_text.parse::<f64>().map(|v| v == 0.0).unwrap_or(false) { special.to_string() } else { new_text };
                if new_text != text {
                    text = new_text;
                    stepped = true;
                    let n = text.chars().count();
                    pending_cursor = Some(egui::text_selection::CCursorRange::one(egui::text::CCursor::new(n)));
                    if let Some((min, max, step, decimals)) = spin_bounds {
                        if let SpinTextState::Acceptable(v) = spin_text_state(&text, (min, max, step, decimals), group, special) { st.spin_value = Some(v); }
                        st.spin_last_text = Some(text.clone());
                    }
                }
            }
        }
    }
    // editingFinished (blur to another widget) or Return/Enter in the focused field: QAbstractSpinBox::interpretText
    // with the probed PySide6 6.9.3 semantics (part 199). Acceptable text → the value is formatted with the field's
    // decimals (grouped fields get thousands separators; 0 shows the special value text 「自动」). Intermediate/Invalid
    // text → the text reverts to the stored (last accepted) value formatted. Qt reverts typed out-of-range text to the
    // previous value; it does NOT clamp it to the limit and does NOT leave it for a later validation error.
    if blurred || enter_interpret {
        if let Some((min, max, step, decimals)) = spin_bounds {
            let shown = match spin_text_state(&text, (min, max, step, decimals), group, special) {
                SpinTextState::Acceptable(v) => Some(v),
                _ => st.spin_value,
            };
            if let Some(v) = shown {
                let formatted = if group { group_decimal_text(&format!("{:.*}", decimals, v)) } else { format!("{:.*}", decimals, v) };
                let formatted = if !special.is_empty() && v == 0.0 { special.to_string() } else { formatted };
                if formatted != text { text = formatted; pending_cursor = None; }
                if focused_now { st.spin_last_text = Some(text.clone()); }
            }
        }
    }
    paint_spin_suffix(ui, p, rect, &text, suffix);
    edit_ctx_after_text_input(ui, st, id, rect, &text, pending_cursor, fr.refocus);
    edit_ctx_paint(ui, st, id, &text, *clipboard_has_text);
    let changed = text != *value;
    if changed { *value = text.clone(); }
    // the swallowed press is over once the primary button is up and its release frame has passed (the dialog
    // widgets gate on the blocked() value captured at the top of their paint function for this whole frame)
    let (pd, pr) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
    if st.swallow_click && !pd && !pr { st.swallow_click = false; }
    resp.changed() || stepped || changed
}

/// Numeric field with the QDoubleSpinBox context menu (160×291, Step up / Step down): bounds = (min, max, step,
/// decimals) as configured in compact_device_dialog (_MEASURE full_scale/max_setpoint 0..1e9 decimals 3, pipe
/// 0..1000 decimals 2; source scale/offset −1e9..1e9 decimals 6; singleStep default 1.0). `suffix` is the painted
/// QDoubleSpinBox suffix (_MEASURE 91–92 管径 setSuffix(" mm"); the other spins have none). `group` = the field shows
/// QDoubleSpinBox group separators (_MEASURE 89–90 满量程 / 最大设定 setGroupSeparatorShown(True), part 190).
/// `special` = Qt special value text (none of the device spins use it). All device spins re-format on blur (part 195).
#[allow(clippy::too_many_arguments)]
fn spin_input_ctx(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &mut String, id: egui::Id, st: &mut EditCtxState, bounds: (f64, f64, f64, usize), clipboard_has_text: &mut bool, clipboard_override: Option<&str>, others_blocking: bool, suffix: &str, group: bool, special: &str) -> bool {
    // Part 195: the spin fields also re-format on blur (QDoubleSpinBox::editingFinished) — pipe "12.5" → "12.50"
    // (2 decimals), scale/offset "1.5" → "1.500000" (6 decimals); the grouped fields already did (part 190).
    text_input_ctx(ui, p, rect, value, id, st, clipboard_has_text, clipboard_override, others_blocking, true, Some(bounds), suffix, group, special, true)
}

/// Read-only text field with the read-only QLineEdit's context menu (DeviceConfigDialog's 单位 field is a
/// QLineEdit with setReadOnly(True) and Qt.NoFocus: PySide6 offscreen probe → menu 160×77 with only
/// "&Copy\tCtrl+C" (enabled with a non-empty selection) + separator + "Select All\tCtrl+A" (enabled when there is
/// text and the selection is not the whole text); no caret, focusPolicy NoFocus). The value cannot be typed into:
/// no TextEdit is drawn; the selection set by the menu (Select All) is painted as the #2F6FED block with white
/// glyphs (palette Highlight / HighlightedText) and kept in the field's TextEditState, so Copy copies it.
#[allow(clippy::too_many_arguments)]
fn readonly_text_input_ctx(ui: &mut Ui, p: &egui::Painter, rect: Rect, value: &str, id: egui::Id, st: &mut EditCtxState, clipboard_has_text: &mut bool, clipboard_override: Option<&str>, others_blocking: bool) {
    widgets::rounded(p, rect, 8, SURFACE, Some(FIELD_LINE));
    st.read_only = true;
    let mut text = value.to_string();
    clipboard_mirror_scan(ui, clipboard_has_text);
    let fr = edit_ctx_before_text(ui, st, id, rect, &mut text, clipboard_has_text, clipboard_override, others_blocking);
    // paint the value (the field has no caret / no typing): optional #2F6FED selection from the stored range
    let ts = egui::widgets::text_edit::TextEditState::load(ui.ctx(), id).unwrap_or_default();
    let n = text.chars().count();
    let (lo, hi) = ts.cursor.char_range().map(|r| { let r = r.as_sorted_char_range(); (r.start.0.min(n), r.end.0.min(n)) }).unwrap_or((0, 0));
    let f = theme::regular(12.5);
    let tx = rect.left() + 10.0;
    let cy = rect.center().y;
    if lo < hi {
        let prefix: String = text.chars().take(lo).collect();
        let mid: String = text.chars().skip(lo).take(hi - lo).collect();
        let suffix: String = text.chars().skip(hi).collect();
        let wpre = if prefix.is_empty() { 0.0 } else { widgets::text_width(ui, &prefix, &f) };
        let wmid = widgets::text_width(ui, &mid, &f);
        if !prefix.is_empty() { widgets::text(p, pos2(tx, cy), Align2::LEFT_CENTER, &prefix, f.clone(), INK); }
        let sel = Rect::from_min_size(pos2(tx + wpre, cy - 8.0), vec2(wmid.max(3.0), 16.0));
        p.rect_filled(sel, CornerRadius::same(2), Color32::from_rgb(0x2F, 0x6F, 0xED));
        widgets::text(p, pos2(tx + wpre, cy), Align2::LEFT_CENTER, &mid, f.clone(), Color32::WHITE);
        if !suffix.is_empty() { widgets::text(p, pos2(tx + wpre + wmid, cy), Align2::LEFT_CENTER, &suffix, f.clone(), INK); }
    } else if text.is_empty() {
        // Qt placeholder "—" (placeholderText of the ro field)
        widgets::text(p, pos2(tx, cy), Align2::LEFT_CENTER, "—", f, MUTED);
    } else {
        widgets::text(p, pos2(tx, cy), Align2::LEFT_CENTER, &text, f, INK);
    }
    edit_ctx_after_text_input(ui, st, id, rect, &text, fr.pending_cursor, fr.refocus);
    edit_ctx_paint(ui, st, id, &text, *clipboard_has_text);
    let (pd, pr) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
    if st.swallow_click && !pd && !pr { st.swallow_click = false; }
}

const RED_DOT: Color32 = Color32::from_rgb(0xF0, 0x4F, 0x45);
const FIELD_LINE: Color32 = Color32::from_rgb(0xD5, 0xDC, 0xE6);

fn card(p: &egui::Painter, rect: Rect) {
    widgets::rounded(p, rect, 10, SURFACE, Some(CARD_LINE));
}

fn header(ui: &Ui, p: &egui::Painter, rect: Rect, title: &str) -> bool {
    let cy = rect.top() + 28.0;
    p.circle_filled(pos2(rect.left() + 22.0, cy), 5.0, RED_DOT);
    let dot = Rect::from_center_size(pos2(rect.left() + 22.0, cy), vec2(18.0, 18.0));
    let resp = ui.interact(dot, ui.id().with(("dlg_dot", title)), Sense::click());
    if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    widgets::text(p, pos2(rect.left() + 38.0, cy), Align2::LEFT_CENTER, title, theme::semibold(13.5), INK);
    resp.clicked()
}

/// Roles of the dialog buttons (theme.py DIALOG_BUTTON_QSS: QPushButton / QPushButton#primary).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum ButtonKind { Ordinary, Primary }

/// Colours (fill, border, text) of one dialog button in the Qt stylesheet states:
///   QPushButton:hover { background:#F2F4F7; border-color:#B8C4D3; color:#344054; }
///   QPushButton:pressed { background:#E9EEF5; border-color:#B8C4D3; color:#101828; }
///   QPushButton:disabled { color:#98A2B3; background:#F9FAFB; border-color:#E4E7EC; }
///   QPushButton#primary { background:#316CF4; border-color:#316CF4; color:#FFFFFF; }
///   QPushButton#primary:hover { background:#245FD8; border-color:#245FD8; }
///   QPushButton#primary:pressed { background:#1D4ED8; border-color:#1D4ED8; }
/// The idle ordinary button keeps this app's FIELD_LINE border and INK label (the colours the
/// dialog fields already use); hover / pressed / disabled follow the stylesheet verbatim.
pub fn button_palette(kind: ButtonKind, hovered: bool, pressed: bool, enabled: bool) -> (Color32, Color32, Color32) {
    if !enabled { return (Color32::from_rgb(0xF9, 0xFA, 0xFB), Color32::from_rgb(0xE4, 0xE7, 0xEC), Color32::from_rgb(0x98, 0xA2, 0xB3)); }
    match kind {
        ButtonKind::Primary => {
            if pressed { (Color32::from_rgb(0x1D, 0x4E, 0xD8), Color32::from_rgb(0x1D, 0x4E, 0xD8), Color32::WHITE) }
            else if hovered { (Color32::from_rgb(0x24, 0x5F, 0xD8), Color32::from_rgb(0x24, 0x5F, 0xD8), Color32::WHITE) }
            else { (ACCENT, ACCENT, Color32::WHITE) }
        }
        ButtonKind::Ordinary => {
            if pressed { (Color32::from_rgb(0xE9, 0xEE, 0xF5), Color32::from_rgb(0xB8, 0xC4, 0xD3), Color32::from_rgb(0x10, 0x18, 0x28)) }
            else if hovered { (Color32::from_rgb(0xF2, 0xF4, 0xF7), Color32::from_rgb(0xB8, 0xC4, 0xD3), Color32::from_rgb(0x34, 0x40, 0x54)) }
            else { (SURFACE, FIELD_LINE, INK) }
        }
    }
}

fn ghost(ui: &Ui, p: &egui::Painter, rect: Rect, label: &str, enabled: bool, id: egui::Id) -> bool {
    let resp = ui.interact(rect, id, Sense::click());
    let hovered = resp.hovered() && enabled;
    let pressed = resp.is_pointer_button_down_on() && enabled;
    if hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let (fill, border, color) = button_palette(ButtonKind::Ordinary, hovered, pressed, enabled);
    widgets::rounded(p, rect, 8, fill, Some(border));
    widgets::text(p, rect.center(), Align2::CENTER_CENTER, label, theme::regular(12.5), color);
    resp.clicked() && enabled
}

fn primary(ui: &Ui, p: &egui::Painter, rect: Rect, label: &str, id: egui::Id) -> bool {
    let resp = ui.interact(rect, id, Sense::click());
    let hovered = resp.hovered();
    let pressed = resp.is_pointer_button_down_on();
    if hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let (fill, border, color) = button_palette(ButtonKind::Primary, hovered, pressed, true);
    widgets::rounded(p, rect, 8, fill, Some(border));
    widgets::text(p, rect.center(), Align2::CENTER_CENTER, label, theme::medium(12.5), color);
    resp.clicked()
}


fn wrapped(ui: &Ui, text: &str, font: &egui::FontId, max_w: f32) -> Vec<String> {
    let mut lines: Vec<String> = Vec::new();
    let mut current = String::new();
    for ch in text.chars() {
        if ch == '\n' {
            lines.push(std::mem::take(&mut current));
            continue;
        }
        let candidate = format!("{current}{ch}");
        if !current.is_empty() && widgets::text_width(ui, &candidate, font) > max_w {
            lines.push(std::mem::take(&mut current));
        }
        current.push(ch);
    }
    if !current.is_empty() { lines.push(current); }
    lines
}

/// Paint one dialog inside rect. Returns an action for the caller to apply.
pub fn paint(ui: &mut Ui, rect: Rect, state: &UiState, dialog: Dialog, dstate: &mut DialogState, mark: Option<&TextureHandle>, clipboard_has_text: &mut bool, clipboard_override: Option<&str>) -> Option<DialogResult> {
    let p = ui.painter_at(rect);
    p.rect_filled(rect, CornerRadius::same(12), BG);
    p.rect_stroke(rect, CornerRadius::same(12), Stroke::new(1.0, LINE), egui::StrokeKind::Inside);
    match dialog {
        Dialog::Help => paint_help(ui, rect, &p, dstate, clipboard_has_text, clipboard_override),
        Dialog::About => paint_about(ui, rect, &p, mark),
        Dialog::Settings => paint_settings(ui, rect, &p, state, dstate),
        Dialog::Device(i) => paint_device(ui, rect, &p, state, dstate, i, clipboard_has_text, clipboard_override),
        Dialog::Diagnostics => paint_diagnostics(ui, rect, &p, state, dstate),
        Dialog::Scan => None, // painted by main_view through ui::scan_dialog (needs its own worker state)
        Dialog::Import => None, // painted by main_view through ui::import_dialog (needs its own preview state)
        Dialog::ExitConfirm => paint_exit_confirm(ui, rect, &p, state),
        Dialog::None => None,
    }
}

/// main_window.closeEvent's ExitConfirmDialog (dialogs.py): title 确认退出？ (16 px bold #101828); note by device zero
/// state (unzeroed → 检测到设备仍有未归零的设定值。[+ reason when auto-zero is unavailable]; zero → 所有在线设备当前设定值为 0。;
/// unknown → 设备状态未知（未连接或无在线设备），无法确认是否已归零。; 11 px #667085 wrapped); buttons in the
/// order 取消 / 确认退出 (primary) / 自动归零并退出 (danger, only when unzeroed and can_zero).
fn paint_exit_confirm(ui: &mut Ui, rect: Rect, p: &egui::Painter, state: &UiState) -> Option<DialogResult> {
    if header(ui, p, rect, "退出确认") { return Some(DialogResult::ExitCancel); }
    let zero_state = state.device_zero_state();
    let can_zero = zero_state == "unzeroed" && !state.read_only && state.connected && state.engine.is_some();
    let reason = if state.read_only { "当前为只读模式，无法自动归零。" } else { "设备未连接，无法自动归零。" };
    let note = match zero_state {
        "unzeroed" => { let mut s = "检测到设备仍有未归零的设定值。".to_string(); if !can_zero && !reason.is_empty() { s.push_str(reason); } s }
        "zero" => "所有在线设备当前设定值为 0。".to_string(),
        _ => "设备状态未知（未连接或无在线设备），无法确认是否已归零。".to_string(),
    };
    let left = rect.left() + 22.0;
    let title_y = rect.top() + 78.0;
    widgets::text(p, pos2(left, title_y), Align2::LEFT_CENTER, "确认退出？", theme::semibold(16.0), Color32::from_rgb(0x10, 0x18, 0x28));
    let nf = theme::regular(11.0);
    let lines = wrapped(ui, &note, &nf, rect.width() - 44.0);
    let mut ny = title_y + 28.0;
    for line in lines.iter() {
        widgets::text(p, pos2(left, ny), Align2::LEFT_CENTER, line, nf.clone(), Color32::from_rgb(0x66, 0x70, 0x85));
        ny += 17.0;
    }
    // buttons right aligned, 8 px spacing, order 取消 / 确认退出 / [自动归零并退出]
    let bh = 32.0; let by = rect.bottom() - 18.0 - bh;
    let bf = theme::regular(12.5);
    let width_of = |s: &str| widgets::text_width(ui, s, &bf) + 30.0;
    let w_zero = width_of("自动归零并退出"); let w_confirm = width_of("确认退出"); let w_cancel = width_of("取消");
    let mut bx = rect.right() - 22.0;
    let mut result: Option<DialogResult> = None;
    if zero_state == "unzeroed" && can_zero {
        let r = Rect::from_min_size(pos2(bx - w_zero, by), vec2(w_zero, bh));
        let resp = ui.interact(r, ui.id().with("exit_zero_btn"), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let base = Color32::from_rgb(0xD9, 0x2D, 0x20);
        let fill = if resp.is_pointer_button_down_on() { Color32::from_rgb(0xB4, 0x23, 0x18) } else if resp.hovered() { Color32::from_rgb(0xC8, 0x25, 0x1B) } else { base };
        widgets::rounded(p, r, 8, fill, Some(fill));
        widgets::text(p, r.center(), Align2::CENTER_CENTER, "自动归零并退出", theme::medium(12.5), Color32::WHITE);
        if resp.clicked() { result = Some(DialogResult::ExitZero); }
        bx -= w_zero + 8.0;
    }
    let r2 = Rect::from_min_size(pos2(bx - w_confirm, by), vec2(w_confirm, bh));
    if primary(ui, p, r2, "确认退出", ui.id().with("exit_confirm_btn")) { result = Some(DialogResult::ExitConfirm); }
    bx -= w_confirm + 8.0;
    let r3 = Rect::from_min_size(pos2(bx - w_cancel, by), vec2(w_cancel, bh));
    if ghost(ui, p, r3, "取消", true, ui.id().with("exit_cancel_btn")) { result = Some(DialogResult::ExitCancel); }
    result
}

/// System ports for the diagnostics dialog (Python list_serial_port_info()): `device` is the COM name — analyze()
/// and propose_port_fix() compare it with the configured port — `description` is the USB product / manufacturer.
pub(crate) fn diagnostics_system_ports() -> Vec<alicat_core::diagnostics::SystemPortInfo> {
    alicat_core::transport::list_serial_port_info().into_iter().map(|info| alicat_core::diagnostics::SystemPortInfo {
        device: info.device.clone(),
        description: info.description.clone(),
        vid: info.vid.map(|v| format!("{v:04X}")).unwrap_or_default(),
        pid: info.pid.map(|v| format!("{v:04X}")).unwrap_or_default(),
        serial_number: info.serial_number.clone(),
    }).collect()
}

/// Python DiagnosticsDialog._fmt: None → — else a fixed-point number.
fn diag_fmt(value: Option<f64>, digits: usize) -> String {
    match value { None => "—".to_string(), Some(v) => format!("{:.*}", digits, v) }
}

/// Severity chip label (错误 / 警告 / 提示) used by the issues cards and the text report.
pub(crate) fn diag_severity_label(level: &str) -> &'static str { diag_severity_style(level).0 }

/// Python SEVERITY_STYLE: (chip label, colour, tint).
fn diag_severity_style(level: &str) -> (&'static str, Color32, Color32) {
    use alicat_core::diagnostics::{SEVERITY_ERROR, SEVERITY_WARN};
    if level == SEVERITY_ERROR { ("错误", Color32::from_rgb(0xF0, 0x44, 0x38), Color32::from_rgb(0xFE, 0xF3, 0xF2)) }
    else if level == SEVERITY_WARN { ("警告", Color32::from_rgb(0xF7, 0x90, 0x09), Color32::from_rgb(0xFF, 0xF6, 0xED)) }
    else { ("提示", Color32::from_rgb(0x31, 0x6C, 0xF4), Color32::from_rgb(0xEF, 0xF4, 0xFF)) }
}

/// Diagnostics 设备 page rows, one (values, tooltip) per snapshot (Python DiagnosticsDialog._device_row).
pub(crate) fn diagnostics_device_rows(state: &UiState) -> Vec<(Vec<String>, String)> {
    use alicat_core::protocol::gas_matches;
    use alicat_core::view_state::deviation_pct;
    state.snapshots.iter().map(|snap| {
        let device = state.cfg.devices.iter().find(|d| d.id == snap.device_id && d.enabled);
        let mismatch = device.map(|d| !snap.gas.is_empty() && !d.gas.is_empty() && !gas_matches(&d.gas, &snap.gas)).unwrap_or(false);
        let gas = if mismatch { format!("{} → {}", device.map(|d| d.gas.as_str()).unwrap_or(""), snap.gas) }
            else if !snap.gas.is_empty() { snap.gas.clone() }
            else if let Some(d) = device { d.gas.clone() }
            else { "—".to_string() };
        let deviation = device.and_then(|d| deviation_pct(d, Some(snap))).map(|v| format!("{v:.2}")).unwrap_or_else(|| "—".to_string());
        let mut status = if snap.status.is_empty() { "—".to_string() } else { snap.status.join(", ") };
        if !snap.error.is_empty() { status.push_str(" / "); status.push_str(&snap.error); }
        let latency = match snap.latency_ms { Some(v) if v != 0.0 => format!("{v:.0}"), _ => "—".to_string() };
        let label = device.map(|d| if d.label.is_empty() { d.id.clone() } else { d.label.clone() }).unwrap_or_else(|| snap.device_id.clone());
        let values = vec![
            label.clone(), snap.unit_id.clone(), if snap.online { "在线".to_string() } else { "离线".to_string() }, gas,
            diag_fmt(snap.setpoint, 3), diag_fmt(snap.mass_flow, 3), deviation, latency, status,
        ];
        let port_label = match device {
            None => "—".to_string(),
            Some(d) => state.cfg.ports.iter().find(|p| p.id == d.port_id).map(|p| {
                let pn = p.port.trim();
                if !pn.is_empty() { pn.to_string() } else if !p.id.is_empty() { p.id.clone() } else { "—".to_string() }
            }).unwrap_or_else(|| if d.port_id.is_empty() { "—".to_string() } else { d.port_id.clone() }),
        };
        let tooltip = format!(
            "设备 {} · Unit {} · 串口 {}\n体积流量 {} · 压力 {} · 温度 {}\n重试 {} 次 · 固件 {}\n{}",
            snap.device_id, snap.unit_id, port_label,
            diag_fmt(snap.volumetric_flow, 3), diag_fmt(snap.pressure, 2), diag_fmt(snap.temperature, 1),
            snap.retry_count, if snap.firmware.is_empty() { "—" } else { snap.firmware.as_str() }, snap.raw);
        (values, tooltip)
    }).collect()
}

/// Python DiagnosticsDialog._log_tail(): the raw frame log path and the last 40 000 bytes of raw_serial.log; without a
/// session → 本次运行没有日志目录。; without a file → 尚未产生通信原帧。 + the session directory.
pub(crate) fn diagnostics_raw_text(state: &UiState) -> String {
    let Some(logger) = state.logger.as_ref() else { return "本次运行没有日志目录。".to_string(); };
    let path = logger.raw_path();
    if !path.exists() { return format!("尚未产生通信原帧。\n{}", logger.dir.display()); }
    use std::io::{Read, Seek, SeekFrom};
    let mut data = String::new();
    if let Ok(mut f) = std::fs::File::open(path) {
        let len = f.metadata().map(|m| m.len()).unwrap_or(0);
        let _ = f.seek(SeekFrom::Start(len.saturating_sub(40_000)));
        let mut buf = Vec::new();
        let _ = f.read_to_end(&mut buf);
        data = String::from_utf8_lossy(&buf).to_string();
    }
    let body = if data.is_empty() { "尚未产生通信原帧。".to_string() } else { data };
    format!("{}\n\n{}", path.display(), body)
}

/// Python config_as_json(cfg): json.dumps(asdict(cfg), ensure_ascii=False, indent=2).
pub(crate) fn diagnostics_config_text(state: &UiState) -> String {
    serde_json::to_string_pretty(&state.cfg).unwrap_or_default()
}

/// Python diagnostics_dialog.format_link_report(payload): the plain-text 链路自检 report a person can act on.
pub(crate) fn format_link_report(payload: &serde_json::Value) -> String {
    let text_of = |v: Option<&serde_json::Value>| -> String { v.and_then(|x| x.as_str()).unwrap_or("").to_string() };
    let mut lines: Vec<String> = Vec::new();
    for port in payload.get("ports").and_then(|v| v.as_array()).cloned().unwrap_or_default() {
        let resolved = text_of(port.get("resolved"));
        lines.push(format!("{}（{}）", text_of(port.get("port_id")), if resolved.is_empty() { "未解析".to_string() } else { resolved }));
        let adapter = text_of(port.get("adapter"));
        if !adapter.is_empty() { lines.push(format!("  适配器：{adapter}")); }
        let error = text_of(port.get("error"));
        if !error.is_empty() { lines.push(format!("  打开失败：{error}")); }
        lines.push(format!("  结论：{}", text_of(port.get("verdict"))));
        let listen_bytes = port.get("listen_bytes").and_then(|v| v.as_u64()).unwrap_or(0);
        let listen_hex = text_of(port.get("listen_hex"));
        let mut line = format!("  被动监听：{listen_bytes} 字节");
        if !listen_hex.is_empty() { line.push_str(&format!("  [{listen_hex}]")); }
        lines.push(line);
        for poll in port.get("polls").and_then(|v| v.as_array()).cloned().unwrap_or_default() {
            let ms_value = poll.get("ms").and_then(|v| v.as_f64()).filter(|m| *m != 0.0);
            let ms = match ms_value { Some(m) => format!("{} ms", if m.fract() == 0.0 { format!("{m:.1}") } else { format!("{m}") }), None => "无应答".to_string() };
            let hex = text_of(poll.get("hex"));
            let mut detail = if !hex.is_empty() { format!("  [{hex}]") } else { String::new() };
            let poll_error = text_of(poll.get("error"));
            if !poll_error.is_empty() { detail = format!("  错误：{poll_error}"); }
            lines.push(format!("    Unit {}：{} 字节，{}{}", text_of(poll.get("unit")), poll.get("bytes").and_then(|v| v.as_u64()).unwrap_or(0), ms, detail));
        }
        lines.push(String::new());
    }
    if !payload.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) {
        lines.push("没有任何设备应答。适配器在、串口能打开、但收不到字节，问题在适配器之后：仪表电源、或仪表侧的串口线。".to_string());
    }
    lines.join("\n").trim().to_string()
}

/// Selected text of one diagnostics pane from its character selection (normalised anchor/focus, clamped to the
/// current text). Lines are joined with '\n' (what QPlainTextEdit puts on the clipboard); an empty result means there
/// is nothing to copy.
pub(crate) fn diag_sel_text(sel: &DiagTextSel, text: &str) -> String {
    let lines: Vec<&str> = text.lines().collect();
    if lines.is_empty() { return String::new(); }
    let norm_one = |(l, c): (usize, usize)| -> (usize, usize) {
        let li = l.min(lines.len() - 1);
        (li, c.min(lines[li].chars().count()))
    };
    let a = norm_one(sel.anchor);
    let b = norm_one(sel.focus);
    let (a, b) = if a <= b { (a, b) } else { (b, a) };
    if a == b { return String::new(); }
    let mut out = String::new();
    if a.0 == b.0 {
        out.extend(lines[a.0].chars().skip(a.1).take(b.1 - a.1));
    } else {
        out.extend(lines[a.0].chars().skip(a.1));
        for li in (a.0 + 1)..b.0 { out.push('\n'); out.push_str(lines[li]); }
        out.push('\n');
        out.extend(lines[b.0].chars().take(b.1));
    }
    out
}

/// 全选 selection for a pane: from (0,0) to the end of the last line.
fn diag_sel_all(pane: u8, text: &str) -> Option<DiagTextSel> {
    let lines: Vec<&str> = text.lines().collect();
    if lines.is_empty() { return None; }
    let last = lines.len() - 1;
    Some(DiagTextSel { pane, anchor: (0, 0), focus: (last, lines[last].chars().count()) })
}

/// Read-only monospace scrollable text pane (QPlainTextEdit read-only replica for the diagnostics 通信原帧 / 配置 /
/// 链路自检 panes), with Qt TextSelectableByMouse-style character selection: press-drag selects characters across
/// lines (a per-line galley gives exact cursor positions including CJK fallback glyphs), the selection is painted as
/// ACCENT_SOFT bands behind the ink (Qt paints the palette Highlight #308CC6 with white text), Ctrl+C copies it through
/// egui's clipboard output, Ctrl+A selects the whole pane, and the right-click menu offers 复制 (enabled only with a
/// non-empty selection) and 全选. The wheel still scrolls by lines. Long lines are still elided for the ink while the
/// hit-test galley uses the full line, so a drag beyond the elided width can reach characters that are not displayed
/// (documented approximation); dragging does not auto-scroll the pane.
fn diagnostics_text_pane(ui: &mut Ui, p: &egui::Painter, rect: Rect, text: &str, font_size: f32, pane: u8, scroll: &mut f32, dstate: &mut DialogState) {
    widgets::rounded(p, rect, 6, SURFACE, Some(LINE));
    let font = theme::mono(font_size);
    let line_h = 16.0_f32;
    let pad = 10.0_f32;
    let lines: Vec<&str> = text.lines().collect();
    let visible = (((rect.height() - pad * 2.0) / line_h).floor() as usize).max(1);
    let max_scroll = lines.len().saturating_sub(visible) as f32;
    let hovered = ui.input(|i| i.pointer.hover_pos()).map(|pos| rect.contains(pos)).unwrap_or(false);
    if hovered {
        let delta = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if delta != 0.0 { *scroll = (*scroll - delta / line_h).clamp(0.0, max_scroll); }
    }
    *scroll = scroll.clamp(0.0, max_scroll);
    if lines.is_empty() { return; }
    let first = scroll.floor() as usize;
    let frac = *scroll - scroll.floor();
    let text_left = rect.left() + pad;
    let text_top = rect.top() + pad;
    let _resp = ui.interact(rect, ui.id().with(("diag_text_pane", pane)), Sense::click_and_drag());
    if hovered && dstate.diag_ctx.is_none() { ui.ctx().set_cursor_icon(CursorIcon::Text); }
    // the open context menu owns the press that opened / activated / dismissed it: panes ignore pointer presses meanwhile
    let menu_open = dstate.diag_ctx.is_some();
    let press = ui.ctx().input(|i| i.pointer.primary_pressed());
    let primary_down = ui.ctx().input(|i| i.pointer.primary_down());
    let ptr = ui.ctx().pointer_interact_pos().or_else(|| ui.ctx().input(|i| i.pointer.hover_pos()));
    if press && !menu_open && hovered {
        if let Some(pos) = ptr {
            let cur = diag_pane_cursor(p, &lines, &font, pos, text_left, text_top, line_h, first, frac, visible);
            dstate.diag_sel = Some(DiagTextSel { pane, anchor: cur, focus: cur });
            dstate.diag_sel_drag = true;
            dstate.diag_ctx = None;
        }
    }
    if dstate.diag_sel_drag {
        if primary_down {
            if let (Some(pos), Some(sel)) = (ptr, dstate.diag_sel.as_mut()) {
                if sel.pane == pane {
                    sel.focus = diag_pane_cursor(p, &lines, &font, pos, text_left, text_top, line_h, first, frac, visible);
                }
            }
        } else {
            dstate.diag_sel_drag = false;
        }
    }
    let sec_clicked = ui.ctx().input(|i| i.pointer.button_clicked(egui::PointerButton::Secondary));
    if sec_clicked && !menu_open && hovered {
        if let Some(pos) = ui.ctx().pointer_latest_pos() {
            dstate.diag_ctx = Some((pane, pos));
            dstate.diag_sel_drag = false;
        }
    }
    let clip = p.with_clip_rect(rect.shrink(3.0));
    let sel_range: Option<((usize, usize), (usize, usize))> = dstate.diag_sel.filter(|s| s.pane == pane).map(|s| {
        let norm_one = |(l, c): (usize, usize)| { let li = l.min(lines.len() - 1); (li, c.min(lines[li].chars().count())) };
        let a = norm_one(s.anchor);
        let b = norm_one(s.focus);
        if a <= b { (a, b) } else { (b, a) }
    });
    for i in 0..=visible {
        let li = first + i;
        if li >= lines.len() || i as f32 - frac >= visible as f32 { break; }
        let y = text_top + (i as f32 - frac) * line_h;
        if let Some(((a0, ac), (b0, bc))) = sel_range {
            if li >= a0 && li <= b0 && (a0 != b0 || ac != bc) {
                let s_local = if li == a0 { ac } else { 0 };
                let e_local = if li == b0 { bc } else { lines[li].chars().count() };
                if e_local > s_local {
                    let galley = p.layout_no_wrap(lines[li].to_string(), font.clone(), INK);
                    let gy = y + (line_h - galley.size().y) / 2.0;
                    for band in crate::ui::main_view::log_selection_bands(&galley, s_local, e_local) {
                        let br = Rect::from_min_max(pos2(text_left + band.min.x, gy + band.min.y), pos2(text_left + band.max.x, gy + band.max.y));
                        clip.rect_filled(br.intersect(rect.shrink(3.0)), 2.0, ACCENT_SOFT);
                    }
                }
            }
        }
        let elided = widgets::elide(ui, lines[li], &font, rect.width() - pad * 2.0);
        widgets::text(&clip, pos2(text_left, y + line_h * 0.5), Align2::LEFT_CENTER, &elided, font.clone(), INK);
    }
}

/// Maps a pointer position inside a diagnostics text pane to (line, character column) for the current scroll: the
/// line comes from the vertical position clamped to the visible lines; the column from the laid-out full line's
/// galley cursor (accurate for mono ASCII and CJK fallback glyphs alike). x beyond the text end → the line's char count.
fn diag_pane_cursor(p: &egui::Painter, lines: &[&str], font: &egui::FontId, pos: egui::Pos2, text_left: f32, text_top: f32, line_h: f32, first: usize, frac: f32, visible: usize) -> (usize, usize) {
    let idx_f = ((pos.y - text_top) / line_h) + first as f32 + frac;
    let last_visible = (first + visible).min(lines.len() - 1);
    let li = (idx_f.floor() as isize).clamp(first as isize, last_visible as isize) as usize;
    let galley = p.layout_no_wrap(lines[li].to_string(), font.clone(), Color32::BLACK);
    let local = vec2((pos.x - text_left).max(0.0), line_h * 0.5);
    let col = galley.cursor_from_pos(local).index.0.min(lines[li].chars().count());
    (li, col)
}

/// Right-click menu of the read-only diagnostics text panes (QPlainTextEdit's read-only context menu, trimmed to the
/// two applicable actions): a 160×77 white QMenu-style popup at the secondary-click position (kept inside the dialog by
/// log_ctx_menu_rect) with 复制 (enabled only with a non-empty selection) and 全选. 复制 writes the selected text via
/// ctx.copy_text; 全选 selects the whole pane. A primary press or secondary click outside closes it; while open the
/// panes ignore pointer presses so the activating click never starts a selection underneath.
fn paint_diag_text_menu(ui: &mut Ui, p: &egui::Painter, window: Rect, state: &UiState, dstate: &mut DialogState) {
    let Some((pane, pos)) = dstate.diag_ctx else { return; };
    let text = match pane { 0 => diagnostics_raw_text(state), 1 => diagnostics_config_text(state), _ => dstate.diag_link_text.clone().unwrap_or_default() };
    let sel_text = dstate.diag_sel.filter(|s| s.pane == pane).map(|s| diag_sel_text(&s, &text)).unwrap_or_default();
    let has_sel = !sel_text.is_empty();
    let can_all = !text.is_empty();
    let mr = crate::ui::main_view::log_ctx_menu_rect(pos, window);
    p.rect_filled(mr.translate(vec2(0.0, 2.0)), 6.0, Color32::from_rgba_unmultiplied(0x10, 0x18, 0x28, 20));
    widgets::rounded(p, mr, 6, SURFACE, Some(LINE));
    let copy_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 6.0), vec2(mr.width() - 12.0, 28.0));
    let all_r = Rect::from_min_size(pos2(mr.left() + 6.0, mr.top() + 43.0), vec2(mr.width() - 12.0, 28.0));
    let sep_y = mr.top() + 38.5;
    p.line_segment([pos2(mr.left() + 6.0, sep_y), pos2(mr.right() - 6.0, sep_y)], Stroke::new(1.0, Color32::from_rgb(0xEA, 0xEC, 0xF0)));
    let f = theme::regular(13.0);
    let mut activate_copy = false;
    let mut activate_all = false;
    for (idx, (r, label, enabled)) in [(copy_r, "复制", has_sel), (all_r, "全选", can_all)].into_iter().enumerate() {
        let resp = ui.interact(r, ui.id().with(("diag_text_menu", idx)), Sense::click());
        if enabled && resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); p.rect_filled(r, 4.0, ACCENT_SOFT); }
        widgets::text(p, pos2(r.left() + 12.0, r.center().y), Align2::LEFT_CENTER, label, f.clone(), if enabled { INK } else { Color32::from_rgb(0x98, 0xA2, 0xB3) });
        if enabled && resp.clicked() { if idx == 0 { activate_copy = true; } else { activate_all = true; } }
    }
    if activate_copy {
        if has_sel { ui.ctx().copy_text(sel_text); }
        dstate.diag_ctx = None;
    } else if activate_all {
        dstate.diag_sel = diag_sel_all(pane, &text);
        dstate.diag_sel_drag = false;
        dstate.diag_ctx = None;
    } else {
        let primary_pressed = ui.ctx().input(|i| i.pointer.primary_pressed());
        let sec_clicked = ui.ctx().input(|i| i.pointer.button_clicked(egui::PointerButton::Secondary));
        let ppos = ui.ctx().pointer_interact_pos().or_else(|| ui.ctx().pointer_latest_pos());
        let inside = ppos.map(|q| mr.contains(q)).unwrap_or(false);
        if (primary_pressed || sec_clicked) && !inside { dstate.diag_ctx = None; }
    }
}

/// Draggable thin scrollbar shared by the diagnostics lists/tables (问题, 设备, 串口) — the same interaction as
/// the log panel and the device-filter dropdown: a 10 px hit strip at the body's right edge (the drawn 4 px bar
/// sits at [track.left(), track.right()] with 2 px on its right), ResizeVertical cursor, press on the thumb grabs
/// it at the pointer offset, press on the track grabs the thumb centre, dragging maps through the free travel with
/// scroll_from_thumb_drag (clamped), releasing clears `drag`, and hover/drag ink deepens. Returns the new offset.
fn diag_scrollbar(ui: &mut Ui, p: &egui::Painter, id: egui::Id, track: Rect, thumb_h: f32, max_scroll: f32, scroll: f32, drag: &mut Option<f32>) -> f32 {
    let body_right = track.right() + 2.0;
    let hit = Rect::from_min_max(pos2(body_right - 10.0, track.top()), pos2(body_right, track.bottom()));
    let resp = ui.interact(hit, id, Sense::click_and_drag());
    if resp.hovered() || resp.is_pointer_button_down_on() { ui.ctx().set_cursor_icon(CursorIcon::ResizeVertical); }
    let mut scroll = scroll.clamp(0.0, max_scroll);
    if resp.is_pointer_button_down_on() {
        if let Some(pos) = resp.interact_pointer_pos() {
            if drag.is_none() && ui.ctx().input(|i| i.pointer.any_pressed()) {
                // fresh press: on the thumb → grab at the pointer offset; on the track → grab the thumb centre
                let top = track.top() + (scroll / max_scroll).clamp(0.0, 1.0) * (track.height() - thumb_h);
                *drag = Some(if pos.y >= top && pos.y <= top + thumb_h { pos.y - top } else { thumb_h / 2.0 });
            } else if let Some(grab) = *drag {
                scroll = crate::ui::main_view::scroll_from_thumb_drag(pos.y, track.top(), track.height(), thumb_h, grab.clamp(0.0, thumb_h), max_scroll);
            }
        }
    } else if drag.is_some() {
        *drag = None;
    }
    let active = resp.hovered() || resp.is_pointer_button_down_on();
    widgets::rounded(p, track, 2, Color32::from_rgba_unmultiplied(0x98, 0xA2, 0xB3, 40), None);
    let t = (scroll / max_scroll).clamp(0.0, 1.0);
    let thumb = Rect::from_min_size(pos2(track.left(), track.top() + t * (track.height() - thumb_h)), vec2(track.width(), thumb_h));
    widgets::rounded(p, thumb, 2, if active { Color32::from_rgb(0x98, 0xA2, 0xB3) } else { Color32::from_rgba_unmultiplied(0x98, 0xA2, 0xB3, 150) }, None);
    scroll
}

/// The 问题 page: the findings cards (same look as the previous simplified diagnostics dialog) inside `body`.
/// The 问题 page: the findings cards inside body. Python puts issues_box (margins 0,8,0,4; spacing 8; every card) in a
/// QScrollArea#issuesScroll; here the cards are painted in a clipped viewport scrolled by the mouse wheel over the body
/// (smooth_scroll_delta, clamped to the content) with a thin scroll indicator when the content is taller than the
/// viewport, and every finding is shown (the old 8-card cap and 另有 N 项未显示 note are gone). Cards whose fix is
/// "port_options" carry a 120 px FlatCombo-style candidate picker (first candidate selected initially, dropdown list of
/// the candidates) and a 改用 action button returning DiagnosticFix("port_options", data with port_fix.new_port = the
/// chosen candidate); other cards keep the fix_hint action button. Action controls are only drawn/interactive while
/// their card is fully inside the viewport; partially visible cards are clipped at the body edges.
fn paint_diag_issues(ui: &mut Ui, p: &egui::Painter, body: Rect, window: Rect, findings: &[alicat_core::diagnostics::Finding], dstate: &mut DialogState) -> Option<DialogResult> {
    let mut fix_action: Option<DialogResult> = None;
    if findings.is_empty() {
        let row = Rect::from_min_size(pos2(body.left(), body.top()), vec2(body.width(), 66.0));
        card(p, row);
        widgets::text(p, pos2(row.left() + 16.0, row.top() + 22.0), Align2::LEFT_CENTER, "没有发现需要处理的问题", theme::semibold(13.0), INK);
        widgets::text(p, pos2(row.left() + 16.0, row.top() + 46.0), Align2::LEFT_CENTER, "连接、端口和配置都通过了当前检查。", theme::regular(12.0), MUTED);
        dstate.diag_issues_drag = None;
        dstate.last_diag_issues_scroll_geom = None;
        return None;
    }
    let top_pad = 8.0_f32;
    let bottom_pad = 4.0_f32;
    let gap = 8.0_f32;
    let card_h = |f: &alicat_core::diagnostics::Finding| if f.detail.is_empty() { 44.0_f32 } else { 66.0_f32 };
    let content_h: f32 = findings.iter().map(|f| card_h(f) + gap).sum::<f32>() - gap + top_pad + bottom_pad;
    let max_scroll = (content_h - body.height()).max(0.0);
    let hovered = ui.input(|i| i.pointer.hover_pos()).map(|pos| body.contains(pos)).unwrap_or(false);
    if hovered {
        let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if dy != 0.0 { dstate.diag_issues_scroll = (dstate.diag_issues_scroll - dy).clamp(0.0, max_scroll); }
    }
    dstate.diag_issues_scroll = dstate.diag_issues_scroll.clamp(0.0, max_scroll);
    let scroll = dstate.diag_issues_scroll;
    let clip = p.with_clip_rect(body);
    // leave 10 px on the right for the scroll indicator when the list overflows
    let content_right = if max_scroll > 0.0 { body.right() - 10.0 } else { body.right() };
    // (key, picker rect, candidates, selected index) of every drawn port_options picker this frame
    let mut pickers: Vec<(String, Rect, Vec<String>, usize)> = Vec::new();
    let mut y = body.top() + top_pad - scroll;
    for (fi, f) in findings.iter().enumerate() {
        let has_detail = !f.detail.is_empty();
        let h = card_h(f);
        if y + h > body.top() && y < body.bottom() {
            let row_fully_visible = y >= body.top() - 0.5 && y + h <= body.bottom() + 0.5;
            let (chip_text, color, tint) = diag_severity_style(&f.severity);
            let row = Rect::from_min_size(pos2(body.left(), y), vec2((content_right - body.left()).max(40.0), h));
            card(&clip, row);
            widgets::rounded(&clip, Rect::from_min_size(row.min, vec2(4.0, row.height())), 2, color, None);
            let chip_w = (chip_text.chars().count() as f32 * 11.0 + 16.0).max(44.0);
            let chip = Rect::from_min_size(pos2(row.left() + 16.0, row.top() + 12.0), vec2(chip_w, 20.0));
            widgets::rounded(&clip, chip, 10, tint, None);
            widgets::text(&clip, chip.center(), Align2::CENTER_CENTER, chip_text, theme::medium(10.5), color);
            let title_x = chip.right() + 10.0;
            // right-side actions: port_options picker + 改用, or the plain fix_hint button
            let is_port_picker = f.fix.as_deref() == Some("port_options");
            let mut action_left = row.right() - 10.0;
            if is_port_picker {
                let candidates: Vec<String> = f.data.get("port_fix").and_then(|v| v.get("candidates")).and_then(|v| v.as_array())
                    .map(|a| a.iter().filter_map(|x| x.as_str().map(|s| s.to_string())).collect()).unwrap_or_default();
                let key = f.data.get("port_fix").and_then(|v| v.get("port_id")).and_then(|v| v.as_str()).map(|s| s.to_string()).unwrap_or_else(|| format!("finding-{fi}"));
                if !candidates.is_empty() {
                    let bf = theme::medium(12.0);
                    let btn_w = widgets::text_width(ui, "改用", &bf) + 24.0;
                    let btn = Rect::from_min_size(pos2(row.right() - 10.0 - btn_w, chip.center().y - 12.0), vec2(btn_w, 24.0));
                    let pick_w = 120.0_f32;
                    let picker = Rect::from_min_size(pos2(btn.left() - 6.0 - pick_w, chip.center().y - 13.0), vec2(pick_w, 26.0));
                    let idx = dstate.diag_port_pick.get(&key).copied().unwrap_or(0).min(candidates.len() - 1);
                    action_left = picker.left();
                    if row_fully_visible {
                        // Python compact_diagnostics._issue_card 328–330: picker = FlatCombo() (now CleanCombo) with the
                        // candidate ports as items — the same field look and shared popup list as the Device dialog combos
                        // (part 188): white field radius 7 with #D0D5DD border (#84ADFF while hovered or open), text at
                        // left+10 elided to width−46, #667085 chevron at right−24; a click on the field toggles the list.
                        let open = dstate.diag_port_menu.as_deref() == Some(key.as_str());
                        let presp = ui.interact(picker, ui.id().with(("diag_port_pick", fi)), Sense::click());
                        let phover = presp.hovered();
                        if phover { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                        paint_clean_combo_field(ui, p, picker, &candidates[idx], phover, open, false);
                        if presp.clicked() {
                            if open {
                                // CleanCombo.mousePressEvent 187–190: a click on the field while the list is open closes it.
                                dstate.diag_port_menu = None;
                            } else {
                                // showPopup 126–129: the list starts on the current row, scrolled into view.
                                let rows = candidates.len().min(COMBO_MAX_ROWS);
                                let scroll = if idx >= rows { (idx + 1 - rows) as f32 * COMBO_ROW_H } else { 0.0 };
                                dstate.diag_port_menu = Some(key.clone());
                                dstate.diag_port_active = idx;
                                dstate.diag_port_scroll = scroll;
                            }
                        }
                        let resp = ui.interact(btn, ui.id().with(("diag_port_apply", fi)), Sense::click());
                        if resp.hovered() { widgets::rounded(p, btn, 6, ACCENT_SOFT, None); ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                        widgets::text(p, btn.center(), Align2::CENTER_CENTER, "改用", bf.clone(), ACCENT);
                        if resp.clicked() {
                            let mut data = f.data.clone();
                            if let Some(obj) = data.get_mut("port_fix").and_then(|v| v.as_object_mut()) {
                                obj.insert("new_port".to_string(), serde_json::Value::String(candidates[idx].clone()));
                            }
                            fix_action = Some(DialogResult::DiagnosticFix("port_options".into(), data));
                            dstate.diag_port_menu = None;
                        }
                        pickers.push((key, picker, candidates, idx));
                    }
                }
            }
            let max_title_w = (action_left - 10.0 - title_x).max(60.0);
            let title = widgets::elide(ui, &f.title, &theme::semibold(13.0), max_title_w);
            widgets::text(&clip, pos2(title_x, chip.center().y), Align2::LEFT_CENTER, &title, theme::semibold(13.0), INK);
            if !is_port_picker && !f.fix_hint.is_empty() {
                let hint = widgets::elide(ui, &f.fix_hint, &theme::medium(12.0), 130.0);
                let clickable = f.fix.is_some();
                if clickable {
                    if row_fully_visible {
                        let hw = widgets::text_width(ui, &hint, &theme::medium(12.0)) + 24.0;
                        let btn = Rect::from_min_size(pos2(row.right() - 10.0 - hw, chip.top() - 2.0), vec2(hw, 24.0));
                        let resp = ui.interact(btn, ui.id().with(("diag_fix", fi)), Sense::click());
                        if resp.hovered() { widgets::rounded(p, btn, 6, ACCENT_SOFT, None); ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                        widgets::text(p, btn.center(), Align2::CENTER_CENTER, &hint, theme::medium(12.0), ACCENT);
                        if resp.clicked() { fix_action = Some(DialogResult::DiagnosticFix(f.fix.clone().unwrap_or_default(), f.data.clone())); }
                    }
                } else {
                    widgets::text(&clip, pos2(row.right() - 16.0, chip.center().y), Align2::RIGHT_CENTER, &hint, theme::medium(12.0), ACCENT);
                }
            }
            if has_detail {
                let detail_w = (action_left - 10.0 - (row.left() + 16.0)).max(60.0);
                let detail = widgets::elide(ui, &f.detail, &theme::regular(12.0), detail_w);
                widgets::text(&clip, pos2(row.left() + 16.0, row.top() + 46.0), Align2::LEFT_CENTER, &detail, theme::regular(12.0), MUTED);
            }
        }
        y += h + gap;
    }
    if max_scroll > 0.0 {
        // thin scroll indicator on the right edge of the viewport (QScrollArea's rounded scrollbar is a platform widget).
        // Like the log panel's scrollbar it can be dragged (grab the thumb, or press the track to jump there); the
        // wheel over the body keeps working because its hit area ends where the scrollbar's starts.
        let track = Rect::from_min_max(pos2(body.right() - 6.0, body.top() + 4.0), pos2(body.right() - 2.0, body.bottom() - 4.0));
        let thumb_h = ((body.height() - 8.0) * (body.height() / content_h)).clamp(28.0, track.height());
        dstate.last_diag_issues_scroll_geom = Some((track, thumb_h, max_scroll));
        let scroll = dstate.diag_issues_scroll.clamp(0.0, max_scroll);
        dstate.diag_issues_scroll = diag_scrollbar(ui, p, ui.id().with("diag_issues_scrollbar"), track, thumb_h, max_scroll, scroll, &mut dstate.diag_issues_drag);
    } else {
        dstate.diag_issues_drag = None;
        dstate.last_diag_issues_scroll_geom = None;
    }
    // Open CleanCombo dropdown list for a port_options picker (part 188): the shared paint_clean_combo_popup used by the
    // Device dialog combos — white panel with a 1 px #D0D5DD border and 10 px radius, max(180, field width) wide and
    // min(count, 8) rows of 28 px in a 6 px inset list, flush under the field and flipped above when it would leave the
    // dialog rect (then clamped inside it). Lists longer than 8 rows scroll by wheel and get a #CBD5E1 thumb. Hover and
    // the keyboard-active row share the #EFF4FF pill / #1D4ED8 text; ArrowUp/ArrowDown move the active row (kept
    // visible), Enter picks it, a row click picks it, a press outside both the list and the field closes the list
    // without consuming the click. Picking a row only changes the stored index; 改用 applies it. Drawn unclipped with the
    // window-level painter like the other CleanCombo popups.
    if let Some(open_key) = dstate.diag_port_menu.clone() {
        if let Some((_, pr, cands, _)) = pickers.iter().find(|(k, _, _, _)| k == &open_key) {
            let options: Vec<(String, String)> = cands.iter().map(|c| (c.clone(), c.clone())).collect();
            let mut pstate = SrcComboPopup { active: dstate.diag_port_active.min(cands.len().saturating_sub(1)), scroll: dstate.diag_port_scroll };
            let (picked, close) = paint_clean_combo_popup(ui, *pr, &options, window, &mut pstate);
            if let Some(i) = picked {
                dstate.diag_port_pick.insert(open_key.clone(), i);
                dstate.diag_port_menu = None;
            } else if close {
                dstate.diag_port_menu = None;
            } else {
                dstate.diag_port_active = pstate.active;
                dstate.diag_port_scroll = pstate.scroll;
            }
        } else if ui.input(|i| i.pointer.any_click()) {
            // the picker scrolled out of view / vanished: a click anywhere closes the orphaned list (as before)
            dstate.diag_port_menu = None;
        }
    }
    fix_action
}

/// The 设备 page: read-only table with Python DEVICE_HEADERS / DEVICE_WIDTHS (the last column takes the rest). Python's
/// QTableWidget scrolls vertically; here the rows live in a clipped viewport scrolled by the mouse wheel over the body
/// (smooth_scroll_delta, clamped to [0, content − viewport]) with a thin scroll indicator when they overflow. A mouse
/// click selects a row; Up/Down/Home/End move the selection like QTableWidget's keyboard navigation (no current row →
/// Down selects the first, Up selects the last, Home/End jump to the ends) and scroll the newly selected row into view.
/// Hovering a fully visible row records diag_tip_hover / diag_tip_since so the caller shows the Python _device_row
/// tooltip after a short hover delay. Partially visible rows are painted clipped but are not interactive until fully in
/// the viewport.
fn paint_diag_devices(ui: &mut Ui, p: &egui::Painter, body: Rect, state: &UiState, dstate: &mut DialogState) {
    let headers = ["设备", "Unit", "在线", "气体", "设定", "实际", "偏差 %", "延迟", "状态 / 错误"];
    let widths = [224.0_f32, 50.0, 50.0, 60.0, 92.0, 92.0, 66.0, 70.0];
    let rows = diagnostics_device_rows(state);
    let rows_top = body.top() + 32.0;
    let viewport_h = (body.bottom() - rows_top).max(0.0);
    let row_h = 30.0_f32;
    let content_h = rows.len() as f32 * row_h;
    let max_scroll = (content_h - viewport_h).max(0.0);
    // wheel over the table body scrolls; a stale offset is always clamped (short list → 0)
    let pointer_in_body = ui.input(|i| i.pointer.hover_pos()).map(|pos| body.contains(pos)).unwrap_or(false);
    if pointer_in_body && !rows.is_empty() {
        let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if dy != 0.0 { dstate.diag_devices_scroll = (dstate.diag_devices_scroll - dy).clamp(0.0, max_scroll); }
    }
    dstate.diag_devices_scroll = dstate.diag_devices_scroll.clamp(0.0, max_scroll);
    let mut xs: Vec<f32> = Vec::with_capacity(headers.len());
    let mut x = 0.0_f32;
    for w in widths { xs.push(x); x += w; }
    let last = xs.len(); xs.push(x);
    // leave 10 px on the right for the scroll indicator when the rows overflow
    let usable_right = if max_scroll > 0.0 { body.right() - 10.0 } else { body.right() };
    let last_w = (usable_right - x - 2.0).max(120.0);
    let col_w = |i: usize| if i < last { widths[i] } else { last_w };
    let hf = theme::regular(11.5);
    for (i, h) in headers.iter().enumerate() {
        if i == 0 { widgets::text(p, pos2(body.left() + xs[i] + 8.0, body.top() + 16.0), Align2::LEFT_CENTER, h, hf.clone(), MUTED); }
        else { widgets::text(p, pos2(body.left() + xs[i] + col_w(i) / 2.0, body.top() + 16.0), Align2::CENTER_CENTER, h, hf.clone(), MUTED); }
    }
    p.line_segment([pos2(body.left(), body.top() + 31.0), pos2(usable_right, body.top() + 31.0)], Stroke::new(1.0, LINE));
    if rows.is_empty() {
        widgets::text(p, pos2(body.center().x, body.top() + 78.0), Align2::CENTER_CENTER, "尚无设备快照", theme::regular(12.5), MUTED);
        dstate.diag_tip_hover = None;
        dstate.diag_tip_since = None;
        dstate.diag_devices_drag = None;
        dstate.last_diag_devices_scroll_geom = None;
        return;
    }
    // keyboard navigation (QTableWidget default): arrows move the current row, Home/End jump to first/last, and the
    // newly selected row is scrolled into view
    let ids: Vec<String> = state.snapshots.iter().map(|s| s.device_id.clone()).collect();
    if !ids.is_empty() {
        let (home, end, up, down) = ui.ctx().input(|i| (
            i.key_pressed(egui::Key::Home), i.key_pressed(egui::Key::End),
            i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown)));
        if home || end || up || down {
            let cur = dstate.diag_selected_device.as_ref().and_then(|id| ids.iter().position(|x| x == id));
            let next = if home { Some(0) } else if end { Some(ids.len() - 1) }
                else if down { Some(cur.map(|i| (i + 1).min(ids.len() - 1)).unwrap_or(0)) }
                else { Some(cur.map(|i| i.saturating_sub(1)).unwrap_or(ids.len() - 1)) };
            if let Some(n) = next {
                dstate.diag_selected_device = Some(ids[n].clone());
                let top = n as f32 * row_h;
                let s = dstate.diag_devices_scroll;
                if top < s { dstate.diag_devices_scroll = top; }
                else if top + row_h > s + viewport_h { dstate.diag_devices_scroll = (top + row_h - viewport_h).min(max_scroll); }
            }
        }
    }
    let scroll = dstate.diag_devices_scroll;
    let clip = p.with_clip_rect(body);
    let rf = theme::regular(12.0);
    let mut row_top = rows_top - scroll;
    let mut hovered_id: Option<String> = None;
    for (ri, (values, _tip)) in rows.iter().enumerate() {
        if row_top + row_h > rows_top && row_top < body.bottom() {
            let dev_id = state.snapshots.get(ri).map(|s| s.device_id.clone()).unwrap_or_default();
            let fully_visible = row_top >= rows_top - 0.5 && row_top + row_h <= body.bottom() + 0.5;
            let hit = Rect::from_min_size(pos2(body.left(), row_top), vec2((usable_right - body.left()).max(40.0), row_h));
            let mut is_hovered = false;
            if fully_visible {
                let resp = ui.interact(hit, ui.id().with(("diag_dev_row", ri)), Sense::click());
                if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); hovered_id = Some(dev_id.clone()); is_hovered = true; }
                if resp.clicked() { dstate.diag_selected_device = Some(dev_id.clone()); }
            }
            if dstate.diag_selected_device.as_deref() == Some(dev_id.as_str()) {
                widgets::rounded(&clip, hit.shrink2(vec2(0.0, 1.0)), 6, ACCENT_SOFT, None);
            } else if is_hovered {
                widgets::rounded(&clip, hit.shrink2(vec2(0.0, 1.0)), 6, Color32::from_rgb(0xF5, 0xF8, 0xFF), None);
            }
            let cy = row_top + row_h / 2.0;
            for (i, v) in values.iter().enumerate() {
                let color = if i == 2 { if snap_online_text(v) { Color32::from_rgb(0x06, 0x76, 0x47) } else { Color32::from_rgb(0xB4, 0x23, 0x18) } } else { INK };
                if i == 0 {
                    let t = widgets::elide(ui, v, &rf, col_w(i) - 12.0);
                    widgets::text(&clip, pos2(body.left() + xs[i] + 8.0, cy), Align2::LEFT_CENTER, &t, rf.clone(), color);
                } else {
                    let t = widgets::elide(ui, v, &rf, col_w(i) - 6.0);
                    widgets::text(&clip, pos2(body.left() + xs[i] + col_w(i) / 2.0, cy), Align2::CENTER_CENTER, &t, rf.clone(), color);
                }
            }
            let sep_y = row_top + row_h;
            if sep_y <= body.bottom() + 0.5 {
                clip.line_segment([pos2(body.left(), sep_y), pos2(usable_right, sep_y)], Stroke::new(1.0, Color32::from_rgb(0xEF, 0xF2, 0xF7)));
            }
        }
        row_top += row_h;
    }
    if max_scroll > 0.0 {
        // thin scroll indicator on the right edge (QTableWidget's rounded scrollbar is a platform widget); draggable
        // like the log panel's scrollbar: grab the thumb, or press the track to jump there.
        let track = Rect::from_min_max(pos2(body.right() - 6.0, rows_top + 4.0), pos2(body.right() - 2.0, body.bottom() - 4.0));
        let inner_h = (viewport_h - 8.0).max(1.0);
        let thumb_h = (inner_h * (viewport_h / content_h)).clamp(28.0, track.height());
        dstate.last_diag_devices_scroll_geom = Some((track, thumb_h, max_scroll));
        let scroll = dstate.diag_devices_scroll.clamp(0.0, max_scroll);
        dstate.diag_devices_scroll = diag_scrollbar(ui, p, ui.id().with("diag_devices_scrollbar"), track, thumb_h, max_scroll, scroll, &mut dstate.diag_devices_drag);
    } else {
        dstate.diag_devices_drag = None;
        dstate.last_diag_devices_scroll_geom = None;
    }
    // hover bookkeeping for the row tooltip: moving to another row restarts the delay, leaving all rows clears it
    if dstate.diag_tip_hover.as_deref() != hovered_id.as_deref() {
        dstate.diag_tip_hover = hovered_id;
        dstate.diag_tip_since = if dstate.diag_tip_hover.is_some() { Some(std::time::Instant::now()) } else { None };
    }
}

/// Row tooltip panel (Python QTableWidgetItem.setToolTip from _device_row): a white rounded panel with a thin
/// FIELD_LINE border and a soft shadow, 4 lines of regular 11.5 #101828 text (each elided to 540 px), placed at the
/// pointer + (14, 18) and nudged back inside the dialog rect near the edges. The caller enforces the 500 ms hover delay.
fn paint_diag_tooltip(ui: &Ui, p: &egui::Painter, dialog: Rect, text: &str, anchor: egui::Pos2) {
    let font = theme::regular(11.5);
    let pad_x = 10.0_f32;
    let pad_y = 8.0_f32;
    let line_h = 17.0_f32;
    let lines: Vec<String> = text.lines().map(|l| widgets::elide(ui, l, &font, 540.0)).collect();
    if lines.is_empty() { return; }
    let text_w = lines.iter().map(|l| widgets::text_width(ui, l, &font)).fold(0.0_f32, f32::max);
    let w = text_w + pad_x * 2.0;
    let h = lines.len() as f32 * line_h + pad_y * 2.0 - 2.0;
    let mut x = anchor.x + 14.0;
    let mut y = anchor.y + 18.0;
    if x + w > dialog.right() - 8.0 { x = anchor.x - 14.0 - w; }
    if y + h > dialog.bottom() - 8.0 { y = anchor.y - 18.0 - h; }
    x = x.clamp(dialog.left() + 8.0, (dialog.right() - 8.0 - w).max(dialog.left() + 8.0));
    y = y.clamp(dialog.top() + 8.0, (dialog.bottom() - 8.0 - h).max(dialog.top() + 8.0));
    let tr = Rect::from_min_size(pos2(x, y), vec2(w, h));
    widgets::rounded(p, tr.translate(vec2(0.0, 2.0)), 6, Color32::from_rgba_unmultiplied(0x10, 0x18, 0x28, 22), None);
    widgets::rounded(p, tr, 6, Color32::WHITE, Some(FIELD_LINE));
    for (i, l) in lines.iter().enumerate() {
        widgets::text(p, pos2(tr.left() + pad_x, tr.top() + pad_y + i as f32 * line_h + line_h / 2.0 - 1.0), Align2::LEFT_CENTER, l, font.clone(), Color32::from_rgb(0x10, 0x18, 0x28));
    }
}

fn snap_online_text(v: &str) -> bool { v == "在线" }

/// The 串口 page: system port table (Python PORT_HEADERS) + the 用途 owner column and the port_note line.
fn paint_diag_ports(ui: &mut Ui, p: &egui::Painter, body: Rect, state: &UiState, ports: &[alicat_core::diagnostics::SystemPortInfo], known: bool, findings: &[alicat_core::diagnostics::Finding], dstate: &mut DialogState) {
    let headers = ["端口", "描述", "VID:PID", "序列号", "用途"];
    let widths = [110.0_f32, 290.0, 130.0, 230.0];
    let note_y = body.bottom() - 18.0;
    let table_bottom = note_y - 22.0;
    let rows_top = body.top() + 32.0;
    let viewport_h = (table_bottom - rows_top).max(0.0);
    let row_h = 30.0_f32;
    let content_h = ports.len() as f32 * row_h;
    let max_scroll = (content_h - viewport_h).max(0.0);
    // wheel over the body scrolls the table (Python QTableWidget port_table); a stale offset is always clamped
    let pointer_in_body = ui.input(|i| i.pointer.hover_pos()).map(|pos| body.contains(pos)).unwrap_or(false);
    if pointer_in_body && !ports.is_empty() {
        let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if dy != 0.0 { dstate.diag_ports_scroll = (dstate.diag_ports_scroll - dy).clamp(0.0, max_scroll); }
    }
    dstate.diag_ports_scroll = dstate.diag_ports_scroll.clamp(0.0, max_scroll);
    // QTableWidget (SelectRows / SingleSelection, readonly_table) keyboard navigation: a selected port that is no
    // longer listed loses its selection; arrows move the current row, Home/End jump to the first/last, and the newly
    // selected row is scrolled into view — the same rules as the 设备 table.
    let port_ids: Vec<String> = ports.iter().map(|p| p.device.clone()).collect();
    if let Some(sel) = dstate.diag_selected_port.clone() {
        if !port_ids.iter().any(|id| id == &sel) { dstate.diag_selected_port = None; }
    }
    if !port_ids.is_empty() {
        let (home, end, up, down) = ui.ctx().input(|i| (
            i.key_pressed(egui::Key::Home), i.key_pressed(egui::Key::End),
            i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown)));
        if home || end || up || down {
            let cur = dstate.diag_selected_port.as_ref().and_then(|id| port_ids.iter().position(|x| x == id));
            let next = if home { Some(0) } else if end { Some(port_ids.len() - 1) }
                else if down { Some(cur.map(|i| (i + 1).min(port_ids.len() - 1)).unwrap_or(0)) }
                else { Some(cur.map(|i| i.saturating_sub(1)).unwrap_or(port_ids.len() - 1)) };
            if let Some(n) = next {
                dstate.diag_selected_port = Some(port_ids[n].clone());
                let top = n as f32 * row_h;
                let s = dstate.diag_ports_scroll;
                if top < s { dstate.diag_ports_scroll = top; }
                else if top + row_h > s + viewport_h { dstate.diag_ports_scroll = (top + row_h - viewport_h).min(max_scroll); }
            }
        }
    }
    let scroll = dstate.diag_ports_scroll;
    let mut xs: Vec<f32> = Vec::with_capacity(headers.len());
    let mut x = 0.0_f32;
    for w in widths { xs.push(x); x += w; }
    xs.push(x);
    // leave 10 px on the right for the scroll indicator when the rows overflow (same as the 设备 table)
    let usable_right = if max_scroll > 0.0 { body.right() - 10.0 } else { body.right() };
    let last_w = (usable_right - body.left() - x - 2.0).max(120.0);
    let col_w = |i: usize| if i < widths.len() { widths[i] } else { last_w };
    let hf = theme::regular(11.5);
    for (i, h) in headers.iter().enumerate() {
        widgets::text(p, pos2(body.left() + xs[i] + col_w(i) / 2.0, body.top() + 16.0), Align2::CENTER_CENTER, h, hf.clone(), MUTED);
    }
    p.line_segment([pos2(body.left(), body.top() + 31.0), pos2(usable_right, body.top() + 31.0)], Stroke::new(1.0, LINE));
    let owners: std::collections::BTreeMap<String, String> = state.cfg.ports.iter().filter(|p| !p.port.trim().is_empty()).map(|p| (p.port.trim().to_uppercase(), p.id.clone())).collect();
    let rf = theme::regular(12.0);
    let table_rect = Rect::from_min_max(pos2(body.left(), rows_top), pos2(usable_right, table_bottom));
    let clip = p.with_clip_rect(table_rect);
    let mut row_top = rows_top - scroll;
    for (pi, info) in ports.iter().enumerate() {
        if row_top + row_h > rows_top && row_top < table_bottom {
            let fully_visible = row_top >= rows_top - 0.5 && row_top + row_h <= table_bottom + 0.5;
            let hit = Rect::from_min_size(pos2(body.left(), row_top), vec2((usable_right - body.left()).max(40.0), row_h));
            let mut is_hovered = false;
            if fully_visible {
                let resp = ui.interact(hit, ui.id().with(("diag_port_row", pi)), Sense::click());
                if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); is_hovered = true; }
                if resp.clicked() { dstate.diag_selected_port = Some(info.device.clone()); }
            }
            if dstate.diag_selected_port.as_deref() == Some(info.device.as_str()) {
                widgets::rounded(&clip, hit.shrink2(vec2(0.0, 1.0)), 6, ACCENT_SOFT, None);
            } else if is_hovered {
                widgets::rounded(&clip, hit.shrink2(vec2(0.0, 1.0)), 6, Color32::from_rgb(0xF5, 0xF8, 0xFF), None);
            }
            let vidpid = if !info.vid.is_empty() && !info.pid.is_empty() { format!("{}:{}", info.vid, info.pid) } else { "—".to_string() };
            let serial = if info.serial_number.is_empty() { "—".to_string() } else { info.serial_number.clone() };
            let owner = owners.get(&info.device.trim().to_uppercase()).cloned().unwrap_or_else(|| "未使用".to_string());
            let values = [info.device.clone(), info.description.clone(), vidpid, serial, owner];
            let cy = row_top + row_h / 2.0;
            for (i, v) in values.iter().enumerate() {
                let t = widgets::elide(ui, v, &rf, col_w(i) - 6.0);
                widgets::text(&clip, pos2(body.left() + xs[i] + col_w(i) / 2.0, cy), Align2::CENTER_CENTER, &t, rf.clone(), INK);
            }
            let sep_y = row_top + row_h;
            if sep_y <= table_bottom + 0.5 {
                clip.line_segment([pos2(body.left(), sep_y), pos2(usable_right, sep_y)], Stroke::new(1.0, Color32::from_rgb(0xEF, 0xF2, 0xF7)));
            }
        }
        row_top += row_h;
    }
    if max_scroll > 0.0 {
        // thin draggable scrollbar on the right edge (QTableWidget's rounded scrollbar is a platform widget)
        let track = Rect::from_min_max(pos2(body.right() - 6.0, rows_top + 4.0), pos2(body.right() - 2.0, table_bottom - 4.0));
        let inner_h = (viewport_h - 8.0).max(1.0);
        let thumb_h = (inner_h * (viewport_h / content_h)).clamp(28.0, track.height());
        dstate.last_diag_ports_scroll_geom = Some((track, thumb_h, max_scroll));
        let scroll_now = dstate.diag_ports_scroll.clamp(0.0, max_scroll);
        dstate.diag_ports_scroll = diag_scrollbar(ui, p, ui.id().with("diag_ports_scrollbar"), track, thumb_h, max_scroll, scroll_now, &mut dstate.diag_ports_drag);
    } else {
        dstate.diag_ports_drag = None;
        dstate.last_diag_ports_scroll_geom = None;
    }
    let stale: Vec<&alicat_core::diagnostics::Finding> = findings.iter().filter(|f| f.title.contains("端口不存在")).collect();
    let (note, warn): (String, bool) = if !stale.is_empty() {
        let fixes: std::collections::BTreeSet<&str> = stale.iter().filter_map(|f| f.fix.as_deref()).collect();
        let hint = if fixes.len() == 1 && fixes.contains("port") { "可点上方「一键修复」。" }
            else if fixes.contains("port_options") { "需要在「问题」页里选择端口。" }
            else { "请在「问题」页里查看原因。" };
        (format!("{} 个串口组的 COM 口在这台电脑上找不到，{}", stale.len(), hint), true)
    } else if !ports.is_empty() { (format!("共 {} 个系统串口。", ports.len()), false) }
    else if !known { ("无法读取串口列表，可能是系统接口异常。".to_string(), true) }
    else { ("没有找到系统串口，请检查 USB 连接。".to_string(), true) };
    let color = if warn { Color32::from_rgb(0xB5, 0x47, 0x08) } else { Color32::from_rgb(0x66, 0x70, 0x85) };
    let nf = theme::regular(11.5);
    let elided = widgets::elide(ui, &note, &nf, body.width() - 4.0);
    widgets::text(p, pos2(body.left() + 2.0, note_y), Align2::LEFT_CENTER, &elided, nf, color);
}

/// Diagnostics dialog replica of compact_diagnostics.DiagnosticsDialog: summary + 一键修复 + KPI cards + tabs
/// (问题 / 设备 / 串口 / 通信原帧 / 配置) + footer (复制报告 / 导出报告… / 打开日志目录 / 关闭).
fn paint_diagnostics(ui: &mut Ui, rect: Rect, p: &egui::Painter, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    use alicat_core::diagnostics::{SEVERITY_ERROR, SEVERITY_WARN};
    if header(ui, p, rect, "诊断") { return Some(DialogResult::Close); }
    let findings = dstate.diagnostics.clone();
    // a selected device that is no longer in the snapshots (reconnect / config change) loses its selection
    if let Some(id) = dstate.diag_selected_device.clone() {
        if !state.snapshots.iter().any(|s| s.device_id == id) { dstate.diag_selected_device = None; }
    }
    let selected_id = dstate.diag_selected_device.clone();
    // a text-pane selection/menu only lives while its pane is on screen (通信原帧 = tab 3, 配置 = tab 4, link panel = text present)
    let pane_gone = |pane: u8| -> bool { match pane { 0 => dstate.diag_tab != 3, 1 => dstate.diag_tab != 4, 2 => dstate.diag_link_text.is_none(), _ => true } };
    if let Some(sel) = dstate.diag_sel { if pane_gone(sel.pane) { dstate.diag_sel = None; dstate.diag_sel_drag = false; } }
    if let Some((pane, _)) = dstate.diag_ctx { if pane_gone(pane) { dstate.diag_ctx = None; } }
    // the row hover tooltip only exists on the 设备 page
    if dstate.diag_tab != 1 && (dstate.diag_tip_hover.is_some() || dstate.diag_tip_since.is_some()) {
        dstate.diag_tip_hover = None;
        dstate.diag_tip_since = None;
    }
    // Python _update_tare_state: not waiting, not read_only, on_tare available and a row selected
    let tare_enabled = !dstate.diag_tare_waiting && !state.read_only && selected_id.is_some();
    let left = rect.left() + 18.0;
    let right = rect.right() - 18.0;
    let inner_w = right - left;
    // ---- header row: summary (更新于 HH:MM:SS · 已连接 N 台设备 / 未连接设备) + 一键修复
    let summary_y = rect.top() + 62.0;
    let summary = if let Some(note) = dstate.diag_summary_override.clone() { note } else {
        let stamp = if dstate.diag_refreshed_at.is_empty() { chrono::Local::now().format("%H:%M:%S").to_string() } else { dstate.diag_refreshed_at.clone() };
        if state.connected { format!("更新于 {stamp} · 已连接 {} 台设备", state.snapshots.len()) } else { format!("更新于 {stamp} · 未连接设备") }
    };
    let sf = theme::regular(11.5);
    let summary_elided = widgets::elide(ui, &summary, &sf, inner_w - 292.0);
    widgets::text(p, pos2(left + 2.0, summary_y), Align2::LEFT_CENTER, &summary_elided, sf, Color32::from_rgb(0x66, 0x70, 0x85));
    let repair_enabled = findings.iter().any(|f| matches!(f.fix.as_deref(), Some("restart") | Some("reconnect") | Some("port")));
    // Python header order left→right: 一键修复, 链路自检, 零点校验 (取消/调零 live in the confirmation card below).
    let link_r = Rect::from_min_size(pos2(right - 76.0 - 8.0 - 86.0, summary_y - 15.0), vec2(86.0, 30.0));
    let repair_r = Rect::from_min_size(pos2(right - 76.0 - 8.0 - 86.0 - 8.0 - 86.0, summary_y - 15.0), vec2(86.0, 30.0));
    let tare_r = Rect::from_min_size(pos2(right - 76.0, summary_y - 15.0), vec2(76.0, 30.0));
    let link_running = dstate.diag_link_running || dstate.diag_link_rx.is_some();
    let repair_clicked = if repair_enabled { primary(ui, p, repair_r, "一键修复", ui.id().with("diag_repair")) } else { ghost(ui, p, repair_r, "一键修复", false, ui.id().with("diag_repair")); false };
    let link_clicked = if link_running { ghost(ui, p, link_r, "自检中…", false, ui.id().with("diag_link")); false } else { ghost(ui, p, link_r, "链路自检", true, ui.id().with("diag_link")) };
    let tare_clicked = ghost(ui, p, tare_r, "零点校验", tare_enabled, ui.id().with("diag_tare"));
    // ---- KPI row (4 cards, fixed height 56)
    let kpi_top = rect.top() + 84.0;
    let kpi_h = 56.0_f32;
    let gap = 10.0_f32;
    let kpi_w = (inner_w - gap * 3.0) / 4.0;
    let errors = findings.iter().filter(|f| f.severity == SEVERITY_ERROR).count();
    let warns = findings.iter().filter(|f| f.severity == SEVERITY_WARN).count();
    let online = state.snapshots.iter().filter(|s| s.online).count();
    let kpi_online = if state.snapshots.is_empty() { "0/0".to_string() } else { format!("{online}/{}", state.snapshots.len()) };
    let kpi_issues = format!("{errors} 错误 · {warns} 警告");
    let latencies: Vec<f64> = state.snapshots.iter().filter(|s| s.online).filter_map(|s| s.latency_ms).collect();
    let kpi_latency = if latencies.is_empty() { "—".to_string() } else { format!("{:.0} ms", latencies.iter().sum::<f64>() / latencies.len() as f64) };
    let known = dstate.diag_ports.is_some();
    let port_list = dstate.diag_ports.clone().unwrap_or_default();
    let kpi_ports = port_list.len().to_string();
    for (i, (val, cap)) in [(kpi_online, "在线设备"), (kpi_issues, "需要关注"), (kpi_latency, "平均延迟"), (kpi_ports, "系统串口")].into_iter().enumerate() {
        let r = Rect::from_min_size(pos2(left + i as f32 * (kpi_w + gap), kpi_top), vec2(kpi_w, kpi_h));
        card(p, r);
        widgets::text(p, pos2(r.left() + 14.0, r.top() + 19.0), Align2::LEFT_CENTER, &val, theme::semibold(15.0), INK);
        widgets::text(p, pos2(r.left() + 14.0, r.top() + 40.0), Align2::LEFT_CENTER, cap, theme::regular(11.0), MUTED);
    }
    // ---- tabs
    let tabs = ["问题", "设备", "串口", "通信原帧", "配置"];
    let tab_y = kpi_top + kpi_h + 6.0;
    let mut tx = left + 2.0;
    for (i, label) in tabs.iter().enumerate() {
        let f = if dstate.diag_tab == i { theme::medium(13.0) } else { theme::regular(13.0) };
        let tw = widgets::text_width(ui, label, &f).max(28.0);
        let r = Rect::from_min_size(pos2(tx, tab_y), vec2(tw + 22.0, 32.0));
        let resp = ui.interact(r, ui.id().with(("diag_tab", i)), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        widgets::text(p, r.center(), Align2::CENTER_CENTER, label, f.clone(), if dstate.diag_tab == i { ACCENT } else { INK });
        if dstate.diag_tab == i { p.line_segment([pos2(r.center().x - tw / 2.0, r.bottom() - 1.0), pos2(r.center().x + tw / 2.0, r.bottom() - 1.0)], Stroke::new(2.0, ACCENT)); }
        if resp.clicked() { if dstate.diag_tab != i { dstate.diag_sel = None; dstate.diag_sel_drag = false; dstate.diag_ctx = None; } dstate.diag_tab = i; }
        tx += tw + 34.0;
    }
    p.line_segment([pos2(left, tab_y + 32.0), pos2(right, tab_y + 32.0)], Stroke::new(1.0, LINE));
    // The link_panel (QPlainTextEdit max height 190, mono 10) sits between the tabs widget and the footer when visible.
    let footer_top = rect.bottom() - 60.0;
    let (body, link_panel) = if let Some(text) = dstate.diag_link_text.clone() {
        let avail = footer_top - 8.0 - (tab_y + 40.0);
        let panel_h = 190.0_f32.min((avail - 110.0).max(60.0));
        let pr = Rect::from_min_max(pos2(left, footer_top - 8.0 - panel_h), pos2(right, footer_top - 8.0));
        (Rect::from_min_max(pos2(left, tab_y + 40.0), pos2(right, pr.top() - 10.0)), Some((pr, text)))
    } else {
        (Rect::from_min_max(pos2(left, tab_y + 40.0), pos2(right, footer_top)), None)
    };
    let mut result: Option<DialogResult> = None;
    match dstate.diag_tab {
        0 => { if let Some(res) = paint_diag_issues(ui, p, body, rect, &findings, dstate) { result = Some(res); } }
        1 => paint_diag_devices(ui, p, body, state, dstate),
        2 => paint_diag_ports(ui, p, body, state, &port_list, known, &findings, dstate),
        3 => { let text = diagnostics_raw_text(state); let mut sc = dstate.diag_raw_scroll; diagnostics_text_pane(ui, p, body, &text, 11.0, 0, &mut sc, dstate); dstate.diag_raw_scroll = sc; }
        _ => { let text = diagnostics_config_text(state); let mut sc = dstate.diag_cfg_scroll; diagnostics_text_pane(ui, p, body, &text, 11.0, 1, &mut sc, dstate); dstate.diag_cfg_scroll = sc; }
    }
    if let Some((pr, text)) = &link_panel {
        let mut sc = dstate.diag_link_scroll;
        diagnostics_text_pane(ui, p, *pr, text, 10.0, 2, &mut sc, dstate);
        dstate.diag_link_scroll = sc;
    }
    // read-only text panes: Ctrl+C copies the current selection (egui clipboard output), Ctrl+A selects the whole pane
    // (通信原帧 tab 3 → pane 0, 配置 tab 4 → pane 1; otherwise the pane holding the selection, else a visible link panel).
    // (the Key event carries its own modifiers; InputState::modifiers mirrors RawInput.modifiers which test harnesses may not set)
    let ctrl_key = |key: egui::Key| ui.ctx().input(|i| i.events.iter().any(|e| matches!(e, egui::Event::Key { key: k, pressed: true, modifiers, .. } if *k == key && (modifiers.command || modifiers.ctrl))));
    let (cmd_c, cmd_a) = (ctrl_key(egui::Key::C), ctrl_key(egui::Key::A));
    if dstate.diag_tare_confirm.is_none() && (cmd_c || cmd_a) {
        let pane_text = |pane: u8| -> Option<String> { match pane { 0 => Some(diagnostics_raw_text(state)), 1 => Some(diagnostics_config_text(state)), 2 => dstate.diag_link_text.clone(), _ => None } };
        if cmd_c {
            if let Some(sel) = dstate.diag_sel {
                if let Some(txt) = pane_text(sel.pane) { let s = diag_sel_text(&sel, &txt); if !s.is_empty() { ui.ctx().copy_text(s); } }
            }
        }
        if cmd_a {
            let pane = match dstate.diag_tab { 3 => Some(0u8), 4 => Some(1u8), _ => dstate.diag_sel.map(|s| s.pane).or_else(|| if dstate.diag_link_text.is_some() { Some(2) } else { None }) };
            if let Some(pane) = pane {
                let txt = pane_text(pane).unwrap_or_default();
                dstate.diag_sel = diag_sel_all(pane, &txt);
                dstate.diag_sel_drag = false;
                dstate.diag_ctx = None;
            }
        }
    }
    // ---- footer: 复制报告 / 导出报告… / 打开日志目录 on the left, 关闭 on the right
    let by = rect.bottom() - 46.0;
    let bh = 30.0_f32;
    let bf = theme::regular(12.5);
    let mut bx = left + 2.0;
    for (label, id, enabled, action) in [
        ("复制报告", "diag_copy", true, DialogResult::DiagnosticCopyReport),
        ("导出报告…", "diag_export", true, DialogResult::DiagnosticExportReport),
        ("打开日志目录", "diag_open_dir", state.logger.is_some(), DialogResult::DiagnosticOpenLogDir),
    ] {
        let w = widgets::text_width(ui, label, &bf) + 28.0;
        let r = Rect::from_min_size(pos2(bx, by), vec2(w, bh));
        if ghost(ui, p, r, label, enabled, ui.id().with(id)) { result = Some(action); }
        bx += w + 8.0;
    }
    if let Some(err) = dstate.error.clone() {
        let ef = theme::regular(12.0);
        let avail = (right - 72.0 - bx - 12.0).max(80.0);
        let msg = widgets::elide(ui, &err, &ef, avail);
        widgets::text(p, pos2(right - 72.0 - 8.0, by + bh / 2.0), Align2::RIGHT_CENTER, &msg, ef, Color32::from_rgb(0xD9, 0x2D, 0x20));
    }
    let btn = Rect::from_min_size(pos2(right - 64.0, by), vec2(64.0, bh));
    if primary(ui, p, btn, "关闭", ui.id().with("diag_close")) { result = Some(DialogResult::Close); }
    if repair_clicked { result = Some(DialogResult::DiagnosticAutoRepair); }
    if tare_clicked { if let Some(id) = selected_id.clone() { dstate.diag_tare_confirm = Some(id); } }
    // Python _start_link_check: disable the button (text 自检中…), show 正在自检串口，约需 5-10 秒… in link_panel and run
    // linkcheck::link_check. The view owns the engine (and alicatd owns the serial ports), so the check itself is started
    // by MainView::start_diagnostics_link via DialogResult::DiagnosticLinkCheck: it must reuse the live transports this
    // application already holds (Python main_window._live_transports), otherwise reopening COM3/COM4 while polled fails
    // with 拒绝访问. Only the demo simulator / a disconnected engine fall back to a detached config-only thread.
    if link_clicked && dstate.diag_link_rx.is_none() {
        result = Some(DialogResult::DiagnosticLinkCheck);
    }
    // read-only pane right-click menu (复制 / 全选) drawn above the panes and footer, below the 零点校验 confirmation
    paint_diag_text_menu(ui, p, rect, state, dstate);
    // 设备 row tooltip (Python QTableWidgetItem.setToolTip + Qt hover delay): after hovering the same row for 500 ms show
    // its four-line tooltip near the pointer (nudged inside the dialog); not while the 零点校验 confirmation is open.
    if dstate.diag_tab == 1 && dstate.diag_tare_confirm.is_none() {
        if let (Some(hid), Some(since)) = (dstate.diag_tip_hover.clone(), dstate.diag_tip_since) {
            if since.elapsed() >= std::time::Duration::from_millis(500) {
                let rows = diagnostics_device_rows(state);
                let idx = state.snapshots.iter().position(|s| s.device_id == hid);
                if let Some((_values, tip)) = idx.and_then(|i| rows.get(i)) {
                    // near the pointer; a pointer-less / outside view (offscreen snapshots) falls back to a fixed spot inside
                    // the 设备 page so the reference rendering is deterministic
                    let anchor = ui.input(|i| i.pointer.hover_pos()).filter(|pos| rect.contains(*pos)).unwrap_or(pos2(rect.left() + 590.0, rect.top() + 296.0));
                    paint_diag_tooltip(ui, p, rect, tip, anchor);
                }
            }
        }
    }
    // ---- 零点校验 confirmation (Python _start_tare's QMessageBox): modal card over the diagnostics dialog.
    // Title 零点校验; text 将对该设备执行一次调零（写 EEPROM）：{name}; informative text with the three warnings; buttons
    // 调零 (danger, left) and 取消 (ghost, right = default; Esc or the red dot also cancel).
    if let Some(target) = dstate.diag_tare_confirm.clone() {
        let _blocker = ui.interact(rect, ui.id().with("diag_tare_blocker"), Sense::click());
        p.rect_filled(rect, CornerRadius::ZERO, Color32::from_black_alpha(90));
        let card_r = Rect::from_center_size(rect.center(), vec2(560.0, 344.0));
        widgets::rounded(p, card_r, 12, Color32::from_rgb(0xFC, 0xFD, 0xFE), Some(LINE));
        let _ = ui.interact(card_r, ui.id().with("diag_tare_card"), Sense::click());
        if header(ui, p, card_r, "零点校验") { dstate.diag_tare_confirm = None; }
        let name = state.cfg.devices.iter().find(|d| d.id == target).map(|d| if d.label.is_empty() { d.id.clone() } else { d.label.clone() }).unwrap_or_else(|| target.clone());
        let left = card_r.left() + 22.0;
        let tf = theme::regular(13.5);
        let text = widgets::elide(ui, &format!("将对该设备执行一次调零（写 EEPROM）：{name}"), &tf, card_r.width() - 44.0);
        widgets::text(p, pos2(left, card_r.top() + 56.0), Align2::LEFT_CENTER, &text, tf, INK);
        let nf = theme::regular(12.0);
        let mut y = card_r.top() + 86.0;
        for raw_line in ["调零前请确认：", "  1. 设定值已归零，设备没有在控制；", "  2. 气源已关断，流量读数为零。", "", "调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。", "", "继续吗？"] {
            if raw_line.is_empty() { y += 9.0; continue; }
            for piece in wrapped(ui, raw_line, &nf, card_r.width() - 44.0) {
                widgets::text(p, pos2(left, y), Align2::LEFT_CENTER, &piece, nf.clone(), Color32::from_rgb(0x47, 0x54, 0x67));
                y += 19.0;
            }
        }
        let bh = 32.0_f32;
        let by = card_r.bottom() - 20.0 - bh;
        let w_cancel = 64.0_f32;
        let w_tare = 64.0_f32;
        let r_cancel = Rect::from_min_size(pos2(card_r.right() - 22.0 - w_cancel, by), vec2(w_cancel, bh));
        let r_tare = Rect::from_min_size(pos2(card_r.right() - 22.0 - w_cancel - 8.0 - w_tare, by), vec2(w_tare, bh));
        if ghost(ui, p, r_cancel, "取消", true, ui.id().with("diag_tare_cancel")) { dstate.diag_tare_confirm = None; }
        let resp = ui.interact(r_tare, ui.id().with("diag_tare_accept"), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let base = Color32::from_rgb(0xD9, 0x2D, 0x20);
        let fill = if resp.is_pointer_button_down_on() { Color32::from_rgb(0xB4, 0x23, 0x18) } else if resp.hovered() { Color32::from_rgb(0xC8, 0x25, 0x1B) } else { base };
        widgets::rounded(p, r_tare, 8, fill, Some(fill));
        widgets::text(p, r_tare.center(), Align2::CENTER_CENTER, "调零", theme::medium(12.5), Color32::WHITE);
        if resp.clicked() && dstate.diag_tare_confirm.is_some() {
            dstate.diag_tare_confirm = None;
            result = Some(DialogResult::DiagnosticTare(target.clone()));
        }
    }
    result
}

fn paint_about(ui: &mut Ui, rect: Rect, p: &egui::Painter, mark: Option<&TextureHandle>) -> Option<DialogResult> {
    if header(ui, p, rect, "关于") { return Some(DialogResult::Close); }
    let cx = rect.center().x;
    if let Some(tex) = mark {
        // square aspect (the mark asset is 96×96; 96×54 distorted it). 56×56 keeps a clear gap above the title.
        let r = Rect::from_center_size(pos2(cx, rect.top() + 98.0), vec2(56.0, 56.0));
        p.image(tex.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE);
    }
    widgets::text(p, pos2(cx, rect.top() + 156.0), Align2::CENTER_CENTER, "Alicat Manifold Vision", theme::semibold(21.0), INK);
    // R286 (#12 user review): About is user-facing — version, kernel/UI toolkit, target platform and the
    // main third-party libraries only. No internal rewrite/porting notes.
    let version_line = format!("版本 v{} · Rust 内核（egui / eframe 图形界面）", env!("CARGO_PKG_VERSION"));
    widgets::text(p, pos2(cx, rect.top() + 186.0), Align2::CENTER_CENTER, &version_line, theme::regular(12.5), MUTED);
    p.line_segment([pos2(rect.left() + 60.0, rect.top() + 214.0), pos2(rect.right() - 60.0, rect.top() + 214.0)], Stroke::new(1.0, LINE));
    let platform_line = format!("平台：{} {} · release 构建", std::env::consts::OS, std::env::consts::ARCH);
    let lines = [
        platform_line.as_str(),
        "主要依赖：egui、eframe、serde、serde_json、calamine、image",
        "Alicat Manifold Vision — 气体流量计监控与实验工况控制",
    ];
    for (i, line) in lines.iter().enumerate() {
        widgets::text(p, pos2(cx, rect.top() + 240.0 + i as f32 * 24.0), Align2::CENTER_CENTER, line, theme::regular(12.0), if i == 2 { SUBTLE } else { MUTED });
    }
    let btn = Rect::from_min_size(pos2(rect.right() - 24.0 - 64.0, rect.bottom() - 50.0), vec2(64.0, 30.0));
    if primary(ui, p, btn, "关闭", ui.id().with("about_close")) { return Some(DialogResult::Close); }
    None
}

/// Python help_dialog._render(query): with a non-empty query every entry of any section whose
/// question + answer contains it (case-insensitive) is listed under its section heading; with an
/// empty query only the selected section's entries are listed. Returns the sections to show with
/// their entry indices.
pub fn help_matches(query: &str, topic: usize) -> Vec<(usize, Vec<usize>)> {
    let needle = query.trim().to_lowercase();
    let mut out = Vec::new();
    for (si, (_name, items)) in crate::ui::help_content::SECTIONS.iter().enumerate() {
        let mut picked = Vec::new();
        for (ei, (q, a)) in items.iter().enumerate() {
            if !needle.is_empty() {
                if format!("{q}{a}").to_lowercase().contains(&needle) { picked.push(ei); }
            } else if si == topic {
                picked.push(ei);
            }
        }
        if !picked.is_empty() { out.push((si, picked)); }
    }
    out
}

fn paint_help(ui: &mut Ui, rect: Rect, p: &egui::Painter, dstate: &mut DialogState, clipboard_has_text: &mut bool, clipboard_override: Option<&str>) -> Option<DialogResult> {
    use crate::ui::help_content::SECTIONS;
    // QMenu mouse grab: while the help search field's edit menu is open (or the release of the press that closed
    // it is pending) the dialog's own widgets ignore pointer input and the wheel.
    let edit_blocked = dstate.help_edit_ctx.blocked();
    if header(ui, p, rect, "帮助") && !edit_blocked { return Some(DialogResult::Close); }
    let left = rect.left() + 24.0;
    widgets::text(p, pos2(left, rect.top() + 78.0), Align2::LEFT_CENTER, "帮助与常见问题", theme::semibold(14.5), INK);
    // search box (Python: QLineEdit, placeholder 搜索问题…, clear button, textChanged -> _filter). It keeps
    // QLineEdit's default context menu (part 90): the same QLineEdit::createStandardContextMenu() items, rules
    // and QMenu painting as the log / device search fields, through the shared EditCtxState helpers.
    let search = Rect::from_min_size(pos2(rect.right() - 24.0 - 236.0, rect.top() + 62.0), vec2(236.0, 28.0));
    widgets::rounded(p, search, 8, SURFACE, Some(FIELD_LINE));
    let field_id = ui.id().with("help_search");
    let mut query = dstate.help_search.clone();
    clipboard_mirror_scan(ui, clipboard_has_text);
    let fr = edit_ctx_before_text(ui, &mut dstate.help_edit_ctx, field_id, search, &mut query, clipboard_has_text, clipboard_override, false);
    let right_pad = if query.is_empty() { 8.0 } else { 26.0 };
    let inner = Rect::from_min_max(pos2(search.left() + 9.0, search.top() + 4.0), pos2(search.right() - right_pad, search.bottom() - 4.0));
    let hint = egui::RichText::new("搜索问题…").font(theme::regular(12.5)).color(MUTED);
    let resp = ui.put(inner, egui::TextEdit::singleline(&mut query).id(field_id)
        .frame(egui::Frame::new().fill(Color32::TRANSPARENT)).hint_text(hint).font(theme::regular(12.5)).text_color(INK).margin(egui::Margin::same(0)));
    if resp.changed() || dstate.help_search != query { dstate.help_search = query.clone(); dstate.help_scroll = 0.0; }
    edit_ctx_after_text_input(ui, &mut dstate.help_edit_ctx, field_id, search, &query, fr.pending_cursor, fr.refocus);
    if !query.is_empty() {
        let clear = Rect::from_center_size(pos2(search.right() - 14.0, search.center().y), vec2(16.0, 16.0));
        let cresp = ui.interact(clear, ui.id().with("help_search_clear"), Sense::click());
        if cresp.hovered() && !edit_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); widgets::rounded(p, clear, 4, MUTED_BG, None); }
        widgets::text(p, clear.center(), Align2::CENTER_CENTER, "×", theme::regular(13.0), MUTED_TEXT);
        if cresp.clicked() && !edit_blocked {
            dstate.help_search.clear();
            dstate.help_scroll = 0.0;
            // QLineEdit's embedded clear button leaves the keyboard focus in the field
            ui.memory_mut(|m| m.request_focus(field_id));
        }
    }

    let body_top = rect.top() + 104.0;
    let body_bottom = rect.bottom() - 68.0;
    let nav = Rect::from_min_max(pos2(left, body_top), pos2(left + 178.0, body_bottom));
    card(p, nav);
    for (i, (topic, _items)) in SECTIONS.iter().enumerate() {
        let r = Rect::from_min_size(pos2(nav.left() + 8.0, nav.top() + 10.0 + i as f32 * 33.0), vec2(nav.width() - 16.0, 28.0));
        let resp = ui.interact(r, ui.id().with(("help_topic", i)), Sense::click());
        if resp.hovered() && !edit_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        if dstate.help_topic == i { widgets::rounded(p, r, 6, ACCENT_SOFT, None); }
        let active = dstate.help_topic == i;
        widgets::text(p, pos2(r.left() + 8.0, r.center().y), Align2::LEFT_CENTER, *topic, if active { theme::medium(12.5) } else { theme::regular(12.5) }, if active { ACCENT_TEXT } else { INK });
        if resp.clicked() && !edit_blocked { dstate.help_topic = i; }
    }
    let pane = Rect::from_min_max(pos2(nav.right() + 14.0, body_top), pos2(rect.right() - 24.0, body_bottom));
    let cp = ui.painter_at(pane);
    widgets::rounded(&cp, pane, 6, Color32::from_rgb(0xEE, 0xF1, 0xF5), None);
    // answer sheet: lay out every heading / card first so the scroll offset can be clamped, then paint
    // through the pane-clipped painter (Python: QScrollArea around the QVBoxLayout sheet).
    enum HelpRow { Heading { text: &'static str, y: f32 }, Card { q: Vec<String>, a: Vec<String>, y: f32, h: f32 } }
    let qf = theme::semibold(12.5);
    let af = theme::regular(12.0);
    let hf = theme::semibold(12.0);
    let card_w = pane.width() - 24.0;
    let text_w = (card_w - 28.0).max(40.0);
    let groups = help_matches(&dstate.help_search, dstate.help_topic);
    let mut rows: Vec<HelpRow> = Vec::new();
    let mut total_h = 0.0_f32;
    for (si, entries) in &groups {
        rows.push(HelpRow::Heading { text: SECTIONS[*si].0, y: total_h });
        total_h += 30.0;
        for ei in entries {
            let (q, a) = SECTIONS[*si].1[*ei];
            let ql = wrapped(ui, q, &qf, text_w);
            let al = wrapped(ui, a, &af, text_w);
            let h = 12.0 + ql.len() as f32 * 20.0 + 6.0 + al.len() as f32 * 19.0 + 12.0;
            rows.push(HelpRow::Card { q: ql, a: al, y: total_h, h });
            total_h += h + 12.0;
        }
    }
    let max_scroll = (total_h + 10.0 - pane.height()).max(0.0);
    if ui.rect_contains_pointer(pane) && !edit_blocked {
        let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if dy != 0.0 { dstate.help_scroll -= dy; }
    }
    dstate.help_scroll = dstate.help_scroll.clamp(0.0, max_scroll);
    let scroll = dstate.help_scroll;
    if groups.is_empty() {
        // Python: 没有匹配的问题。 (color #667085, 12px)
        widgets::text(&cp, pos2(pane.left() + 14.0, pane.top() + 20.0), Align2::LEFT_CENTER, "没有匹配的问题。", theme::regular(12.0), Color32::from_rgb(0x66, 0x70, 0x85));
    }
    for row in &rows {
        match row {
            HelpRow::Heading { text, y } => {
                let ty = pane.top() + 10.0 + *y - scroll;
                if ty + 12.0 < pane.top() || ty - 12.0 > pane.bottom() { continue; }
                widgets::text(&cp, pos2(pane.left() + 14.0, ty + 9.0), Align2::LEFT_CENTER, *text, hf.clone(), Color32::from_rgb(0x47, 0x54, 0x67));
            }
            HelpRow::Card { q, a, y, h } => {
                let qr = Rect::from_min_size(pos2(pane.left() + 12.0, pane.top() + 10.0 + *y - scroll), vec2(card_w, *h));
                if qr.bottom() < pane.top() - 2.0 || qr.top() > pane.bottom() + 2.0 { continue; }
                card(&cp, qr);
                let mut ty = qr.top() + 24.0;
                for line in q {
                    widgets::text(&cp, pos2(qr.left() + 14.0, ty), Align2::LEFT_CENTER, line, qf.clone(), INK);
                    ty += 20.0;
                }
                ty += 5.0;
                for line in a {
                    widgets::text(&cp, pos2(qr.left() + 14.0, ty), Align2::LEFT_CENTER, line, af.clone(), Color32::from_rgb(0x47, 0x54, 0x67));
                    ty += 19.0;
                }
            }
        }
    }
    if max_scroll > 0.0 {
        // thin scrollbar of the answer sheet (visible only while the content is taller than the pane)
        let track = Rect::from_min_size(pos2(pane.right() - 8.0, pane.top() + 4.0), vec2(4.0, pane.height() - 8.0));
        cp.rect_filled(track, CornerRadius::same(2), Color32::from_rgb(0xDD, 0xE3, 0xEA));
        let thumb_h = (track.height() * track.height() / total_h).max(24.0).min(track.height());
        let frac = (scroll / max_scroll).clamp(0.0, 1.0);
        let ty = track.top() + (track.height() - thumb_h) * frac;
        cp.rect_filled(Rect::from_min_size(pos2(track.left(), ty), vec2(4.0, thumb_h)), CornerRadius::same(2), Color32::from_rgb(0xB0, 0xBC, 0xCB));
    }
    let btn = Rect::from_min_size(pos2(rect.right() - 24.0 - 64.0, rect.bottom() - 50.0), vec2(64.0, 30.0));
    if primary(ui, p, btn, "关闭", ui.id().with("help_close")) && !edit_blocked { return Some(DialogResult::Close); }
    // draw (or clear) the popup; it is a foreground Area over the whole window and grabs the pointer
    edit_ctx_paint(ui, &mut dstate.help_edit_ctx, field_id, &dstate.help_search, *clipboard_has_text);
    // the swallowed press is over once the primary button is up and its release frame has passed
    let (pd, pr) = ui.ctx().input(|i| (i.pointer.primary_down(), i.pointer.any_released()));
    if dstate.help_edit_ctx.swallow_click && !pd && !pr { dstate.help_edit_ctx.swallow_click = false; }
    None
}

/// compact_settings.SettingsDialog._fmt_reading (315–324): None → "—"; `places` None picks 3/2/1 decimals by
/// magnitude (< 1 / < 10 / ≥ 10); the unit follows with a space when non-empty; require_unit with an empty unit → "—".
/// Probed against the Python reference (offscreen, SettingsDialog._fmt_reading): 0.9999 → "1.000 sccm",
/// 22.35/1 → "22.4 °C", 5.25/1 → "5.2 °C", 12.34/1 with an empty unit + require_unit → "—", 1.2345/1 no unit → "1.2".
pub fn dash_fmt_reading(value: Option<f64>, places: Option<usize>, unit: &str, require_unit: bool) -> String {
    let Some(v) = value else { return "—".into(); };
    if require_unit && unit.is_empty() { return "—".into(); }
    let places = places.unwrap_or_else(|| { let m = v.abs(); if m < 1.0 { 3 } else if m < 10.0 { 2 } else { 1 } });
    let text = format!("{v:.places$}");
    if unit.is_empty() { text } else { format!("{text} {unit}") }
}

/// compact_settings.SettingsDialog._dash_units (341–351): (volumetric, mass, total) units from the snapshot's data
/// table. Keys are tried in Python's order — volumetric: "volumetric", "volu flow"; mass: "mass", "mass flow";
/// total: "mass total", "total" — and an absent entry, an empty unit or "_" falls through to the next key.
pub fn dash_units(table: Option<&std::collections::BTreeMap<String, alicat_core::protocol::DataTableRow>>) -> (String, String, String) {
    let pick = |names: &[&str]| -> String {
        let Some(t) = table else { return String::new(); };
        for n in names {
            if let Some(e) = t.get(*n) { let u = e.unit.trim(); if !u.is_empty() && u != "_" { return u.to_string(); } }
        }
        String::new()
    };
    (pick(&["volumetric", "volu flow"]), pick(&["mass", "mass flow"]), pick(&["mass total", "total"]))
}

/// compact_settings.SettingsDialog._dash_values (352–372): (full name, the eleven value cells in DASH_COLUMNS
/// order): [Unit, 串口, 表压, 温度, 体积流量, 质量流量, 累计, 工作点, 气体, 状态, 延迟].
/// A missing snapshot behaves like Python's getattr(None, …): dashes / 离线; gas falls back to "—"; the work point
/// is abs(mass_flow)/full_scale×100 with 0 decimals when full_scale is non-zero and mass_flow is present; latency
/// prints "{:.0} ms" only when it is present and non-zero. Probed against the Python reference for four snapshots.
pub fn dash_values(device: &alicat_core::model::DeviceConfig, snap: Option<&alicat_core::model::DeviceSnapshot>) -> (String, [String; 11]) {
    let units = dash_units(snap.map(|s| &s.data_table));
    let full_name = if device.label.is_empty() { device.id.clone() } else { device.label.clone() };
    let unit_id = if device.unit_id.is_empty() { "?".to_string() } else { device.unit_id.clone() };
    let port = if device.port_id.is_empty() { "—".to_string() } else { device.port_id.clone() };
    let pressure = alicat_core::units::format_gauge(snap.and_then(|s| s.pressure), snap.and_then(|s| s.gauge_zero));
    let temperature = dash_fmt_reading(snap.and_then(|s| s.temperature), Some(1), "°C", false);
    let volumetric = dash_fmt_reading(snap.and_then(|s| s.volumetric_flow), None, &units.0, true);
    let mass = dash_fmt_reading(snap.and_then(|s| s.mass_flow), None, &units.1, true);
    let total = dash_fmt_reading(snap.and_then(|s| s.total), Some(1), &units.2, true);
    let workpoint = match snap.and_then(|s| s.mass_flow) {
        Some(v) if device.full_scale != 0.0 => format!("{:.0}%", (v.abs() / device.full_scale * 100.0)),
        _ => "—".to_string(),
    };
    let gas = match snap.map(|s| s.gas.as_str()).unwrap_or("") { "" => "—".to_string(), g => g.to_string() };
    let status = if snap.map(|s| s.online).unwrap_or(false) { "在线" } else { "离线" }.to_string();
    let latency = match snap.and_then(|s| s.latency_ms) { Some(l) if l != 0.0 => format!("{l:.0} ms"), _ => "—".to_string() };
    (full_name, [unit_id, port, pressure, temperature, volumetric, mass, total, workpoint, gas, status, latency])
}

/// compact_settings._refresh_dashboard (298): the 设备 cell shows the part of the full name before the first "·"
/// (trimmed), or the full name when that part is empty.
pub fn dash_shown_name(full_name: &str) -> String {
    let head = full_name.split('·').next().unwrap_or("").trim();
    if head.is_empty() { full_name.to_string() } else { head.to_string() }
}

/// compact_settings._dashboard_show_total (309–313): the 累计 column is shown only when a configured device's
/// snapshot carries a total (None → hidden).
pub fn dashboard_show_total(devices: &[alicat_core::model::DeviceConfig], snapshots: &[alicat_core::model::DeviceSnapshot]) -> bool {
    devices.iter().any(|d| snapshots.iter().find(|s| s.device_id == d.id).map(|s| s.total.is_some()).unwrap_or(false))
}

/// compact_settings.DASH_COLUMNS / DASH_WIDTHS (30–34): the fixed columns laid out from the table's right edge
/// (header, width px, index into dash_values' cells). The trailing empty header is the per-row 设置 button (56 px).
const DASH_FIXED_RIGHT: [(&str, f32, usize); 11] = [
    ("延迟", 58.0, 10), ("状态", 54.0, 9), ("气体", 50.0, 8), ("工作点", 74.0, 7), ("累计", 96.0, 6),
    ("质量流量", 88.0, 5), ("体积流量", 84.0, 4), ("温度", 66.0, 3), ("表压", 74.0, 2), ("串口", 78.0, 1), ("Unit", 52.0, 0),
];
/// The dashboard table sits 14 px inside the 设备与数据源 card (Python dashboardStrip margins 14,10,14,10).
pub const DASH_TABLE_MARGIN: f32 = 14.0;
/// compact_settings dashAction button width.
pub const DASH_SETTINGS_BUTTON_W: f32 = 56.0;

/// The dashboard column layout inside the 设备与数据源 card: the 设置 button sits at card.right − 14 − 56; the fixed
/// columns fill leftwards from its left in DASH_COLUMNS order (累计 only while show_total); the 设备 column takes
/// the remaining width (Qt's Stretch section 0 — hiding 累计 widens 设备 by 96 px and leaves every other column
/// where it is). Returns (columns left→right as (label, centre x, width, value index), 设备 column right edge).
pub fn dashboard_columns(card: Rect, show_total: bool) -> (Vec<(&'static str, f32, f32, usize)>, f32) {
    let mut cursor = card.right() - DASH_TABLE_MARGIN - DASH_SETTINGS_BUTTON_W;
    let mut cols: Vec<(&'static str, f32, f32, usize)> = Vec::new();
    for (label, w, idx) in DASH_FIXED_RIGHT {
        if label == "累计" && !show_total { continue; }
        cols.push((label, cursor - w / 2.0, w, idx));
        cursor -= w;
    }
    cols.reverse();
    (cols, cursor)
}

/// compact_settings.SettingsDialog._add_device (397–408): append a new device to the dialog's working copy —
/// id dev1..dev99 (first free), label 新设备, gas N2, port = the first configured port group's id (or "bus1" when
/// there is none), unit id = the first unused letter A..Z (uppercased comparison, "A" when all are taken), unit
/// SCCM, full_scale 100, max_setpoint 100, gas_check true; every other field stays DeviceConfig::default().
/// Also appends a mapping row for it, like Python's MappingConfig(device_id, column=_default_mapping_column()) +
/// _reload_mapping_table(): the column is the first available column letter (uppercased) not used by the current
/// mapping rows, else "A" — but as with the combo _append_mapping_row builds, the row stays 未关联 ("") when that
/// value is not one of the available choices (no workbook columns → 尚未加载 Excel, header "—"); the header is the
/// available header of the chosen column, scale "1", offset "0", blank "error". The new last row gets selected.
/// The mapping rows are created lazily from cfg + available columns the first time a device is added or removed.
pub fn settings_add_device(dstate: &mut DialogState, cfg: &AppConfig, available: &[(String, String)]) {
    let mut devices = dstate.devices_draft.clone().unwrap_or_else(|| cfg.devices.clone());
    let ids: std::collections::BTreeSet<String> = devices.iter().map(|d| d.id.clone()).collect();
    let device_id = (1..100).map(|n| format!("dev{n}")).find(|id| !ids.contains(id)).unwrap_or_else(|| "dev100".to_string());
    let used_units: std::collections::BTreeSet<String> = devices.iter().map(|d| d.unit_id.to_uppercase()).collect();
    let unit_id = ('A'..='Z').map(|c| c.to_string()).find(|c| !used_units.contains(c)).unwrap_or_else(|| "A".to_string());
    let port_id = cfg.ports.first().map(|p| p.id.clone()).unwrap_or_else(|| "bus1".to_string());
    let mut dev = alicat_core::model::DeviceConfig::default();
    dev.id = device_id.clone(); dev.label = "新设备".into(); dev.gas = "N2".into(); dev.port_id = port_id;
    dev.unit_id = unit_id; dev.unit = "SCCM".into(); dev.full_scale = 100.0; dev.max_setpoint = 100.0; dev.gas_check = true;
    devices.push(dev);
    let new_len = devices.len();
    dstate.devices_draft = Some(devices);
    let mut excel = dstate.excel_draft.clone().unwrap_or_else(|| ExcelDraft::from_cfg(cfg, available));
    let used_cols: std::collections::BTreeSet<String> = excel.rows.iter().map(|r| r.column.trim().to_uppercase()).filter(|c| !c.is_empty()).collect();
    // _default_mapping_column: first available column whose upper-cased letter is not used, else "A".
    let wanted = available.iter().map(|(letter, _)| letter.to_uppercase()).find(|l| !used_cols.contains(l)).unwrap_or_else(|| "A".to_string());
    // QComboBox.findData(wanted) is case-sensitive: an unavailable wanted value falls back to item 0 (data "").
    let (column, header) = match available.iter().find(|(letter, _)| *letter == wanted) {
        Some((letter, head)) => (letter.clone(), head.clone()),
        None => (String::new(), if available.is_empty() { "—".to_string() } else { String::new() }),
    };
    excel.rows.push(MappingDraft { device_id, column, header, scale: "1".into(), offset: "0".into(), blank: "error".into() });
    dstate.excel_draft = Some(excel);
    dstate.dash_selected = Some(new_len - 1);
}

/// compact_settings.SettingsDialog._remove_device (409–420): a valid selected row with fewer than two devices
/// opens the information box 「删除设备」/「至少保留一台设备。」 and changes nothing (the 删除设备 button itself is
/// disabled while only one device is configured); otherwise the device at that row and its mapping rows are removed
/// from the working copy and the selection is cleared. A row out of range does nothing (Python returns early).
pub fn settings_remove_device(dstate: &mut DialogState, cfg: &AppConfig, available: &[(String, String)], row: usize) {
    let mut devices = dstate.devices_draft.clone().unwrap_or_else(|| cfg.devices.clone());
    if row >= devices.len() { return; }
    if devices.len() <= 1 {
        dstate.error_prompt = Some(("删除设备".into(), vec!["至少保留一台设备。".into()]));
        return;
    }
    let device_id = devices.remove(row).id;
    dstate.devices_draft = Some(devices);
    let mut excel = dstate.excel_draft.clone().unwrap_or_else(|| ExcelDraft::from_cfg(cfg, available));
    excel.rows.retain(|r| r.device_id != device_id);
    dstate.excel_draft = Some(excel);
    dstate.dash_selected = None;
}

/// compact_settings._refresh_dashboard: the dashboard strip grows with the device count. Rust rows sit 36 px
/// apart from card.top+92 and four rows fit the base 214 px card; each further device adds 36 px to the card and
/// shifts the tab row / tab content down by the same amount. The real (non-dialog_only) Settings dialog rect grows
/// by this extra height as well (main_view::dialog_size) so the tab pages keep their full 399 px height.
pub fn settings_dialog_extra_for(device_count: usize) -> f32 {
    if device_count > 4 { (device_count - 4) as f32 * 36.0 } else { 0.0 }
}

fn paint_settings(ui: &mut Ui, rect: Rect, p: &egui::Painter, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    // Part 196: QMenu mouse grab — while any Settings numeric-field spin menu is open (or the release of the press that
    // closed it is still pending) the dialog's own widgets ignore pointer input and the wheel: header, dashboard
    // buttons/rows/设置, tabs, the footer buttons and the two-option CleanCombo lists. The six spin fields themselves
    // (显示/安全 pages) treat all the others as blocking (others_blocked inside the page painters).
    let edit_blocked = dstate.settings_edit_blocked();
    if edit_blocked { dstate.set_combo_popup = None; }
    if header(ui, p, rect, "全局设置") && !edit_blocked { return Some(DialogResult::Close); }
    let mut result: Option<DialogResult> = None;
    let left = rect.left() + 24.0;
    let full_w = rect.width() - 48.0;
    // ------------------------------------------------ devices & data sources (compact_settings._build_dashboard /
    // _refresh_dashboard / _dash_values + _add_device / _remove_device): a live table of the configured devices —
    // 设备 (short name, tooltip = full label) · Unit · 串口 · 表压 (format_gauge against the captured zero) · 温度 ·
    // 体积流量 · 质量流量 · 累计 (only while a snapshot carries a total) · 工作点 · 气体 · 状态 · 延迟 + the per-row
    // 设置 button. Values come from state.snapshots by device id every frame; the device list and the mapping rows
    // come from the dialog's working copy once 添加设备/删除设备 changed them (devices_draft / excel_draft), else cfg.
    // compact_settings._refresh_dashboard sizes the dashboard table from the device count (32 + 30*max(1,n)) and
    // the card/layout around it grows; Rust rows sit 36 px apart from card.top+92 and four rows fit the old fixed
    // 214 px card. Each further device adds 36 px to the card and pushes the tab row and the tab content down by
    // the same amount (the dialog height 807 and its footer stay fixed).
    let n_devices0 = dstate.devices_draft.as_ref().map(|v| v.len()).unwrap_or(state.cfg.devices.len());
    let dash_extra = settings_dialog_extra_for(n_devices0);
    let dev_card = Rect::from_min_size(pos2(left, rect.top() + 58.0), vec2(full_w, 214.0 + dash_extra));
    card(p, dev_card);
    widgets::text(p, pos2(dev_card.left() + 20.0, dev_card.top() + 24.0), Align2::LEFT_CENTER, "设备与数据源", theme::semibold(13.0), INK);
    let add_btn = Rect::from_min_size(pos2(dev_card.right() - 20.0 - 80.0 - 10.0 - 80.0, dev_card.top() + 12.0), vec2(80.0, 30.0));
    let del_btn = Rect::from_min_size(pos2(add_btn.right() + 10.0, dev_card.top() + 12.0), vec2(80.0, 30.0));
    let devices_before = dstate.devices_draft.as_ref().map(|v| v.len()).unwrap_or(state.cfg.devices.len());
    if ghost(ui, p, add_btn, "添加设备", true, ui.id().with("set_add_dev")) && !edit_blocked {
        let available = available_columns(&state.cfg, state.workbook.as_ref());
        settings_add_device(dstate, &state.cfg, &available);
    }
    // _refresh_dashboard 308: 删除设备 is disabled while only one device is configured (len(ids) > 1).
    if ghost(ui, p, del_btn, "删除设备", devices_before > 1, ui.id().with("set_del_dev")) && !edit_blocked {
        if let Some(row) = dstate.dash_selected {
            if row < devices_before {
                let available = available_columns(&state.cfg, state.workbook.as_ref());
                settings_remove_device(dstate, &state.cfg, &available, row);
            }
        }
    }
    let devices: Vec<alicat_core::model::DeviceConfig> = dstate.devices_draft.clone().unwrap_or_else(|| state.cfg.devices.clone());
    let show_total = dashboard_show_total(&devices, &state.snapshots);
    let (dash_cols, name_right) = dashboard_columns(dev_card, show_total);
    let name_x = dev_card.left() + 22.0;
    let name_avail = (name_right - name_x - 6.0).max(20.0);
    widgets::text(p, pos2(name_x, dev_card.top() + 60.0), Align2::LEFT_CENTER, "设备", theme::regular(11.5), MUTED);
    for (label, cx, _w, _idx) in &dash_cols {
        widgets::text(p, pos2(*cx, dev_card.top() + 60.0), Align2::CENTER_CENTER, label, theme::regular(11.5), MUTED);
    }
    p.line_segment([pos2(dev_card.left() + 16.0, dev_card.top() + 74.0), pos2(dev_card.right() - 16.0, dev_card.top() + 74.0)], Stroke::new(1.0, LINE));
    for (i, device) in devices.iter().enumerate() {
        let cy = dev_card.top() + 92.0 + i as f32 * 36.0;
        if cy + 13.0 > dev_card.bottom() { break; }
        let row_y = cy - 18.0;
        // QTableWidget row selection (dash_table SelectRows/SingleSelection; item:selected background #EFF4FF):
        // clicking anywhere on the row selects it for 删除设备. Registered before the 设置 button, which wins the
        // hit test inside its own rect (later widget).
        let row_rect = Rect::from_min_max(pos2(dev_card.left() + 14.0, cy - 15.0), pos2(dev_card.right() - 14.0, cy + 15.0));
        let row_resp = ui.interact(row_rect, ui.id().with(("set_dash_row", i)), Sense::click());
        if row_resp.clicked() && !edit_blocked { dstate.dash_selected = Some(i); }
        if dstate.dash_selected == Some(i) { p.rect_filled(row_rect, CornerRadius::ZERO, Color32::from_rgb(0xEF, 0xF4, 0xFF)); }
        let snap = state.snapshots.iter().find(|s| s.device_id == device.id);
        let (full_name, values) = dash_values(device, snap);
        let shown = dash_shown_name(&full_name);
        // QTableWidgetItem.setToolTip(full_name) on the 设备 cell.
        let name_rect = Rect::from_min_size(pos2(name_x, cy - 14.0), vec2(name_avail, 28.0));
        let _ = ui.interact(name_rect, ui.id().with(("set_dash_name", i)), Sense::hover()).on_hover_text(&full_name);
        widgets::text(p, pos2(name_x, cy), Align2::LEFT_CENTER, &widgets::elide(ui, &shown, &theme::regular(12.5), name_avail), theme::regular(12.5), INK);
        for (_label, cx, _w, idx) in &dash_cols {
            widgets::text(p, pos2(*cx, cy), Align2::CENTER_CENTER, &values[*idx], theme::regular(12.5), INK);
        }
        let b = Rect::from_min_size(pos2(dev_card.right() - DASH_TABLE_MARGIN - DASH_SETTINGS_BUTTON_W, cy - 13.0), vec2(DASH_SETTINGS_BUTTON_W, 26.0));
        if ghost(ui, p, b, "设置", true, ui.id().with(("set_dev_btn", i))) && !edit_blocked {
            // compact_settings._edit_device 373–392: the device dialog runs on the settings working copy (this row's
            // device + its mapping rows), returns here on 保存/应用 and never writes state.cfg by itself. i is the
            // index in that working list (devices_draft or cfg.devices), which is what paint_device lists.
            dstate.device_tab = i;
            dstate.device_from_settings = true;
            result = Some(DialogResult::OpenDevice(i));
        }
        if i + 1 < devices.len() {
            let ly = row_y + 36.0;
            p.line_segment([pos2(dev_card.left() + 16.0, ly), pos2(dev_card.right() - 16.0, ly)], Stroke::new(1.0, Color32::from_rgb(0xEF, 0xF2, 0xF7)));
        }
    }

    // ------------------------------------------------ tabs
    let tabs = ["串口", "Excel", "安全", "显示", "运行"];
    let mut tx = left;
    let tab_y = rect.top() + 290.0 + dash_extra;
    for (i, label) in tabs.iter().enumerate() {
        let f = if dstate.settings_tab == i { theme::medium(13.0) } else { theme::regular(13.0) };
        let tw = widgets::text_width(ui, label, &f).max(28.0);
        let r = Rect::from_min_size(pos2(tx, tab_y), vec2(tw + 22.0, 30.0));
        let resp = ui.interact(r, ui.id().with(("set_tab", i)), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        widgets::text(p, pos2(r.center().x, r.center().y), Align2::CENTER_CENTER, label, f.clone(), if dstate.settings_tab == i { ACCENT } else { INK });
        if dstate.settings_tab == i {
            p.line_segment([pos2(r.center().x - tw / 2.0, r.bottom() - 1.0), pos2(r.center().x + tw / 2.0, r.bottom() - 1.0)], Stroke::new(2.0, ACCENT));
        }
        if resp.clicked() && !edit_blocked { dstate.settings_tab = i; dstate.dev_src_popup = None; dstate.excel_src_popup = None; dstate.set_combo_popup = None; }
        tx += tw + 34.0;
    }
    p.line_segment([pos2(left, tab_y + 30.0), pos2(rect.right() - 24.0, tab_y + 30.0)], Stroke::new(1.0, LINE));

    // ------------------------------------------------ tab content
    let content = Rect::from_min_max(pos2(left, rect.top() + 332.0 + dash_extra), pos2(rect.right() - 24.0, rect.bottom() - 76.0));
    card(p, content);
    match dstate.settings_tab {
        0 => { if let Some(res) = paint_settings_serial(ui, p, content, state, dstate) { result = Some(res); } }
        1 => { if let Some(res) = paint_settings_excel(ui, p, content, state, dstate) { result = Some(res); } }
        2 => { if let Some(res) = paint_settings_safety(ui, p, content, state, dstate) { result = Some(res); } }
        3 => { if let Some(res) = paint_settings_display(ui, p, content, state, dstate) { result = Some(res); } }
        _ => { if let Some(res) = paint_settings_runtime(ui, p, content, state) { result = Some(res); } }
    }

    // ------------------------------------------------ footer
    let save = Rect::from_min_size(pos2(rect.right() - 24.0 - 56.0, rect.bottom() - 52.0), vec2(56.0, 30.0));
    let apply = Rect::from_min_size(pos2(save.left() - 12.0 - 56.0, save.top()), vec2(56.0, 30.0));
    let cancel = Rect::from_min_size(pos2(apply.left() - 12.0 - 56.0, save.top()), vec2(56.0, 30.0));
    if ghost(ui, p, cancel, "取消", true, ui.id().with("set_cancel")) && !edit_blocked { return Some(DialogResult::Close); }
    // compact_settings.apply_changes 697–702: after a successful「应用」the button reads「已应用」for 1200 ms
    // (QTimer.singleShot(1200, … setText("应用"))). main_view sets settings_applied_at on success; expire it here and
    // keep repainting until then so the label returns to「应用」.
    if let Some(t) = dstate.settings_applied_at {
        let elapsed = t.elapsed();
        if elapsed >= std::time::Duration::from_millis(1200) { dstate.settings_applied_at = None; }
        else { ui.ctx().request_repaint_after(std::time::Duration::from_millis(1200) - elapsed); }
    }
    let apply_label = if dstate.settings_applied_at.is_some() { "已应用" } else { "应用" };
    let apply_clicked = ghost(ui, p, apply, apply_label, true, ui.id().with("set_apply")) && !edit_blocked;
    // Enter presses the default 保存 button (compact_settings 81 save.setDefault(True)): same path as the click.
    let enter_save = std::mem::take(&mut dstate.enter_save);
    let save_clicked = (primary(ui, p, save, "保存", ui.id().with("set_save")) || enter_save) && !edit_blocked;
    if let Some(err) = &dstate.error { widgets::text(p, pos2(cancel.left() - 12.0, save.center().y), Align2::RIGHT_CENTER, &widgets::elide(ui, err, &theme::regular(11.5), 460.0), theme::regular(11.5), ERROR); }
    if save_clicked || apply_clicked {
        // accept() (保存) closes the settings dialog on success; apply_changes() (应用) keeps it open and flashes
        // 「已应用」— remember which button produced the result for main_view, and clear an older flash.
        dstate.settings_apply_requested = apply_clicked && !save_clicked;
        dstate.settings_applied_at = None;
        dstate.dev_src_popup = None; dstate.excel_src_popup = None; dstate.set_combo_popup = None;
        if dstate.settings_tab == 0 {
            if let Some(draft) = dstate.serial_draft.clone() { return Some(DialogResult::SaveSerial(draft.rows)); }
        } else if dstate.settings_tab == 2 {
            if let Some(draft) = dstate.safety_draft.clone() { return Some(DialogResult::SaveSafety(draft)); }
        } else if dstate.settings_tab == 3 {
            if let Some(draft) = dstate.display_draft.clone() { return Some(DialogResult::SaveDisplay(draft)); }
        } else if dstate.settings_tab == 1 {
            if let Some(draft) = dstate.excel_draft.clone() { return Some(DialogResult::SaveExcel(draft)); }
        } else {
            // 运行 (runtime) page is read-only, but 保存/应用 is not: compact_settings.SettingsDialog._save 671–696
            // calls _collect 706–746, which rebuilds the config from EVERY page regardless of the visible tab, then
            // validate_config + save_config. Emit the collect-everything result (main_view applies all drafts).
            return Some(DialogResult::SaveSettings);
        }
    }
    // ---------------------------------------------- open Excel-page 来源列 dropdown list (drawn last: on top)
    // CleanCombo list for the row recorded by paint_settings_excel: painted after the footer with the window-level
    // painter so it overlays the footer buttons and rows below; picking runs sync_header on that excel_draft row
    // (header = dict(available_columns).get(currentData, ""), so 未关联/unknown keys clear the header text) and closes
    // the list. Enter with the list open picks the highlighted row (main_view suppresses the default 保存); Esc closes
    // only the list; a click outside closes it without swallowing the click.
    if result.is_none() {
        if let (Some(pop), Some(field)) = (dstate.excel_src_popup.clone(), dstate.excel_src_popup_field) {
            let opts = dstate.excel_src_popup_options.clone();
            if !opts.is_empty() && pop.row < dstate.excel_draft.as_ref().map(|e| e.rows.len()).unwrap_or(0) {
                let mut pstate = SrcComboPopup { active: pop.active.min(opts.len() - 1), scroll: pop.scroll };
                let (picked, close) = paint_clean_combo_popup(ui, field, &opts, rect, &mut pstate);
                if let Some(i) = picked {
                    if let Some(row) = dstate.excel_draft.as_mut().and_then(|e| e.rows.get_mut(pop.row)) {
                        row.column = opts[i].0.clone();
                        let avail_here = available_columns(&state.cfg, state.workbook.as_ref());
                        // sync_header (compact_settings 585–590): header = dict(self.available_columns).get(cb.currentData(), "")
                        row.header = avail_here.iter().find(|(k, _)| *k == row.column).map(|(_, h)| h.clone()).unwrap_or_default();
                    }
                    dstate.excel_src_popup = None;
                } else if close {
                    dstate.excel_src_popup = None;
                } else if let Some(p) = dstate.excel_src_popup.as_mut() {
                    p.active = pstate.active; p.scroll = pstate.scroll;
                }
            }
        }
    }
    // ---------------------------------------------- open 显示/安全 simple-combo list (CleanCombo; drawn last)
    // 界面缩放 (显示) / 写入失败时 / 窗口崩溃/失联时 (安全): two-option CleanCombo lists recorded by their page
    // (set_combo_field / set_combo_options hold the open owner's field rect and option labels). Painted after the
    // footer with the window-level painter so the list overlays the footer; picking a row writes the stored value
    // (auto/manual, shut_all/hold, zero/keep) into the matching draft field and closes; clicking outside closes it
    // without swallowing the click (the other combo's field then opens its own list in the same frame). Enter with a
    // list open picks the highlighted row instead of pressing 保存 (main_view); Esc closes only the list.
    if result.is_none() && !edit_blocked {
        if let (Some(pop), Some(field)) = (dstate.set_combo_popup.clone(), dstate.set_combo_field) {
            let opts = dstate.set_combo_options.clone();
            if !opts.is_empty() {
                let mut pstate = SrcComboPopup { active: pop.active.min(opts.len() - 1), scroll: pop.scroll };
                let (picked, close) = paint_clean_combo_popup(ui, field, &opts, rect, &mut pstate);
                if let Some(i) = picked {
                    let key = opts[i].0.clone();
                    match pop.which {
                        SetCombo::DisplayScaleMode => { if let Some(dd) = dstate.display_draft.as_mut() { dd.scale_mode = key; } }
                        SetCombo::SafetyOnFailure => { if let Some(sd) = dstate.safety_draft.as_mut() { sd.on_failure = key; } }
                        SetCombo::SafetyCrash => { if let Some(sd) = dstate.safety_draft.as_mut() { sd.crash_policy = key; } }
                        SetCombo::SerialProtocol(row) => { if let Some(sd) = dstate.serial_draft.as_mut() { if let Some(port) = sd.rows.get_mut(row) { port.protocol = key; } } }
                    }
                    dstate.set_combo_popup = None;
                } else if close {
                    dstate.set_combo_popup = None;
                } else if let Some(sp) = dstate.set_combo_popup.as_mut() {
                    sp.active = pstate.active; sp.scroll = pstate.scroll;
                }
            }
        }
    }
    result
}

/// Geometry of the 「需要重启」 message box (compact_settings.SettingsDialog._save QMessageBox) painted over the
/// still-open settings dialog: a 440×188 card centred in the window; returns (card, restart button, later button).
/// The two buttons are 78×30 at the card's bottom-right: primary 重启 on the left, ghost 稍后 on the right
/// (Python adds 重启 (AcceptRole) first and 稍后 (RejectRole) second).
pub fn restart_prompt_layout(window: Rect) -> (Rect, Rect, Rect) {
    let card = Rect::from_center_size(window.center(), vec2(440.0_f32.min(window.width() - 24.0), 188.0_f32.min(window.height() - 24.0)));
    let btn_w = 78.0_f32; let btn_h = 30.0_f32;
    let by = card.bottom() - 20.0 - btn_h;
    let later = Rect::from_min_size(pos2(card.right() - 22.0 - btn_w, by), vec2(btn_w, btn_h));
    let restart = Rect::from_min_size(pos2(later.left() - 10.0 - btn_w, by), vec2(btn_w, btn_h));
    (card, restart, later)
}

/// compact_settings.SettingsDialog._save 687–695: after a successful save that changed (ui_scale_mode, ui_scale)
/// Python shows QMessageBox(self) with window title 「需要重启」, text 「界面缩放已修改，需要重启软件后生效。」,
/// informativeText 「现在重启，还是稍后手动重启？」 and buttons 「重启」(AcceptRole) / 「稍后」(RejectRole).
/// Here the box is painted as a modal layer over the whole window: the scrim swallows every click that is not on
/// one of the two buttons (later widgets win egui's hit test, so the settings dialog underneath is inert).
/// Typography/colours follow the Rust dialog style (white card, radius 12, #D0D5DD border), not Qt's native
/// Windows MessageBox metrics. Esc is handled by MainView as 稍后 (QMessageBox's reject button).
pub fn paint_restart_prompt(ui: &mut Ui, rect: Rect) -> Option<DialogResult> {
    let _ = ui.interact(rect, ui.id().with("restart_prompt_scrim"), Sense::click());
    let p = ui.painter_at(rect);
    p.rect_filled(rect, CornerRadius::ZERO, Color32::from_black_alpha(80));
    let (card, restart, later) = restart_prompt_layout(rect);
    widgets::rounded(&p, card, 12, SURFACE, Some(Color32::from_rgb(0xD0, 0xD5, 0xDD)));
    widgets::text(&p, pos2(card.left() + 22.0, card.top() + 24.0), Align2::LEFT_CENTER, "需要重启", theme::semibold(15.0), INK);
    widgets::text(&p, pos2(card.left() + 22.0, card.top() + 62.0), Align2::LEFT_CENTER, "界面缩放已修改，需要重启软件后生效。", theme::regular(12.5), INK);
    widgets::text(&p, pos2(card.left() + 22.0, card.top() + 86.0), Align2::LEFT_CENTER, "现在重启，还是稍后手动重启？", theme::regular(12.5), MUTED);
    let mut result = None;
    if primary(ui, &p, restart, "重启", ui.id().with("restart_prompt_restart")) { result = Some(DialogResult::RestartNow); }
    if ghost(ui, &p, later, "稍后", true, ui.id().with("restart_prompt_later")) && result.is_none() { result = Some(DialogResult::RestartLater); }
    result
}

/// compact_settings.SettingsDialog._save 675/679: QMessageBox.critical(self, title, text) — a critical message
/// box with its single OK button. The offscreen PySide6 probe of QMessageBox(QMessageBox.Critical, …, QMessageBox.Ok)
/// read button(Ok).text() == "OK" (no translator installed). Painted in the Rust dialog style (white card,
/// radius 12, #D0D5DD border) over a modal scrim like the 「需要重启」 prompt; title 15 px semibold and one
/// regular 12.5 px line per error (first 10, long lines elided). Esc / Enter / Space are handled by MainView.
pub fn error_prompt_layout(rect: Rect, line_count: usize) -> (Rect, Rect) {
    let n = line_count.clamp(1, 10) as f32;
    let w = 460.0_f32.min((rect.width() - 24.0).max(120.0));
    let h = 74.0 + n * 21.0 + 54.0;
    let card = Rect::from_center_size(rect.center(), vec2(w, h));
    let ok = Rect::from_min_size(pos2(card.right() - 22.0 - 76.0, card.bottom() - 22.0 - 30.0), vec2(76.0, 30.0));
    (card, ok)
}

pub fn paint_error_prompt(ui: &mut Ui, rect: Rect, title: &str, lines: &[String]) -> Option<DialogResult> {
    let _ = ui.interact(rect, ui.id().with("error_prompt_scrim"), Sense::click());
    let p = ui.painter_at(rect);
    p.rect_filled(rect, CornerRadius::ZERO, Color32::from_black_alpha(80));
    let (card, ok) = error_prompt_layout(rect, lines.len());
    widgets::rounded(&p, card, 12, SURFACE, Some(Color32::from_rgb(0xD0, 0xD5, 0xDD)));
    widgets::text(&p, pos2(card.left() + 22.0, card.top() + 24.0), Align2::LEFT_CENTER, title, theme::semibold(15.0), INK);
    let font = theme::regular(12.5);
    for (i, line) in lines.iter().take(10).enumerate() {
        let shown = widgets::elide(ui, line, &font, (card.width() - 44.0).max(20.0));
        widgets::text(&p, pos2(card.left() + 22.0, card.top() + 62.0 + i as f32 * 21.0), Align2::LEFT_CENTER, &shown, font.clone(), INK);
    }
    if primary(ui, &p, ok, "OK", ui.id().with("error_prompt_ok")) { return Some(DialogResult::DismissErrorPrompt); }
    None
}

/// Settings Excel page (compact_settings.SettingsDialog._build_excel 510–541 + _append_mapping_row 545–590 +
/// _collect 721–736): the 数据文件 card (workbook path / 尚未打开 Excel 文件 + the fixed hint 要换文件…) and the
/// 列映射 card with the mapping table. Visible columns (Python hides the 关联 checkbox column 1, and _collect never
/// reads it): 设备 (device label on a tint of its colour, read-only), 来源列 (combo: 未关联（不喂数据） + every
/// available workbook column "letter — header"; click cycles like the other Rust combos; "尚未加载 Excel" disabled
/// while the workbook offers no columns), 表头文字 (centred, read-only, synced to the chosen column's header),
/// 倍率 / 偏移 (numeric text fields) and 空值策略 (text field). Row height 36. When the rows do not fit above the hint
/// the table scrolls vertically like the Python QTableWidget (part 185): the wheel over the table body and the
/// draggable thin scroll bar at the card's right edge move whole rows (excel_table_scroll, px multiple of 36), with a
/// thin indicator only while the rows overflow; only the visible rows are drawn and interactive.
/// The 设备 cell of one 列映射 row: compact_settings._device_label (542–544) resolved in the dialog's working
/// device list (devices_draft once 添加设备/删除设备 or a settings-copy device edit changed it, else cfg.devices);
/// falls back to the raw device_id when the device (or its label) is missing, and returns the device's colour
/// index for the tint (index 0 when unknown). Python uses cfg.devices here, which inside the settings dialog is
/// the working copy — so a freshly added 新设备 shows its label and colour before the settings are saved.
pub fn excel_device_cell(devices: &[alicat_core::model::DeviceConfig], device_id: &str) -> (String, usize) {
    let idx = devices.iter().position(|d| d.id == device_id);
    let mut label = idx.map(|k| devices[k].label.clone()).unwrap_or_default();
    if label.is_empty() { label = device_id.to_string(); }
    (label, idx.unwrap_or(0))
}

/// Excel page 列映射 来源列 combo entries (compact_settings._append_mapping_row 564–590 / sync_header): the
/// 未关联（不喂数据） entry (data "") + every available "key — header" + a fallback entry for a row column that is
/// not offered (label "column — (header or column)"). The current index is the exact case-sensitive match, else 0
/// (Qt's combo.findData). Returns (options, current index, shown label); the caller cycles (index + 1) % len on click
/// and, like sync_header, resets the 表头文字 cell to the available header of the newly chosen key (or "").
pub fn excel_source_options(column: &str, header: &str, available: &[(String, String)]) -> (Vec<(String, String)>, usize, String) {
    let mut options: Vec<(String, String)> = Vec::with_capacity(available.len() + 2);
    options.push((String::new(), "未关联（不喂数据）".to_string()));
    for (k, h) in available { options.push((k.clone(), format!("{k} — {h}"))); }
    if !column.is_empty() && !available.iter().any(|(k, _)| k == column) {
        let hl = if header.is_empty() { column.to_string() } else { header.to_string() };
        options.push((column.to_string(), format!("{column} — {hl}")));
    }
    let cur = options.iter().position(|(k, _)| k == column).unwrap_or(0);
    let shown = options.get(cur).map(|(_, l)| l.clone()).unwrap_or_default();
    (options, cur, shown)
}

fn paint_settings_excel(ui: &mut Ui, p: &egui::Painter, card_rect: Rect, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    let available = available_columns(&state.cfg, state.workbook.as_ref());
    if dstate.excel_draft.is_none() { dstate.excel_draft = Some(ExcelDraft::from_cfg(&state.cfg, &available)); }
    let x0 = card_rect.left() + 20.0;
    // The 设备 column resolves labels/colours in the dialog's working device list (Python cfg.devices is the copy).
    let devices_view: Vec<alicat_core::model::DeviceConfig> = dstate.devices_draft.clone().unwrap_or_else(|| state.cfg.devices.clone());
    // ------------------------------------------------ 数据文件 card
    let file = Rect::from_min_size(card_rect.min, vec2(card_rect.width(), 66.0));
    card(p, file);
    widgets::text(p, pos2(x0, file.top() + 21.0), Align2::LEFT_CENTER, "数据文件", theme::semibold(13.0), INK);
    let path_empty = state.cfg.excel.path.is_empty();
    let path_text = if path_empty { "尚未打开 Excel 文件".to_string() } else { state.cfg.excel.path.clone() };
    let pf = theme::regular(12.5);
    let path_show = widgets::elide(ui, &path_text, &pf, file.width() - 72.0 - 24.0);
    widgets::text(p, pos2(x0 + 72.0, file.top() + 21.0), Align2::LEFT_CENTER, &path_show, pf.clone(), if path_empty { MUTED } else { INK });
    let hint1 = theme::regular(11.5);
    let hint_line = widgets::elide(ui, "要换文件，请用主窗口工具栏的「打开 Excel」。", &hint1, file.width() - 40.0);
    widgets::text(p, pos2(x0, file.top() + 45.0), Align2::LEFT_CENTER, &hint_line, hint1.clone(), MUTED);
    // ------------------------------------------------ 列映射 card
    let map = Rect::from_min_max(pos2(card_rect.left(), file.bottom() + 10.0), card_rect.max);
    card(p, map);
    widgets::text(p, pos2(x0, map.top() + 22.0), Align2::LEFT_CENTER, "列映射", theme::semibold(13.0), INK);
    const COL_DEVICE: f32 = 20.0; const W_DEVICE: f32 = 148.0;
    const COL_SRC: f32 = 178.0; const W_SRC: f32 = 250.0;
    const COL_HEAD: f32 = 438.0; const W_HEAD: f32 = 140.0;
    const COL_SCALE: f32 = 588.0; const W_SCALE: f32 = 96.0;
    const COL_OFFSET: f32 = 694.0; const W_OFFSET: f32 = 96.0;
    const COL_BLANK: f32 = 800.0; const W_BLANK: f32 = 104.0;
    let lx = |c: f32| map.left() + c;
    let hf = theme::regular(11.5);
    let hy = map.top() + 52.0;
    for (label, c, w) in [("设备", COL_DEVICE, W_DEVICE), ("来源列", COL_SRC, W_SRC), ("表头文字", COL_HEAD, W_HEAD), ("倍率", COL_SCALE, W_SCALE), ("偏移", COL_OFFSET, W_OFFSET), ("空值策略", COL_BLANK, W_BLANK)] {
        widgets::text(p, pos2(lx(c) + w / 2.0, hy), Align2::CENTER_CENTER, label, hf.clone(), MUTED);
    }
    p.line_segment([pos2(map.left() + 14.0, map.top() + 68.0), pos2(map.right() - 14.0, map.top() + 68.0)], Stroke::new(1.0, LINE));
    let rows_top = map.top() + 76.0;
    let row_h = 36.0_f32;
    let hint_top = map.bottom() - 30.0;
    // 列映射 table vertical scroll (compact_settings.py 510–541: mapping_table is a QTableWidget with a vertical scroll
    // bar when the rows do not all fit above the hint label; Rust used to stop drawing at hint_top). The offset is
    // snapped to whole rows: wheel over the table body (smooth_scroll_delta, like the diagnostics lists) or dragging
    // the thin bar at the card's right edge (diag_scrollbar) moves by whole rows, so every visible row is complete
    // and its widgets / hit rects stay inside [rows_top, hint_top). An open 来源列 list closes when the table scrolls.
    let n_rows = dstate.excel_draft.as_ref().map(|d| d.rows.len()).unwrap_or(0);
    let view_h = (hint_top - rows_top).max(0.0);
    let visible_rows = (view_h / row_h).floor() as usize;
    let max_top = n_rows.saturating_sub(visible_rows);
    let max_scroll = max_top as f32 * row_h;
    let body = Rect::from_min_max(pos2(map.left(), rows_top), pos2(map.right(), hint_top));
    let hovered = ui.input(|i| i.pointer.hover_pos()).map(|pos| body.contains(pos)).unwrap_or(false);
    // The offset is kept as a continuous wheel target: egui smooths discrete wheel deltas over several frames, so
    // excel_table_scroll accumulates smooth_scroll_delta across frames (no partial delta is lost) and the paint and
    // the bar use the value snapped to the nearest whole row: snap(v).
    let snap = |v: f32| ((v / row_h).round() * row_h).clamp(0.0, max_scroll);
    let prev_drawn = snap(dstate.excel_table_scroll);
    if hovered {
        let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
        if dy != 0.0 { dstate.excel_table_scroll = (dstate.excel_table_scroll - dy).clamp(0.0, max_scroll); }
    }
    dstate.excel_table_scroll = dstate.excel_table_scroll.clamp(0.0, max_scroll);
    let mut table_scroll = snap(dstate.excel_table_scroll);
    if max_scroll > 0.0 {
        let track = Rect::from_min_size(pos2(map.right() - 14.0, rows_top + 2.0), vec2(4.0, (view_h - 4.0).max(8.0)));
        let thumb_h = (track.height() * (visible_rows as f32 * row_h) / (n_rows as f32 * row_h)).max(24.0).min(track.height());
        let dragged = diag_scrollbar(ui, p, ui.id().with("settings_excel_scroll"), track, thumb_h, max_scroll, table_scroll, &mut dstate.excel_scroll_drag);
        let snapped = snap(dragged);
        if (snapped - table_scroll).abs() > 0.001 { dstate.excel_table_scroll = snapped; table_scroll = snapped; }
        dstate.last_excel_scroll_geom = Some((track, thumb_h, max_scroll));
    } else {
        dstate.excel_scroll_drag = None;
        dstate.last_excel_scroll_geom = None;
    }
    if table_scroll != prev_drawn { dstate.excel_src_popup = None; }
    // Excel page 来源列 lists (CleanCombo, part 175): a click on a row's 来源列 field opens that row's dropdown list.
    // The mutable borrow of excel_draft covers the loop, so clicks and the open list's row geometry are collected
    // in locals and applied to dstate afterwards; paint_settings draws the list after the footer.
    let popup_open_row: Option<usize> = dstate.excel_src_popup.as_ref().map(|p| p.row);
    let mut src_click: Option<(usize, usize, usize)> = None;
    let mut popup_field_here: Option<Rect> = None;
    let mut popup_options_here: Vec<(String, String)> = Vec::new();
    let draft = dstate.excel_draft.as_mut().unwrap();
    let avail_dict: std::collections::BTreeMap<String, String> = available.iter().map(|(k, v)| (k.clone(), v.clone())).collect();
    let lf = theme::regular(12.5);
    for (i, row) in draft.rows.iter_mut().enumerate() {
        let row_top = rows_top - table_scroll + i as f32 * row_h;
        if row_top < rows_top - 0.5 || row_top + row_h > hint_top + 0.5 { continue; }
        let cy = row_top + row_h / 2.0;
        // ---- 设备: _device_label(device_id) or device_id on tint(device_color(index), 0.82), resolved in the
        // working device list so a newly added 新设备 shows its label and colour before saving.
        let (label, dev_idx) = excel_device_cell(&devices_view, &row.device_id);
        let dev_rect = Rect::from_min_size(pos2(lx(COL_DEVICE), cy - 15.0), vec2(W_DEVICE, 30.0));
        let tint = crate::ui::flow_gauge::mix_with_white(theme::device_color(dev_idx), 0.82);
        widgets::rounded(p, dev_rect, 6, tint, None);
        let label_show = widgets::elide(ui, &label, &lf, W_DEVICE - 16.0);
        widgets::text(p, pos2(dev_rect.left() + 8.0, cy), Align2::LEFT_CENTER, &label_show, lf.clone(), INK);
        // ---- 来源列: FlatCombo "letter — header"
        let src_rect = Rect::from_min_size(pos2(lx(COL_SRC), cy - 15.0), vec2(W_SRC, 30.0));
        if available.is_empty() {
            // _append_mapping_row 565–566: combo.addItem("尚未加载 Excel", ""); combo.setEnabled(False) — CleanCombo's
            // disabled paint (clean_combo 206–213): #F9FAFB fill, #D0D5DD border, #98A2B3 text; no list, no tooltip.
            widgets::rounded(p, src_rect, 7, Color32::from_rgb(0xF9, 0xFA, 0xFB), Some(Color32::from_rgb(0xD0, 0xD5, 0xDD)));
            let t = widgets::elide(ui, "尚未加载 Excel", &lf, W_SRC - 30.0);
            widgets::text(p, pos2(src_rect.left() + 10.0, cy), Align2::LEFT_CENTER, &t, lf.clone(), Color32::from_rgb(0x98, 0xA2, 0xB3));
            let _ = ui.interact(src_rect, ui.id().with(("set_excel_source", i)), Sense::hover());
        } else {
            // _append_mapping_row 568–577: entries from excel_source_options (未关联 + offered "key — header" + fallback),
            // tooltip = dict(available_columns).get(column, header) (empty → no tooltip); a click toggles the dropdown
            // list (no cycling; the list itself is drawn by paint_settings after the footer).
            let (options, cur, shown) = excel_source_options(&row.column, &row.header, &available);
            let resp0 = ui.interact(src_rect, ui.id().with(("set_excel_source", i)), Sense::click());
            let tip = avail_dict.get(&row.column).cloned().unwrap_or_else(|| row.header.clone());
            let resp = if tip.is_empty() { resp0 } else { resp0.on_hover_text(&tip) };
            let hovered = resp.hovered();
            let open = popup_open_row == Some(i);
            if hovered || open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            // CleanCombo paintEvent 200–227: white fill, #D0D5DD border (hover/open shows the focus colour #84ADFF),
            // #1D2939 text, #667085 chevron; radius 7.
            let border = if hovered || open { Color32::from_rgb(0x84, 0xAD, 0xFF) } else { Color32::from_rgb(0xD0, 0xD5, 0xDD) };
            widgets::rounded(p, src_rect, 7, SURFACE, Some(border));
            let t = widgets::elide(ui, &shown, &lf, W_SRC - 34.0);
            widgets::text(p, pos2(src_rect.left() + 10.0, cy), Align2::LEFT_CENTER, &t, lf.clone(), Color32::from_rgb(0x1D, 0x29, 0x39));
            widgets::icon(p, Rect::from_min_size(pos2(src_rect.right() - 24.0, cy - 6.0), vec2(12.0, 12.0)), Icon::ChevronDown, Color32::from_rgb(0x66, 0x70, 0x85), 1.6);
            if open { popup_field_here = Some(src_rect); popup_options_here = options.iter().map(|(k, l)| (k.clone(), l.clone())).collect(); }
            if resp.clicked() { src_click = Some((i, cur, options.len())); }
        }
        // ---- 表头文字 (centred read-only cell)
        let head_show = widgets::elide(ui, &row.header, &lf, W_HEAD);
        widgets::text(p, pos2(lx(COL_HEAD) + W_HEAD / 2.0, cy), Align2::CENTER_CENTER, &head_show, lf.clone(), INK);
        // ---- 倍率 / 偏移 (numeric) and 空值策略 (free text)
        text_input(ui, p, Rect::from_min_size(pos2(lx(COL_SCALE), cy - 15.0), vec2(W_SCALE, 30.0)), &mut row.scale, ui.id().with(("set_excel_scale", i)), true);
        text_input(ui, p, Rect::from_min_size(pos2(lx(COL_OFFSET), cy - 15.0), vec2(W_OFFSET, 30.0)), &mut row.offset, ui.id().with(("set_excel_offset", i)), true);
        text_input(ui, p, Rect::from_min_size(pos2(lx(COL_BLANK), cy - 15.0), vec2(W_BLANK, 30.0)), &mut row.blank, ui.id().with(("set_excel_blank", i)), false);
        p.line_segment([pos2(map.left() + 14.0, cy + row_h / 2.0), pos2(map.right() - 14.0, cy + row_h / 2.0)], Stroke::new(1.0, Color32::from_rgb(0xF1, 0xF4, 0xF8)));
    }
    // Apply the 来源列 list state collected during the row loop (draft borrow ended).
    dstate.excel_src_popup_field = popup_field_here;
    dstate.excel_src_popup_options = popup_options_here;
    if let Some((clicked_row, cur, count)) = src_click {
        if popup_open_row == Some(clicked_row) {
            // mousePressEvent 187–190: clicking the field again hides its list.
            dstate.excel_src_popup = None;
        } else if count > 0 {
            // showPopup 126–129: opens on the current option, scrolled into view. Clicking another row's field while
            // a list is open switches to that row (the event filter hides the first list, this field opens its own).
            let rows = count.min(COMBO_MAX_ROWS);
            let scroll = if cur >= rows { (cur + 1 - rows) as f32 * COMBO_ROW_H } else { 0.0 };
            dstate.set_combo_popup = None; // opening 来源列 closes an open 界面缩放/安全 combo list
            dstate.excel_src_popup = Some(ExcelSrcPopup { row: clicked_row, active: cur, scroll });
        }
    }
    // ---- hint label under the table (compact_settings.py 538–539)
    let mut hline_y = hint_top + 4.0;
    for line in wrapped(ui, "列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。", &hf, map.width() - 40.0) {
        if hline_y > map.bottom() - 8.0 { break; }
        widgets::text(p, pos2(x0, hline_y), Align2::LEFT_CENTER, &line, hf.clone(), MUTED);
        hline_y += 18.0;
    }
    None
}

/// Settings 显示 page (compact_settings.SettingsDialog._build_display, lines 608–635): the 视图 card.
/// _form_grid(110) holds two label+control pairs per row: row 0 实际/设定容差 + 趋势时间窗口,
/// row 1 界面缩放 + 缩放倍数; two statusText paragraphs sit below (the restart hint and 超出容差视为未到位。).
/// 界面缩放 cycles 自动（按桌面宽度）↔ 手动 on click; 缩放倍数 is only editable in 手动 mode (disabled grey field
/// otherwise, like scale_value.setEnabled(scale_mode.currentData() == "manual")).
fn paint_settings_display(ui: &mut Ui, p: &egui::Painter, card_rect: Rect, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    if dstate.display_draft.is_none() { dstate.display_draft = Some(DisplayDraft::from_cfg(&state.cfg)); }
    // Part 196: QMenu mouse grab — while any Settings spin menu is open (or its closing press pending) this page's own
    // widgets ignore pointer input, and each numeric field treats all the others as blocking.
    let others_blocked = dstate.settings_edit_blocked();
    let x0 = card_rect.left() + 20.0;
    widgets::text(p, pos2(x0, card_rect.top() + 24.0), Align2::LEFT_CENTER, "视图", theme::semibold(13.0), INK);
    let lf = theme::regular(12.5);
    let row_h = 44.0_f32;
    let row_y = |i: usize| card_rect.top() + 78.0 + i as f32 * row_h;
    let col1_label_r = card_rect.left() + 140.0;
    let col1_ctrl = card_rect.left() + 150.0;
    let col1_w = 300.0_f32;
    let col2_label_r = card_rect.left() + 590.0;
    let col2_ctrl = card_rect.left() + 600.0;
    let col2_w = 210.0_f32;
    let ctrl = |x: f32, w: f32, y: f32| Rect::from_min_size(pos2(x, y - 15.0), vec2(w, 30.0));
    let draft = dstate.display_draft.as_mut().unwrap();
    // row 0 — 实际/设定容差 (0.1..50.0 %, decimals 1) · 趋势时间窗口 (20..300 s, integer)
    widgets::text(p, pos2(col1_label_r, row_y(0)), Align2::RIGHT_CENTER, "实际/设定容差", lf.clone(), MUTED);
    // compact_settings 612–613: _double(0.1, 50.0, cfg, decimals=1, suffix=" %") — suffix painted after the number (part 192).
    // Part 194: spin bounds (0.1, 50.0, 1.0, 1) + a persistent EditCtxState so editingFinished re-formats the typed
    // number with 1 decimal on blur ("7" → "7.0"). Part 196: the same call now owns the QDoubleSpinBox context menu
    // (160×291, Step up adds singleStep 1.0); the clipboard mirror flag is local to the frame.
    { let mut clip_has = false;
      text_input_ctx(ui, p, ctrl(col1_ctrl, col1_w, row_y(0)), &mut draft.gauge_tolerance, ui.id().with("set_display_tolerance"), &mut dstate.set_tol_pct_ctx, &mut clip_has, None, others_blocked, true, Some((0.1, 50.0, 1.0, 1)), " %", false, "", true); }
    widgets::text(p, pos2(col2_label_r, row_y(0)), Align2::RIGHT_CENTER, "趋势时间窗口", lf.clone(), MUTED);
    // compact_settings 615: self.trend_window.setSuffix(" s") — the suffix is painted after the number (part 189).
    // Part 196: QSpinBox 20..300 (singleStep default 1, integer) with the 160×291 spin menu (Step up 60 → 61); integers
    // are not re-formatted on blur (blur_format false, decimals 0).
    { let mut clip_has = false;
      text_input_ctx(ui, p, ctrl(col2_ctrl, col2_w, row_y(0)), &mut draft.trend_window_s, ui.id().with("set_display_trend_window"), &mut dstate.set_trend_ctx, &mut clip_has, None, others_blocked, true, Some((20.0, 300.0, 1.0, 0)), " s", false, "", false); }
    // row 1 — 界面缩放 (auto/manual combo) · 缩放倍数 (0.9..2.0, decimals 2, enabled only in manual)
    widgets::text(p, pos2(col1_label_r, row_y(1)), Align2::RIGHT_CENTER, "界面缩放", lf.clone(), MUTED);
    // 界面缩放 = compact_settings._combo((("自动（按桌面宽度）","auto"),("手动","manual"))) 617–619: a FlatCombo
    // (CleanCombo) instead of the old click-cycle — same field painter as the device identity combos; the list is
    // drawn by paint_settings after the footer. Clicking the field toggles the list (mousePressEvent 187–190);
    // choosing a row writes scale_mode ("auto"/"manual") and closes; 缩放倍数 becomes editable only for manual on
    // the next frame (setEnabled(scale_mode.currentData() == "manual"), 625–626).
    let mode_rect = ctrl(col1_ctrl, col1_w, row_y(1));
    let (mode_opts, mode_cur) = settings_combo_options(SetCombo::DisplayScaleMode, &draft.scale_mode);
    let mode_label = mode_opts[mode_cur].1.clone();
    let mode_open = dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(SetCombo::DisplayScaleMode);
    let mode_resp = ui.interact(mode_rect, ui.id().with("set_display_scale_mode"), Sense::click());
    let mode_hovered = mode_resp.hovered();
    if mode_hovered || mode_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    paint_clean_combo_field(ui, p, mode_rect, &mode_label, mode_hovered, mode_open, false);
    if mode_resp.clicked() && !others_blocked {
        if mode_open { dstate.set_combo_popup = None; }
        else {
            dstate.excel_src_popup = None;
            dstate.set_combo_popup = Some(SetComboPopup { which: SetCombo::DisplayScaleMode, active: mode_cur, scroll: 0.0 });
        }
    }
    if dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(SetCombo::DisplayScaleMode) {
        dstate.set_combo_field = Some(mode_rect);
        dstate.set_combo_options = mode_opts;
    }
    widgets::text(p, pos2(col2_label_r, row_y(1)), Align2::RIGHT_CENTER, "缩放倍数", lf.clone(), MUTED);
    let scale_rect = ctrl(col2_ctrl, col2_w, row_y(1));
    if draft.scale_mode == "manual" {
        // compact_settings 619–621: _double(0.9, 2.0, cfg, step=0.25, decimals=2, suffix=" x") — suffix painted after the number (part 192).
        // Part 194: spin bounds (0.9, 2.0, 0.25, 2) + persistent state → blur re-formats with 2 decimals ("1.5" → "1.50").
        // Part 196: spin menu with singleStep 0.25 (Step up 1.00 → 1.25 x).
        { let mut clip_has = false;
          text_input_ctx(ui, p, scale_rect, &mut draft.ui_scale, ui.id().with("set_display_scale_value"), &mut dstate.set_scale_ctx, &mut clip_has, None, others_blocked, true, Some((0.9, 2.0, 0.25, 2)), " x", false, "", true); }
    } else {
        // disabled QDoubleSpinBox while 自动: grey chrome, grey value + grey suffix (Qt keeps drawing the suffix of a
        // disabled QDoubleSpinBox: "1.00 x" in SUBTLE), no text editing, pointer passes through
        widgets::rounded(p, scale_rect, 8, Color32::from_rgb(0xF2, 0xF4, 0xF7), Some(FIELD_LINE));
        let f = theme::regular(12.5);
        let tw = ui.painter().layout_no_wrap(draft.ui_scale.clone(), f.clone(), SUBTLE).size().x;
        widgets::text(p, pos2(scale_rect.left() + 10.0, scale_rect.center().y), Align2::LEFT_CENTER, &draft.ui_scale, f.clone(), SUBTLE);
        widgets::text(p, pos2(scale_rect.left() + 10.0 + tw, scale_rect.center().y), Align2::LEFT_CENTER, " x", f, SUBTLE);
    }
    // statusText paragraphs (verbatim from compact_settings.py 630–633)
    let hf = theme::regular(11.5);
    let mut hy = row_y(1) + 44.0;
    for hint in [
        "界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数（1.25 / 1.5 最清晰）。",
        "超出容差视为未到位。",
    ] {
        for line in wrapped(ui, hint, &hf, card_rect.width() - 44.0) {
            if hy > card_rect.bottom() - 14.0 { break; }
            widgets::text(p, pos2(x0, hy), Align2::LEFT_CENTER, &line, hf.clone(), MUTED);
            hy += 20.0;
        }
    }
    None
}

/// Settings 安全 page (compact_settings.SettingsDialog._build_safety, lines 637–669): the 保护策略 card.
/// _form_grid(110, 110) holds two label+control pairs per row: row 0 写入失败时 + 轮询间隔, row 1
/// 窗口崩溃/失联时, row 2 设定值渐变时间 + 回读容差; the explanatory statusText paragraph sits below.
/// The two QComboBoxes cycle between their two entries on click (same simplified interaction as the device
/// dialog's role / blank combos); the QSpinBox/QDoubleSpinBox rows are numeric text fields whose Qt suffixes
/// (part 189: 「 ms」 轮询间隔, 「 s」 趋势时间窗口 on the 显示 page; part 192 adds 实际/设定容差 「 %」, 缩放倍数 「 x」
/// — grey while disabled in 自动 — and 设定值渐变时间 「 s」) are painted after the number. 回读容差 has no suffix; its
/// special value text 「自动」 at 0 (setSpecialValueText 654) is handled in part 193. Part 194: the decimal QDoubleSpinBoxes
/// (实际/设定容差 1 decimal, 缩放倍数 2, 设定值渐变时间 1, 回读容差 3) re-format typed text on blur (editingFinished);
/// the integer QSpinBoxes (趋势时间窗口, 轮询间隔) are not re-formatted.
fn paint_settings_safety(ui: &mut Ui, p: &egui::Painter, card_rect: Rect, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    if dstate.safety_draft.is_none() { dstate.safety_draft = Some(SafetyDraft::from_cfg(&state.cfg)); }
    // Part 196: QMenu mouse grab for the spin menus of 轮询间隔 / 设定值渐变时间 / 回读容差 (+ the two combos ignore clicks).
    let others_blocked = dstate.settings_edit_blocked();
    let x0 = card_rect.left() + 20.0;
    widgets::text(p, pos2(x0, card_rect.top() + 24.0), Align2::LEFT_CENTER, "保护策略", theme::semibold(13.0), INK);
    let lf = theme::regular(12.5);
    let row_h = 44.0_f32;
    let row_y = |i: usize| card_rect.top() + 78.0 + i as f32 * row_h;
    let col1_label_r = card_rect.left() + 140.0;
    let col1_ctrl = card_rect.left() + 150.0;
    let col1_w = 300.0_f32;
    let col2_label_r = card_rect.left() + 590.0;
    let col2_ctrl = card_rect.left() + 600.0;
    let col2_w = 210.0_f32;
    let ctrl = |x: f32, w: f32, y: f32| Rect::from_min_size(pos2(x, y - 15.0), vec2(w, 30.0));
    let draft = dstate.safety_draft.as_mut().unwrap();
    // row 0 — 写入失败时 (failure_combo) · 轮询间隔 (poll_ms, 100..10000 step 50)
    widgets::text(p, pos2(col1_label_r, row_y(0)), Align2::RIGHT_CENTER, "写入失败时", lf.clone(), MUTED);
    // 写入失败时 = _combo((("全部关断（安全）","shut_all"),("保持当前设定","hold"))) 641–643: CleanCombo dropdown.
    let failure_rect = ctrl(col1_ctrl, col1_w, row_y(0));
    let (failure_opts, failure_cur) = settings_combo_options(SetCombo::SafetyOnFailure, &draft.on_failure);
    let failure_label = failure_opts[failure_cur].1.clone();
    let failure_open = dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(SetCombo::SafetyOnFailure);
    let failure_resp = ui.interact(failure_rect, ui.id().with("set_safety_on_failure"), Sense::click());
    let failure_hovered = failure_resp.hovered();
    if failure_hovered || failure_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    paint_clean_combo_field(ui, p, failure_rect, &failure_label, failure_hovered, failure_open, false);
    if failure_resp.clicked() && !others_blocked {
        if failure_open { dstate.set_combo_popup = None; }
        else {
            dstate.excel_src_popup = None;
            dstate.set_combo_popup = Some(SetComboPopup { which: SetCombo::SafetyOnFailure, active: failure_cur, scroll: 0.0 });
        }
    }
    widgets::text(p, pos2(col2_label_r, row_y(0)), Align2::RIGHT_CENTER, "轮询间隔", lf.clone(), MUTED);
    // compact_settings 649: self.poll_ms.setSuffix(" ms") — the suffix is painted after the number (part 189).
    // Part 196: QSpinBox 100..10000 singleStep 50 (integer) with the spin menu (Step up 200 → 250); no blur re-format.
    { let mut clip_has = false;
      text_input_ctx(ui, p, ctrl(col2_ctrl, col2_w, row_y(0)), &mut draft.poll_ms, ui.id().with("set_safety_poll"), &mut dstate.set_poll_ctx, &mut clip_has, None, others_blocked, true, Some((100.0, 10000.0, 50.0, 0)), " ms", false, "", false); }
    // row 1 — 窗口崩溃/失联时 (crash_combo)
    widgets::text(p, pos2(col1_label_r, row_y(1)), Align2::RIGHT_CENTER, "窗口崩溃/失联时", lf.clone(), MUTED);
    // 窗口崩溃/失联时 = _combo((("保证实际流量归零（关阀并归零）","zero"),("保持实际流量不变（不关阀、不设零）","keep")))
    // 644–647: CleanCombo dropdown; opening it replaces an open 写入失败时 list (one Settings list at a time).
    let crash_rect = ctrl(col1_ctrl, col1_w, row_y(1));
    let (crash_opts, crash_cur) = settings_combo_options(SetCombo::SafetyCrash, &draft.crash_policy);
    let crash_label = crash_opts[crash_cur].1.clone();
    let crash_open = dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(SetCombo::SafetyCrash);
    let crash_resp = ui.interact(crash_rect, ui.id().with("set_safety_crash"), Sense::click());
    let crash_hovered = crash_resp.hovered();
    if crash_hovered || crash_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    paint_clean_combo_field(ui, p, crash_rect, &crash_label, crash_hovered, crash_open, false);
    if crash_resp.clicked() && !others_blocked {
        if crash_open { dstate.set_combo_popup = None; }
        else {
            dstate.excel_src_popup = None;
            dstate.set_combo_popup = Some(SetComboPopup { which: SetCombo::SafetyCrash, active: crash_cur, scroll: 0.0 });
        }
    }
    // Record the open list's field and labels after both interactions (a click on the other combo switches the owner
    // in the same frame; the popup painter must see the matching field/options immediately).
    match dstate.set_combo_popup.as_ref().map(|q| q.which) {
        Some(SetCombo::SafetyOnFailure) => { dstate.set_combo_field = Some(failure_rect); dstate.set_combo_options = failure_opts; }
        Some(SetCombo::SafetyCrash) => { dstate.set_combo_field = Some(crash_rect); dstate.set_combo_options = crash_opts; }
        _ => {}
    }
    // row 2 — 设定值渐变时间 (ramp, 0..60) · 回读容差 (tolerance, 0..100; 0 = 自动)
    widgets::text(p, pos2(col1_label_r, row_y(2)), Align2::RIGHT_CENTER, "设定值渐变时间", lf.clone(), MUTED);
    // compact_settings 650–651: _double(0, 60, cfg, decimals=1, suffix=" s") — suffix painted after the number (part 192).
    // Part 194: spin bounds (0.0, 60.0, 1.0, 1) + persistent state → blur re-formats with 1 decimal ("8" → "8.0").
    // Part 196: spin menu singleStep 1.0 (Step up 0.0 → 1.0 s).
    { let mut clip_has = false;
      text_input_ctx(ui, p, ctrl(col1_ctrl, col1_w, row_y(2)), &mut draft.ramp_seconds, ui.id().with("set_safety_ramp"), &mut dstate.set_ramp_ctx, &mut clip_has, None, others_blocked, true, Some((0.0, 60.0, 1.0, 1)), " s", false, "", true); }
    widgets::text(p, pos2(col2_label_r, row_y(2)), Align2::RIGHT_CENTER, "回读容差", lf.clone(), MUTED);
    // compact_settings 652–654: tolerance = _double(0, 100, cfg.safety.verify_tolerance, decimals=3) with
    // setSpecialValueText("自动") — 0 is shown as 「自动」 (part 193). spin bounds (0, 100, 1.0, 3); the EditCtxState is
    // kept across frames for the blur reformat. Part 196: the same call now owns the spin menu (Step up from 「自动」 →
    // 1.000, Step down back to 0 → 「自动」); clipboard mirror flag local to the frame.
    { let mut clip_has = false;
      text_input_ctx(ui, p, ctrl(col2_ctrl, col2_w, row_y(2)), &mut draft.verify_tolerance, ui.id().with("set_safety_tolerance"), &mut dstate.set_tol_ctx, &mut clip_has, None, others_blocked, true, Some((0.0, 100.0, 1.0, 3)), "", false, "自动", false); }
    // statusText hint (verbatim from compact_settings.py 662–666)
    let hint = "全部归零 = 设定值归零 + 关闭设备内部阀门（HC 保持）；串口保持连接，设备仍在线可读，不会断开设备或断电。再次应用任何设定会自动解除关阀。“斜坡时间”是设定值从当前值渐变到目标值所用的时间，0 表示立即跳变；回读容差选“自动”时按量程的 0.1% 计算。";
    let hf = theme::regular(11.5);
    let mut hy = row_y(2) + 44.0;
    for line in wrapped(ui, hint, &hf, card_rect.width() - 44.0) {
        if hy > card_rect.bottom() - 14.0 { break; }
        widgets::text(p, pos2(x0, hy), Align2::LEFT_CENTER, &line, hf.clone(), MUTED);
        hy += 20.0;
    }
    None
}

/// compact_settings.SettingsDialog._add_port (501–504): append a fresh configured port group with Python's
/// defaults — id "port{rowCount+1}" (the count BEFORE inserting; Python does not de-duplicate), baud 19200 and
/// every other PortConfig default (protocol "ascii", timeout 450 ms, retries 2, empty COM/VID/PID/serial). The
/// configured table's current row is not moved (the new group is not auto-selected).
pub fn serial_add_port(dstate: &mut DialogState) {
    if let Some(d) = dstate.serial_draft.as_mut() {
        let id = format!("port{}", d.rows.len() + 1);
        d.rows.push(PortConfig { id, baud: 19200, ..PortConfig::default() });
    }
}

/// compact_settings.SettingsDialog._remove_port (505–508): remove the selected configured group
/// (port_table.currentRow() >= 0). Python has no "keep at least one" guard here, so the last group can be removed
/// too (saving that table then fails validate_config). Rust clears the selection after the removal.
pub fn serial_remove_selected(dstate: &mut DialogState) {
    let mut removed = false;
    if let Some(d) = dstate.serial_draft.as_mut() {
        if let Some(sel) = d.selected.take() { if sel < d.rows.len() { d.rows.remove(sel); removed = true; } }
    }
    // Removing a configured group can delete the row that owns an open 协议 list (or shift the rows below it);
    // close that list instead of leaving a stale owner behind (Qt would drop the cell widget and its popup).
    if removed { dstate.set_combo_popup = None; }
}

/// compact_settings.SettingsDialog._use_detected_port (491–500): with a selected candidate row
/// (port_candidates.currentRow()) and a selected configured group (port_table.currentRow()) copy the candidate's
/// port name into that group's COM cell (only when the name is non-empty); when either row is missing the
/// information box 「填入串口」/「先在上表选中要改的串口组，再在下表选中实际端口。」 is shown (reusing the message-box
/// painter) and nothing changes.
pub fn serial_use_detected(dstate: &mut DialogState, candidates: &[(String, alicat_core::portinfo::PresentInfo)]) {
    let pass = dstate.serial_draft.as_ref().and_then(|d| match (d.candidate, d.selected) {
        (Some(src), Some(tgt)) if src < candidates.len() && tgt < d.rows.len() => Some((src, tgt)),
        _ => None,
    });
    match pass {
        Some((src, tgt)) => {
            let name = candidates[src].0.clone();
            if !name.is_empty() {
                if let Some(row) = dstate.serial_draft.as_mut().and_then(|d| d.rows.get_mut(tgt)) { row.port = name; }
            }
        }
        None => { dstate.error_prompt = Some(("填入串口".into(), vec!["先在上表选中要改的串口组，再在下表选中实际端口。".into()])); }
    }
}

fn paint_settings_serial(ui: &mut Ui, p: &egui::Painter, card_rect: Rect, state: &UiState, dstate: &mut DialogState) -> Option<DialogResult> {
    if dstate.serial_draft.is_none() { dstate.serial_draft = Some(SerialDraft::from_ports(&state.cfg.ports)); }
    let _ = p; // all painting goes through the scroll viewport's clipped painter built below
    let ports: Vec<(String, portinfo::PresentInfo)> = match &dstate.serial_ports_override {
        Some(list) => list.clone(),
        None => portinfo::present_ports().into_iter().collect(),
    };
    // ---- natural page layout (px relative to the page top) --------------------------------------------------------
    // Python compact_settings._build_ports 422–462 puts both tables inside the body's QScrollArea (settingsScroll):
    //   port_table      = fit_table_height(self.port_table, 3)       (438) — 已配置串口: ≤ 3 rows, scrolls inside the table
    //   port_candidates = fit_table_height(self.port_candidates, 3)  (451) — 系统检测到的串口: ≤ 3 rows, scrolls inside the table
    // and each button bar follows its own table (ports_bar 441–443, detected_bar 455–456). When both cards together are
    // taller than the viewport the whole body scrolls. Rust's settings content card is fixed (383 px at 984×807), so the
    // serial page is wrapped in an egui ScrollArea playing the role of settingsScroll (part 187 / R203): with ≤ 1 configured
    // group and ≤ 2 candidates the natural height fits and nothing scrolls; with more groups or candidates the page
    // scrolls by wheel. The two tables keep their own whole-row wheel scrolling first and consume the wheel delta only
    // when they really move — like Qt propagating the wheel to the parent scroll area at an edge.
    let rows_total = dstate.serial_draft.as_ref().map(|d| d.rows.len()).unwrap_or(0);
    let rows_h = rows_total.clamp(1, 3) as f32; // visible configured rows (Python max(1, min(rows, 3)))
    let cand_total = ports.len();
    let cand_visible = if cand_total == 0 { 1 } else { cand_total.min(3) };
    let b_y_rel = 104.0 + (rows_h - 1.0) * 40.0 + 24.0;
    // R310 (#13 visual audit): with 1 configured group + 3 detected ports the natural page was 400 px tall inside a
    // 383 px viewport → the bottom 「刷新系统串口 / 用作选中串口的 COM」 row was cut in half, with no visible scrollbar.
    // Tighten the section gaps so the default page is 376 px (fits with breathing room); taller pages now show a scrollbar.
    let sub_y_rel = b_y_rel + 60.0;
    let cand_top_rel = sub_y_rel + 78.0;
    let btn_rel = cand_top_rel + cand_visible as f32 * 24.0 + 8.0;
    let natural_h = btn_rel + 30.0;
    let prev_page_scroll = dstate.serial_page_scroll;
    ui.scope_builder(egui::UiBuilder::new().id_salt("settings_serial_scope").max_rect(card_rect).layout(egui::Layout::top_down(egui::Align::LEFT)), |ui| {
        let out = egui::ScrollArea::vertical().id_salt("settings_serial_page").content_margin(egui::Margin::ZERO).auto_shrink([false, false])
            .scroll_source(egui::scroll_area::ScrollSource::MOUSE_WHEEL)
            .scroll_bar_visibility(egui::scroll_area::ScrollBarVisibility::VisibleWhenNeeded) // R310: give a visible affordance when the serial page overflows
            .show(ui, |ui| {
                let origin = ui.cursor().min;
                ui.allocate_space(vec2(card_rect.width(), natural_h));
                let page = Rect::from_min_size(pos2(card_rect.left(), origin.y), vec2(card_rect.width(), natural_h));
                let pc = ui.painter().clone();
                let top = page.top();
                let x = card_rect.left() + 20.0;
                widgets::text(&pc, pos2(x, top + 24.0), Align2::LEFT_CENTER, "已配置串口", theme::semibold(13.0), INK);
                let cf = theme::regular(11.5);
                let headers = [("ID", 30.0), ("COM 口", 98.0), ("波特率", 178.0), ("VID", 246.0), ("PID", 292.0), ("USB 序列号", 332.0), ("协议", 520.0)];
                for (label, off) in headers { widgets::text(&pc, pos2(card_rect.left() + off, top + 62.0), Align2::LEFT_CENTER, label, cf.clone(), MUTED); }
                pc.line_segment([pos2(x, top + 78.0), pos2(card_rect.right() - 20.0, top + 78.0)], Stroke::new(1.0, LINE));
                // 已配置串口 table (part 186): up to 3 rows, whole-row 40 px scroll (wheel over the table body or the
                // draggable thin bar at the card right edge); an open 协议 list closes when the table scrolls.
                let y = top + 104.0;
                let table_h = rows_h * 40.0;
                let cfg_max_scroll = rows_total.saturating_sub(3) as f32 * 40.0;
                let cfg_snap = |v: f32| ((v / 40.0).round() * 40.0).clamp(0.0, cfg_max_scroll);
                let cfg_body = Rect::from_min_max(pos2(x - 4.0, y - 18.0), pos2(card_rect.right() - 16.0, y - 18.0 + table_h));
                let cfg_prev = cfg_snap(dstate.serial_table_scroll);
                let cfg_hovered = ui.input(|i| i.pointer.hover_pos()).map(|pos| cfg_body.contains(pos)).unwrap_or(false);
                if cfg_hovered && cfg_max_scroll > 0.0 {
                    let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
                    if dy != 0.0 {
                        dstate.serial_table_scroll = (dstate.serial_table_scroll - dy).clamp(0.0, cfg_max_scroll);
                        ui.ctx().input_mut(|i| i.smooth_scroll_delta.y = 0.0); // the table takes the wheel; the page only scrolls elsewhere
                    }
                }
                dstate.serial_table_scroll = dstate.serial_table_scroll.clamp(0.0, cfg_max_scroll);
                let mut cfg_scroll = cfg_snap(dstate.serial_table_scroll);
                if cfg_max_scroll > 0.0 {
                    let track = Rect::from_min_size(pos2(card_rect.right() - 12.0, y - 16.0), vec2(4.0, (table_h - 4.0).max(8.0)));
                    let thumb_h = (track.height() * (rows_total.min(3) as f32 * 40.0) / (rows_total as f32 * 40.0)).max(24.0).min(track.height());
                    let dragged = diag_scrollbar(ui, &pc, ui.id().with("settings_serial_scroll"), track, thumb_h, cfg_max_scroll, cfg_scroll, &mut dstate.serial_table_drag);
                    let snapped = cfg_snap(dragged);
                    if (snapped - cfg_scroll).abs() > 0.001 { dstate.serial_table_scroll = snapped; cfg_scroll = snapped; }
                    dstate.last_serial_scroll_geom = Some((track, thumb_h, cfg_max_scroll));
                } else {
                    dstate.serial_table_drag = None;
                    dstate.last_serial_scroll_geom = None;
                }
                if cfg_scroll != cfg_prev {
                    if matches!(dstate.set_combo_popup.as_ref().map(|q| q.which), Some(SetCombo::SerialProtocol(_))) { dstate.set_combo_popup = None; }
                }
                let cfg_top = (cfg_scroll / 40.0).round() as usize;
                let mut selected_after: Option<usize> = None;
                let mut serial_owner: Option<(usize, Rect, Vec<(String, String)>)> = None;
                {
                    let draft = dstate.serial_draft.as_mut().unwrap();
                    for (i, port) in draft.rows.iter_mut().enumerate() {
                        if i < cfg_top || i >= cfg_top + 3 { continue; }
                        let cy = y + (i - cfg_top) as f32 * 40.0;
                        let row_rect = Rect::from_min_max(pos2(x - 4.0, cy - 18.0), pos2(card_rect.right() - 16.0, cy + 18.0));
                        let row_resp = ui.interact(row_rect, ui.id().with(("serial_row", i)), Sense::click());
                        // Python QSS on port_table: selection background transparent → the current row is tracked (selected)
                        // but not painted.
                        let _ = &row_resp;
                        widgets::text(&pc, pos2(card_rect.left() + 30.0, cy), Align2::LEFT_CENTER, &port.id, theme::regular(12.5), INK);
                        let port_rect = Rect::from_min_size(pos2(card_rect.left() + 84.0, cy - 15.0), vec2(84.0, 30.0));
                        text_input(ui, &pc, port_rect, &mut port.port, ui.id().with(("serial_com", i)), false);
                        let mut baud_text = port.baud.to_string();
                        let baud_rect = Rect::from_min_size(pos2(card_rect.left() + 174.0, cy - 15.0), vec2(66.0, 30.0));
                        if text_input(ui, &pc, baud_rect, &mut baud_text, ui.id().with(("serial_baud", i)), true) {
                            if let Ok(v) = baud_text.parse::<i64>() { port.baud = v; }
                        }
                        // _append_port_row 469–475: the 协议 column is a FlatCombo (CleanCombo) cell widget with the items
                        // ASCII / Modbus (addItems, no itemData; _collect 719–720 maps currentText Modbus → "modbus" else
                        // "ascii"). It opens the shared CleanCombo list instead of cycling on click: the field shows the
                        // current text (anything not "modbus" → ASCII), a click opens on that row, picking stores the value
                        // key into port.protocol and closes; the list is painted by paint_settings after the footer.
                        let proto_text = if port.protocol.eq_ignore_ascii_case("modbus") { "modbus" } else { "ascii" };
                        let which = SetCombo::SerialProtocol(i);
                        let (proto_opts, proto_cur) = settings_combo_options(which, proto_text);
                        let proto_label = proto_opts[proto_cur].1.clone();
                        let proto_open = dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(which);
                        let combo = Rect::from_min_size(pos2(card_rect.left() + 396.0, cy - 15.0), vec2(card_rect.width() - 396.0 - 20.0, 30.0));
                        let proto_resp = ui.interact(combo, ui.id().with(("serial_proto", i)), Sense::click());
                        let proto_hovered = proto_resp.hovered();
                        if proto_hovered || proto_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                        paint_clean_combo_field(ui, &pc, combo, &proto_label, proto_hovered, proto_open, false);
                        if proto_resp.clicked() {
                            if proto_open { dstate.set_combo_popup = None; }
                            else {
                                dstate.excel_src_popup = None;
                                dstate.set_combo_popup = Some(SetComboPopup { which, active: proto_cur, scroll: 0.0 });
                            }
                        }
                        if dstate.set_combo_popup.as_ref().map(|q| q.which) == Some(which) {
                            serial_owner = Some((i, combo, proto_opts));
                        }
                        if row_resp.clicked() { selected_after = Some(i); }
                    }
                }
                // Record the open 协议 list's field/labels from the row that owns it this frame (a click on another row's
                // field switches the owner inside the loop; the popup painter must see the matching rect immediately). If the
                // owner row vanished (删除选中 cleared the list already, or a row was removed this frame) close the stale list.
                if let Some(q) = dstate.set_combo_popup.as_ref().map(|q| q.which) {
                    if matches!(q, SetCombo::SerialProtocol(_)) {
                        match serial_owner {
                            Some((row, field_rect, opts)) if q == SetCombo::SerialProtocol(row) => {
                                dstate.set_combo_field = Some(field_rect);
                                dstate.set_combo_options = opts;
                            }
                            _ => { dstate.set_combo_popup = None; }
                        }
                    }
                }
                if let Some(sel) = selected_after { if let Some(d) = dstate.serial_draft.as_mut() { d.selected = Some(sel); } }
                pc.line_segment([pos2(x, y + rows_h * 40.0 - 12.0), pos2(card_rect.right() - 20.0, y + rows_h * 40.0 - 12.0)], Stroke::new(1.0, Color32::from_rgb(0xEF, 0xF2, 0xF7)));
                let b_y = top + b_y_rel;
                if ghost(ui, &pc, Rect::from_min_size(pos2(x, b_y), vec2(92.0, 30.0)), "添加串口组", true, ui.id().with("serial_add")) {
                    serial_add_port(dstate);
                }
                if ghost(ui, &pc, Rect::from_min_size(pos2(x + 100.0, b_y), vec2(92.0, 30.0)), "删除选中", true, ui.id().with("serial_del")) {
                    serial_remove_selected(dstate);
                }
                let sub_y = top + sub_y_rel;
                widgets::text(&pc, pos2(x, sub_y), Align2::LEFT_CENTER, "系统检测到的串口", theme::semibold(13.0), INK);
                let cols = [("端口", 8.0), ("描述", 152.0), ("VID:PID", 372.0), ("序列号", 612.0)];
                for (label, off) in cols { widgets::text(&pc, pos2(card_rect.left() + off, sub_y + 47.0), Align2::LEFT_CENTER, label, cf.clone(), MUTED); }
                pc.line_segment([pos2(x, sub_y + 63.0), pos2(card_rect.right() - 20.0, sub_y + 63.0)], Stroke::new(1.0, LINE));
                // 系统检测到的串口 = Python port_candidates (fit_table_height(451, 3), part 187): up to 3 candidate rows
                // at a 24 px pitch; more candidates scroll by whole rows (wheel over the candidate rows or the thin bar at
                // the card right edge). The 刷新系统串口 / 用作选中串口的 COM bar follows the visible candidate rows.
                let cand_top = top + cand_top_rel;
                let cand_max_scroll = cand_total.saturating_sub(3) as f32 * 24.0;
                let cand_snap = |v: f32| ((v / 24.0).round() * 24.0).clamp(0.0, cand_max_scroll);
                let cand_body = Rect::from_min_max(pos2(x - 4.0, cand_top - 12.0), pos2(card_rect.right() - 16.0, cand_top - 12.0 + cand_visible as f32 * 24.0));
                let cand_hovered = ui.input(|i| i.pointer.hover_pos()).map(|pos| cand_body.contains(pos)).unwrap_or(false);
                if cand_hovered && cand_max_scroll > 0.0 {
                    let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
                    if dy != 0.0 {
                        dstate.serial_cand_scroll = (dstate.serial_cand_scroll - dy).clamp(0.0, cand_max_scroll);
                        ui.ctx().input_mut(|i| i.smooth_scroll_delta.y = 0.0);
                    }
                }
                dstate.serial_cand_scroll = dstate.serial_cand_scroll.clamp(0.0, cand_max_scroll);
                let mut cand_scroll = cand_snap(dstate.serial_cand_scroll);
                if cand_max_scroll > 0.0 {
                    let track = Rect::from_min_size(pos2(card_rect.right() - 12.0, cand_top - 10.0), vec2(4.0, (cand_visible as f32 * 24.0 - 4.0).max(8.0)));
                    let thumb_h = (track.height() * (cand_visible as f32 * 24.0) / (cand_total as f32 * 24.0)).max(24.0).min(track.height());
                    let dragged = diag_scrollbar(ui, &pc, ui.id().with("settings_serial_cand_scroll"), track, thumb_h, cand_max_scroll, cand_scroll, &mut dstate.serial_cand_drag);
                    let snapped = cand_snap(dragged);
                    if (snapped - cand_scroll).abs() > 0.001 { dstate.serial_cand_scroll = snapped; cand_scroll = snapped; }
                    dstate.last_serial_cand_scroll_geom = Some((track, thumb_h, cand_max_scroll));
                } else {
                    dstate.serial_cand_drag = None;
                    dstate.last_serial_cand_scroll_geom = None;
                }
                let cand_top_idx = (cand_scroll / 24.0).round() as usize;
                if cand_total == 0 {
                    // _refresh_port_candidates 487–489: setRowCount(1); item(0,0) = 「没有找到串口」 (row 0 of the 1-row table).
                    widgets::text(&pc, pos2(x + 8.0, cand_top), Align2::LEFT_CENTER, "没有找到串口", theme::regular(12.0), SUBTLE);
                }
                for (i, (name, info)) in ports.iter().enumerate() {
                    if i < cand_top_idx || i >= cand_top_idx + cand_visible { continue; }
                    let cy = cand_top + (i - cand_top_idx) as f32 * 24.0;
                    // port_candidates is a read-only single-selection table: clicking a row makes it the current row
                    // (currentRow() only feeds 用作选中串口的 COM); the selected row is highlighted. `candidate` stays the
                    // absolute row index of the enumeration.
                    let cand_rect = Rect::from_min_max(pos2(card_rect.left() + 16.0, cy - 12.0), pos2(card_rect.right() - 16.0, cy + 12.0));
                    let cand_resp = ui.interact(cand_rect, ui.id().with(("serial_cand_row", i)), Sense::click());
                    if cand_resp.clicked() { if let Some(d) = dstate.serial_draft.as_mut() { d.candidate = Some(i); } }
                    if dstate.serial_draft.as_ref().and_then(|d| d.candidate) == Some(i) { pc.rect_filled(cand_rect, CornerRadius::same(6), ACCENT_SOFT); }
                    widgets::text(&pc, pos2(card_rect.left() + 28.0, cy), Align2::LEFT_CENTER, name, theme::regular(12.5), INK);
                    widgets::text(&pc, pos2(card_rect.left() + 172.0, cy), Align2::LEFT_CENTER, &widgets::elide(ui, &info.device, &theme::regular(12.5), 210.0), theme::regular(12.5), INK);
                    let vidpid = if info.vid_pid.is_empty() { "None:None".to_string() } else { info.vid_pid.clone() };
                    widgets::text(&pc, pos2(card_rect.left() + 392.0, cy), Align2::LEFT_CENTER, &vidpid, theme::regular(12.5), INK);
                    widgets::text(&pc, pos2(card_rect.left() + 632.0, cy), Align2::LEFT_CENTER, &info.serial, theme::regular(12.5), MUTED);
                }
                let btn_y = top + btn_rel;
                if ghost(ui, &pc, Rect::from_min_size(pos2(x, btn_y), vec2(92.0, 30.0)), "刷新系统串口", true, ui.id().with("serial_refresh")) {
                    // _refresh_port_candidates: rebuilds the candidate table from a fresh enumeration → currentRow becomes -1
                    // (the list itself is enumerated every frame here, so only the cleared selection is observable).
                    if let Some(d) = dstate.serial_draft.as_mut() { d.candidate = None; }
                }
                if ghost(ui, &pc, Rect::from_min_size(pos2(x + 100.0, btn_y), vec2(150.0, 30.0)), "用作选中串口的 COM", true, ui.id().with("serial_use")) {
                    serial_use_detected(dstate, &ports);
                }
            });
        dstate.serial_page_scroll = out.state.offset().y;
        dstate.serial_page_content_h = out.content_size.y;
    });
    let page_scrolled = (dstate.serial_page_scroll - prev_page_scroll).abs() > 0.01;
    if page_scrolled {
        if matches!(dstate.set_combo_popup.as_ref().map(|q| q.which), Some(SetCombo::SerialProtocol(_))) { dstate.set_combo_popup = None; }
    }
    None
}

/// Settings 运行 page: the Rust IO-daemon/status rows followed by Python SettingsDialog._build_runtime's 运行状态
/// memory card (current private MB / peak / working set / poll period / trend points / log rows / level, the
/// 0..3000 MiB progress bar colored by level, the GB hints and the 重置缓冲 button emitting ResetBuffers).
fn paint_settings_runtime(ui: &mut Ui, p: &egui::Painter, card_rect: Rect, state: &UiState) -> Option<DialogResult> {
    let rows: Vec<(String, String)> = vec![
        ("IO 守护进程".to_string(), if state.cfg.io_daemon { "开启（窗口经 alicatd 访问串口）".into() } else { "关闭（窗口直连串口）".into() }),
        ("守护主机".to_string(), state.cfg.io_daemon_host.clone()),
        ("守护端口".to_string(), format!("{}", state.cfg.io_daemon_port)),
        ("崩溃策略".to_string(), if state.cfg.crash_policy == "keep" { "keep · 保持现状".into() } else { "zero · 全部归零并关阀".into() }),
        ("配置文件".to_string(), state.config_label.clone()),
        ("运行模式".to_string(), if state.demo { "演示（模拟器）" } else { "真实串口" }.to_string()),
    ];
    paint_settings_kv(ui, p, card_rect, "运行", &rows);
    let stats = state.memory_summary();
    let left = card_rect.left() + 20.0;
    // R310 (#13): the last hint line sat 3 px BELOW the content card bottom at 984×807. Tightened the kv rows (28 px) and
    // moved 运行状态 up so the whole block ends with ~13 px bottom padding.
    let title_y = card_rect.top() + 224.0;
    widgets::text(p, pos2(left, title_y), Align2::LEFT_CENTER, "运行状态", theme::semibold(13.0), INK);
    let mut result: Option<DialogResult> = None;
    let reset_r = Rect::from_min_size(pos2(card_rect.right() - 20.0 - 84.0, title_y - 15.0), vec2(84.0, 30.0));
    if ghost(ui, p, reset_r, "重置缓冲", true, ui.id().with("settings_reset_buffers")) { result = Some(DialogResult::ResetBuffers); }
    let level_text = match stats.level { "warn" => "偏高（已降频）", "shed" => "过高（已停止曲线采集）", "exit" => "超限", _ => "正常" };
    let lf = theme::regular(12.5);
    let lx0 = left + 4.0; let vx0 = left + 92.0; let lx1 = left + 320.0; let vx1 = left + 420.0;
    let lines: [(&str, String, &str, String); 4] = [
        ("当前内存", format!("{:.0} MB", stats.memory_mb), "本次峰值", format!("{:.0} MB", stats.peak_mb)),
        ("工作集", format!("{:.0} MB", stats.working_set_mb), "轮询周期", format!("{} ms", stats.poll_ms)),
        ("曲线点数", stats.trend_points.to_string(), "日志条数", stats.log_rows.to_string()),
        ("内存状态", level_text.to_string(), "", String::new()),
    ];
    let mut y = title_y + 28.0;
    for (k1, v1, k2, v2) in lines {
        widgets::text(p, pos2(lx0, y), Align2::LEFT_CENTER, k1, lf.clone(), MUTED);
        widgets::text(p, pos2(vx0, y), Align2::LEFT_CENTER, &v1, lf.clone(), INK);
        if !k2.is_empty() {
            widgets::text(p, pos2(lx1, y), Align2::LEFT_CENTER, k2, lf.clone(), MUTED);
            widgets::text(p, pos2(vx1, y), Align2::LEFT_CENTER, &v2, lf.clone(), INK);
        }
        y += 22.0; // R310: was 23 → last line overflowed the card
    }
    // QProgressBar range 0..3000, value int(min(used, 3000)), fixed height 8, radius 4; chunk colour by level.
    let bar = Rect::from_min_size(pos2(left + 4.0, y + 2.0), vec2(card_rect.width() - 48.0, 8.0));
    p.rect_filled(bar, CornerRadius::same(4), Color32::from_rgb(0xEE, 0xF2, 0xF6));
    let frac = (stats.memory_mb.clamp(0.0, 3000.0) / 3000.0) as f32;
    if frac > 0.0 {
        let color = match stats.level {
            "warn" => Color32::from_rgb(0xF7, 0x90, 0x09),
            "shed" => Color32::from_rgb(0xEF, 0x68, 0x20),
            "exit" => Color32::from_rgb(0xF0, 0x44, 0x38),
            _ => Color32::from_rgb(0x12, 0xB7, 0x6A),
        };
        p.rect_filled(Rect::from_min_size(bar.min, vec2(bar.width() * frac, bar.height())), CornerRadius::same(4), color);
    }
    let hint = format!("0 GB · 当前 {:.2} GB · 告警 1.5 GB · 停止采集 2.5 GB", stats.memory_mb / 1024.0);
    widgets::text(p, pos2(left + 4.0, bar.bottom() + 16.0), Align2::LEFT_CENTER, &hint, theme::regular(11.5), MUTED);
    widgets::text(p, pos2(left + 4.0, bar.bottom() + 36.0), Align2::LEFT_CENTER, "内存偏高时会自动降频轮询，再高则停止曲线采集。", theme::regular(12.0), INK);
    result
}

fn paint_settings_kv(ui: &Ui, p: &egui::Painter, card_rect: Rect, title: &str, rows: &[(String, String)]) {
    widgets::text(p, pos2(card_rect.left() + 20.0, card_rect.top() + 24.0), Align2::LEFT_CENTER, title, theme::semibold(13.0), INK);
    let mut y = card_rect.top() + 58.0;
    let kf = theme::regular(12.5);
    for (k, v) in rows {
        if y > card_rect.bottom() - 24.0 { break; }
        widgets::text(p, pos2(card_rect.left() + 24.0, y), Align2::LEFT_CENTER, k, kf.clone(), MUTED);
        let v_text = widgets::elide(ui, v, &theme::regular(12.5), card_rect.width() - 300.0);
        widgets::text(p, pos2(card_rect.left() + 240.0, y), Align2::LEFT_CENTER, &v_text, theme::regular(12.5), INK);
        y += 28.0; // R310 (#13): was 30; frees room for the 运行状态 block below
    }
}

/// compact_device_dialog._fill_sources 490–511: the 来源列 combo entries and current index. With no available
/// workbook columns the combo is the single entry 「未加载 Excel」 carrying the current column (data = current);
/// otherwise it is 未关联（不喂数据） + every available "letter — header", followed by a fallback entry for a
/// remembered column that is no longer offered (label "{column} — {header}" with header falling back to "列 {column}").
/// Returns (options, current index, shown label).
pub fn device_source_options(current: &str, header: &str, available: &[(String, String)]) -> (Vec<(String, String)>, usize, String) {
    if available.is_empty() {
        return (vec![(current.to_string(), "未加载 Excel".to_string())], 0, "未加载 Excel".to_string());
    }
    let mut options: Vec<(String, String)> = Vec::with_capacity(available.len() + 2);
    options.push((String::new(), "未关联（不喂数据）".to_string()));
    for (k, h) in available { options.push((k.clone(), format!("{k} — {h}"))); }
    if !current.is_empty() && !available.iter().any(|(k, _)| k == current) {
        let hl = if header.is_empty() { format!("列 {current}") } else { header.to_string() };
        options.push((current.to_string(), format!("{current} — {hl}")));
    }
    let cur = options.iter().position(|(k, _)| k == current).unwrap_or(0);
    let shown = options[cur].1.clone();
    (options, cur, shown)
}

/// One click on the Rust 来源列 combo: the next option in the list (click cycles; the FlatCombo popup itself is
/// replaced by cycling like the other Rust combos). The header follows Python's _collect lookup: an available key
/// brings its header, 未关联 / a fallback entry keeps the remembered header.
pub fn device_source_cycle(current: &str, header: &str, available: &[(String, String)]) -> (String, String) {
    let (options, cur, _shown) = device_source_options(current, header, available);
    let next = options[(cur + 1) % options.len()].0.clone();
    let new_header = available.iter().find(|(k, _)| *k == next).map(|(_, h)| h.clone()).unwrap_or_else(|| header.to_string());
    (next, new_header)
}

/// One 来源列 dropdown list (clean_combo.py CleanCombo): visible row height 28 px, at most 8 rows (MAX_ROWS), 6 px
/// frame padding on every side (PAD / PAD_Y).
pub const COMBO_ROW_H: f32 = 28.0;
pub const COMBO_MAX_ROWS: usize = 8;
pub const COMBO_PAD: f32 = 6.0;

#[derive(Clone, Debug, PartialEq)]
pub struct SrcComboPopup { pub active: usize, pub scroll: f32 }

/// Open 来源列 dropdown list of the Settings → Excel page (compact_settings._append_mapping_row 564–590: FlatCombo
/// per mapping row). Same CleanCombo list as the device dialog, owned by the row `row` of excel_draft; picking a row
/// runs sync_header there (header = dict(available_columns).get(currentData, "") — unknown keys clear the header).
#[derive(Clone, Debug, PartialEq)]
pub struct ExcelSrcPopup { pub row: usize, pub active: usize, pub scroll: f32 }

/// compact_device_dialog._DEVICE_ROLES 71–72 (display label, stored key) — the 实验角色 FlatCombo items. Note the labels
/// differ from the card-filter wording: 稀释气 / 伴流气体 / 未分类 (not 稀释剂 / 伴流 / 未知).
pub const DEVICE_ROLE_OPTIONS: [(&str, &str); 4] = [("燃料", "fuel"), ("稀释气", "diluent"), ("伴流气体", "coflow"), ("未分类", "unknown")];

/// compact_device_dialog._BLANK_POLICIES 73–74 (display label, stored key) — the 空值策略 FlatCombo items of the 数据来源
/// card. Keys are the config values validated by config.rs 310 (error / zero / hold); the old Rust cycle used a wrong
/// label/value pair ("沿用上一值" / "last"), which this table replaces.
pub const DEVICE_BLANK_POLICIES: [(&str, &str); 3] = [("报错并阻止应用", "error"), ("按 0 处理", "zero"), ("沿用上一工况", "hold")];

/// compact_device_dialog._MEASURE 91–93: the 管径 row hint "用于估算流速；0 表示不计算" (rendered by _row 345–347 in the
/// value column under the spin as a word-wrapped fieldHint: 10.5 px #98A2B3) and the 气体校验 row: label "气体校验" in
/// grid column 0, FlatCheckBox text "应用前校验仪表回读的气体" in column 1 (FlatCheckBox 47–64, draw_flat_check 311–334).
pub const DEVICE_PIPE_HINT: &str = "用于估算流速；0 表示不计算";
pub const DEVICE_GAS_CHECK_LABEL: &str = "气体校验";
pub const DEVICE_GAS_CHECK_TEXT: &str = "应用前校验仪表回读的气体";

/// Which identity-card combo of the Device dialog owns an open dropdown list.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DevCombo { UnitId, PortGroup, Role, Gas, Blank }

#[derive(Clone, Debug, PartialEq)]
pub struct DevComboPopup { pub which: DevCombo, pub active: usize, pub scroll: f32 }

/// Unit ID combo (compact_device_dialog.py 83 unit_id_edit: items = letters A–Z, data = the letter, fixed width 74;
/// _select_device 475–476: index = findData((unit_id or "A").upper()[:1]); index if index >= 0 else 0). The shown
/// letter is therefore the upper-cased first character when it is A–Z, else "A". Options are (key, label) = (letter, letter).
pub fn device_unit_options(current: &str) -> (Vec<(String, String)>, usize) {
    let options: Vec<(String, String)> = (b'A'..=b'Z').map(|c| { let s = (c as char).to_string(); (s.clone(), s) }).collect();
    let letter = if current.is_empty() { "A".to_string() } else { current.to_uppercase().chars().next().map(|c| c.to_string()).unwrap_or_else(|| "A".to_string()) };
    let cur = options.iter().position(|(k, _)| *k == letter).unwrap_or(0);
    (options, cur)
}

/// 串口组 combo (compact_device_dialog.py 84 port_combo; _items 302–304: (label "id · port" when port is non-empty
/// else id, data = id); _select_device 469–472 appends (port_id, port_id) when the remembered port_id is not among
/// the offered ids and selects its index (max(0, findData) after the append). `ports` = (id, port) of cfg.ports.
/// Options are (key = id, label).
pub fn device_port_options(ports: &[(String, String)], current: &str) -> (Vec<(String, String)>, usize) {
    let mut options: Vec<(String, String)> = ports.iter().map(|(id, port)| (id.clone(), if port.is_empty() { id.clone() } else { format!("{id} · {port}") })).collect();
    if !options.iter().any(|(k, _)| k == current) { options.push((current.to_string(), current.to_string())); }
    let cur = options.iter().position(|(k, _)| k == current).unwrap_or(0);
    (options, cur)
}

/// 实验角色 combo (compact_device_dialog.py 85 role_combo + _DEVICE_ROLES 71–72; _select_device 466–467:
/// setCurrentIndex(max(0, findData((role or "unknown").lower())))). Empty/absent role → "unknown" → 未分类 (index 3);
/// a non-empty unrecognized role misses findData and selects index 0 (燃料). Options are (key, label).
pub fn device_role_options(current: &str) -> (Vec<(String, String)>, usize) {
    let options: Vec<(String, String)> = DEVICE_ROLE_OPTIONS.iter().map(|(l, k)| (k.to_string(), l.to_string())).collect();
    let role = if current.is_empty() { "unknown".to_string() } else { current.to_lowercase() };
    let cur = DEVICE_ROLE_OPTIONS.iter().position(|(_, k)| *k == role).unwrap_or(0);
    (options, cur)
}

/// 期望气体 combo (compact_device_dialog._MEASURE 87 gas_combo; _items 307 + _gases 309–315: alicat_console.gases.gas_names()
/// — FlowVision's AlicatStandardGases.json when present, else the vendored 127-gas table, else COMMON_GASES; Rust uses
/// alicat_core::gases::gas_names(), the same catalogue as the main-window gas menu). _field 259–264 kind combo uses
/// FlatCombo() (no itemData; addItem(name) → text = data-less item, findText compares the item text). _select_device
/// 460–465: gas_value = device.gas or ""; gas_idx = findText(gas_value) (exact, case-sensitive); if gas_value is
/// non-empty and not found, addItem(gas_value) appends it at the END and selects the last index; setCurrentIndex(
/// max(0, gas_idx)) → empty / not-found-empty selects index 0. _collect 403: dev.gas = currentText().strip() — the
/// selected name itself. Options are (key = gas name, label = gas name).
pub fn device_gas_options(current: &str) -> (Vec<(String, String)>, usize) {
    let mut names = alicat_core::gases::gas_names();
    let found = names.iter().position(|g| g == current);
    let cur = match found {
        Some(i) => i,
        None => {
            if current.is_empty() {
                0
            } else {
                names.push(current.to_string());
                names.len() - 1
            }
        }
    };
    let options: Vec<(String, String)> = names.into_iter().map(|g| (g.clone(), g)).collect();
    (options, cur)
}

/// 空值策略 combo (compact_device_dialog._SOURCE 94–96 blank_combo; _items 306: list(_BLANK_POLICIES) = (label, key);
/// _select_device 484–486: blank = mapping.blank if mapping else "error"; index = findData("hold" if blank ==
/// "previous" else blank); setCurrentIndex(max(0, index)). Stored keys are error / zero / hold; a legacy "previous"
/// selects hold; empty or any unrecognized value misses findData → index 0 (报错并阻止应用). _collect 424:
/// mapping.blank = currentData() or "error". Options are (key = stored value, label).
pub fn device_blank_options(current: &str) -> (Vec<(String, String)>, usize) {
    let options: Vec<(String, String)> = DEVICE_BLANK_POLICIES.iter().map(|(l, k)| (k.to_string(), l.to_string())).collect();
    let key = if current == "previous" { "hold" } else { current };
    let cur = DEVICE_BLANK_POLICIES.iter().position(|(_, k)| *k == key).unwrap_or(0);
    (options, cur)
}

/// Field rect of a Device-dialog CleanCombo inside the Device dialog rect:
/// - identity card (idc = left+20, top+214, 492×190): row 1 Unit ID, 2 串口组, 3 实验角色; cy = idc.top + 62 + row×38;
///   r = idc.left+108, cy−15, width, 30; Unit ID is 74 px wide (Python setFixedWidth(74)), the other two span the card
///   (492−108−16 = 368 px);
/// - 测量 card (mc = left+524, top+214, width = right−20−mc.left, height 340): row 0 期望气体 at mc.left+78,
///   mc.top+86−14, mc.width−78−12, high 28 (the same rect the old gas text input used);
/// - 数据来源 card (ds = left+20, top+418, 492×156): 空值策略 at ds.left+108, ds.top+79, 360×30.
pub fn device_combo_field_rect(dialog: Rect, which: DevCombo) -> Rect {
    match which {
        DevCombo::UnitId | DevCombo::PortGroup | DevCombo::Role => {
            let row = match which { DevCombo::UnitId => 1.0, DevCombo::PortGroup => 2.0, _ => 3.0 };
            let cy = dialog.top() + 214.0 + 62.0 + row * 38.0;
            let w = if which == DevCombo::UnitId { 74.0 } else { 492.0 - 108.0 - 16.0 };
            Rect::from_min_size(pos2(dialog.left() + 20.0 + 108.0, cy - 15.0), vec2(w, 30.0))
        }
        DevCombo::Gas => {
            let mc_left = dialog.left() + 524.0;
            let mc_top = dialog.top() + 214.0;
            let mc_w = dialog.right() - 20.0 - mc_left;
            Rect::from_min_size(pos2(mc_left + 78.0, mc_top + 86.0 - 14.0), vec2(mc_w - 78.0 - 12.0, 28.0))
        }
        DevCombo::Blank => {
            let ds_left = dialog.left() + 20.0;
            let ds_top = dialog.top() + 418.0;
            Rect::from_min_size(pos2(ds_left + 108.0, ds_top + 79.0), vec2(360.0, 30.0))
        }
    }
}

/// showPopup 126–129: opening scroll puts the current option in view — whole-row aligned, the current option on the
/// last visible row when it is below the first COMBO_MAX_ROWS rows (0 when it already fits).
pub fn initial_combo_scroll(len: usize, cur: usize) -> f32 {
    let rows = len.min(COMBO_MAX_ROWS);
    if cur >= rows { (cur + 1 - rows) as f32 * COMBO_ROW_H } else { 0.0 }
}

/// Which Settings-dialog simple combo owns an open dropdown list.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SetCombo { DisplayScaleMode, SafetyOnFailure, SafetyCrash, SerialProtocol(usize) }

#[derive(Clone, Debug, PartialEq)]
pub struct SetComboPopup { pub which: SetCombo, pub active: usize, pub scroll: f32 }

/// compact_settings 617–619 (_combo): (label, value) pairs for 显示 → 界面缩放.
pub const DISPLAY_SCALE_MODE_OPTIONS: [(&str, &str); 2] = [("自动（按桌面宽度）", "auto"), ("手动", "manual")];
/// compact_settings 641–643 (_combo): 安全 → 写入失败时.
pub const SAFETY_ON_FAILURE_OPTIONS: [(&str, &str); 2] = [("全部关断（安全）", "shut_all"), ("保持当前设定", "hold")];
/// compact_settings 644–647 (_combo): 安全 → 窗口崩溃/失联时.
pub const SAFETY_CRASH_POLICY_OPTIONS: [(&str, &str); 2] = [("保证实际流量归零（关阀并归零）", "zero"), ("保持实际流量不变（不关阀、不设零）", "keep")];
/// compact_settings 469–472 (_append_port_row): (label, value) of the 串口表 协议 column FlatCombo —
/// combo.addItems(["ASCII", "Modbus"]) and setCurrentText("Modbus" if protocol.lower() == "modbus" else "ASCII").
/// _collect 719–720 stores "modbus" when the current text is Modbus (case-insensitive) else "ascii".
pub const SERIAL_PROTOCOL_OPTIONS: [(&str, &str); 2] = [("ASCII", "ascii"), ("Modbus", "modbus")];

/// Options of a Settings simple combo as (key = stored value, label) plus the current row = Python _combo 114–119:
/// addItem(label, value) for each pair, then setCurrentIndex(max(0, findData(current))) — a missing current value
/// selects index 0. (The three drafts are already normalised by from_cfg; this fallback matches the reference anyway.)
pub fn settings_combo_options(which: SetCombo, current: &str) -> (Vec<(String, String)>, usize) {
    let table: &[(&str, &str)] = match which {
        SetCombo::DisplayScaleMode => &DISPLAY_SCALE_MODE_OPTIONS,
        SetCombo::SafetyOnFailure => &SAFETY_ON_FAILURE_OPTIONS,
        SetCombo::SafetyCrash => &SAFETY_CRASH_POLICY_OPTIONS,
        SetCombo::SerialProtocol(_) => &SERIAL_PROTOCOL_OPTIONS,
    };
    let options: Vec<(String, String)> = table.iter().map(|(l, v)| (v.to_string(), l.to_string())).collect();
    // 串口表 协议 (_append_port_row 470–472): currentText is set to Modbus only when protocol.lower() == "modbus",
    // anything else shows ASCII — so the current row is 1 for a case-insensitive "modbus" and 0 otherwise.
    let cur = match which {
        SetCombo::SerialProtocol(_) => if current.eq_ignore_ascii_case("modbus") { 1 } else { 0 },
        _ => table.iter().position(|(_, v)| *v == current).unwrap_or(0),
    };
    (options, cur)
}

/// CleanCombo paintEvent 200–227 field look shared by the Device dialog identity combos: white fill (dimmed #F8FAFC
/// while a context menu blocks the dialog), radius 7, #D0D5DD border (#84ADFF when hovered or with its list open),
/// #1D2939 text elided to width − 46 at left + 10, #667085 chevron stroke 1.6 at right − 24.
fn paint_clean_combo_field(ui: &Ui, p: &egui::Painter, r: Rect, shown: &str, hovered: bool, open: bool, dim: bool) {
    let border = if hovered || open { Color32::from_rgb(0x84, 0xAD, 0xFF) } else { Color32::from_rgb(0xD0, 0xD5, 0xDD) };
    widgets::rounded(p, r, 7, if dim { Color32::from_rgb(0xF8, 0xFA, 0xFC) } else { SURFACE }, Some(border));
    let f = theme::regular(12.5);
    let t = widgets::elide(ui, shown, &f, (r.width() - 46.0).max(10.0));
    widgets::text(p, pos2(r.left() + 10.0, r.center().y), Align2::LEFT_CENTER, &t, f, Color32::from_rgb(0x1D, 0x29, 0x39));
    widgets::icon(p, Rect::from_min_size(pos2(r.right() - 24.0, r.center().y - 6.0), vec2(12.0, 12.0)), Icon::ChevronDown, Color32::from_rgb(0x66, 0x70, 0x85), 1.6);
}
/// CleanCombo.showPopup 130–143: the list is max(180, field width) wide and min(count, 8) rows tall plus 2×6 px
/// padding, flush under the field; it flips flush above it when it would not fit inside `window` (the dialog rect)
/// and is clamped to stay inside the window. Geometry is pure so tests can click rows exactly.
pub fn combo_popup_rect(field: Rect, count: usize, window: Rect) -> Rect {
    let rows = count.min(COMBO_MAX_ROWS) as f32;
    let width = field.width().max(180.0).min((window.width() - 8.0).max(40.0));
    let height = (rows * COMBO_ROW_H + 2.0 * COMBO_PAD).min((window.height() - 8.0).max(40.0));
    let below = field.bottom();
    let above = field.top() - height;
    let mut y = if below + height > window.bottom() - 4.0 && above >= window.top() + 4.0 { above } else { below };
    if y + height > window.bottom() - 4.0 { y = (window.bottom() - 4.0 - height).max(window.top() + 4.0); }
    Rect::from_min_size(pos2(field.left(), y), vec2(width, height))
}

/// The inner list area of the popup (popup inset by COMBO_PAD) — rows are 28 px tall starting here.
pub fn combo_popup_list_rect(popup: Rect) -> Rect {
    Rect::from_min_size(pos2(popup.left() + COMBO_PAD, popup.top() + COMBO_PAD), vec2(popup.width() - 2.0 * COMBO_PAD, popup.height() - 2.0 * COMBO_PAD))
}

/// Row i of the list in window coordinates (scroll in px); the caller clips it to the list viewport.
pub fn combo_popup_row_rect(popup: Rect, scroll: f32, i: usize) -> Rect {
    let list = combo_popup_list_rect(popup);
    Rect::from_min_size(pos2(list.left(), list.top() + i as f32 * COMBO_ROW_H - scroll), vec2(list.width(), COMBO_ROW_H))
}

/// A picked option of the 来源列 dropdown: Python's sync_header / _collect header rule — an offered key brings the
/// available header, 未关联 ("") or a remembered fallback column keeps the old header.
pub fn device_source_pick(header: &str, available: &[(String, String)], key: &str) -> (String, String) {
    let new_header = available.iter().find(|(k, _)| k == key).map(|(_, h)| h.clone()).unwrap_or_else(|| header.to_string());
    (key.to_string(), new_header)
}

/// Paint and operate an open CleanCombo list for the 来源列 field `field` (options = display texts in order, `window`
/// = the dialog rect for flip/clamp). Returns (picked row index, close flag). The rows are drawn with the window-level
/// painter (`ui.painter()` — not clipped to the dialog card) so the list can overlay the footer or hang below the card.
/// Wheel over the list scrolls lists longer than 8 rows (28 px per row, clamped); ArrowUp/ArrowDown move `active` and
/// keep it visible; Enter picks `active` (the caller must not treat that Enter as the dialog's default 保存); a click
/// on a row picks it; a click anywhere else (the field itself is handled by the caller before this runs) closes the
/// list without consuming the click. Hovered rows and the active row share the #EFF4FF pill / #1D4ED8 text look.
fn paint_clean_combo_popup(ui: &mut Ui, field: Rect, options: &[(String, String)], window: Rect, popup: &mut SrcComboPopup) -> (Option<usize>, bool) {
    let count = options.len();
    if count == 0 { return (None, true); }
    let popup_rect = combo_popup_rect(field, count, window);
    let rows = count.min(COMBO_MAX_ROWS);
    let max_scroll = (count.saturating_sub(rows) as f32 * COMBO_ROW_H).max(0.0);
    let list = combo_popup_list_rect(popup_rect);
    let pointer = ui.input(|i| i.pointer.hover_pos());
    if let Some(pos) = pointer {
        if popup_rect.contains(pos) {
            let dy = ui.ctx().input(|i| i.smooth_scroll_delta.y);
            if dy != 0.0 { popup.scroll = (popup.scroll - dy).clamp(0.0, max_scroll); }
        }
    }
    let (up, down, enter) = ui.ctx().input(|i| (i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::ArrowDown), i.key_pressed(egui::Key::Enter)));
    if down && popup.active + 1 < count { popup.active += 1; }
    if up && popup.active > 0 { popup.active -= 1; }
    popup.active = popup.active.min(count - 1);
    let vis_h = rows as f32 * COMBO_ROW_H;
    if popup.active as f32 * COMBO_ROW_H < popup.scroll { popup.scroll = popup.active as f32 * COMBO_ROW_H; }
    if (popup.active + 1) as f32 * COMBO_ROW_H > popup.scroll + vis_h { popup.scroll = (popup.active + 1) as f32 * COMBO_ROW_H - vis_h; }
    popup.scroll = popup.scroll.clamp(0.0, max_scroll);
    let pp = ui.painter().clone();
    // _PopupFrame.paintEvent 48–59: white panel, 1 px #D0D5DD border, 10 px radius.
    widgets::rounded(&pp, popup_rect, 10, Color32::WHITE, Some(Color32::from_rgb(0xD0, 0xD5, 0xDD)));
    let hover_row = pointer.and_then(|pos| {
        if !list.contains(pos) { return None; }
        let idx = ((pos.y - list.top() + popup.scroll) / COMBO_ROW_H).floor();
        if idx >= 0.0 && (idx as usize) < count && idx as f32 * COMBO_ROW_H - popup.scroll < vis_h { Some(idx as usize) } else { None }
    });
    let clip_p = pp.with_clip_rect(list);
    let mut picked: Option<usize> = None;
    for i in 0..count {
        let row = combo_popup_row_rect(popup_rect, popup.scroll, i);
        let visible = row.intersect(list);
        if visible.height() < 0.5 { continue; }
        let resp = ui.interact(visible, ui.id().with(("dev_src_item", i)), Sense::click());
        if resp.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let active = hover_row == Some(i) || popup.active == i;
        // _RowDelegate.paint 26–44: 20 px pill inset 4 px inside the 28 px row, radius 6, #EFF4FF when active; text
        // 10 px in, #1D4ED8 when active else #1D2939.
        let pill = Rect::from_min_size(pos2(row.left(), row.top() + 4.0), vec2(row.width(), 20.0));
        if active { widgets::rounded(&clip_p, pill, 6, Color32::from_rgb(0xEF, 0xF4, 0xFF), None); }
        let f = theme::regular(13.0);
        let t = widgets::elide(ui, &options[i].1, &f, pill.width() - 20.0);
        widgets::text(&clip_p, pos2(pill.left() + 10.0, pill.center().y), Align2::LEFT_CENTER, &t, f, if active { Color32::from_rgb(0x1D, 0x4E, 0xD8) } else { Color32::from_rgb(0x1D, 0x29, 0x39) });
        if resp.clicked() { picked = Some(i); }
    }
    // QScrollBar:vertical (clean_combo 89–94): 7 px wide #CBD5E1 handle, radius 3, min height 20, 2 px margin; drawn only
    // when the list has more than 8 options.
    if count > COMBO_MAX_ROWS {
        let track = Rect::from_min_max(pos2(list.right() - 9.0, list.top() + 2.0), pos2(list.right() - 2.0, list.bottom() - 2.0));
        let thumb_h = (track.height() * rows as f32 / count as f32).max(20.0).min(track.height());
        let max_y = (track.height() - thumb_h).max(0.0);
        let ty = track.top() + if max_scroll > 0.0 { max_y * popup.scroll / max_scroll } else { 0.0 };
        widgets::rounded(&pp, Rect::from_min_size(pos2(track.left(), ty), vec2(track.width(), thumb_h)), 3, Color32::from_rgb(0xCB, 0xD5, 0xE1), None);
    }
    if let Some(i) = picked { return (Some(i), true); }
    if enter { return (Some(popup.active), true); }
    // eventFilter 168–179: a press outside both the popup and the field hides the list. The click that opened it is
    // inside the field (any_click is still true on its release frame) and must not close it again in the same frame.
    let outside_click = ui.input(|i| if i.pointer.any_click() { i.pointer.interact_pos().map(|pos| !field.contains(pos)).unwrap_or(false) } else { false });
    if outside_click { return (None, true); }
    (None, false)
}

/// compact_device_dialog.accept 563–572: a source column may belong to only one enabled mapping. When another
/// device's mapping row already uses `column` (non-empty), returns the message
/// 「列 {column} 已属于 {owner label or id}；一个来源列只能属于一台设备，请先在那里解除关联。」.
/// mappings are the working (device_id, column) pairs; devices the working device list for the owner's label.
/// The ExcelDraft rows do not model the hidden 关联 checkbox, so every working row counts as enabled.
pub fn device_source_conflict(devices: &[alicat_core::model::DeviceConfig], mappings: &[(String, String)], device_id: &str, column: &str) -> Option<String> {
    let column = column.trim();
    if column.is_empty() { return None; }
    let owner = mappings.iter().find(|(id, col)| id != device_id && col.trim() == column).map(|(id, _)| id.clone())?;
    let name = match devices.iter().find(|d| d.id == owner) { Some(d) => d.label.clone(), None => owner };
    Some(format!("列 {column} 已属于 {name}；一个来源列只能属于一台设备，请先在那里解除关联。"))
}

fn paint_device(ui: &mut Ui, rect: Rect, p: &egui::Painter, state: &UiState, dstate: &mut DialogState, index: usize, clipboard_has_text: &mut bool, clipboard_override: Option<&str>) -> Option<DialogResult> {
    // QMenu mouse grab: while the 显示名称 / 单位 field's edit menus are open (or the release of the press that closed one
    // is pending) the dialog's own widgets ignore pointer input and the wheel.
    // while any text-field / spin-box menu of this dialog is open (or the release of the press that closed it is
    // pending) the dialog's own widgets ignore pointer input and the wheel; every field treats all the others as
    // blocking so a right-click on another field only closes the open menu (QMenu mouse grab).
    let edit_blocked = dstate.device_edit_blocked();
    let others_blocked = edit_blocked;
    // Enter presses the default 保存 button (compact_device_dialog 224 save_btn.setDefault(True)): one-shot flag taken
    // here so an early return cannot leak it into another frame.
    let enter_save = std::mem::take(&mut dstate.enter_save);
    if header(ui, p, rect, "设备设置") && !edit_blocked { return Some(DialogResult::Close); }
    // The main-window gear dialog edits state.cfg.devices directly; a dialog opened from a settings dashboard row
    // (device_from_settings, Python _edit_device) lists the settings working copy instead (devices_draft once
    // 添加设备/删除设备 or a previous settings-copy edit created it, else cfg.devices).
    let devices_owned: Vec<alicat_core::model::DeviceConfig> = if dstate.device_from_settings {
        dstate.devices_draft.clone().unwrap_or_else(|| state.cfg.devices.clone())
    } else { state.cfg.devices.clone() };
    let devices = &devices_owned;
    if devices.is_empty() { return None; }
    let available = available_columns(&state.cfg, state.workbook.as_ref());
    let idx = index.min(devices.len() - 1);
    let device = &devices[idx];
    // device tabs
    let mut tx = rect.left() + 36.0;
    let tab_y = rect.top() + 50.0;
    for (i, d) in devices.iter().enumerate() {
        let label = format!("{} · {}", if d.gas.is_empty() { "?" } else { &d.gas }, d.unit_id);
        let active = i == idx;
        let f = if active { theme::semibold(12.5) } else { theme::regular(12.5) };
        let tw = widgets::text_width(ui, &label, &f).max(30.0);
        let r = Rect::from_min_size(pos2(tx, tab_y), vec2(tw + 16.0, 30.0));
        let resp = ui.interact(r, ui.id().with(("dev_tab", i)), Sense::click());
        if resp.hovered() && !edit_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        widgets::text(p, pos2(r.center().x, r.center().y), Align2::CENTER_CENTER, &label, f, if active { INK } else { MUTED });
        if active { p.line_segment([pos2(r.left() + 8.0, r.bottom() - 1.0), pos2(r.right() - 8.0, r.bottom() - 1.0)], Stroke::new(2.0, ACCENT)); }
        if resp.clicked() && !edit_blocked && !active {
            // _select_device 451: _stash_current() before switching — the page's edits go into its draft (a page that
            // cannot be collected is dropped, like Python's _collect exception path) and come back when the chip is
            // clicked again; the feedback text is cleared on every real switch (_select_device 488).
            if let Some(draft) = dstate.device_draft.clone() { stash_device_draft(dstate, device, &draft); }
            dstate.device_tab = i;
            return Some(DialogResult::OpenDevice(i));
        }
        tx += tw + 34.0;
    }
    p.line_segment([pos2(rect.left() + 20.0, tab_y + 30.0), pos2(rect.right() - 20.0, tab_y + 30.0)], Stroke::new(1.0, LINE));
    let snap = state.snapshots.iter().find(|s| s.device_id == device.id);
    if dstate.device_draft.is_none() || dstate.device_draft_for != idx {
        // _select_device 452–456: a stashed page wins over the device/mapping it was opened with, so switching chips
        // never loses what was typed.
        let stashed: Option<DeviceDraft> = dstate.device_drafts.iter().find(|(id, _)| *id == device.id).map(|(_, d)| d.clone());
        let draft = match stashed {
            // Part 203 (R219): _select_device 477–483 reloads the draft's floats into the spin boxes through setValue →
            // Qt shows them formatted ("600" → "600.000", 满量程/最大设定 grouped "1,234.500"); format the stashed texts.
            Some(d) => d.formatted_for_reload(),
            None => if dstate.device_from_settings {
                DeviceDraft::from_settings(device, &state.cfg, dstate.excel_draft.as_ref())
            } else {
                DeviceDraft::from_device_with_cfg(device, &state.cfg)
            },
        };
        dstate.device_draft = Some(draft);
        dstate.device_draft_for = idx;
        dstate.error = None;
        dstate.reset_device_edit_ctxs();
    }

    // ---------------------------------------------- readback card
    let rb = Rect::from_min_size(pos2(rect.left() + 20.0, rect.top() + 96.0), vec2(rect.width() - 40.0, 96.0));
    card(p, rb);
    widgets::text(p, pos2(rb.left() + 16.0, rb.top() + 22.0), Align2::LEFT_CENTER, "仪表回读", theme::semibold(13.0), INK);
    let labels = ["气体", "单位", "设定", "实际", "固件", "控制变量", "状态", "错误"];
    let online = snap.map(|s| s.online).unwrap_or(false);
    let values = if online {
        let s = snap.unwrap();
        vec![
            s.gas.clone(), if s.unit_label.is_empty() { device.unit.clone() } else { s.unit_label.clone() },
            s.setpoint.map(|v| format!("{v:.3}")).unwrap_or_else(|| "—".into()),
            s.mass_flow.map(|v| format!("{v:.3}")).unwrap_or_else(|| "—".into()),
            if s.firmware.is_empty() { "—".into() } else { s.firmware.clone() },
            if s.control_variable.is_empty() { "—".into() } else { s.control_variable.clone() },
            if s.status.is_empty() { "—".into() } else { s.status.iter().take(2).cloned().collect::<Vec<_>>().join(" · ") },
            if s.error.is_empty() { "—".into() } else { s.error.clone() },
        ]
    } else { vec!["—".to_string(); 8] };
    let inner_w = rb.width() - 32.0;
    let chip_w = ((inner_w - 7.0 * 8.0) / 8.0).max(40.0);
    for (i, label) in labels.iter().enumerate() {
        let r = Rect::from_min_size(pos2(rb.left() + 16.0 + i as f32 * (chip_w + 8.0), rb.top() + 42.0), vec2(chip_w, 44.0));
        widgets::rounded(p, r, 6, Color32::from_rgb(0xF8, 0xFA, 0xFC), Some(Color32::from_rgb(0xEC, 0xF0, 0xF5)));
        widgets::text(p, pos2(r.left() + 8.0, r.top() + 14.0), Align2::LEFT_CENTER, label, theme::regular(10.5), MUTED);
        let val = widgets::elide(ui, &values[i], &theme::medium(12.0), chip_w - 14.0);
        widgets::text(p, pos2(r.left() + 8.0, r.top() + 32.0), Align2::LEFT_CENTER, &val, theme::medium(12.0), if online { INK } else { MUTED_TEXT });
    }

    // ---------------------------------------------- identity card
    let idc = Rect::from_min_size(pos2(rect.left() + 20.0, rect.top() + 214.0), vec2(492.0, 190.0));
    card(p, idc);
    widgets::text(p, pos2(idc.left() + 20.0, idc.top() + 24.0), Align2::LEFT_CENTER, "身份", theme::semibold(13.0), INK);
    widgets::text(p, pos2(idc.left() + 58.0, idc.top() + 25.0), Align2::LEFT_CENTER, "本地名称与总线寻址", theme::regular(10.5), SUBTLE);
    // Identity card rows (compact_device_dialog._IDENTITY 81–85): 显示名称 is the text line; Unit ID / 串口组 / 实验角色 are
    // FlatCombo (CleanCombo) dropdowns — shared field painter above, their lists are drawn at the end of paint_device.
    // Python _items 300–307: letters A–Z (Unit ID fixed width 74), cfg.ports entries (id · port), _DEVICE_ROLES labels;
    // current values per _select_device 466–476: role (role or "unknown").lower(); port appends an unlisted port_id;
    // unit (unit_id or "A").upper()[:1], else "A". A click opens the list on the current option (no cycling); a second
    // click on the same field closes it (mousePressEvent 187–190); opening one identity combo closes the 来源列 list and
    // vice versa — one device-dialog list at a time (CleanCombo eventFilter hides the other popup).
    let port_pairs: Vec<(String, String)> = state.cfg.ports.iter().map(|p| (p.id.clone(), p.port.clone())).collect();
    {
        let draft = dstate.device_draft.as_mut().unwrap();
        let id_labels = ["显示名称", "Unit ID", "串口组", "实验角色"];
        for (i, label) in id_labels.iter().enumerate() {
            let cy = idc.top() + 62.0 + i as f32 * 38.0;
            widgets::text(p, pos2(idc.left() + 96.0, cy), Align2::RIGHT_CENTER, label, theme::regular(12.5), MUTED);
            // per _field 261: Unit ID has setFixedWidth(74); the other rows span the card (368 px).
            let r = Rect::from_min_size(pos2(idc.left() + 108.0, cy - 15.0), vec2(if i == 1 { 74.0 } else { idc.width() - 108.0 - 16.0 }, 30.0));
            match i {
                0 => { text_input_ctx(ui, p, r, &mut draft.label, ui.id().with("dev_id_label"), &mut dstate.dev_label_ctx, clipboard_has_text, clipboard_override, others_blocked, false, None, "", false, "", false); }
                1 => {
                    let (options, cur) = device_unit_options(&draft.unit_id);
                    let shown = options[cur].1.clone();
                    let open = dstate.dev_combo_popup.as_ref().map(|q| q.which) == Some(DevCombo::UnitId);
                    let resp = ui.interact(r, ui.id().with("dev_id_unit"), Sense::click());
                    let hovered = resp.hovered() && !edit_blocked;
                    if hovered || open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                    paint_clean_combo_field(ui, p, r, &shown, hovered, open, edit_blocked);
                    if resp.clicked() && !edit_blocked {
                        if open { dstate.dev_combo_popup = None; }
                        else {
                            dstate.dev_src_popup = None;
                            dstate.dev_combo_popup = Some(DevComboPopup { which: DevCombo::UnitId, active: cur, scroll: initial_combo_scroll(options.len(), cur) });
                        }
                    }
                }
                2 => {
                    let (options, cur) = device_port_options(&port_pairs, &draft.port_id);
                    let shown = options[cur].1.clone();
                    let open = dstate.dev_combo_popup.as_ref().map(|q| q.which) == Some(DevCombo::PortGroup);
                    let resp = ui.interact(r, ui.id().with("dev_id_port"), Sense::click());
                    let hovered = resp.hovered() && !edit_blocked;
                    if hovered || open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                    paint_clean_combo_field(ui, p, r, &shown, hovered, open, edit_blocked);
                    if resp.clicked() && !edit_blocked {
                        if open { dstate.dev_combo_popup = None; }
                        else {
                            dstate.dev_src_popup = None;
                            dstate.dev_combo_popup = Some(DevComboPopup { which: DevCombo::PortGroup, active: cur, scroll: initial_combo_scroll(options.len(), cur) });
                        }
                    }
                }
                _ => {
                    let (options, ri) = device_role_options(&draft.role);
                    let shown = options[ri].1.clone();
                    let open = dstate.dev_combo_popup.as_ref().map(|q| q.which) == Some(DevCombo::Role);
                    let resp = ui.interact(r, ui.id().with("dev_id_role"), Sense::click());
                    let hovered = resp.hovered() && !edit_blocked;
                    if hovered || open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                    paint_clean_combo_field(ui, p, r, &shown, hovered, open, edit_blocked);
                    if resp.clicked() && !edit_blocked {
                        if open { dstate.dev_combo_popup = None; }
                        else {
                            dstate.dev_src_popup = None;
                            dstate.dev_combo_popup = Some(DevComboPopup { which: DevCombo::Role, active: ri, scroll: 0.0 });
                        }
                    }
                }
            }
        }
    }
    // ---------------------------------------------- data source card
    let ds = Rect::from_min_size(pos2(rect.left() + 20.0, rect.top() + 418.0), vec2(492.0, 156.0));
    card(p, ds);
    widgets::text(p, pos2(ds.left() + 20.0, ds.top() + 24.0), Align2::LEFT_CENTER, "数据来源", theme::semibold(13.0), INK);
    widgets::text(p, pos2(ds.left() + 96.0, ds.top() + 52.0), Align2::RIGHT_CENTER, "来源列", theme::regular(12.5), MUTED);
    let cb = Rect::from_min_size(pos2(ds.left() + 108.0, ds.top() + 37.0), vec2(126.0, 30.0));
    // compact_device_dialog._fill_sources 490–511 + FlatCombo/CleanCombo (clean_combo.py 12–17, 62–227): 未加载 Excel
    // (no workbook columns; still carries the current column; enabled, hover tooltip 「先在主窗口打开 Excel 文件，再回来选择来源列」)
    // / 未关联（不喂数据） + available "letter — header" + a fallback entry for a remembered, no-longer-offered column.
    // A click opens the dropdown list (opts.dev_src_popup) instead of cycling: a flat white panel with a 1 px #D0D5DD
    // border, radius 10, 6 px padding, 28 px rows whose selected/hovered pill is inset 4 px (#EFF4FF, radius 6) with
    // #1D4ED8 text; at most 8 rows are shown (longer lists scroll by wheel and get a thin #CBD5E1 thumb). The list
    // flips above the field when it would leave the dialog bottom. Picking a row sets draft.column / draft.header like
    // Python's sync_header (available header for an offered key, the old header otherwise) and closes the list.
    let (options, cur, shown) = {
        let draft = dstate.device_draft.as_ref().unwrap();
        device_source_options(&draft.column, &draft.header, &available)
    };
    {
        let show = widgets::elide(ui, &shown, &theme::regular(12.5), cb.width() - 30.0);
        let resp0 = ui.interact(cb, ui.id().with("dev_src_combo"), Sense::click());
        // _fill_sources 499: tooltip only while there are no workbook columns.
        let resp = if available.is_empty() { resp0.on_hover_text("先在主窗口打开 Excel 文件，再回来选择来源列") } else { resp0 };
        let hovered = resp.hovered();
        if hovered { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        let open = dstate.dev_src_popup.is_some();
        widgets::rounded(p, cb, 8, if hovered || open { Color32::from_rgb(0xF8, 0xFA, 0xFC) } else { SURFACE }, Some(if hovered || open { Color32::from_rgb(0xB8, 0xC4, 0xD6) } else { FIELD_LINE }));
        widgets::text(p, pos2(cb.left() + 10.0, cb.center().y), Align2::LEFT_CENTER, &show, theme::regular(12.5), INK);
        widgets::icon(p, Rect::from_min_size(pos2(cb.right() - 24.0, cb.center().y - 6.0), vec2(12.0, 12.0)), Icon::ChevronDown, MUTED_TEXT, 1.6);
        if resp.clicked() && !edit_blocked {
            if dstate.dev_src_popup.is_some() {
                // CleanCombo.mousePressEvent 187–190: a click on the field while the list is open closes it.
                dstate.dev_src_popup = None;
            } else if !options.is_empty() {
                // showPopup 126–129: the list starts on the current row, scrolled into view.
                let rows = options.len().min(COMBO_MAX_ROWS);
                let scroll = if cur >= rows { (cur + 1 - rows) as f32 * COMBO_ROW_H } else { 0.0 };
                // Opening 来源列 closes an open identity-card list (one dropdown per dialog; eventFilter hides the other).
                dstate.dev_combo_popup = None;
                dstate.dev_src_popup = Some(SrcComboPopup { active: cur, scroll });
            }
        }
    }
    let x_cy = ds.top() + 52.0;
    widgets::text(p, pos2(cb.right() + 12.0, x_cy), Align2::CENTER_CENTER, "×", theme::regular(12.5), MUTED);
    let r1 = Rect::from_min_size(pos2(cb.right() + 22.0, ds.top() + 37.0), vec2(84.0, 30.0));
    { let draft = dstate.device_draft.as_mut().unwrap(); spin_input_ctx(ui, p, r1, &mut draft.source_scale, ui.id().with("dev_src_scale"), &mut dstate.dev_scale_ctx, (-1e9, 1e9, 1.0, 6), clipboard_has_text, clipboard_override, others_blocked, "", false, ""); }
    widgets::text(p, pos2(r1.right() + 12.0, x_cy), Align2::CENTER_CENTER, "+", theme::regular(12.5), MUTED);
    let r2 = Rect::from_min_size(pos2(r1.right() + 22.0, ds.top() + 37.0), vec2(84.0, 30.0));
    { let draft = dstate.device_draft.as_mut().unwrap(); spin_input_ctx(ui, p, r2, &mut draft.source_offset, ui.id().with("dev_src_offset"), &mut dstate.dev_offset_ctx, (-1e9, 1e9, 1.0, 6), clipboard_has_text, clipboard_override, others_blocked, "", false, ""); }
    widgets::text(p, pos2(ds.left() + 96.0, ds.top() + 94.0), Align2::RIGHT_CENTER, "空值策略", theme::regular(12.5), MUTED);
    let r3 = Rect::from_min_size(pos2(ds.left() + 108.0, ds.top() + 79.0), vec2(360.0, 30.0));
    {
        // 空值策略 blank_combo (_SOURCE 96; _items 306 → _BLANK_POLICIES 73–74; _select_device 484–486; _collect 424):
        // a FlatCombo (CleanCombo) list of 报错并阻止应用 (error) / 按 0 处理 (zero) / 沿用上一工况 (hold) instead of the old
        // click-cycle (which used a wrong "last" key / "沿用上一值" label). A legacy "previous" selects hold; empty or
        // unknown selects index 0 (error). Opening it closes an open 来源列 list; the list is painted at the end of
        // paint_device from dev_combo_popup (blank list 360×96; in the 900×640 test the dialog rect ends above the room it
        // would need below the field, so it flips above: y 409..505 in window coordinates, flush above the field).
        let draft = dstate.device_draft.as_mut().unwrap();
        let (blank_opts, blank_cur) = device_blank_options(&draft.blank);
        let blank_shown = blank_opts.get(blank_cur).map(|o| o.1.clone()).unwrap_or_default();
        let blank_open = dstate.dev_combo_popup.as_ref().map(|q| q.which) == Some(DevCombo::Blank);
        let blank_resp = ui.interact(r3, ui.id().with("dev_src_blank"), Sense::click());
        let blank_hovered = blank_resp.hovered() && !edit_blocked;
        if blank_hovered || blank_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
        paint_clean_combo_field(ui, p, r3, &blank_shown, blank_hovered, blank_open, edit_blocked);
        if blank_resp.clicked() && !edit_blocked {
            if blank_open { dstate.dev_combo_popup = None; }
            else {
                dstate.dev_src_popup = None;
                dstate.dev_combo_popup = Some(DevComboPopup { which: DevCombo::Blank, active: blank_cur, scroll: 0.0 });
            }
        }
    }
    p.line_segment([pos2(ds.left() + 20.0, ds.top() + 116.0), pos2(ds.right() - 20.0, ds.top() + 116.0)], Stroke::new(1.0, Color32::from_rgb(0xEF, 0xF2, 0xF7)));

    // ---------------------------------------------- measurement card (right, narrow)
    let mc = Rect::from_min_size(pos2(rect.left() + 524.0, rect.top() + 214.0), vec2(rect.right() - 20.0 - (rect.left() + 524.0), 340.0));
    card(p, mc);
    widgets::text(p, pos2(mc.left() + 12.0, mc.top() + 24.0), Align2::LEFT_CENTER, "测量", theme::semibold(13.0), INK);
    let sub = "满量程同时是百分比基准与安全上限";
    widgets::text(p, pos2(mc.left() + 12.0, mc.top() + 45.0), Align2::LEFT_CENTER, &widgets::elide(ui, sub, &theme::regular(10.5), mc.width() - 20.0), theme::regular(10.5), SUBTLE);
    {
        let draft = dstate.device_draft.as_mut().unwrap();
        let mlabels = ["期望气体", "单位", "满量程", "最大设定", "管径"];
        for (i, label) in mlabels.iter().enumerate() {
            let cy = mc.top() + 86.0 + i as f32 * 37.0;
            widgets::text(p, pos2(mc.left() + 12.0, cy), Align2::LEFT_CENTER, label, theme::regular(11.5), MUTED);
            let r = Rect::from_min_size(pos2(mc.left() + 78.0, cy - 14.0), vec2(mc.width() - 78.0 - 12.0, 28.0));
            match i {
                0 => {
                    // 期望气体 gas_combo (_MEASURE 87; _items 307 → _gases 309–315; _select_device 460–465; _collect 403):
                    // a FlatCombo (CleanCombo) list instead of the old free-text field. A non-empty gas missing from the
                    // catalogue is appended at the end and selected; empty → the first catalogue gas. Opening it closes
                    // an open 来源列 list; the list itself is painted at the end of paint_device from dev_combo_popup.
                    let (gas_opts, gas_cur) = device_gas_options(&draft.gas);
                    let gas_shown = gas_opts.get(gas_cur).map(|o| o.1.clone()).unwrap_or_default();
                    let gas_open = dstate.dev_combo_popup.as_ref().map(|q| q.which) == Some(DevCombo::Gas);
                    let gas_resp = ui.interact(r, ui.id().with("dev_meas_gas"), Sense::click());
                    let gas_hovered = gas_resp.hovered() && !edit_blocked;
                    if gas_hovered || gas_open { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
                    paint_clean_combo_field(ui, p, r, &gas_shown, gas_hovered, gas_open, edit_blocked);
                    if gas_resp.clicked() && !edit_blocked {
                        if gas_open { dstate.dev_combo_popup = None; }
                        else {
                            dstate.dev_src_popup = None;
                            dstate.dev_combo_popup = Some(DevComboPopup { which: DevCombo::Gas, active: gas_cur, scroll: initial_combo_scroll(gas_opts.len(), gas_cur) });
                        }
                    }
                }
                // 单位: a read-only QLineEdit (unit_combo, setReadOnly(True), NoFocus) — not editable; right-click menu = Copy + Select All
                1 => { readonly_text_input_ctx(ui, p, r, &draft.unit, ui.id().with("dev_meas_unit"), &mut dstate.dev_unit_ctx, clipboard_has_text, clipboard_override, others_blocked); }
                2 => { spin_input_ctx(ui, p, r, &mut draft.full_scale, ui.id().with("dev_meas_full"), &mut dstate.dev_full_ctx, (0.0, 1e9, 1.0, 3), clipboard_has_text, clipboard_override, others_blocked, "", true, ""); }
                3 => { spin_input_ctx(ui, p, r, &mut draft.max_setpoint, ui.id().with("dev_meas_max"), &mut dstate.dev_max_ctx, (0.0, 1e9, 1.0, 3), clipboard_has_text, clipboard_override, others_blocked, "", true, ""); }
                _ => { spin_input_ctx(ui, p, r, &mut draft.pipe_diameter, ui.id().with("dev_meas_pipe"), &mut dstate.dev_pipe_ctx, (0.0, 1000.0, 1.0, 2), clipboard_has_text, clipboard_override, others_blocked, " mm", false, ""); }
            }
        }
    }
    // 管径 hint (_MEASURE 91–92, _row 345–347): "用于估算流速；0 表示不计算" in the value column (mc.left+78) under the
    // spin, word-wrapped to the column width (previously a one-line elided 9.5 px string with the wrong wording
    // "不估算"); a fieldHint is 10.5 px #98A2B3 (SUBTLE).
    let hf = theme::regular(10.5);
    let hint_w = mc.width() - 92.0;
    // A single line when it fits (wide dialog, like Python at its 840 px default). When the card is narrower than the
    // sentence, break at the full-width semicolon first so the two clauses read 「用于估算流速；」 / 「0 表示不计算」
    // instead of splitting 表示 mid-word; each clause still falls back to char-wise wrapping if it alone is too long.
    let mut hint_lines: Vec<String> = Vec::new();
    if widgets::text_width(ui, DEVICE_PIPE_HINT, &hf) <= hint_w {
        hint_lines.push(DEVICE_PIPE_HINT.to_string());
    } else if let Some((first, rest)) = DEVICE_PIPE_HINT.split_once('；') {
        hint_lines.extend(wrapped(ui, &format!("{first}；"), &hf, hint_w));
        hint_lines.extend(wrapped(ui, rest.trim_start(), &hf, hint_w));
    } else {
        hint_lines.extend(wrapped(ui, DEVICE_PIPE_HINT, &hf, hint_w));
    }
    let mut hy = mc.top() + 86.0 + 4.0 * 37.0 + 25.0;
    for line in &hint_lines {
        if hy > mc.bottom() - 46.0 { break; }
        widgets::text(p, pos2(mc.left() + 78.0, hy), Align2::LEFT_CENTER, line, hf.clone(), SUBTLE);
        hy += 14.0;
    }
    // 气体校验 FlatCheckBox (_MEASURE 93; _row 341–349: label in grid column 0, widget in column 1; FlatCheckBox 47–64
    // paintEvent + theme.draw_flat_check 311–334): label "气体校验" (fieldLabel 11.5 px, MUTED like the other row labels
    // here); the checkbox widget starts at the value column mc.left+78: a 15×15 box at widget.left+1 centred vertically
    // (radius 3; unchecked = white fill + 1 px #B8C4D3 border; checked = ACCENT fill + white tick stroke 1.8) and the
    // text at widget.left+23, #101828 enabled / #98A2B3 disabled (edit_blocked), one line if it fits, else up to two lines.
    // The whole widget (box + text) is clickable with a pointing-hand cursor like QCheckBox/FlatCheckBox.
    let chk_y = mc.bottom() - 34.0;
    widgets::text(p, pos2(mc.left() + 12.0, chk_y), Align2::LEFT_CENTER, DEVICE_GAS_CHECK_LABEL, theme::regular(11.5), MUTED);
    let chk_left = mc.left() + 78.0;
    let chk_font = theme::regular(11.5);
    let chk_text_x = chk_left + 23.0;
    let chk_w = (mc.right() - 12.0 - chk_text_x).max(10.0);
    // One line when the full sentence fits beside the box (wide dialog / Python at 840 px). The Rust Device dialog is
    // narrower by default, so instead of a trailing ellipsis the sentence continues on a second line under the first
    // (at most two lines, 15 px apart; the hit rect covers the box and both lines).
    let chk_lines: Vec<String> = if widgets::text_width(ui, DEVICE_GAS_CHECK_TEXT, &chk_font) <= chk_w {
        vec![DEVICE_GAS_CHECK_TEXT.to_string()]
    } else {
        wrapped(ui, DEVICE_GAS_CHECK_TEXT, &chk_font, chk_w).into_iter().take(2).collect()
    };
    let chk_lines_h = 20.0 + 15.0 * (chk_lines.len().saturating_sub(1)) as f32;
    let chk_max_w = chk_lines.iter().map(|l| widgets::text_width(ui, l, &chk_font)).fold(0.0_f32, f32::max);
    let chk_rect = Rect::from_min_size(pos2(chk_left, chk_y - 10.0), vec2((23.0 + chk_max_w + 4.0).max(20.0), chk_lines_h));
    let chk = ui.interact(chk_rect, ui.id().with("dev_gas_check"), Sense::click());
    if chk.hovered() && !edit_blocked { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
    let checked = dstate.device_draft.as_ref().map(|d| d.gas_check).unwrap_or(true);
    let box_r = Rect::from_min_size(pos2(chk_left + 1.0, chk_y - 7.5), vec2(15.0, 15.0));
    if checked {
        widgets::rounded(p, box_r, 3, ACCENT, Some(ACCENT));
        widgets::icon(p, box_r, Icon::Check, Color32::WHITE, 1.8);
    } else {
        widgets::rounded(p, box_r, 3, Color32::WHITE, Some(Color32::from_rgb(0xB8, 0xC4, 0xD3)));
    }
    if chk.clicked() && !edit_blocked { if let Some(d) = dstate.device_draft.as_mut() { d.gas_check = !d.gas_check; } }
    for (li, line) in chk_lines.iter().enumerate() {
        widgets::text(p, pos2(chk_text_x, chk_y + li as f32 * 15.0), Align2::LEFT_CENTER, line, chk_font.clone(), if edit_blocked { SUBTLE } else { Color32::from_rgb(0x10, 0x18, 0x28) });
    }

    // ---------------------------------------------- footer
    // R310 (#14 visual audit): ds card ends at top+574 and the buttons started at top+578 (4 px gap). Move the footer
    // to top+584 → 10 px below the card and 9 px above the dialog bottom.
    let save = Rect::from_min_size(pos2(rect.right() - 20.0 - 56.0, rect.top() + 584.0), vec2(56.0, 30.0));
    let apply = Rect::from_min_size(pos2(save.left() - 12.0 - 56.0, save.top()), vec2(56.0, 30.0));
    let cancel = Rect::from_min_size(pos2(apply.left() - 12.0 - 56.0, save.top()), vec2(56.0, 30.0));
    if ghost(ui, p, cancel, "取消", true, ui.id().with("device_cancel")) && !edit_blocked { return Some(DialogResult::Close); }
    let apply_clicked = ghost(ui, p, apply, "应用", true, ui.id().with("device_apply")) && !edit_blocked;
    let save_clicked = (primary(ui, p, save, "保存", ui.id().with("device_save")) || enter_save) && !edit_blocked;
    // Footer feedback: the error in red, or the green 已应用草稿 line left by 应用 (apply_current 443–445, #027A48).
    if let Some(msg) = &dstate.device_feedback {
        widgets::text(p, pos2(cancel.left() - 12.0, save.center().y), Align2::RIGHT_CENTER, &widgets::elide(ui, msg, &theme::regular(11.5), 320.0), theme::regular(11.5), Color32::from_rgb(0x02, 0x7A, 0x48));
    } else if let Some(err) = &dstate.error { widgets::text(p, pos2(cancel.left() - 12.0, save.center().y), Align2::RIGHT_CENTER, &widgets::elide(ui, err, &theme::regular(11.5), 320.0), theme::regular(11.5), ERROR); }
    if save_clicked || apply_clicked {
        // accept 552 / apply_current clear the previous feedback text first.
        dstate.device_feedback = None;
        if let Some(draft) = dstate.device_draft.clone() {
            // Part 202 (R218): 保存 = accept() → its five checks first (accept_error, Python's wording and order), then
            // the _collect mapping (apply_to). 应用 = apply_current → _stash_current → _collect only: no accept checks
            // (a blank 显示名称 falls back to the old label there; full_scale 0 or max > full are stashed), and 保存
            // later refuses such a draft with accept_error's message, exactly like Python.
            let mut probe = device.clone();
            let checked = if save_clicked { draft.accept_error().map_or_else(|| draft.apply_to(&mut probe), Err) } else { draft.apply_to(&mut probe) };
            match checked {
                Ok(()) => {
                    if apply_clicked && !save_clicked {
                        // apply_current 440–445: write this page into its draft without closing the dialog. The message
                        // keeps the label of the device page as it was loaded (Python self.device.label — the cfg
                        // device on a first visit, the stashed label when the chip brought a draft back). Python's
                        // spin boxes cannot hold invalid text; Rust validates here first and shows the footer error
                        // instead of claiming the draft was applied.
                        let label = match dstate.device_drafts.iter().find(|(id, _)| *id == device.id) { Some((_, st)) => st.label.clone(), None => device.label.clone() };
                        stash_device_draft(dstate, device, &draft);
                        dstate.error = None;
                        dstate.device_feedback = Some(format!("{label}: 已应用草稿（切换设备不会丢失；点保存写入配置）。"));
                    } else {
                        // accept 563–572: one source column per device. In the settings copy the working mapping rows are
                        // excel_draft (when created) else cfg.excel.mappings; the main-window dialog checks cfg.
                        let working_maps: Vec<(String, String)> = if dstate.device_from_settings {
                            match &dstate.excel_draft {
                                Some(e) => e.rows.iter().map(|r| (r.device_id.clone(), r.column.trim().to_string())).collect(),
                                None => state.cfg.excel.mappings.iter().map(|m| (m.device_id.clone(), m.column.clone())).collect(),
                            }
                        } else { state.cfg.excel.mappings.iter().map(|m| (m.device_id.clone(), m.column.clone())).collect() };
                        if let Some(msg) = device_source_conflict(devices, &working_maps, &device.id, &draft.column) {
                            dstate.error = Some(msg);
                            return None;
                        }
                        dstate.error = None; return Some(DialogResult::SaveDevice(idx, draft));
                    }
                }
                Err(msg) => { dstate.error = Some(msg); dstate.device_feedback = None; }
            }
        }
    }
    // ---------------------------------------------- open 来源列 dropdown list (drawn last: on top of the dialog)
    // The list is painted with the window-level painter (not clipped to the dialog card) so it may hang over the
    // footer or below the dialog rectangle, like Qt's popup window. Choosing a row only changes this page's draft
    // (no save; Enter with the list open picks the highlighted row instead of pressing 保存). A click anywhere
    // outside the rows closes the list without swallowing the click (the widget under it still acts, as in Python).
    if dstate.dev_src_popup.is_some() {
        let popup_state = dstate.dev_src_popup.clone().unwrap();
        let mut popup = popup_state;
        let (picked, close) = paint_clean_combo_popup(ui, cb, &options, rect, &mut popup);
        if let Some(i) = picked {
            if let Some(draft) = dstate.device_draft.as_mut() {
                let (column, header) = device_source_pick(&draft.header, &available, &options[i].0);
                draft.column = column; draft.header = header;
            }
            dstate.dev_src_popup = None;
        } else if close {
            dstate.dev_src_popup = None;
        } else {
            dstate.dev_src_popup = Some(popup);
        }
    }
    // ---------------------------------------------- open identity-card combo list (CleanCombo; drawn last: on top)
    // One of Unit ID (letters A–Z; 74 px field → list width max(180, 74) = 180; 26 rows → 8 visible + #CBD5E1
    // scrollbar, opening scroll aligned so the current letter is visible), 串口组 (ports entries + unlisted fallback)
    // or 实验角色 (4 rows). Field rect from device_combo_field_rect. Clicking a row (or Enter with the list open)
    // writes the option's key — letter / port id / role key — into the matching draft field and closes the list;
    // clicking outside closes it without swallowing the click; Esc closes only the list (main_view); Enter never
    // presses 保存 while it is open. Same CleanCombo painter as the source lists (window-level painter, above all
    // widgets; flips/clamps against the dialog rect).
    if let Some(pop) = dstate.dev_combo_popup.clone() {
        let options: Vec<(String, String)> = {
            let draft = dstate.device_draft.as_ref().unwrap();
            match pop.which {
                DevCombo::UnitId => device_unit_options(&draft.unit_id).0,
                DevCombo::PortGroup => device_port_options(&port_pairs, &draft.port_id).0,
                DevCombo::Role => device_role_options(&draft.role).0,
                DevCombo::Gas => device_gas_options(&draft.gas).0,
                DevCombo::Blank => device_blank_options(&draft.blank).0,
            }
        };
        if !options.is_empty() {
            let field = device_combo_field_rect(rect, pop.which);
            let mut pstate = SrcComboPopup { active: pop.active.min(options.len() - 1), scroll: pop.scroll };
            let (picked, close) = paint_clean_combo_popup(ui, field, &options, rect, &mut pstate);
            if let Some(i) = picked {
                if let Some(draft) = dstate.device_draft.as_mut() {
                    match pop.which {
                        DevCombo::UnitId => draft.unit_id = options[i].0.clone(),
                        DevCombo::PortGroup => draft.port_id = options[i].0.clone(),
                        DevCombo::Role => draft.role = options[i].0.clone(),
                        DevCombo::Gas => draft.gas = options[i].0.clone(),
                        DevCombo::Blank => draft.blank = options[i].0.clone(),
                    }
                }
                dstate.dev_combo_popup = None;
            } else if close {
                dstate.dev_combo_popup = None;
            } else {
                dstate.dev_combo_popup = Some(DevComboPopup { which: pop.which, active: pstate.active, scroll: pstate.scroll });
            }
        } else {
            dstate.dev_combo_popup = None;
        }
    }
    None
}

/// compact_device_dialog._stash_current 429–438 / apply_current 440–445: keep this page's edits so a chip switch or
/// 应用 does not throw them away — stored under the device id in first-edit order (Python _drafts / _draft_mappings
/// keyed by dev.id and _dirty for the order). Python's _collect raises when a spin value cannot be converted to a
/// number, and _stash_current then returns silently; Rust drafts are raw text, so the page is stored only when it
/// validates (DeviceDraft::apply_to on a probe device). Returns true when the draft was stored or replaced.
pub(crate) fn stash_device_draft(dstate: &mut DialogState, device: &DeviceConfig, draft: &DeviceDraft) -> bool {
    let mut probe = device.clone();
    if draft.apply_to(&mut probe).is_err() { return false; }
    if let Some(slot) = dstate.device_drafts.iter_mut().find(|(id, _)| *id == device.id) { slot.1 = draft.clone(); }
    else { dstate.device_drafts.push((device.id.clone(), draft.clone())); }
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use alicat_core::model::MappingConfig;

    fn base_device() -> DeviceConfig {
        DeviceConfig { id: "ch4".into(), label: "旧名称".into(), unit_id: "A".into(), port_id: "bus1".into(), gas: "CH4".into(), unit: "SCCM".into(), full_scale: 500.0, max_setpoint: 500.0, ..DeviceConfig::default() }
    }

    #[test]
    fn device_draft_validates_and_applies() {
        let mut device = base_device();
        let mut draft = DeviceDraft::from_device(&device);
        assert_eq!(draft.label, "旧名称");
        draft.label = "新名称".into();
        draft.full_scale = "600".into();
        draft.max_setpoint = "550".into();
        draft.gas_check = false;
        draft.role = "diluent".into();
        draft.unit = "slpm".into();
        draft.apply_to(&mut device).unwrap();
        assert_eq!(device.label, "新名称");
        assert_eq!(device.full_scale, 600.0);
        assert_eq!(device.max_setpoint, 550.0);
        assert!(!device.gas_check);
        assert_eq!(device.role, "diluent");
        assert_eq!(device.unit, "slpm", "unit is only stripped, not upper-cased (_collect 405), part 191");
        // Part 202 (R218): accept()'s five checks live in accept_error() and run on 保存 only; apply_to is the _collect mapping.
        let mut bad = draft.clone(); bad.full_scale = "abc".into();
        assert!(bad.apply_to(&mut device).unwrap_err().contains("满量程"));
        assert_eq!(device.full_scale, 600.0);
        assert_eq!(bad.accept_error(), None, "unparseable text is left to apply_to's parse error, not an accept check");
        let mut over = draft.clone(); over.max_setpoint = "700".into();
        assert_eq!(over.accept_error().as_deref(), Some("最大设定不能超过满量程。"), "accept 559–560 wording (part 201)");
        let mut over_applied = device.clone(); over.apply_to(&mut over_applied).expect("apply_to = _collect: no accept checks");
        assert_eq!(over_applied.max_setpoint, 700.0);
        let mut blank = draft.clone(); blank.label = "   ".into();
        assert_eq!(blank.accept_error().as_deref(), Some("显示名称不能为空。"), "accept 555 rejects a blank 显示名称");
        let mut blank_applied = device.clone(); blank.apply_to(&mut blank_applied).expect("_collect 402: a blank label keeps the old label");
        assert_eq!(blank_applied.label, "新名称");
        // accept 557–558 reject non-positive scales with Python's wording; negative text keeps the Rust parse guard
        let mut zero_fs = draft.clone(); zero_fs.full_scale = "0".into(); zero_fs.max_setpoint = "1".into();
        assert_eq!(zero_fs.accept_error().as_deref(), Some("满量程必须大于 0。"));
        let mut zero_max = draft.clone(); zero_max.max_setpoint = "0".into();
        assert_eq!(zero_max.accept_error().as_deref(), Some("最大设定必须大于 0。"));
        let mut zero_applied = device.clone(); zero_max.apply_to(&mut zero_applied).expect("apply_to = _collect allows max 0");
        assert_eq!(zero_applied.max_setpoint, 0.0);
        let mut neg_fs = draft.clone(); neg_fs.full_scale = "-5".into();
        assert_eq!(neg_fs.apply_to(&mut device).unwrap_err(), "满量程 必须是非负有限数字", "programmatic negative text keeps the Rust-side parse guard (part 199)");
        let mut bad = draft.clone(); bad.source_offset = "oops".into();
        assert!(bad.apply_to(&mut device).unwrap_err().contains("换算偏移"));
        // Unit ID is not rejected any more when it is not a single letter: the combo only shows the upper-cased first
        // character when it is A–Z, else A, and Python _collect 407–408 saves that shown letter.
        let mut odd = draft.clone(); odd.unit_id = "ABC".into();
        odd.apply_to(&mut device).unwrap();
        assert_eq!(device.unit_id, "A", "Unit ID ABC resolves to the combo-shown letter A");
    }

    #[test]
    fn device_draft_apply_resolves_combo_values_like_python_collect() {
        // P5c part 184 (R200): DeviceDraft::apply_to / apply_mappings read combo-derived fields through the same
        // option tables the device-dialog combos display, because compact_device_dialog._collect 403–408 / 424 reads
        // the widget state (currentText()/currentData()), not the remembered raw value.
        // 期望气体: _select_device 460–465 (empty → first catalogue item; unknown non-empty → appended custom entry) +
        // _collect 403 currentText().strip(). 实验角色: 466–467 (role or "unknown").lower() findData, max(0, ·) → index 0
        // fuel on a miss; _collect 404 currentData() or "unknown". Unit ID: 475–476 + _unit_id() 393–397. 空值策略:
        // 484–486 findData("hold" if blank == "previous" else blank), max(0, ·) + _collect 424 currentData() or "error".
        let names = alicat_core::gases::gas_names();
        assert!(names.len() > 8, "catalogue available");
        let apply = |edit: &dyn Fn(&mut DeviceDraft)| -> DeviceConfig {
            let mut dev = base_device();
            let mut draft = DeviceDraft::from_device(&dev);
            edit(&mut draft);
            draft.apply_to(&mut dev).expect("draft applies");
            dev
        };
        // --- 期望气体
        assert_eq!(apply(&|d| d.gas = "".into()).gas, names[0], "empty remembered gas shows the first catalogue gas and saves it");
        assert_eq!(apply(&|d| d.gas = "CH4".into()).gas, "CH4", "catalogue name unchanged");
        let fake = "ZZZ_NOT_A_CATALOGUE_GAS";
        assert_eq!(apply(&|d| d.gas = fake.into()).gas, fake, "unknown non-empty gas is shown as the appended custom entry and saved as is");
        assert_eq!(apply(&|d| d.gas = " CH4 ".into()).gas, "CH4", "the shown custom entry is trimmed by _collect 403");
        assert_eq!(apply(&|d| d.gas = "  ".into()).gas, "", "whitespace-only gas is trimmed to the empty string (validate_config then warns 未填写气体, no hard error here)");
        assert_eq!(apply(&|d| d.gas = "ch4".into()).gas, "ch4", "findText is case-sensitive; lowercase ch4 is appended and saved as typed");
        // --- 实验角色
        assert_eq!(apply(&|d| d.role = "".into()).role, "unknown", "empty role shows 未分类 (unknown)");
        assert_eq!(apply(&|d| d.role = "diluent".into()).role, "diluent");
        assert_eq!(apply(&|d| d.role = "DILUENT".into()).role, "diluent", "lower-cased findData matches the valid role");
        assert_eq!(apply(&|d| d.role = " Unknown ".into()).role, "fuel", "no trim before lower(): findData misses → max(0, -1) selects index 0 (燃料 fuel)");
        assert_eq!(apply(&|d| d.role = "Weird Role".into()).role, "fuel", "unrecognised non-empty role selects index 0 (燃料 fuel)");
        assert_eq!(apply(&|d| d.role = "coflow".into()).role, "coflow");
        // --- Unit ID
        assert_eq!(apply(&|d| d.unit_id = "".into()).unit_id, "A", "empty → (unit_id or A).upper()[:1] = A");
        assert_eq!(apply(&|d| d.unit_id = "a".into()).unit_id, "A", "lower-case letter → upper-cased first character");
        assert_eq!(apply(&|d| d.unit_id = "ABC".into()).unit_id, "A", "multi-letter → only the first character is shown/saved");
        assert_eq!(apply(&|d| d.unit_id = "b2".into()).unit_id, "B");
        assert_eq!(apply(&|d| d.unit_id = " z ".into()).unit_id, "A", "first character is a space → not A–Z → index 0 (A)");
        assert_eq!(apply(&|d| d.unit_id = "1".into()).unit_id, "A", "non-letter first character → index 0 (A)");
        // --- 显示名称 / 单位 / 串口组: _collect 402/405/406 fallbacks (part 191; apply_to is _collect only again in part 202
        // — the accept 555 blank-label check moved to accept_error(), which 保存 runs before apply_to)
        let mut dev = base_device(); dev.label = "旧名称".into(); dev.unit = "SCCM".into(); dev.port_id = "bus1".into();
        let mut dr = DeviceDraft::from_device(&dev); dr.label = "   ".into(); dr.unit = "  ".into(); dr.port_id = "".into();
        dr.apply_to(&mut dev).expect("a blank label / unit / port id keeps the old values in _collect");
        assert_eq!((dev.label.as_str(), dev.unit.as_str(), dev.port_id.as_str()), ("旧名称", "SCCM", "bus1"), "or dev.label / or dev.unit / or dev.port_id fall back to the remembered device");
        assert_eq!(dr.accept_error().as_deref(), Some("显示名称不能为空。"), "保存 (accept 555) refuses the same blank label");
        let mut dr = DeviceDraft::from_device(&dev); dr.label = "  新名称  ".into(); dr.unit = " slpm ".into(); dr.port_id = " bus 1 ".into();
        dr.apply_to(&mut dev).expect("named edits apply");
        assert_eq!((dev.label.as_str(), dev.unit.as_str(), dev.port_id.as_str()), ("新名称", "slpm", " bus 1 "), "label is stripped, unit is stripped but keeps its case (no upper-casing in _collect 405), port id is taken verbatim (no trim)");
        // --- other fields keep their previous treatment
        let dev = apply(&|d| { d.label = "  新名称  ".into(); d.unit = " SLPM ".into(); d.full_scale = " 600 ".into(); d.max_setpoint = "550".into(); d.pipe_diameter = "12.5".into(); d.gas_check = false; });
        assert_eq!((dev.label.as_str(), dev.unit.as_str(), dev.full_scale, dev.max_setpoint, dev.pipe_diameter_mm, dev.gas_check), ("新名称", "SLPM", 600.0, 550.0, 12.5, false));
        // --- 空值策略 (mapping.blank) via apply_mappings
        let apply_blank = |blank: &str, with_mapping: bool| -> String {
            let mut cfg = AppConfig::default();
            if with_mapping { cfg.excel.mappings.push(MappingConfig { device_id: "ch4".into(), column: "H".into(), scale: 1.0, offset: 0.0, blank: "error".into(), ..MappingConfig::default() }); }
            let mut draft = DeviceDraft::from_device_with_cfg(&base_device(), &cfg);
            draft.blank = blank.into();
            draft.apply_mappings(&mut cfg, "ch4", &[]).expect("mapping applies");
            cfg.excel.mappings.iter().find(|m| m.device_id == "ch4").unwrap().blank.clone()
        };
        for existing in [true, false] {
            assert_eq!(apply_blank("error", existing), "error");
            assert_eq!(apply_blank("zero", existing), "zero");
            assert_eq!(apply_blank("hold", existing), "hold");
            assert_eq!(apply_blank("previous", existing), "hold", "legacy previous is shown as 沿用上一工况 (hold) and saved as hold");
            assert_eq!(apply_blank("", existing), "error", "empty → currentData() falls back to error");
            assert_eq!(apply_blank("weird", existing), "error", "unknown → index 0 (报错并阻止应用, error)");
            assert_eq!(apply_blank("ERROR", existing), "error", "findData is case-sensitive → index 0");
        }
        // mapped scale/offset still stored as before alongside the resolved blank
        let mut cfg = AppConfig::default();
        cfg.excel.mappings.push(MappingConfig { device_id: "ch4".into(), column: "H".into(), scale: 1.0, offset: 0.0, blank: "error".into(), ..MappingConfig::default() });
        let mut draft = DeviceDraft::from_device_with_cfg(&base_device(), &cfg);
        draft.source_scale = "2.5".into(); draft.source_offset = "-0.5".into(); draft.blank = "previous".into();
        draft.apply_mappings(&mut cfg, "ch4", &[]).unwrap();
        let m = cfg.excel.mappings.iter().find(|m| m.device_id == "ch4").unwrap();
        assert_eq!((m.scale, m.offset, m.blank.as_str()), (2.5, -0.5, "hold"));
    }

    #[test]
    fn device_draft_applies_mapping_scale_and_blank_policy() {
        let mut cfg = AppConfig::default();
        cfg.excel.mappings.push(MappingConfig { device_id: "ch4".into(), column: "H".into(), scale: 1.0, offset: 0.0, blank: "error".into(), ..MappingConfig::default() });
        let mut device = base_device();
        let mut draft = DeviceDraft::from_device_with_cfg(&device, &cfg);
        assert_eq!(draft.source_scale, "1.000000");
        draft.source_scale = "2.5".into();
        draft.source_offset = "-0.5".into();
        draft.blank = "zero".into();
        draft.apply_to(&mut device).unwrap();
        draft.apply_mappings(&mut cfg, "ch4", &[]).unwrap();
        assert_eq!(cfg.excel.mappings[0].scale, 2.5);
        assert_eq!(cfg.excel.mappings[0].offset, -0.5);
        assert_eq!(cfg.excel.mappings[0].blank, "zero");
        let back = DeviceDraft::from_device_with_cfg(&device, &cfg);
        assert_eq!(back.source_scale, "2.500000");
        assert_eq!(back.blank, "zero");
    }

    #[test]
    fn device_draft_formatted_for_reload_matches_qdoublespinbox_setvalue_display() {
        // P5c part 203 (R219): compact_device_dialog._select_device 477–483 loads a stashed draft with setValue(float);
        // Qt displays the value with the spin box's decimals (+ group separators for 满量程 / 最大设定), e.g. a typed
        // "600" comes back as "600.000". Rust stashes the raw text, so reloading formats Acceptable texts only.
        let mut dev = base_device();
        dev.label = "旧名称".into();
        let draft = DeviceDraft {
            full_scale: "1234.5".into(), max_setpoint: "600".into(), pipe_diameter: "12.5".into(),
            source_scale: "1.5".into(), source_offset: "-0.5".into(), label: "新名称".into(), gas_check: false,
            ..DeviceDraft::from_device(&dev)
        };
        let f = draft.formatted_for_reload();
        assert_eq!((f.full_scale.as_str(), f.max_setpoint.as_str(), f.pipe_diameter.as_str()), ("1,234.500", "600.000", "12.50"), "grouped 满量程 / 最大设定 with thousands separators; 管径 2 decimals");
        assert_eq!((f.source_scale.as_str(), f.source_offset.as_str()), ("1.500000", "-0.500000"), "换算比例 / 换算偏移 6 decimals, negative offset valid");
        assert_eq!((f.label.as_str(), f.gas_check), ("新名称", false), "non-spin fields are copied unchanged");
        // zeros, a fraction below 1, a leading plus, and grouped values above 999
        let z = DeviceDraft { full_scale: "0".into(), max_setpoint: "0.0".into(), pipe_diameter: ".5".into(), source_scale: "0".into(), source_offset: "+0.25".into(), ..draft.clone() }.formatted_for_reload();
        assert_eq!((z.full_scale.as_str(), z.max_setpoint.as_str(), z.pipe_diameter.as_str()), ("0.000", "0.000", "0.50"));
        assert_eq!((z.source_scale.as_str(), z.source_offset.as_str()), ("0.000000", "0.250000"));
        let big = DeviceDraft { full_scale: "1000000".into(), max_setpoint: "999999.999".into(), ..draft.clone() }.formatted_for_reload();
        assert_eq!((big.full_scale.as_str(), big.max_setpoint.as_str()), ("1,000,000.000", "999,999.999"));
        // not Acceptable (programmatic drafts / Intermediate leftovers) → kept verbatim, like the interpretText path (part 199)
        let odd = DeviceDraft { full_scale: "abc".into(), max_setpoint: "".into(), pipe_diameter: "2000000000".into(), source_scale: "1.5.2".into(), source_offset: "-".into(), ..draft.clone() }.formatted_for_reload();
        assert_eq!((odd.full_scale.as_str(), odd.max_setpoint.as_str(), odd.pipe_diameter.as_str()), ("abc", "", "2000000000"), "Invalid / Intermediate texts are kept");
        assert_eq!((odd.source_scale.as_str(), odd.source_offset.as_str()), ("1.5.2", "-"), "Invalid / Intermediate scale texts are kept");
        // the original draft is not mutated
        assert_eq!((draft.full_scale.as_str(), draft.max_setpoint.as_str()), ("1234.5", "600"));
    }

    #[test]
    fn serial_draft_starts_from_configured_ports() {
        let ports = vec![PortConfig { id: "bus1".into(), port: "COM3".into(), baud: 19200, protocol: "ascii".into(), ..PortConfig::default() }];
        let draft = SerialDraft::from_ports(&ports);
        assert_eq!(draft.rows.len(), 1);
        assert_eq!(draft.rows[0].port, "COM3");
        assert_eq!(draft.selected, None);
    }

    #[test]
    fn dialog_button_palette_matches_the_python_stylesheet_states() {
        let rgb = |r: u8, g: u8, b: u8| Color32::from_rgb(r, g, b);
        let white = Color32::WHITE;
        // ordinary: idle (app FIELD_LINE border, INK label) / hover / pressed / disabled
        assert_eq!(button_palette(ButtonKind::Ordinary, false, false, true), (SURFACE, FIELD_LINE, INK));
        assert_eq!(button_palette(ButtonKind::Ordinary, true, false, true), (rgb(0xF2, 0xF4, 0xF7), rgb(0xB8, 0xC4, 0xD3), rgb(0x34, 0x40, 0x54)));
        assert_eq!(button_palette(ButtonKind::Ordinary, true, true, true), (rgb(0xE9, 0xEE, 0xF5), rgb(0xB8, 0xC4, 0xD3), rgb(0x10, 0x18, 0x28)));
        assert_eq!(button_palette(ButtonKind::Ordinary, false, false, false), (rgb(0xF9, 0xFA, 0xFB), rgb(0xE4, 0xE7, 0xEC), rgb(0x98, 0xA2, 0xB3)));
        // primary: #316CF4 -> hover #245FD8 -> pressed #1D4ED8, always white text
        assert_eq!(button_palette(ButtonKind::Primary, false, false, true), (ACCENT, ACCENT, white));
        assert_eq!(button_palette(ButtonKind::Primary, true, false, true), (rgb(0x24, 0x5F, 0xD8), rgb(0x24, 0x5F, 0xD8), white));
        assert_eq!(button_palette(ButtonKind::Primary, true, true, true), (rgb(0x1D, 0x4E, 0xD8), rgb(0x1D, 0x4E, 0xD8), white));
        assert_eq!(ACCENT, rgb(0x31, 0x6C, 0xF4));
    }


    #[test]
    fn help_matches_filters_like_python_and_carries_the_full_python_content() {
        use crate::ui::help_content::{SECTIONS, total_entries};
        assert_eq!(SECTIONS.len(), 6);
        assert_eq!(total_entries(), 25, "Python SECTIONS has 25 entries");
        assert_eq!(SECTIONS.iter().map(|(_, i)| i.len()).collect::<Vec<_>>(), vec![3, 7, 5, 3, 4, 3]);
        assert_eq!(SECTIONS[0].0, "开始使用");
        assert_eq!(SECTIONS[5].0, "数据与文件");
        // empty query -> only the selected section's entries
        assert_eq!(help_matches("", 0), vec![(0, vec![0, 1, 2])]);
        assert_eq!(help_matches("   ", 1), vec![(1, (0..7).collect::<Vec<_>>())]);
        assert!(help_matches("", 99).is_empty(), "out-of-range topic shows nothing");
        // a query searches every section, case-insensitively, on question + answer
        let eeprom = help_matches("  eeprom ", 0);
        assert!(eeprom.iter().any(|(s, _)| *s == 2), "写入与 EEPROM 磨损 section hit: {eeprom:?}");
        for (si, entries) in &eeprom {
            for ei in entries { let (q, a) = SECTIONS[*si].1[*ei]; assert!(format!("{q}{a}").to_lowercase().contains("eeprom"), "{q}"); }
        }
        let expected: usize = SECTIONS.iter().map(|(_, items)| items.iter().filter(|(q, a)| format!("{q}{a}").to_lowercase().contains("eeprom")).count()).sum();
        assert!(expected >= 2);
        assert_eq!(eeprom.iter().map(|(_, e)| e.len()).sum::<usize>(), expected);
        // a term that only appears in an answer of the last section (气体列表从哪来？ mentions FlowVision)
        let hit = help_matches("flowvision", 0);
        assert!(hit.iter().any(|(s, e)| *s == 5 && e.contains(&2)), "气体列表 entry: {hit:?}");
        // a Chinese term from a question of the EEPROM section
        let q = help_matches("调零", 0);
        assert!(q.iter().any(|(s, e)| *s == 2 && e.contains(&4)), "调零有什么限制: {q:?}");
        // the query ignores which topic is selected
        assert_eq!(help_matches("flowvision", 0), help_matches("flowvision", 4));
        // no match -> nothing (the dialog then shows 没有匹配的问题。)
        assert!(help_matches("zzzz-no-such-topic", 0).is_empty());
    }

}
