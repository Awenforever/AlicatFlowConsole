"""Subset the bundled fonts to the character ranges the console can display.

Port of the reference tools/subset_fonts.py (same faces, same options, same pinned
timestamp, so the result is reproducible byte for byte), with one addition: the
Enclosed Alphanumerics block U+2460-24FF (①②③④ are used in the help answers).
Qt falls back to a system CJK font for glyphs missing from the subset; egui has no
system fallback, so a glyph the subset lacks renders as missing (a panic in debug
builds), which is why the range is part of the subset here.

Run:  python tools/subset_fonts.py [--check]      (needs fontTools; reference venv has it)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # worktree root (assets/ lives beside rust/)
FONT_DIR = ROOT / "assets" / "fonts"
OUT_DIR = ROOT / "assets" / "fonts-subset"

UNICODES = ",".join([
    "U+0020-007E",
    "U+00A0-00FF",
    "U+2000-206F",
    "U+20A0-20BF",
    "U+2100-214F",
    "U+2190-21FF",
    "U+2200-22FF",
    "U+2460-24FF",
    "U+2500-257F",
    "U+25A0-25FF",
    "U+2600-26FF",
    "U+3000-303F",
    "U+FE10-FE1F",
    "U+FF00-FFEF",
    "U+4E00-9FFF",
])

LATIN_FACES = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
CJK_FACES = (
    "InvictusSansSC-Regular.ttf",
    "InvictusSansSC-Medium.ttf",
    "InvictusSansSC-Semibold.ttf",
)

# 2026-01-01T00:00:00Z as an Apple epoch (seconds since 1904-01-01).
REPRODUCIBLE_MODIFIED = 3849984000


def subset_font(path: Path, out_dir: Path) -> tuple[Path, int, int]:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    before = path.stat().st_size
    target = out_dir / path.name
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.notdef_outline = True
    options.recalc_bounds = True
    options.drop_tables = ["DSIG"]
    font = TTFont(str(path), recalcTimestamp=False)
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=subset.parse_unicodes(UNICODES))
    subsetter.subset(font)
    font["head"].modified = REPRODUCIBLE_MODIFIED
    font.save(str(target), reorderTables=True)
    font.close()
    return target, before, target.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="only report the current sizes")
    parser.add_argument("--out", default=str(OUT_DIR), help="output directory (default assets/fonts-subset)")
    args = parser.parse_args()
    faces = [FONT_DIR / name for name in LATIN_FACES + CJK_FACES]
    missing = [p.name for p in faces if not p.exists()]
    if missing:
        print("missing fonts: %s" % ", ".join(missing))
        return 2
    if args.check:
        for path in faces:
            target = Path(args.out) / path.name
            print("%-32s %7.2f MB (subset %7.2f MB)" % (path.name, path.stat().st_size / 1e6, target.stat().st_size / 1e6 if target.exists() else 0.0))
        return 0
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in faces:
        target, before, after = subset_font(path, out_dir)
        print("%-32s %6.2f MB -> %5.2f MB  %s" % (path.name, before / 1e6, after / 1e6, target.name))
    print("written to %s" % out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
