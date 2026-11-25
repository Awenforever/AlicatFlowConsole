"""Read the user's blocked workbook or a normalized flat workbook.

The current workbook has six pressure sheets and four mixture blocks per
sheet, with repeated headers, merged metadata cells, and 318 condition rows.
The parser below turns that into a flat, stable condition list.
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

from .dwell import find_dwell_column, parse_dwell_seconds
from .models import (
    AppConfig, Condition, DeviceConfig, ExcelConfig, MappingConfig,
    WorkbookData,
)

_PRESSURE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*kPa", re.IGNORECASE)
_NUMBER_RE = re.compile(
    r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
)
_THOUSANDS_RE = re.compile(
    r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d*)?(?:[eE][+-]?\d+)?"
)


class ExcelLoadError(Exception):
    """Raised when the workbook cannot be parsed at all."""


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def _parse_number(value: Any) -> tuple[float | None, str]:
    """Return (value, status) where status is ok, blank or invalid.

    Invalid means a non-empty cell that is not a finite plain decimal number.
    Callers must not turn this into a blank fallback: a malformed Excel cell
    has to block the row instead of silently becoming zero.
    """
    if value is None:
        return None, "blank"
    if isinstance(value, bool):
        return None, "invalid"
    if isinstance(value, (int, float)):
        number = float(value)
        return (number, "ok") if math.isfinite(number) else (None, "invalid")
    text = _clean_text(value)
    if not text:
        return None, "blank"
    normalized = text
    if "," in normalized:
        if not _THOUSANDS_RE.fullmatch(normalized):
            return None, "invalid"
        normalized = normalized.replace(",", "")
    if not _NUMBER_RE.fullmatch(normalized):
        return None, "invalid"
    try:
        number = float(normalized)
    except ValueError:
        return None, "invalid"
    return (number, "ok") if math.isfinite(number) else (None, "invalid")


def _as_float(value: Any) -> float | None:
    return _parse_number(value)[0]


def _cell_preview(value: Any) -> str:
    text = _clean_text(value)
    if len(text) > 48:
        text = text[:45] + "..."
    return repr(text) if text else "空"


def _merged_value(ws: Any, row: int, col: int) -> Any:
    for rng in ws.merged_cells.ranges:
        if rng.min_row <= row <= rng.max_row and rng.min_col <= col <= rng.max_col:
            return ws.cell(rng.min_row, rng.min_col).value
    return ws.cell(row, col).value


def _column_index(letter: str) -> int | None:
    text = (letter or "").strip().upper()
    if not text:
        return None
    try:
        return column_index_from_string(text)
    except ValueError:
        return None


def _header_value(ws: Any, row: int, col: int) -> str:
    return _clean_text(ws.cell(row, col).value)


def _row_has_any(ws: Any, row: int) -> bool:
    """A source row can be useful even before a device column is mapped."""
    return any(
        ws.cell(row, col).value is not None
        for col in range(1, ws.max_column + 1)
    )


def _row_source_values(ws: Any, row: int) -> dict[str, Any]:
    """Capture the row exactly as it appears, keyed by Excel column letter."""
    values: dict[str, Any] = {}
    for col in range(1, ws.max_column + 1):
        value = _merged_value(ws, row, col)
        if value is not None:
            values[get_column_letter(col)] = value
    return values


def _display_columns(headers_by_sheet: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Columns the operator can bind, keyed by sheet when it matters.

    One sheet: plain letters ("H").  Several sheets: every sheet gets its own
    entry ("20kPa!H"), because the same letter can mean different things in
    different sheets and a device must be bindable to a specific one.
    """
    if len(headers_by_sheet) <= 1:
        headers = next(iter(headers_by_sheet.values()), [])
        return [
            (get_column_letter(idx + 1), label.strip())
            for idx, label in enumerate(headers)
            if label.strip()
        ]
    columns: list[tuple[str, str]] = []
    for sheet, headers in headers_by_sheet.items():
        for idx, label in enumerate(headers):
            if label.strip():
                columns.append((f"{sheet}!{get_column_letter(idx + 1)}",
                                label.strip()))
    return columns


def _split_column(key: str) -> tuple[str | None, str]:
    """Split "Sheet!H" into (sheet, letter); plain "H" has no sheet."""
    text = (key or "").strip()
    if not text:
        return None, ""
    if "!" in text:
        sheet, _, letter = text.rpartition("!")
        return sheet.strip(), letter.strip().upper()
    return None, text.upper()

def _detect_header_row(ws: Any) -> tuple[int, int]:
    """Find (header_row, first_data_row) without assuming any layout.

    A header row is the row just above the first row that carries a number.
    If the very first row already has numbers the sheet has no header and the
    data starts there.  Scanning stops at the first numeric row, so a notes
    row further down can never steal the header (it has no data above it).
    """
    limit = min(ws.max_row, 400)
    max_col = max(1, ws.max_column)
    first_numeric = 0
    for row in range(1, limit + 1):
        for col in range(1, max_col + 1):
            value = ws.cell(row, col).value
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                first_numeric = row
                break
        if first_numeric:
            break
    if not first_numeric:
        return 1, 1
    if first_numeric == 1:
        return 0, 1
    header_row = first_numeric
    for row in range(first_numeric - 1, 0, -1):
        values = [_clean_text(ws.cell(row, c).value) for c in range(1, max_col + 1)]
        labels = [v for v in values if v]
        has_number = any(_as_float(v) is not None for v in labels)
        if len(labels) >= 2 and not has_number:
            header_row = row
            break
    return header_row, max(header_row + 1, first_numeric)


def _row_has_number(ws: Any, row: int, max_col: int) -> bool:
    for col in range(1, max_col + 1):
        value = ws.cell(row, col).value
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if isinstance(value, str) and _as_float(value) is not None:
            return True
    return False


def _find_header_rows(ws: Any, token: str) -> list[int]:
    target = token.strip()
    if not target:
        return []
    found: list[int] = []
    for row in range(1, ws.max_row + 1):
        for col in range(1, min(ws.max_column, 6) + 1):
            if _clean_text(ws.cell(row, col).value) == target:
                found.append(row)
                break
    return found


def _open_workbook(path: str) -> tuple[Any, str, Path | None]:
    source = Path(path)
    temp_copy: Path | None = None
    try:
        wb = openpyxl.load_workbook(source, data_only=True, read_only=False)
        return wb, str(source), None
    except PermissionError:
        # The user may have the workbook open in Excel. Read a snapshot
        # rather than asking them to close it; never write to the source.
        fd, temp_name = tempfile.mkstemp(prefix="alicat_workbook_", suffix=".xlsx")
        temp_copy = Path(temp_name)
        with open(fd, "wb") as _:
            pass
        shutil.copy2(source, temp_copy)
        wb = openpyxl.load_workbook(temp_copy, data_only=True, read_only=False)
        return wb, str(source), temp_copy


def _attach_dwell_columns(data: WorkbookData) -> None:
    """Fill every condition's hold time from whatever column declares it.

    The hold column is optional: sheets without one keep the manual workflow.
    A condition whose cell is blank simply has no hold, which is different
    from a bad value and must not become an error.
    """
    for sheet, headers in (data.headers or {}).items():
        column = find_dwell_column(headers)
        if not column:
            continue
        if not data.dwell_column:
            data.dwell_column = column
        try:
            index = headers.index(column)
        except ValueError:
            continue
        letter = get_column_letter(index + 1)
        for condition in data.conditions:
            if condition.sheet != sheet:
                continue
            raw_value = (condition.source_values or {}).get(letter)
            seconds = parse_dwell_seconds(raw_value)
            if seconds is None:
                if raw_value not in (None, ""):
                    condition.warnings.append(
                        f"保温列 {column} 的值 {raw_value!r} 不是秒数，已忽略")
                continue
            condition.dwell_seconds = float(seconds)


def load_workbook_data(cfg: ExcelConfig, path_override: str | None = None,
                       devices: list[DeviceConfig] | None = None) -> WorkbookData:
    path = (path_override or cfg.path or "").strip()
    if not path:
        raise ExcelLoadError("还没有选择 Excel 文件。")
    if not Path(path).exists():
        raise ExcelLoadError(f"Excel 文件不存在：{path}")

    wb, source, temp_copy = _open_workbook(path)
    try:
        sheets = list(wb.sheetnames)
        if cfg.sheets:
            missing = [s for s in cfg.sheets if s not in sheets]
            if missing:
                raise ExcelLoadError("找不到工作表：" + ", ".join(missing))
            selected = [s for s in sheets if s in cfg.sheets]
        else:
            selected = sheets

        # One generic reader for every workbook: find the header row, treat the
        # rows below as conditions, and take each device's value from its own
        # configured column.  No layout/format/token settings exist any more.
        data = _load_auto(wb, selected, cfg, source, devices or [])
    finally:
        try:
            wb.close()
        except Exception:
            pass
        if temp_copy and temp_copy.exists():
            try:
                temp_copy.unlink()
            except OSError:
                pass

    data.sheets = selected
    _attach_dwell_columns(data)
    if not data.conditions:
        data.errors.append("没有读到任何有效工况；请检查表头行、列映射和数据范围。")
    if data.errors:
        raise ExcelLoadError("\n".join(data.errors[:8]))
    return data


def _load_blocked(wb: Any, selected: list[str], cfg: ExcelConfig,
                  source: str, devices: list[DeviceConfig]) -> WorkbookData:
    conditions: list[Condition] = []
    headers_by_sheet: dict[str, list[str]] = {}
    warnings: list[str] = []
    errors: list[str] = []
    block_counts: dict[str, list[int]] = {}
    max_by_device: dict[str, float] = {}
    device_map = {d.id: d for d in devices}
    previous_values: dict[str, float] = {}

    for sheet_name in selected:
        ws = wb[sheet_name]
        header_rows = _find_header_rows(ws, cfg.header_token)
        if not header_rows:
            errors.append(f"工作表 {sheet_name} 找不到表头“{cfg.header_token}”。")
            continue

        # Record the first header row for signature/UI.
        first_header = header_rows[0]
        headers_by_sheet[sheet_name] = [
            _header_value(ws, first_header, c)
            for c in range(1, ws.max_column + 1)
        ]

        flow_cols = {}
        for mapping in cfg.mappings:
            if not mapping.column:
                continue
            col = _column_index(mapping.column)
            if col is None:
                errors.append(f"映射列 {mapping.column!r} 无效。")
                continue
            flow_cols[mapping.device_id] = col
            actual_header = _header_value(ws, first_header, col)
            if mapping.header and actual_header and mapping.header != actual_header:
                warnings.append(
                    f"{sheet_name}: 列 {mapping.column} 表头为 {actual_header!r}，"
                    f"配置中记录的是 {mapping.header!r}；请确认映射。"
                )

        for block_no, header_row in enumerate(header_rows, start=1):
            end_row = (header_rows[block_no] - 1
                       if block_no < len(header_rows) else ws.max_row)
            data_start = header_row + 1
            if data_start > end_row:
                continue

            pressure_raw = _merged_value(ws, data_start, _column_index(cfg.pressure_column) or 2)
            mixture_raw = _merged_value(ws, data_start, _column_index(cfg.mixture_column) or 3)
            pressure = _parse_pressure(pressure_raw, sheet_name)
            mixture = _clean_text(mixture_raw)
            block_count = 0

            for row in range(data_start, end_row + 1):
                seq_raw = _merged_value(ws, row, _column_index(cfg.sequence_column) or 1)
                raw_values: dict[str, float | None] = {}
                invalid_values: dict[str, str] = {}
                row_has_data = False
                for mapping in cfg.mappings:
                    if not mapping.enabled or not mapping.column:
                        continue
                    col = flow_cols.get(mapping.device_id)
                    if col is None:
                        continue
                    cell_value = ws.cell(row, col).value
                    if cell_value is not None:
                        row_has_data = True
                    number, status = _parse_number(cell_value)
                    raw_values[mapping.device_id] = number
                    if status == "invalid":
                        invalid_values[mapping.device_id] = _cell_preview(cell_value)
                if not row_has_data and seq_raw is None and not _row_has_any(ws, row):
                    continue

                block_count += 1
                seq = _clean_text(seq_raw) if seq_raw is not None else str(block_count)
                cond_errors: list[str] = []
                cond_warnings: list[str] = []
                targets: dict[str, float] = {}
                raw_out: dict[str, float | None] = {}

                if pressure is None:
                    cond_warnings.append("压力为空，无法从 B 列读取。")
                    pressure = _parse_pressure(None, sheet_name)

                for mapping in cfg.mappings:
                    if not mapping.enabled or not mapping.column:
                        continue
                    raw = raw_values.get(mapping.device_id)
                    raw_out[mapping.device_id] = raw
                    if raw is None:
                        invalid = invalid_values.get(mapping.device_id)
                        if invalid is not None:
                            cond_errors.append(
                                f"{mapping.device_id} 的 Excel 值不是有效数字："
                                f"{invalid}。"
                            )
                            continue
                        if mapping.blank == "zero":
                            raw = 0.0
                            cond_warnings.append(
                                f"{mapping.device_id} 空值，按空值策略填 0。"
                            )
                        elif mapping.blank == "hold":
                            if mapping.device_id in previous_values:
                                raw = previous_values[mapping.device_id]
                                cond_warnings.append(
                                    f"{mapping.device_id} 空值，沿用上一工况 "
                                    f"{raw:.4f}。"
                                )
                            else:
                                cond_errors.append(
                                    f"{mapping.device_id} 空值且没有上一工况可沿用。"
                                )
                                continue
                        elif mapping.blank not in ("error",):
                            # An unsupported policy is a configuration fault,
                            # not an empty cell: naming it saves the operator
                            # from editing the workbook.
                            cond_errors.append(
                                f"{mapping.device_id} 的空值策略无效："
                                f"{mapping.blank}（应为 error / zero / hold）。"
                            )
                            continue
                        else:
                            cond_errors.append(
                                f"{mapping.device_id} 的 Excel 单元格为空。"
                            )
                            continue
                    target = _declared_to_device(
                        float(raw) * float(mapping.scale) + float(mapping.offset),
                        mapping, device_map.get(mapping.device_id))
                    if not math.isfinite(target):
                        cond_errors.append(f"{mapping.device_id} 目标值不是有限数字。")
                        continue
                    device = device_map.get(mapping.device_id)
                    if device:
                        limit = min(device.full_scale, device.max_setpoint) if device.full_scale > 0 else device.max_setpoint
                        if target < 0 and not _allow_negative(device):
                            cond_errors.append(
                                f"{mapping.device_id} 目标 {target} < 0；"
                                "该设备未允许负值。"
                            )
                        if limit and abs(target) > limit + 1e-9:
                            cond_errors.append(
                                f"{mapping.device_id} 目标 {target} 超出允许上限 {limit}。"
                            )
                    targets[mapping.device_id] = target
                    previous_values[mapping.device_id] = target
                    max_by_device[mapping.device_id] = max(
                        max_by_device.get(mapping.device_id, 0.0), target
                    )

                cond_id = f"{sheet_name}|B{block_no}|{seq}"
                condition = Condition(
                    index=len(conditions),
                    condition_id=cond_id,
                    sheet=sheet_name,
                    pressure_kpa=pressure,
                    mixture=mixture,
                    sequence=seq,
                    source_row=row,
                    block_index=block_no,
                    raw=raw_out,
                    targets=targets,
                    source_values=_row_source_values(ws, row),
                    errors=cond_errors,
                    warnings=cond_warnings,
                )
                conditions.append(condition)

            block_counts.setdefault(sheet_name, []).append(block_count)

    signature = _signature(selected, headers_by_sheet, cfg)
    return WorkbookData(
        path=source,
        layout="blocked",
        conditions=conditions,
        sheets=selected,
        headers=headers_by_sheet,
        display_columns=_display_columns(headers_by_sheet),
        warnings=warnings,
        errors=errors,
        max_by_device=max_by_device,
        stats={
            "total": len(conditions),
            "sheets": len(selected),
            "blocks": sum(len(v) for v in block_counts.values()),
            "block_counts": block_counts,
            "signature": signature,
        },
    )


def _load_flat(wb: Any, selected: list[str], cfg: ExcelConfig,
               source: str, devices: list[DeviceConfig]) -> WorkbookData:
    conditions: list[Condition] = []
    headers_by_sheet: dict[str, list[str]] = {}
    warnings: list[str] = []
    errors: list[str] = []
    max_by_device: dict[str, float] = {}
    device_map = {d.id: d for d in devices}
    previous_values: dict[str, float] = {}

    for sheet_name in selected:
        ws = wb[sheet_name]
        header_row = int(cfg.header_row or 0)
        start_row = max(header_row + 1, int(cfg.data_start_row or 0))
        end_row = int(cfg.data_end_row) if cfg.data_end_row else ws.max_row
        headers_by_sheet[sheet_name] = (
            [_header_value(ws, header_row, c) for c in range(1, ws.max_column + 1)]
            if header_row > 0 else [""] * ws.max_column
        )

        for row in range(start_row, min(end_row, ws.max_row) + 1):
            raw_values: dict[str, float | None] = {}
            invalid_values: dict[str, str] = {}
            row_has_data = False
            for mapping in cfg.mappings:
                if not mapping.enabled or not mapping.column:
                    continue
                bound_sheet, letter = _split_column(mapping.column)
                if bound_sheet and bound_sheet != sheet_name:
                    continue
                col = _column_index(letter)
                if col is None:
                    errors.append(f"映射列 {mapping.column!r} 无效。")
                    continue
                cell_value = ws.cell(row, col).value
                number, status = _parse_number(cell_value)
                if number is not None:
                    # Only a numeric cell makes this row a condition; a row
                    # of repeated headings is not data in any layout.
                    row_has_data = True
                raw_values[mapping.device_id] = number
                if status == "invalid":
                    invalid_values[mapping.device_id] = _cell_preview(cell_value)
            # A condition is a row that actually carries a value in at least
            # one bound column; rows of headings or notes are not conditions,
            # whatever their layout.
            if not row_has_data and not _row_has_number(
                    ws, row, ws.max_column):
                continue

            # No configured column means no value: never fall back to A/B/C,
            # which would silently adopt one particular workbook layout.
            seq = ""
            seq_col = _column_index(cfg.sequence_column)
            if seq_col is not None:
                seq = _clean_text(_merged_value(ws, row, seq_col))
            pressure = None
            pressure_col = _column_index(cfg.pressure_column)
            if pressure_col is not None:
                pressure = _parse_pressure(
                    _merged_value(ws, row, pressure_col), sheet_name)
            mixture = ""
            mixture_col = _column_index(cfg.mixture_column)
            if mixture_col is not None:
                mixture = _clean_text(_merged_value(ws, row, mixture_col))
            condition_id = ""
            if cfg.condition_id_column:
                col = _column_index(cfg.condition_id_column)
                if col:
                    condition_id = _clean_text(ws.cell(row, col).value)

            if not seq:
                seq = str(row - start_row + 1)
            if not condition_id:
                condition_id = f"{sheet_name}|R{row}"

            cond_errors: list[str] = []
            cond_warnings: list[str] = []
            targets: dict[str, float] = {}
            raw_out: dict[str, float | None] = {}
            for mapping in cfg.mappings:
                if not mapping.enabled or not mapping.column:
                    continue
                raw = raw_values.get(mapping.device_id)
                raw_out[mapping.device_id] = raw
                if raw is None:
                    invalid = invalid_values.get(mapping.device_id)
                    if invalid is not None:
                        cond_errors.append(
                            f"{mapping.device_id} 的 Excel 值不是有效数字："
                            f"{invalid}。"
                        )
                        continue
                    if mapping.blank == "zero":
                        raw = 0.0
                        cond_warnings.append(
                            f"{mapping.device_id} 空值，按空值策略填 0。"
                        )
                    elif mapping.blank == "hold" and mapping.device_id in previous_values:
                        raw = previous_values[mapping.device_id]
                        cond_warnings.append(f"{mapping.device_id} 空值，沿用上一工况。")
                    else:
                        cond_errors.append(f"{mapping.device_id} 的单元格为空。")
                        continue
                target = _declared_to_device(
                    float(raw) * float(mapping.scale) + float(mapping.offset),
                    mapping, device_map.get(mapping.device_id))
                if not math.isfinite(target):
                    cond_errors.append(f"{mapping.device_id} 目标值不是有限数字。")
                    continue
                device = device_map.get(mapping.device_id)
                if device:
                    limit = min(device.full_scale, device.max_setpoint) if device.full_scale > 0 else device.max_setpoint
                    if target < 0 and not _allow_negative(device):
                        cond_errors.append(f"{mapping.device_id} 目标 {target} < 0。")
                    if limit and abs(target) > limit + 1e-9:
                        cond_errors.append(
                            f"{mapping.device_id} 目标 {target} 超出允许上限 {limit}。"
                        )
                targets[mapping.device_id] = target
                previous_values[mapping.device_id] = target
                max_by_device[mapping.device_id] = max(
                    max_by_device.get(mapping.device_id, 0.0), target
                )

            conditions.append(Condition(
                index=len(conditions),
                condition_id=condition_id,
                sheet=sheet_name,
                pressure_kpa=pressure,
                mixture=mixture,
                sequence=seq,
                source_row=row,
                block_index=1,
                raw=raw_out,
                targets=targets,
                source_values=_row_source_values(ws, row),
                errors=cond_errors,
                warnings=cond_warnings,
            ))

    return WorkbookData(
        path=source,
        layout="flat",
        conditions=conditions,
        sheets=selected,
        headers=headers_by_sheet,
        display_columns=_display_columns(headers_by_sheet),
        warnings=warnings,
        errors=errors,
        max_by_device=max_by_device,
        stats={
            "total": len(conditions),
            "sheets": len(selected),
            "blocks": 0,
            "signature": _signature(selected, headers_by_sheet, cfg),
        },
    )


def _load_auto(wb: Any, selected: list[str], cfg: ExcelConfig,
               source: str, devices: list[DeviceConfig]) -> WorkbookData:
    """Generic fallback for a workbook without legacy block markers.

    It detects one header row per selected sheet and delegates row/target
    extraction to the flat reader. All source cells are still captured by
    source_values; the UI renders the workbook's own headers, and no
    pressure/mixture/sequence schema is required.
    """
    conditions: list[Condition] = []
    headers_by_sheet: dict[str, list[str]] = {}
    warnings: list[str] = []
    errors: list[str] = []
    max_by_device: dict[str, float] = {}
    for sheet_name in selected:
        ws = wb[sheet_name]
        header_row, data_first = _detect_header_row(ws)
        sub = copy.deepcopy(cfg)
        sub.layout = "flat"
        sub.sheets = [sheet_name]
        sub.header_row = header_row
        sub.data_start_row = data_first
        sub.data_end_row = None
        part = _load_flat(wb, [sheet_name], sub, source, devices)
        offset = len(conditions)
        for cond in part.conditions:
            cond.index = offset + cond.index
            conditions.append(cond)
        headers_by_sheet[sheet_name] = part.headers.get(sheet_name, [])
        warnings.extend(part.warnings)
        # Invalid legacy mappings must not block the source-table import;
        # the device settings can remap columns after the workbook is open.
        errors.extend(
            err for err in part.errors
            if "映射列" not in err and "工作表" not in err
        )
        for device_id, value in part.max_by_device.items():
            max_by_device[device_id] = max(max_by_device.get(device_id, 0.0), value)
    return WorkbookData(
        path=source,
        layout="auto",
        conditions=conditions,
        sheets=selected,
        headers=headers_by_sheet,
        display_columns=_display_columns(headers_by_sheet),
        warnings=warnings,
        errors=errors,
        max_by_device=max_by_device,
        stats={
            "total": len(conditions),
            "sheets": len(selected),
            "blocks": 0,
            "signature": _signature(selected, headers_by_sheet, cfg),
        },
    )


def _parse_pressure(value: Any, sheet_name: str = "") -> float | None:
    """Pressure is whatever the configured column holds — no sheet-name magic."""
    return _as_float(value)


def _declared_to_device(value: float, mapping, device) -> float:
    """Return the device target; the mapping scale already did the conversion.

    The column header only *declares* its unit.  Binding a column sets the
    mapping scale to the declared-to-device factor, so converting here as well
    multiplied the target twice (0.2 slpm became 200 sccm and then 200 000).
    This now only refuses a declaration that cannot be converted at all.
    """
    from .units import conversion_factor, normalize_unit

    declared = normalize_unit(getattr(mapping, "unit", "") or "")
    device_unit = normalize_unit(getattr(device, "unit", "") or "")
    if declared and device_unit and declared != device_unit:
        if conversion_factor(declared, device_unit) is None:
            raise ValueError(
                f"{getattr(mapping, 'device_id', '')}: 无法把 {declared} 换算成 "
                f"{device_unit}")
    return value


def _allow_negative(device: DeviceConfig) -> bool:
    return "bidirectional" in (device.notes or "").lower() or "mcd" in (device.notes or "").lower()


def _signature(selected: list[str], headers: dict[str, list[str]],
               cfg: ExcelConfig) -> str:
    payload = [cfg.layout, cfg.header_token, ",".join(selected)]
    for sheet in selected:
        payload.extend(headers.get(sheet, []))
    payload.extend(f"{m.device_id}:{m.column}" for m in cfg.mappings)
    return hashlib.sha256("\n".join(payload).encode("utf-8")).hexdigest()[:16]


def retarget_conditions(conditions, mappings) -> None:
    """Recompute targets from the cached raw values and the current mappings.

    Used when the mapping set changes without re-reading the workbook (for
    example when leaving demo mode): the raw source values stay valid, only
    the enabled/associated devices change.
    """
    active = [m for m in mappings if m.enabled and m.column]
    for cond in conditions:
        raw_values = getattr(cond, "raw", None) or {}
        source_values = getattr(cond, "source_values", None) or {}
        targets: dict[str, float] = {}
        for mapping in active:
            letter = (mapping.column or "").upper()
            raw = None
            if letter:
                number, status = _parse_number(source_values.get(letter))
                if status == "ok":
                    raw = number
                elif status == "blank" and mapping.blank == "zero":
                    raw = 0.0
            if raw is None:
                raw = raw_values.get(mapping.device_id)
            if raw is None:
                continue
            try:
                value = float(raw) * float(mapping.scale) + float(mapping.offset)
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                targets[mapping.device_id] = value
        cond.targets = targets


def suggest_mapping_headers(data: WorkbookData, cfg: ExcelConfig) -> list[str]:
    """Return a short human-readable mapping summary for the UI."""
    lines: list[str] = []
    for m in cfg.mappings:
        lines.append(f"{m.device_id}: {m.column} / {m.header or '(无表头)'} × {m.scale}")
    return lines
