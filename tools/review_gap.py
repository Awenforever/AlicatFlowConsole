"""Independent read-only review of empty space in DeviceConfigDialog.

Renders the dialog offscreen at 840x572 and 840x760, with no Excel columns and
with a fake 3-column list, measures every settingsCard and its children, and
scans the rendered PNG (cropped to each card interior) for empty bands.
Writes .review-gap/review.json and PNGs.  Touches no project source file.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / ".review-gap"
OUT.mkdir(parents=True, exist_ok=True)
HOME = Path(tempfile.mkdtemp(prefix="alicat-gap-review-"))

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(HOME)
sys.path.insert(0, str(BASE))

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication, QFrame, QLabel, QScrollArea, QSpacerItem, QWidget,
)

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog

APP = QApplication([])
APP.setStyle("Fusion")
install_chinese_font()
APP.setStyleSheet(APP_STYLE)

CFG = load_config(None)
DEV = CFG.devices[0]
MAPPING = next((m for m in CFG.excel.mappings if m.device_id == DEV.id), None)
COLUMNS3 = [("E", "CH4 (mol%)"), ("F", "CH4 MFC (sccm)"), ("G", "C2H4 (mol%)")]
SLUG = {"仪表回读": "readback", "身份": "identity",
        "数据来源": "source", "测量": "measure"}
INK = 250          # grayscale below this counts as content (white card bg = 255;
#                    readback tile fill #F8FAFC is ~249, borders/text are darker)
INSET_X = 12       # skip rounded card border
INSET_Y = 2


def pump(n=12):
    for _ in range(n):
        APP.processEvents()


def build(size, columns):
    dlg = DeviceConfigDialog(CFG, DEV, MAPPING, list(columns), None)
    dlg.resize(*size)
    dlg.show()
    pump()
    dlg.resize(*size)
    pump()
    return dlg


def card_title(card):
    for lab in card.findChildren(QLabel):
        if lab.objectName() == "cardTitle":
            return lab.text()
    return "?"


def grab_gray(dlg):
    return dlg.grab().toImage().convertToFormat(QImage.Format_Grayscale8)


def scan_card(img, dlg, card, slug, tag):
    """Crop the card interior from the rendered image and find ink rows."""
    tl = card.mapTo(dlg, QPoint(0, 0))
    w, h = card.width(), card.height()
    sx = img.width() / max(1, dlg.width())
    sy = img.height() / max(1, dlg.height())
    x0 = max(0, int(round((tl.x() + INSET_X) * sx)))
    x1 = min(img.width(), int(round((tl.x() + w - INSET_X) * sx)))
    y0 = max(0, int(round((tl.y() + INSET_Y) * sy)))
    y1 = min(img.height(), int(round((tl.y() + h - INSET_Y) * sy)))
    crop = img.copy(x0, y0, max(1, x1 - x0), max(1, y1 - y0))
    crop_path = OUT / ("card_%s_%s.png" % (slug, tag))
    crop.save(str(crop_path))

    cw, ch = crop.width(), crop.height()
    rows = []
    try:
        bpl = crop.bytesPerLine()
        raw = bytes(crop.constBits())
        for i in range(ch):
            rows.append(min(raw[i * bpl:i * bpl + cw]))
    except Exception:
        for i in range(ch):
            m = 255
            for j in range(cw):
                v = crop.pixel(j, i) & 0xFF
                if v < m:
                    m = v
            rows.append(m)
    ink = [i for i, m in enumerate(rows) if m < INK]
    first_ink = ink[0] if ink else None
    last_ink = ink[-1] if ink else None
    # crop row i corresponds to card-local y = (y0 + i) - tl.y()
    first_y = (y0 + first_ink - tl.y()) if ink else None
    last_y = (y0 + last_ink - tl.y()) if ink else None
    return {
        "crop": [x0, y0, cw, ch],
        "crop_file": crop_path.name,
        "first_ink_y": first_y,
        "last_ink_y": last_y,
        "bottom_blank_px": (h - 1 - last_y) if last_y is not None else None,
        "ink_rows": len(ink),
        "ink_min_gray": min(rows) if rows else None,
    }


def measure(dlg, tag):
    img = grab_gray(dlg)
    full_path = OUT / ("dialog_%s.png" % tag)
    dlg.grab().save(str(full_path))
    scroll = dlg.findChild(QScrollArea, "settingsScroll")
    body = dlg.findChild(QWidget, "settingsBody")
    vbar = scroll.verticalScrollBar()
    cards = [f for f in dlg.findChildren(QFrame) if f.objectName() == "settingsCard"]
    records = []
    for card in cards:
        title = card_title(card)
        slug = SLUG.get(title, "x")
        lay = card.layout()
        margins = lay.contentsMargins() if lay is not None else None
        kids = [c for c in card.findChildren(
            QWidget, options=Qt.FindDirectChildrenOnly) if c.isVisible()]
        content_top = content_bottom = None
        last_kid = None
        for kid in kids:
            p = kid.mapTo(card, QPoint(0, 0))
            top, bottom = p.y(), p.y() + kid.height()
            if content_top is None or top < content_top:
                content_top = top
            if content_bottom is None or bottom > content_bottom:
                content_bottom = bottom
                last_kid = kid
        last_item = lay.itemAt(lay.count() - 1) if lay is not None and lay.count() else None
        stretch_h = (last_item.geometry().height()
                     if isinstance(last_item, QSpacerItem) else None)
        scan = scan_card(img, dlg, card, slug, tag)
        body_pos = card.mapTo(body, QPoint(0, 0)) if body is not None else None
        hint = card.sizeHint().height()
        rec = {
            "title": title,
            "slug": slug,
            "body_rect": ([body_pos.x(), body_pos.y(), card.width(), card.height()]
                          if body_pos is not None else None),
            "w": card.width(),
            "h": card.height(),
            "hint_h": hint,
            "min_hint_h": card.minimumSizeHint().height(),
            "min_h": card.minimumHeight(),
            "max_h": card.maximumHeight(),
            "fixed_h": card.minimumHeight() == card.maximumHeight(),
            "extra_h_vs_hint": card.height() - hint,
            "layout_margins": ([margins.left(), margins.top(), margins.right(),
                                margins.bottom()] if margins is not None else None),
            "layout_spacing": lay.spacing() if lay is not None else None,
            "direct_children": len(kids),
            "content_top": content_top,
            "content_bottom": content_bottom,
            "last_child": (type(last_kid).__name__ if last_kid is not None else None),
            "last_child_text": (last_kid.text() if isinstance(last_kid, QLabel) else
                                (last_kid.currentText() if hasattr(last_kid, "currentText") else None)),
            "stretch_h": stretch_h,
            "empty_band_geom": (card.height() - margins.bottom() - content_bottom
                                if margins is not None and content_bottom is not None else None),
            "raster": scan,
        }
        if scan["bottom_blank_px"] is not None and margins is not None:
            rec["empty_band_raster"] = scan["bottom_blank_px"] - margins.bottom() - 1
        records.append(rec)

    by = {r["title"]: r for r in records}
    ident = by.get("身份")
    source = by.get("数据来源")
    measure_card = by.get("测量")
    readback = by.get("仪表回读")

    gap_ident_source = None
    if ident and source:
        gap_ident_source = (source["body_rect"][1]
                            - (ident["body_rect"][1] + ident["body_rect"][3]))
    gap_readback_cols = None
    if readback and ident:
        gap_readback_cols = ident["body_rect"][1] - (
            readback["body_rect"][1] + readback["body_rect"][3])
    bottom_delta = None
    if source and measure_card:
        bottom_delta = ((measure_card["body_rect"][1] + measure_card["body_rect"][3])
                        - (source["body_rect"][1] + source["body_rect"][3]))
    max_bottom = max((r["body_rect"][1] + r["body_rect"][3]) for r in records)
    summary = {
        "tag": tag,
        "requested_size": list(dlg_requested),
        "actual_size": [dlg.width(), dlg.height()],
        "dpr": dlg.devicePixelRatioF(),
        "image_size": [img.width(), img.height()],
        "size_hint": [dlg.sizeHint().width(), dlg.sizeHint().height()],
        "min_size_hint": [dlg.minimumSizeHint().width(),
                          dlg.minimumSizeHint().height()],
        "scroll": {
            "vbar_visible": vbar.isVisible(),
            "vbar_range": [vbar.minimum(), vbar.maximum()],
            "viewport_h": scroll.viewport().height(),
            "body_h": body.height(),
            "body_hint_h": body.sizeHint().height(),
        },
        "content_bottom_slack": body.height() - max_bottom,
        "gap_identity_to_source": gap_ident_source,
        "gap_readback_to_columns": gap_readback_cols,
        "bottom_delta_measure_minus_source": bottom_delta,
        "cards": records,
        "png": full_path.name,
    }
    return summary


results = []
for w, h in ((840, 572), (840, 760)):
    for label, cols in (("nocols", []), ("cols3", COLUMNS3)):
        tag = "%dx%d_%s" % (w, h, label)
        dlg_requested = (w, h)
        dlg = build((w, h), cols)
        results.append(measure(dlg, tag))
        dlg.close()
        pump(4)

# Resize-in-place check: 572 -> 760 on one live dialog.
dlg_requested = (840, 572)
dlg = build((840, 572), COLUMNS3)
before = measure(dlg, "inplace_840x572_cols3")
dlg.resize(840, 760)
pump(16)
dlg_requested = (840, 760)
after = measure(dlg, "inplace_840x760_cols3")
results.append({"tag": "inplace_resize", "before": before, "after": after})
dlg.close()

(OUT / "review.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


def load_gray(name):
    return QImage(str(OUT / name)).convertToFormat(QImage.Format_Grayscale8)


def crop_pixels(img, rect):
    x, y, w, h = rect
    sub = img.copy(x, y, w, h)
    bpl = sub.bytesPerLine()
    return width_h(sub), bytes(sub.constBits()), bpl


def width_h(sub):
    return sub.width(), sub.height()


by_tag = {r["tag"]: r for r in results if "cards" in r}
comparisons = []
for a, b in (("840x572_nocols", "840x760_nocols"),
             ("840x572_cols3", "840x760_cols3")):
    ra, rb = by_tag[a], by_tag[b]
    ia, ib = load_gray(ra["png"]), load_gray(rb["png"])
    for ca, cb in zip(ra["cards"], rb["cards"]):
        (wa, ha), da, ba = crop_pixels(ia, ca["raster"]["crop"])
        (wb, hb), db, bb = crop_pixels(ib, cb["raster"]["crop"])
        different = 0
        max_diff = 0
        for row in range(min(ha, hb)):
            row_a = da[row * ba:row * ba + wa]
            row_b = db[row * bb:row * bb + wb]
            if row_a == row_b:
                continue
            for px in range(min(wa, wb)):
                d = abs(row_a[px] - row_b[px])
                if d:
                    different += 1
                    max_diff = max(max_diff, d)
        comparisons.append({
            "pair": [a, b],
            "card": ca["slug"],
            "crop_a": ca["raster"]["crop"],
            "crop_b": cb["raster"]["crop"],
            "same_crop_rect": ca["raster"]["crop"] == cb["raster"]["crop"],
            "different_pixels": different,
            "max_gray_diff": max_diff,
            "geometry_equal": ([ca["body_rect"], ca["h"], ca["hint_h"]]
                               == [cb["body_rect"], cb["h"], cb["hint_h"]]),
        })
(OUT / "compare.json").write_text(
    json.dumps(comparisons, ensure_ascii=False, indent=1), encoding="utf-8")

# ASCII summary for the console.
print("wrote", OUT / "review.json")
for item in results:
    if "before" in item:
        print("\n== inplace resize 840x572 -> 840x760 (cols3) ==")
        for phase in ("before", "after"):
            s = item[phase]
            print(" %s actual=%s body_h=%d vbar=%s" % (
                phase, s["actual_size"], s["scroll"]["body_h"],
                s["scroll"]["vbar_visible"]))
            for c in s["cards"]:
                print("  %-8s y=%-4d h=%-4d hint=%-4d extra=%-4d stretch=%s raster_blank=%s" % (
                    c["slug"], c["body_rect"][1], c["h"], c["hint_h"],
                    c["extra_h_vs_hint"], c["stretch_h"],
                    c["raster"]["bottom_blank_px"]))
        continue
    print("\n== %s actual=%s body_h=%d vbar=%s ==" % (
        item["tag"], item["actual_size"], item["scroll"]["body_h"],
        item["scroll"]["vbar_visible"]))
    for c in item["cards"]:
        print("  %-8s y=%-4d h=%-4d hint=%-4d extra=%-4d stretch=%s raster_blank=%s" % (
            c["slug"], c["body_rect"][1], c["h"], c["hint_h"],
            c["extra_h_vs_hint"], c["stretch_h"],
            c["raster"]["bottom_blank_px"]))
    print("  gap ident->source=%s bottom delta(measure-source)=%s" % (
        item["gap_identity_to_source"], item["bottom_delta_measure_minus_source"]))
