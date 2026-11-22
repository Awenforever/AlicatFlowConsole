"""macOS-like typography and window chrome for every dialog.

Windows has neither SF Pro nor PingFang, and the operator does not want to
install fonts.  The closest matches shipped with Windows 11 are Segoe UI
Variable Display (very close to SF Pro's proportions) and Microsoft YaHei UI
for Chinese; the loader picks the best available instead of hardcoding one.
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

LATIN_STACK = ("SF Pro Text", "SF Pro Display", "Inter",
               "Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI")
CJK_STACK = ("PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei",
             "SimHei")


def _available() -> set[str]:
    return {family.strip() for family in QFontDatabase.families()}


def install_macos_like_font() -> str:
    """Install the closest macOS-looking family pair; returns the Latin one."""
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
    if latin:
        # SF Pro is a touch tighter than Segoe; -0.1 px is invisible at body
        # sizes and enough to stop the UI reading as "Windows".
        font.setLetterSpacing(QFont.AbsoluteSpacing, -0.1)
    app.setFont(font)
    return latin or cjk


def install_chinese_font() -> str:
    """Backwards-compatible name used by the app entry points."""
    return install_macos_like_font()
