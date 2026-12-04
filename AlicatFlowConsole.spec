# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path as _Path

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = []
hiddenimports += collect_submodules('alicat_console')

# Fonts: prefer assets/fonts-subset (tools/subset_fonts.py output), which keeps
# the whole CJK Unified Ideographs block but drops the 20k glyphs this console
# can never show.  Verified pixel-identical against the full faces.  Falling
# back to assets/fonts keeps a checkout without fonttools buildable.
_KEEP_FONTS = (
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "InvictusSansSC-Regular.ttf",
    "InvictusSansSC-Medium.ttf",
    "InvictusSansSC-Semibold.ttf",
)

_assets = _Path("assets")
_font_dir = _assets / "fonts-subset"
if not _font_dir.is_dir() or not any(_font_dir.glob("*.ttf")):
    _font_dir = _assets / "fonts"
datas = []
for _item in sorted(_assets.iterdir()):
    name = _item.name
    if name.startswith("fonts"):
        continue
    if _item.is_dir():
        datas.append((str(_item), "assets/" + name))
    else:
        datas.append((str(_item), "assets"))
for _font in _KEEP_FONTS:
    candidate = _font_dir / _font
    if candidate.exists():
        datas.append((str(candidate), "assets/fonts"))
datas.append(("alicat_console/data", "alicat_console/data"))

# Heavy optional packages that openpyxl drags in: nothing in this app imports
# them (checked with a source scan) and together they cost ~38 MB.
excludes = ["PIL", "numpy", "scipy", "matplotlib", "pandas", "tkinter", "pytest"]

a = Analysis(
    ['run_app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AlicatFlowConsole',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\alicat.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AlicatFlowConsole',
)
