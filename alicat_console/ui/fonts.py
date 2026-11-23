"""macOS-like typography: bundled Inter + closest system fallbacks.

macOS draws text with Core Text: no hinting, subpixel positioning, grayscale
antialiasing.  Windows' Segoe is hinted; asking Qt for NoHinting + grayscale
AA is the closest we get without our own rasteriser.  Inter is bundled (SIL
OFL) so the Latin face is the same on every machine; Invictus Sans SC ships
with the app, and Apple-licensed SF Pro is only used if the operator has it.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

LATIN_STACK = ("Inter", "SF Pro Text", "SF Pro Display",
               "Segoe UI Variable", "Segoe UI")
CJK_STACK = ("Invictus Sans SC",
             "Microsoft YaHei UI",
             "Microsoft YaHei",
             "SimHei")

BUNDLED = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
# Any extra face the operator drops here is registered too: SF Pro is licensed
# for macOS only, so we never ship it, but loading a file the operator placed on
# their own machine is their call.
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")


def _font_roots() -> list[Path]:
    """Every directory that may hold `assets/fonts`, in probe order.

    Frozen layouts differ per platform and PyInstaller generation:

    * Windows / Linux one-folder: `sys._MEIPASS` is the bundle directory itself,
      so `<meipass>/assets/fonts` is correct.
    * macOS `.app`: PyInstaller puts code in `Contents/Frameworks` (which is
      what `sys._MEIPASS` reports) and *data* in `Contents/Resources`, so the
      fonts live next to the executable's sibling Resources folder, not under
      `_MEIPASS`.  Looking only under `_MEIPASS` silently loads nothing there
      and the app falls back to system faces with no error.
    """
    here = Path(__file__).resolve()
    roots: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        base = Path(meipass)
        roots.append(base)
        if base.name == "Frameworks" and base.parent.name == "Contents":
            roots.append(base.parent / "Resources")
    roots.append(here.parents[2])
    seen: set[Path] = set()
    unique: list[Path] = []
    for root in roots:
        if root not in seen:
            seen.add(root)
            unique.append(root)
    return unique


def _font_dirs() -> list[Path]:
    return [root / "assets" / "fonts" for root in _font_roots()]


def _load_bundles() -> list[str]:
    """Register every bundled face; return the paths that could not be loaded."""
    failed: list[str] = []
    for directory in _font_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() not in FONT_SUFFIXES:
                continue
            if QFontDatabase.addApplicationFont(str(path)) < 0:
                failed.append(str(path))
    return failed


def _available() -> set[str]:
    return {family.strip() for family in QFontDatabase.families()}


def install_macos_like_font() -> str:
    """Install Inter + the best available CJK face; returns the Latin family."""
    failed = _load_bundles()
    if failed:
        # A missing face used to be invisible here: the app only looked under
        # sys._MEIPASS, which is Contents/Frameworks inside a macOS .app, while
        # PyInstaller writes data to the sibling Contents/Resources.
        print("alicat: could not register bundled font(s): " + ", ".join(failed),
              file=sys.stderr)
    available = _available()
    latin = next((name for name in LATIN_STACK if name in available), "")
    cjk = next((name for name in CJK_STACK if name in available), "")
    app = QApplication.instance()
    if app is None:
        return latin or cjk
    font = QFont(latin or cjk, 10)
    families = [name for name in (latin, cjk) if name]
    if families:
        font.setFamilies(families)
    # Core Text does not hint; hinting is what makes Segoe look like Windows.
    font.setHintingPreference(QFont.PreferNoHinting)
    font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
    if latin:
        font.setLetterSpacing(QFont.AbsoluteSpacing, -0.1)
    app.setFont(font)
    return latin or cjk


def mono_family() -> str:
    """Best available monospace face, macOS-first."""
    available = _available()
    for name in ("SF Mono", "JetBrains Mono", "Cascadia Mono", "Consolas"):
        if name in available:
            return name
    return "Consolas"


def install_chinese_font() -> str:
    """Backwards-compatible name used by the app entry points."""
    return install_macos_like_font()