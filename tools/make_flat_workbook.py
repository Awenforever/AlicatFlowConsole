"""Create a normalized flat workbook from the blocked source.

The source workbook is never modified. Output is a separate .xlsx with one
row per condition and explicit units / device roles.
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from alicat_console.config import default_config
from alicat_console.excel_loader import load_workbook_data


def main() -> int:
    cfg = default_config()
    source = ROOT / "data" / "实验工况表.xlsx"
    if not source.exists():
        source = Path(r"\\100.105.76.45\personal_folder\Work\Hermes\2026-11-02-Alicat多气体控制\实验工况表.xlsx")
    data = load_workbook_data(cfg.excel, str(source), cfg.devices)
    out = ROOT / "data" / "实验工况表_flat.xlsx"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Conditions"
    headers = [
        "ConditionID", "Sheet", "Pressure_kPa", "Mixture", "Sequence",
        "CH4_sccm", "C2H4_sccm", "N2_sccm", "CoFlow_sccm", "SourceRow",
    ]
    ws.append(headers)
    for c in data.conditions:
        ws.append([
            c.condition_id, c.sheet, c.pressure_kpa, c.mixture, c.sequence,
            round(c.targets.get("ch4_main", 0.0), 6),
            round(c.targets.get("c2h4_500", 0.0), 6),
            round(c.targets.get("n2_250", 0.0), 6),
            round(c.targets.get("ch4_coflow", 0.0), 6),
            c.source_row,
        ])

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    thin = Side(style="thin", color="D9E2F3")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:J{ws.max_row}"
    widths = [22, 12, 12, 26, 10, 12, 12, 12, 14, 10]
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.border = Border(bottom=thin)
            if cell.column >= 6:
                cell.number_format = "0.0000"
                cell.alignment = Alignment(horizontal="right")
    ws.row_dimensions[1].height = 24

    readme = wb.create_sheet("README")
    lines = [
        ("Alicat 实验工况 flat 表", ""),
        ("来源", str(source)),
        ("工况数", len(data.conditions)),
        ("生成方式", "由程序读取原表后生成；原表未修改"),
        ("", ""),
        ("列说明", ""),
        ("CH4_sccm", "CH4 主流量，对应 500 SCCM CH4 MFC，原表 H 列"),
        ("C2H4_sccm", "C2H4 流量，对应 500 SCCM C2H4 MFC，原表 I 列"),
        ("N2_sccm", "N2 稀释剂，原表 J 列 slpm × 1000，对应 250 SCCM N2 MFC"),
        ("CoFlow_sccm", "原表 K 列 co-flow；单位/气体需确认，当前按 sccm 记录"),
        ("", ""),
        ("重要", "N2 250 SCCM 最大工况约 236 SCCM（94% 量程）；CH4 2 SLPM 的 co-flow 最大约 164 SCCM（8% 量程）。"),
        ("重要", "本表不改变气体、单位、Unit ID；首次上机必须逐路核对物理气体与设备。"),
    ]
    for row in lines:
        readme.append(row)
    readme["A1"].font = Font(bold=True, size=14)
    readme.column_dimensions["A"].width = 22
    readme.column_dimensions["B"].width = 95
    for row in readme.iter_rows(min_row=1, max_row=readme.max_row):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    devices = wb.create_sheet("DeviceMap")
    devices.append(["Role", "DeviceID", "Gas", "Model", "Serial", "Range", "Unit", "UnitID", "COM", "Notes"])
    rows = [
        ("CH4 main", "ch4_main", "CH4", "MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA", "565229", "0-500 SCCM", "SCCM", "待确认", "待确认", "铭牌 GAS:Ch4, WP:145, DP:14.5, SW.25"),
        ("C2H4", "c2h4_500", "C2H4", "21-1-02-0-500-500-DB9M-25-KM7100", "470593", "0-500 SCCM", "SCCM", "待确认", "待确认", "黄色手写标签“乙烯”"),
        ("N2 diluent", "n2_250", "N2", "21-1-00-1-250-250-25-KM7100", "61953", "0-250 SCCM", "SCCM", "待确认", "待确认", "气体由 J 列推断，需确认"),
        ("CH4 co-flow", "ch4_coflow", "CH4", "21-1-02-1-2:2-25-KM7100", "66740", "0-2 SLPM", "SCCM", "待确认", "待确认", "2SLPM CH4；K 列角色推断，需确认"),
    ]
    for r in rows:
        devices.append(r)
    for cell in devices[1]:
        cell.fill = header_fill
        cell.font = header_font
    devices.freeze_panes = "A2"
    devices.auto_filter.ref = f"A1:J{devices.max_row}"
    for i, width in enumerate([14, 14, 8, 48, 10, 14, 8, 10, 10, 45], start=1):
        devices.column_dimensions[get_column_letter(i)].width = width

    wb.save(out)
    print("wrote", out, "conditions", len(data.conditions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
