"""Read-only verifier: does the checked device chip really render white?

Renders alicat_console.ui.device_dialog.DeviceConfigDialog offscreen with the
real application stylesheets and samples the pixels inside the chips and on the
page.  Writes nothing except a temp ALICAT_FLOW_CONSOLE_HOME.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = tempfile.mkdtemp(prefix="alicat-verify-home-")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.device_dialog import DeviceConfigDialog
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.theme import GLASS_STYLE

WHITE = (255, 255, 255)
PAGE = (0xF6, 0xF8, 0xFB)


def hx(c):
    return "#%02X%02X%02X" % (c[0], c[1], c[2])


class Frame:
    def __init__(self, app, style_name, style):
        self.app = app
        self.style_name = style_name
        app.setStyleSheet(style)
        cfg = default_config()
        dev = cfg.devices[0]
        mapping = next((m for m in cfg.excel.mappings if m.device_id == dev.id), None)
        self.dlg = DeviceConfigDialog(
            cfg, dev, mapping, [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")],
        )
        self.dlg.show()
        self.pump()

    def pump(self):
        for _ in range(4):
            self.app.processEvents()

    def grab(self):
        self.pump()
        pm = self.dlg.grab()
        img = pm.toImage()
        self.ratio = img.width() / float(self.dlg.width())
        return img

    def px(self, img, x, y):
        ix = int(round(x * self.ratio))
        iy = int(round(y * self.ratio))
        c = img.pixelColor(ix, iy)
        return (c.red(), c.green(), c.blue(), c.alpha())

    def rect(self, w):
        o = w.mapTo(self.dlg, QPoint(0, 0))
        return o.x(), o.y(), w.width(), w.height()

    def chip_points(self, chip):
        x, y, w, h = self.rect(chip)
        pts = {
            "top_center": (x + w // 2, y + 3),
            "upper_band": (x + w // 2, y + 5),
            "mid_left_pad": (x + max(3, min(12, w // 4)), y + h // 2),
            "mid_right_pad": (x + w - 8, y + h // 2),
        }
        return {k: (px_, py_) for k, (px_, py_) in pts.items() if 0 <= px_ < self.dlg.width() and 0 <= py_ < self.dlg.height()}

    def page_point(self):
        x = 8
        for yy in (self.dlg.height() // 2, self.dlg.height() // 2 - 37, self.dlg.height() // 2 + 37):
            if self.dlg.childAt(QPoint(x, yy)) is None:
                return x, yy
        raise RuntimeError("no chrome-free page point")

    def scan_row(self, img, chip, y_off=3, n=9):
        x, y, w, h = self.rect(chip)
        out = []
        for i in range(n):
            sx = x + int((w - 1) * i / float(n - 1))
            out.append((sx, self.px(img, sx, y + y_off)))
        return out


def evaluate(fr, tag):
    dlg = fr.dlg
    img = fr.grab()
    print("\n===== %s (app stylesheet: %s) =====" % (tag, fr.style_name))
    print("dialog size=%dx%d  grab=%dx%d  dpr=%.3f" % (
        dlg.width(), dlg.height(), img.width(), img.height(), fr.ratio))
    print("page point childAt:", dlg.childAt(QPoint(*fr.page_point())))
    page_px = fr.px(img, *fr.page_point())
    page_geom = fr.page_point()
    print("page pixel at %s -> %s %s" % (page_geom, hx(page_px), page_px))

    buttons = dlg.device_buttons
    print("chips=%d objectNames=%s" % (
        len(buttons), sorted({b.objectName() for b in buttons})))
    checked = [i for i, b in enumerate(buttons) if b.isChecked()]
    print("checked indices:", checked)
    assert len(buttons) >= 2, "need >=2 chips to render the tab row"
    assert len(checked) == 1, "expected exactly one checked chip, got %r" % (checked,)
    cidx = checked[0]

    failures = []
    results = []
    for i, chip in enumerate(buttons):
        x, y, w, h = fr.rect(chip)
        pts = fr.chip_points(chip)
        cols = {k: fr.px(img, px_, py_) for k, (px_, py_) in pts.items()}
        results.append((i, chip.isChecked(), (x, y, w, h), cols))
        print("chip[%d] checked=%-5s rect(x,y,w,h)=%s" % (i, chip.isChecked(), (x, y, w, h)))
        for k, v in cols.items():
            print("    %-14s %s %s" % (k, hx(v), v))

    checked_rect = results[cidx][2]
    checked_cols = results[cidx][3]
    for k, v in checked_cols.items():
        if v[:3] != WHITE:
            failures.append("checked chip point %s = %s, not #FFFFFF" % (k, hx(v)))
    if page_px[:3] == WHITE:
        failures.append("page pixel is white too; no visible difference")
    if page_px[:3] != PAGE:
        failures.append("page pixel %s != expected #F6F8FB" % hx(page_px))
    if page_px[:3] != WHITE and checked_cols:
        pass

    for i, is_checked, rect_i, cols in results:
        if is_checked:
            continue
        for k, v in cols.items():
            if v[:3] == WHITE:
                failures.append("unchecked chip[%d] point %s is white" % (i, k))

    print("checked chip row scan at y=top+3:")
    print("   ", [(sx, hx(c)) for sx, c in fr.scan_row(img, buttons[cidx])])
    print("page vs checked delta:", tuple(abs(a - b) for a, b in zip(page_px[:3], checked_cols["top_center"][:3])))

    # Click another chip: the active chip must still be the white one.
    if len(buttons) > 1:
        target = 1 if cidx == 0 else 0
        buttons[target].click()
        fr.pump()
        img2 = fr.grab()
        checked2 = [i for i, b in enumerate(buttons) if b.isChecked()]
        print("after click chip[%d]: checked=%r" % (target, checked2))
        assert checked2 == [target], "click did not move the checked state: %r" % (checked2,)
        page2 = fr.px(img2, *fr.page_point())
        for i, chip in enumerate(buttons):
            cols = {k: fr.px(img2, px_, py_) for k, (px_, py_) in fr.chip_points(chip).items()}
            print("  after chip[%d] checked=%-5s %s" % (
                i, chip.isChecked(), {k: hx(v) for k, v in cols.items()}))
            if chip.isChecked():
                for k, v in cols.items():
                    if v[:3] != WHITE:
                        failures.append("after switch: active chip[%d] %s = %s not white" % (i, k, hx(v)))
            else:
                for k, v in cols.items():
                    if v[:3] == WHITE:
                        failures.append("after switch: inactive chip[%d] %s is white" % (i, k))
        print("  page after switch %s" % hx(page2))

    return failures


def main():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    install_chinese_font()
    app_style = os.environ.get("VERIFY_APP_STYLE", "both")
    styles = []
    if app_style in ("both", "glass"):
        styles.append(("GLASS_STYLE", GLASS_STYLE))
    if app_style in ("both", "startup"):
        styles.append(("APP_STYLE", APP_STYLE))
    failures = []
    for name, style in styles:
        fr = Frame(app, name, style)
        failures += ["%s: %s" % (name, f) for f in evaluate(fr, "DeviceConfigDialog")]
        fr.dlg.close()
        app.processEvents()

    print("\n===== RESULT =====")
    if failures:
        for f in failures:
            print("FAIL:", f)
        print("VERDICT: FAIL")
        return 1
    print("VERDICT: PASS — checked chip interior renders #FFFFFF, page renders #F6F8FB, unchecked chips are not white")
    return 0


if __name__ == "__main__":
    sys.exit(main())
