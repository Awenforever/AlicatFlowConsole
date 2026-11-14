"""Independent read-only probe: effective font of the dialog's 仪表回读 tiles.

Builds DeviceConfigDialog the way the app does (Fusion style + Chinese font +
APP_STYLE), shows it on the offscreen platform, and measures:

  1. the stylesheet text declared for QLabel#tileValue / QLabel#tileCaption
     (in the source file and in the live widget's styleSheet())
  2. the font Qt actually applied to the labels after polish
  3. the rendered ink height of the value text vs a synthetic 11.5px reference
  4. tile geometry and how much vertical space the labels leave unused

Writes a UTF-8 report and a screenshot into a temp dir.  Never writes into the
project tree.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT))

TMP = Path(tempfile.mkdtemp(prefix="alicat-font-verify-"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(TMP)

REPORT = TMP / "report.txt"
SHOT = TMP / "dialog.png"
_out: list[str] = []


def say(text: str = "") -> None:
    _out.append(text)


def ink_bbox(widget):
    """Bounding box of painted (non-background) pixels of a widget grab."""
    img = widget.grab().toImage()
    w, h = img.width(), img.height()
    bg = img.pixelColor(0, 0)
    xs, ys, count = [], [], 0
    for y in range(h):
        for x in range(w):
            c = img.pixelColor(x, y)
            diff = (abs(c.red() - bg.red()) + abs(c.green() - bg.green())
                    + abs(c.blue() - bg.blue()))
            if diff > 90 or abs(c.alpha() - bg.alpha()) > 8:
                xs.append(x)
                ys.append(y)
                count += 1
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys), count)


def rule_from_text(text: str, obj: str):
    m = re.search(r"QLabel#" + re.escape(obj) + r"\s*\{(.*?)\}", text, re.S)
    if not m:
        return None
    body = m.group(1)
    size = re.search(r"font-size:\s*([0-9.]+)px", body)
    weight = re.search(r"font-weight:\s*([0-9a-z]+)", body)
    return {
        "match_start": m.start(),
        "font_size_px": float(size.group(1)) if size else None,
        "font_weight": weight.group(1) if weight else None,
        "body": " ".join(body.split()),
    }


def main() -> int:
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication, QLabel, QWidget

    src_path = PROJECT / "alicat_console" / "ui" / "device_dialog.py"
    src = src_path.read_text(encoding="utf-8")

    say("=== (a) stylesheet declared in source ===")
    for obj in ("tileValue", "tileCaption"):
        rule = rule_from_text(src, obj)
        if rule is None:
            say(f"  QLabel#{obj}: RULE NOT FOUND")
            continue
        line_no = src.count("\n", 0, rule["match_start"]) + 1
        say(f"  QLabel#{obj} at {src_path.relative_to(PROJECT)}:{line_no}: "
            f"font-size={rule['font_size_px']}px weight={rule['font_weight']}")
        say(f"      body: {rule['body']}")
    for i, line in enumerate(src.splitlines(), 1):
        if "self.setStyleSheet(self._style())" in line:
            say(f"  self.setStyleSheet(self._style()) at line {i}")
        if "def _style(" in line or "def _style_dialog(" in line:
            say(f"  style factory at line {i}: {line.strip()}")

    say("")
    say("=== environment ===")
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    try:
        from alicat_console.ui.fonts import install_chinese_font
        family = install_chinese_font()
        say(f"  install_chinese_font() -> {family}, app font px={app.font().pixelSize()} pt={app.font().pointSizeF()}")
    except Exception as exc:  # noqa: BLE001
        family = "?"
        say(f"  install_chinese_font failed: {exc!r}")
    try:
        from alicat_console.app import APP_STYLE
        app.setStyleSheet(APP_STYLE)
        say(f"  APP_STYLE applied, len={len(APP_STYLE)}; QLabel font rules: "
            f"{[l.strip() for l in APP_STYLE.splitlines() if 'QLabel' in l]}")
    except Exception as exc:  # noqa: BLE001
        say(f"  APP_STYLE import failed: {exc!r}")
    say(f"  QT_QPA_PLATFORM={os.environ.get('QT_QPA_PLATFORM')} "
        f"ALICAT_FLOW_CONSOLE_HOME={os.environ.get('ALICAT_FLOW_CONSOLE_HOME')}")
    scr = app.primaryScreen()
    say(f"  screen: {scr.name() if scr else None} dpi={scr.logicalDotsPerInch() if scr else None} "
        f"dpr={scr.devicePixelRatio() if scr else None}")

    from alicat_console.config import load_config
    from alicat_console.models import DeviceSnapshot
    from alicat_console.ui.device_dialog import DeviceConfigDialog

    cfg = load_config(None)
    device = cfg.devices[0]
    snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id)
    snap.online = True
    snap.gas = "CH4"
    snap.unit_label = "SCCM"
    snap.setpoint = 157.36
    snap.mass_flow = 158.1
    snap.firmware = "7v06"
    snap.control_variable = "质量流量"
    snap.status = ["良好"]
    snap.error = ""

    dialog = DeviceConfigDialog(cfg, device, None, [], snap)
    dialog.show()
    for _ in range(6):
        app.processEvents()
    say(f"  dialog size={dialog.width()}x{dialog.height()} visible={dialog.isVisible()} "
        f"device={device.id!r}")
    live_qss = dialog.styleSheet()
    for obj in ("tileValue", "tileCaption"):
        rule = rule_from_text(live_qss, obj)
        say(f"  live styleSheet QLabel#{obj}: " +
            (f"{rule['font_size_px']}px weight={rule['font_weight']}" if rule else "NOT FOUND"))

    say("")
    say("=== (b) fonts actually applied ===")
    tiles = dialog.readback_tiles
    say(f"  tiles={len(tiles)} captions={[ascii(k) for k in tiles]}")
    first = tiles["气体"]
    vfont = first.value.font()
    cfont = first.caption.font()
    say(f"  tileValue   font: pixelSize={vfont.pixelSize()} pointSizeF={vfont.pointSizeF():.3f} "
        f"family={vfont.family()!r} weight={vfont.weight()} bold={vfont.bold()} "
        f"resolved={vfont.resolveMask()}")
    say(f"  tileCaption font: pixelSize={cfont.pixelSize()} pointSizeF={cfont.pointSizeF():.3f} "
        f"family={cfont.family()!r} weight={cfont.weight()} bold={cfont.bold()}")

    say("")
    say("  per-tile fonts + geometry")
    hdr = ("    caption       valueText  val_px val_pt  cap_px cap_pt "
           "tileWxH   tileHintH capHintH valHintH capH valH  clipV  advW  valW")
    say(hdr)
    i = 0
    for caption, tile in tiles.items():
        i += 1
        vf, cf = tile.value.font(), tile.caption.font()
        vm = QFontMetrics(vf)
        text = tile.value.text()
        adv = vm.horizontalAdvance(text)
        clip_v = "YES" if tile.value.height() < vm.height() else "no"
        say(f"  {i:2d} {ascii(caption):14s} {ascii(text):12s} "
            f"{vf.pixelSize():5d} {vf.pointSizeF():7.2f} "
            f"{cf.pixelSize():6d} {cf.pointSizeF():6.2f} "
            f"{tile.width():4d}x{tile.height():<4d} "
            f"{tile.sizeHint().height():7d} {tile.caption.sizeHint().height():7d} "
            f"{tile.value.sizeHint().height():7d} {tile.caption.height():5d} "
            f"{tile.value.height():4d}  {clip_v:5s} {adv:5.1f} {tile.value.width():5d}")

    say("")
    say("=== rendered ink (pixels) ===")
    def measure_ink(widget, label):
        box = ink_bbox(widget)
        if box is None:
            say(f"  {label}: no ink found")
            return None
        x0, y0, x1, y1, n = box
        say(f"  {label}: bbox=({x0},{y0})-({x1},{y1}) inkH={y1 - y0 + 1}px "
            f"inkW={x1 - x0 + 1}px pixels={n}")
        return y1 - y0 + 1

    setpoint_tile = tiles["设定"]
    ink_15 = measure_ink(setpoint_tile.value, "runtime tileValue '设定' text "
                                             f"{ascii(setpoint_tile.value.text())} "
                                             f"(font px={setpoint_tile.value.font().pixelSize()})")
    measure_ink(tiles["气体"].value, "runtime tileValue '气体' text "
                                            f"{ascii(tiles['气体'].value.text())}")
    measure_ink(tiles["控制变量"].value,
                "runtime tileValue '控制变量' text "
                f"{ascii(tiles['控制变量'].value.text())}")
    measure_ink(setpoint_tile.caption, "runtime tileCaption '设定' text "
                                      f"(px={setpoint_tile.caption.font().pixelSize()})")

    # Synthetic 11.5px reference: same family/weight/text, old declaration.
    ref = QLabel(setpoint_tile.value.text())
    ref.setObjectName("tileValue")
    ref.setStyleSheet("font-family: 'Cascadia Mono','Consolas',monospace; "
                      "font-size: 11.5px; font-weight: 600; color:#1D2939; "
                      "background:#F8FAFC;")
    ref.ensurePolished()
    ref.adjustSize()
    ref.show()
    for _ in range(4):
        app.processEvents()
    say(f"  reference 11.5px label: applied pixelSize={ref.font().pixelSize()} "
        f"pointSizeF={ref.font().pointSizeF():.2f} size={ref.width()}x{ref.height()}")
    ink_115 = measure_ink(ref, "reference @11.5px '" + ascii(ref.text()) + "'")
    if ink_15 and ink_115:
        say(f"  ink height ratio 15px/11.5px = {ink_15 / ink_115:.2f} "
            f"({ink_15}px vs {ink_115}px)")

    say("")
    say("=== empty space inside tiles ===")
    first_tile = tiles["气体"]
    margins = first_tile.layout().contentsMargins()
    say(f"  tile layout margins L/T/R/B = {margins.left()}/{margins.top()}/"
        f"{margins.right()}/{margins.bottom()} spacing={first_tile.layout().spacing()}")
    say(f"  tile sizeHint height={first_tile.sizeHint().height()} "
        f"minimumSizeHint={first_tile.minimumSizeHint().height()} "
        f"actual={first_tile.height()}")
    say(f"  caption sizeHint={first_tile.caption.sizeHint().height()} "
        f"actual={first_tile.caption.height()} "
        f"value sizeHint={first_tile.value.sizeHint().height()} "
        f"actual={first_tile.value.height()}")
    content = first_tile.caption.sizeHint().height() + first_tile.value.sizeHint().height()
    inner = first_tile.height() - margins.top() - margins.bottom()
    say(f"  labels_hint_sum={content}px, tile_inner_height={inner}px, "
        f"unused={inner - content}px, margins_total={margins.top() + margins.bottom()}px")
    tile_pos = first_tile.mapTo(dialog, first_tile.rect().topLeft())
    cap_pos = first_tile.caption.mapTo(first_tile, first_tile.caption.rect().topLeft())
    val_pos = first_tile.value.mapTo(first_tile, first_tile.value.rect().topLeft())
    say(f"  inside tile: caption.y={cap_pos.y()} caption.h={first_tile.caption.height()} "
        f"value.y={val_pos.y()} value.h={first_tile.value.height()}")
    say(f"  gaps: top={cap_pos.y() - margins.top()}px, "
        f"between_labels={val_pos.y() - (cap_pos.y() + first_tile.caption.height())}px, "
        f"bottom={first_tile.height() - margins.bottom() - (val_pos.y() + first_tile.value.height())}px")
    say(f"  first tile in dialog coords: x={tile_pos.x()} y={tile_pos.y()} "
        f"w={first_tile.width()} h={first_tile.height()}; "
        f"dialog inner height={dialog.height()}")

    say("")
    say("=== screenshot ===")
    pm = dialog.grab()
    ok = pm.save(str(SHOT), "PNG")
    say(f"  saved={ok} path={SHOT} size={pm.width()}x{pm.height()}")

    dialog.deleteLater()
    app.processEvents()
    return 0


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except Exception:  # noqa: BLE001
        say("PROBE CRASHED")
        say(traceback.format_exc())
    REPORT.write_text("\n".join(_out) + "\n", encoding="utf-8")
    print("REPORT: " + str(REPORT))
    print("SHOT: " + str(SHOT))
    print("EXIT:", code)
