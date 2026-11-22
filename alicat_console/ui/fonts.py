"""macOS-like typography: bundled Inter + closest system fallbacks.

macOS draws text with Core Text: no hinting, subpixel positioning, grayscale
antialiasing.  Windows' Segoe is hinted; asking Qt for NoHinting + grayscale
AA is the closest we get without our own rasteriser.  Inter is bundled (SIL
OFL) so the Latin face is the same on every machine; PingFang and SF Pro are
Apple-licensed and are only used if the operator already has them.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

LATIN_STACK = ("Inter", "SF Pro Text", "SF Pro Display",
               "Segoe UI Variable", "Segoe UI")
CJK_STACK = ("PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei",
             "SimHei")

BUNDLED = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
# Any extra face the operator drops here is registered too: SF Pro / PingFang
# are licensed for macOS only, so we never ship them, but loading a file the
# operator placed on their own machine is their call.
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")


def _font_dirs() -> list[Path]:
    here = Path(__file__).resolve()
    roots = [Path(getattr(sys, "_MEIPASS", here.parents[2])), here.parents[2]]
    return [root / "assets" / "fonts" for root in roots]


def _load_bundles() -> None:
    for directory in _font_dirs():
        if not directory.is_dir():
            continue
        for name in BUNDLED:
            path = directory / name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() in FONT_SUFFIXES and path.name not in BUNDLED:
                QFontDatabase.addApplicationFont(str(path))


def _available() -> set[str]:
    return {family.strip() for family in QFontDatabase.families()}


def install_macos_like_font() -> str:
    """Install Inter + the best available CJK face; returns the Latin family."""
    _load_bundles()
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
