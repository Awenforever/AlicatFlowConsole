"""Subset the bundled CJK face to the ranges the console can display.

Invictus Sans SC ships 42,199 glyphs per weight (11 MB each).  The console shows
Chinese only through its own strings, operator-edited device names and Excel
cells, all of which live in the CJK Unified Ideographs block plus ASCII,
Latin-1 and CJK punctuation.  Keeping those ranges and dropping the rest cuts
the per-weight cost to roughly a third while leaving every realistic character
available; Qt still falls back to a system CJK face for anything exotic.

Run:  python tools/subset_fonts.py [--check]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "assets" / "fonts"

# ASCII + Latin-1 + General/Latin punctuation + currency, CJK punctuation,
# fullwidth forms, and the whole CJK Unified Ideographs block.  The last range
# is what makes this safe: 20,992 ideographs, so an operator typing an unusual
# device name still gets a real glyph instead of a fallback.
UNICODES = ",".join([
    "U+0020-007E",
    "U+00A0-00FF",
    "U+2000-206F",
    "U+20A0-20BF",
    "U+2100-214F",
    "U+2190-21FF",
    "U+2200-22FF",
    "U+2500-257F",
    "U+25A0-25FF",
    "U+2600-26FF",
    "U+3000-303F",
    "U+FE10-FE1F",
    "U+FF00-FFEF",
    "U+4E00-9FFF",
])

# The faces the UI asks for: 400 (body), 500 (a handful of captions),
# 600 (headings), and the Latin stack.
LATIN_FACES = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
CJK_FACES = (
    "InvictusSansSC-Regular.ttf",
    "InvictusSansSC-Medium.ttf",
    "InvictusSansSC-Semibold.ttf",
)


# 2026-01-01T00:00:00Z as an Apple epoch (seconds since 1904-01-01).
# Any fixed value works; the point is that it never changes.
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
    # recalcTimestamp would stamp head.modified with the current time,
    # so two builds of the same input produced different bytes and every
    # build dirtied six tracked files.  Pin it instead.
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
    parser.add_argument("--check", action="store_true",
                        help="only report the current sizes")
    args = parser.parse_args()

    faces = [FONT_DIR / name for name in LATIN_FACES + CJK_FACES]
    missing = [p.name for p in faces if not p.exists()]
    if missing:
        print("missing fonts: %s" % ", ".join(missing))
        return 2

    if args.check:
        for path in faces:
            print("%-32s %7.2f MB" % (path.name, path.stat().st_size / 1e6))
        return 0

    out_dir = FONT_DIR.parent / "fonts-subset"
    out_dir.mkdir(exist_ok=True)
    total_before = total_after = 0
    for path in faces:
        target, before, after = subset_font(path, out_dir)
        total_before += before
        total_after += after
        print("%-32s %6.2f MB -> %5.2f MB" % (path.name, before / 1e6, after / 1e6))
    print("total %.1f MB -> %.1f MB (saved %.1f MB)"
          % (total_before / 1e6, total_after / 1e6,
             (total_before - total_after) / 1e6))
    print("written to %s" % out_dir.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
