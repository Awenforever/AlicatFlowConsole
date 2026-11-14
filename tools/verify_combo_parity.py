r"""Independent adversarial probe: combo parity in DeviceConfigDialog.

Read-only w.r.t. project source; writes only screen grabs into a scratch folder
inside the workspace (deleted by the verifier afterwards).

Run from the project root:
    .venv\Scripts\python.exe tools\verify_combo_parity.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ))
OUT = PROJ / "verify-combo-parity-out"
OUT.mkdir(exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(OUT / "home")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"

from PySide6.QtCore import QPoint, Qt, QThread
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QLabel, QVBoxLayout,
)

WHITE = (255, 255, 255)


def pump(app, rounds: int = 10, ms: int = 0) -> None:
    for _ in range(rounds):
        app.processEvents()
        if ms:
            QThread.msleep(ms)


def px(img: QImage, x: int, y: int):
    if x < 0 or y < 0 or x >= img.width() or y >= img.height():
        return None
    c = img.pixelColor(x, y)
    return (c.red(), c.green(), c.blue(), c.alpha())


def hexs(rgb) -> str:
    if rgb is None:
        return "None"
    r, g, b, a = rgb
    return f"#{r:02X}{g:02X}{b:02X}" + ("" if a == 255 else f"/a{a}")


def near(rgb, target, tol=12) -> bool:
    return rgb is not None and all(abs(rgb[i] - target[i]) <= tol for i in range(3))


def runs(vals, tol=10):
    out, prev, start = [], None, 0
    for i, c in enumerate(vals):
        key = None if c is None else c[:3]
        if prev is None:
            prev, start = key, i
            continue
        if key is None or prev is None or max(abs(key[j] - prev[j]) for j in range(3)) > tol:
            out.append([start, i - 1, hexs(vals[start])])
            prev, start = key, i
    if vals:
        out.append([start, len(vals) - 1, hexs(vals[start])])
    return out


def row_runs(img, y, x0, x1, tol=10):
    return runs([px(img, x, y) for x in range(x0, x1)], tol)


def col_runs(img, x, y0, y1, tol=10):
    return runs([px(img, x, y) for y in range(y0, y1)], tol)


def strip(img, x0, y0, x1, y1):
    return [px(img, x, y) for y in range(y0, y1) for x in range(x0, x1)]


def color_hist(vals, top=5):
    seen = {}
    for v in vals:
        k = hexs(v)
        seen[k] = seen.get(k, 0) + 1
    return sorted(seen.items(), key=lambda kv: -kv[1])[:top]


def bbox_nonwhite(img, x0, y0, x1, y1, tol=18):
    xs, ys = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = px(img, x, y)
            if c is None:
                continue
            if max(abs(c[i] - WHITE[i]) for i in range(3)) > tol:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return [min(xs), min(ys), max(xs), max(ys)]


def highlight(img, w, h):
    """Robust selection-pill detector: a horizontal run >= 6px of light blue."""
    targets = {"EFF4FF": (239, 244, 255), "EAF2FF": (234, 242, 255),
               "DCEBFF": (220, 235, 255)}
    best = None
    for name, col in targets.items():
        for y in range(0, min(h, 80)):
            run_start = None
            for x in range(0, w + 1):
                hit = x < w and near(px(img, x, y), col, 3)
                if hit and run_start is None:
                    run_start = x
                elif not hit and run_start is not None:
                    if x - run_start >= 6:
                        cand = [run_start, y, x - 1, y, name, hexs(px(img, run_start, y))]
                        if best is None or (cand[3] - cand[1]) > (best[3] - best[1]):
                            best = cand
                        break
                    run_start = None
            if best is not None:
                break
    return best


def main() -> int:
    from alicat_console.models import (
        AppConfig, DeviceConfig, MappingConfig, PortConfig,
    )
    from alicat_console.ui.device_dialog import (
        DeviceConfigDialog, FlatCombo, _style_dialog,
    )
    from alicat_console.ui.theme import GLASS_STYLE, install_popup_rounding

    app = QApplication(sys.argv[:1])
    app.setApplicationName("AlicatFlowConsoleVerify")
    app.setStyle("Fusion")
    # MainWindow._build_ui() does exactly this at runtime (main_window.py:3472),
    # replacing app.py's APP_STYLE.  Reproduce the real cascade.
    app.setStyleSheet(GLASS_STYLE)
    install_popup_rounding(app)

    port = PortConfig(id="bus1", port="COM3")
    dev = DeviceConfig(
        id="ch4_main", label="CH4 主流量", gas="CH4", port_id="bus1",
        unit_id="A", unit="SCCM", role="fuel", full_scale=100.0,
        max_setpoint=80.0, pipe_diameter_mm=3.0,
    )
    cfg = AppConfig(ports=[port], devices=[dev])
    mapping = MappingConfig(
        device_id="ch4_main", column="D", header="CH4 流量",
        scale=1.0, offset=0.0, blank="error", associated=True,
    )
    dlg = DeviceConfigDialog(
        cfg, dev, mapping,
        available_columns=[("B", "压力"), ("C", "配比"), ("D", "CH4 流量")],
    )
    dlg.resize(900, 830)
    report = {
        "out_dir": str(OUT),
        "app_style_class": app.style().metaObject().className(),
        "app_stylesheet_is_glass": app.styleSheet() == GLASS_STYLE,
        "dialog_stylesheet_len_before_show": len(dlg.styleSheet()),
        "combos": [], "popups": [],
    }
    dlg.show()
    pump(app, 25, 5)
    report["dialog_stylesheet_len_after_show"] = len(dlg.styleSheet())
    dlg_pix = dlg.grab()
    dlg_pix.save(str(OUT / "dialog.png"))
    dialog_img = dlg_pix.toImage()

    attrs = [
        ("Unit ID", "unit_id_edit"), ("串口组", "port_combo"),
        ("实验角色", "role_combo"), ("来源列", "source_combo"),
        ("空值策略", "blank_combo"), ("期望气体", "gas_combo"),
        ("单位", "unit_combo"),
    ]
    combos = dlg.findChildren(QComboBox)
    report["combo_count"] = len(combos)
    report["combo_classes"] = sorted({type(c).__name__ for c in combos})
    qss = dlg.styleSheet()
    report["dialog_qss_rules"] = {
        "drop_down": [ln.strip() for ln in qss.splitlines() if "::drop-down" in ln],
        "down_arrow": [ln.strip() for ln in qss.splitlines() if "::down-arrow" in ln],
        "combo": [ln.strip() for ln in qss.splitlines() if ln.strip().startswith("QComboBox {")],
        "item_view": [ln.strip() for ln in qss.splitlines() if "QAbstractItemView {" in ln],
    }
    report["app_qss_drop_down"] = [
        ln.strip() for ln in GLASS_STYLE.splitlines() if "::drop-down" in ln]

    combo_map = {}
    for label, attr in attrs:
        c = getattr(dlg, attr)
        combo_map[label] = c
        line = c.lineEdit()
        view = c.view()
        o = c.mapTo(dlg, QPoint(0, 0))
        rect = [o.x(), o.y(), c.width(), c.height()]
        crop = dialog_img.copy(*rect)
        crop.save(str(OUT / f"closed_{attr}.png"))
        w, h = rect[2], rect[3]
        mid = h // 2
        rec = {
            "label": label, "attr": attr, "class": type(c).__name__,
            "is_flat_combo": isinstance(c, FlatCombo),
            "editable": c.isEditable(),
            "own_stylesheet_len": len(c.styleSheet()),
            "view_stylesheet_len": len(view.styleSheet()),
            "view_delegate": type(view.itemDelegate()).__name__,
            "line_edit": None if line is None else {
                "read_only": line.isReadOnly(),
                "focus_policy": int(line.focusPolicy()),
                "geom": [line.x(), line.y(), line.width(), line.height()],
                "stylesheet_len": len(line.styleSheet()),
            },
            "rect_in_dialog": rect,
            "item_count": c.count(),
            "row0_runs": row_runs(dialog_img, rect[1], rect[0], rect[0] + w),
            "row1_runs": row_runs(dialog_img, rect[1] + 1, rect[0], rect[0] + w),
            "mid_runs": row_runs(dialog_img, rect[1] + mid, rect[0], rect[0] + w),
            "col0_runs": col_runs(dialog_img, rect[0], rect[1], rect[1] + h),
            "col_mid_top": col_runs(dialog_img, rect[0] + w // 2, rect[1], rect[1] + 12),
            "corner_px": [hexs(px(dialog_img, rect[0], rect[1])),
                          hexs(px(dialog_img, rect[0] + w - 1, rect[1])),
                          hexs(px(dialog_img, rect[0], rect[1] + h - 1)),
                          hexs(px(dialog_img, rect[0] + w - 1, rect[1] + h - 1))],
            "chevron_bbox": bbox_nonwhite(
                dialog_img, rect[0] + w - 28, rect[1] + 3,
                rect[0] + w - 2, rect[1] + h - 3, tol=18),
            "internal_fullheight_dividers": [],
        }
        # columns that are non-white over most of the field would be a stock
        # drop-down divider or an inner frame line
        for x in range(rect[0] + 2, rect[0] + w - 2):
            hits = sum(
                1 for y in range(rect[1] + 2, rect[1] + h - 2)
                if px(dialog_img, x, y) is not None
                and max(abs(px(dialog_img, x, y)[i] - WHITE[i]) for i in range(3)) > 18
            )
            if hits >= (h - 4) * 0.5:
                rec["internal_fullheight_dividers"].append(x - rect[0])
        report["combos"].append(rec)

    # ---- popups -------------------------------------------------------
    def analyze_popup(img: QImage):
        w, h = img.width(), img.height()
        return {
            "size": [w, h],
            "row0_runs": row_runs(img, 0, 0, w),
            "row1_runs": row_runs(img, 1, 0, w),
            "row2_runs": row_runs(img, 2, 0, w),
            "row3_runs": row_runs(img, 3, 0, w),
            "row_mid_runs": row_runs(img, h // 2, 0, w),
            "col0_runs": col_runs(img, 0, 0, h),
            "col1_runs": col_runs(img, 1, 0, h),
            "col2_runs": col_runs(img, 2, 0, h),
            "tl12_hist": color_hist(strip(img, 0, 0, 12, 12)),
            "tr12_hist": color_hist(strip(img, w - 12, 0, w, 12)),
            "bl12_hist": color_hist(strip(img, 0, h - 12, 12, h)),
            "br12_hist": color_hist(strip(img, w - 12, h - 12, w, h)),
            "corner_tl": hexs(px(img, 0, 0)),
            "corner_tr": hexs(px(img, w - 1, 0)),
            "corner_bl": hexs(px(img, 0, h - 1)),
            "corner_br": hexs(px(img, w - 1, h - 1)),
            "edge_center_top": hexs(px(img, w // 2, 0)),
            "edge_center_top1": hexs(px(img, w // 2, 1)),
            "edge_center_left": hexs(px(img, 0, h // 2)),
            "bg_below_pill": hexs(px(img, w // 2, min(h - 5, 60))),
            "bg_bottom": hexs(px(img, w // 2, h - 6)),
            "selection_pill": highlight(img, w, h),
        }

    for label, attr in attrs:
        c = combo_map[label]
        c.showPopup()
        pump(app, 25, 10)
        view = c.view()
        win = view.window()
        img = win.grab().toImage()
        img.save(str(OUT / f"popup_{attr}.png"))
        rec = {
            "label": label, "attr": attr,
            "popup_class": win.metaObject().className(),
            "popup_python_class": type(win).__name__,
            "view_class": type(view).__name__,
            "popup_style_len": len(win.styleSheet()),
            "popup_style_first": win.styleSheet().splitlines()[0] if win.styleSheet() else "",
            "view_style_len": len(view.styleSheet()),
            "popup_translucent": bool(win.testAttribute(Qt.WA_TranslucentBackground)),
            "popup_is_menu": type(win).__name__ == "QMenu",
            "popup_is_combo": win is c,
            "win_title": win.windowTitle(),
            "analysis": analyze_popup(img),
            "png": str(OUT / f"popup_{attr}.png"),
        }
        report["popups"].append(rec)
        c.hidePopup()
        pump(app, 8, 5)

    # frame-only diff: role vs gas (both select row 0, same theme)
    role = next(p for p in report["popups"] if p["attr"] == "role_combo")
    gas = next(p for p in report["popups"] if p["attr"] == "gas_combo")
    rimg = QImage(role["png"])
    gimg = QImage(gas["png"])
    diff_px = 0
    max_delta = 0
    for y in list(range(0, 8)) + list(range(gimg.height() - 8, gimg.height())):
        for x in list(range(0, min(60, gimg.width()))) + list(range(gimg.width() - 60, gimg.width())):
            a = px(rimg, x, y)
            b = px(gimg, x, y)
            if a is None or b is None:
                continue
            d = max(abs(a[i] - b[i]) for i in range(3))
            if d > 0:
                diff_px += 1
                max_delta = max(max_delta, d)
    report["frame_diff_role_vs_gas"] = {
        "region": "top 8 rows + bottom 8 rows x left 60 + right 60 px",
        "differing_pixels": diff_px, "max_channel_delta": max_delta,
        "role_size": [rimg.width(), rimg.height()],
        "gas_size": [gimg.width(), gimg.height()],
    }

    # signature table across all popups (width-independent landmarks)
    def sig(p):
        a = p["analysis"]
        w, h = a["size"]
        pill = a["selection_pill"]
        return {
            "popup_class": p["popup_class"],
            "popup_style_len": p["popup_style_len"],
            "corner_tl": a["corner_tl"], "corner_tr": a["corner_tr"],
            "corner_bl": a["corner_bl"], "corner_br": a["corner_br"],
            "top_edge": a["edge_center_top"], "top_edge1": a["edge_center_top1"],
            "left_edge": a["edge_center_left"],
            "bg_below_pill": a["bg_below_pill"], "bg_bottom": a["bg_bottom"],
            "pill_left_inset": None if pill is None else pill[0],
            "pill_right_inset": None if pill is None else (w - 1 - pill[2]),
            "pill_height": None if pill is None else pill[3] - pill[1] + 1,
            "pill_color": None if pill is None else pill[4],
            "tl_hist": a["tl12_hist"], "tr_hist": a["tr12_hist"],
        }

    report["popup_signatures"] = {p["attr"]: sig(p) for p in report["popups"]}
    base = report["popup_signatures"]["role_combo"]
    diffs = {}
    for attr, s in report["popup_signatures"].items():
        diffs[attr] = {k: [base[k], s[k]] for k in base if base[k] != s[k]}
    report["signature_diffs_vs_role"] = diffs

    # ---- exact edge profiles / pairwise pixel diffs -------------------
    def edge_profile(img, rows=12, cols=12, tol=3):
        w, h = img.width(), img.height()
        row_span = []
        for y in range(min(rows, h)):
            xs = [x for x in range(w)
                  if max(abs(px(img, x, y)[i] - WHITE[i]) for i in range(3)) > tol]
            row_span.append([y, None if not xs else min(xs), None if not xs else max(xs)])
        col_span = []
        for x in range(min(cols, w)):
            ys = [y for y in range(h)
                  if max(abs(px(img, x, y)[i] - WHITE[i]) for i in range(3)) > tol]
            col_span.append([x, None if not ys else min(ys), None if not ys else max(ys)])
        return {"row_nonwhite_spans": row_span, "col_nonwhite_spans": col_span}

    def sample_grid(img, pts):
        return {f"{x},{y}": hexs(px(img, x, y)) for x, y in pts}

    for p in report["popups"]:
        img = QImage(p["png"])
        w, h = img.width(), img.height()
        p["edge_profile"] = edge_profile(img)
        p["samples"] = sample_grid(img, [
            (0, 0), (5, 0), (8, 0), (9, 0), (10, 0), (11, 0), (w // 2, 0),
            (0, 5), (0, 8), (0, 9), (0, 10), (0, 11), (0, 20), (0, h // 2),
            (1, h // 2), (w - 1, h // 2), (w - 2, h // 2),
            (w // 2, 20), (w // 2, min(h - 6, 60)), (w // 2, h - 6),
        ])
        # selection pill: scan column w//3 for the light-blue run
        col = []
        for y in range(min(h, 80)):
            c = px(img, max(20, w // 3), y)
            if near(c, (239, 244, 255), 4):
                col.append(y)
        p["pill_row_span_at_third"] = [min(col), max(col)] if col else None
        p["pill_fill_color"] = hexs(px(img, max(20, w // 3), (min(col) + max(col)) // 2)) if col else None

    def pixel_diff(ia, ib, xr, yr):
        diff = maxd = 0
        worst = None
        for y in yr:
            if y < 0 or y >= ia.height() or y >= ib.height():
                continue
            for x in xr:
                if x < 0 or x >= ia.width() or x >= ib.width():
                    continue
                a, b = px(ia, x, y), px(ib, x, y)
                if a is None or b is None:
                    continue
                d = max(abs(a[i] - b[i]) for i in range(3))
                if d:
                    diff += 1
                    if d > maxd:
                        maxd, worst = d, [x, y, hexs(a), hexs(b)]
        return {"pixels": diff, "max_delta": maxd, "worst": worst}

    images = {p["attr"]: QImage(p["png"]) for p in report["popups"]}
    role = images["role_combo"]
    port = images["port_combo"]
    gas = images["gas_combo"]
    unit = images["unit_combo"]
    uid = images["unit_id_edit"]
    report["popup_pixel_diffs"] = {
        "role_vs_port_top8": pixel_diff(role, port, range(0, 381), range(0, 8)),
        "role_vs_port_left8": pixel_diff(role, port, range(0, 8), range(0, 40)),
        "role_vs_port_bottom8": pixel_diff(role, port, range(0, 381), range(134, 142)),
        "role_vs_gas_top8_no_scrollbar": pixel_diff(role, gas, range(0, 243), range(0, 8)),
        "role_vs_gas_left8": pixel_diff(role, gas, range(0, 8), range(0, 40)),
        "role_vs_gas_bottom8_no_scrollbar": pixel_diff(role, gas, range(0, 243), range(126, 134)),
        "role_vs_gas_tl12": pixel_diff(role, gas, range(0, 12), range(0, 12)),
        "role_vs_unit_tl12": pixel_diff(role, unit, range(0, 12), range(0, 12)),
        "role_vs_uid_tl12": pixel_diff(role, uid, range(0, 12), range(0, 12)),
        "role_vs_port_tl12": pixel_diff(role, port, range(0, 12), range(0, 12)),
    }

    closed_images = {c["attr"]: QImage(str(OUT / f"closed_{c['attr']}.png"))
                     for c in report["combos"]}
    cp, cr, cg, cu = (closed_images["port_combo"], closed_images["role_combo"],
                      closed_images["gas_combo"], closed_images["unit_combo"])
    cbl = closed_images["blank_combo"]
    cs = closed_images["source_combo"]
    cui = closed_images["unit_id_edit"]
    report["closed_edge_profiles"] = {
        attr: edge_profile(closed_images[attr], rows=8, cols=8)
        for attr in closed_images
    }
    report["closed_pixel_diffs"] = {
        "port_vs_role_top4": pixel_diff(cp, cr, range(0, 381), range(0, 4)),
        "port_vs_role_left6": pixel_diff(cp, cr, range(0, 6), range(0, 32)),
        "port_vs_role_right40": pixel_diff(cp, cr, range(341, 381), range(0, 32)),
        "gas_vs_unit_top4": pixel_diff(cg, cu, range(0, 257), range(0, 4)),
        "gas_vs_unit_left6": pixel_diff(cg, cu, range(0, 6), range(0, 32)),
        "gas_vs_unit_right40": pixel_diff(cg, cu, range(217, 257), range(0, 32)),
        "source_vs_blank_tl_corner": pixel_diff(cs, cbl, range(0, 6), range(0, 6)),
        "unitid_vs_port_tl_corner": pixel_diff(cui, cp, range(0, 6), range(0, 6)),
        "role_vs_blank_top4": pixel_diff(cr, cbl, range(0, 381), range(0, 4)),
        "role_vs_gas_top4": pixel_diff(cr, cg, range(0, 257), range(0, 4)),
    }

    # frame-only comparison around the closed field's chevron
    report["chevron_relative_boxes"] = {
        c["attr"]: [
            c["chevron_bbox"][0] - c["rect_in_dialog"][0],
            c["chevron_bbox"][1] - c["rect_in_dialog"][1],
            c["chevron_bbox"][2] - c["rect_in_dialog"][0],
            c["chevron_bbox"][3] - c["rect_in_dialog"][1],
            c["rect_in_dialog"][2], c["rect_in_dialog"][3],
        ] for c in report["combos"]
    }

    # ---- one stock control under the same dialog sheet -----------------
    ctl = QDialog()
    ctl.setStyleSheet(_style_dialog())
    lay = QVBoxLayout(ctl)
    lay.setContentsMargins(20, 20, 20, 20)
    lay.addWidget(QLabel("stock non-editable"))
    stock = QComboBox()
    stock.setEditable(False)
    stock.addItems(["alpha", "beta", "gamma"])
    lay.addWidget(stock)
    lay.addWidget(QLabel("stock editable"))
    stock_ed = QComboBox()
    stock_ed.setEditable(True)
    stock_ed.addItems(["alpha", "beta", "gamma"])
    lay.addWidget(stock_ed)
    ctl.resize(340, 200)
    ctl.show()
    pump(app, 20, 5)
    ctl_pix = ctl.grab()
    ctl_pix.save(str(OUT / "control.png"))
    ctl_img = ctl_pix.toImage()
    control = {}
    for name, wgt in (("stock_non_editable", stock), ("stock_editable", stock_ed)):
        o = wgt.mapTo(ctl, QPoint(0, 0))
        mid = wgt.height() // 2
        control[name] = {
            "editable": wgt.isEditable(),
            "rect": [o.x(), o.y(), wgt.width(), wgt.height()],
            "mid_runs": row_runs(ctl_img, o.y() + mid, o.x(), o.x() + wgt.width()),
            "row0_runs": row_runs(ctl_img, o.y(), o.x(), o.x() + wgt.width()),
        }
    report["control"] = control

    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
